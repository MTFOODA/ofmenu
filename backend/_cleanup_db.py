"""
Controlled database cleanup — TEMPORARY script.

Deletes ALL application data while preserving ONLY the admin accounts
'fooda' and 'omar'. Respects foreign-key dependencies by deleting in
child -> parent order. Schema and PostgreSQL system tables untouched.
"""
from app import create_app, db
from sqlalchemy import text

KEEP_ADMINS = ('fooda', 'omar')

app = create_app()

with app.app_context():
    tables = [
        'audit_logs',
        'order_status_history',
        'customer_order_items',
        'customer_orders',
        'restaurant_tables',
        'restaurant_vats',
        'branch_item_availability',
        'branch_category_availability',
        'restaurant_items',
        'restaurant_categories',
        'restaurant_info',
        'user_branches',
        'users',
        'branches',
        'restaurants',
        'customers',
    ]
    print('--- Counts BEFORE cleanup ---')
    for t in tables:
        n = db.session.execute(text(f'SELECT COUNT(*) FROM {t}')).scalar()
        print(f'  {t}: {n}')
    admins = db.session.execute(text('SELECT id, username FROM admin')).fetchall()
    print(f'  admin: {admins}')

    # First break the circular reference between restaurant_tables.active_order_id
    # and customer_orders.resource_id, then delete in strict child->parent order.
    db.session.execute(text('UPDATE restaurant_tables SET active_order_id = NULL'))
    print('  nulled restaurant_tables.active_order_id')
    for t in ['audit_logs', 'order_status_history', 'customer_order_items',
              'customer_orders', 'restaurant_tables'] + tables[5:]:
        db.session.execute(text(f'DELETE FROM {t}'))
        print(f'  deleted all rows from {t}')

    # Admins: keep ONLY fooda and omar
    result = db.session.execute(text(
        "DELETE FROM admin WHERE lower(username) NOT IN (:a, :b)"),
        {'a': KEEP_ADMINS[0], 'b': KEEP_ADMINS[1]})
    print(f'  admin rows removed: {result.rowcount}')

    db.session.commit()

    print('--- Counts AFTER cleanup ---')
    for t in tables:
        n = db.session.execute(text(f'SELECT COUNT(*) FROM {t}')).scalar()
        print(f'  {t}: {n}')
    admins = db.session.execute(text('SELECT id, username FROM admin ORDER BY id')).fetchall()
    print(f'  admin: {admins}')

    # Orphan checks
    orphans = db.session.execute(text(
        'SELECT COUNT(*) FROM branches b LEFT JOIN restaurants r ON b.restaurant_id = r.id WHERE r.id IS NULL'
    )).scalar()
    print(f'  orphan branches: {orphans}')
    orphans = db.session.execute(text(
        'SELECT COUNT(*) FROM customer_order_items i LEFT JOIN customer_orders o ON i.order_id = o.id WHERE o.id IS NULL'
    )).scalar()
    print(f'  orphan order items: {orphans}')
    orphans = db.session.execute(text(
        'SELECT COUNT(*) FROM user_branches ub LEFT JOIN users u ON ub.user_id = u.id LEFT JOIN branches br ON ub.branch_id = br.id WHERE u.id IS NULL OR br.id IS NULL'
    )).scalar()
    print(f'  orphan user_branches: {orphans}')
    kept = db.session.execute(text('SELECT username FROM admin ORDER BY id')).fetchall()
    usernames = {row[0] for row in kept}
    assert usernames == {'fooda', 'omar'}, f'Unexpected admin set: {usernames}'
    print('CLEANUP OK: only fooda and omar remain.')
