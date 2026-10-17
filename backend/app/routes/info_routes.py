from flask import Blueprint, request, jsonify
from app import db
from app.models import RestaurantInfo, Restaurant
from app.auth import get_current_user
from app.auth.decorators import any_restaurant_user_required
from app.utils import log_audit

bp = Blueprint('info', __name__, url_prefix='/api/info')


def serialize_info(info):
    return {
        'id': info.id,
        'restaurant_id': info.restaurant_id,
        'branch_id': info.branch_id,
        'address': info.address,
        'phone': info.phone,
        'whatsapp': info.whatsapp,
        # Bilingual About text (Phase 7).
        'description': info.description,
        'description_ar': info.description_ar,
        'description_en': info.description_en,
        'google_maps': info.google_maps,
        'opening_hours': info.opening_hours,
        'number_of_tables': info.number_of_tables
    }


@bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
def get_info(restaurant_id):
    """
    Public: used by About Us with restaurant context.
    """
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant or restaurant.status != 'ACTIVE':
        return jsonify({'error': 'Restaurant not found'}), 404

    info = RestaurantInfo.query.filter_by(
        restaurant_id=restaurant_id, branch_id=None
    ).first()
    return jsonify({
        'restaurant_id': restaurant.id,
        'restaurant_name': restaurant.restaurant_name,
        'restaurant_name_ar': restaurant.restaurant_name_ar,
        'restaurant_name_en': restaurant.restaurant_name_en,
        'info': serialize_info(info) if info else None
    })


@bp.route('/restaurant/<int:restaurant_id>/branch/<int:branch_id>', methods=['GET'])
def get_branch_info(restaurant_id, branch_id):
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant or restaurant.status != 'ACTIVE':
        return jsonify({'error': 'Restaurant not found'}), 404

    info = RestaurantInfo.query.filter_by(
        restaurant_id=restaurant_id, branch_id=branch_id
    ).first()
    return jsonify({
        'restaurant_id': restaurant.id,
        'restaurant_name': restaurant.restaurant_name,
        'restaurant_name_ar': restaurant.restaurant_name_ar,
        'restaurant_name_en': restaurant.restaurant_name_en,
        'info': serialize_info(info) if info else None
    })


@bp.route('/restaurant/<int:restaurant_id>', methods=['POST', 'PUT'])
@any_restaurant_user_required
def upsert_info(restaurant_id):
    user = get_current_user()
    if user.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this restaurant info'}), 403

    data = request.get_json(silent=True) or {}
    branch_id = data.get('branch_id')

    info = RestaurantInfo.query.filter_by(
        restaurant_id=restaurant_id,
        branch_id=(branch_id if branch_id else None)
    ).first()

    if not info:
        info = RestaurantInfo(
            restaurant_id=restaurant_id,
            branch_id=branch_id,
            created_by=user.username or 'system',
            updated_by=user.username or 'system'
        )
        db.session.add(info)

    if 'address' in data:
        info.address = data.get('address') or None
    if 'phone' in data:
        info.phone = data.get('phone') or None
    if 'whatsapp' in data:
        info.whatsapp = data.get('whatsapp') or None
    if 'description' in data:
        # Legacy single-language update keeps working (synced to both).
        desc = data.get('description') or None
        info.description = desc
        info.description_en = desc
        info.description_ar = desc
    if 'description_ar' in data:
        info.description_ar = data.get('description_ar') or None
    if 'description_en' in data:
        info.description_en = data.get('description_en') or None
    # Keep the legacy column synced with the English value whenever a
    # bilingual pair is provided.
    if 'description_ar' in data or 'description_en' in data:
        info.description = info.description_en if info.description_en is not None \
            else info.description_ar
    if 'google_maps' in data:
        info.google_maps = data.get('google_maps') or None
    if 'opening_hours' in data:
        info.opening_hours = data.get('opening_hours') or None
    if 'number_of_tables' in data:
        try:
            info.number_of_tables = int(data['number_of_tables'])
        except (TypeError, ValueError):
            pass
    info.updated_by = user.username or 'system'

    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=restaurant_id,
        action='UPDATE',
        entity_type='restaurant_info',
        entity_id=info.id
    )
    return jsonify({'ok': True, 'info': serialize_info(info)})