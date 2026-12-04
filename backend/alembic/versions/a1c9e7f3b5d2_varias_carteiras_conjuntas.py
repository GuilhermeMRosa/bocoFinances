"""várias carteiras conjuntas

Revision ID: a1c9e7f3b5d2
Revises: f2b8d4a6c1e9
"""

import sqlalchemy as sa
from alembic import op

revision = "a1c9e7f3b5d2"
down_revision = "f2b8d4a6c1e9"
branch_labels = None
depends_on = None

SCOPED = ("transactions", "cash_movements", "fixed_income")


def upgrade() -> None:
    op.create_table(
        "wallets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("name", sa.String(30), nullable=False),
        sa.Column("split_method", sa.String(12), nullable=False, server_default="proportion"),
    )
    op.create_table(
        "wallet_members",
        sa.Column("wallet_id", sa.Integer(), sa.ForeignKey("wallets.id"), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("owners.id"), primary_key=True),
        sa.Column("basis_points", sa.Integer(), nullable=False),
    )
    # a carteira que já existia vira a de id 0, com o nome, o método e os percentuais dela
    op.execute(
        "INSERT INTO wallets (id, name, split_method) "
        "SELECT 0, joint_name, split_method FROM app_settings WHERE id = 1"
    )
    op.execute(
        "INSERT INTO wallets (id, name, split_method) "
        "SELECT 0, 'Conjunta', 'proportion' WHERE NOT EXISTS (SELECT 1 FROM wallets)"
    )
    op.execute(
        "INSERT INTO wallet_members (wallet_id, owner_id, basis_points) "
        "SELECT 0, id, joint_basis_points FROM owners WHERE joint_basis_points IS NOT NULL"
    )
    # sem batch: ele recria a tabela, e o SQLite recusa apagar owners com as chaves ligadas
    for table in SCOPED:
        op.add_column(
            table, sa.Column("wallet_id", sa.Integer(), nullable=False, server_default="0")
        )
        op.create_index(f"ix_{table}_wallet_id", table, ["wallet_id"])
    op.drop_column("owners", "joint_basis_points")
    op.drop_column("app_settings", "joint_name")
    op.drop_column("app_settings", "split_method")


def downgrade() -> None:
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT COUNT(*) FROM wallets WHERE id <> 0")):
        raise RuntimeError("há mais de uma carteira conjunta: voltar misturaria os saldos")
    op.add_column("owners", sa.Column("joint_basis_points", sa.Integer(), nullable=True))
    op.add_column(
        "app_settings",
        sa.Column("joint_name", sa.String(30), nullable=False, server_default="Conjunta"),
    )
    op.add_column(
        "app_settings",
        sa.Column("split_method", sa.String(12), nullable=False, server_default="proportion"),
    )
    op.execute(
        "UPDATE owners SET joint_basis_points = "
        "(SELECT basis_points FROM wallet_members WHERE owner_id = owners.id)"
    )
    op.execute(
        "UPDATE app_settings SET joint_name = (SELECT name FROM wallets), "
        "split_method = (SELECT split_method FROM wallets)"
    )
    for table in SCOPED:
        op.drop_index(f"ix_{table}_wallet_id", table_name=table)
        op.drop_column(table, "wallet_id")
    op.drop_table("wallet_members")
    op.drop_table("wallets")
