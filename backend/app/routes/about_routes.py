from flask import Blueprint, jsonify
from app.models import Restaurant, RestaurantInfo, Branch

bp = Blueprint('about', __name__, url_prefix='/api/about')


@bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
def about_restaurant(restaurant_id):
    """
    Public About Us data for a restaurant (no auth required).
    Returns restaurant-specific data only.
    """
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant or restaurant.status != 'ACTIVE':
        return jsonify({'error': 'Restaurant not found'}), 404

    info = RestaurantInfo.query.filter_by(
        restaurant_id=restaurant_id, branch_id=None
    ).first()

    return jsonify({
        'restaurant': {
            'id': restaurant.id,
            'restaurant_name': restaurant.restaurant_name,
            'restaurant_name_ar': restaurant.restaurant_name_ar,
            'restaurant_name_en': restaurant.restaurant_name_en,
            'status': restaurant.status
        },
        'info': {
            'address': info.address if info else None,
            'phone': info.phone if info else None,
            'whatsapp': info.whatsapp if info else None,
            'description': info.description if info else None,
            'description_ar': info.description_ar if info else None,
            'description_en': info.description_en if info else None,
            'google_maps': info.google_maps if info else None,
            'opening_hours': info.opening_hours if info else None,
            'number_of_tables': info.number_of_tables if info else None
        }
    })


@bp.route('/branch/<int:branch_id>', methods=['GET'])
def about_branch(branch_id):
    """
    Get About Us data for a specific branch.
    """
    branch = Branch.query.get(branch_id)
    if not branch or branch.status != 'ACTIVE':
        return jsonify({'error': 'Branch not found'}), 404

    restaurant = Restaurant.query.get(branch.restaurant_id)
    info = RestaurantInfo.query.filter_by(
        restaurant_id=branch.restaurant_id, branch_id=branch_id
    ).first()

    return jsonify({
        'restaurant': {
            'id': restaurant.id if restaurant else None,
            'restaurant_name': restaurant.restaurant_name if restaurant else None,
            'restaurant_name_ar': restaurant.restaurant_name_ar if restaurant else None,
            'restaurant_name_en': restaurant.restaurant_name_en if restaurant else None
        },
        'branch': {
            'id': branch.id,
            'branch_name': branch.branch_name,
            'branch_name_ar': branch.branch_name_ar,
            'branch_name_en': branch.branch_name_en,
            'address': branch.address
        },
        'info': info
    })