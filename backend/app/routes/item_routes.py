from flask import Blueprint, request, jsonify
import os
import uuid
from werkzeug.utils import secure_filename
from app import db
from app.models import (
    RestaurantItem, RestaurantCategory, BranchItemAvailability, Branch,
    RestaurantSize, RestaurantAddOn, ItemSize, ItemAddOn,
)
from app.auth import get_current_user
from app.auth.decorators import primary_user_required, branch_user_required, any_restaurant_user_required
from app.utils import log_audit
from app.routes.category_routes import branch_authorize
from app.routes.item_options import (
    serialize_item_size, serialize_item_add_on, add_on_limits,
    active_item_sizes, active_item_add_ons, effective_size_price,
)
from app.validation import (
    validate_required,
    validate_arabic_text,
    validate_english_text,
    validate_english_name,
    validate_either_language,
    validate_decimal,
)
import re

bp = Blueprint('items', __name__, url_prefix='/api/items')

ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


def serialize_item(item):
    """Master item for restaurant users.

    Restaurant/admin users always see every item regardless of customer
    visibility; the flag is exposed so the dashboard can show/toggle it.
    """
    return {
        'id': item.id,
        'restaurant_id': item.restaurant_id,
        'category_id': item.category_id,
        'category_name': item.category.category_name if item.category else None,
        'category_name_ar': item.category.category_name_ar if item.category else None,
        'category_name_en': item.category.category_name_en if item.category else None,
        # Bilingual business data (Phase 7).
        'item_name': item.item_name,
        'item_name_ar': item.item_name_ar,
        'item_name_en': item.item_name_en,
        'description': item.description,
        'description_ar': item.description_ar,
        'description_en': item.description_en,
        'price': float(item.price),
        'image': item.image,
        'status': item.status,
        'display_order': item.display_order,
        # --- Customer-facing configuration (Phase 8) ---
        'is_visible_to_customer': bool(item.is_visible_to_customer),
        'allow_customer_note': bool(item.allow_customer_note),
        'min_addons': int(item.min_addons or 0),
        'max_addons': int(item.max_addons) if item.max_addons is not None else None,
        'sizes': [serialize_item_size(l) for l in active_item_sizes(item)],
        'add_ons': [serialize_item_add_on(l) for l in active_item_add_ons(item)],
    }


def _parse_option_limits(data, item=None):
    """Validate and return (min_addons, max_addons) from a request body.

    max_addons = None means UNLIMITED. min is always clamped to <= max so the
    configuration can never be unsatisfiable.
    """
    def _coerce_min(value, fallback):
        if value is None or value == '':
            return fallback
        try:
            n = int(value)
        except (TypeError, ValueError):
            raise ValueError('min_addons must be a whole number')
        if n < 0:
            raise ValueError('min_addons cannot be negative')
        return n

    def _coerce_max(value, fallback):
        if value is None or value == '' or value == 'unlimited':
            return None
        try:
            n = int(value)
        except (TypeError, ValueError):
            raise ValueError('max_addons must be a whole number')
        if n < 0:
            raise ValueError('max_addons cannot be negative')
        return n

    fallback_min = int(item.min_addons or 0) if item is not None else 0
    fallback_max = int(item.max_addons) if (item is not None and item.max_addons is not None) else None
    try:
        minimum = _coerce_min(data.get('min_addons'), fallback_min)
        maximum = _coerce_max(data.get('max_addons'), fallback_max)
    except ValueError as exc:
        return None, None, str(exc)
    if maximum is not None and minimum > maximum:
        return None, None, 'min_addons cannot be greater than max_addons'
    return minimum, maximum, None



def _coerce_ids(raw, field):
    """Normalise a submitted list of option ids to a list of positive ints.

    Returns (ids, error). Rejects anything that is not a plain list of
    positive integers so a malformed payload can never reach the DB layer.
    """
    if raw is None:
        return [], None
    if not isinstance(raw, list):
        return None, f'{field} must be a list of ids'
    out = []
    for value in raw:
        try:
            n = int(value)
        except (TypeError, ValueError):
            return None, f'{field} must contain numeric ids only'
        if n <= 0:
            return None, f'{field} must contain positive ids only'
        if n not in out:
            out.append(n)
    return out, None


def _coerce_price(raw, label):
    """Validate an item-specific size price coming from the client.

    The value is only ACCEPTED as configuration data, never trusted: the
    effective price a customer pays is recomputed server-side from these
    persisted values, and never from a payload.
    """
    if raw is None or raw == '':
        return None  # inherit the item's base price
    try:
        price = float(raw)
    except (TypeError, ValueError):
        raise ValueError(f'{label} price must be a number')
    if price < 0:
        raise ValueError(f'{label} price cannot be negative')
    return price


def _apply_item_options(user, item, data):
    """Create/update this item's size and add-on links from a request body.

    Shared by create_item and update_item so BOTH paths apply exactly the same
    server-side rules. Runs inside the caller's transaction (never commits).

    Body shape (all keys optional; an absent key means "leave unchanged" on
    update and "none" on create):

        sizes:   [{ size_id: <int>, price: <number|''>, display_order: <int> }]
        add_ons: [ <add_on_id int> ]  or  [{ add_on_id: <int> }]

    Returns an error string on failure, or None on success. Enforces:
      * every size / add-on belongs to the CALLER'S restaurant;
      * submitted ids must actually exist, so arbitrary foreign ids fail;
      * links are updated in place, never duplicated;
      * min_addons / max_addons stay consistent with the attached add-ons.
    """
    actor = user.username or 'system'
    restaurant_id = user.restaurant_id

    # ---------------- SIZES ----------------
    if 'sizes' in data:
        raw_sizes = data.get('sizes')
        if raw_sizes is None:
            raw_sizes = []
        if not isinstance(raw_sizes, list):
            return 'sizes must be a list'
        wanted = {}
        for entry in raw_sizes:
            if not isinstance(entry, dict):
                return 'Each size entry must be an object'
            try:
                size_id = int(entry.get('size_id', entry.get('id')))
            except (TypeError, ValueError):
                return 'Each size entry requires a numeric size_id'
            if size_id in wanted:
                return 'Duplicate size submitted for this item'
            try:
                wanted[size_id] = (_coerce_price(entry.get('price'), 'Size'),
                                   entry.get('display_order'))
            except ValueError as exc:
                return str(exc)

        if wanted:
            # One ownership query rejects every id not owned by this restaurant.
            found = RestaurantSize.query.filter(
                RestaurantSize.restaurant_id == restaurant_id,
                RestaurantSize.id.in_(list(wanted.keys())),
            ).all()
            missing = sorted(set(wanted.keys()) - {s.id for s in found})
            if missing:
                return f'Unknown size id(s) for this restaurant: {missing}'
        else:
            found = []

        existing = {link.size_id: link for link in item.item_sizes}
        for size_id, link in existing.items():
            if size_id not in wanted:
                db.session.delete(link)
        for size_id, (price, order) in wanted.items():
            link = existing.get(size_id)
            if link is None:
                db.session.add(ItemSize(
                    item_id=item.id, size_id=size_id, price=price,
                    display_order=(int(order) if order not in (None, '') else 0),
                    status='ACTIVE', created_by=actor, updated_by=actor,
                ))
            else:
                link.price = price
                if order not in (None, ''):
                    try:
                        link.display_order = int(order)
                    except (TypeError, ValueError):
                        return 'Size display order must be a whole number'
                link.status = 'ACTIVE'
                link.updated_by = actor

    # ---------------- ADD-ONS ----------------
    if 'add_ons' in data:
        raw_add_ons = data.get('add_ons')
        if raw_add_ons is None:
            raw_add_ons = []
        if not isinstance(raw_add_ons, list):
            return 'add_ons must be a list'
        raw_ids = [a.get('add_on_id', a.get('id')) if isinstance(a, dict) else a
                   for a in raw_add_ons]
        add_on_ids, id_error = _coerce_ids(raw_ids, 'add_ons')
        if id_error:
            return id_error

        if add_on_ids:
            found_add_ons = RestaurantAddOn.query.filter(
                RestaurantAddOn.restaurant_id == restaurant_id,
                RestaurantAddOn.id.in_(add_on_ids),
            ).all()
            missing = sorted(set(add_on_ids) - {a.id for a in found_add_ons})
            if missing:
                return f'Unknown add-on id(s) for this restaurant: {missing}'
            # Preserve the order the restaurant arranged them in.
            by_id = {a.id: a for a in found_add_ons}
            found_add_ons = [by_id[i] for i in add_on_ids]
        else:
            found_add_ons = []

        existing_links = {link.add_on_id: link for link in item.item_add_ons}
        for add_on_id, link in existing_links.items():
            if add_on_id not in add_on_ids:
                db.session.delete(link)
        for index, add_on in enumerate(found_add_ons):
            link = existing_links.get(add_on.id)
            if link is None:
                db.session.add(ItemAddOn(
                    item_id=item.id, add_on_id=add_on.id, display_order=index,
                    status='ACTIVE', created_by=actor, updated_by=actor,
                ))
            else:
                link.display_order = index
                link.status = 'ACTIVE'
                link.updated_by = actor

    # ---------------- SELECTION LIMITS ----------------
    # Validated against the add-ons the item will actually end up with, so a
    # min of 3 on an item that has 2 add-ons can never be configured.
    limits_touched = 'min_addons' in data or 'max_addons' in data
    if limits_touched or 'add_ons' in data:
        # Flush the link changes first so the count below reflects exactly what
        # will be persisted (including links added/removed just above).
        db.session.flush()
        available = ItemAddOn.query.filter(
            ItemAddOn.item_id == item.id,
            ItemAddOn.status == 'ACTIVE',
            ItemAddOn.add_on_id.in_(
                db.session.query(RestaurantAddOn.id).filter(
                    RestaurantAddOn.restaurant_id == restaurant_id,
                    RestaurantAddOn.status == 'ACTIVE',
                )
            ),
        ).count()
        if limits_touched:
            minimum, maximum, limits_error = _parse_option_limits(data, item)
            if limits_error:
                return limits_error
        else:
            # Add-ons changed without explicit limits: keep the stored limits
            # but make sure they remain satisfiable.
            minimum = int(item.min_addons or 0)
            maximum = int(item.max_addons) if item.max_addons is not None else None

        if available == 0 and minimum > 0:
            return 'min_addons cannot be greater than 0 when no add-ons are attached'
        if maximum is not None and maximum > available:
            return (f'max_addons ({maximum}) cannot exceed the number of '
                    f'attached add-ons ({available})')
        if maximum is not None and minimum > maximum:
            minimum = maximum
        item.min_addons = minimum
        item.max_addons = maximum

    return None


@bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
def list_items(restaurant_id):
    """Master items for a restaurant (visible to restaurant staff)."""
    items = RestaurantItem.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).order_by(RestaurantItem.display_order).all()
    return jsonify({'items': [serialize_item(i) for i in items]})

    """
    Master items for a restaurant (visible to restaurant staff).
    """
    items = RestaurantItem.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).order_by(RestaurantItem.display_order).all()
    return jsonify({'items': [serialize_item(i) for i in items]})


@bp.route('', methods=['POST'])
@primary_user_required
def create_item():
    user = get_current_user()
    data = request.get_json(silent=True) or {}

    # Validate item ownership with category
    category_id = data.get('category_id')
    if not category_id:
        return jsonify({'error': 'category_id is required'}), 400
    category = RestaurantCategory.query.get(category_id)
    if not category or category.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Category does not belong to this restaurant'}), 400

    # Bilingual item name: BOTH languages are required (Phase 7).
    item_name_ar = (data.get('item_name_ar') or '').strip()
    item_name_en = (data.get('item_name_en') or '').strip()
    errors = []
    validate_required(item_name_ar, 'Arabic item name', errors)
    validate_required(item_name_en, 'English item name', errors)
    validate_arabic_text(item_name_ar, 'Arabic item name', errors)
    validate_english_name(item_name_en, 'English item name', errors)
    if errors:
        return jsonify({'error': errors[0]}), 400

    # Descriptions follow the existing optional business rule, BUT the pair
    # must stay consistent: if either language is provided, both are required.
    description_ar = (data.get('description_ar') or '').strip() or None
    description_en = (data.get('description_en') or '').strip() or None
    # Legacy single-language payload keeps working (treated as the full pair).
    legacy_description = (data.get('description') or '').strip() or None
    if legacy_description and not description_en and not description_ar:
        description_en = description_ar = legacy_description
    if bool(description_ar) != bool(description_en):
        return jsonify({'error': 'Item description must be provided in both Arabic and English'}), 400
    if description_ar is not None:
        errors = []
        if legacy_description:
            # One legacy value fills BOTH columns: valid as EITHER language.
            validate_either_language(legacy_description, 'Item description', errors)
        else:
            validate_arabic_text(description_ar, 'Item description (Arabic)', errors)
            validate_english_text(description_en, 'Item description (English)', errors)
        if errors:
            return jsonify({'error': errors[0]}), 400

    try:
        price = float(data.get('price', 0))
    except (TypeError, ValueError):
        return jsonify({'error': 'Price must be a valid decimal number'}), 400
    errors = []
    validate_decimal(data.get('price', 0), 'Price', errors)
    if errors:
        return jsonify({'error': errors[0]}), 400

    # --- Customer-facing configuration (Phase 8) ---
    # Defaults keep every pre-Phase-8 behaviour: visible to customers, no note,
    # no add-ons required and NO cap on add-ons.
    is_visible = data.get('is_visible_to_customer')
    is_visible = True if is_visible is None else bool(is_visible)
    allow_note = bool(data.get('allow_customer_note', False))
    min_addons, max_addons, limits_error = _parse_option_limits(data)
    if limits_error:
        return jsonify({'error': limits_error}), 400

    item = RestaurantItem(
        restaurant_id=user.restaurant_id,
        category_id=category_id,
        item_name=item_name_en,  # legacy column, synced with _en
        item_name_ar=item_name_ar,
        item_name_en=item_name_en,
        description=description_en,  # legacy column, synced with _en
        description_ar=description_ar,
        description_en=description_en,
        price=price,
        image=data.get('image') or None,
        status='ACTIVE',
        display_order=int(data.get('display_order', 0)),
        is_visible_to_customer=is_visible,
        allow_customer_note=allow_note,
        min_addons=min_addons,
        max_addons=max_addons,
        created_by=user.username or 'system',
        updated_by=user.username or 'system'
    )
    db.session.add(item)
    db.session.flush()

    # Attach sizes / add-ons declared inline with the item itself.
    attach_error = _apply_item_options(user, item, data)
    if attach_error:
        db.session.rollback()
        return jsonify({'error': attach_error}), 400
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='CREATE',
        entity_type='item',
        entity_id=item.id
    )
    return jsonify({'ok': True, 'item': serialize_item(item)}), 201


@bp.route('/<int:item_id>', methods=['PUT'])
@any_restaurant_user_required
def update_item(item_id):
    user = get_current_user()
    item = RestaurantItem.query.get(item_id)
    if not item:
        return jsonify({'error': 'Item not found'}), 404
    if item.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this item'}), 403

    data = request.get_json(silent=True) or {}

    # If category changes, validate new category belongs to item's restaurant
    if 'category_id' in data and data['category_id']:
        new_category_id = data['category_id']
        category = RestaurantCategory.query.get(new_category_id)
        if not category or category.restaurant_id != item.restaurant_id:
            return jsonify({'error': 'Category does not belong to this restaurant'}), 400
        item.category_id = new_category_id

    # Bilingual name updates (Phase 7): both languages required; the legacy
    # column stays synced with the English value.
    if 'item_name_ar' in data or 'item_name_en' in data:
        new_ar = (data.get('item_name_ar') or item.item_name_ar or '').strip()
        new_en = (data.get('item_name_en') or item.item_name_en or '').strip()
        errors = []
        validate_required(new_ar, 'Arabic item name', errors)
        validate_required(new_en, 'English item name', errors)
        validate_arabic_text(new_ar, 'Arabic item name', errors)
        validate_english_name(new_en, 'English item name', errors)
        if errors:
            return jsonify({'error': errors[0]}), 400
        item.item_name_ar = new_ar
        item.item_name_en = new_en
        item.item_name = new_en  # legacy sync
    if data.get('item_name'):
        # Legacy single-language update keeps working (synced to both): the
        # value must be valid as EITHER Arabic or English.
        new_name = data['item_name'].strip()
        errors = []
        validate_required(new_name, 'Item name', errors)
        validate_either_language(new_name, 'Item name', errors,
                                 english_validator=validate_english_name)
        if errors:
            return jsonify({'error': errors[0]}), 400
        item.item_name = new_name
        item.item_name_en = new_name
        item.item_name_ar = new_name

    # Descriptions: optional pair but must stay consistent across languages.
    if 'description_ar' in data or 'description_en' in data:
        new_desc_ar = (data.get('description_ar') if 'description_ar' in data
                       else item.description_ar)
        new_desc_en = (data.get('description_en') if 'description_en' in data
                       else item.description_en)
        new_desc_ar = (new_desc_ar or '').strip() or None
        new_desc_en = (new_desc_en or '').strip() or None
        if bool(new_desc_ar) != bool(new_desc_en):
            return jsonify({'error': 'Item description must be provided in both Arabic and English'}), 400
        if new_desc_ar is not None:
            errors = []
            validate_arabic_text(new_desc_ar, 'Item description (Arabic)', errors)
            validate_english_text(new_desc_en, 'Item description (English)', errors)
            if errors:
                return jsonify({'error': errors[0]}), 400
        item.description_ar = new_desc_ar
        item.description_en = new_desc_en
        item.description = new_desc_en  # legacy sync
    if 'description' in data:
        # Legacy single-language update keeps working (synced to both columns):
        # the value must be valid as EITHER Arabic or English.
        desc = data.get('description') or None
        if desc is not None:
            errors = []
            validate_either_language(desc, 'Item description', errors)
            if errors:
                return jsonify({'error': errors[0]}), 400
        item.description = desc
        item.description_en = desc
        item.description_ar = desc
    if 'price' in data:
        new_price = data['price']
        errors = []
        validate_decimal(new_price, 'Price', errors)
        if errors:
            return jsonify({'error': errors[0]}), 400
        try:
            item.price = float(new_price)
        except (TypeError, ValueError):
            return jsonify({'error': 'Price must be a valid decimal number'}), 400
    if 'image' in data:
        item.image = data.get('image') or None
    if 'status' in data:
        item.status = data['status'].upper()
    if 'display_order' in data:
        item.display_order = int(data.get('display_order', 0))

    # --- Customer-facing configuration (Phase 8) ---
    if 'is_visible_to_customer' in data:
        item.is_visible_to_customer = bool(data['is_visible_to_customer'])
    if 'allow_customer_note' in data:
        item.allow_customer_note = bool(data['allow_customer_note'])

    # Sizes, add-ons and selection limits go through the SAME helper used by
    # create_item, inside this transaction. Existing links are preserved and
    # updated in place; omitted keys leave them untouched.
    attach_error = _apply_item_options(user, item, data)
    if attach_error:
        db.session.rollback()
        return jsonify({'error': attach_error}), 400

    item.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='UPDATE',
        entity_type='item',
        entity_id=item.id
    )
    return jsonify({'ok': True, 'item': serialize_item(item)})


@bp.route('/<int:item_id>/options', methods=['GET'])
@any_restaurant_user_required
def get_item_options(item_id):
    """Current customer-facing configuration of one item.

    Lets the Add/Edit Item form load the existing selection without having to
    reconstruct it from the full item list.
    """
    user = get_current_user()
    item = RestaurantItem.query.get(item_id)
    if not item or item.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Item not found'}), 404
    return jsonify({
        'item_id': item.id,
        'is_visible_to_customer': bool(item.is_visible_to_customer),
        'sizes': [serialize_item_size(l) for l in active_item_sizes(item)],
        'add_ons': [serialize_item_add_on(l) for l in active_item_add_ons(item)],
        **add_on_limits(item),
    })


@bp.route('/<int:item_id>/options', methods=['PUT'])
@primary_user_required
def update_item_options(item_id):
    """Update sizes / add-ons / selection limits / note flag / visibility.

    A focused endpoint mirroring POST+PUT /items so the dashboard can save the
    options section without resubmitting the whole item. Same shared
    validation as create_item and update_item.
    """
    user = get_current_user()
    item = RestaurantItem.query.get(item_id)
    if not item or item.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Item not found'}), 404
    data = request.get_json(silent=True) or {}

    if 'is_visible_to_customer' in data:
        item.is_visible_to_customer = bool(data['is_visible_to_customer'])
    if 'allow_customer_note' in data:
        item.allow_customer_note = bool(data['allow_customer_note'])

    attach_error = _apply_item_options(user, item, data)
    if attach_error:
        db.session.rollback()
        return jsonify({'error': attach_error}), 400

    item.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(user_id=user.user_id, restaurant_id=user.restaurant_id,
              action='UPDATE', entity_type='item_options', entity_id=item_id)
    return jsonify({'ok': True, 'item': serialize_item(item)})


@bp.route('/<int:item_id>', methods=['DELETE'])
@primary_user_required
def deactivate_item(item_id):
    user = get_current_user()
    item = RestaurantItem.query.get(item_id)
    if not item:
        return jsonify({'error': 'Item not found'}), 404
    if item.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this item'}), 403

    item.status = 'INACTIVE'
    item.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='DELETE',
        entity_type='item',
        entity_id=item.id
    )
    return jsonify({'ok': True})


@bp.route('/branch/<int:branch_id>/items', methods=['GET'])
@any_restaurant_user_required
def get_branch_items(branch_id):
    """Return the master items plus their availability for a specific branch."""
    user = get_current_user()
    if not branch_authorize(user, branch_id):
        return jsonify({'error': 'Unauthorized to view this branch'}), 403

    items = RestaurantItem.query.filter_by(
        restaurant_id=user.restaurant_id, status='ACTIVE'
    ).order_by(RestaurantItem.display_order).all()

    result = []
    for item in items:
        avail = BranchItemAvailability.query.filter_by(
            branch_id=branch_id, item_id=item.id
        ).first()
        result.append({
            **serialize_item(item),
            'is_available': avail.is_available if avail else True
        })
    return jsonify({'items': result})


@bp.route('/<int:item_id>/availability', methods=['POST'])
@branch_user_required
def set_item_availability(item_id):
    user = get_current_user()
    item = RestaurantItem.query.get(item_id)
    if not item or item.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Item not found'}), 404

    data = request.get_json(silent=True) or {}
    branch_id = data.get('branch_id')
    is_available = bool(data.get('is_available', True))
    if not branch_id:
        return jsonify({'error': 'branch_id is required'}), 400
    if not branch_authorize(user, branch_id):
        return jsonify({'error': 'Unauthorized to modify this branch'}), 403

    avail = BranchItemAvailability.query.filter_by(
        branch_id=branch_id, item_id=item_id
    ).first()
    if not avail:
        avail = BranchItemAvailability(
            branch_id=branch_id,
            item_id=item_id,
            is_available=is_available,
            created_by=user.username or 'system',
            updated_by=user.username or 'system'
        )
        db.session.add(avail)
    else:
        avail.is_available = is_available
        avail.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='UPDATE',
        entity_type='item_availability',
        entity_id=item_id,
        metadata_json={'branch_id': branch_id, 'is_available': is_available}
    )
    return jsonify({'ok': True})


@bp.route('/<int:item_id>/upload', methods=['POST'])
@any_restaurant_user_required
def upload_item_image(item_id):
    """Uploads a menu item image from the device.

    Files are stored under the project's uploads/ directory (one sub-folder per
    restaurant for isolation) and referenced from the item row. The existing
    image reference-string architecture is preserved; only the origin changes to
    a local, backend-served path instead of an external URL.
    """
    user = get_current_user()
    item = RestaurantItem.query.get(item_id)
    if not item:
        return jsonify({'error': 'Item not found'}), 404
    if item.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this item'}), 403

    if 'image' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    file = request.files['image']
    if not file or not file.filename:
        return jsonify({'error': 'No file provided'}), 400

    ext = (file.filename.rsplit('.', 1)[-1] if '.' in file.filename else '').lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return jsonify({'error': 'Image must be PNG, JPG, JPEG, GIF, or WEBP'}), 400

    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    upload_dir = os.path.join(project_root, 'uploads', str(user.restaurant_id))
    os.makedirs(upload_dir, exist_ok=True)
    stored_name = f'item_{item_id}_{uuid.uuid4().hex}.{ext}'
    full_path = os.path.join(upload_dir, secure_filename(stored_name))
    file.save(full_path)

    item.image = f'/uploads/{user.restaurant_id}/{stored_name}'
    item.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='UPDATE',
        entity_type='item_image',
        entity_id=item_id
    )
    return jsonify({'ok': True, 'item': serialize_item(item)})