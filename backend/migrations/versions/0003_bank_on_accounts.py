"""bank on accounts"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("bank", sa.String(length=20), nullable=True))
    op.create_check_constraint(
        "ck_account_bank",
        "accounts",
        "bank in ('bmo', 'cibc', 'td', 'rbc', 'scotiabank', 'amex', 'other')",
    )
    # Until now the bank was only in the name people typed.
    op.execute("update accounts set bank = 'bmo' where name ilike '%bmo%'")
    op.execute("update accounts set bank = 'cibc' where bank is null and name ilike '%cibc%'")


def downgrade() -> None:
    op.drop_constraint("ck_account_bank", "accounts")
    op.drop_column("accounts", "bank")
