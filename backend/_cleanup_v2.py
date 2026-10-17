import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app, db
from app.models import (
    Admin, Restaurant, User, UserBranch, Branch, Customer, CustomerOrder,
    CustomerOrderItem, RestaurantTable, CustomerSession, OrderStatusHistory,
    RestaurantCategory, RestaurantItem, BranchCategoryAvailability,
    BranchItemAvailability, RestaurantVat, RestaurantInfo, AuditLog
)

app = create_app()
with app.app_context():
    # Preserve only fooda and omar admins
    kept_admins = [a.id for a in Admin.query.filter(Admin.username.in_(['fooda', 'omar'])).all()]
    print(f"Keeping admins: {[(a.id, a.username) for a in Admin.query.filter(Admin.username.in_(['fooda', 'omar'])).all()]}")

    # Delete all other admins
    Admin.query.filter(~Admin.id.in_(kept_admins)).delete(synchronize_session=False)

    # Get all restaurant IDs for cleanup
    restaurant_ids = [r.id for r in Restaurant.query.all()]

    # Ordered deletion respecting FK dependencies
    AuditLog.query.filter(
        (AuditLog.restaurant_id.in_(restaurant_ids)) | (AuditLog.user_id.is_(None))
    ).delete(synchronize_session=False)

    CustomerOrderItem.query.filter(
        CustomerOrderItem.order_id.in_(
            db.select(CustomerOrder.id).where(CustomerOrder.restaurant_id.in_(restaurant_ids))
        )
    ).delete(synchronize_session=False)

    OrderStatusHistory.query.filter(
        OrderStatusHistory.order_id.in_(
            db.select(CustomerOrder.id).where(CustomerOrder.restaurant_id.in_(restaurant_ids))
        )
    ).delete(synchronize_session=False)

    CustomerOrder.query.filter(CustomerOrder.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    CustomerSession.query.filter(CustomerSession.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    RestaurantTable.query.filter(RestaurantTable.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    BranchItemAvailability.query.filter(BranchItemAvailability.branch_id.in_(
        db.select(Branch.id).where(Branch.restaurant_id.in_(restaurant_ids))
    )).delete(synchronize_session=False)
    BranchCategoryAvailability.query.filter(BranchCategoryAvailability.branch_id.in_(
        db.select(Branch.id).where(Branch.restaurant_id.in_(restaurant_ids))
    )).delete(synchronize_session=False)
    RestaurantItem.query.filter(RestaurantItem.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    RestaurantCategory.query.filter(RestaurantCategory.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    RestaurantVat.query.filter(RestaurantVat.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    RestaurantInfo.query.filter(RestaurantInfo.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    UserBranch.query.filter(UserBranch.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    User.query.filter(User.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    Branch.query.filter(Branch.restaurant_id.in_(restaurant_ids)).delete(synchronize_session=False)
    Customer.query.delete(synchronize_session=False)
    Restaurant.query.filter(Restaurant.id.in_(restaurant_ids)).delete(synchronize_session=False)

    db.session.commit()

    # Verify
    print("\n--- POST-CLEANUP VERIFICATION ---")
    print(f"Admins: {Admin.query.count()} -> {[(a.id, a.username) for a in Admin.query.all()]}")
    print(f"Restaurants: {Restaurant.query.count()}")
    print(f"Users: {User.query.count()}")
    print(f"Customers: {Customer.query.count()}")
    print(f"Orders: {CustomerOrder.query.count()}")
    print(f"Tables: {RestaurantTable.query.count()}")
    print(f"Branches: {Branch.query.count()}")
    print(f"CustomerSessions: {CustomerSession.query.count()}")
    print(f"AuditLogs: {AuditLog.query.count()}")
    print("CLEANUP COMPLETE")
