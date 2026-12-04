"""divisão personalizada da carteira conjunta

Revision ID: e5a1c7d9b3f4
Revises: d4f9a6b2c853
"""

import sqlalchemy as sa
from alembic import op

revision = "e5a1c7d9b3f4"
down_revision = "d4f9a6b2c853"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("owners") as batch:
        batch.add_column(sa.Column("joint_basis_points", sa.Integer(), nullable=True))
    with op.batch_alter_table("app_settings") as batch:
        batch.add_column(
            sa.Column("split_method", sa.String(12), nullable=False, server_default="proportion")
        )


def downgrade() -> None:
    with op.batch_alter_table("app_settings") as batch:
        batch.drop_column("split_method")
    with op.batch_alter_table("owners") as batch:
        batch.drop_column("joint_basis_points")
