"""
CONTROLLED DATABASE CLEANUP - run once, then delete this file.

Deletes ALL application data but preserves the 'fooda' and 'omar' admin
accounts exactly as they are (passwords untouched).

Deletion order respects foreign keys (children first, then parents).
System tables (alembic_version, etc.) are NOT touched.

Run:  python cleanup_to_admins_only.py
"""
from sqlalchemy import text
from app import create_app, db
from app.models import Admin

KEEP_ADMINS = ('fooda', 'omar')

# Children before parents; audit_logs first (no FK constraints but references
# users by loose id).
TABLES_IN_ORDER = [
    'audit_logs',
    'order_status_history',
    'customer_order_items',
    'customer_orders',
    'restaurant_tables',
    'branch_item_availability',
    'branch_category_availability',
    'restaurant_items',
    'restaurant_categories',
    'restaurant_vats',
    'restaurant_info',
    'user_branches',
    'users',
    'branches',
    'restaurants',
    'customers',
]


def main():
    app = create_app()
    with app.app_context():
        keep = [a.id for a in Admin.query.filter(
            db.func.lower(Admin.username).in_(KEEP_ADMINS)).all()]
        found = {a.username.lower() for a in Admin.query.all()}
        missing = [u for u in KEEP_ADMINS if u not in found]
        if missing:
            raise SystemExit(f'ABORT: required admin account(s) not found: {missing}. '
                             'Nothing was deleted.')
        print(f'Preserving admin ids: {keep}')

        # No users/restaurants may exist yet if admin check passed; delete app data.
        for table in TABLES_IN_ORDER:
            result = db.session.execute(
                text(f'DELETE FROM "{table}"'))
            print(f'{table}: deleted {result.rowcount} row(s)')
        db.session.commit()

        # Admins: keep only fooda + omar.
        deleted_admins = 0
        for a in Admin.query.all():
            if a.id not in keep:
                db.session.delete(a)
                deleted_admins += 1
        db.session.commit()
        print(f'admin: deleted {deleted_admins} non-preserved admin(s)')

        # Verification pass
        print('\n--- VERIFICATION ---')
        ok = True
        for table in TABLES_IN_ORDER:
            n = db.session.execute(text(f'SELECT COUNT(*) FROM "{table}"')).scalar()
            status = 'OK' if n == 0 else 'NOT EMPTY'
            if n != 0:
                ok = False
            print(f'{table}: {n} ({status})')
        admins = Admin.query.all()
        print(f'admin: {[(a.id, a.username) for a in admins]}')
        names = sorted(a.username.lower() for a in admins)
        if names != ['fooda', 'omar']:
            ok = False
            print('ADMIN CHECK FAILED')
        else:
            print('ADMIN CHECK OK: exactly fooda and omar remain')
        print('\nCLEANUP ' + ('COMPLETE AND VERIFIED' if ok else 'INCOMPLETE - SEE ABOVE'))


if __name__ == '__main__':
    main()

