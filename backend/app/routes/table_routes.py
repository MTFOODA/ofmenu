from flask import Blueprint, request, jsonify
from datetime import datetime, timezone
from app import db
from app.models import RestaurantTable, Branch, CustomerSession, CustomerOrder
from app.auth import get_current_user
from app.auth.decorators import (
    primary_user_required, branch_user_required, any_restaurant_user_required, customer_required
)
from app.routes.category_routes import branch_authorize
from app.utils import log_audit
from app.validation import (
    validate_required,
    validate_arabic_text,
    validate_english_text,
)
import re

bp = Blueprint('tables', __name__, url_prefix='/api/tables')

_TABLE_PREFIX = 'Table '
_CHAIR_PREFIX = 'Chair '

# Abandoned reservations expire after this long so a customer who never checks
# out cannot lock a resource forever. Tied to DB timestamps, not frontend state.
_RESERVATION_TTL_SECONDS = 20 * 60


def _now():
    return datetime.now(timezone.utc)


def _resource_type(res):
    """Resolve the resource type, falling back to legacy prefixes for old rows."""
    if res.resource_type:
        return res.resource_type.upper()
    return 'CHAIR' if (res.table_number or '').lstrip().lower().startswith('chair') else 'TABLE'


def _resource_number(res):
    if res.resource_number is not None:
        return int(res.resource_number)
    text = (res.table_number or '').strip()
    digits = ''.join(ch for ch in text if ch.isdigit())
    return int(digits) if digits else 0


def _display_name(res):
    return res.table_number or f'{_resource_type(res).title()} {_resource_number(res)}'


def _serialize_resource(res, reserved_by_me=False):
    return {
        'id': res.id,
        'resource_id': res.id,
        'restaurant_id': res.restaurant_id,
        'branch_id': res.branch_id,
        'table_number': _display_name(res),
        'resource_type': _resource_type(res),
        'resource_number': _resource_number(res),
        'status': res.status,
        'occupancy': res.occupancy,
        'available': res.status == 'ACTIVE' and res.occupancy == 'AVAILABLE',
        'reserved_by_me': bool(reserved_by_me),
        'active_order_id': res.active_order_id
    }
def _get_active_session(customer_id):
    """Return the customer's current ACTIVE or ORDER_PLACED session, if any."""
    return CustomerSession.query.filter(
        CustomerSession.customer_id == customer_id,
        CustomerSession.status.in_(['ACTIVE', 'ORDER_PLACED'])
    ).order_by(CustomerSession.id.desc()).first()


def _serialize_session(session):
    if not session:
        return None
    resource = session.resource
    order = None
    if session.active_order_id:
        o = CustomerOrder.query.get(session.active_order_id)
        if o:
            order = {
                'id': o.id,
                'order_number': o.order_number,
                'status': o.status,
                'total_after_vat': float(o.total_after_vat or 0),
                'created_at': o.created_at.isoformat() if o.created_at else None
            }
    return {
        'id': session.id,
        'status': session.status,
        'restaurant_id': session.restaurant_id,
        'branch_id': session.branch_id,
        'resource_id': session.resource_id,
        'resource_type': session.resource_type,
        'resource_number': session.resource_number,
        'active_order_id': session.active_order_id,
        'started_at': session.started_at.isoformat() if session.started_at else None,
        'completed_at': session.completed_at.isoformat() if session.completed_at else None,
        'resource': {
            'id': resource.id,
            'resource_type': resource.resource_type,
            'resource_number': resource.resource_number,
            'table_number': resource.table_number
        } if resource else None,
        'order': order
    }


def _restore_or_create_session(customer_id, resource):
    """Restore an existing active session for this customer, or create a new one.

    Called after a resource reservation. Ensures one active session per customer.
    """
    existing = CustomerSession.query.filter(
        CustomerSession.customer_id == customer_id,
        CustomerSession.status == 'ACTIVE'
    ).order_by(CustomerSession.id.desc()).first()

    if existing:
        # If they switched resources, release the old one and update the session
        old_resource_id = existing.resource_id
        existing.resource_id = resource.id
        existing.resource_type = resource.resource_type or 'TABLE'
        existing.resource_number = resource.resource_number
        existing.branch_id = resource.branch_id
        existing.restaurant_id = resource.restaurant_id
        existing.updated_by = 'system'
        if old_resource_id and old_resource_id != resource.id:
            old_res = RestaurantTable.query.get(old_resource_id)
            if old_res and old_res.reserved_by_customer_id == customer_id \
                    and old_res.active_order_id is None:
                old_res.occupancy = 'AVAILABLE'
                old_res.reserved_by_customer_id = None
                old_res.reserved_at = None
        db.session.flush()
        return existing

    branch = Branch.query.get(resource.branch_id)
    session = CustomerSession(
        customer_id=customer_id,
        restaurant_id=branch.restaurant_id if branch else resource.restaurant_id,
        branch_id=resource.branch_id,
        resource_id=resource.id,
        resource_type=resource.resource_type or 'TABLE',
        resource_number=resource.resource_number,
        status='ACTIVE',
        created_by=str(customer_id),
        updated_by=str(customer_id)
    )
    db.session.add(session)
    db.session.flush()
    return session


def _bind_order_to_session(customer_id, order):
    """Bind a freshly-created order to the customer's active session."""
    sess = CustomerSession.query.filter(
        CustomerSession.customer_id == customer_id,
        CustomerSession.status == 'ACTIVE'
    ).order_by(CustomerSession.id.desc()).first()
    if sess:
        sess.active_order_id = order.id
        sess.status = 'ORDER_PLACED'
        sess.updated_by = str(customer_id)
        db.session.flush()
    return sess


def _complete_session_for_order(order):
    """When an order is completed, mark the session COMPLETED and free the resource."""
    sess = CustomerSession.query.filter(
        CustomerSession.active_order_id == order.id,
        CustomerSession.status == 'ORDER_PLACED'
    ).order_by(CustomerSession.id.desc()).first()
    if sess:
        sess.status = 'COMPLETED'
        sess.completed_at = datetime.now(timezone.utc)
        sess.updated_by = 'system'
        db.session.flush()
    return sess



def _counts_for_branch(branch_id):
    """Return (num_tables, num_chairs, occupied) for a branch's ACTIVE resources."""
    rows = RestaurantTable.query.filter_by(branch_id=branch_id, status='ACTIVE').all()
    num_tables = sum(1 for r in rows if _resource_type(r) == 'TABLE')
    num_chairs = sum(1 for r in rows if _resource_type(r) == 'CHAIR')
    occupied = sum(1 for r in rows if r.occupancy == 'OCCUPIED')
    return num_tables, num_chairs, occupied


def _reject_if_exceeds_allocation(branch, num_tables, num_chairs):
    """Server-side enforcement: tables + chairs must not exceed the primary user's allocation."""
    total = int(branch.total_resources or 0)
    if total <= 0:
        return jsonify({
            'error': 'No resource allocation defined for this branch yet. '
                     'Ask the primary user to set the total resource allocation first.'
        }), 400
    if num_tables + num_chairs > total:
        return jsonify({
            'error': f'Cannot exceed the total allocated resources. '
                     f'Tables + chairs must be less than or equal to {total} '
                     f'(requested {num_tables} + {num_chairs} = {num_tables + num_chairs}).'
        }), 400
    return None
@bp.route('/branch/<int:branch_id>/config', methods=['GET'])
@any_restaurant_user_required
def get_branch_table_config(branch_id):
    """Return the tables/chairs inventory configuration for a staff user's branch."""
    user = get_current_user()
    if not branch_authorize(user, branch_id):
        return jsonify({'error': 'Unauthorized to view this branch'}), 403
    branch = Branch.query.get(branch_id)
    if not branch:
        return jsonify({'error': 'Branch not found'}), 404
    num_tables, num_chairs, occupied = _counts_for_branch(branch_id)
    return jsonify({'config': {
        'branch_id': branch_id,
        'num_tables': num_tables,
        'num_chairs': num_chairs,
        'occupied': occupied,
        'total_resources': int(branch.total_resources or 0)
    }})


@bp.route('/branch/<int:branch_id>/configure', methods=['POST'])
@branch_user_required
def configure_tables(branch_id):
    """Set the number of tables and chairs for a branch.

    The branch user classifies the allocation defined by the primary user.
    tables + chairs <= branch.total_resources is enforced server-side.
    """
    user = get_current_user()
    if not branch_authorize(user, branch_id):
        return jsonify({'error': 'Unauthorized to modify this branch'}), 403
    branch = Branch.query.get(branch_id)
    if not branch or branch.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Invalid branch'}), 400

    data = request.get_json(silent=True) or {}
    try:
        num_tables = max(0, int(data.get('num_tables', 0)))
        num_chairs = max(0, int(data.get('num_chairs', 0)))
    except (TypeError, ValueError):
        return jsonify({'error': 'Quantities must be whole numbers'}), 400
    if num_tables > 500 or num_chairs > 500:
        return jsonify({'error': 'Quantity too large'}), 400

    rejection = _reject_if_exceeds_allocation(branch, num_tables, num_chairs)
    if rejection:
        return rejection

    # Never destroy inventory that is in active use (reserved or tied to an order).
    occupied = RestaurantTable.query.filter(
        RestaurantTable.branch_id == branch_id,
        RestaurantTable.occupancy == 'OCCUPIED'
    ).count()
    if occupied:
        return jsonify({
            'error': 'Cannot change the resource configuration while resources are occupied. '
                     'Complete active orders first.'
        }), 409

    # Remove existing inventory. Rows referenced by historical orders are soft
    # deactivated (history preserved); unreferenced rows are deleted.
    from app.models import CustomerOrder
    existing = RestaurantTable.query.filter_by(
        restaurant_id=user.restaurant_id, branch_id=branch_id
    ).all()
    for row in existing:
        if CustomerOrder.query.filter_by(resource_id=row.id).first() is not None:
            row.status = 'INACTIVE'
            row.updated_by = user.username or 'system'
        else:
            db.session.delete(row)

    for i in range(1, num_tables + 1):
        db.session.add(RestaurantTable(
            restaurant_id=user.restaurant_id,
            branch_id=branch_id,
            table_number=f'{_TABLE_PREFIX}{i}',
            resource_type='TABLE',
            resource_number=i,
            status='ACTIVE',
            occupancy='AVAILABLE',
            created_by=user.username or 'system',
            updated_by=user.username or 'system'
        ))
    for i in range(1, num_chairs + 1):
        db.session.add(RestaurantTable(
            restaurant_id=user.restaurant_id,
            branch_id=branch_id,
            table_number=f'{_CHAIR_PREFIX}{i}',
            resource_type='CHAIR',
            resource_number=i,
            status='ACTIVE',
            occupancy='AVAILABLE',
            created_by=user.username or 'system',
            updated_by=user.username or 'system'
        ))

    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='UPDATE',
        entity_type='branch_tables',
        entity_id=branch_id,
        metadata_json={'num_tables': num_tables, 'num_chairs': num_chairs}
    )
    return jsonify({'ok': True, 'config': {
        'branch_id': branch_id,
        'num_tables': num_tables,
        'num_chairs': num_chairs,
        'total_resources': int(branch.total_resources or 0)
    }})
@bp.route('/branch/<int:branch_id>', methods=['GET'])
def list_tables(branch_id):
    """Public: list ALL active resources for a branch (customer selection page)."""
    branch = Branch.query.get(branch_id)
    if not branch or branch.status != 'ACTIVE':
        return jsonify({'error': 'Branch not found'}), 404
    user = get_current_user()
    is_customer = bool(user and user.user_type == 'customer')
    tables = RestaurantTable.query.filter_by(
        branch_id=branch_id, status='ACTIVE'
    ).all()
    tables.sort(key=lambda t: (0 if _resource_type(t) == 'TABLE' else 1, _resource_number(t)))
    return jsonify({'tables': [
        _serialize_resource(t, reserved_by_me=is_customer and t.reserved_by_customer_id == user.user_id)
        for t in tables
    ]})


@bp.route('/branch/<int:branch_id>/inventory', methods=['GET'])
@any_restaurant_user_required
def branch_inventory(branch_id):
    """Staff: full resource inventory for one branch (used by Branches & Users page)."""
    user = get_current_user()
    if not branch_authorize(user, branch_id):
        return jsonify({'error': 'Unauthorized to view this branch'}), 403
    resources = RestaurantTable.query.filter_by(
        branch_id=branch_id, status='ACTIVE'
    ).all()
    resources.sort(key=lambda t: (0 if _resource_type(t) == 'TABLE' else 1, _resource_number(t)))
    return jsonify({'resources': [_serialize_resource(r) for r in resources]})


@bp.route('/<int:table_id>/reserve', methods=['POST'])
@customer_required
def reserve_table(table_id):
    """Atomically reserve a table/chair for the current customer.

    Uses SELECT ... FOR UPDATE so two customers selecting the same resource at the
    same time cannot both succeed. Abandoned reservations expire after the TTL
    so an unfinished flow never blocks a resource forever.
    """
    user = get_current_user()
    # One active restaurant visit per customer: if a session already has a placed
    # (still active) order, the customer must not reserve a different resource.
    open_with_order = CustomerSession.query.filter(
        CustomerSession.customer_id == user.user_id,
        CustomerSession.status == 'ORDER_PLACED'
    ).first()
    if open_with_order:
        db.session.rollback()
        return jsonify({'error': 'You already have an active order. Complete it before selecting another table or chair.'}), 409

    table = RestaurantTable.query.filter_by(
        id=table_id, status='ACTIVE'
    ).with_for_update().first()
    if not table:
        db.session.rollback()
        return jsonify({'error': 'Resource not found'}), 404

    branch = Branch.query.get(table.branch_id)
    if not branch or branch.status != 'ACTIVE':
        db.session.rollback()
        return jsonify({'error': 'Branch is not available'}), 400

    now = _now()
    if table.occupancy == 'OCCUPIED':
        # Same customer re-confirms (page refresh / navigation).
        if table.reserved_by_customer_id == user.user_id and table.active_order_id is None:
            table.reserved_at = now
            db.session.commit()
            return jsonify({'ok': True, 'resource': _serialize_resource(table)})
        # Tied to an active order -> truly unavailable.
        if table.active_order_id is not None:
            db.session.rollback()
            return jsonify({'error': 'This resource is currently occupied by another customer'}), 409
        # Another customer's unexpired reservation.
        expired = table.reserved_at is not None and (now - table.reserved_at).total_seconds() > _RESERVATION_TTL_SECONDS
        if not expired:
            db.session.rollback()
            return jsonify({'error': 'This resource was just selected by another customer. Choose another table or chair.'}), 409
        # Expired reservation -> fall through and take it over.

    # Same customer switching seats: release their previous holds in this branch.
    previous_holds = RestaurantTable.query.filter_by(
        branch_id=table.branch_id,
        reserved_by_customer_id=user.user_id,
        active_order_id=None,
        occupancy='OCCUPIED'
    ).all()
    for hold in previous_holds:
        if hold.id != table.id:
            hold.occupancy = 'AVAILABLE'
            hold.reserved_by_customer_id = None
            hold.reserved_at = None

    table.occupancy = 'OCCUPIED'
    table.reserved_by_customer_id = user.user_id
    table.reserved_at = now
    table.active_order_id = None
    table.updated_by = user.username or 'system'
    db.session.commit()

    # Create/update the customer's active session so the journey survives
    # navigation, refresh, and even logout/login.
    cs = _restore_or_create_session(user.user_id, table)
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=branch.restaurant_id,
        action='RESERVE',
        entity_type='resource',
        entity_id=table.id
    )
    return jsonify({'ok': True, 'resource': _serialize_resource(table), 'session_id': cs.id})


@bp.route('/<int:table_id>/release', methods=['POST'])
@customer_required
def release_table(table_id):
    """Release the customer's own reservation (e.g. they went back to change seats)."""
    user = get_current_user()
    table = RestaurantTable.query.filter_by(id=table_id).with_for_update().first()
    if not table:
        db.session.rollback()
        return jsonify({'error': 'Resource not found'}), 404
    if table.reserved_by_customer_id != user.user_id or table.active_order_id is not None:
        db.session.rollback()
        return jsonify({'error': 'Not allowed to release this resource'}), 403

    table.occupancy = 'AVAILABLE'
    table.reserved_by_customer_id = None
    table.reserved_at = None
    table.active_order_id = None
    table.updated_by = user.username or 'system'

    # The customer is abandoning their reservation before ordering — end the
    # ACTIVE session so a stale one does not linger (logout-agnostic cleanup).
    cs = CustomerSession.query.filter(
        CustomerSession.customer_id == user.user_id,
        CustomerSession.status == 'ACTIVE',
        CustomerSession.active_order_id.is_(None)
    ).order_by(CustomerSession.id.desc()).first()
    if cs:
        cs.status = 'CANCELLED'
        cs.completed_at = datetime.now(timezone.utc)
        cs.updated_by = user.username or 'system'

    db.session.commit()
    return jsonify({'ok': True, 'resource': _serialize_resource(table)})
@bp.route('', methods=['POST'])
@primary_user_required
def create_table():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    branch_id = data.get('branch_id')
    table_number = (data.get('table_number') or '').strip()
    errors = []
    validate_required(branch_id, 'Branch ID', errors)
    validate_required(table_number, 'Table number', errors)
    # Table number is a mixed field (e.g. "Table A12", "5", "Chair 3"): letters
    # (Arabic or English), digits, and spaces only.
    if table_number and not re.match(r'^[\sA-Za-z0-9\u0600-\u06FF]+$', table_number):
        errors.append('Table number contains unsupported characters.')
    if errors:
        return jsonify({'error': errors[0]}), 400

    branch = Branch.query.get(branch_id)
    if not branch or branch.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Invalid branch'}), 400

    exists = RestaurantTable.query.filter_by(
        branch_id=branch_id, table_number=table_number
    ).first()
    if exists:
        return jsonify({'error': 'Table already exists in this branch'}), 409

    # Enforce the allocation cap here too (legacy per-table creation path).
    total = int(branch.total_resources or 0)
    if total > 0:
        num_tables, num_chairs, _ = _counts_for_branch(branch_id)
        if num_tables + num_chairs + 1 > total:
            return jsonify({
                'error': f'Cannot exceed the total allocated resources ({total}) for this branch.'
            }), 400

    resource_type = 'CHAIR' if table_number.lower().startswith('chair') else 'TABLE'
    digits = ''.join(ch for ch in table_number if ch.isdigit())
    resource_number = int(digits) if digits else None
    if resource_number is None:
        existing_numbers = [
            _resource_number(r) for r in RestaurantTable.query.filter_by(
                branch_id=branch_id, status='ACTIVE'
            ).all() if _resource_type(r) == resource_type
        ]
        resource_number = (max(existing_numbers) + 1) if existing_numbers else 1

    table = RestaurantTable(
        restaurant_id=user.restaurant_id,
        branch_id=branch_id,
        table_number=table_number,
        resource_type=resource_type,
        resource_number=resource_number,
        status='ACTIVE',
        occupancy='AVAILABLE',
        created_by=user.username or 'system',
        updated_by=user.username or 'system'
    )
    db.session.add(table)
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='CREATE',
        entity_type='table',
        entity_id=table.id
    )
    return jsonify({'ok': True, 'table': _serialize_resource(table)}), 201


@bp.route('/<int:table_id>', methods=['DELETE'])
@primary_user_required
def deactivate_table(table_id):
    user = get_current_user()
    table = RestaurantTable.query.get(table_id)
    if not table:
        return jsonify({'error': 'Table not found'}), 404
    if table.restaurant_id != user.restaurant_id:
        return jsonify({'error': 'Unauthorized to modify this table'}), 403
    if table.occupancy == 'OCCUPIED':
        return jsonify({'error': 'Cannot deactivate a resource that is currently occupied'}), 409

    table.status = 'INACTIVE'
    table.updated_by = user.username or 'system'
    db.session.commit()

    log_audit(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        action='DELETE',
        entity_type='table',
        entity_id=table.id
    )
    return jsonify({'ok': True})