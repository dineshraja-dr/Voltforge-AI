"""Initial VoltForge schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "designs",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("brief_text", sa.Text(), nullable=False),
        sa.Column("standards_track", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("current_revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("spec_json", sa.JSON()),
        sa.Column("clarification_json", sa.JSON()),
        sa.Column("calculation_json", sa.JSON()),
        sa.Column("selection_json", sa.JSON()),
        sa.Column("compatibility_json", sa.JSON()),
        sa.Column("rules_json", sa.JSON()),
        sa.Column("layout_json", sa.JSON()),
        sa.Column("verification_json", sa.JSON()),
        sa.Column("report_json", sa.JSON()),
    )
    op.create_table(
        "design_revisions",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("design_id", sa.String(length=32), sa.ForeignKey("designs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("change_summary", sa.Text(), nullable=False),
        sa.Column("actor", sa.String(length=120), nullable=False),
        sa.Column("reviewer_comments", sa.Text(), nullable=False),
        sa.Column("spec_snapshot", sa.JSON()),
        sa.Column("calculation_snapshot", sa.JSON()),
        sa.Column("selection_snapshot", sa.JSON()),
        sa.Column("rules_snapshot", sa.JSON()),
        sa.Column("verification_snapshot", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "evaluation_runs",
        sa.Column("id", sa.String(length=32), primary_key=True),
        sa.Column("run_name", sa.String(length=160), nullable=False),
        sa.Column("mode", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("summary_json", sa.JSON(), nullable=False),
        sa.Column("cases_json", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("evaluation_runs")
    op.drop_table("design_revisions")
    op.drop_table("designs")
