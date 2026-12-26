"""savings goals"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "goals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="SET NULL")),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("target", sa.Numeric(14, 2), nullable=False),
        sa.Column("target_date", sa.Date()),
        sa.Column("saved", sa.Numeric(14, 2), nullable=False),
        sa.Column("saved_on", sa.Date(), nullable=False),
        sa.UniqueConstraint("account_id", name="uq_goal_account"),
        sa.CheckConstraint("target > 0", name="ck_goal_target"),
    )
    op.create_index("ix_goals_user_id", "goals", ["user_id"])


def downgrade() -> None:
    op.drop_table("goals")
