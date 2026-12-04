"""nome da carteira conjunta

Revision ID: f2b8d4a6c1e9
Revises: e5a1c7d9b3f4
"""

import sqlalchemy as sa
from alembic import op

revision = "f2b8d4a6c1e9"
down_revision = "e5a1c7d9b3f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("app_settings") as batch:
        batch.add_column(
            sa.Column("joint_name", sa.String(30), nullable=False, server_default="Conjunta")
        )


def downgrade() -> None:
    with op.batch_alter_table("app_settings") as batch:
        batch.drop_column("joint_name")
