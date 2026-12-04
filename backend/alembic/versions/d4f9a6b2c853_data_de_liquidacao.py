"""data de liquidação

Revision ID: d4f9a6b2c853
Revises: c3d8e5a1b742
"""

import sqlalchemy as sa
from alembic import op

revision = "d4f9a6b2c853"
down_revision = "c3d8e5a1b742"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("transactions") as batch:
        batch.add_column(sa.Column("settlement_date", sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("transactions") as batch:
        batch.drop_column("settlement_date")
