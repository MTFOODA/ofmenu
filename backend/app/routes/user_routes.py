from flask import Blueprint, request, jsonify
from app import db
from app.models import User, UserBranch, Branch
from app.auth import get_current_user
from app.auth.decorators import primary_user_required, any_restaurant_user_required
from app.utils import log_audit
from app.validation import (
    validate_required,
    validate_password,
    validate_username,
    validate_english_text,
    validate_arabic_text,
)
import re

bp = Blueprint('users', __name__, url_prefix='/api/users')


def serialize_user(user):
    branches = UserBranch.query.filter_by(user_id=user.id).all()
    branch_names = []
    branch_ids = []
    for link in branches:
        branch = Branch.query.get(link.branch_id)
        branch_ids.append(link.branch_id)
        if branch:
            branch_names.append(branch.branch_name)
    return {
        'id': user.id,
        'username': user.username,
        'role': user.role,
        'restaurant_id': user.restaurant_id,
        'status': user.status,
        'branch_ids': branch_ids,
        'branch_names': branch_names,
        'branches': [{'id': bid, 'name': bname} for bid, bname in zip(branch_ids, branch_names)],
        'created_at': user.created_at.isoformat() if user.created_at else None
    }


@bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
@primary_user_required
def list_users(restaurant_id):
    user = get_current_user()
    if user.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized to view these users'}), 403

    users = User.query.filter_by(restaurant_id=restaurant_id).all()
    return jsonify({'users': [serialize_user(u) for u in users]})


@bp.route('', methods=['POST'])
@primary_user_required
def create_user():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    role = (data.get('role') or 'PRIMARY_USER').upper()

    errors = []
    if role not in ('PRIMARY_USER', 'BRANCH_USER'):
        errors.append('Invalid role')
    validate_required(username, 'Username', errors)
    validate_required(password, 'Password', errors)
    validate_password(password, 'Password', errors)
    # Username rule is centralized in app.validation: letters + digits + underscore.
    validate_username(username, 'Username', errors)

    if errors:
        return jsonify({'error': errors[0] if len(errors) == 1 else '; '.join(errors)}), 400

    exists = User.query.filter_by(username=username).first()
    if exists:
        return jsonify({'error': 'Username already exists'}), 409

    new_user = User(
        username=username,
        role=role,
        restaurant_id=user.restaurant_id,
        status='ACTIVE',
        created_by=user.username or 'system',
        updated_by=user.username or 'system'
    )
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.flush()

    if role == 'BRANCH_USER':
        branch_id = data.get('branch_id')
        if not branch_id:
            return jsonify({'error': 'branch_id is required for branch users'}), 400
        branch = Branch.query.get(branch_id)
        if not branch or branch.restaurant_id != user.restaurant_id:
            return jsonify({'error': 'Invalid branch'}), 400
        link = UserBranch(
            user_id=new_user.id,
            restaurant_id=user.restaurant_id,
            branch_id=branch_id,
            created_by=user.username or 'system',
            updated_by=user.username or 'system'
        )
        db.session.add(link)

    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='CREATE',
        entity_type='user',
        entity_id=new_user.id
    )
    return jsonify({'ok': True, 'user': serialize_user(new_user)}), 201


@bp.route('/<int:user_id>', methods=['PUT'])
@primary_user_required
def update_user(user_id):
    current = get_current_user()
    target = User.query.get(user_id)
    if not target:
        return jsonify({'error': 'User not found'}), 404
    if target.restaurant_id != current.restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this user'}), 403

    data = request.get_json(silent=True) or {}

    if 'status' in data:
        target.status = data['status'].upper()
    if data.get('password'):
        errors = []
        validate_password(data['password'], 'Password', errors)
        if errors:
            return jsonify({'error': errors[0]}), 400
        target.set_password(data['password'])

    # Allow primary user to update branch assignment
    if current.role == 'PRIMARY_USER' and target.role == 'BRANCH_USER' and 'branch_id' in data:
        UserBranch.query.filter_by(user_id=target.id).delete()
        branch_id = data['branch_id']
        if branch_id:
            branch = Branch.query.get(branch_id)
            if not branch or branch.restaurant_id != current.restaurant_id:
                return jsonify({'error': 'Invalid branch'}), 400
            link = UserBranch(
                user_id=target.id,
                restaurant_id=current.restaurant_id,
                branch_id=branch_id,
                created_by=current.username or 'system',
                updated_by=current.username or 'system'
            )
            db.session.add(link)

    target.updated_by = current.username or 'system'
    db.session.commit()

    log_audit(
        user_id=current.user_id,
        restaurant_id=current.restaurant_id,
        action='UPDATE',
        entity_type='user',
        entity_id=target.id
    )
    return jsonify({'ok': True, 'user': serialize_user(target)})


@bp.route('/<int:user_id>/reset-password', methods=['POST'])
@primary_user_required
def reset_user_password(user_id):
    """Reset a restaurant user's password. The acting primary user MUST supply
    the new password — a weak hard-coded temporary value is no longer
    accepted.

    The new password must meet the same rules as any password change:
    minimum 8 characters, at least one letter and at least one number."""
    current = get_current_user()
    target = User.query.get(user_id)
    if not target:
        return jsonify({'error': 'User not found'}), 404
    if target.restaurant_id != current.restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this user'}), 403

    data = request.get_json(silent=True) or {}
    new_password = data.get('new_password') or ''

    errors = []
    validate_required(new_password, 'New password', errors)
    validate_password(new_password, 'New password', errors)
    if errors:
        return jsonify({'error': errors[0]}), 400

    target.set_password(new_password)
    target.updated_by = current.username or 'system'
    db.session.commit()

    log_audit(
        user_id=current.user_id,
        restaurant_id=current.restaurant_id,
        action='RESET_PASSWORD',
        entity_type='user',
        entity_id=target.id
    )
    return jsonify({'ok': True, 'message': 'Password reset successfully.'})


@bp.route('/<int:user_id>', methods=['DELETE'])
@primary_user_required
def delete_user(user_id):
    """Delete a restaurant user. Only the primary user of the same restaurant can delete."""
    current = get_current_user()
    target = User.query.get(user_id)
    if not target:
        return jsonify({'error': 'User not found'}), 404
    if target.restaurant_id != current.restaurant_id:
        return jsonify({'error': 'Unauthorized to delete this user'}), 403
    if target.id == current.user_id:
        return jsonify({'error': 'You cannot delete your own account'}), 403
    if target.role == 'PRIMARY_USER':
        # A restaurant must always keep at least one primary user account.
        remaining_primary = User.query.filter(
            User.restaurant_id == target.restaurant_id,
            User.role == 'PRIMARY_USER',
            User.id != target.id
        ).count()
        if remaining_primary == 0:
            return jsonify({'error': 'Cannot delete the last primary user of the restaurant'}), 403

    # Clean up branch assignments
    UserBranch.query.filter_by(user_id=target.id).delete()

    db.session.delete(target)
    db.session.commit()

    log_audit(
        user_id=current.user_id,
        restaurant_id=current.restaurant_id,
        action='DELETE',
        entity_type='user',
        entity_id=user_id
    )
    return jsonify({'ok': True, 'message': 'User deleted successfully.'})


@bp.route('/me/password', methods=['POST'])
@any_restaurant_user_required
def change_my_password():
    """Change the authenticated restaurant/branch user's OWN password.

    Validates the current password, enforces the existing minimum-length rule,
    and hashes the new password with the same mechanism used at signup.
    """
    current = get_current_user()
    target = User.query.get(current.user_id)
    if not target:
        return jsonify({'error': 'Account not found'}), 404

    data = request.get_json(silent=True) or {}
    current_password = data.get('current_password') or ''
    new_password = data.get('new_password') or ''
    confirm_password = data.get('confirm_password') or ''

    if not target.check_password(current_password):
        return jsonify({'error': 'Current password is incorrect'}), 400
    if not new_password:
        return jsonify({'error': 'New password is required'}), 400
    if len(new_password) < 6:
        return jsonify({'error': 'New password must be at least 6 characters'}), 400
    if new_password != confirm_password:
        return jsonify({'error': 'New password and confirmation do not match'}), 400

    target.set_password(new_password)
    target.updated_by = target.username or 'system'
    db.session.commit()

    log_audit(
        user_id=current.user_id,
        restaurant_id=current.restaurant_id,
        action='UPDATE',
        entity_type='own_password',
        entity_id=target.id
    )
    return jsonify({'ok': True, 'message': 'Password changed successfully.'})


@bp.route('/restaurant/<int:restaurant_id>/branch-users', methods=['GET'])
@primary_user_required
def list_branch_users(restaurant_id):
    """List only branch users for a restaurant."""
    current = get_current_user()
    if current.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized'}), 403

    users = User.query.filter_by(
        restaurant_id=restaurant_id, role='BRANCH_USER'
    ).all()
    return jsonify({'users': [serialize_user(u) for u in users]})


@bp.route('/restaurant/<int:restaurant_id>/primary-users', methods=['GET'])
@primary_user_required
def list_primary_users(restaurant_id):
    """List only primary users for a restaurant."""
    current = get_current_user()
    if current.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized'}), 403

    users = User.query.filter_by(
        restaurant_id=restaurant_id, role='PRIMARY_USER'
    ).all()
    return jsonify({'users': [serialize_user(u) for u in users]})