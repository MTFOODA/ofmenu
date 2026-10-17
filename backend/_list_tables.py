from app import create_app, db
from sqlalchemy import text
app = create_app()
with app.app_context():
    rows = db.session.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")).fetchall()
    print([r[0] for r in rows])
