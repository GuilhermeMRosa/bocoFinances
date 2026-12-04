"""importação da B3

Revision ID: c3d8e5a1b742
Revises: b7c1f4a90e25
"""

import sqlalchemy as sa
from alembic import op

revision = "c3d8e5a1b742"
down_revision = "b7c1f4a90e25"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("transactions") as batch:
        batch.add_column(sa.Column("import_hash", sa.String(64), nullable=True))
        batch.create_index("ix_transactions_import_hash", ["import_hash"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("transactions") as batch:
        batch.drop_index("ix_transactions_import_hash")
        batch.drop_column("import_hash")
