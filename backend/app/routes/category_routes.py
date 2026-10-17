from flask import Blueprint, request, jsonify
from app import db
from app.models import (
    RestaurantCategory, RestaurantItem, BranchCategoryAvailability, BranchItemAvailability, Branch
)
from app.auth import get_current_user
from app.auth.decorators import primary_user_required, branch_user_required, any_restaurant_user_required
from app.utils import log_audit
from app.validation import (
    validate_required,
    validate_arabic_text,
    validate_english_text,
    validate_english_name,
    validate_either_language,
)
import re

bp = Blueprint('categories', __name__, url_prefix='/api/categories')


def serialize_category(category):
    return {
        'id': category.id,
        'restaurant_id': category.restaurant_id,
        # Bilingual business data (Phase 7).
        'category_name': category.category_name,
        'category_name_ar': category.category_name_ar,
        'category_name_en': category.category_name_en,
        'description': category.description,
        'display_order': category.display_order,
        'status': category.status
    }


@bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
def list_categories(restaurant_id):
    """
    Master categories for a restaurant (visible to restaurant staff).
    """
    categories = RestaurantCategory.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).order_by(RestaurantCategory.display_order).all()
    return jsonify({'categories': [serialize_category(c) for c in categories]})


@bp.route('', methods=['POST'])
@primary_user_required
def create_category():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    # Bilingual category name: BOTH languages are required (Phase 7).
    category_name_ar = (data.get('category_name_ar') or '').strip()
    category_name_en = (data.get('category_name_en') or '').strip()
    errors = []
    validate_required(category_name_ar, 'Arabic category name', errors)
    validate_required(category_name_en, 'English category name', errors)
    validate_arabic_text(category_name_ar, 'Arabic category name', errors)
    validate_english_name(category_name_en, 'English category name', errors)
    if errors:
        return jsonify({'error': errors[0]}), 400

    # Prevent duplicate category in same restaurant (checked in BOTH languages)
    like_exists = RestaurantCategory.query.filter(
        RestaurantCategory.restaurant_id == user.restaurant_id,
        RestaurantCategory.status == 'ACTIVE',
        db.or_(
            RestaurantCategory.category_name_ar == category_name_ar,
            RestaurantCategory.category_name_ar == category_name_en,
            RestaurantCategory.category_name_en == category_name_en,
            RestaurantCategory.category_name_en == category_name_ar
        )
    ).first()
    if like_exists:
        return jsonify({'error': 'Category already exists'}), 409

    category = RestaurantCategory(
        restaurant_id=user.restaurant_id,
        category_name=category_name_en,  # legacy column, synced with _en
        category_name_ar=category_name_ar,
        category_name_en=category_name_en,
        description=data.get('description') or None,
        display_order=0,
        status='ACTIVE',
        created_by=user.username or 'system',
        updated_by=user.username or 'system'
    )
    db.session.add(category)
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='CREATE',
        entity_type='category',
        entity_id=category.id
    )
    return jsonify({'ok': True, 'category': serialize_category(category)}), 201


@bp.route('/<int:category_id>', methods=['PUT'])
@any_restaurant_user_required
def update_category(category_id):
    user = get_current_user()
    category = RestaurantCategory.query.get(category_id)
    if not category:
        return jsonify({'error': 'Category not found'}), 404
    if category.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this category'}), 403

    data = request.get_json(silent=True) or {}
    # Bilingual name updates (Phase 7): the legacy column stays synced with _en.
    if 'category_name_ar' in data or 'category_name_en' in data:
        new_ar = (data.get('category_name_ar') or category.category_name_ar or '').strip()
        new_en = (data.get('category_name_en') or category.category_name_en or '').strip()
        errors = []
        validate_required(new_ar, 'Arabic category name', errors)
        validate_required(new_en, 'English category name', errors)
        validate_arabic_text(new_ar, 'Arabic category name', errors)
        validate_english_name(new_en, 'English category name', errors)
        if errors:
            return jsonify({'error': errors[0]}), 400
        category.category_name_ar = new_ar
        category.category_name_en = new_en
        category.category_name = new_en  # legacy sync
    if data.get('category_name'):
        # Legacy single-language update keeps working (synced to both), so the
        # value must be valid as EITHER Arabic or English.
        new_name = data['category_name'].strip()
        errors = []
        validate_required(new_name, 'Category name', errors)
        validate_either_language(new_name, 'Category name', errors,
                                 english_validator=validate_english_name)
        if errors:
            return jsonify({'error': errors[0]}), 400
        category.category_name = new_name
        category.category_name_en = new_name
        category.category_name_ar = new_name
    if 'description' in data:
        new_desc = data.get('description') or None
        if new_desc is not None:
            errors = []
            # Legacy single description (synced to both columns): valid as
            # EITHER language, never both at once.
            validate_either_language(new_desc, 'Description', errors)
            if errors:
                return jsonify({'error': errors[0]}), 400
        category.description = new_desc
    if 'display_order' in data:
        category.display_order = int(data.get('display_order', 0))
    if 'status' in data:
        category.status = data['status'].upper()
    category.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='UPDATE',
        entity_type='category',
        entity_id=category.id
    )
    return jsonify({'ok': True, 'category': serialize_category(category)})


@bp.route('/<int:category_id>', methods=['DELETE'])
@primary_user_required
def deactivate_category(category_id):
    user = get_current_user()
    category = RestaurantCategory.query.get(category_id)
    if not category:
        return jsonify({'error': 'Category not found'}), 404
    if category.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this category'}), 403

    # Deactivate categories and their items instead of physical delete
    category.status = 'INACTIVE'
    for item in RestaurantItem.query.filter_by(category_id=category.id).all():
        item.status = 'INACTIVE'
    category.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='DELETE',
        entity_type='category',
        entity_id=category.id
    )
    return jsonify({'ok': True})


def branch_authorize(user, branch_id):
    """Validate the current user can manage the given branch."""
    if user.restaurant_id is None:
        return False
    branch = Branch.query.get(branch_id)
    if not branch or branch.restaurant_id != user.restaurant_id:
        return False
    if user.role == 'BRANCH_USER':
        from app.models import UserBranch
        link = UserBranch.query.filter_by(user_id=user.user_id, branch_id=branch_id).first()
        return link is not None
    return True


@bp.route('/<int:category_id>/availability', methods=['GET'])
@branch_user_required
def get_category_availability(category_id):
    """List which branches have this category enabled."""
    user = get_current_user()
    category = RestaurantCategory.query.get(category_id)
    if not category or category.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Category not found'}), 404

    branches = Branch.query.filter_by(restaurant_id=user.restaurant_id, status='ACTIVE').all()
    result = []
    for branch in branches:
        avail = BranchCategoryAvailability.query.filter_by(
            branch_id=branch.id, category_id=category_id
        ).first()
        result.append({
            'branch_id': branch.id,
            'branch_name': branch.branch_name,
            'branch_name_ar': branch.branch_name_ar,
            'branch_name_en': branch.branch_name_en,
            'is_available': avail.is_available if avail else True
        })
    return jsonify({'availability': result})


@bp.route('/<int:category_id>/availability', methods=['POST'])
@branch_user_required
def set_category_availability(category_id):
    user = get_current_user()
    category = RestaurantCategory.query.get(category_id)
    if not category or category.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Category not found'}), 404

    data = request.get_json(silent=True) or {}
    branch_id = data.get('branch_id')
    is_available = bool(data.get('is_available', True))
    if not branch_id:
        return jsonify({'error': 'branch_id is required'}), 400
    if not branch_authorize(user, branch_id):
        return jsonify({'error': 'Unauthorized to modify this branch'}), 403

    avail = BranchCategoryAvailability.query.filter_by(
        branch_id=branch_id, category_id=category_id
    ).first()
    if not avail:
        avail = BranchCategoryAvailability(
            branch_id=branch_id,
            category_id=category_id,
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
        entity_type='category_availability',
        entity_id=category_id,
        metadata_json={'branch_id': branch_id, 'is_available': is_available}
    )
    return jsonify({'ok': True})