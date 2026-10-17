"""Idempotent administrator initialization.

Ensures the two required administrators exist with the credentials configured
in backend/.env (ADMIN_MOHAMED_PASSWORD / ADMIN_OMAR_PASSWORD) and ACTIVE
status, using the application's own Admin model and Werkzeug password hashing.

- Safe to run any number of times: existing usernames are never duplicated.
- If an account already exists, ONLY the password/status are corrected when
  they differ from the configured values.
- Unrelated administrator accounts (e.g. fooda) are never modified or removed.
- No password hashes or secrets are ever printed.
"""
from app import create_app, db
from app.models import Admin
from dotenv import load_dotenv
import os

load_dotenv()

REQUIRED_ADMINS = (
    ('mohamed', 'ADMIN_MOHAMED_PASSWORD'),
    ('omar', 'ADMIN_OMAR_PASSWORD'),
)


def seed_admins():
    app = create_app()
    with app.app_context():
        for username, env_key in REQUIRED_ADMINS:
            password = os.environ.get(env_key)
            if not password:
                print(f'{username}: SKIPPED - {env_key} is not set in the environment.')
                continue

            existing = Admin.query.filter_by(username=username).first()
            if existing:
                changed = False
                if not existing.check_password(password):
                    existing.set_password(password)
                    changed = True
                if existing.status != 'ACTIVE':
                    existing.status = 'ACTIVE'
                    changed = True
                if changed:
                    existing.updated_by = 'system'
                    db.session.add(existing)
                    print(f'{username}: UPDATED (credentials aligned with environment).')
                else:
                    print(f'{username}: OK (already exists, no changes needed).')
            else:
                admin = Admin(
                    username=username,
                    status='ACTIVE',
                    created_by='system',
                    updated_by='system'
                )
                admin.set_password(password)
                db.session.add(admin)
                print(f'{username}: CREATED.')
        db.session.commit()

        # Verification through the application's own password-check logic.
        # Hashes are never printed.
        print('--- VERIFICATION ---')
        all_ok = True
        for username, env_key in REQUIRED_ADMINS:
            password = os.environ.get(env_key, '')
            admin = Admin.query.filter_by(username=username).first()
            verified = bool(admin) and bool(password) and admin.check_password(password)
            status_ok = bool(admin) and admin.status == 'ACTIVE'
            all_ok = all_ok and verified and status_ok
            print(f'{username}: '
                  f'{"VERIFIED" if verified else "FAILED"} '
                  f'(status={"ACTIVE" if status_ok else "MISSING/INACTIVE"})')
        print('Admin seeding complete.' + ('' if all_ok else ' WITH FAILURES.'))
        return all_ok


if __name__ == '__main__':
    ok = seed_admins()
    raise SystemExit(0 if ok else 1)