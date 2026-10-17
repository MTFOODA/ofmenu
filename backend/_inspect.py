from app import create_app, db
app = create_app()
with app.app_context():
    from app.models import RestaurantTable, Branch, CustomerOrder
    print('branches:', [(b.id, b.branch_name, b.total_resources) for b in Branch.query.all()])
    print('tables:', [(t.id, t.branch_id, t.table_number, t.resource_type, t.resource_number, t.occupancy) for t in RestaurantTable.query.all()])
    print('orders:', [(o.id, o.order_number, o.resource_id, o.resource_type, o.resource_number, o.status, o.completed_at) for o in CustomerOrder.query.all()])
