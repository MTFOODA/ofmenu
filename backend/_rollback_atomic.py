# -*- coding: utf-8 -*-
"""Mid-transaction rollback atomicity test.

Creates a fixture restaurant via raw SQL (clean ORM session), patches the
archive helper to raise after partial archiving. Verifies active + history
rows are unchanged => full rollback, no partial state.
"""
from unittest import mock
from app import create_app, db
from app.models import Admin
from sqlalchemy import text

app = create_app()
with app.app_context():
    admin = Admin.query.order_by(Admin.id).first()
    admin_id = admin.id
    admin_user = admin.username
    RID = int(db.session.execute(text("SELECT nextval('restaurants_id_seq')")).scalar())
    db.session.execute(text(
        "INSERT INTO restaurants (id, restaurant_name, status, created_at, updated_at, created_by, updated_by) "
        "VALUES (:i, 'ZZA', 'ACTIVE', now(), now(), 'omar', 'omar')"),
        {'i': RID})
    db.session.execute(text(
        "INSERT INTO branches (restaurant_id, branch_name, branch_code, address, total_resources, status, created_at, updated_at, created_by, updated_by) "
        "VALUES (:i, 'B', 'B1', 'addr', 2, 'ACTIVE', now(), now(), 'omar', 'omar')"),
        {'i': RID})
    bid = db.session.execute(text("SELECT id FROM branches WHERE restaurant_id=:i"), {'i': RID}).scalar()
    db.session.execute(text(
        "INSERT INTO users (username, password_hash, role, restaurant_id, status, created_at, updated_at, created_by, updated_by) "
        "VALUES ('zz_arb_u_'||:i, 'x', 'PRIMARY_USER', :i, 'ACTIVE', now(), now(), 'omar', 'omar')"),
        {'i': RID})
    db.session.execute(text(
        "INSERT INTO restaurant_categories (restaurant_id, category_name, status, created_at, updated_at, created_by, updated_by) "
        "VALUES (:i, 'C', 'ACTIVE', now(), now(), 'omar', 'omar')"),
        {'i': RID})
    cid = db.session.execute(text("SELECT id FROM restaurant_categories WHERE restaurant_id=:i"), {'i': RID}).scalar()
    db.session.execute(text(
        "INSERT INTO restaurant_items (restaurant_id, category_id, item_name, price, status, created_at, updated_at, created_by, updated_by) "
        "VALUES (:i, :cid, 'I', 5, 'ACTIVE', now(), now(), 'omar', 'omar')"),
        {'i': RID, 'cid': cid})
    db.session.execute(text(
        "INSERT INTO restaurant_info (restaurant_id, address, phone, created_at, updated_at, created_by, updated_by) "
        "VALUES (:i, 'addr', '0', now(), now(), 'omar', 'omar')"),
        {'i': RID})
    db.session.execute(text(
        "INSERT INTO restaurant_vats (restaurant_id, vat_percentage, status, created_at, updated_at, created_by, updated_by) "
        "VALUES (:i, 10, 'ACTIVE', now(), now(), 'omar', 'omar')"),
        {'i': RID})
    db.session.execute(text(
        "INSERT INTO restaurant_tables (restaurant_id, branch_id, table_number, status, created_at, updated_at, created_by, updated_by) "
        "VALUES (:i, :bid, 'T1', 'AVAILABLE', now(), now(), 'omar', 'omar')"),
        {'i': RID, 'bid': bid})
    db.session.commit()
    db.session.remove()
    print('fixture restaurant R%d created' % RID)

client = app.test_client()
with client.session_transaction() as sess:
    sess['user_type'] = 'admin'
    sess['user_id'] = admin_id
    sess['username'] = admin_user
    sess['role'] = 'ADMIN'


def counts():
    return db.session.execute(text(
        "SELECT (SELECT COUNT(*) FROM restaurants WHERE id=:i),"
        "(SELECT COUNT(*) FROM branches WHERE restaurant_id=:i),"
        "(SELECT COUNT(*) FROM users WHERE restaurant_id=:i),"
        "(SELECT COUNT(*) FROM restaurant_items WHERE restaurant_id=:i),"
        "(SELECT COUNT(*) FROM restaurants_history WHERE restaurant_id=:i),"
        "(SELECT COUNT(*) FROM branches_history WHERE restaurant_id=:i),"
        "(SELECT COUNT(*) FROM users_history WHERE restaurant_id=:i)"
    ), {'i': RID}).fetchone()


def fresh():
    with app.app_context():
        c = counts()
        db.session.remove()
    return c


before = fresh()
print('BEFORE active r/b/u/i = %s/%s/%s/%s | history rh/bh/uh = %s/%s/%s' % tuple(before))

import app.routes.admin_routes as ar
orig = ar._copy_to_history
n = [0]


def boom(*a, **k):
    n[0] += 1
    res = orig(*a, **k)
    if n[0] == 2:
        raise RuntimeError('SIMULATED ARCHIVE FAILURE')
    return res


with mock.patch.object(ar, '_copy_to_history', boom):
    try:
        r = client.delete('/api/admin/restaurants/%d' % RID)
        print('DELETE returned status:', r.status_code)
    except Exception as e:
        print('DELETE raised (TESTING propagates): %s' % repr(e)[:80])
print('rows archived before failure:', n[0])

after = fresh()
print('AFTER  active r/b/u/i = %s/%s/%s/%s | history rh/bh/uh = %s/%s/%s' % tuple(after))

assert after[0] == 1, 'RESTAURANT DELETED despite rollback!'
assert (after[1], after[2], after[3]) == (1, 1, 1), 'CHILD ROWS DELETED despite rollback!'
assert (after[4], after[5], after[6]) == (0, 0, 0), 'PARTIAL HISTORY written despite rollback!'

with app.app_context():
    for tbl in ['restaurants_history', 'branches_history', 'users_history',
                'restaurant_tables', 'restaurant_items',
                'restaurant_categories', 'branches', 'restaurant_info',
                'restaurant_vats', 'users']:
        db.session.execute(text('DELETE FROM %s WHERE restaurant_id=:i' % tbl), {'i': RID})
    db.session.execute(text('DELETE FROM restaurants WHERE id=:i'), {'i': RID})
    db.session.commit()
    db.session.remove()
print('ROLLBACK ATOMICITY VERIFIED: no data changed, no partial history.')
