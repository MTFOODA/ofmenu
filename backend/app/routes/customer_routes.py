from flask import Blueprint, request, jsonify
from app import db
from app.models import Customer, RestaurantTable, Branch, Restaurant
from app.auth import get_current_user
from app.auth.decorators import customer_required

bp = Blueprint('customer', __name__, url_prefix='/api/customer')


@bp.route('/profile', methods=['GET'])
@customer_required
def profile():
    user = get_current_user()
    customer = Customer.query.get(user.user_id)
    if not customer:
        return jsonify({'error': 'Customer not found'}), 404
    return jsonify({
        'customer': {
            'id': customer.id,
            'name': customer.name,
            'email': customer.email,
            'phone': customer.phone,
            'created_at': customer.created_at.isoformat() if customer.created_at else None
        }
    })


@bp.route('/profile', methods=['PUT'])
@customer_required
def update_profile():
    user = get_current_user()
    customer = Customer.query.get(user.user_id)
    if not customer:
        return jsonify({'error': 'Customer not found'}), 404

    data = request.get_json(silent=True) or {}
    if data.get('name'):
        customer.name = data['name'].strip()
    if data.get('phone'):
        customer.phone = data['phone'].strip()
    db.session.commit()
    return jsonify({'ok': True})


@bp.route('/tables/<int:branch_id>', methods=['GET'])
def branch_tables(branch_id):
    """
    Public: list active tables for a branch (used by customer cart/order page).
    """
    branch = Branch.query.get(branch_id)
    if not branch or branch.status != 'ACTIVE':
        return jsonify({'error': 'Branch not found'}), 404

    tables = RestaurantTable.query.filter_by(
        branch_id=branch_id, status='ACTIVE'
    ).order_by(RestaurantTable.table_number).all()
    return jsonify({'tables': [
        {
            'id': t.id,
            'resource_id': t.id,
            'table_number': t.table_number,
            'resource_type': t.resource_type or ('CHAIR' if (t.table_number or '').lower().startswith('chair') else 'TABLE'),
            'resource_number': int(''.join(ch for ch in (t.table_number or '') if ch.isdigit())) if ''.join(ch for ch in (t.table_number or '') if ch.isdigit()) else 0,
            'status': t.status,
            'occupancy': t.occupancy,
            'available': t.status == 'ACTIVE' and t.occupancy == 'AVAILABLE'
        } for t in tables
    ]})