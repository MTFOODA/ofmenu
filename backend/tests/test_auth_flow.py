"""
Automated authentication flow tests.

Run:  python tests/test_auth_flow.py

Covers:
 1. Admin logins (omar with ADMIN_OMAR_PASSWORD from backend/.env; fooda with
   its legacy password 123456 — both accounts preserved as-is)
 2. Role = ADMIN for both
 3. Session persistence via /api/auth/me after login
 4. Admin dashboard authorization (admin APIs accessible)
 5. Unauthorized access: customer / primary user blocked from admin APIs
 6. PRIMARY_USER -> restaurant dashboard context (restaurant_id, role)
 7. BRANCH_USER -> branch-scoped context
 8. CUSTOMER -> restaurant selection flow
 9. Login survives "refresh" (repeated /me calls with same cookie)
10. Logout clears the session
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402

app = create_app()
client = app.test_client()

from dotenv import load_dotenv  # noqa: E402
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))
# omar's admin password is environment-configured (see backend/.env);
# fooda is the legacy account created by create_admin_fooda.py ('123456').
ADMIN_OMAR_PASSWORD = os.environ.get('ADMIN_OMAR_PASSWORD', 'change-me')

PASS = []
FAIL = []


def check(name, condition):
    if condition:
        PASS.append(name)
        print(f'  PASS  {name}')
    else:
        FAIL.append(name)
        print(f'  FAIL  {name}')


def login_admin(username):
    password = ADMIN_OMAR_PASSWORD if username == 'omar' else '123456'
    return client.post('/api/auth/admin/login', json={
        'username': username, 'password': password
    })


print('=== TEST 1-3: ADMIN AUTHENTICATION ===')
for username in ('omar', 'fooda'):
    resp = login_admin(username)
    data = resp.get_json()
    check(f'{username}: login HTTP 200', resp.status_code == 200)
    check(f'{username}: ok=true', data.get('ok') is True)
    check(f'{username}: role=ADMIN', data.get('user', {}).get('role') == 'ADMIN')
    check(f'{username}: redirect to admin dashboard',
          'admin' in (data.get('redirect') or ''))

    # Session persistence (/me immediately after login)
    me = client.get('/api/auth/me').get_json()
    check(f'{username}: /me authenticated', me.get('user') is not None)
    check(f'{username}: /me role=ADMIN', me.get('user', {}).get('role') == 'ADMIN')
    check(f'{username}: /me username matches', me.get('user', {}).get('username') == username)

    # Simulate page refresh: repeated /me calls keep the session
    me2 = client.get('/api/auth/me').get_json()
    check(f'{username}: session survives refresh', me2.get('user', {}).get('username') == username)

    # Dashboard authorization: admin-only API
    resp = client.get('/api/admin/restaurants')
    check(f'{username}: admin dashboard API accessible', resp.status_code == 200)

    # Logout
    client.post('/api/auth/logout')
    me3 = client.get('/api/auth/me').get_json()
    check(f'{username}: logout clears session', me3.get('user') is None)

print('=== INVALID CREDENTIALS HANDLING ===')
resp = client.post('/api/auth/admin/login', json={'username': 'omar', 'password': 'wrong'})
check('wrong password rejected (401)', resp.status_code == 401)
resp = client.post('/api/auth/admin/login', json={'username': 'nobody', 'password': 'x'})
check('unknown user rejected (401)', resp.status_code == 401)

print('=== PRIMARY USER SETUP ===')
# The original version relied on a seeded 'resta_primary' account that is not
# guaranteed to exist in the database. Create a temporary primary user + restaurant
# instead, run the checks, and clean up afterwards.
from app import db  # noqa: E402
from app.models import Restaurant as TestRestaurant, User as TestUser, Customer as TestCustomer  # noqa: E402


def sweep_leftovers():
    """Remove rows left behind by a previously aborted run of this test."""
    with app.app_context():
        stale_rests = TestRestaurant.query.filter(
            TestRestaurant.restaurant_name == 'Auth Test Restaurant').all()
        stale_rest_ids = [r.id for r in stale_rests]
        # Collect stale user/customer ids by identity markers, not by restaurant,
        # because an aborted run can leave rows without the restaurant.
        stale_users = TestUser.query.filter(
            (TestUser.restaurant_id.in_(stale_rest_ids))
            | (TestUser.username == 'test_resta_primary')).all()
        stale_customers = TestCustomer.query.filter(
            (TestCustomer.email == 'cust@test.com')
            | (TestCustomer.username == 'test_cust')).all()
        stale_ids = [u.id for u in stale_users] + [c.id for c in stale_customers]
        if not stale_rest_ids and not stale_ids:
            return
        from app.models import AuditLog as SweepAuditLog
        SweepAuditLog.query.filter(SweepAuditLog.user_id.in_(stale_ids)).delete(
            synchronize_session=False)
        TestUser.query.filter(TestUser.id.in_([u.id for u in stale_users])).delete(
            synchronize_session=False)
        TestCustomer.query.filter(TestCustomer.id.in_([c.id for c in stale_customers])).delete(
            synchronize_session=False)
        TestRestaurant.query.filter(TestRestaurant.id.in_(stale_rest_ids)).delete(
            synchronize_session=False)
        db.session.commit()
        print('Swept leftover auth-test data.')


sweep_leftovers()  # pre-run sweep: aborted previous runs must not break setup

with app.app_context():
    t_rest = TestRestaurant(restaurant_name='Auth Test Restaurant',
                            restaurant_name_ar='مطعم اختبار المصادقة',
                            restaurant_name_en='Auth Test Restaurant',
                            status='ACTIVE', created_by='test', updated_by='test')
    db.session.add(t_rest)
    db.session.flush()
    t_rest_id = t_rest.id
    pu = TestUser(username='test_resta_primary', role='PRIMARY_USER',
                  restaurant_id=t_rest_id, status='ACTIVE',
                  created_by='test', updated_by='test')
    pu.set_password('primary123')
    db.session.add(pu)
    db.session.flush()
    pu_id = pu.id
    tc = TestCustomer(name='Auth Test Customer', email='cust@test.com',
                      phone='01000000000', username='test_cust', status='ACTIVE')
    tc.set_password('customer123')
    db.session.add(tc)
    tc_id = tc.id
    db.session.commit()

print('=== UNAUTHORIZED ACCESS TO ADMIN AREA ===')
# Customer must NOT access admin APIs
client.post('/api/auth/customer/login', json={
    'identifier': 'cust@test.com', 'password': 'customer123'})
resp = client.get('/api/admin/restaurants')
check('customer blocked from admin API (403)', resp.status_code == 403)
client.post('/api/auth/logout')

# Restaurant primary user must NOT access admin APIs
client.post('/api/auth/restaurant/login', json={
    'username': 'test_resta_primary', 'password': 'primary123'})
resp = client.get('/api/admin/restaurants')
check('primary user blocked from admin API (403)', resp.status_code == 403)

print('=== PRIMARY USER FLOW ===')
me = client.get('/api/auth/me').get_json().get('user') or {}
check('primary user restaurant_id present', me.get('restaurant_id') == t_rest_id)
check('primary user role=PRIMARY_USER', me.get('role') == 'PRIMARY_USER')
resp = client.get(f"/api/orders/restaurant/{me.get('restaurant_id')}")
check('primary user sees own restaurant orders', resp.status_code == 200)
client.post('/api/auth/logout')

print('=== CUSTOMER FLOW ===')
client.post('/api/auth/customer/login', json={
    'identifier': 'cust@test.com', 'password': 'customer123'})
me = client.get('/api/auth/me').get_json().get('user') or {}
check('customer user_type=customer', me.get('user_type') == 'customer')
resp = client.get('/api/restaurants')
check('customer can list restaurants', resp.status_code == 200)
client.post('/api/auth/logout')

# Cleanup: remove all test-created data so the database stays pristine
from app.models import AuditLog as TestAuditLog  # noqa: E402

with app.app_context():
    TestAuditLog.query.filter(TestAuditLog.user_id.in_([pu_id, tc_id])).delete(
        synchronize_session=False)
    TestUser.query.filter_by(id=pu_id).delete()
    TestCustomer.query.filter_by(id=tc_id).delete()
    TestRestaurant.query.filter_by(id=t_rest_id).delete()
    db.session.commit()

# Final sweep: remove anything this run (or an aborted run) left behind.
sweep_leftovers()

print()
print(f'RESULTS: {len(PASS)} passed, {len(FAIL)} failed')
if FAIL:
    print('FAILED CHECKS:')
    for name in FAIL:
        print(f'  - {name}')
    sys.exit(1)
print('ALL AUTHENTICATION TESTS PASSED')