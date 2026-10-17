"""
Database cleanup script - removes all application data except the two admin accounts.

This script:
1. Preserves ONLY the two existing admin accounts
2. Deletes all restaurants, branches, users, customers, orders, menu data, etc.
3. Respects foreign-key dependencies by deleting in the correct order

Run with: python cleanup_all_except_admins.py
"""

import os
import sys

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import (
    Admin, Restaurant, User, UserBranch, Branch, RestaurantCategory,
    RestaurantItem, BranchCategoryAvailability, BranchItemAvailability,
    RestaurantVat, RestaurantInfo, RestaurantTable, Customer, CustomerSession,
    CustomerOrder, CustomerOrderItem, OrderStatusHistory, AuditLog
)


def cleanup_database():
    """Delete all application data except admin accounts."""
    
    app = create_app()
    
    with app.app_context():
        print("Starting database cleanup...")
        print("=" * 50)
        
        # Count admins before cleanup
        admin_count = Admin.query.count()
        print(f"Admin accounts found: {admin_count}")
        
        # Get admin usernames for verification
        admins = Admin.query.all()
        admin_usernames = [a.username for a in admins]
        print(f"Admin usernames: {admin_usernames}")
        
        print("-" * 50)
        print("Deleting all application data...")
        
        # Delete in reverse order of dependencies (child tables first)
        
                # Order-related tables
        print("  - Deleting order status history...")
        OrderStatusHistory.query.delete()
        
        print("  - Deleting customer order items...")
        CustomerOrderItem.query.delete()
        
        # Customer sessions must be deleted BEFORE customer orders
        # because customer_sessions.active_order_id references customer_orders.id
        print("  - Deleting customer sessions (before orders due to active_order_id FK)...")
        CustomerSession.query.delete()
        
        print("  - Deleting customer orders...")
        CustomerOrder.query.delete()
        
        # Table/chair-related tables (must be deleted before customers due to FK)
        print("  - Deleting restaurant tables...")
        RestaurantTable.query.delete()
        
        print("  - Deleting customers...")
        Customer.query.delete()
        
        # Menu-related tables
        print("  - Deleting branch item availability...")
        BranchItemAvailability.query.delete()
        
        print("  - Deleting branch category availability...")
        BranchCategoryAvailability.query.delete()
        
        print("  - Deleting restaurant items...")
        RestaurantItem.query.delete()
        
        print("  - Deleting restaurant categories...")
        RestaurantCategory.query.delete()
        
        # Restaurant-related tables
        print("  - Deleting restaurant VAT...")
        RestaurantVat.query.delete()
        
        print("  - Deleting restaurant info...")
        RestaurantInfo.query.delete()
        
        # User-related tables
        print("  - Deleting user-branch associations...")
        UserBranch.query.delete()
        
        print("  - Deleting restaurant users...")
        User.query.delete()
        
        # Branch table
        print("  - Deleting branches...")
        Branch.query.delete()
        
        # Restaurant table
        print("  - Deleting restaurants...")
        Restaurant.query.delete()
        
        # Audit logs
        print("  - Deleting audit logs...")
        AuditLog.query.delete()
        
        # Commit all deletions
        db.session.commit()
        
        print("-" * 50)
        print("Verifying cleanup...")
        
        # Verify only admins remain
        admin_count_after = Admin.query.count()
        print(f"Admin accounts remaining: {admin_count_after}")
        
        # Verify all other tables are empty
        counts = {
            'Restaurants': Restaurant.query.count(),
            'Users': User.query.count(),
            'Branches': Branch.query.count(),
            'Categories': RestaurantCategory.query.count(),
            'Items': RestaurantItem.query.count(),
            'Customers': Customer.query.count(),
            'Orders': CustomerOrder.query.count(),
            'Tables': RestaurantTable.query.count(),
            'CustomerSessions': CustomerSession.query.count(),
        }
        
        print("\nTable counts after cleanup:")
        for table_name, count in counts.items():
            status = "✓" if count == 0 else "✗"
            print(f"  {status} {table_name}: {count}")
        
        all_empty = all(count == 0 for count in counts.values())
        
        if all_empty and admin_count_after > 0:
            print("\n" + "=" * 50)
            print("SUCCESS: All application data deleted.")
            print(f"Admin accounts preserved: {admin_count_after}")
            print("=" * 50)
            return True
        else:
            print("\n" + "=" * 50)
            print("WARNING: Some data may remain. Please verify manually.")
            print("=" * 50)
            return False


if __name__ == '__main__':
    try:
        success = cleanup_database()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)