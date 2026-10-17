"""
Controlled database cleanup — preserves fooda and omar admins only.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import (
    Admin, Restaurant, User, UserBranch, Branch, RestaurantCategory,
    RestaurantItem, BranchCategoryAvailability, BranchItemAvailability,
    RestaurantVat, RestaurantInfo, Customer, CustomerOrder, CustomerOrderItem,
    OrderStatusHistory, RestaurantTable, CustomerSession, AuditLog
)

app = create_app()

with app.app_context():
    # Null out active_order_id FK references before any deletes
    for t in RestaurantTable.query.all():
        t.active_order_id = None
    db.session.commit()

    # Delete in FK-safe order
    CustomerSession.query.delete()
    AuditLog.query.delete()
    CustomerOrderItem.query.delete()
    OrderStatusHistory.query.delete()
    CustomerOrder.query.delete()
    RestaurantTable.query.delete()
    BranchItemAvailability.query.delete()
    BranchCategoryAvailability.query.delete()
    RestaurantItem.query.delete()
    RestaurantCategory.query.delete()
    RestaurantVat.query.delete()
    RestaurantInfo.query.delete()
    UserBranch.query.delete()
    User.query.delete()
    Branch.query.delete()
    Restaurant.query.delete()
    Customer.query.delete()
    db.session.commit()

    print('Cleanup complete.')
    print(f'Admin remaining: {Admin.query.count()}')
    for u in Admin.query.all():
        print(f'  id={u.id} username={u.username}')
    print(f'Restaurant: {Restaurant.query.count()}')
    print(f'Branch: {Branch.query.count()}')
    print(f'User: {User.query.count()}')
    print(f'Customer: {Customer.query.count()}')
    print(f'CustomerOrder: {CustomerOrder.query.count()}')
    print(f'CustomerSession: {CustomerSession.query.count()}')
    print(f'RestaurantTable: {RestaurantTable.query.count()}')
    print(f'AuditLog: {AuditLog.query.count()}')
