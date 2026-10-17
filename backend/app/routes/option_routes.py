"""Restaurant-user CRUD for the reusable size and add-on libraries.

Two blueprints, matching the existing one-resource-per-file route style:
  sizes  -> /api/sizes     (restaurant-owned bilingual sizes)
  addons -> /api/addons    (restaurant-owned bilingual add-ons)

Every write is scoped to the caller's own restaurant (taken from the session,
never from the request body) so one restaurant can never touch another's
options.
"""
from flask import Blueprint, request, jsonify
from app import db
from app.models import RestaurantSize, RestaurantAddOn
from app.auth import get_current_user
from app.auth.decorators import primary_user_required
from app.utils import log_audit
from app.routes.item_options import serialize_size, serialize_add_on

sizes_bp = Blueprint('sizes', __name__, url_prefix='/api/sizes')
addons_bp = Blueprint('addons', __name__, url_prefix='/api/addons')


def _actor(user):
    return user.username or 'system'


def _to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


# =====================================================================
# SIZES
# =====================================================================

@sizes_bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
@primary_user_required
def list_sizes(restaurant_id):
    """All sizes of the caller's restaurant (ACTIVE only by default)."""
    user = get_current_user()
    if restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized'}), 403
    include_inactive = request.args.get('include_inactive') in ('1', 'true', 'True')
    q = RestaurantSize.query.filter_by(restaurant_id=user.restaurant_id)
    if not include_inactive:
        q = q.filter_by(status='ACTIVE')
    rows = q.order_by(RestaurantSize.display_order, RestaurantSize.id).all()
    return jsonify({'sizes': [serialize_size(s) for s in rows]})


@sizes_bp.route('', methods=['POST'])
@primary_user_required
def create_size():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    # Bilingual names are REQUIRED for both languages - never a silent fallback.
    name_ar = (data.get('name_ar') or '').strip()
    name_en = (data.get('name_en') or '').strip()
    if not name_ar or not name_en:
        return jsonify({'error': 'Size name is required in both Arabic and English'}), 400

    dup = RestaurantSize.query.filter_by(
        restaurant_id=user.restaurant_id, name_ar=name_ar, name_en=name_en
    ).first()
    if dup:
        return jsonify({'error': 'This size already exists for your restaurant'}), 400

    size = RestaurantSize(
        restaurant_id=user.restaurant_id,
        name_ar=name_ar,
        name_en=name_en,
        display_order=_to_int(data.get('display_order'), 0),
        status='ACTIVE',
        created_by=_actor(user),
        updated_by=_actor(user),
    )
    db.session.add(size)
    db.session.commit()

    log_audit(user_id=user.user_id, restaurant_id=user.restaurant_id,
              action='CREATE', entity_type='size', entity_id=size.id)
    return jsonify({'ok': True, 'size': serialize_size(size)}), 201


@sizes_bp.route('/<int:size_id>', methods=['PUT'])
@primary_user_required
def update_size(size_id):
    user = get_current_user()
    size = RestaurantSize.query.get(size_id)
    if not size or size.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Size not found'}), 404
    data = request.get_json(silent=True) or {}

    if 'name_ar' in data or 'name_en' in data:
        new_ar = (data.get('name_ar') or size.name_ar or '').strip()
        new_en = (data.get('name_en') or size.name_en or '').strip()
        if not new_ar or not new_en:
            return jsonify({'error': 'Size name is required in both Arabic and English'}), 400
        size.name_ar, size.name_en = new_ar, new_en
    if 'display_order' in data:
        size.display_order = _to_int(data['display_order'], 0)
    if 'status' in data:
        status = str(data['status']).upper()
        if status not in ('ACTIVE', 'INACTIVE'):
            return jsonify({'error': 'Status must be ACTIVE or INACTIVE'}), 400
        size.status = status
    size.updated_by = _actor(user)
    db.session.commit()

    log_audit(user_id=user.user_id, restaurant_id=user.restaurant_id,
              action='UPDATE', entity_type='size', entity_id=size.id)
    return jsonify({'ok': True, 'size': serialize_size(size)})


@sizes_bp.route('/<int:size_id>', methods=['DELETE'])
@primary_user_required
def delete_size(size_id):
    """Deactivate a size.

    Soft delete: existing item links and past order snapshots keep working, so
    historical orders are never broken by removing a size.
    """
    user = get_current_user()
    size = RestaurantSize.query.get(size_id)
    if not size or size.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Size not found'}), 404
    size.status = 'INACTIVE'
    size.updated_by = _actor(user)
    db.session.commit()

    log_audit(user_id=user.user_id, restaurant_id=user.restaurant_id,
              action='DELETE', entity_type='size', entity_id=size.id)
    return jsonify({'ok': True})


# =====================================================================
# ADD-ONS  (generic: sauces, extras, toppings - NOT a "sauce" table)
# =====================================================================

@addons_bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
@primary_user_required
def list_add_ons(restaurant_id):
    user = get_current_user()
    if restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized'}), 403
    include_inactive = request.args.get('include_inactive') in ('1', 'true', 'True')
    q = RestaurantAddOn.query.filter_by(restaurant_id=user.restaurant_id)
    if not include_inactive:
        q = q.filter_by(status='ACTIVE')
    rows = q.order_by(RestaurantAddOn.display_order, RestaurantAddOn.id).all()
    return jsonify({'add_ons': [serialize_add_on(a) for a in rows]})


@addons_bp.route('', methods=['POST'])
@primary_user_required
def create_add_on():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    name_ar = (data.get('name_ar') or '').strip()
    name_en = (data.get('name_en') or '').strip()
    if not name_ar or not name_en:
        return jsonify({'error': 'Add-on name is required in both Arabic and English'}), 400

    description_ar = (data.get('description_ar') or '').strip() or None
    description_en = (data.get('description_en') or '').strip() or None
    if bool(description_ar) != bool(description_en):
        return jsonify({'error': 'Add-on description must be provided in both Arabic and English'}), 400

    dup = RestaurantAddOn.query.filter_by(
        restaurant_id=user.restaurant_id, name_ar=name_ar, name_en=name_en
    ).first()
    if dup:
        return jsonify({'error': 'This add-on already exists for your restaurant'}), 400

    try:
        price = float(data.get('price') or 0)
    except (TypeError, ValueError):
        return jsonify({'error': 'Add-on price must be a number'}), 400
    if price < 0:
        return jsonify({'error': 'Add-on price cannot be negative'}), 400

    add_on = RestaurantAddOn(
        restaurant_id=user.restaurant_id,
        name_ar=name_ar,
        name_en=name_en,
        description_ar=description_ar,
        description_en=description_en,
        price=price,
        display_order=_to_int(data.get('display_order'), 0),
        status='ACTIVE',
        created_by=_actor(user),
        updated_by=_actor(user),
    )
    db.session.add(add_on)
    db.session.commit()

    log_audit(user_id=user.user_id, restaurant_id=user.restaurant_id,
              action='CREATE', entity_type='add_on', entity_id=add_on.id)
    return jsonify({'ok': True, 'add_on': serialize_add_on(add_on)}), 201


@addons_bp.route('/<int:add_on_id>', methods=['PUT'])
@primary_user_required
def update_add_on(add_on_id):
    user = get_current_user()
    add_on = RestaurantAddOn.query.get(add_on_id)
    if not add_on or add_on.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Add-on not found'}), 404
    data = request.get_json(silent=True) or {}

    if 'name_ar' in data or 'name_en' in data:
        new_ar = (data.get('name_ar') or add_on.name_ar or '').strip()
        new_en = (data.get('name_en') or add_on.name_en or '').strip()
        if not new_ar or not new_en:
            return jsonify({'error': 'Add-on name is required in both Arabic and English'}), 400
        add_on.name_ar, add_on.name_en = new_ar, new_en
    if 'description_ar' in data or 'description_en' in data:
        new_ar = (data.get('description_ar') or '').strip() or None
        new_en = (data.get('description_en') or '').strip() or None
        if bool(new_ar) != bool(new_en):
            return jsonify({'error': 'Add-on description must be provided in both Arabic and English'}), 400
        add_on.description_ar, add_on.description_en = new_ar, new_en
    if 'price' in data:
        try:
            price = float(data['price'] or 0)
        except (TypeError, ValueError):
            return jsonify({'error': 'Add-on price must be a number'}), 400
        if price < 0:
            return jsonify({'error': 'Add-on price cannot be negative'}), 400
        add_on.price = price
    if 'display_order' in data:
        add_on.display_order = _to_int(data['display_order'], 0)
    if 'status' in data:
        status = str(data['status']).upper()
        if status not in ('ACTIVE', 'INACTIVE'):
            return jsonify({'error': 'Status must be ACTIVE or INACTIVE'}), 400
        add_on.status = status
    add_on.updated_by = _actor(user)
    db.session.commit()

    log_audit(user_id=user.user_id, restaurant_id=user.restaurant_id,
              action='UPDATE', entity_type='add_on', entity_id=add_on.id)
    return jsonify({'ok': True, 'add_on': serialize_add_on(add_on)})


@addons_bp.route('/<int:add_on_id>', methods=['DELETE'])
@primary_user_required
def delete_add_on(add_on_id):
    """Deactivate an add-on. Past orders keep their price snapshot intact."""
    user = get_current_user()
    add_on = RestaurantAddOn.query.get(add_on_id)
    if not add_on or add_on.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Add-on not found'}), 404
    add_on.status = 'INACTIVE'
    add_on.updated_by = _actor(user)
    db.session.commit()

    log_audit(user_id=user.user_id, restaurant_id=user.restaurant_id,
              action='DELETE', entity_type='add_on', entity_id=add_on.id)
    return jsonify({'ok': True})
