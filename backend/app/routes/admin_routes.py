from datetime import datetime, timezone
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from app import db
from app.models import (
    Admin, Restaurant, User, UserBranch, Branch, RestaurantInfo, RestaurantCategory,
    RestaurantItem, BranchCategoryAvailability, BranchItemAvailability, RestaurantVat,
    CustomerOrder, CustomerOrderItem, RestaurantTable, OrderStatusHistory, CustomerSession,
    RestaurantHistory, UserHistory, UserBranchHistory, BranchHistory, CategoryHistory,
    ItemHistory, BranchCategoryAvailabilityHistory, BranchItemAvailabilityHistory,
    VatHistory, InfoHistory, TableHistory, OrderHistory, OrderItemHistory,
    # Phase 8 option tables (+ their archives) so restaurant deletion stays
    # atomic and complete.
    RestaurantSize, ItemSize, RestaurantAddOn, ItemAddOn, CustomerOrderItemAddOn,
    RestaurantSizeHistory, ItemSizeHistory, RestaurantAddOnHistory, ItemAddOnHistory,
    OrderItemAddOnHistory,
)
from app.auth import get_current_user
from app.auth.decorators import admin_required
from app.utils import log_audit
from app.validation import validate_password, validate_required, validate_username

bp = Blueprint('admin', __name__, url_prefix='/api/admin')


def serialize_admin(admin):
    return {
        'id': admin.id,
        'username': admin.username,
        'status': admin.status or 'ACTIVE',
        'created_at': admin.created_at.isoformat() if admin.created_at else None,
        'created_by': admin.created_by
    }


@bp.route('/admins', methods=['GET'])
@admin_required
def list_admins():
    admins = Admin.query.order_by(Admin.username).all()
    return jsonify({'admins': [serialize_admin(a) for a in admins]})


@bp.route('/admins', methods=['POST'])
@admin_required
def create_admin():
    current = get_current_user()
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400

    exists = Admin.query.filter_by(username=username).first()
    if exists:
        return jsonify({'error': 'Username already exists'}), 409

    status = (data.get('status') or 'ACTIVE').upper()
    if status not in ('ACTIVE', 'INACTIVE'):
        return jsonify({'error': 'Invalid status'}), 400

    admin = Admin(
        username=username,
        status=status,
        created_by=current.username or 'admin',
        updated_by=current.username or 'admin'
    )
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()

    log_audit(
        user_id=current.user_id,
        action='CREATE',
        entity_type='admin',
        entity_id=admin.id,
        metadata_json={'username': username}
    )
    return jsonify({'ok': True, 'admin': serialize_admin(admin)}), 201


@bp.route('/dashboard/stats', methods=['GET'])
@admin_required
def dashboard_stats():
    """Live PostgreSQL statistics for the admin dashboard cards."""
    from app.models import CustomerOrder, Branch, RestaurantCategory, RestaurantItem, Customer
    return jsonify({
        'stats': {
            'restaurants': Restaurant.query.count(),
            'admins': Admin.query.count(),
            # Restaurant (primary) users only — branch users, customers and
            # admins are NOT part of the Admin "Users" counter.
            'users': User.query.filter_by(role='PRIMARY_USER').count(),
            'customers': Customer.query.count(),
            'orders': CustomerOrder.query.count(),
            'branches': Branch.query.count()
        }
    })


@bp.route('/restaurants', methods=['GET'])
@admin_required
def list_all_restaurants():
    restaurants = Restaurant.query.order_by(Restaurant.restaurant_name).all()
    from app.models import Branch, RestaurantCategory, RestaurantItem, CustomerOrder
    result = []
    for r in restaurants:
        primary = User.query.filter_by(restaurant_id=r.id, role='PRIMARY_USER').first()
        result.append({
            'id': r.id,
            'restaurant_name': r.restaurant_name,
            'restaurant_name_ar': r.restaurant_name_ar,
            'restaurant_name_en': r.restaurant_name_en,
            'status': r.status,
            'primary_username': primary.username if primary else None,
            'user_count': User.query.filter_by(restaurant_id=r.id).count(),
            'branch_count': Branch.query.filter_by(restaurant_id=r.id).count(),
            'category_count': RestaurantCategory.query.filter_by(restaurant_id=r.id).count(),
            'item_count': RestaurantItem.query.filter_by(restaurant_id=r.id).count(),
            'order_count': CustomerOrder.query.filter_by(restaurant_id=r.id).count(),
            'created_at': r.created_at.isoformat() if r.created_at else None
        })
    return jsonify({'restaurants': result})


@bp.route('/restaurants/<int:restaurant_id>', methods=['GET'])
@admin_required
def restaurant_details(restaurant_id):
    """Full overview of one restaurant: info, users, branches, categories, items, VAT, orders."""
    from app.models import (
        Branch, RestaurantCategory, RestaurantItem, RestaurantVat,
        RestaurantInfo, CustomerOrder, UserBranch
    )
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant:
        return jsonify({'error': 'Restaurant not found'}), 404

    users = User.query.filter_by(restaurant_id=restaurant_id).all()
    users_result = []
    for u in users:
        links = UserBranch.query.filter_by(user_id=u.id).all()
        users_result.append({
            'id': u.id,
            'username': u.username,
            'role': u.role,
            'status': u.status,
            'branch_ids': [l.branch_id for l in links],
            'created_at': u.created_at.isoformat() if u.created_at else None,
            'created_by': u.created_by
        })

    branches = Branch.query.filter_by(restaurant_id=restaurant_id).all()
    categories = RestaurantCategory.query.filter_by(restaurant_id=restaurant_id).all()
    items = RestaurantItem.query.filter_by(restaurant_id=restaurant_id).all()
    orders = CustomerOrder.query.filter_by(restaurant_id=restaurant_id).order_by(
        CustomerOrder.id.desc()).limit(20).all()
    vat = RestaurantVat.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).order_by(RestaurantVat.id.desc()).first()
    info = RestaurantInfo.query.filter_by(restaurant_id=restaurant_id, branch_id=None).first()

    def branch_name(bid):
        b = Branch.query.get(bid)
        return b.branch_name if b else f'Branch {bid}'

    return jsonify({
        'restaurant': {
            'id': restaurant.id,
            'restaurant_name': restaurant.restaurant_name,
            'restaurant_name_ar': restaurant.restaurant_name_ar,
            'restaurant_name_en': restaurant.restaurant_name_en,
            'status': restaurant.status,
            'created_at': restaurant.created_at.isoformat() if restaurant.created_at else None,
            'created_by': restaurant.created_by
        },
        'info': {
            'address': info.address if info else None,
            'phone': info.phone if info else None,
            'whatsapp': info.whatsapp if info else None,
            'description': info.description if info else None,
            'description_ar': info.description_ar if info else None,
            'description_en': info.description_en if info else None,
            'opening_hours': info.opening_hours if info else None
        },
        'vat_percentage': float(vat.vat_percentage) if vat else 0,
        'stats': {
            'users': len(users),
            'branches': len(branches),
            'categories': len(categories),
            'items': len(items),
            'orders': CustomerOrder.query.filter_by(restaurant_id=restaurant_id).count()
        },
        'users': users_result,
        'branches': [{
            'id': b.id, 'branch_name': b.branch_name,
            'branch_name_ar': b.branch_name_ar, 'branch_name_en': b.branch_name_en,
            'branch_code': b.branch_code,
            'address': b.address, 'status': b.status
        } for b in branches],
        'categories': [{
            'id': c.id, 'category_name': c.category_name,
            'category_name_ar': c.category_name_ar, 'category_name_en': c.category_name_en,
            'status': c.status
        } for c in categories],
        'items': [{
            'id': i.id, 'item_name': i.item_name,
            'item_name_ar': i.item_name_ar, 'item_name_en': i.item_name_en,
            'price': float(i.price),
            'category_id': i.category_id, 'status': i.status
        } for i in items],
        'orders': [{
            'id': o.id, 'order_number': o.order_number, 'table_number': o.table_number,
            'total_after_vat': float(o.total_after_vat), 'status': o.status,
            'requested_at': o.requested_at.isoformat() if o.requested_at else None
        } for o in orders]
    })


@bp.route('/restaurants/<int:restaurant_id>', methods=['PUT'])
@admin_required
def admin_update_restaurant(restaurant_id):
    current = get_current_user()
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant:
        return jsonify({'error': 'Restaurant not found'}), 404

    data = request.get_json(silent=True) or {}
    # Bilingual name updates (Phase 7): the legacy column stays synced with _en.
    if 'restaurant_name_ar' in data or 'restaurant_name_en' in data:
        new_ar = (data.get('restaurant_name_ar') or restaurant.restaurant_name_ar or '').strip()
        new_en = (data.get('restaurant_name_en') or restaurant.restaurant_name_en or '').strip()
        if not new_ar or not new_en:
            return jsonify({'error': 'Restaurant name is required in both Arabic and English'}), 400
        restaurant.restaurant_name_ar = new_ar
        restaurant.restaurant_name_en = new_en
        restaurant.restaurant_name = new_en  # legacy sync
    if data.get('restaurant_name'):
        # Legacy single-language update keeps working (synced to both).
        restaurant.restaurant_name = data['restaurant_name'].strip()
        restaurant.restaurant_name_en = restaurant.restaurant_name
        restaurant.restaurant_name_ar = restaurant.restaurant_name
    if data.get('status'):
        restaurant.status = data['status'].upper()
    restaurant.updated_by = current.username or 'admin'
    db.session.commit()

    log_audit(
        user_id=current.user_id,
        restaurant_id=restaurant.id,
        action='UPDATE',
        entity_type='restaurant',
        entity_id=restaurant.id
    )
    return jsonify({'ok': True})


@bp.route('/users', methods=['GET'])
@admin_required
def list_all_users():
    """Restaurant (primary) users across all restaurants.

    Scope: returns PRIMARY restaurant-user accounts ONLY. Branch users,
    customers and admins are intentionally excluded — this feeds the Admin
    Panel /admin/users page, which is dedicated to restaurant users.
    """
    from app.models import UserBranch, Branch
    users = User.query.filter_by(role='PRIMARY_USER').order_by(
        User.restaurant_id, User.role).all()
    result = []
    for u in users:
        links = UserBranch.query.filter_by(user_id=u.id).all()
        branch_names = [Branch.query.get(l.branch_id).branch_name
                        for l in links if Branch.query.get(l.branch_id)]
        restaurant = Restaurant.query.get(u.restaurant_id)
        result.append({
            'id': u.id,
            'username': u.username,
            'role': u.role,
            'status': u.status,
            'restaurant_id': u.restaurant_id,
            'restaurant_name': restaurant.restaurant_name if restaurant else None,
            'restaurant_name_ar': restaurant.restaurant_name_ar if restaurant else None,
            'restaurant_name_en': restaurant.restaurant_name_en if restaurant else None,
            'branches': branch_names,
            'created_at': u.created_at.isoformat() if u.created_at else None,
            'created_by': u.created_by
        })
    return jsonify({'users': result})


@bp.route('/users/<int:user_id>', methods=['DELETE'])
@admin_required
def admin_delete_restaurant_user(user_id):
    """Admin deletes a restaurant user (primary or branch).

    Only the user account is removed — the restaurant, its branches, and other
    users are untouched. Branch assignment links are cleaned up first to keep
    foreign keys consistent. The primary user of a restaurant cannot be deleted
    because restaurants must always retain their primary owner account.
    """
    current = get_current_user()
    target = User.query.get(user_id)
    if not target:
        return jsonify({'error': 'User not found'}), 404

    # Keep every restaurant reachable: a restaurant must retain at least one
    # PRIMARY_USER account. Deleting the LAST primary user is refused; other
    # restaurant users (including additional primary users) can be deleted.
    if target.role == 'PRIMARY_USER':
        remaining_primary = User.query.filter(
            User.restaurant_id == target.restaurant_id,
            User.role == 'PRIMARY_USER',
            User.id != target.id
        ).count()
        if remaining_primary == 0:
            return jsonify({'error': 'Cannot delete the last primary user of a restaurant'}), 403

    UserBranch.query.filter_by(user_id=target.id).delete()
    db.session.delete(target)
    db.session.commit()

    log_audit(
        user_id=current.user_id,
        action='DELETE',
        entity_type='user',
        entity_id=user_id,
        metadata_json={'username': target.username}
    )
    return jsonify({'ok': True, 'message': 'User deleted successfully.'})


@bp.route('/orders', methods=['GET'])
@admin_required
def list_all_orders():
    """All customer orders across all restaurants."""
    from app.models import CustomerOrder
    orders = CustomerOrder.query.order_by(CustomerOrder.id.desc()).limit(200).all()
    return jsonify({'orders': [{
        'id': o.id,
        'order_number': o.order_number,
        'restaurant_id': o.restaurant_id,
        'branch_id': o.branch_id,
        'table_number': o.table_number,
        'total_after_vat': float(o.total_after_vat),
        'status': o.status,
        'requested_at': o.requested_at.isoformat() if o.requested_at else None
    } for o in orders]})


@bp.route('/restaurants/<int:restaurant_id>', methods=['POST'])
@admin_required
def admin_update_restaurant_details(restaurant_id):
    """Update restaurant name/status/info/VAT from the admin panel."""
    current = get_current_user()
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant:
        return jsonify({'error': 'Restaurant not found'}), 404

    data = request.get_json(silent=True) or {}
    if data.get('restaurant_name'):
        restaurant.restaurant_name = data['restaurant_name'].strip()
    if data.get('status'):
        restaurant.status = data['status'].upper()
    restaurant.updated_by = current.username or 'admin'

    from app.models import RestaurantInfo, RestaurantVat
    if any(k in data for k in ('address', 'phone', 'whatsapp', 'description',
                               'google_maps', 'opening_hours')):
        info = RestaurantInfo.query.filter_by(
            restaurant_id=restaurant_id, branch_id=None).first()
        if not info:
            info = RestaurantInfo(
                restaurant_id=restaurant_id,
                created_by=current.username or 'admin',
                updated_by=current.username or 'admin')
            db.session.add(info)
        for field in ('address', 'phone', 'whatsapp', 'description',
                      'google_maps', 'opening_hours'):
            if field in data:
                setattr(info, field, data[field] or None)
        info.updated_by = current.username or 'admin'

    if 'vat_percentage' in data and data['vat_percentage'] is not None:
        try:
            vat_value = float(data['vat_percentage'])
            RestaurantVat.query.filter(
                RestaurantVat.restaurant_id == restaurant_id,
                RestaurantVat.status == 'ACTIVE'
            ).update({RestaurantVat.status: 'INACTIVE'})
            vat = RestaurantVat(
                restaurant_id=restaurant_id,
                vat_percentage=vat_value,
                status='ACTIVE',
                created_by=current.username or 'admin',
                updated_by=current.username or 'admin')
            db.session.add(vat)
        except (TypeError, ValueError):
            pass

    db.session.commit()

    log_audit(
        user_id=current.user_id,
        restaurant_id=restaurant_id,
        action='UPDATE',
        entity_type='restaurant',
        entity_id=restaurant_id
    )
    return jsonify({'ok': True})


@bp.route('/restaurants/<int:restaurant_id>/users', methods=['POST'])
@admin_required
def admin_create_restaurant_user(restaurant_id):
    current = get_current_user()
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant:
        return jsonify({'error': 'Restaurant not found'}), 404

    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    role = (data.get('role') or 'PRIMARY_USER').upper()

    if role not in ('PRIMARY_USER', 'BRANCH_USER'):
        return jsonify({'error': 'Invalid role'}), 400
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    if not validate_username(username):
        return jsonify({'error': 'Username may only contain letters, numbers and underscores.'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400

    exists = User.query.filter_by(username=username).first()
    if exists:
        return jsonify({'error': 'Username already exists'}), 409

    # For branch users, validate the branch belongs to THIS restaurant BEFORE
    # creating the user — a bad branch must never leave a half-created user.
    branch_id = None
    if role == 'BRANCH_USER':
        raw_branch_id = data.get('branch_id')
        if raw_branch_id:
            try:
                branch_id = int(raw_branch_id)
            except (TypeError, ValueError):
                return jsonify({'error': 'Invalid branch id'}), 400
            from app.models import Branch
            branch = Branch.query.get(branch_id)
            if not branch or branch.restaurant_id != restaurant.id:
                return jsonify({'error': 'Branch does not belong to this restaurant'}), 400

    user = User(
        username=username,
        role=role,
        restaurant_id=restaurant.id,
        status='ACTIVE',
        created_by=current.username or 'admin',
        updated_by=current.username or 'admin'
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    # Link branch user to a branch of THIS restaurant (already validated above).
    if role == 'BRANCH_USER' and branch_id:
        from app.models import UserBranch
        link = UserBranch(
            user_id=user.id,
            restaurant_id=restaurant.id,
            branch_id=branch_id,
            created_by=current.username or 'admin',
            updated_by=current.username or 'admin'
        )
        db.session.add(link)
        db.session.commit()

    log_audit(
        user_id=current.user_id,
        restaurant_id=restaurant.id,
        action='CREATE',
        entity_type='user',
        entity_id=user.id
    )
    return jsonify({'ok': True, 'user': {'id': user.id, 'username': user.username, 'role': user.role}}), 201


@bp.route('/customers', methods=['GET'])
@admin_required
def list_customers():
    """Admin Customers page: customers with their order counts and restaurants."""
    from app.models import Customer, CustomerOrder
    customers = Customer.query.order_by(Customer.id.desc()).all()
    result = []
    for c in customers:
        orders = CustomerOrder.query.filter_by(customer_id=c.id).all()
        order_ids = [o.id for o in orders]
        # Restaurants where this customer placed orders (joined via order rows)
        restaurant_names = []
        seen = set()
        for o in orders:
            rid = o.restaurant_id
            if rid not in seen:
                seen.add(rid)
                r = Restaurant.query.get(rid)
                if r:
                    restaurant_names.append(r.restaurant_name)
        result.append({
            'id': c.id,
            'name': c.name,
            'username': c.username,
            'email': c.email,
            'phone': c.phone,
            'status': c.status,
            'order_count': len(orders),
            'restaurants': restaurant_names,
            'created_at': c.created_at.isoformat() if c.created_at else None,
            'last_order_id': order_ids[0] if (order_ids := sorted(order_ids)) else None
        })
    return jsonify({'customers': result})


@bp.route('/me/password', methods=['POST'])
@admin_required
def change_own_password():
    """Change the current admin's own password (validates current password)."""
    current = get_current_user()
    admin = Admin.query.get(current.user_id)
    if not admin:
        return jsonify({'error': 'Account not found'}), 404

    data = request.get_json(silent=True) or {}
    current_password = data.get('current_password') or ''
    new_password = data.get('new_password') or ''

    if not admin.check_password(current_password):
        return jsonify({'error': 'Current password is incorrect'}), 400
    if not new_password:
        return jsonify({'error': 'New password is required'}), 400

    errors = []
    validate_password(new_password, 'New password', errors)
    if errors:
        return jsonify({'error': errors[0]}), 400

    admin.set_password(new_password)
    admin.updated_by = current.username or 'admin'
    db.session.commit()

    log_audit(
        user_id=current.user_id,
        action='UPDATE',
        entity_type='admin_password',
        entity_id=admin.id
    )
    return jsonify({'ok': True, 'message': 'Password changed successfully.'})


@bp.route('/admins/<int:admin_id>/reset-password', methods=['POST'])
@admin_required
def reset_admin_password(admin_id):
    """Reset another admin's password to a NEW password supplied by the acting admin.

    The acting admin MUST supply a replacement password that passes the shared
    validation rules (8+ chars, 1 letter, 1 number). The old password can never
    be recovered — the target admin signs in with the new password directly.
    """
    current = get_current_user()
    target = Admin.query.get(admin_id)
    if not target:
        return jsonify({'error': 'Admin not found'}), 404
    if target.id == current.user_id:
        return jsonify({'error': 'Use Change Password to update your own password'}), 400

    data = request.get_json(silent=True) or {}
    new_password = data.get('new_password') or ''

    errors = []
    validate_required(new_password, 'New password', errors)
    validate_password(new_password, 'New password', errors)
    if errors:
        return jsonify({'error': errors[0]}), 400

    target.set_password(new_password)
    target.updated_by = current.username or 'admin'
    db.session.commit()

    log_audit(
        user_id=current.user_id,
        action='RESET_PASSWORD',
        entity_type='admin',
        entity_id=target.id
    )
    return jsonify({'ok': True, 'message': 'Password reset successfully.'})


# =====================================================================
# Restaurant deletion / archive (history-preserving)
# =====================================================================

def _copy_to_history(active, history_cls, mapping, deleted_at, deleted_by):
    """Create a history row from an active row, preserving original ids."""
    h = history_cls(deleted_at=deleted_at, deleted_by=deleted_by)
    for hist_col, act_col in mapping.items():
        setattr(h, hist_col, getattr(active, act_col))
    db.session.add(h)
    return h


def _iso(value):
    return value.isoformat() if value else None


@bp.route('/restaurants/<int:restaurant_id>', methods=['DELETE'])
@admin_required
def delete_restaurant(restaurant_id):
    """Archive a restaurant (and all related data) then remove it from the active tables.

    Single transaction: copy every related row into its *_history table (ids
    preserved), delete active rows child->parent, then commit. Rolls back on any error.
    """
    current = get_current_user()
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant:
        return jsonify({'error': 'Restaurant not found'}), 404

    deleted_at = datetime.now(timezone.utc)
    deleted_by = (current.username if current and current.username else 'admin')

    branch_ids = [b.id for b in Branch.query.filter_by(restaurant_id=restaurant_id).all()]
    order_ids = [o.id for o in CustomerOrder.query.filter_by(restaurant_id=restaurant_id).all()]

    try:
        # ---- 1. Copy related data into history tables (leaves first) ----
        for o in CustomerOrder.query.filter(CustomerOrder.id.in_(order_ids or [0])).all():
            _copy_to_history(o, OrderHistory, {
                'order_id': 'id', 'customer_id': 'customer_id', 'restaurant_id': 'restaurant_id',
                'branch_id': 'branch_id', 'table_number': 'table_number',
                'resource_id': 'resource_id', 'resource_type': 'resource_type',
                'resource_number': 'resource_number', 'subtotal_before_vat': 'subtotal_before_vat',
                'vat_percentage': 'vat_percentage', 'vat_amount': 'vat_amount',
                'total_after_vat': 'total_after_vat', 'status': 'status',
                'order_number': 'order_number', 'requested_at': 'requested_at',
                'accepted_at': 'accepted_at', 'ready_at': 'ready_at',
                'completed_at': 'completed_at', 'preparation_minutes': 'preparation_minutes',
                'created_at': 'created_at', 'updated_at': 'updated_at',
            }, deleted_at, deleted_by)
            for oi in (o.items or []):
                _copy_to_history(oi, OrderItemHistory, {
                    'order_item_id': 'id', 'order_id': 'order_id', 'item_id': 'item_id',
                    'item_name_snapshot': 'item_name_snapshot',
                    'item_price_snapshot': 'item_price_snapshot', 'quantity': 'quantity',
                    'subtotal': 'subtotal', 'created_at': 'created_at',
                    # Phase 8 option snapshots travel with the archived order.
                    'size_name_snapshot': 'size_name_snapshot',
                    'size_name_ar_snapshot': 'size_name_ar_snapshot',
                    'size_name_en_snapshot': 'size_name_en_snapshot',
                    'size_price_snapshot': 'size_price_snapshot',
                    'customer_note': 'customer_note',
                }, deleted_at, deleted_by)
                for ao in (oi.add_ons or []):
                    _copy_to_history(ao, OrderItemAddOnHistory, {
                        'order_item_add_on_id': 'id', 'order_item_id': 'order_item_id',
                        'add_on_id': 'add_on_id', 'name_snapshot': 'name_snapshot',
                        'name_ar_snapshot': 'name_ar_snapshot',
                        'name_en_snapshot': 'name_en_snapshot',
                        'price_snapshot': 'price_snapshot', 'created_at': 'created_at',
                    }, deleted_at, deleted_by)

        # Tables
        for t in RestaurantTable.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(t, TableHistory, {
                'table_id': 'id', 'restaurant_id': 'restaurant_id', 'branch_id': 'branch_id',
                'table_number': 'table_number', 'resource_type': 'resource_type',
                'resource_number': 'resource_number', 'status': 'status', 'occupancy': 'occupancy',
                'created_at': 'created_at', 'updated_at': 'updated_at',
                'created_by': 'created_by', 'updated_by': 'updated_by',
            }, deleted_at, deleted_by)

        # Branch availability (category + item)
        for a in BranchCategoryAvailability.query.filter(BranchCategoryAvailability.branch_id.in_(branch_ids or [0])).all():
            db.session.add(BranchCategoryAvailabilityHistory(
                restaurant_id=restaurant_id, branch_id=a.branch_id, category_id=a.category_id,
                is_available=a.is_available, deleted_at=deleted_at, deleted_by=deleted_by))
        for a in BranchItemAvailability.query.filter(BranchItemAvailability.branch_id.in_(branch_ids or [0])).all():
            db.session.add(BranchItemAvailabilityHistory(
                restaurant_id=restaurant_id, branch_id=a.branch_id, item_id=a.item_id,
                is_available=a.is_available, deleted_at=deleted_at, deleted_by=deleted_by))

        # Phase 8 option data (before items - the links reference them)
        restaurant_item_ids = [i.id for i in
                               RestaurantItem.query.filter_by(restaurant_id=restaurant_id).all()]
        for s in RestaurantSize.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(s, RestaurantSizeHistory, {
                'size_id': 'id', 'restaurant_id': 'restaurant_id',
                'name_ar': 'name_ar', 'name_en': 'name_en',
                'display_order': 'display_order', 'status': 'status',
                'created_at': 'created_at',
            }, deleted_at, deleted_by)
        for a in RestaurantAddOn.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(a, RestaurantAddOnHistory, {
                'add_on_id': 'id', 'restaurant_id': 'restaurant_id',
                'name_ar': 'name_ar', 'name_en': 'name_en',
                'description_ar': 'description_ar', 'description_en': 'description_en',
                'price': 'price', 'display_order': 'display_order', 'status': 'status',
                'created_at': 'created_at',
            }, deleted_at, deleted_by)
        for link in ItemSize.query.filter(ItemSize.item_id.in_(restaurant_item_ids or [0])).all():
            _copy_to_history(link, ItemSizeHistory, {
                'item_size_id': 'id', 'item_id': 'item_id', 'size_id': 'size_id',
                'price': 'price', 'display_order': 'display_order', 'status': 'status',
                'created_at': 'created_at',
            }, deleted_at, deleted_by)
        for link in ItemAddOn.query.filter(ItemAddOn.item_id.in_(restaurant_item_ids or [0])).all():
            _copy_to_history(link, ItemAddOnHistory, {
                'item_add_on_id': 'id', 'item_id': 'item_id', 'add_on_id': 'add_on_id',
                'display_order': 'display_order', 'status': 'status', 'created_at': 'created_at',
            }, deleted_at, deleted_by)

        # Items (before categories - they reference categories)
        for it in RestaurantItem.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(it, ItemHistory, {
                'item_id': 'id', 'restaurant_id': 'restaurant_id', 'category_id': 'category_id',
                'item_name': 'item_name',
                'item_name_ar': 'item_name_ar', 'item_name_en': 'item_name_en',
                'description': 'description',
                'description_ar': 'description_ar', 'description_en': 'description_en',
                'price': 'price',
                'image': 'image', 'status': 'status', 'display_order': 'display_order',
                'is_visible_to_customer': 'is_visible_to_customer',
                'allow_customer_note': 'allow_customer_note',
                'min_addons': 'min_addons', 'max_addons': 'max_addons',
                'created_at': 'created_at', 'updated_at': 'updated_at',
                'created_by': 'created_by', 'updated_by': 'updated_by',
            }, deleted_at, deleted_by)

        # Categories
        for c in RestaurantCategory.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(c, CategoryHistory, {
                'category_id': 'id', 'restaurant_id': 'restaurant_id',
                'category_name': 'category_name',
                'category_name_ar': 'category_name_ar',
                'category_name_en': 'category_name_en',
                'description': 'description',
                'display_order': 'display_order', 'status': 'status',
                'created_at': 'created_at', 'updated_at': 'updated_at',
                'created_by': 'created_by', 'updated_by': 'updated_by',
            }, deleted_at, deleted_by)

        # Info / VAT
        for info in RestaurantInfo.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(info, InfoHistory, {
                'info_id': 'id', 'restaurant_id': 'restaurant_id', 'branch_id': 'branch_id',
                'address': 'address', 'phone': 'phone', 'whatsapp': 'whatsapp',
                'description': 'description',
                'description_ar': 'description_ar', 'description_en': 'description_en',
                'google_maps': 'google_maps',
                'opening_hours': 'opening_hours', 'number_of_tables': 'number_of_tables',
                'created_at': 'created_at', 'updated_at': 'updated_at',
                'created_by': 'created_by', 'updated_by': 'updated_by',
            }, deleted_at, deleted_by)
        for vat in RestaurantVat.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(vat, VatHistory, {
                'vat_id': 'id', 'restaurant_id': 'restaurant_id',
                'vat_percentage': 'vat_percentage', 'status': 'status',
                'created_at': 'created_at', 'updated_at': 'updated_at',
                'created_by': 'created_by', 'updated_by': 'updated_by',
            }, deleted_at, deleted_by)

        # Branches
        for b in Branch.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(b, BranchHistory, {
                'branch_id': 'id', 'restaurant_id': 'restaurant_id',
                'branch_name': 'branch_name',
                'branch_name_ar': 'branch_name_ar', 'branch_name_en': 'branch_name_en',
                'branch_code': 'branch_code',
                'address': 'address', 'total_resources': 'total_resources', 'status': 'status',
                'created_at': 'created_at', 'updated_at': 'updated_at',
                'created_by': 'created_by', 'updated_by': 'updated_by',
            }, deleted_at, deleted_by)

        # Users (restaurant users / branch users) + their branch links
        for u in User.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(u, UserHistory, {
                'user_id': 'id', 'username': 'username', 'password_hash': 'password_hash',
                'role': 'role', 'restaurant_id': 'restaurant_id', 'status': 'status',
                'created_at': 'created_at', 'updated_at': 'updated_at',
                'created_by': 'created_by', 'updated_by': 'updated_by',
            }, deleted_at, deleted_by)
        for ub in UserBranch.query.filter_by(restaurant_id=restaurant_id).all():
            _copy_to_history(ub, UserBranchHistory, {
                'user_id': 'user_id', 'restaurant_id': 'restaurant_id',
                'branch_id': 'branch_id', 'created_at': 'created_at', 'updated_at': 'updated_at',
                'created_by': 'created_by', 'updated_by': 'updated_by',
            }, deleted_at, deleted_by)

        # Restaurant itself
        _copy_to_history(restaurant, RestaurantHistory, {
            'restaurant_id': 'id', 'restaurant_name': 'restaurant_name',
            'restaurant_name_ar': 'restaurant_name_ar',
            'restaurant_name_en': 'restaurant_name_en',
            'status': 'status',
            'created_at': 'created_at', 'updated_at': 'updated_at',
            'created_by': 'created_by', 'updated_by': 'updated_by',
        }, deleted_at, deleted_by)

        db.session.flush()

        # ---- 2. Delete active rows child -> parent ----
        if order_ids:
            OrderStatusHistory.query.filter(OrderStatusHistory.order_id.in_(order_ids)).delete(synchronize_session=False)
        for sess in CustomerSession.query.filter_by(restaurant_id=restaurant_id).all():
            db.session.delete(sess)
        for oi in CustomerOrderItem.query.filter(CustomerOrderItem.order_id.in_(order_ids or [0])).all():
            db.session.delete(oi)
        for o in CustomerOrder.query.filter(CustomerOrder.id.in_(order_ids or [0])).all():
            db.session.delete(o)
        for t in RestaurantTable.query.filter_by(restaurant_id=restaurant_id).all():
            db.session.delete(t)
        BranchItemAvailability.query.filter(BranchItemAvailability.branch_id.in_(branch_ids or [0])).delete(synchronize_session=False)
        BranchCategoryAvailability.query.filter(BranchCategoryAvailability.branch_id.in_(branch_ids or [0])).delete(synchronize_session=False)
        # Phase 8 option rows: deepest first, then items/categories.
        for oi in CustomerOrderItem.query.filter(CustomerOrderItem.order_id.in_(order_ids or [0])).all():
            for ao in (oi.add_ons or []):
                db.session.delete(ao)
        ItemSize.query.filter(ItemSize.item_id.in_(restaurant_item_ids or [0])).delete(synchronize_session=False)
        ItemAddOn.query.filter(ItemAddOn.item_id.in_(restaurant_item_ids or [0])).delete(synchronize_session=False)
        for it in RestaurantItem.query.filter_by(restaurant_id=restaurant_id).all():
            db.session.delete(it)
        for c in RestaurantCategory.query.filter_by(restaurant_id=restaurant_id).all():
            db.session.delete(c)
        for info in RestaurantInfo.query.filter_by(restaurant_id=restaurant_id).all():
            db.session.delete(info)
        for vat in RestaurantVat.query.filter_by(restaurant_id=restaurant_id).all():
            db.session.delete(vat)
        for ub in UserBranch.query.filter_by(restaurant_id=restaurant_id).all():
            db.session.delete(ub)
        for u in User.query.filter_by(restaurant_id=restaurant_id).all():
            db.session.delete(u)
        for b in Branch.query.filter_by(restaurant_id=restaurant_id).all():
            db.session.delete(b)
        # Phase 8: the option libraries hang off the restaurant itself.
        RestaurantSize.query.filter_by(restaurant_id=restaurant_id).delete(synchronize_session=False)
        RestaurantAddOn.query.filter_by(restaurant_id=restaurant_id).delete(synchronize_session=False)
        db.session.delete(restaurant)

        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    log_audit(
        user_id=current.user_id if current else None,
        action='DELETE_RESTAURANT',
        entity_type='restaurant',
        entity_id=restaurant_id
    )
    return jsonify({'ok': True, 'message': f'Restaurant "{restaurant.restaurant_name}" was archived and removed.'})


# =====================================================================
# Restaurants History (archived / deleted restaurants)
# =====================================================================

@bp.route('/restaurants/history', methods=['GET'])
@admin_required
def list_restaurant_history():
    """List all archived (deleted) restaurants."""
    rows = RestaurantHistory.query.order_by(RestaurantHistory.deleted_at.desc()).all()
    return jsonify({'restaurants': [{
        'id': r.restaurant_id,
        'restaurant_id': r.restaurant_id,
        'restaurant_name': r.restaurant_name,
        'restaurant_name_ar': r.restaurant_name_ar,
        'restaurant_name_en': r.restaurant_name_en,
        'status': r.status,
        'deleted_at': _iso(r.deleted_at),
        'deleted_by': r.deleted_by,
        'created_at': _iso(r.created_at),
    } for r in rows]})


@bp.route('/restaurants/history/<int:restaurant_id>', methods=['GET'])
@admin_required
def restaurant_history_details(restaurant_id):
    """Full archived snapshot of a deleted restaurant - history tables ONLY."""
    arch = RestaurantHistory.query.filter_by(restaurant_id=restaurant_id).first()
    if not arch:
        return jsonify({'error': 'Archived restaurant not found'}), 404

    users = UserHistory.query.filter_by(restaurant_id=restaurant_id).all()
    branches = BranchHistory.query.filter_by(restaurant_id=restaurant_id).all()
    categories = CategoryHistory.query.filter_by(restaurant_id=restaurant_id).all()
    items = ItemHistory.query.filter_by(restaurant_id=restaurant_id).all()
    info_rows = InfoHistory.query.filter_by(restaurant_id=restaurant_id).all()
    vat_rows = VatHistory.query.filter_by(restaurant_id=restaurant_id).all()
    tables = TableHistory.query.filter_by(restaurant_id=restaurant_id).all()
    user_branches = UserBranchHistory.query.filter_by(restaurant_id=restaurant_id).all()
    orders = OrderHistory.query.filter_by(restaurant_id=restaurant_id).all()

    order_ids = [o.order_id for o in orders]
    order_items = (OrderItemHistory.query.filter(OrderItemHistory.order_id.in_(order_ids or [0])).all()
                   if order_ids else [])

    return jsonify({
        'restaurant': {
            'id': arch.restaurant_id,
            'restaurant_id': arch.restaurant_id,
            'restaurant_name': arch.restaurant_name,
            'restaurant_name_ar': arch.restaurant_name_ar,
            'restaurant_name_en': arch.restaurant_name_en,
            'status': arch.status,
            'created_at': _iso(arch.created_at),
            'deleted_at': _iso(arch.deleted_at),
            'deleted_by': arch.deleted_by,
        },
        'users': [{
            'id': u.user_id, 'user_id': u.user_id, 'username': u.username, 'role': u.role,
            'status': u.status, 'created_at': _iso(u.created_at),
        } for u in users],
        'branches': [{
            'id': b.branch_id, 'branch_id': b.branch_id, 'branch_name': b.branch_name,
            'branch_name_ar': b.branch_name_ar, 'branch_name_en': b.branch_name_en,
            'branch_code': b.branch_code, 'address': b.address,
            'total_resources': b.total_resources, 'status': b.status,
        } for b in branches],
        'categories': [{
            'id': c.category_id, 'category_id': c.category_id, 'category_name': c.category_name,
            'category_name_ar': c.category_name_ar, 'category_name_en': c.category_name_en,
            'description': c.description, 'display_order': c.display_order, 'status': c.status,
        } for c in categories],
        'items': [{
            'id': it.item_id, 'item_id': it.item_id, 'category_id': it.category_id,
            'item_name': it.item_name,
            'item_name_ar': it.item_name_ar, 'item_name_en': it.item_name_en,
            'description': it.description,
            'description_ar': it.description_ar, 'description_en': it.description_en,
            'price': it.price,
            'image': it.image, 'status': it.status, 'display_order': it.display_order,
        } for it in items],
        'info': [{
            'id': i.info_id, 'branch_id': i.branch_id, 'address': i.address, 'phone': i.phone,
            'whatsapp': i.whatsapp, 'description': i.description,
            'description_ar': i.description_ar, 'description_en': i.description_en,
            'google_maps': i.google_maps,
            'opening_hours': i.opening_hours, 'number_of_tables': i.number_of_tables,
        } for i in info_rows],
        'vat': [{
            'id': v.vat_id, 'vat_percentage': v.vat_percentage, 'status': v.status,
        } for v in vat_rows],
        'tables': [{
            'id': t.table_id, 'branch_id': t.branch_id, 'table_number': t.table_number,
            'resource_type': t.resource_type, 'resource_number': t.resource_number,
            'status': t.status,
        } for t in tables],
        'user_branches': [{
            'id': ub.id, 'user_id': ub.user_id, 'branch_id': ub.branch_id,
        } for ub in user_branches],
        'orders': [{
            'id': o.order_id, 'order_id': o.order_id, 'order_number': o.order_number,
            'branch_id': o.branch_id, 'table_number': o.table_number, 'status': o.status,
            'total_after_vat': o.total_after_vat, 'subtotal_before_vat': o.subtotal_before_vat,
            'vat_amount': o.vat_amount, 'vat_percentage': o.vat_percentage,
            'requested_at': _iso(o.requested_at), 'completed_at': _iso(o.completed_at),
        } for o in orders],
        'order_items': [{
            'id': oi.order_item_id, 'order_id': oi.order_id, 'item_id': oi.item_id,
            'item_name_snapshot': oi.item_name_snapshot, 'quantity': oi.quantity,
            'item_price_snapshot': oi.item_price_snapshot, 'subtotal': oi.subtotal,
        } for oi in order_items],
    })


# =====================================================================
# Completed orders for a single restaurant (admin view)
# =====================================================================

@bp.route('/restaurants/<int:restaurant_id>/completed-orders', methods=['GET'])
@admin_required
def restaurant_completed_orders(restaurant_id):
    """Completed orders for one restaurant only."""
    if not Restaurant.query.get(restaurant_id):
        return jsonify({'error': 'Restaurant not found'}), 404

    orders = CustomerOrder.query.filter_by(
        restaurant_id=restaurant_id, status='COMPLETED'
    ).order_by(CustomerOrder.completed_at.desc()).all()

    return jsonify({'orders': [{
        'id': o.id, 'order_number': o.order_number, 'branch_id': o.branch_id,
        'table_number': o.table_number, 'status': o.status,
        'subtotal_before_vat': o.subtotal_before_vat, 'vat_percentage': o.vat_percentage,
        'vat_amount': o.vat_amount, 'total_after_vat': o.total_after_vat,
        'requested_at': _iso(o.requested_at), 'completed_at': _iso(o.completed_at),
        'items': [{
            'id': oi.id, 'item_name_snapshot': oi.item_name_snapshot,
            'item_price_snapshot': oi.item_price_snapshot, 'quantity': oi.quantity,
            'subtotal': oi.subtotal,
        } for oi in (o.items or [])],
    } for o in orders]})
