from flask import Blueprint, request, jsonify
from datetime import datetime, timedelta, timezone
from app import db
from app.models import (
    CustomerOrder, CustomerOrderItem, CustomerOrderItemAddOn, RestaurantItem, Restaurant,
    Branch, RestaurantTable, OrderStatusHistory, RestaurantVat,
    RestaurantCategory, BranchCategoryAvailability, BranchItemAvailability,
    Customer, ItemSize, ItemAddOn
)
from app.auth import get_current_user
from app.auth.decorators import customer_required, any_restaurant_user_required
from app.routes.category_routes import branch_authorize
from app.routes.item_options import effective_size_price
from app.utils import log_audit, get_branch_ids_for_user

bp = Blueprint('orders', __name__, url_prefix='/api/orders')

# Statuses that automatically advance to READY once the preparation window elapses.
_PREPARATION_STATUSES = ('ACCEPTED', 'PREPARING')

# Matches the reservation TTL used by /api/tables/<id>/reserve (20 minutes).
_RESERVATION_TTL_SECONDS = 20 * 60


def reconcile_order_status(order):
    """If a prepared order's expected ready time has passed, advance it to READY.

    This keeps the database the source of truth for order state: after a page
    refresh the status is consistent even if no background job ran. The effect
    is persisted so restaurant views also see READY.
    """
    if order.status not in _PREPARATION_STATUSES:
        return order
    if not order.ready_at:
        return order
    now = datetime.now(timezone.utc)
    if now >= order.ready_at:
        old = order.status
        order.status = 'READY'
        order.updated_by = 'system'
        db.session.commit()
        try:
            history = OrderStatusHistory(
                order_id=order.id,
                old_status=old,
                new_status='READY',
                changed_by='system'
            )
            db.session.add(history)
            db.session.commit()
        except Exception:
            db.session.rollback()
    return order


def _resolve_item_options(item, entry):
    """Validate one cart line's size / add-ons / note and price it server-side.

    Returns (error_string_or_None, options_dict). The client sends ONLY ids and
    a note; the unit price, every add-on price and the selection count are all
    read from the database, so a tampered payload can never change a price.

    options dict:
        size         ItemSize row or None
        unit_price   float  (item base price, or the selected size's price)
        add_ons      [ { add_on, price } ] with prices already resolved
        addons_total float
        note         str or None
    """
    # ---------------- SIZE ----------------
    size_link = None
    raw_size_id = entry.get('size_id')
    if raw_size_id not in (None, '', 0, '0'):
        try:
            size_id = int(raw_size_id)
        except (TypeError, ValueError):
            return 'Invalid size selected', None
        # The size must be ATTACHED to this exact item, ACTIVE, and belong to
        # the item's own restaurant. Arbitrary size ids are rejected.
        size_link = ItemSize.query.filter_by(
            item_id=item.id, size_id=size_id, status='ACTIVE'
        ).first()
        if not size_link:
            return 'The selected size is not available for this item', None
        if not size_link.size or size_link.size.status != 'ACTIVE':
            return 'The selected size is not available for this item', None
        if size_link.size.restaurant_id != item.restaurant_id:
            return 'The selected size does not belong to this restaurant', None

    # The size price REPLACES the base price when present; otherwise the item's
    # own price applies, so items without sizes behave exactly as before.
    unit_price = effective_size_price(size_link, item)

    # ---------------- ADD-ONS ----------------
    raw_add_ons = entry.get('add_ons') or entry.get('add_on_ids') or []
    if not isinstance(raw_add_ons, list):
        return 'Invalid add-ons selection', None
    submitted = []
    for value in raw_add_ons:
        candidate = value.get('add_on_id') if isinstance(value, dict) else value
        try:
            submitted.append(int(candidate))
        except (TypeError, ValueError):
            return 'Invalid add-on selected', None
    submitted = [i for i in submitted if i > 0]
    # Duplicates would let a customer inflate their own count, so collapse them.
    submitted = list(dict.fromkeys(submitted))

    resolved = []
    if submitted:
        # Only add-ons ATTACHED to this item and still ACTIVE are accepted.
        links = ItemAddOn.query.filter(
            ItemAddOn.item_id == item.id,
            ItemAddOn.add_on_id.in_(submitted),
            ItemAddOn.status == 'ACTIVE',
        ).all()
        by_id = {link.add_on_id: link for link in links}
        for add_on_id in submitted:
            link = by_id.get(add_on_id)
            if not link or not link.add_on or link.add_on.status != 'ACTIVE':
                return 'The selected add-on is not available for this item', None
            if link.add_on.restaurant_id != item.restaurant_id:
                return 'The selected add-on does not belong to this restaurant', None
            resolved.append({'add_on': link.add_on, 'price': float(link.add_on.price or 0)})

    # min/max rules come from the ITEM, never from the client.
    minimum = int(item.min_addons or 0)
    maximum = int(item.max_addons) if item.max_addons is not None else None
    if maximum == 0 and resolved:
        return 'This item does not accept add-ons', None
    if len(resolved) < minimum:
        return f'Select at least {minimum} add-on(s) for this item', None
    if maximum is not None and len(resolved) > maximum:
        return f'You can select at most {maximum} add-on(s) for this item', None

    addons_total = sum(r['price'] for r in resolved)

    # ---------------- CUSTOMER NOTE ----------------
    note = (entry.get('note') or entry.get('customer_note') or '').strip()
    if len(note) > 500:
        return 'The comment is too long (500 characters maximum)', None
    if note and not item.allow_customer_note:
        # The item does not accept comments - drop it rather than fail the order.
        note = ''

    return None, {
        'size': size_link,
        'unit_price': unit_price,
        'add_ons': resolved,
        'addons_total': addons_total,
        'note': note or None,
    }


def serialize_order_item(item):
    """Render one order item for the customer, branch and restaurant dashboards.

    All values come from the SNAPSHOT columns written at order time, so a
    historical order always shows what was actually ordered and charged even
    after the menu changed. Both language variants of the size and add-ons are
    returned so the UI can pick per the active language.
    """
    return {
        'id': item.id,
        'order_id': item.order_id,
        'item_id': item.item_id,
        'item_name': item.item_name_snapshot,
        'item_price': float(item.item_price_snapshot),
        'quantity': item.quantity,
        'subtotal': float(item.subtotal),
        # --- Phase 8 option snapshots ---
        'size_id': item.size_id,
        'size_name': item.size_name_snapshot,
        'size_name_ar': item.size_name_ar_snapshot,
        'size_name_en': item.size_name_en_snapshot,
        'size_price': (float(item.size_price_snapshot)
                       if item.size_price_snapshot is not None else None),
        'customer_note': item.customer_note,
        'add_ons': [{
            'id': a.id,
            'add_on_id': a.add_on_id,
            'name': a.name_snapshot,
            'name_ar': a.name_ar_snapshot,
            'name_en': a.name_en_snapshot,
            'price': float(a.price_snapshot),
        } for a in sorted(item.add_ons, key=lambda a: a.id)],
    }


def serialize_order(order):
    order = reconcile_order_status(order)
    # Expected ready = explicit ready_at when available, otherwise derived from
    # accepted_at + preparation_minutes. This lets the frontend show a countdown
    # that is always backed by backend timestamps.
    expected_ready_at = order.ready_at
    if expected_ready_at is None and order.accepted_at is not None and order.preparation_minutes:
        expected_ready_at = order.accepted_at + timedelta(minutes=order.preparation_minutes)

    customer = Customer.query.get(order.customer_id) if order.customer_id else None

    return {
        'id': order.id,
        'order_number': order.order_number,
        'customer_id': order.customer_id,
        'customer_name': customer.name if customer else None,
        'restaurant_id': order.restaurant_id,
        'branch_id': order.branch_id,
        'table_number': order.table_number,
        'resource_id': order.resource_id,
        'resource_type': order.resource_type,
        'resource_number': order.resource_number,
        'subtotal_before_vat': float(order.subtotal_before_vat),
        'vat_percentage': float(order.vat_percentage),
        'vat_amount': float(order.vat_amount),
        'total_after_vat': float(order.total_after_vat),
        'status': order.status,
        'preparation_minutes': order.preparation_minutes,
        'requested_at': order.requested_at.isoformat() if order.requested_at else None,
        'accepted_at': order.accepted_at.isoformat() if order.accepted_at else None,
        'completed_at': order.completed_at.isoformat() if order.completed_at else None,
        'ready_at': expected_ready_at.isoformat() if expected_ready_at else None,
        'items': [serialize_order_item(i) for i in order.items]
    }


def _resource_display_name(order):
    """Human-readable resource label for an order ("Table 3" / "Chair 1")."""
    if order.resource_type and order.resource_number is not None:
        return f'{order.resource_type.title()} {order.resource_number}'
    return order.table_number


@bp.route('/customer/current', methods=['GET'])
@customer_required
def current_customer_order():
    user = get_current_user()
    order = CustomerOrder.query.filter_by(
        customer_id=user.user_id
    ).order_by(CustomerOrder.id.desc()).first()
    if not order:
        return jsonify({'order': None})
    return jsonify({'order': serialize_order(order)})


@bp.route('/customer/history', methods=['GET'])
@customer_required
def customer_history():
    user = get_current_user()
    orders = CustomerOrder.query.filter_by(
        customer_id=user.user_id
    ).order_by(CustomerOrder.id.desc()).limit(50).all()
    return jsonify({'orders': [serialize_order(o) for o in orders]})


@bp.route('/customer/current/<int:order_id>', methods=['GET'])
@customer_required
def get_customer_order(order_id):
    user = get_current_user()
    order = CustomerOrder.query.filter_by(
        id=order_id, customer_id=user.user_id
    ).first()
    if not order:
        return jsonify({'error': 'Order not found'}), 404
    return jsonify({'order': serialize_order(order)})


@bp.route('', methods=['POST'])
@customer_required
def create_order():
    """
    Create a new order. Server validates everything:
    restaurant, branch, table, items, ownership, availability, prices, VAT.
    Totals are ALWAYS computed server-side.
    """
    user = get_current_user()
    data = request.get_json(silent=True) or {}

    restaurant_id = data.get('restaurant_id')
    branch_id = data.get('branch_id')
    table_number = (data.get('table_number') or '').strip()
    resource_id = data.get('resource_id')
    cart_items = data.get('items') or []

    # One active order per customer visit: reject creating a second active order
    # while one is still in progress (prevents duplicates via page refresh / Menu nav).
    active_order = CustomerOrder.query.filter(
        CustomerOrder.customer_id == user.user_id,
        CustomerOrder.status.in_(['PENDING', 'ACCEPTED', 'PREPARING', 'READY'])
    ).first()
    if active_order:
        return jsonify({
            'error': f'You already have an active order (#{active_order.order_number}). '
                     'Wait for it to be completed before placing a new one.'
        }), 409

    # 1. Validate restaurant
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant or restaurant.status != 'ACTIVE':
        return jsonify({'error': 'Invalid restaurant'}), 400

    # 2. Validate branch belongs to restaurant
    branch = Branch.query.get(branch_id)
    if not branch or branch.restaurant_id != restaurant_id or branch.status != 'ACTIVE':
        return jsonify({'error': 'Invalid branch'}), 400

    # 3. Validate + lock the resource (row lock makes concurrent selections safe).
    #    resource_id is the modern path; table_number remains supported for old clients.
    #
    #    IMPORTANT: the active CustomerSession is authoritative. If the customer has
    #    an ACTIVE session (resource reserved, order not yet placed), the resource
    #    comes from the session — the frontend cannot override it with a different
    #    resource_id (prevents ordering for someone else's table).
    from app.models import CustomerSession
    active_session = CustomerSession.query.filter_by(
        customer_id=user.user_id, status='ACTIVE'
    ).order_by(CustomerSession.started_at.desc()).first()

    if active_session and active_session.resource_id:
        if active_session.branch_id != branch_id or active_session.restaurant_id != restaurant_id:
            return jsonify({
                'error': 'You already have an active session at another restaurant/branch. '
                         'Complete it before starting a new one.'
            }), 409
        if resource_id and int(resource_id) != int(active_session.resource_id):
            return jsonify({
                'error': 'The selected table/chair does not match your active session'
            }), 409
        resource_id = active_session.resource_id

    resource = None
    if resource_id:
        resource = RestaurantTable.query.filter_by(
            id=resource_id, branch_id=branch_id, status='ACTIVE'
        ).with_for_update().first()
        if not resource:
            return jsonify({'error': 'Invalid resource for this branch'}), 400
        table_number = resource.table_number

        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        if resource.occupancy == 'OCCUPIED' and resource.active_order_id is not None:
            return jsonify({'error': 'This table/chair is already occupied by another customer'}), 409
        if (resource.reserved_by_customer_id is not None
                and resource.reserved_by_customer_id != user.user_id):
            expired = (
                resource.reserved_at is not None and
                (now - resource.reserved_at).total_seconds() > _RESERVATION_TTL_SECONDS
            )
            if not expired:
                return jsonify({'error': 'This table/chair was just selected by another customer'}), 409
    else:
        if not table_number:
            return jsonify({'error': 'Table number is required'}), 400
        resource = RestaurantTable.query.filter_by(
            branch_id=branch_id, table_number=table_number, status='ACTIVE'
        ).first()
        if not resource:
            return jsonify({'error': 'Invalid table for this branch'}), 400

    # 4. Validate cart not empty
    if not cart_items or not isinstance(cart_items, list):
        return jsonify({'error': 'Order items are required'}), 400

    # 5. Build the order
    subtotal = 0
    order_items = []

    for entry in cart_items:
        item_id = entry.get('item_id')
        try:
            quantity = int(entry.get('quantity', 1))
        except (TypeError, ValueError):
            quantity = 0
        if not item_id or quantity <= 0:
            return jsonify({'error': 'Invalid order items'}), 400

        item = RestaurantItem.query.get(item_id)
        if not item or item.restaurant_id != restaurant_id or item.status != 'ACTIVE':
            return jsonify({'error': 'Invalid item in order'}), 400

        # Phase 8: an item the owner hid from customers must not be orderable,
        # even by a hand-crafted request that skips the menu endpoint.
        if not item.is_visible_to_customer:
            return jsonify({'error': 'This item is not available'}), 400

        # Validate category ownership
        category = RestaurantCategory.query.get(item.category_id)
        if not category or category.restaurant_id != restaurant_id:
            return jsonify({'error': 'Invalid category for item'}), 400

        # Validate item availability at this branch
        branch_item_avail = BranchItemAvailability.query.filter_by(
            branch_id=branch_id, item_id=item_id
        ).first()
        if branch_item_avail and not branch_item_avail.is_available:
            return jsonify({'error': f'{item.item_name} is not available at this branch'}), 400

        # Validate category availability at this branch
        branch_cat_avail = BranchCategoryAvailability.query.filter_by(
            branch_id=branch_id, category_id=category.id
        ).first()
        if branch_cat_avail and not branch_cat_avail.is_available:
            return jsonify({'error': f'{category.category_name} is not available at this branch'}), 400

        # Use CURRENT price from database, never from frontend
        price = float(item.price)

        # --- Phase 8: validate + snapshot the customer's chosen options ------
        # Every check below is server-side. The client only sends IDS; prices,
        # ownership, active state and the min/max rules all come from the DB.
        options_error, options = _resolve_item_options(item, entry)
        if options_error:
            return jsonify({'error': options_error}), 400

        # Base price becomes the selected size's price when the item has sizes
        # and one was chosen; add-on surcharges are added on top.
        line_subtotal = (options['unit_price'] + options['addons_total']) * quantity
        subtotal += line_subtotal

        order_items.append({
            'item': item,
            'quantity': quantity,
            'price': price,
            'subtotal': line_subtotal,
            'options': options,
        })

    # 6. VAT from database
    vat = RestaurantVat.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).order_by(RestaurantVat.id.desc()).first()
    vat_percentage = float(vat.vat_percentage) if vat else 0
    vat_amount = subtotal * vat_percentage / 100
    total_after_vat = subtotal + vat_amount

    # 7. Generate order number
    order_count = CustomerOrder.query.filter_by(restaurant_id=restaurant_id).count() + 1
    order_number = f'ORD-{restaurant_id:04d}-{order_count:06d}'

    order = CustomerOrder(
        customer_id=user.user_id,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        table_number=table_number,
        resource_id=resource.id if resource else None,
        resource_type=(resource.resource_type or 'TABLE') if resource else None,
        resource_number=resource.resource_number if resource else None,
        subtotal_before_vat=subtotal,
        vat_percentage=vat_percentage,
        vat_amount=vat_amount,
        total_after_vat=total_after_vat,
        status='PENDING',
        order_number=order_number,
        created_by=str(user.user_id),
        updated_by=str(user.user_id)
    )
    db.session.add(order)
    db.session.flush()

    # Bind the resource to this order and keep it occupied until completion.
    if resource is not None:
        resource.active_order_id = order.id
        resource.occupancy = 'OCCUPIED'
        resource.reserved_by_customer_id = None
        resource.reserved_at = None
        resource.updated_by = str(user.user_id)

    for entry in order_items:
        opts = entry.get('options') or {}
        size_link = opts.get('size')
        order_item = CustomerOrderItem(
            order_id=order.id,
            item_id=entry['item'].id,
            item_name_snapshot=entry['item'].item_name,
            item_price_snapshot=entry['price'],
            quantity=entry['quantity'],
            subtotal=entry['subtotal'],
            # --- Phase 8 snapshots: frozen at ordering time so a later price
            # change, rename, disable or removal can never rewrite this order.
            size_id=(size_link.size_id if size_link else None),
            size_name_snapshot=(size_link.size.name_en if size_link and size_link.size else None),
            size_name_ar_snapshot=(size_link.size.name_ar if size_link and size_link.size else None),
            size_name_en_snapshot=(size_link.size.name_en if size_link and size_link.size else None),
            size_price_snapshot=(opts.get('unit_price') if size_link else None),
            customer_note=opts.get('note'),
        )
        db.session.add(order_item)
        db.session.flush()
        for resolved in opts.get('add_ons') or []:
            add_on = resolved['add_on']
            db.session.add(CustomerOrderItemAddOn(
                order_item_id=order_item.id,
                add_on_id=add_on.id,
                name_snapshot=add_on.name_en,
                name_ar_snapshot=add_on.name_ar,
                name_en_snapshot=add_on.name_en,
                price_snapshot=resolved['price'],
            ))

    db.session.commit()

    # Bind order to the customer's active session so the journey context
    # (restaurant -> branch -> resource) stays attached to the order.
    from app.models import CustomerSession
    cs = CustomerSession.query.filter_by(
        customer_id=user.user_id,
        status='ACTIVE'
    ).order_by(CustomerSession.started_at.desc()).first()
    if cs:
        cs.active_order_id = order.id
        cs.status = 'ORDER_PLACED'
        db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=restaurant_id,
        action='CREATE',
        entity_type='order',
        entity_id=order.id
    )
    return jsonify({'ok': True, 'order': serialize_order(order)}), 201


@bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
@any_restaurant_user_required
def restaurant_orders(restaurant_id):
    user = get_current_user()
    if user.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized to view these orders'}), 403

    query = CustomerOrder.query.filter_by(restaurant_id=restaurant_id)

    # Branch user sees only their branch
    if user.role == 'BRANCH_USER':
        allowed_branches = get_branch_ids_for_user(user)
        query = query.filter(CustomerOrder.branch_id.in_(allowed_branches))

    orders = query.order_by(CustomerOrder.id.desc()).limit(100).all()
    return jsonify({'orders': [serialize_order(o) for o in orders]})


@bp.route('/<int:order_id>', methods=['GET'])
@any_restaurant_user_required
def get_order(order_id):
    user = get_current_user()
    order = CustomerOrder.query.get(order_id)
    if not order:
        return jsonify({'error': 'Order not found'}), 404
    if order.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to view this order'}), 403
    if user.role == 'BRANCH_USER':
        allowed_branches = get_branch_ids_for_user(user)
        if order.branch_id not in allowed_branches:
            return jsonify({'error': 'Unauthorized to view this order'}), 403
    return jsonify({'order': serialize_order(order)})


@bp.route('/<int:order_id>/status', methods=['POST'])
@any_restaurant_user_required
def update_order_status(order_id):
    user = get_current_user()
    order = CustomerOrder.query.filter_by(id=order_id).with_for_update().first()
    if not order:
        return jsonify({'error': 'Order not found'}), 404
    if order.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to update this order'}), 403
    if user.role == 'BRANCH_USER':
        allowed_branches = get_branch_ids_for_user(user)
        if order.branch_id not in allowed_branches:
            return jsonify({'error': 'Unauthorized to update this order'}), 403

    data = request.get_json(silent=True) or {}
    new_status = (data.get('status') or '').upper()
    valid_statuses = ['PENDING', 'ACCEPTED', 'PREPARING', 'READY', 'COMPLETED', 'CANCELLED']
    if new_status not in valid_statuses:
        return jsonify({'error': 'Invalid status'}), 400

    old_status = order.status
    order.status = new_status
    order.updated_by = user.username or 'system'

    # Terminal statuses release the resource (also true for CANCELLED). This is
    # done in the same transaction, so an order can never be COMPLETED while its
    # resource stays occupied (or vice versa).
    resource = None
    if order.resource_id and new_status in ('COMPLETED', 'CANCELLED'):
        resource = RestaurantTable.query.filter_by(id=order.resource_id).with_for_update().first()
        if resource:
            resource.occupancy = 'AVAILABLE'
            resource.active_order_id = None
            resource.reserved_by_customer_id = None
            resource.reserved_at = None
            resource.updated_by = user.username or 'system'
    if new_status == 'COMPLETED':
        from datetime import datetime, timezone
        order.completed_at = datetime.now(timezone.utc)

    if new_status in ('ACCEPTED', 'PREPARING'):
        from datetime import datetime, timezone
        order.accepted_at = datetime.now(timezone.utc)

        # Preparation duration in minutes is the canonical input. When provided it
        # is stored and used to compute the expected ready time.
        prep_minutes = data.get('preparation_minutes')
        if prep_minutes is not None:
            try:
                prep = int(prep_minutes)
            except (TypeError, ValueError):
                return jsonify({'error': 'Invalid preparation duration'}), 400
            # Same bounds the accept dialog enforces: a preparation window must
            # be at least 1 minute (0/negative would create an already-expired
            # timeline) and at most 24 hours.
            if prep < 1 or prep > 1440:
                return jsonify({'error': 'Preparation duration must be between 1 and 1440 minutes'}), 400
            order.preparation_minutes = prep

        if order.preparation_minutes:
            from datetime import timedelta
            order.ready_at = order.accepted_at + timedelta(minutes=order.preparation_minutes)
        else:
            # Fallback: allow an explicit ready time supplied by the client.
            ready_at = data.get('ready_at')
            if ready_at:
                try:
                    order.ready_at = datetime.fromisoformat(ready_at.replace('Z', '+00:00'))
                except ValueError:
                    return jsonify({'error': 'Invalid ready time format'}), 400

    db.session.commit()

    history = OrderStatusHistory(
        order_id=order.id,
        old_status=old_status,
        new_status=new_status,
        changed_by=user.username or 'system'
    )
    db.session.add(history)
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='UPDATE',
        entity_type='order_status',
        entity_id=order.id,
        metadata_json={'old_status': old_status, 'new_status': new_status}
    )
    return jsonify({'ok': True, 'order': serialize_order(order)})


@bp.route('/pending-count/<int:restaurant_id>', methods=['GET'])
@any_restaurant_user_required
def pending_order_count(restaurant_id):
    user = get_current_user()
    if user.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized'}), 403

    query = CustomerOrder.query.filter_by(
        restaurant_id=restaurant_id, status='PENDING'
    )
    if user.role == 'BRANCH_USER':
        allowed_branches = get_branch_ids_for_user(user)
        query = query.filter(CustomerOrder.branch_id.in_(allowed_branches))

    count = query.count()
    return jsonify({'pending_count': count})
@bp.route('/<int:order_id>/complete', methods=['POST'])
@any_restaurant_user_required
def complete_order(order_id):
    """Dedicated endpoint for the dashboard's COMPLETE ORDER button.

    Atomically marks the order COMPLETED and frees its resource in one
    transaction, so the two can never drift apart.
    """
    user = get_current_user()
    order = CustomerOrder.query.filter_by(id=order_id).with_for_update().first()
    if not order:
        return jsonify({'error': 'Order not found'}), 404
    if order.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to complete this order'}), 403
    if user.role == 'BRANCH_USER':
        allowed_branches = get_branch_ids_for_user(user)
        if order.branch_id not in allowed_branches:
            return jsonify({'error': 'Unauthorized to complete this order'}), 403
    if order.status == 'COMPLETED':
        return jsonify({'error': 'Order already completed'}), 400
    if order.status == 'CANCELLED':
        return jsonify({'error': 'Order was cancelled'}), 400

    resource = None
    if order.resource_id:
        resource = RestaurantTable.query.filter_by(id=order.resource_id).with_for_update().first()

    old_status = order.status
    order.status = 'COMPLETED'
    order.completed_at = datetime.now(timezone.utc)
    order.updated_by = user.username or 'system'
    if resource:
        resource.occupancy = 'AVAILABLE'
        resource.active_order_id = None
        resource.reserved_by_customer_id = None
        resource.reserved_at = None
        resource.updated_by = user.username or 'system'
    db.session.commit()

    # End the customer's active restaurant session now that the order is
    # truly finished (resource released, payment done).
    from app.models import CustomerSession
    cs = CustomerSession.query.filter_by(
        active_order_id=order.id,
        status='ORDER_PLACED'
    ).first()
    if not cs:
        cs = CustomerSession.query.filter_by(
            customer_id=order.customer_id,
            status='ACTIVE'
        ).order_by(CustomerSession.started_at.desc()).first()
    if cs:
        cs.status = 'COMPLETED'
        cs.completed_at = datetime.now(timezone.utc)
        db.session.commit()

    history = OrderStatusHistory(
        order_id=order.id,
        old_status=old_status,
        new_status='COMPLETED',
        changed_by=user.username or 'system'
    )
    db.session.add(history)
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='UPDATE',
        entity_type='order_status',
        entity_id=order.id,
        metadata_json={'old_status': old_status, 'new_status': 'COMPLETED'}
    )
    return jsonify({'ok': True, 'order': serialize_order(order)})