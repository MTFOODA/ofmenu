"""One-off script: align mohamed + omar with their configured passwords.

Policy (new-machine setup):
  * mohamed / omar passwords come from ADMIN_MOHAMED_PASSWORD /
    ADMIN_OMAR_PASSWORD in backend/.env (set your own values).
  * Status is ensured ACTIVE for both.
  * NEVER deletes or modifies any other administrator account (e.g. fooda,
    whose password stays at its original value from create_admin_fooda.py).
  * Idempotent: safe to run repeatedly; re-running changes nothing.
  * No password hashes or secrets are printed.

Note: for normal setup, backend/seed.py performs this same initialization.
This script is kept for explicit manual resets only.
"""
from werkzeug.security import check_password_hash
from dotenv import load_dotenv
from app import create_app, db
from app.models import Admin
import os

load_dotenv()

ALIGNED_ADMINS = (
    ('mohamed', 'ADMIN_MOHAMED_PASSWORD'),
    ('omar', 'ADMIN_OMAR_PASSWORD'),
)

# Legacy account kept exactly as create_admin_fooda.py created it.
FOODA_PASSWORD = '123456'


def reset():
    app = create_app()
    with app.app_context():
        for username, env_key in ALIGNED_ADMINS:
            password = os.environ.get(env_key)
            if not password:
                print(f'{username}: SKIPPED - {env_key} is not set.')
                continue
            admin = Admin.query.filter_by(username=username).first()
            if not admin:
                admin = Admin(username=username, created_by='system', updated_by='system')
                db.session.add(admin)
                print(f'Created missing admin: {username}')
            changed = False
            if not admin.check_password(password):
                admin.set_password(password)
                changed = True
            if admin.status != 'ACTIVE':
                admin.status = 'ACTIVE'
                changed = True
            if changed:
                admin.updated_by = 'system'
                print(f'Reset password/status for: {username}')
            else:
                print(f'{username}: already aligned, no changes needed.')
        db.session.commit()

        # Verification only — no account other than mohamed/omar is modified.
        print('--- VERIFICATION ---')
        count = Admin.query.count()
        print(f'Admin count: {count}')
        for username, env_key in ALIGNED_ADMINS:
            admin = Admin.query.filter_by(username=username).first()
            verified = bool(admin) and check_password_hash(
                admin.password_hash, os.environ.get(env_key, ''))
            print(f'{username}: {"VERIFIED" if verified else "FAILED"}')
        fooda = Admin.query.filter_by(username='fooda').first()
        if fooda:
            intact = check_password_hash(fooda.password_hash, FOODA_PASSWORD)
            print(f'fooda: {"PRESERVED (untouched)" if intact else "MODIFIED OUTSIDE THIS SCRIPT"}')


if __name__ == '__main__':
    reset()
