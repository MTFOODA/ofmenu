from flask import Blueprint, request, jsonify
from app import db
from app.models import Branch, Restaurant
from app.auth import get_current_user
from app.auth.decorators import primary_user_required, any_restaurant_user_required
from app.utils import log_audit

bp = Blueprint('branches', __name__, url_prefix='/api/branches')


def serialize_branch(branch):
    return {
        'id': branch.id,
        'restaurant_id': branch.restaurant_id,
        # Bilingual business data (Phase 7).
        'branch_name': branch.branch_name,
        'branch_name_ar': branch.branch_name_ar,
        'branch_name_en': branch.branch_name_en,
        'branch_code': branch.branch_code,
        'address': branch.address,
        'status': branch.status,
        'total_resources': int(branch.total_resources or 0)
    }


@bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
def list_branches(restaurant_id):
    """
    Public for customer branch selection: only active branches.
    """
    branches = Branch.query.filter_by(restaurant_id=restaurant_id, status='ACTIVE').all()
    return jsonify({'branches': [serialize_branch(b) for b in branches]})


@bp.route('/<int:branch_id>', methods=['GET'])
def get_branch(branch_id):
    branch = Branch.query.get(branch_id)
    if not branch or branch.status != 'ACTIVE':
        return jsonify({'error': 'Branch not found'}), 404
    return jsonify({'branch': serialize_branch(branch)})


@bp.route('', methods=['POST'])
@primary_user_required
def create_branch():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    # Bilingual branch name: BOTH languages are required (Phase 7).
    branch_name_ar = (data.get('branch_name_ar') or '').strip()
    branch_name_en = (data.get('branch_name_en') or '').strip()
    branch_code = (data.get('branch_code') or '').strip()
    address = (data.get('address') or '').strip()

    if not branch_name_ar or not branch_name_en:
        return jsonify({'error': 'Branch name is required in both Arabic and English'}), 400

    try:
        total_resources = max(1, int(data.get('total_resources') or 0))
    except (TypeError, ValueError):
        return jsonify({'error': 'Resource total must be a whole number'}), 400

    branch = Branch(
        restaurant_id=user.restaurant_id,
        branch_name=branch_name_en,  # legacy column, synced with _en
        branch_name_ar=branch_name_ar,
        branch_name_en=branch_name_en,
        branch_code=branch_code,
        address=address,
        status='ACTIVE',
        total_resources=total_resources,
        created_by=user.username or 'system',
        updated_by=user.username or 'system'
    )
    db.session.add(branch)
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='CREATE',
        entity_type='branch',
        entity_id=branch.id
    )
    return jsonify({'ok': True, 'branch': serialize_branch(branch)}), 201


@bp.route('/<int:branch_id>', methods=['PUT'])
@primary_user_required
def update_branch(branch_id):
    user = get_current_user()
    branch = Branch.query.get(branch_id)
    if not branch:
        return jsonify({'error': 'Branch not found'}), 404
    if branch.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this branch'}), 403

    data = request.get_json(silent=True) or {}
    # Bilingual name updates (Phase 7): the legacy column stays synced with _en.
    if 'branch_name_ar' in data or 'branch_name_en' in data:
        new_ar = (data.get('branch_name_ar') or branch.branch_name_ar or '').strip()
        new_en = (data.get('branch_name_en') or branch.branch_name_en or '').strip()
        if not new_ar or not new_en:
            return jsonify({'error': 'Branch name is required in both Arabic and English'}), 400
        branch.branch_name_ar = new_ar
        branch.branch_name_en = new_en
        branch.branch_name = new_en  # legacy sync
    if data.get('branch_name'):
        # Legacy single-language update keeps working (synced to both).
        branch.branch_name = data['branch_name'].strip()
        branch.branch_name_en = branch.branch_name
        branch.branch_name_ar = branch.branch_name
    if 'branch_code' in data:
        branch.branch_code = (data['branch_code'] or '').strip()
    if 'address' in data:
        branch.address = (data['address'] or '').strip()
    if 'status' in data:
        branch.status = data['status'].upper()
    if 'total_resources' in data:
        try:
            new_total = max(1, int(data['total_resources']))
        except (TypeError, ValueError):
            return jsonify({'error': 'Resource total must be a whole number'}), 400
        # The total is an ALLOCATION CAP, not a table count. Reject lowering it
        # below the number of resources the branch user has already configured.
        from app.models import RestaurantTable
        configured = RestaurantTable.query.filter_by(
            branch_id=branch.id, status='ACTIVE'
        ).count()
        if new_total < configured:
            return jsonify({
                'error': f'Cannot set total resources to {new_total}: this branch '
                         f'already has {configured} configured resources. '
                         'Reduce the configuration first.'
            }), 400
        branch.total_resources = new_total
    branch.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='UPDATE',
        entity_type='branch',
        entity_id=branch.id
    )
    return jsonify({'ok': True, 'branch': serialize_branch(branch)})