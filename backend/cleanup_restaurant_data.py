"""
One-off cleanup: remove ALL restaurant-related test data from PostgreSQL.

Deletion order respects foreign-key constraints (children before parents).
FK checks are NOT disabled; no tables are dropped; schema is unchanged.

KEPT: admin accounts, customers, audit_logs.
"""
from app import create_app, db
from app.models import (
    CustomerOrderItem, OrderStatusHistory, CustomerOrder,
    BranchItemAvailability, BranchCategoryAvailability, RestaurantTable,
    UserBranch, RestaurantItem, RestaurantCategory, RestaurantVat,
    RestaurantInfo, Branch, User, Restaurant
)


def cleanup():
    app = create_app()
    with app.app_context():
        # Children first, parents last (FK-safe order)
        steps = [
            ('customer_order_items', CustomerOrderItem),
            ('order_status_history', OrderStatusHistory),
            ('customer_orders', CustomerOrder),
            ('branch_item_availability', BranchItemAvailability),
            ('branch_category_availability', BranchCategoryAvailability),
            ('restaurant_tables', RestaurantTable),
            ('user_branches', UserBranch),
            ('restaurant_items', RestaurantItem),
            ('restaurant_categories', RestaurantCategory),
            ('restaurant_vats', RestaurantVat),
            ('restaurant_info', RestaurantInfo),
            ('branches', Branch),
            ('users (restaurant users)', User),
            ('restaurants', Restaurant),
        ]
        for label, model in steps:
            count = model.query.count()
            if count:
                model.query.delete()
                db.session.commit()
                print(f'Deleted {count} row(s) from {label}')
            else:
                print(f'{label}: already empty')

        # Verification
        print('---')
        print(f"Restaurants remaining: {Restaurant.query.count()}")
        print(f"Admin accounts: {db.session.execute(db.text('SELECT COUNT(*) FROM admin')).scalar()}")
        orphans = db.session.execute(db.text(
            'SELECT COUNT(*) FROM users u LEFT JOIN restaurants r ON u.restaurant_id = r.id WHERE r.id IS NULL'
        )).scalar()
        print(f'Orphaned restaurant users: {orphans}')
        orphan_branches = db.session.execute(db.text(
            'SELECT COUNT(*) FROM branches b LEFT JOIN restaurants r ON b.restaurant_id = r.id WHERE r.id IS NULL'
        )).scalar()
        print(f'Orphaned branches: {orphan_branches}')


if __name__ == '__main__':
    cleanup()