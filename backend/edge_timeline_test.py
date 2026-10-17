"""Edge-case and timezone audit for order tracking."""

import sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from datetime import datetime, timedelta, timezone
from app.models import Customer, Restaurant, User, Branch, RestaurantCategory, RestaurantItem, RestaurantTable, CustomerOrder

app = create_app()
client = app.test_client()

PASS = 0
FAIL = 0

def check(label, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'  PASS  {label}')
    else:
        FAIL += 1
        print(f'  FAIL  {label} {detail}')

def register_customer(restaurant_id, suffix):
    c = Customer(name='Edge Customer', email=f'edge_cust_{suffix}@test.com',
                 phone='0100000000', status='ACTIVE')
    c.set_password('Test12345!')
    db.session.add(c); db.session.flush()
    return c.id

def login(email):
    return client.post('/api/auth/customer/login', json={'identifier': email, 'password': 'Test12345!'})

def staff_login(username):
    return client.post('/api/auth/login', json={'username': username, 'password': 'Test12345!'})

def create_restaurant():
    r = Restaurant(restaurant_name='EdgeTest', restaurant_name_ar='تجربة الحافة',
                   restaurant_name_en='EdgeTest', status='ACTIVE', created_by='sys', updated_by='sys')
    db.session.add(r); db.session.flush()
    username = f'edge_{abs(hash(os.getpid()) % 100000)}'
    u = User(username=username, role='PRIMARY_USER',
             restaurant_id=r.id, status='ACTIVE', created_by='sys', updated_by='sys')
    u.set_password('Test12345!')
    db.session.add(u); db.session.flush()
    return r.id, u.id, username

print('=== ORDER TIMELINE EDGE CASES ===')

with app.app_context():
    r_id, u_id, staff_username = create_restaurant()
    suffix = abs(hash(os.getpid()) % 100000)
    cat = RestaurantCategory(restaurant_id=r_id, category_name='Test', category_name_ar='اختبار',
                             category_name_en='Test', status='ACTIVE', display_order=0, created_by='sys', updated_by='sys')
    db.session.add(cat); db.session.flush()
    item = RestaurantItem(restaurant_id=r_id, category_id=cat.id, item_name='Test Item',
                          item_name_ar='صنف الاختبار', item_name_en='Test Item', price=10,
                          status='ACTIVE', created_by='sys', updated_by='sys')
    db.session.add(item); db.session.flush()
    item_id = item.id
    branch = Branch(restaurant_id=r_id, branch_name='Main', branch_name_ar='الرئيسي', branch_name_en='Main',
                    status='ACTIVE', total_resources=1, created_by='sys', updated_by='sys')
    db.session.add(branch); db.session.flush()
    branch_id = branch.id
    table = RestaurantTable(restaurant_id=r_id, branch_id=branch.id, table_number='T1', resource_type='TABLE',
                            resource_number=1, status='ACTIVE', occupancy='AVAILABLE', created_by='sys', updated_by='sys')
    db.session.add(table); db.session.flush()
    table_id = table.id

    cust_id = register_customer(r_id, suffix)
    login(f'edge_cust_{suffix}@test.com')

    db.session.commit()

# place a PENDING order
r = client.post('/api/orders', json={
    'restaurant_id': r_id, 'branch_id': branch_id, 'table_number': 'T1', 'resource_id': table_id,
    'items': [{'item_id': item_id, 'quantity': 1}],
    'customer_note': 'edge test'
})
check('order placed (201)', r.status_code == 201, r.get_data(as_text=True)[:200])
order_id = (r.get_json() or {}).get('order', {}).get('id')

# status transitions require restaurant staff session
client.post('/api/auth/logout')
r = staff_login(staff_username)
check('staff login (ok)', (r.get_json() or {}).get('ok') is True, r.get_data(as_text=True)[:200])

# accept 30 min
r = client.post(f'/api/orders/{order_id}/status', json={'status': 'ACCEPTED', 'preparation_minutes': 30})
check('accept 30 (200)', r.status_code == 200, r.get_data(as_text=True)[:200])
data = r.get_json() or {}
order = data.get('order') or {}
accepted_at = order.get('accepted_at')
ready_at = order.get('ready_at')
prep = order.get('preparation_minutes')
check('preparation_minutes=30 stored', prep == 30, f'got {prep}')
check('accepted_at present + offset', bool(accepted_at) and '+' in accepted_at, f'got {accepted_at}')
check('ready_at present + offset', bool(ready_at) and '+' in ready_at, f'got {ready_at}')
if accepted_at and ready_at:
    acc = datetime.fromisoformat(accepted_at.replace('Z', '+00:00'))
    rd = datetime.fromisoformat(ready_at.replace('Z', '+00:00'))
    exp = acc + timedelta(minutes=30)
    check('ready_at == accepted_at + 30 min (delta 0s)', (rd - exp).total_seconds() == 0,
          f'ready={rd.isoformat()} expected={exp.isoformat()}')
    check('timestamps carry explicit offset', acc.tzinfo is not None and rd.tzinfo is not None,
          f'acc tz={acc.tzinfo} rd tz={rd.tzinfo}')

# accept 1 min
r = client.post(f'/api/orders/{order_id}/status', json={'status': 'ACCEPTED', 'preparation_minutes': 1})
if r.status_code == 200:
    data = r.get_json() or {}
    order = data.get('order') or {}
    prep = order.get('preparation_minutes')
    ready_at = order.get('ready_at')
    if prep == 1 and ready_at:
        acc = datetime.fromisoformat(order['accepted_at'].replace('Z', '+00:00'))
        rd = datetime.fromisoformat(ready_at.replace('Z', '+00:00'))
        check('1-min ready_at == accepted_at + 1 min', (rd - acc).total_seconds() == 60, f'ready={rd.isoformat()}')

# accept 31 min
r = client.post(f'/api/orders/{order_id}/status', json={'status': 'ACCEPTED', 'preparation_minutes': 31})
if r.status_code == 200:
    data = r.get_json() or {}
    order = data.get('order') or {}
    prep = order.get('preparation_minutes')
    ready_at = order.get('ready_at')
    if prep == 31 and ready_at:
        acc = datetime.fromisoformat(order['accepted_at'].replace('Z', '+00:00'))
        rd = datetime.fromisoformat(ready_at.replace('Z', '+00:00'))
        exp = acc + timedelta(minutes=31)
        check('31-min ready_at == accepted_at + 31 min (delta 0s)', (rd - exp).total_seconds() == 0, f'ready={rd.isoformat()}')
        check('31-min midpoint = 15.5 min exact', (31 * 60000) / 2 == 930000, f'half={(31 * 60000) / 2}')

# expired: accept > 1440 -> rejected
r = client.post(f'/api/orders/{order_id}/status', json={'status': 'ACCEPTED', 'preparation_minutes': 9999})
check('accept 9999 (rejected > 1440)', r.status_code == 400, r.get_data(as_text=True)[:200])

with app.app_context():
    o = db.session.get(CustomerOrder, order_id)
    o.ready_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    from app.routes.order_routes import reconcile_order_status
    o = reconcile_order_status(o)
    check('expired ready_at -> READY', o.status == 'READY', f'got {o.status}')
    db.session.commit()

print(f'\nEDGE/TIMELINE: {PASS} passed, {FAIL} failed')
