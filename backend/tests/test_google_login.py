"""
Automated Google Sign-In flow tests (using mocked token verification).

Run:  python tests/test_google_login.py

Covers all four required cases:
  TEST A: No customer exists            -> customer is created
  TEST B: Customer exists by email,
          google_id NULL                -> same customer linked, no duplicate
  TEST C: Customer exists by google_id  -> same customer logs in, no duplicate
  TEST D: Customer exists with different
          google_id                     -> rejected safely (409), no corruption

Also tests:
  - Invalid/empty ID token -> 400
  - Email not verified     -> 401

IMPORTANT:
  These tests use an in-memory SQLite database (NOT the production database)
  and MOCK the Google token verification, so no real Google credentials are
  needed and no data is sent to Google.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# SAFETY: force an in-memory SQLite database BEFORE create_app() runs.
# create_app() reads DATABASE_URL at call time; load_dotenv() does not
# override pre-set environment variables, so setting it here guarantees
# this test NEVER touches the production PostgreSQL database.
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['GOOGLE_CLIENT_ID'] = 'test-client-id.apps.googleusercontent.com'

from unittest.mock import patch  # noqa: E402
from app import create_app, db  # noqa: E402
from app.models import Customer  # noqa: E402


test_app = create_app()
test_app.config['TESTING'] = True

# HARD SAFETY CHECK — abort immediately if we are not on SQLite.
with test_app.app_context():
    uri = test_app.config['SQLALCHEMY_DATABASE_URI']
    assert uri.startswith('sqlite'), (
        f'REFUSING TO RUN TESTS AGAINST NON-SQLITE DATABASE: {uri}'
    )
    print(f'Safety check OK — test database: {uri}')

with test_app.app_context():
    db.create_all()

client = test_app.test_client()

PASS = []
FAIL = []


def check(name, condition):
    if condition:
        PASS.append(name)
        print(f'  PASS  {name}')
    else:
        FAIL.append(name)
        print(f'  FAIL  {name}')


def make_claims(email, name, google_sub, verified=True):
    """Build a mock verified-claims dict matching google.py output."""
    return {
        'google_id': google_sub,
        'email': email.lower().strip(),
        'email_verified': verified,
        'name': name,
        'given_name': name.split()[0] if name else '',
        'family_name': name.split()[-1] if name else '',
        'picture': '',
    }


def google_login_with_mock(email, name, google_sub, verified=True):
    """Call /api/auth/google with mocked verify_google_id_token."""
    claims = make_claims(email, name, google_sub, verified)
    with patch('app.auth.google.verify_google_id_token', return_value=claims):
        return client.post('/api/auth/google',
                           json={'id_token': 'fake-token'})


# TEST A: No customer exists -> create new
print('=== TEST A: No customer exists -> create new ===')
with test_app.app_context():
    Customer.query.delete()
    db.session.commit()

resp = google_login_with_mock('mohamed@test.com', 'Mohamed Tarek', 'sub_new_123')
data = resp.get_json() or {}
check('TEST A: HTTP 200', resp.status_code == 200)
check('TEST A: ok=true', data.get('ok') is True)
check('TEST A: password_required=true', data.get('password_required') is True)
check('TEST A: role=CUSTOMER', data.get('user', {}).get('role') == 'CUSTOMER')
check('TEST A: user_type=customer', data.get('user', {}).get('user_type') == 'customer')
check('TEST A: redirect=/customer/password-setup', data.get('redirect') == '/customer/password-setup')

with test_app.app_context():
    cust = Customer.query.filter_by(email='mohamed@test.com').first()
    check('TEST A: customer exists in DB', cust is not None)
    check('TEST A: name stored', cust.name == 'Mohamed Tarek')
    check('TEST A: google_id stored', cust.google_id == 'sub_new_123')
    check('TEST A: password_hash empty', cust.password_hash == '')
    check('TEST A: status ACTIVE', cust.status == 'ACTIVE')

me = client.get('/api/auth/me').get_json() or {}
check('TEST A: no normal session before password setup', me.get('user') is None)
setup = client.get('/api/auth/google/password-setup')
check('TEST A: setup status HTTP 200', setup.status_code == 200)
setup_data = setup.get_json() or {}
check('TEST A: setup returns username', setup_data.get('user', {}).get('username') == 'mohamed')
setup_resp = client.post('/api/auth/google/password-setup', json={
    'username': 'mohamed',
    'password': 'newpass123',
    'confirm_password': 'newpass123',
})
check('TEST A: setup save HTTP 200', setup_resp.status_code == 200)
me = client.get('/api/auth/me').get_json() or {}
check('TEST A: session after password setup', me.get('user') is not None)
check('TEST A: session role=CUSTOMER', me.get('user', {}).get('role') == 'CUSTOMER')
with test_app.app_context():
    check('TEST A: password hash saved', Customer.query.filter_by(email='mohamed@test.com').first().password_hash != '')
client.post('/api/auth/logout')

# TEST B: Customer exists by email, google_id NULL -> link, no duplicate
print('=== TEST B: Existing customer by email (google_id NULL) -> link ===')
with test_app.app_context():
    Customer.query.delete()
    db.session.commit()
    existing = Customer(
        name='Mohamed Tarek',
        username='mohamed',
        email='mohamed@test.com',
        password_hash='x',
        status='ACTIVE',
    )
    db.session.add(existing)
    db.session.commit()
    existing_id = existing.id

resp = google_login_with_mock('mohamed@test.com', 'Mohamed Tarek', 'sub_link_456')
data = resp.get_json() or {}
check('TEST B: HTTP 200', resp.status_code == 200)
check('TEST B: ok=true', data.get('ok') is True)
check('TEST B: same customer id reused', data.get('user', {}).get('id') == existing_id)

with test_app.app_context():
    count = Customer.query.filter_by(email='mohamed@test.com').count()
    check('TEST B: no duplicate created (count == 1)', count == 1)
    cust = Customer.query.get(existing_id)
    check('TEST B: google_id linked', cust.google_id == 'sub_link_456')
    check('TEST B: existing name preserved', cust.name == 'Mohamed Tarek')
    check('TEST B: existing username preserved', cust.username == 'mohamed')
    check('TEST B: existing password untouched', cust.password_hash == 'x')

me = client.get('/api/auth/me').get_json() or {}
check('TEST B: /me authenticated', me.get('user') is not None)
client.post('/api/auth/logout')

# TEST C: Customer exists by google_id -> direct login, no duplicate
print('=== TEST C: Customer exists by google_id -> direct login ===')
with test_app.app_context():
    Customer.query.delete()
    db.session.commit()
    existing = Customer(
        name='Mohamed Tarek',
        username='mohamed',
        email='mohamed@test.com',
        google_id='sub_return_789',
        password_hash='x',
        status='ACTIVE',
    )
    db.session.add(existing)
    db.session.commit()
    existing_id = existing.id

resp = google_login_with_mock('mohamed@test.com', 'Mohamed Tarek', 'sub_return_789')
data = resp.get_json() or {}
check('TEST C: HTTP 200', resp.status_code == 200)
check('TEST C: ok=true', data.get('ok') is True)
check('TEST C: same customer id reused', data.get('user', {}).get('id') == existing_id)

with test_app.app_context():
    count = Customer.query.count()
    check('TEST C: no duplicate created (count == 1)', count == 1)
    cust = Customer.query.get(existing_id)
    check('TEST C: data unchanged (name)', cust.name == 'Mohamed Tarek')
    check('TEST C: data unchanged (google_id)', cust.google_id == 'sub_return_789')
    check('TEST C: data unchanged (password)', cust.password_hash == 'x')
client.post('/api/auth/logout')

# TEST D: Email exists but linked to DIFFERENT google_id -> reject 409
print('=== TEST D: Email linked to different google_id -> 409 ===')
with test_app.app_context():
    Customer.query.delete()
    db.session.commit()
    existing = Customer(
        name='Other Person',
        username='other',
        email='mohamed@test.com',
        google_id='sub_other_999',
        password_hash='x',
        status='ACTIVE',
    )
    db.session.add(existing)
    db.session.commit()

resp = google_login_with_mock('mohamed@test.com', 'Mohamed Tarek', 'sub_attacker_111')
check('TEST D: HTTP 409', resp.status_code == 409)

with test_app.app_context():
    cust = Customer.query.filter_by(email='mohamed@test.com').first()
    check('TEST D: existing google_id NOT overwritten',
          cust.google_id == 'sub_other_999')
    check('TEST D: existing name NOT overwritten', cust.name == 'Other Person')
    count = Customer.query.count()
    check('TEST D: no duplicate created (count == 1)', count == 1)
me = client.get('/api/auth/me').get_json() or {}
check('TEST D: no session created', me.get('user') is None)

# TEST E: Email exists with google_id = '' (empty string) -> still linkable
print("=== TEST E: Customer with google_id='' -> linkable ===")
with test_app.app_context():
    Customer.query.delete()
    db.session.commit()
    existing = Customer(
        name='Mohamed Tarek',
        username='mohamed',
        email='mohamed@test.com',
        google_id='',
        password_hash='x',
        status='ACTIVE',
    )
    db.session.add(existing)
    db.session.commit()
    existing_id = existing.id

resp = google_login_with_mock('mohamed@test.com', 'Mohamed Tarek', 'sub_empty_222')
data = resp.get_json() or {}
check('TEST E: HTTP 200', resp.status_code == 200)
with test_app.app_context():
    cust = Customer.query.get(existing_id)
    check("TEST E: google_id linked from ''", cust.google_id == 'sub_empty_222')
    count = Customer.query.count()
    check('TEST E: no duplicate created (count == 1)', count == 1)
client.post('/api/auth/logout')

# TEST F: Missing ID token -> 400
print('=== TEST F: Missing ID token -> 400 ===')
resp = client.post('/api/auth/google', json={})
check('TEST F: HTTP 400', resp.status_code == 400)

# TEST G: Email not verified -> 401, no customer created
# NOTE: the email_verified check lives INSIDE verify_google_id_token (google.py),
# so mocking with email_verified=False bypasses it. To test the real behavior we
# simulate what google.py does when email_verified is false: raise ValueError.
print('=== TEST G: Unverified email -> 401 ===')
with patch('app.auth.google.verify_google_id_token',
           side_effect=ValueError('Email not verified by Google')):
    resp = client.post('/api/auth/google', json={'id_token': 'unverified-token'})
check('TEST G: HTTP 401', resp.status_code == 401)
with test_app.app_context():
    count = Customer.query.filter_by(email='unverified@test.com').count()
    check('TEST G: no customer created', count == 0)
me = client.get('/api/auth/me').get_json() or {}
check('TEST G: no session created', me.get('user') is None)

# TEST H: Verification error (invalid token) -> 401
print('=== TEST H: Invalid token (ValueError) -> 401 ===')
with patch('app.auth.google.verify_google_id_token',
           side_effect=ValueError('Invalid Google authentication token')):
    resp = client.post('/api/auth/google', json={'id_token': 'bad-token'})
check('TEST H: HTTP 401', resp.status_code == 401)
me = client.get('/api/auth/me').get_json() or {}
check('TEST H: no session created', me.get('user') is None)

# TEST I: Role escalation check — google login NEVER creates non-CUSTOMER
print('=== TEST I: Only CUSTOMER role assigned ===')
with test_app.app_context():
    Customer.query.delete()
    db.session.commit()
resp = google_login_with_mock('role@test.com', 'Role Test', 'sub_role_333')
data = resp.get_json() or {}
check('TEST I: user_type=customer', data.get('user', {}).get('user_type') == 'customer')
check('TEST I: role=CUSTOMER', data.get('user', {}).get('role') == 'CUSTOMER')
with test_app.app_context():
    cust = Customer.query.filter_by(email='role@test.com').first()
    check('TEST I: row is in customers table', cust is not None)

# ---------------------------------------------------------------------------
print()
print('=========================================')
print(f'PASSED: {len(PASS)}   FAILED: {len(FAIL)}')
if FAIL:
    print('Failed checks:')
    for name in FAIL:
        print(f'  - {name}')
print('=========================================')
sys.exit(1 if FAIL else 0)
