"""add branch resource allocation and resource occupancy

Revision ID: e7f8a9b0c1d2
Revises: a1b2c3d4e5f6
Create Date: 2026-09-02 00:00:00.000000

Extends the existing schema without deleting any data:
- branches.total_resources        -> primary user's per-branch resource budget
- restaurant_tables               -> structured TABLE/CHAIR + occupancy/locking fields
- customer_orders                 -> structured resource reference + completed_at
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e7f8a9b0c1d2'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade():
    # ---- Branches: total resource allocation cap set by the primary user ----
    op.add_column('branches', sa.Column('total_resources', sa.Integer(), nullable=False, server_default='0'))

    # ---- Restaurant tables: structured resources + occupancy ----
    op.add_column('restaurant_tables', sa.Column('resource_type', sa.String(length=20), nullable=True))
    op.add_column('restaurant_tables', sa.Column('resource_number', sa.Integer(), nullable=True))
    op.add_column('restaurant_tables', sa.Column('occupancy', sa.String(length=20), nullable=False, server_default='AVAILABLE'))
    op.add_column('restaurant_tables', sa.Column('reserved_by_customer_id', sa.Integer(), nullable=True))
    op.add_column('restaurant_tables', sa.Column('reserved_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('restaurant_tables', sa.Column('active_order_id', sa.Integer(), nullable=True))

    # Backfill resource_type/resource_number from existing table_number values
    # ("Table 3" -> TABLE/3, "Chair 1" -> CHAIR/1, legacy "5" -> TABLE/5).
    op.execute(
        """
        UPDATE restaurant_tables
        SET resource_type = CASE
                WHEN table_number ILIKE 'Chair %' THEN 'CHAIR'
                ELSE 'TABLE'
            END,
            resource_number = CASE
                WHEN table_number ~ '[0-9]+$'
                THEN CAST(substring(table_number FROM '[0-9]+$') AS INTEGER)
                ELSE 0
            END
        """
    )

    op.create_index('ix_tables_branch_occupancy', 'restaurant_tables', ['branch_id', 'occupancy'])
    op.create_index('ix_tables_active_order', 'restaurant_tables', ['active_order_id'])
    # Unique resource number only among *active* resources, so historical rows
    # referenced by past orders can be soft-deactivated without conflicts.
    op.create_index(
        'uq_branch_resource',
        'restaurant_tables',
        ['branch_id', 'resource_type', 'resource_number'],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE'")
    )
    op.create_foreign_key('fk_tables_active_order', 'restaurant_tables', 'customer_orders', ['active_order_id'], ['id'])
    op.create_foreign_key('fk_tables_reserved_customer', 'restaurant_tables', 'customers', ['reserved_by_customer_id'], ['id'])

    # ---- Customer orders: structured resource + completed_at ----
    op.add_column('customer_orders', sa.Column('resource_id', sa.Integer(), nullable=True))
    op.add_column('customer_orders', sa.Column('resource_type', sa.String(length=20), nullable=True))
    op.add_column('customer_orders', sa.Column('resource_number', sa.Integer(), nullable=True))
    op.add_column('customer_orders', sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True))

    op.create_index('ix_customer_orders_status', 'customer_orders', ['status'])
    op.create_index('ix_customer_orders_branch_status', 'customer_orders', ['branch_id', 'status'])
    op.create_index('ix_customer_orders_resource', 'customer_orders', ['resource_id'])
    op.create_foreign_key('fk_orders_resource', 'customer_orders', 'restaurant_tables', ['resource_id'], ['id'])

    # Preserve historical completion times for already-completed orders.
    op.execute(
        "UPDATE customer_orders SET completed_at = updated_at WHERE status = 'COMPLETED' AND completed_at IS NULL"
    )


def downgrade():
    op.drop_constraint('fk_orders_resource', 'customer_orders', type_='foreignkey')
    op.drop_index('ix_customer_orders_resource', table_name='customer_orders')
    op.drop_index('ix_customer_orders_branch_status', table_name='customer_orders')
    op.drop_index('ix_customer_orders_status', table_name='customer_orders')
    op.drop_column('customer_orders', 'completed_at')
    op.drop_column('customer_orders', 'resource_number')
    op.drop_column('customer_orders', 'resource_type')
    op.drop_column('customer_orders', 'resource_id')

    op.drop_constraint('fk_tables_reserved_customer', 'restaurant_tables', type_='foreignkey')
    op.drop_constraint('fk_tables_active_order', 'restaurant_tables', type_='foreignkey')
    op.drop_index('uq_branch_resource', table_name='restaurant_tables')
    op.drop_index('ix_tables_active_order', table_name='restaurant_tables')
    op.drop_index('ix_tables_branch_occupancy', table_name='restaurant_tables')
    op.drop_column('restaurant_tables', 'active_order_id')
    op.drop_column('restaurant_tables', 'reserved_at')
    op.drop_column('restaurant_tables', 'reserved_by_customer_id')
    op.drop_column('restaurant_tables', 'occupancy')
    op.drop_column('restaurant_tables', 'resource_number')
    op.drop_column('restaurant_tables', 'resource_type')

    op.drop_column('branches', 'total_resources')