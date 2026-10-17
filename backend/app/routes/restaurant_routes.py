from flask import Blueprint, request, jsonify
from app import db
from app.models import Restaurant, Customer, CustomerOrder
from app.auth import get_current_user
from app.auth.decorators import admin_required, primary_user_required, any_restaurant_user_required
from app.utils import log_audit, get_branch_ids_for_user
from app.validation import (
    validate_required,
    validate_arabic_text,
    validate_english_text,
    validate_english_name,
    validate_either_language,
    validate_username,
    validate_password,
)
import re

bp = Blueprint('restaurants', __name__, url_prefix='/api/restaurants')


def serialize_restaurant(restaurant):
    return {
        'id': restaurant.id,
        # Bilingual business data (Phase 7): both languages always exposed,
        # the frontend picks the value matching the account's language.
        'restaurant_name': restaurant.restaurant_name,
        'restaurant_name_ar': restaurant.restaurant_name_ar,
        'restaurant_name_en': restaurant.restaurant_name_en,
        'status': restaurant.status,
        'created_at': restaurant.created_at.isoformat() if restaurant.created_at else None
    }


@bp.route('', methods=['GET'])
def list_restaurants():
    """
    Public: list active restaurants for the customer restaurant selection page.
    """
    restaurants = Restaurant.query.filter_by(status='ACTIVE').order_by(Restaurant.restaurant_name).all()
    return jsonify({'restaurants': [serialize_restaurant(r) for r in restaurants]})


@bp.route('/search', methods=['GET'])
def search_restaurants():
    q = (request.args.get('q') or '').strip()
    query = Restaurant.query.filter_by(status='ACTIVE')
    if q:
        # Bilingual search: match either the Arabic or the English name.
        like = f'%{q}%'
        query = query.filter(db.or_(
            Restaurant.restaurant_name.ilike(like),
            Restaurant.restaurant_name_ar.ilike(like),
            Restaurant.restaurant_name_en.ilike(like)
        ))
    restaurants = query.order_by(Restaurant.restaurant_name).all()
    return jsonify({'restaurants': [serialize_restaurant(r) for r in restaurants]})


@bp.route('/<int:restaurant_id>', methods=['GET'])
def get_restaurant(restaurant_id):
    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant or restaurant.status != 'ACTIVE':
        return jsonify({'error': 'Restaurant not found'}), 404
    return jsonify({'restaurant': serialize_restaurant(restaurant)})


@bp.route('', methods=['POST'])
@admin_required
def create_restaurant():
    """
    Admin creates a restaurant plus its primary user.
    """
    data = request.get_json(silent=True) or {}
    # Bilingual restaurant name: BOTH languages are required (Phase 7).
    restaurant_name_ar = (data.get('restaurant_name_ar') or '').strip()
    restaurant_name_en = (data.get('restaurant_name_en') or '').strip()
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    admin = get_current_user()

    errors = []
    validate_required(restaurant_name_ar, 'Arabic restaurant name', errors)
    validate_required(restaurant_name_en, 'English restaurant name', errors)
    validate_arabic_text(restaurant_name_ar, 'Arabic restaurant name', errors)
    validate_english_name(restaurant_name_en, 'English restaurant name', errors)
    validate_required(username, 'Username', errors)
    validate_username(username, 'Username', errors)
    validate_required(password, 'Password', errors)
    validate_password(password, 'Password', errors)
    # Username is a mixed alphanumeric identifier.
    if username and not re.match(r'^[A-Za-z0-9_]+$', username):
        errors.append('Username may only contain letters, numbers and underscores.')
    if errors:
        return jsonify({'error': errors[0]}), 400

    from app.models import User
    existing_user = User.query.filter_by(username=username).first()
    if existing_user:
        return jsonify({'error': 'Username already exists'}), 409

    restaurant = Restaurant(
        restaurant_name=restaurant_name_en,  # legacy column, synced with _en
        restaurant_name_ar=restaurant_name_ar,
        restaurant_name_en=restaurant_name_en,
        status='ACTIVE',
        created_by=admin.username or 'admin',
        updated_by=admin.username or 'admin'
    )
    db.session.add(restaurant)
    db.session.flush()

    primary_user = User(
        username=username,
        role='PRIMARY_USER',
        restaurant_id=restaurant.id,
        status='ACTIVE',
        created_by=admin.username or 'admin',
        updated_by=admin.username or 'admin'
    )
    primary_user.set_password(password)
    db.session.add(primary_user)

    # Optional restaurant information
    from app.models import RestaurantInfo, RestaurantVat
    info_description = data.get('description')
    if any(data.get(k) for k in ('address', 'phone', 'whatsapp', 'description',
                                 'google_maps', 'opening_hours')):
        info = RestaurantInfo(
            restaurant_id=restaurant.id,
            address=data.get('address') or None,
            phone=data.get('phone') or None,
            whatsapp=data.get('whatsapp') or None,
            description=info_description,  # legacy column, synced with _en
            description_en=info_description,
            description_ar=info_description,
            google_maps=data.get('google_maps') or None,
            opening_hours=data.get('opening_hours') or None,
            created_by=admin.username or 'admin',
            updated_by=admin.username or 'admin'
        )
        db.session.add(info)

    # Optional VAT
    if data.get('vat_percentage') is not None:
        try:
            vat = RestaurantVat(
                restaurant_id=restaurant.id,
                vat_percentage=float(data['vat_percentage']),
                status='ACTIVE',
                created_by=admin.username or 'admin',
                updated_by=admin.username or 'admin'
            )
            db.session.add(vat)
        except (TypeError, ValueError):
            pass

    db.session.commit()

    log_audit(
        user_id=admin.user_id,
        restaurant_id=restaurant.id,
        action='CREATE',
        entity_type='restaurant',
        entity_id=restaurant.id,
        metadata_json={'restaurant_name_ar': restaurant_name_ar,
                       'restaurant_name_en': restaurant_name_en}
    )

    return jsonify({
        'ok': True,
        'restaurant': serialize_restaurant(restaurant),
        'primary_user': {'username': username, 'role': 'PRIMARY_USER'}
    }), 201


@bp.route('/<int:restaurant_id>', methods=['PUT'])
@primary_user_required
def update_restaurant(restaurant_id):
    user = get_current_user()
    if user.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this restaurant'}), 403

    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant:
        return jsonify({'error': 'Restaurant not found'}), 404

    data = request.get_json(silent=True) or {}
    # Bilingual name updates (Phase 7): whenever either language is provided it
    # must not be blank; the legacy column stays synced with the English value.
    if 'restaurant_name_ar' in data or 'restaurant_name_en' in data:
        new_ar = (data.get('restaurant_name_ar') or restaurant.restaurant_name_ar or '').strip()
        new_en = (data.get('restaurant_name_en') or restaurant.restaurant_name_en or '').strip()
        errors = []
        validate_required(new_ar, 'Arabic restaurant name', errors)
        validate_required(new_en, 'English restaurant name', errors)
        validate_arabic_text(new_ar, 'Arabic restaurant name', errors)
        validate_english_name(new_en, 'English restaurant name', errors)
        if errors:
            return jsonify({'error': errors[0]}), 400
        restaurant.restaurant_name_ar = new_ar
        restaurant.restaurant_name_en = new_en
        restaurant.restaurant_name = new_en  # legacy sync
    if data.get('restaurant_name'):
        # Legacy single-language update keeps working (synced to both), so the
        # value must be valid as EITHER Arabic or English.
        new_name = data['restaurant_name'].strip()
        errors = []
        validate_required(new_name, 'Restaurant name', errors)
        validate_either_language(new_name, 'Restaurant name', errors,
                                 english_validator=validate_english_name)
        if errors:
            return jsonify({'error': errors[0]}), 400
        restaurant.restaurant_name = new_name
        restaurant.restaurant_name_en = new_name
        restaurant.restaurant_name_ar = new_name
    if data.get('status'):
        restaurant.status = data['status'].upper()
    restaurant.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=restaurant.id,
        action='UPDATE',
        entity_type='restaurant',
        entity_id=restaurant.id
    )

    return jsonify({'ok': True, 'restaurant': serialize_restaurant(restaurant)})


@bp.route('/<int:restaurant_id>/dashboard-stats', methods=['GET'])
@primary_user_required
def restaurant_dashboard_stats(restaurant_id):
    """Live statistics for the restaurant/branch dashboard cards.

    Scoped to ownership: branch users see branch-scoped order & item availability
    counts; primary users see the whole restaurant.
    """
    user = get_current_user()
    if user.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized'}), 403

    from app.models import User, RestaurantCategory, RestaurantItem, CustomerOrder, BranchItemAvailability, UserBranch

    primary_users = User.query.filter_by(
        restaurant_id=restaurant_id, role='PRIMARY_USER'
    ).count()
    branch_users = User.query.filter_by(
        restaurant_id=restaurant_id, role='BRANCH_USER'
    ).count()
    categories = RestaurantCategory.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).count()

    # Items: restaurant master items for primary; branch-available items for branch users.
    items = RestaurantItem.query.filter_by(
        restaurant_id=restaurant_id, status='ACTIVE'
    ).count()

    orders_query = CustomerOrder.query.filter_by(restaurant_id=restaurant_id)
    if user.role == 'BRANCH_USER':
        allowed_branches = get_branch_ids_for_user(user)
        orders_query = orders_query.filter(CustomerOrder.branch_id.in_(allowed_branches))
    orders = orders_query.count()

    return jsonify({
        'stats': {
            'restaurant_users': primary_users,
            'branch_users': branch_users,
            'categories': categories,
            'items': items,
            'orders': orders
        }
    })


@bp.route('/<int:restaurant_id>/customers', methods=['GET'])
@any_restaurant_user_required
def restaurant_customers(restaurant_id):
    """Customers who have ordered from THIS restaurant ONLY.

    Data isolation is enforced server-side: the customers table has no
    restaurant_id column, so a customer is linked to a restaurant through
    their customer_orders rows. The query is therefore scoped to
    CustomerOrder.restaurant_id == the session user's restaurant_id, and any
    request for another restaurant's id is rejected with 403.
    """
    user = get_current_user()
    if user.restaurant_id != restaurant_id:
        return jsonify({'error': 'Unauthorized to view these customers'}), 403

    restaurant = Restaurant.query.get(restaurant_id)
    if not restaurant:
        return jsonify({'error': 'Restaurant not found'}), 404

    # Distinct customers of THIS restaurant (via their order rows)
    customer_ids = [
        row[0] for row in db.session.query(CustomerOrder.customer_id)
        .filter_by(restaurant_id=restaurant_id).distinct().all()
    ]
    customers = Customer.query.filter(Customer.id.in_(customer_ids)).order_by(
        Customer.id.desc()).all() if customer_ids else []

    result = []
    for c in customers:
        order_count = CustomerOrder.query.filter_by(
            customer_id=c.id, restaurant_id=restaurant_id).count()
        result.append({
            'id': c.id,
            'name': c.name,
            'username': c.username,
            'email': c.email,
            'phone': c.phone,
            'order_count': order_count,
            'restaurants': [restaurant.restaurant_name],
            'created_at': c.created_at.isoformat() if c.created_at else None
        })
    return jsonify({'customers': result})