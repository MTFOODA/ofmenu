import logging
import re
from flask import Blueprint, request, jsonify, session
from app import db
from app.models import Admin, User, Customer
from app.auth import set_auth_session, get_current_user, clear_auth_session
from app.auth.decorators import customer_required
from app.validation import (
    validate_required,
    validate_password,
    validate_email,
    validate_english_text,
    validate_arabic_text,
)

logger = logging.getLogger(__name__)

bp = Blueprint('auth', __name__, url_prefix='/api/auth')

VALID_LANGUAGES = ('en', 'ar')
VALID_THEMES = ('light', 'dark')


def _account_model(user_type):
    """Map a session user_type to its SQLAlchemy account model."""
    return {
        'admin': Admin,
        'restaurant_user': User,
        'customer': Customer,
    }.get(user_type)


def _serialize_preferences(account):
    """Read the per-user language/theme preference off any account model."""
    if account is None:
        return {'language': 'en', 'theme': 'light'}
    return {
        'language': account.preferred_language or 'en',
        'theme': account.preferred_theme or 'light',
    }


def _apply_preferences(account, data):
    """Apply language/theme preference changes onto an account model.

    Only whitelisted values are accepted; unknown/missing values leave the
    stored preference untouched. Returns True when anything changed.
    """
    changed = False
    language = data.get('language')
    if language in VALID_LANGUAGES and language != account.preferred_language:
        account.preferred_language = language
        changed = True
    theme = data.get('theme')
    if theme in VALID_THEMES and theme != account.preferred_theme:
        account.preferred_theme = theme
        changed = True
    return changed


@bp.route('/login', methods=['POST'])
def unified_login():
    """
    Single sign-in endpoint for ALL account types.
    Determines the account type server-side (admin -> restaurant user -> customer)
    and returns the role plus the correct dashboard redirect.
    The frontend calls ONLY this endpoint — no client-side endpoint probing.
    """
    data = request.get_json(silent=True) or {}
    identifier = (data.get('username')
                  or data.get('identifier')
                  or data.get('email')
                  or '').strip()
    password = data.get('password') or ''
    if not identifier or not password:
        return jsonify({'error': 'Username/email and password are required'}), 400

    # 1) Administrator
    admin = Admin.query.filter(
        db.func.lower(Admin.username) == identifier.lower()
    ).first()
    if admin and admin.check_password(password):
        set_auth_session('admin', admin.id, username=admin.username, role='ADMIN')
        return jsonify({
            'ok': True,
            'user': {
                'user_type': 'admin',
                'role': 'ADMIN',
                'username': admin.username,
                'id': admin.id
            },
            'preferences': _serialize_preferences(admin),
            'redirect': '/admin'
        })

    # 2) Restaurant user (PRIMARY_USER / BRANCH_USER)
    user = User.query.filter(
        db.func.lower(User.username) == identifier.lower()
    ).first()
    if user and user.check_password(password):
        if user.status != 'ACTIVE':
            return jsonify({'error': 'Account is disabled'}), 403
        branch_id = None
        if user.role == 'BRANCH_USER':
            from app.models import UserBranch
            link = UserBranch.query.filter_by(user_id=user.id).first()
            branch_id = link.branch_id if link else None
        set_auth_session(
            'restaurant_user',
            user.id,
            username=user.username,
            restaurant_id=user.restaurant_id,
            branch_id=branch_id,
            role=user.role
        )
        # Role-based redirect: branch users get their own dashboard
        redirect_url = '/branch' if user.role == 'BRANCH_USER' else '/restaurant'
        return jsonify({
            'ok': True,
            'user': {
                'user_type': 'restaurant_user',
                'username': user.username,
                'id': user.id,
                'restaurant_id': user.restaurant_id,
                'branch_id': branch_id,
                'role': user.role
            },
            'preferences': _serialize_preferences(user),
            'redirect': redirect_url
        })

    # 3) Customer (username, email, or phone)
    customer = Customer.query.filter(
        (db.func.lower(db.func.coalesce(Customer.username, '')) == identifier.lower())
        | (db.func.lower(Customer.email) == identifier.lower())
        | (Customer.phone == identifier)
    ).first()
    if customer and customer.check_password(password):
        if customer.status != 'ACTIVE':
            return jsonify({'error': 'Account is disabled'}), 403
        set_auth_session('customer', customer.id,
                         username=customer.username or customer.email, role='CUSTOMER')
        # Check for active session - restore if exists (also restores sessions
        # that already have a bound order after the customer logged out and back in).
        from app.models import CustomerSession
        active_session = CustomerSession.query.filter(
            CustomerSession.customer_id == customer.id,
            CustomerSession.status.in_(['ACTIVE', 'ORDER_PLACED'])
        ).order_by(CustomerSession.started_at.desc()).first()
        if active_session:
            # Restore existing session - redirect based on state
            redirect_url = _get_customer_restore_redirect(active_session)
            return jsonify({
                'ok': True,
                'user': {
                    'user_type': 'customer',
                    'role': 'CUSTOMER',
                    'id': customer.id,
                    'name': customer.name,
                    'username': customer.username,
                    'email': customer.email,
                    'phone': customer.phone
                },
                'preferences': _serialize_preferences(customer),
                'active_session': _serialize_customer_session(active_session),
                'redirect': redirect_url
            })
        return jsonify({
            'ok': True,
            'user': {
                'user_type': 'customer',
                'role': 'CUSTOMER',
                'id': customer.id,
                'name': customer.name,
                'username': customer.username,
                'email': customer.email,
                'phone': customer.phone
            },
            'preferences': _serialize_preferences(customer),
            'redirect': '/customer'
        })

    return jsonify({'error': 'Invalid username or password.'}), 401


def _get_customer_restore_redirect(cs):
    """Determine restore redirect (React routes) based on customer session state.

    The ordering context (restaurant/branch/resource) travels in the query
    string exactly as the React customer pages expect it.
    """
    if cs.active_order_id:
        return '/customer/orders?restaurant=' + str(cs.restaurant_id) + '&branch=' + str(cs.branch_id)
    elif cs.resource_id:
        return '/customer/menu?restaurant=' + str(cs.restaurant_id) + '&branch=' + str(cs.branch_id) + '&resource=' + str(cs.resource_id)
    elif cs.branch_id:
        return '/customer/resources?restaurant=' + str(cs.restaurant_id) + '&branch=' + str(cs.branch_id)
    elif cs.restaurant_id:
        return '/customer/branches?restaurant=' + str(cs.restaurant_id)
    return '/customer'


def _serialize_customer_session(cs):
    """Serialize customer session for API response."""
    if not cs:
        return None
    return {
        'id': cs.id,
        'restaurant_id': cs.restaurant_id,
        'branch_id': cs.branch_id,
        'resource_id': cs.resource_id,
        'resource_type': cs.resource_type,
        'resource_number': cs.resource_number,
        'active_order_id': cs.active_order_id,
        'status': cs.status,
        'started_at': cs.started_at.isoformat() if cs.started_at else None,
        'completed_at': cs.completed_at.isoformat() if cs.completed_at else None
    }


@bp.route('/admin/login', methods=['POST'])
def admin_login():
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    admin = Admin.query.filter_by(username=username).first()
    if not admin or not admin.check_password(password):
        return jsonify({'error': 'Invalid credentials'}), 401
    set_auth_session('admin', admin.id, username=admin.username, role='ADMIN')
    return jsonify({
        'ok': True,
        'user': {
            'user_type': 'admin',
            'role': 'ADMIN',
            'username': admin.username,
            'id': admin.id
        },
        'redirect': '/admin'
    })


@bp.route('/restaurant/login', methods=['POST'])
def restaurant_login():
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        return jsonify({'error': 'Invalid credentials'}), 401
    if user.status != 'ACTIVE':
        return jsonify({'error': 'Account is disabled'}), 403
    # Determine branch assignment for BRANCH_USER from the database (never from the client)
    branch_id = None
    if user.role == 'BRANCH_USER':
        from app.models import UserBranch
        link = UserBranch.query.filter_by(user_id=user.id).first()
        branch_id = link.branch_id if link else None

    set_auth_session(
        'restaurant_user',
        user.id,
        username=user.username,
        restaurant_id=user.restaurant_id,
        branch_id=branch_id,
        role=user.role
    )
    return jsonify({
        'ok': True,
        'user': {
            'user_type': 'restaurant_user',
            'username': user.username,
            'id': user.id,
            'restaurant_id': user.restaurant_id,
            'branch_id': branch_id,
            'role': user.role
        },
        'redirect': '/restaurant'
    })


@bp.route('/customer/register', methods=['POST'])
def customer_register():
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    username = (data.get('username') or '').strip()
    email = (data.get('email') or '').strip().lower()
    phone = (data.get('phone') or '').strip()
    password = data.get('password') or ''
    confirm = data.get('confirm_password') or ''

    errors = []
    validate_required(name, 'Name', errors)
    validate_required(email, 'Email', errors)
    validate_required(phone, 'Phone', errors)
    validate_required(password, 'Password', errors)
    validate_password(password, 'Password', errors)
    validate_email(email, 'Email', errors)
    if name and not re.search(r'[\u0600-\u06FF]', name):
        # Allow either Arabic or English name text (or both), but nothing else.
        if not re.search(r"[A-Za-z\u0600-\u06FF\u00C0-\u00FF\u0660-\u0669\s\-']+", name):
            errors.append('Name contains unsupported characters.')
    if password != confirm:
        errors.append('Passwords do not match')

    if errors:
        return jsonify({'error': errors[0] if len(errors) == 1 else '; '.join(errors)}), 400

    if username:
        existing_username = Customer.query.filter(
            db.func.lower(Customer.username) == username.lower()
        ).first()
        if existing_username:
            return jsonify({'error': 'This username is already taken'}), 409

    existing = Customer.query.filter_by(email=email).first()
    if existing:
        return jsonify({'error': 'An account with this email already exists'}), 409

    customer = Customer(name=name, username=username or None, email=email, phone=phone)
    customer.set_password(password)
    db.session.add(customer)
    db.session.commit()
    return jsonify({'ok': True, 'message': 'Registration successful. Please sign in.'}), 201


@bp.route('/customer/login', methods=['POST'])
def customer_login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get('identifier')
                  or data.get('email')
                  or data.get('username')
                  or '').strip()
    password = data.get('password') or ''
    if not identifier or not password:
        return jsonify({'error': 'Email/username and password are required'}), 400

    # Accept username, email, or phone — one consistent lookup strategy
    customer = Customer.query.filter(
        (db.func.lower(db.func.coalesce(Customer.username, '')) == identifier.lower())
        | (db.func.lower(Customer.email) == identifier.lower())
        | (Customer.phone == identifier)
    ).first()
    if not customer or not customer.check_password(password):
        return jsonify({'error': 'Invalid credentials'}), 401
    if customer.status != 'ACTIVE':
        return jsonify({'error': 'Account is disabled'}), 403
    set_auth_session('customer', customer.id, username=customer.username or customer.email, role='CUSTOMER')
    return jsonify({
        'ok': True,
        'user': {
            'user_type': 'customer',
            'role': 'CUSTOMER',
            'id': customer.id,
            'name': customer.name,
            'username': customer.username,
            'email': customer.email,
            'phone': customer.phone
        },
        'preferences': _serialize_preferences(customer),
        'redirect': '/customer'
    })


@bp.route('/logout', methods=['POST'])
def logout():
    clear_auth_session()
    return jsonify({'ok': True})


def _customer_auth_payload(customer):
    """Serialize the customer data shared by Google/password-setup responses."""
    return {
        'user_type': 'customer',
        'role': 'CUSTOMER',
        'id': customer.id,
        'username': customer.username,
        'name': customer.name,
        'email': customer.email,
    }


def _pending_google_customer():
    """Return the customer associated with the pending Google setup session."""
    customer_id = session.get('google_password_setup_customer_id')
    if not customer_id:
        return None

    from app.models import Customer
    return Customer.query.get(customer_id)


def _google_password_setup_payload(customer):
    return {
        'ok': True,
        'password_required': True,
        'user': _customer_auth_payload(customer),
        'redirect': '/customer/password-setup',
    }


@bp.route('/google', methods=['POST'])
def google_login():
    """
    Google Sign-In for CUSTOMERS only.

    Receives a Google ID token from the React frontend (obtained via the
    official Google Sign-In button/library). The backend verifies the token
    using Google's official authentication mechanism, extracts verified
    identity information, and creates/logs in a CUSTOMER account.

    Security:
      - Token is verified server-side with google-auth library
      - Client ID (audience) is verified
      - Issuer is verified
      - Expiration is verified
      - email_verified must be true
      - Only CUSTOMER role is assigned (hardcoded server-side)
      - No Google secrets exposed to frontend
      - No tokens stored in localStorage

    Account matching:
      1. Look up customer by google_id first (primary key for Google users)
      2. If not found, look up by verified email
      3. If customer exists with same email but no google_id, link the Google
         account to the existing customer (safe because email is verified by Google)
      4. If no customer exists, create a new CUSTOMER

    Returns:
      Same format as /api/auth/login for CUSTOMER accounts.
    """
    data = request.get_json(silent=True) or {}
    id_token_string = (data.get('id_token') or '').strip()

    if not id_token_string:
        return jsonify({'error': 'Google ID token is required'}), 400

    try:
        from app.auth.google import verify_google_id_token
        from app.models import Customer

        # Verify the Google ID token
        claims = verify_google_id_token(id_token_string)

        google_id = claims['google_id']
        email = claims['email']
        name = claims['name'] or claims['given_name'] or 'Google User'
        given_name = claims.get('given_name', '')
        family_name = claims.get('family_name', '')

        # 1) Look up by google_id first (fast path for returning Google users)
        customer = Customer.query.filter_by(google_id=google_id).first()

        if customer:
            # Existing Google customer — log them in
            logger.info('Google login: existing customer %s (%s)', customer.id, email)
        else:
            # 2) Look up by verified email
            customer = Customer.query.filter_by(email=email).first()

            if customer:
                # Existing customer with same email but no Google ID yet
                # Link the Google account to this existing customer.
                # Truthy check treats NULL and '' as unlinked.
                if customer.google_id:
                    # Another Google account already linked — shouldn't happen
                    # due to unique constraint, but handle gracefully
                    logger.warning(
                        'Email %s already linked to different Google account', email
                    )
                    return jsonify({
                        'error': 'This email is already associated with a different Google account'
                    }), 409

                customer.google_id = google_id
                if not customer.name or customer.name == 'Google User':
                    customer.name = name
                db.session.commit()
                logger.info(
                    'Google login: linked Google account to existing customer %s (%s)',
                    customer.id, email
                )
            else:
                # 3) Create new CUSTOMER
                # Generate a unique username from email (local part)
                username_base = email.split('@')[0].lower()
                username = username_base
                counter = 1
                while Customer.query.filter_by(username=username).first():
                    username = f'{username_base}_{counter}'
                    counter += 1

                customer = Customer(
                    name=name,
                    username=username,
                    email=email,
                    google_id=google_id,
                    password_hash='',  # No password needed for Google auth
                    status='ACTIVE',
                )
                db.session.add(customer)
                db.session.commit()
                logger.info(
                    'Google login: created new customer %s (%s, google_id=%s)',
                    customer.id, email, google_id
                )

        # A Google customer without an application password must finish setup
        # before receiving a normal application session. Keep only a pending
        # customer marker in the signed Flask session; no auth role/session is
        # created until the password is saved.
        if not customer.password_hash:
            session.clear()
            session['google_password_setup_customer_id'] = customer.id
            return jsonify(_google_password_setup_payload(customer))

        # Existing password customers keep the existing direct-login behavior.
        set_auth_session(
            user_type='customer',
            user_id=customer.id,
            username=customer.username,
            role='CUSTOMER',
        )

        return jsonify({
            'ok': True,
            'user': _customer_auth_payload(customer),
            'preferences': _serialize_preferences(customer),
            'redirect': '/customer',
        })

    except ValueError as exc:
        # Verification failed (invalid token, wrong audience, unverified email, etc.)
        logger.warning('Google login rejected: %s', str(exc))
        return jsonify({'error': str(exc)}), 401
    except Exception as exc:
        # Unexpected error — log but don't expose details
        logger.exception('Google login unexpected error')
        return jsonify({'error': 'Authentication failed. Please try again.'}), 500


@bp.route('/google/password-setup', methods=['GET'])
def google_password_setup():
    """Return the pending Google customer's non-sensitive setup details."""
    customer = _pending_google_customer()
    if not customer or customer.password_hash:
        return jsonify({'error': 'Google password setup is not available'}), 401
    return jsonify({
        'ok': True,
        'user': _customer_auth_payload(customer),
    })


@bp.route('/google/password-setup', methods=['POST'])
def complete_google_password_setup():
    """Set the first app password, then create the normal customer session."""
    customer = _pending_google_customer()
    if not customer or customer.password_hash:
        return jsonify({'error': 'Google password setup is not available'}), 401

    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    confirm_password = data.get('confirm_password') or ''

    errors = []
    validate_required(username, 'Username', errors)
    validate_required(password, 'Password', errors)
    validate_password(password, 'Password', errors)
    if password != confirm_password:
        errors.append('Passwords do not match')
    if username and len(username) > 120:
        errors.append('Username must be 120 characters or fewer')

    if errors:
        return jsonify({'error': errors[0] if len(errors) == 1 else '; '.join(errors)}), 400

    existing_username = Customer.query.filter(
        db.func.lower(Customer.username) == username.lower()
    ).first()
    if existing_username and existing_username.id != customer.id:
        return jsonify({'error': 'This username is already taken'}), 409

    customer.username = username
    customer.set_password(password)
    db.session.commit()

    set_auth_session(
        user_type='customer',
        user_id=customer.id,
        username=customer.username,
        role='CUSTOMER',
    )

    return jsonify({
        'ok': True,
        'user': _customer_auth_payload(customer),
        'preferences': _serialize_preferences(customer),
        'redirect': '/customer',
    })


@bp.route('/me', methods=['GET'])
def me():
    user = get_current_user()
    if not user:
        return jsonify({'user': None}), 200

    result = {
        'user_type': user.user_type,
        'username': user.username,
        'id': user.user_id,
        'restaurant_id': user.restaurant_id,
        'branch_id': user.branch_id,
        'role': user.role
    }

    if user.user_type == 'restaurant_user':
        u = User.query.get(user.user_id)
        if u:
            result['restaurant_name'] = u.restaurant.restaurant_name
            result['username'] = u.username
            result['role'] = u.role
            # Re-resolve branch assignment from the database for branch users
            if u.role == 'BRANCH_USER':
                from app.models import UserBranch
                link = UserBranch.query.filter_by(user_id=u.id).first()
                result['branch_id'] = link.branch_id if link else None

    if user.user_type == 'customer':
        c = Customer.query.get(user.user_id)
        if c:
            result['name'] = c.name
            result['username'] = c.username
            result['email'] = c.email
            result['phone'] = c.phone

    # Per-user language/theme preferences so every page applies ONLY the
    # authenticated account's own saved choices.
    prefs = None
    account = _account_model(user.user_type)
    if account is not None:
        prefs = _serialize_preferences(account.query.get(user.user_id))
    return jsonify({'user': result, 'preferences': prefs})


@bp.route('/preferences', methods=['GET'])
def get_preferences():
    """Return the authenticated account's own language/theme preferences."""
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Authentication required'}), 401
    account = _account_model(user.user_type)
    if account is None:
        return jsonify({'error': 'Unknown account type'}), 400
    return jsonify(_serialize_preferences(account.query.get(user.user_id)))


@bp.route('/preferences', methods=['POST'])
def update_preferences():
    """Persist a language/theme preference for the CURRENTLY authenticated user.

    The storage location is resolved from the session user_type, so an admin's
    choice writes to admin.preferred_*, a restaurant/branch user's choice to
    users.preferred_*, and a customer's choice to customers.preferred_*. No
    account can ever write to another account's row.
    """
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Authentication required'}), 401

    account_model = _account_model(user.user_type)
    if account_model is None:
        return jsonify({'error': 'Unknown account type'}), 400

    account = account_model.query.get(user.user_id)
    if account is None:
        return jsonify({'error': 'Account not found'}), 404

    data = request.get_json(silent=True) or {}
    changed = _apply_preferences(account, data)
    if changed:
        db.session.commit()

    return jsonify({'ok': True, **_serialize_preferences(account)})


@bp.route('/customer/active-session', methods=['GET'])
@customer_required
def customer_active_session():
    """Get the current customer's active restaurant session."""
    user = get_current_user()
    from app.models import CustomerSession
    cs = CustomerSession.query.filter(
        CustomerSession.customer_id == user.user_id,
        CustomerSession.status.in_(['ACTIVE', 'ORDER_PLACED'])
    ).order_by(CustomerSession.started_at.desc()).first()
    if not cs:
        return jsonify({'active': False, 'session': None})
    return jsonify({'active': True, 'session': _serialize_customer_session(cs)})


@bp.route('/customer/session', methods=['POST'])
@customer_required
def customer_create_session():
    """Create or restore a customer's active restaurant session."""
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    restaurant_id = data.get('restaurant_id')
    branch_id = data.get('branch_id')
    resource_id = data.get('resource_id')
    resource_type = data.get('resource_type')
    resource_number = data.get('resource_number')

    from app.models import CustomerSession
    # Check for existing open session (ACTIVE or ORDER_PLACED): restore it
    # instead of creating a conflicting second session.
    existing = CustomerSession.query.filter(
        CustomerSession.customer_id == user.user_id,
        CustomerSession.status.in_(['ACTIVE', 'ORDER_PLACED'])
    ).order_by(CustomerSession.started_at.desc()).first()

    if existing:
        # Update existing session with new context
        if restaurant_id:
            existing.restaurant_id = restaurant_id
        if branch_id:
            existing.branch_id = branch_id
        if resource_id:
            existing.resource_id = resource_id
            existing.resource_type = resource_type
            existing.resource_number = resource_number
        existing.updated_by = str(user.user_id)
        db.session.commit()
        return jsonify({'ok': True, 'session': _serialize_customer_session(existing), 'restored': True})

    # Create new session
    cs = CustomerSession(
        customer_id=user.user_id,
        restaurant_id=restaurant_id,
        branch_id=branch_id,
        resource_id=resource_id,
        resource_type=resource_type,
        resource_number=resource_number,
        status='ACTIVE',
        created_by=str(user.user_id),
        updated_by=str(user.user_id)
    )
    db.session.add(cs)
    db.session.commit()
    return jsonify({'ok': True, 'session': _serialize_customer_session(cs), 'restored': False})


@bp.route('/customer/session/complete', methods=['POST'])
@customer_required
def customer_complete_session():
    """
    Mark the customer's active session as completed.

    Guarded: the customer may only end a session that has NO bound order and
    whose resource is no longer occupied (i.e. an abandoned reservation already
    released through /tables/<id>/release). The restaurant visit/order lifecycle
    (resource release + session completion) is owned by the branch user's
    order-completion flow — a customer must never be able to end a session while
    their table/chair is still occupied or an order is still active.
    """
    user = get_current_user()

    from app.models import CustomerSession, RestaurantTable
    cs = CustomerSession.query.filter(
        CustomerSession.customer_id == user.user_id,
        CustomerSession.status.in_(['ACTIVE', 'ORDER_PLACED'])
    ).order_by(CustomerSession.started_at.desc()).first()

    if not cs:
        return jsonify({'error': 'No open session found'}), 404
    if cs.status == 'ORDER_PLACED' or cs.active_order_id is not None:
        return jsonify({'error': 'Your order is still active. It ends when the restaurant completes it.'}), 409

    resource = None
    if cs.resource_id:
        resource = RestaurantTable.query.get(cs.resource_id)
    if resource and resource.occupancy == 'OCCUPIED':
        return jsonify({'error': 'Release your table/chair before ending the session.'}), 409

    cs.status = 'COMPLETED'
    cs.completed_at = db.func.now()
    cs.updated_by = str(user.user_id)
    db.session.commit()
    return jsonify({'ok': True, 'session': _serialize_customer_session(cs)})