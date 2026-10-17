from flask import Blueprint, request, jsonify
from app import db
from app.models import RestaurantVat
from app.auth import get_current_user
from app.auth.decorators import primary_user_required
from app.utils import log_audit

bp = Blueprint('vat', __name__, url_prefix='/api/vat')


def serialize_vat(vat):
    return {
        'id': vat.id,
        'restaurant_id': vat.restaurant_id,
        'vat_percentage': float(vat.vat_percentage),
        'status': vat.status
    }


@bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
def get_vat(restaurant_id):
    """
    Public: restaurant VAT needed by customer order flow.
    """
    vat = RestaurantVat.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).order_by(RestaurantVat.id.desc()).first()
    if not vat:
        return jsonify({'restaurant_id': restaurant_id, 'vat_percentage': 0})
    return jsonify(serialize_vat(vat))


@bp.route('/restaurant/<int:restaurant_id>', methods=['POST'])
@primary_user_required
def upsert_vat(restaurant_id):
    user = get_current_user()
    if user.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this restaurant VAT'}), 403

    data = request.get_json(silent=True) or {}
    try:
        vat_percentage = float(data.get('vat_percentage', 0))
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid VAT percentage'}), 400

    vat = RestaurantVat(
        restaurant_id=restaurant_id,
        vat_percentage=vat_percentage,
        status='ACTIVE',
        created_by=user.username or 'system',
        updated_by=user.username or 'system'
    )
    db.session.add(vat)
    # Deactivate old VAT records
    RestaurantVat.query.filter(
        RestaurantVat.restaurant_id == restaurant_id,
        RestaurantVat.status == 'ACTIVE'
    ).update({RestaurantVat.status: 'INACTIVE', RestaurantVat.updated_by: user.username or 'system'})
    vat.status = 'ACTIVE'
    db.session.add(vat)
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=restaurant_id,
        action='UPDATE',
        entity_type='vat',
        entity_id=vat.id,
        metadata_json={'vat_percentage': vat_percentage}
    )
    return jsonify({'ok': True, 'vat': serialize_vat(vat)})