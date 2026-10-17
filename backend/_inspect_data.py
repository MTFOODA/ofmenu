# Inspect admin users + a sample restaurant with related data for safe testing
from app import create_app, db
from sqlalchemy import text

with create_app().app_context():
    admins = db.session.execute(text(
        "SELECT id, username FROM admin ORDER BY id LIMIT 10")).fetchall()
    print('ADMINS:', [(a[0], a[1]) for a in admins])

    rests = db.session.execute(text(
        "SELECT id, restaurant_name, status FROM restaurants ORDER BY id LIMIT 10")).fetchall()
    print('RESTAURANTS:', [(r[0], r[1], r[2]) for r in rests])

    # Per-restaurant related counts
    for rid, name, st in rests:
        r = db.session.execute(text(
            "SELECT (SELECT COUNT(*) FROM users WHERE restaurant_id=:i),"
            " (SELECT COUNT(*) FROM branches WHERE restaurant_id=:i),"
            " (SELECT COUNT(*) FROM restaurant_categories WHERE restaurant_id=:i),"
            " (SELECT COUNT(*) FROM restaurant_items WHERE restaurant_id=:i),"
            " (SELECT COUNT(*) FROM customer_orders WHERE restaurant_id=:i)"
        ), {'i': rid}).fetchone()
        print(f"  R{rid} {name}: users={r[0]} branches={r[1]} cats={r[2]} items={r[3]} orders={r[4]}")

    comp = db.session.execute(text(
        "SELECT COUNT(*) FROM customer_orders WHERE status='COMPLETED'")).scalar()
    print('COMPLETED_ORDERS_TOTAL=', comp)