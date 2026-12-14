"""Add auth_attempt table to limit repeated login and reset attempts.

Revision ID: b4e1c0a9d2f7
Revises: 7d3f4b2a91c8
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa


revision = "b4e1c0a9d2f7"
down_revision = "7d3f4b2a91c8"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "auth_attempt",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("scope", sa.String(length=20), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_attempt")),
    )
    with op.batch_alter_table("auth_attempt", schema=None) as batch_op:
        batch_op.create_index(
            "ix_auth_attempt_lookup", ["scope", "key_hash", "created_at"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_auth_attempt_created_at"), ["created_at"], unique=False
        )


def downgrade():
    with op.batch_alter_table("auth_attempt", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_auth_attempt_created_at"))
        batch_op.drop_index("ix_auth_attempt_lookup")
    op.drop_table("auth_attempt")
