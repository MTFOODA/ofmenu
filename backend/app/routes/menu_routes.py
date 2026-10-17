from flask import Blueprint, request, jsonify
from app.models import (
    Restaurant, Branch, RestaurantCategory, RestaurantItem,
    BranchCategoryAvailability, BranchItemAvailability, RestaurantVat, RestaurantInfo
)
from app.auth import get_current_user
from app.routes.category_routes import branch_authorize
from app.routes.item_options import (
    serialize_item_size, serialize_item_add_on, add_on_limits,
    active_item_sizes, active_item_add_ons,
)

bp = Blueprint('menu', __name__, url_prefix='/api/menu')


def _build_branch_menu(restaurant_id, branch_id):
    """Shared menu payload builder used by the public customer endpoint and the
    branch-user preview endpoint so the preview is pixel-identical to the real menu."""
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant or restaurant.status != 'ACTIVE':
        return None, 'Restaurant not found'

    from app.models import Branch
    branch = Branch.query.get(branch_id)
    if not branch or branch.restaurant_id != restaurant_id or branch.status != 'ACTIVE':
        return None, 'Branch not found'

    # Categories available at this branch
    all_categories = RestaurantCategory.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).order_by(RestaurantCategory.display_order).all()

    categories_result = []
    for cat in all_categories:
        # Check category availability at this branch - default to True if no record exists
        avail = BranchCategoryAvailability.query.filter_by(
            branch_id=branch_id, category_id=cat.id
        ).first()
        is_available = avail.is_available if avail else True
        if not is_available:
            continue

        # Items in this category available at this branch
        items_result = []
        items = RestaurantItem.query.filter_by(
            restaurant_id=restaurant_id, category_id=cat.id, status='ACTIVE'
        ).order_by(RestaurantItem.display_order).all()
        for item in items:
            # Check item availability at this branch - default to True if no record exists
            item_avail = BranchItemAvailability.query.filter_by(
                branch_id=branch_id, item_id=item.id
            ).first()
            item_is_available = item_avail.is_available if item_avail else True
            if not item_is_available:
                continue

            # Phase 8: an item the owner hid from customers must not appear in
            # the customer menu. Restaurant/admin views are unaffected because
            # they read /api/items, which ignores this flag.
            if not item.is_visible_to_customer:
                continue

            items_result.append({
                'id': item.id,
                # Bilingual business data (Phase 7): both languages exposed,
                # the customer's language preference picks the displayed one.
                'item_name': item.item_name,
                'item_name_ar': item.item_name_ar,
                'item_name_en': item.item_name_en,
                'description': item.description,
                'description_ar': item.description_ar,
                'description_en': item.description_en,
                'price': float(item.price),
                'image': item.image,
                # --- Customer-configurable options (Phase 8) ---
                # Bilingual size/add-on names are sent for BOTH languages so
                # the UI renders the right one instead of hardcoding a language.
                'sizes': [serialize_item_size(l) for l in active_item_sizes(item)],
                'add_ons': [serialize_item_add_on(l) for l in active_item_add_ons(item)],
                **add_on_limits(item),
            })

                # Only include categories that have at least one available item
        if items_result:
            categories_result.append({
                'id': cat.id,
                'category_name': cat.category_name,
                'category_name_ar': cat.category_name_ar,
                'category_name_en': cat.category_name_en,
                'items': items_result
            })

    # VAT
    vat = RestaurantVat.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).order_by(RestaurantVat.id.desc()).first()
    vat_percentage = float(vat.vat_percentage) if vat else 0

    # Restaurant info for About Us
    info = RestaurantInfo.query.filter_by(
        restaurant_id=restaurant_id, branch_id=None
    ).first()

    return {
        'restaurant': {
            'id': restaurant.id,
            'restaurant_name': restaurant.restaurant_name,
            'restaurant_name_ar': restaurant.restaurant_name_ar,
            'restaurant_name_en': restaurant.restaurant_name_en
        },
        'branch': {
            'id': branch.id,
            'branch_name': branch.branch_name,
            'branch_name_ar': branch.branch_name_ar,
            'branch_name_en': branch.branch_name_en,
            'address': branch.address
        },
        'categories': categories_result,
        'vat_percentage': vat_percentage,
        'info': {
            'description': info.description if info else None,
            'description_ar': info.description_ar if info else None,
            'description_en': info.description_en if info else None,
            'address': info.address if info else None,
            'phone': info.phone if info else None,
            'whatsapp': info.whatsapp if info else None,
            'google_maps': info.google_maps if info else None,
            'opening_hours': info.opening_hours if info else None
        }
    }, None


@bp.route('/restaurant/<int:restaurant_id>/branch/<int:branch_id>', methods=['GET'])
def get_branch_menu(restaurant_id, branch_id):
    """
    Public customer-facing menu for a selected restaurant + branch.
    Returns only categories and items available at that branch.
    """
    payload, error = _build_branch_menu(restaurant_id, branch_id)
    if error:
        return jsonify({'error': error}), 404
    return jsonify(payload)


@bp.route('/preview/restaurant/<int:restaurant_id>/branch/<int:branch_id>', methods=['GET'])
def preview_branch_menu(restaurant_id, branch_id):
    """
    Branch-user menu preview: lets branch staff verify exactly how the
    customer-facing menu looks WITHOUT creating a customer session or logging
    them in as a customer.

    Backend-enforced:
      - caller must be an authenticated BRANCH_USER
      - they may only preview a branch in their own restaurant
      - they may only preview a branch they are assigned to
    """
    user = get_current_user()
    if not user or user.user_type != 'restaurant_user' or user.role != 'BRANCH_USER':
        return jsonify({'error': 'Branch user access required'}), 403

    branch = Branch.query.get(branch_id)
    if not branch or branch.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to preview this branch'}), 403

    if not branch_authorize(user, branch_id):
        return jsonify({'error': 'Unauthorized to preview this branch'}), 403

    payload, error = _build_branch_menu(restaurant_id, branch_id)
    if error:
        return jsonify({'error': error}), 404
    payload['preview'] = True
    return jsonify(payload)