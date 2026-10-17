"""Read-only inspection of branch 95 (restaurant 81 'doki') test data."""
import sys
sys.path.insert(0, r"d:\MTFOODA\full stack & python\full stack\Menu\backend")

from app import create_app
from app.models import (Branch, Customer, RestaurantItem, RestaurantTable,
                        CustomerOrder, CustomerSession, BranchItemAvailability, User, UserBranch)

app = create_app()

with app.app_context():
    for b in Branch.query.all():
        print(f"branch {b.id} '{b.branch_name}' restaurant={b.restaurant_id} status={b.status}")
    print("--- branch users ---")
    for l in UserBranch.query.all():
        u = User.query.get(l.user_id)
        print(f"user {l.user_id} {u.username if u else '?'} role={u.role if u else '?'} -> branch {l.branch_id}")
    print("--- customers ---")
    for c in Customer.query.all():
        print(f"cust {c.id} username={c.username} email={c.email} status={c.status}")
    print("--- branch 95 resources ---")
    for t in RestaurantTable.query.filter_by(branch_id=95, status='ACTIVE').all():
        print(f"resource {t.id} type={t.resource_type} num={t.resource_number} "
              f"occ={t.occupancy} reserved_by={t.reserved_by_customer_id} order={t.active_order_id}")
    print("--- restaurant 81 items ---")
    for i in RestaurantItem.query.filter_by(restaurant_id=81).all():
        print(f"item {i.id} '{i.item_name}' status={i.status} cat={i.category_id} price={i.price}")
    print("--- branch 95 availability ---")
    for a in BranchItemAvailability.query.filter_by(branch_id=95).all():
        print(f"avail item={a.item_id} is_available={a.is_available}")
    print("--- orders ---")
    for o in CustomerOrder.query.all():
        print(f"order {o.id} num={o.order_number} branch={o.branch_id} status={o.status} "
              f"cust={o.customer_id} resource={o.resource_id} total={o.total_after_vat}")
    print("--- customer sessions ---")
    for s in CustomerSession.query.all():
        print(f"session {s.id} cust={s.customer_id} branch={s.branch_id} res={s.resource_id} status={s.status}")
