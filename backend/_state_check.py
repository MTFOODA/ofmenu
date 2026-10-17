import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app, db
app = create_app()
with app.app_context():
    tables = ['admin','restaurants','branches','users','user_branches','customers','customer_orders','customer_order_items','order_status_history','restaurant_tables','restaurant_categories','restaurant_items','branch_category_availability','branch_item_availability','restaurant_vats','restaurant_info','audit_logs','customer_sessions']
    for t in tables:
        try:
            r = db.text(f'SELECT COUNT(*) FROM {t}')
            cnt = db.session.execute(r).scalar()
            print(f'{t}: {cnt}')
        except Exception as e:
            print(f'{t}: ERROR {e}')
