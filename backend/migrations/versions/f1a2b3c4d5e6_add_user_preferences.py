"""add per-user preferences (language/theme)

Revision ID: f1a2b3c4d5e6
Revises: e807e955e2c0
Create Date: 2026-09-07

Adds preferred_language / preferred_theme columns to every account table
(admin, users, customers) so language and theme preferences are stored
per authenticated user instead of in a shared browser-wide localStorage key.
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'f1a2b3c4d5e6'
down_revision = 'e807e955e2c0'
branch_labels = None
depends_on = None

_TABLES = ('admin', 'users', 'customers')


def upgrade():
    for table in _TABLES:
        op.add_column(
            table,
            sa.Column('preferred_language', sa.String(length=5), nullable=True)
        )
        op.add_column(
            table,
            sa.Column('preferred_theme', sa.String(length=10), nullable=True)
        )


def downgrade():
    for table in _TABLES:
        op.drop_column(table, 'preferred_theme')
        op.drop_column(table, 'preferred_language')
