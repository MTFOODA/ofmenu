"""Phase 7: bilingual (Arabic + English) business data columns

Revision ID: b2c3d4e5f6a7
Revises: f1a2b3c4d5e6
Create Date: 2026-09-14

Adds Arabic/English columns to every customer-facing business table so ONE
business record stores BOTH language versions (no duplicate AR/EN records):

  restaurants            -> restaurant_name_ar / restaurant_name_en   (NOT NULL)
  branches               -> branch_name_ar / branch_name_en           (NOT NULL)
  restaurant_categories  -> category_name_ar / category_name_en       (NOT NULL)
  restaurant_items       -> item_name_ar / item_name_en               (NOT NULL)
                            description_ar / description_en           (nullable)
  restaurant_info        -> description_ar / description_en           (nullable)

The same columns (nullable) are added to the matching *_history archive
tables so archived restaurants/items/categories/branches/info keep their
bilingual values.

The legacy single-language columns (restaurant_name, branch_name,
category_name, item_name, description) are KEPT (NOT dropped): existing API
consumers keep working and the application keeps them synced with the
English value on every write.

EXISTING DATA MIGRATION (safe, no invented translations):
  The live data (demo restaurants 'pizza'/'gg', categories, items, branches,
  info descriptions) is single-language and cannot be reliably classified as
  Arabic or English, therefore no translation is invented: each existing
  value is copied into BOTH the _ar and the _en column of its row. This
  preserves every byte of existing data (nothing is lost or overwritten) and
  guarantees no record is left with a blank required language. Restaurant
  users should afterwards edit their records to enter the proper second
  language; all NEWLY created records require both languages (NOT NULL).
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'b2c3d4e5f6a7'
down_revision = 'f1a2b3c4d5e6'
branch_labels = None
depends_on = None

# (table, old column, new ar column, new en column, required/not-null)
_NAME_COLUMNS = [
    ('restaurants', 'restaurant_name', 'restaurant_name_ar', 'restaurant_name_en', True),
    ('branches', 'branch_name', 'branch_name_ar', 'branch_name_en', True),
    ('restaurant_categories', 'category_name', 'category_name_ar', 'category_name_en', True),
    ('restaurant_items', 'item_name', 'item_name_ar', 'item_name_en', True),
]

# History tables: nullable copies of the same columns.
_HISTORY_COLUMNS = [
    ('restaurants_history', 'restaurant_name_ar', 'restaurant_name_en'),
    ('branches_history', 'branch_name_ar', 'branch_name_en'),
    ('restaurant_categories_history', 'category_name_ar', 'category_name_en'),
    ('restaurant_items_history', 'item_name_ar', 'item_name_en',
     'description_ar', 'description_en'),
    ('restaurant_info_history', 'description_ar', 'description_en'),
]


def upgrade():
    bind = op.get_bind()

    # 1) Live tables: add the bilingual columns (nullable first so the
    #    existing rows can be back-filled safely).
    for table, old, ar_col, en_col, _req in _NAME_COLUMNS:
        op.add_column(table, sa.Column(ar_col, sa.String(length=200), nullable=True))
        op.add_column(table, sa.Column(en_col, sa.String(length=200), nullable=True))

    op.add_column('restaurant_items', sa.Column('description_ar', sa.Text(), nullable=True))
    op.add_column('restaurant_items', sa.Column('description_en', sa.Text(), nullable=True))
    op.add_column('restaurant_info', sa.Column('description_ar', sa.Text(), nullable=True))
    op.add_column('restaurant_info', sa.Column('description_en', sa.Text(), nullable=True))

    # 2) Backfill from the existing single-language values.
    #    The old value is copied into BOTH language columns (documented
    #    transitional fallback — no data invented, no data lost).
    for table, old, ar_col, en_col, _req in _NAME_COLUMNS:
        bind.execute(sa.text(
            f'UPDATE {table} SET {ar_col} = {old}, {en_col} = {old}'
        ))
    bind.execute(sa.text(
        'UPDATE restaurant_items SET description_ar = description, description_en = description'
    ))
    bind.execute(sa.text(
        'UPDATE restaurant_info SET description_ar = description, description_en = description'
    ))

    # 3) Enforce the required bilingual name fields.
    for table, old, ar_col, en_col, _req in _NAME_COLUMNS:
        op.alter_column(table, ar_col, existing_type=sa.String(length=200), nullable=False)
        op.alter_column(table, en_col, existing_type=sa.String(length=200), nullable=False)

    # 4) History/archive tables (nullable — archives may predate Phase 7).
    for entry in _HISTORY_COLUMNS:
        table = entry[0]
        for col in entry[1:]:
            length = 200 if 'name' in col else None
            op.add_column(
                table,
                sa.Column(col, sa.String(length=length) if length else sa.Text(), nullable=True)
            )


def downgrade():
    for entry in _HISTORY_COLUMNS:
        table = entry[0]
        for col in entry[1:]:
            op.drop_column(table, col)

    op.drop_column('restaurant_info', 'description_en')
    op.drop_column('restaurant_info', 'description_ar')
    op.drop_column('restaurant_items', 'description_en')
    op.drop_column('restaurant_items', 'description_ar')

    for table, old, ar_col, en_col, _req in _NAME_COLUMNS:
        op.drop_column(table, en_col)
        op.drop_column(table, ar_col)
