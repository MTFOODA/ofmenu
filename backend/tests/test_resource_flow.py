"""
End-to-end resource allocation / reservation / order lifecycle tests.

Run:  python tests/test_resource_flow.py

Creates its own restaurant/branch/users/customers (suffixed with a timestamp so
it never collides with production data), exercises the full flow through the
Flask test client, and cleans up every created row at the end.

Covers:
 1.  Resource allocation: branch user configures 5 tables + 3 chairs (total 8)
 2.  Invalid allocation:  6 tables + 3 chairs (9 > 8) rejected server-side
 3.  Customer sees all 8 resources on the branch resource page
 4.  Customer A reserves Table 3 -> Customer B is rejected for Table 3
 5.  Order stores restaurant/branch/resource id/type/number + customer
 6.  Accept order: NEW -> IN PROGRESS (dashboard buckets)
 7.  Complete order: order COMPLETED + resource AVAILABLE + re-selectable
 8.  Authorization: branch user of Branch A blocked from Branch B; customers
     blocked from staff management APIs
 9.  Concurrent selection: only one of two simultaneous reserves succeeds
"""
import sys
import os
import time
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db  # noqa: E402
from app.models import (  # noqa: E402
    Restaurant, User, UserBranch, Branch, RestaurantCategory, RestaurantItem,
    Customer, CustomerOrder, CustomerOrderItem, RestaurantTable,
    OrderStatusHistory, AuditLog, CustomerSession
)

app = create_app()
client = app.test_client()

PASS = []
FAIL = []
_created = {'users': [], 'branches': [], 'customers': [], 'restaurant': None,
            'categories': [], 'items': []}


def check(name, condition, extra=''):
    if condition:
        PASS.append(name)
        print(f'  PASS  {name}')
    else:
        FAIL.append(name)
        print(f'  FAIL  {name} {extra}')


def setup_data():
    suffix = str(int(time.time()))
    with app.app_context():
        restaurant = Restaurant(
            restaurant_name=f'Resource Test Risto {suffix}',
            restaurant_name_ar=f'مطعم اختبار الموارد {suffix}',
            restaurant_name_en=f'Resource Test Risto {suffix}',
            status='ACTIVE', created_by='test', updated_by='test')
        db.session.add(restaurant)
        db.session.flush()
        _created['restaurant'] = restaurant.id

        primary = User(
            username=f'rf_primary_{suffix}', role='PRIMARY_USER',
            restaurant_id=restaurant.id, status='ACTIVE',
            created_by='test', updated_by='test')
        primary.set_password('test123')
        db.session.add(primary)

        b1 = Branch(restaurant_id=restaurant.id, branch_name=f'RF Branch A {suffix}',
                    branch_name_ar=f'فرع أ {suffix}', branch_name_en=f'RF Branch A {suffix}',
                    total_resources=8, status='ACTIVE', created_by='test', updated_by='test')
        b2 = Branch(restaurant_id=restaurant.id, branch_name=f'RF Branch B {suffix}',
                    branch_name_ar=f'فرع ب {suffix}', branch_name_en=f'RF Branch B {suffix}',
                    total_resources=4, status='ACTIVE', created_by='test', updated_by='test')
        db.session.add_all([b1, b2])
        db.session.flush()
        _created['branches'] = [b1.id, b2.id]

        branch_user = User(
            username=f'rf_branchuser_{suffix}', role='BRANCH_USER',
            restaurant_id=restaurant.id, status='ACTIVE',
            created_by='test', updated_by='test')
        branch_user.set_password('test123')
        db.session.add(branch_user)
        db.session.flush()
        db.session.add(UserBranch(user_id=branch_user.id, restaurant_id=restaurant.id,
                                  branch_id=b1.id, created_by='test', updated_by='test'))
        _created['users'] = [primary.id, branch_user.id]

        # Branch B's own branch user (configure is branch-user-only now).
        branch_user2 = User(
            username=f'rf_branchuser2_{suffix}', role='BRANCH_USER',
            restaurant_id=restaurant.id, status='ACTIVE',
            created_by='test', updated_by='test')
        branch_user2.set_password('test123')
        db.session.add(branch_user2)
        db.session.flush()
        db.session.add(UserBranch(user_id=branch_user2.id, restaurant_id=restaurant.id,
                                  branch_id=b2.id, created_by='test', updated_by='test'))
        _created['users'].append(branch_user2.id)
        creds = {'primary': primary.username, 'branch': branch_user.username,
                 'branch2': branch_user2.username}

        category = RestaurantCategory(restaurant_id=restaurant.id,
                                      category_name='RF mains',
                                      category_name_ar='أطباق رئيسية',
                                      category_name_en='RF mains', status='ACTIVE',
                                      created_by='test', updated_by='test')
        db.session.add(category)
        db.session.flush()
        item = RestaurantItem(restaurant_id=restaurant.id, category_id=category.id,
                              item_name='RF Burger',
                              item_name_ar='برجر', item_name_en='RF Burger',
                              price=50, status='ACTIVE',
                              created_by='test', updated_by='test')
        db.session.add(item)
        db.session.flush()
        _created['categories'] = [category.id]
        _created['items'] = [item.id]
        item_id = item.id

        cust_a = Customer(name='Customer A', email=f'rf_a_{suffix}@test.com',
                          phone=f'0100{suffix[-8:]}', username=f'rf_cust_a_{suffix}',
                          status='ACTIVE')
        cust_a.set_password('test123')
        cust_b = Customer(name='Customer B', email=f'rf_b_{suffix}@test.com',
                          phone=f'0111{suffix[-8:]}', username=f'rf_cust_b_{suffix}',
                          status='ACTIVE')
        cust_b.set_password('test123')
        db.session.add_all([cust_a, cust_b])
        db.session.flush()
        _created['customers'] = [cust_a.id, cust_b.id]
        _created['suffix'] = suffix
        db.session.commit()
    return {'restaurant_id': _created['restaurant'], 'branch_a': _created['branches'][0],
            'branch_b': _created['branches'][1], 'item_id': item_id, 'creds': creds}


def login_restaurant(username):
    client.post('/api/auth/logout')
    return client.post('/api/auth/login', json={'username': username, 'password': 'test123'})


def login_customer(email):
    client.post('/api/auth/logout')
    return client.post('/api/auth/customer/login', json={'identifier': email, 'password': 'test123'})


def run_tests(data):
    restaurant_id = data['restaurant_id']
    branch_a = data['branch_a']
    branch_b = data['branch_b']
    item_id = data['item_id']
    suffix = _created['suffix']
    email_a = f'rf_a_{suffix}@test.com'
    email_b = f'rf_b_{suffix}@test.com'

    print('=== TEST 1: VALID RESOURCE ALLOCATION (5 tables + 3 chairs = 8) ===')
    login_restaurant(data['creds']['branch'])
    resp = client.post(f'/api/tables/branch/{branch_a}/configure',
                       json={'num_tables': 5, 'num_chairs': 3})
    body = resp.get_json() or {}
    check('configure 5+3 accepted', resp.status_code == 200, str(body))
    resp = client.get(f'/api/tables/branch/{branch_a}/config')
    cfg = (resp.get_json() or {}).get('config', {})
    check('config reports 5 tables', cfg.get('num_tables') == 5, str(cfg))
    check('config reports 3 chairs', cfg.get('num_chairs') == 3, str(cfg))
    check('config reports allocation 8', cfg.get('total_resources') == 8, str(cfg))

    print('=== TEST 2: INVALID ALLOCATION (6+3 = 9 > 8) REJECTED SERVER-SIDE ===')
    resp = client.post(f'/api/tables/branch/{branch_a}/configure',
                       json={'num_tables': 6, 'num_chairs': 3})
    check('over-allocation rejected (400)', resp.status_code == 400, str(resp.get_json()))
    resp = client.get(f'/api/tables/branch/{branch_a}/config')
    cfg = (resp.get_json() or {}).get('config', {})
    check('configuration unchanged after rejection', cfg.get('num_tables') == 5, str(cfg))

    # API-direct bypass attempts must be equally blocked
    resp = client.post(f'/api/tables/branch/{branch_a}/configure',
                       json={'num_tables': 8, 'num_chairs': 8})
    check('raw API bypass rejected (400)', resp.status_code == 400, str(resp.get_json()))

    print('=== TEST 3: CUSTOMER SEES ALL BRANCH RESOURCES ===')
    login_customer(email_a)
    resp = client.get(f'/api/tables/branch/{branch_a}')
    tables = (resp.get_json() or {}).get('tables', [])
    check('8 resources listed', len(tables) == 8, f'got {len(tables)}')
    names = sorted(t['table_number'] for t in tables)
    check('clean auto numbering',
          names == ['Chair 1', 'Chair 2', 'Chair 3', 'Table 1', 'Table 2',
                    'Table 3', 'Table 4', 'Table 5'], str(names))
    table3 = next((t for t in tables if t['table_number'] == 'Table 3'), None)
    check('Table 3 available', bool(table3) and table3['available'] is True, str(table3))
    resource_types = {t['resource_type'] for t in tables}
    check('structured resource types present', resource_types == {'TABLE', 'CHAIR'}, str(resource_types))

    print('=== TEST 4 + 9: RESERVATION LOCKING & CONCURRENT SELECTION ===')
    resp = client.post(f"/api/tables/{table3['id']}/reserve")
    check('customer A reserves Table 3', resp.status_code == 200, str(resp.get_json()))

    # Customer B must not be able to take Table 3
    client.post('/api/auth/logout')
    login_customer(email_b)
    resp = client.post(f"/api/tables/{table3['id']}/reserve")
    check('customer B rejected on occupied Table 3 (409)', resp.status_code == 409, str(resp.get_json()))

    # Concurrent attempt: two fresh sessions racing for the same free resource
    chair2 = next(t for t in tables if t['table_number'] == 'Chair 2')
    results = {}

    def racer(name, email):
        c = app.test_client()
        c.post('/api/auth/customer/login', json={'identifier': email, 'password': 'test123'})
        r = c.post(f'/api/tables/{chair2["id"]}/reserve')
        results[name] = r.status_code
        c.post('/api/auth/logout')

    t1 = threading.Thread(target=racer, args=('A', email_a))
    t2 = threading.Thread(target=racer, args=('B', email_b))
    t1.start(); t2.start(); t1.join(); t2.join()
    winners = [n for n, code in results.items() if code == 200]
    check('exactly one concurrent reservation succeeds', len(winners) == 1, str(results))

    print('=== TEST 5: ORDER STORES RESTAURANT/BRANCH/RESOURCE/CUSTOMER ===')
    # Customer A currently holds Chair 2 (won the race). Order it.
    login_customer(email_a)
    resp = client.post('/api/orders', json={
        'restaurant_id': restaurant_id, 'branch_id': branch_a,
        'resource_id': chair2['id'], 'items': [{'item_id': item_id, 'quantity': 2}]})
    order_body = resp.get_json() or {}
    check('order created', resp.status_code == 201, str(order_body))
    order = order_body.get('order', {})
    check('order has restaurant_id', order.get('restaurant_id') == restaurant_id, str(order))
    check('order has branch_id', order.get('branch_id') == branch_a, str(order))
    check('order has resource_id', order.get('resource_id') == chair2['id'], str(order))
    check('order has resource_type CHAIR', order.get('resource_type') == 'CHAIR', str(order))
    check('order has resource_number 2', order.get('resource_number') == 2, str(order))
    check('order has customer', order.get('customer_id') == _created['customers'][0], str(order))
    check('order status starts PENDING', order.get('status') == 'PENDING', str(order))
    order_id = order.get('id')

    # Creating the order must bind the resource to the order (no drift)
    with app.app_context():
        res = db.session.get(RestaurantTable, chair2['id'])
        check('resource bound to active order', res.active_order_id == order_id, str(res.active_order_id))
        check('resource occupied', res.occupancy == 'OCCUPIED')

    print('=== TEST 6: ACCEPT ORDER -> IN PROGRESS ===')
    login_restaurant(data['creds']['branch'])
    resp = client.get(f'/api/orders/restaurant/{restaurant_id}')
    orders = (resp.get_json() or {}).get('orders', [])
    pending = [o for o in orders if o['status'] == 'PENDING']
    in_prog = [o for o in orders if o['status'] in ('ACCEPTED', 'PREPARING', 'READY')]
    check('order appears in NEW bucket', any(o['id'] == order_id for o in pending), str(len(orders)))
    check('in-progress bucket empty before accept', len(in_prog) == 0, str(len(in_prog)))
    check('completed bucket empty before completion', not any(o['status'] == 'COMPLETED' for o in orders))

    resp = client.post(f'/api/orders/{order_id}/status',
                       json={'status': 'ACCEPTED', 'preparation_minutes': 15})
    check('accept order succeeds', resp.status_code == 200, str(resp.get_json()))
    resp = client.get(f'/api/orders/restaurant/{restaurant_id}')
    orders = (resp.get_json() or {}).get('orders', [])
    pending = [o for o in orders if o['status'] == 'PENDING']
    in_prog = [o for o in orders if o['status'] in ('ACCEPTED', 'PREPARING', 'READY')]
    check('order moved NEW -> IN PROGRESS (no duplicate)', len(pending) == 0
          and any(o['id'] == order_id for o in in_prog), f'pending={len(pending)}')
    resp = client.get(f'/api/orders/pending-count/{restaurant_id}')
    check('pending badge count now 0', (resp.get_json() or {}).get('pending_count') == 0, str(resp.get_json()))

    print('=== TEST 7: COMPLETE ORDER -> RESOURCE FREED, ORDER KEPT ===')
    resp = client.post(f'/api/orders/{order_id}/complete')
    body = resp.get_json() or {}
    check('complete order succeeds', resp.status_code == 200, str(body))
    check('order marked COMPLETED', body.get('order', {}).get('status') == 'COMPLETED', str(body))
    check('completed_at recorded', bool(body.get('order', {}).get('completed_at')))
    resp = client.get(f'/api/orders/restaurant/{restaurant_id}')
    orders = (resp.get_json() or {}).get('orders', [])
    completed = [o for o in orders if o['status'] == 'COMPLETED']
    check('order now in COMPLETED bucket', any(o['id'] == order_id for o in completed), str(len(completed)))
    with app.app_context():
        res = db.session.get(RestaurantTable, chair2['id'])
        check('resource released after completion', res.occupancy == 'AVAILABLE'
              and res.active_order_id is None, f'{res.occupancy}/{res.active_order_id}')
        hist = OrderStatusHistory.query.filter_by(order_id=order_id).all()
        check('status history preserved', len(hist) >= 2, str(len(hist)))
    # Another customer can select the freed resource
    login_customer(email_b)
    resp = client.post(f"/api/tables/{chair2['id']}/reserve")
    check('freed resource re-selectable by another customer', resp.status_code == 200, str(resp.get_json()))
    client.post(f"/api/tables/{chair2['id']}/release")

    print('=== TEST 8: AUTHORIZATION (cross-branch / cross-role) ===')
    login_restaurant(data['creds']['branch'])
    resp = client.post(f'/api/tables/branch/{branch_b}/configure',
                       json={'num_tables': 2, 'num_chairs': 0})
    check('branch user blocked from other branch config (403)', resp.status_code == 403, str(resp.get_json()))
    resp = client.get(f'/api/tables/branch/{branch_b}/config')
    check('branch user blocked from other branch inventory (403)', resp.status_code == 403, str(resp.get_json()))
    # Branch B configured by its OWN branch user, then branch A user tries to complete an order there
    client.post('/api/auth/logout')
    login_restaurant(data['creds']['branch2'])
    resp = client.post(f'/api/tables/branch/{branch_b}/configure', json={'num_tables': 2, 'num_chairs': 2})
    check('branch B user configures branch B', resp.status_code == 200, str(resp.get_json()))
    # Primary user is NOT allowed to configure tables & chairs (branch-user-only feature)
    client.post('/api/auth/logout')
    login_restaurant(data['creds']['primary'])
    resp = client.post(f'/api/tables/branch/{branch_b}/configure', json={'num_tables': 2, 'num_chairs': 2})
    check('primary user blocked from resource configuration (403)', resp.status_code == 403, str(resp.get_json()))
    login_customer(email_a)
    b2_res = client.get(f'/api/tables/branch/{branch_b}').get_json()['tables']
    b2_seat = next(t for t in b2_res if t['available'])
    client.post(f"/api/tables/{b2_seat['id']}/reserve")
    resp = client.post('/api/orders', json={
        'restaurant_id': restaurant_id, 'branch_id': branch_b,
        'resource_id': b2_seat['id'], 'items': [{'item_id': item_id, 'quantity': 1}]})
    b2_order = (resp.get_json() or {}).get('order', {})
    check('branch B order created', resp.status_code == 201, str(resp.get_json()))
    login_restaurant(data['creds']['branch'])  # branch A user
    resp = client.post(f"/api/orders/{b2_order['id']}/complete")
    check('branch A user blocked from branch B order (403)', resp.status_code == 403, str(resp.get_json()))

    # Customer cannot touch staff APIs
    login_customer(email_a)
    resp = client.post(f'/api/tables/branch/{branch_a}/configure',
                       json={'num_tables': 1, 'num_chairs': 1})
    check('customer blocked from resource configuration (403)', resp.status_code == 403, str(resp.get_json()))
    resp = client.post(f'/api/orders/{order_id}/complete')
    check('customer blocked from completing orders (403)', resp.status_code == 403, str(resp.get_json()))

    print('=== TEST 10: CUSTOMER ACTIVE SESSION PERSISTS ACROSS LOGOUT/LOGIN ===')
    login_customer(email_b)
    ts = client.get(f'/api/tables/branch/{branch_a}').get_json()['tables']
    table4 = next(t for t in ts if t['table_number'] == 'Table 4')
    r = client.post(f"/api/tables/{table4['id']}/reserve")
    check('reserve Table 4 accepted', r.status_code == 200, str(r.get_json()))

    # Logout does NOT end the restaurant session.
    client.post('/api/auth/logout')
    login_customer(email_b)
    sess = (client.get('/api/auth/customer/active-session').get_json() or {}).get('session', {})
    check('session ACTIVE after logout/login', bool(sess) and sess.get('status') == 'ACTIVE', str(sess))
    check('session keeps resource context', sess.get('resource_id') == table4['id'], str(sess))
    check('session keeps branch context', sess.get('branch_id') == branch_a, str(sess))
    check('session keeps restaurant context', sess.get('restaurant_id') == restaurant_id, str(sess))

    # Place an order -> session becomes ORDER_PLACED.
    r = client.post('/api/orders', json={
        'restaurant_id': restaurant_id, 'branch_id': branch_a,
        'resource_id': table4['id'], 'items': [{'item_id': item_id, 'quantity': 1}]})
    sess_order_id = (r.get_json() or {}).get('order', {}).get('id')
    check('order placed in restored flow', r.status_code == 201, str(r.get_json()))
    check('session bound to order id', bool(sess_order_id), str(sess_order_id))

    # Order still active after another logout/login.
    client.post('/api/auth/logout')
    login_customer(email_b)
    sess = (client.get('/api/auth/customer/active-session').get_json() or {}).get('session', {})
    check('session ORDER_PLACED after logout/login', sess.get('status') == 'ORDER_PLACED', str(sess))
    check('session still bound to the same order', sess.get('active_order_id') == sess_order_id, str(sess))

    # One active order per customer: second order blocked.
    r = client.post('/api/orders', json={
        'restaurant_id': restaurant_id, 'branch_id': branch_a,
        'resource_id': table4['id'], 'items': [{'item_id': item_id, 'quantity': 1}]})
    check('second active order blocked (409)', r.status_code == 409, str(r.get_json()))

    # Customer cannot reserve another resource while an order is active.
    free_seat = next(t for t in client.get(f'/api/tables/branch/{branch_a}').get_json()['tables']
                     if t['table_number'] != 'Table 4' and t['available'])
    r = client.post(f"/api/tables/{free_seat['id']}/reserve")
    check('customer blocked from second resource while order active (409)',
          r.status_code == 409, str(r.get_json()))

    # Branch completes the order -> session COMPLETED, resource released.
    login_restaurant(data['creds']['branch'])
    r = client.post(f'/api/orders/{sess_order_id}/complete')
    check('order completed by branch user', r.status_code == 200, str(r.get_json()))
    login_customer(email_b)
    sess = (client.get('/api/auth/customer/active-session').get_json() or {}).get('session')
    check('active session ended after order completion', sess is None, str(sess))
    ts = client.get(f'/api/tables/branch/{branch_a}').get_json()['tables']
    t4_after = next(t for t in ts if t['table_number'] == 'Table 4')
    check('Table 4 released after completion', t4_after.get('available') is True, str(t4_after))
    client.post('/api/auth/logout')


def cleanup():
    with app.app_context():
        rid = _created.get('restaurant')
        if not rid:
            return
        user_ids = _created['users']
        customer_ids = _created['customers']
        # Clear resource->order references BEFORE deleting orders (FK constraint).
        db.session.query(RestaurantTable).filter_by(restaurant_id=rid).update(
            {RestaurantTable.active_order_id: None}, synchronize_session=False)
        # Detach sessions from orders/customers before those rows are deleted.
        db.session.query(CustomerSession).filter_by(restaurant_id=rid).update(
            {CustomerSession.active_order_id: None}, synchronize_session=False)
        db.session.commit()
        AuditLog.query.filter(
            (AuditLog.user_id.in_(user_ids + customer_ids))
            | (AuditLog.restaurant_id == rid)
        ).delete(synchronize_session=False)
        order_ids = db.select(CustomerOrder.id).where(CustomerOrder.restaurant_id == rid)
        CustomerOrderItem.query.filter(CustomerOrderItem.order_id.in_(order_ids)).delete(synchronize_session=False)
        OrderStatusHistory.query.filter(OrderStatusHistory.order_id.in_(order_ids)).delete(synchronize_session=False)
        CustomerOrder.query.filter_by(restaurant_id=rid).delete(synchronize_session=False)
        CustomerSession.query.filter(CustomerSession.customer_id.in_(customer_ids)).delete(synchronize_session=False)
        RestaurantTable.query.filter_by(restaurant_id=rid).delete(synchronize_session=False)
        RestaurantItem.query.filter(RestaurantItem.id.in_(_created['items'])).delete(synchronize_session=False)
        RestaurantCategory.query.filter(
            RestaurantCategory.id.in_(_created['categories'])).delete(synchronize_session=False)
        UserBranch.query.filter(
            (UserBranch.restaurant_id == rid) | (UserBranch.user_id.in_(user_ids))
        ).delete(synchronize_session=False)
        User.query.filter(User.id.in_(user_ids)).delete(synchronize_session=False)
        Branch.query.filter(Branch.id.in_(_created['branches'])).delete(synchronize_session=False)
        Customer.query.filter(Customer.id.in_(_created['customers'])).delete(synchronize_session=False)
        Restaurant.query.filter_by(id=rid).delete(synchronize_session=False)
        db.session.commit()
        print('\nCleanup: all test data removed.')
        return rid


def sweep_leftovers(previous_id=None):
    """Remove any rows left behind by an earlier aborted run (same name pattern)."""
    with app.app_context():
        leftovers = Restaurant.query.filter(
            Restaurant.restaurant_name.like('Resource Test Risto %')).all()
        for r in leftovers:
            if previous_id is not None and r.id == previous_id:
                continue
            rid = r.id
            tables = [t.id for t in RestaurantTable.query.filter_by(restaurant_id=rid).all()]
            items = [i.id for i in RestaurantItem.query.filter_by(restaurant_id=rid).all()]
            cats = [c.id for c in RestaurantCategory.query.filter_by(restaurant_id=rid).all()]
            branches = [b.id for b in Branch.query.filter_by(restaurant_id=rid).all()]
            users = [u.id for u in User.query.filter_by(restaurant_id=rid).all()]
            # Test customers share the rf_ name pattern; remove them + their audit trail.
            leftover_customers = Customer.query.filter(
                Customer.email.like('rf_%@test.com')).all()
            customer_ids = [c.id for c in leftover_customers]
            order_ids = db.select(CustomerOrder.id).where(CustomerOrder.restaurant_id == rid)
            db.session.query(RestaurantTable).filter_by(restaurant_id=rid).update(
                {RestaurantTable.active_order_id: None}, synchronize_session=False)
            if customer_ids:
                db.session.query(CustomerSession).filter_by(restaurant_id=rid).update(
                    {CustomerSession.active_order_id: None}, synchronize_session=False)
            db.session.commit()
            CustomerOrderItem.query.filter(CustomerOrderItem.order_id.in_(order_ids)).delete(synchronize_session=False)
            OrderStatusHistory.query.filter(OrderStatusHistory.order_id.in_(order_ids)).delete(synchronize_session=False)
            AuditLog.query.filter(
                (AuditLog.user_id.in_(users + customer_ids))
                | (AuditLog.restaurant_id == rid)
            ).delete(synchronize_session=False)
            CustomerOrder.query.filter_by(restaurant_id=rid).delete(synchronize_session=False)
            if customer_ids:
                CustomerSession.query.filter(CustomerSession.customer_id.in_(customer_ids)).delete(synchronize_session=False)
            RestaurantTable.query.filter(RestaurantTable.id.in_(tables)).delete(synchronize_session=False)
            RestaurantItem.query.filter(RestaurantItem.id.in_(items)).delete(synchronize_session=False)
            RestaurantCategory.query.filter(RestaurantCategory.id.in_(cats)).delete(synchronize_session=False)
            UserBranch.query.filter(
                (UserBranch.restaurant_id == rid) | (UserBranch.user_id.in_(users))
            ).delete(synchronize_session=False)
            User.query.filter(User.id.in_(users)).delete(synchronize_session=False)
            Branch.query.filter(Branch.id.in_(branches)).delete(synchronize_session=False)
            if customer_ids:
                Customer.query.filter(Customer.id.in_(customer_ids)).delete(synchronize_session=False)
            Restaurant.query.filter_by(id=rid).delete(synchronize_session=False)
            db.session.commit()
            print(f'Swept leftover test restaurant #{rid}.')


if __name__ == '__main__':
    removed_id = None
    try:
        data = setup_data()
        run_tests(data)
    finally:
        try:
            removed_id = cleanup()
        except Exception as exc:  # pragma: no cover
            print(f'Cleanup warning: {exc}')
            with app.app_context():
                db.session.rollback()
    try:
        sweep_leftovers(removed_id)
    except Exception as exc:  # pragma: no cover
        print(f'Sweep warning: {exc}')
        with app.app_context():
            db.session.rollback()
    print()
    print(f'RESULTS: {len(PASS)} passed, {len(FAIL)} failed')
    if FAIL:
        print('FAILED CHECKS:')
        for name in FAIL:
            print(f'  - {name}')
        sys.exit(1)
    print('ALL RESOURCE FLOW TESTS PASSED')




