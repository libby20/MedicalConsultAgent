"""initial experts schema

Revision ID: 202607160001
Revises:
Create Date: 2026-07-16 00:00:01
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "202607160001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "experts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("hospital", sa.String(length=160), nullable=False),
        sa.Column("department", sa.String(length=80), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("disease_fields", sa.Text(), nullable=False),
        sa.Column("project_experience", sa.Text(), nullable=False),
        sa.Column("years_of_experience", sa.Integer(), nullable=False),
        sa.Column("rating", sa.Float(), nullable=False),
        sa.Column("availability", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", "hospital", "department", name="uq_experts_business_key"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_experts_id", "experts", ["id"], unique=False)
    op.create_index("ix_experts_department", "experts", ["department"], unique=False)
    op.create_index("ix_experts_city", "experts", ["city"], unique=False)
    op.create_index("ix_experts_availability", "experts", ["availability"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_experts_availability", table_name="experts")
    op.drop_index("ix_experts_city", table_name="experts")
    op.drop_index("ix_experts_department", table_name="experts")
    op.drop_index("ix_experts_id", table_name="experts")
    op.drop_table("experts")
