"""Phase 8: item sizes, add-ons, customer visibility and customer notes

Revision ID: d4e5f6a7b8c9
Revises: 919bd3ef014b
Create Date: 2026-09-25

Adds a reusable, database-backed option system for menu items:

  restaurant_sizes             reusable bilingual sizes owned by one restaurant
  item_sizes                   item <-> size link with the ITEM-SPECIFIC price
  restaurant_add_ons           reusable bilingual add-ons (generic: sauces, extras)
  item_add_ons                 item <-> add-on link
  customer_order_item_add_ons  per-order-item add-on + applied price snapshot

Columns added to existing tables:

  restaurant_items       is_visible_to_customer, allow_customer_note,
                         min_addons, max_addons  (max NULL = unlimited)
  customer_order_items   size name/price snapshots + customer_note
  *_history mirrors      the same columns so archived data stays complete

BACKWARD COMPATIBILITY
----------------------
* is_visible_to_customer is added NOT NULL DEFAULT TRUE, so EVERY existing item
  stays visible to customers. Nothing is hidden by this migration.
* allow_customer_note defaults to FALSE and min_addons to 0, so existing items
  behave exactly as before.
* An item with no item_sizes / item_add_ons rows is simply an item without
  options - the menu and ordering flow handle that natively.
* max_addons is NULL by default = UNLIMITED (no arbitrary sentinel number).
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'd4e5f6a7b8c9'
down_revision = '919bd3ef014b'
branch_labels = None
depends_on = None


def _create_sizes():
    op.create_table(
        'restaurant_sizes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('restaurant_id', sa.Integer(), nullable=False),
        sa.Column('name_ar', sa.String(length=120), nullable=False),
        sa.Column('name_en', sa.String(length=120), nullable=False),
        sa.Column('display_order', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='ACTIVE'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(length=120), nullable=False, server_default='system'),
        sa.Column('updated_by', sa.String(length=120), nullable=False, server_default='system'),
        sa.ForeignKeyConstraint(['restaurant_id'], ['restaurants.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('restaurant_id', 'name_ar', 'name_en', name='uq_restaurant_size_name'),
    )
    op.create_index('ix_restaurant_sizes_restaurant', 'restaurant_sizes',
                    ['restaurant_id', 'status'])


def _create_item_sizes():
    op.create_table(
        'item_sizes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('item_id', sa.Integer(), nullable=False),
        sa.Column('size_id', sa.Integer(), nullable=False),
        sa.Column('price', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('display_order', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='ACTIVE'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(length=120), nullable=False, server_default='system'),
        sa.Column('updated_by', sa.String(length=120), nullable=False, server_default='system'),
        sa.ForeignKeyConstraint(['item_id'], ['restaurant_items.id']),
        sa.ForeignKeyConstraint(['size_id'], ['restaurant_sizes.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('item_id', 'size_id', name='uq_item_size'),
    )
    op.create_index('ix_item_sizes_item', 'item_sizes', ['item_id', 'status'])


def _create_add_ons():
    op.create_table(
        'restaurant_add_ons',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('restaurant_id', sa.Integer(), nullable=False),
        sa.Column('name_ar', sa.String(length=120), nullable=False),
        sa.Column('name_en', sa.String(length=120), nullable=False),
        sa.Column('description_ar', sa.Text(), nullable=True),
        sa.Column('description_en', sa.Text(), nullable=True),
        sa.Column('price', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0'),
        sa.Column('display_order', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='ACTIVE'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(length=120), nullable=False, server_default='system'),
        sa.Column('updated_by', sa.String(length=120), nullable=False, server_default='system'),
        sa.ForeignKeyConstraint(['restaurant_id'], ['restaurants.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('restaurant_id', 'name_ar', 'name_en',
                            name='uq_restaurant_add_on_name'),
    )
    op.create_index('ix_restaurant_add_ons_restaurant', 'restaurant_add_ons',
                    ['restaurant_id', 'status'])


def _create_item_add_ons():
    op.create_table(
        'item_add_ons',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('item_id', sa.Integer(), nullable=False),
        sa.Column('add_on_id', sa.Integer(), nullable=False),
        sa.Column('display_order', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='ACTIVE'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(length=120), nullable=False, server_default='system'),
        sa.Column('updated_by', sa.String(length=120), nullable=False, server_default='system'),
        sa.ForeignKeyConstraint(['item_id'], ['restaurant_items.id']),
        sa.ForeignKeyConstraint(['add_on_id'], ['restaurant_add_ons.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('item_id', 'add_on_id', name='uq_item_add_on'),
    )
    op.create_index('ix_item_add_ons_item', 'item_add_ons', ['item_id', 'status'])


def _create_order_item_add_ons():
    op.create_table(
        'customer_order_item_add_ons',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('order_item_id', sa.Integer(), nullable=False),
        sa.Column('add_on_id', sa.Integer(), nullable=True),
        sa.Column('name_snapshot', sa.String(length=120), nullable=False),
        sa.Column('name_ar_snapshot', sa.String(length=120), nullable=True),
        sa.Column('name_en_snapshot', sa.String(length=120), nullable=True),
        sa.Column('price_snapshot', sa.Numeric(precision=10, scale=2),
                  nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['order_item_id'], ['customer_order_items.id']),
        sa.ForeignKeyConstraint(['add_on_id'], ['restaurant_add_ons.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_order_item_add_ons_order_item', 'customer_order_item_add_ons',
                    ['order_item_id'])


def _create_history_tables():
    op.create_table(
        'customer_order_item_add_ons_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('order_item_add_on_id', sa.Integer(), nullable=False),
        sa.Column('order_item_id', sa.Integer(), nullable=False),
        sa.Column('add_on_id', sa.Integer(), nullable=True),
        sa.Column('name_snapshot', sa.String(length=120), nullable=True),
        sa.Column('name_ar_snapshot', sa.String(length=120), nullable=True),
        sa.Column('name_en_snapshot', sa.String(length=120), nullable=True),
        sa.Column('price_snapshot', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_by', sa.String(length=120), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    # Index names follow the SQLAlchemy convention (ix_<table>_<column>) that
    # `index=True` produces, so `flask db check` reports no drift between the
    # models and the database.
    op.create_index('ix_customer_order_item_add_ons_history_order_item_add_on_id',
                    'customer_order_item_add_ons_history', ['order_item_add_on_id'])
    op.create_index('ix_customer_order_item_add_ons_history_order_item_id',
                    'customer_order_item_add_ons_history', ['order_item_id'])
    op.create_index('ix_customer_order_item_add_ons_history_add_on_id',
                    'customer_order_item_add_ons_history', ['add_on_id'])

    op.create_table(
        'restaurant_sizes_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('size_id', sa.Integer(), nullable=False),
        sa.Column('restaurant_id', sa.Integer(), nullable=False),
        sa.Column('name_ar', sa.String(length=120), nullable=True),
        sa.Column('name_en', sa.String(length=120), nullable=True),
        sa.Column('display_order', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_by', sa.String(length=120), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    for col in ('size_id', 'restaurant_id', 'deleted_at'):
        op.create_index(f'ix_restaurant_sizes_history_{col}',
                        'restaurant_sizes_history', [col])

    op.create_table(
        'item_sizes_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('item_size_id', sa.Integer(), nullable=False),
        sa.Column('item_id', sa.Integer(), nullable=False),
        sa.Column('size_id', sa.Integer(), nullable=False),
        sa.Column('price', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('display_order', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_by', sa.String(length=120), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    for col in ('item_size_id', 'item_id', 'size_id', 'deleted_at'):
        op.create_index(f'ix_item_sizes_history_{col}', 'item_sizes_history', [col])

    op.create_table(
        'restaurant_add_ons_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('add_on_id', sa.Integer(), nullable=False),
        sa.Column('restaurant_id', sa.Integer(), nullable=False),
        sa.Column('name_ar', sa.String(length=120), nullable=True),
        sa.Column('name_en', sa.String(length=120), nullable=True),
        sa.Column('description_ar', sa.Text(), nullable=True),
        sa.Column('description_en', sa.Text(), nullable=True),
        sa.Column('price', sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column('display_order', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_by', sa.String(length=120), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    for col in ('add_on_id', 'restaurant_id', 'deleted_at'):
        op.create_index(f'ix_restaurant_add_ons_history_{col}',
                        'restaurant_add_ons_history', [col])

    op.create_table(
        'item_add_ons_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('item_add_on_id', sa.Integer(), nullable=False),
        sa.Column('item_id', sa.Integer(), nullable=False),
        sa.Column('add_on_id', sa.Integer(), nullable=False),
        sa.Column('display_order', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_by', sa.String(length=120), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    for col in ('item_add_on_id', 'item_id', 'add_on_id', 'deleted_at'):
        op.create_index(f'ix_item_add_ons_history_{col}', 'item_add_ons_history', [col])


def upgrade():
    _create_sizes()
    _create_item_sizes()
    _create_add_ons()
    _create_item_add_ons()
    _create_order_item_add_ons()
    _create_history_tables()

    # ---- item customer-facing configuration --------------------------------
    # is_visible_to_customer defaults TRUE: no existing item is ever hidden.
    op.add_column('restaurant_items', sa.Column(
        'is_visible_to_customer', sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column('restaurant_items', sa.Column(
        'allow_customer_note', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('restaurant_items', sa.Column(
        'min_addons', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('restaurant_items', sa.Column(
        'max_addons', sa.Integer(), nullable=True))

    op.add_column('restaurant_items_history', sa.Column(
        'is_visible_to_customer', sa.Boolean(), nullable=True))
    op.add_column('restaurant_items_history', sa.Column(
        'allow_customer_note', sa.Boolean(), nullable=True))
    op.add_column('restaurant_items_history', sa.Column(
        'min_addons', sa.Integer(), nullable=True))
    op.add_column('restaurant_items_history', sa.Column(
        'max_addons', sa.Integer(), nullable=True))

    # ---- order item option snapshots ---------------------------------------
    op.add_column('customer_order_items', sa.Column('size_id', sa.Integer(), nullable=True))
    op.add_column('customer_order_items', sa.Column(
        'size_name_snapshot', sa.String(length=120), nullable=True))
    op.add_column('customer_order_items', sa.Column(
        'size_name_ar_snapshot', sa.String(length=120), nullable=True))
    op.add_column('customer_order_items', sa.Column(
        'size_name_en_snapshot', sa.String(length=120), nullable=True))
    op.add_column('customer_order_items', sa.Column(
        'size_price_snapshot', sa.Numeric(precision=10, scale=2), nullable=True))
    op.add_column('customer_order_items', sa.Column('customer_note', sa.Text(), nullable=True))
    op.create_foreign_key('fk_order_items_size', 'customer_order_items', 'restaurant_sizes',
                          ['size_id'], ['id'])

    for col, typ in (
        ('size_name_snapshot', sa.String(length=120)),
        ('size_name_ar_snapshot', sa.String(length=120)),
        ('size_name_en_snapshot', sa.String(length=120)),
        ('size_price_snapshot', sa.Numeric(precision=10, scale=2)),
        ('customer_note', sa.Text()),
    ):
        op.add_column('customer_order_items_history', sa.Column(col, typ, nullable=True))


def downgrade():
    op.drop_constraint('fk_order_items_size', 'customer_order_items', type_='foreignkey')
    for col in ('customer_note', 'size_price_snapshot', 'size_name_en_snapshot',
                'size_name_ar_snapshot', 'size_name_snapshot', 'size_id'):
        op.drop_column('customer_order_items', col)
    for col in ('customer_note', 'size_price_snapshot', 'size_name_en_snapshot',
                'size_name_ar_snapshot', 'size_name_snapshot'):
        op.drop_column('customer_order_items_history', col)

    for col in ('max_addons', 'min_addons', 'allow_customer_note', 'is_visible_to_customer'):
        op.drop_column('restaurant_items', col)
        op.drop_column('restaurant_items_history', col)

    op.drop_table('item_add_ons_history')
    op.drop_table('restaurant_add_ons_history')
    op.drop_table('item_sizes_history')
    op.drop_table('restaurant_sizes_history')
    op.drop_table('customer_order_item_add_ons_history')

    op.drop_table('customer_order_item_add_ons')
    op.drop_table('item_add_ons')
    op.drop_table('restaurant_add_ons')
    op.drop_table('item_sizes')
    op.drop_table('restaurant_sizes')
