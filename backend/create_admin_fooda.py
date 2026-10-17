"""One-off script: create admin 'fooda' with duplicate check and verification."""
from werkzeug.security import check_password_hash
from app import create_app, db
from app.models import Admin


def create():
    app = create_app()
    with app.app_context():
        username = 'fooda'
        password = '123456'

        # Duplicate check — never modify an existing account
        existing = Admin.query.filter_by(username=username).first()
        if existing:
            print(f'Creation status: ALREADY EXISTS')
            return

        admin = Admin(
            username=username,
            created_by='system',
            updated_by='system'
        )
        admin.set_password(password)  # project's existing Werkzeug hashing
        db.session.add(admin)
        db.session.commit()
        print('Creation status: SUCCESS')

        # Verify hash programmatically (no hash output)
        created = Admin.query.filter_by(username=username).first()
        verified = bool(created) and check_password_hash(created.password_hash, password)
        print(f'Hash verification: {"VERIFIED" if verified else "FAILED"}')


if __name__ == '__main__':
    create()