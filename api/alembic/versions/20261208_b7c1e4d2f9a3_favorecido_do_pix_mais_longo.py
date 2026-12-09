"""favorecido do pix mais longo

Revision ID: b7c1e4d2f9a3
Revises: 8d2e5b7a4c10
Create Date: 2026-12-08 12:00:00.000000

"""

from collections.abc import Sequence

import sqlmodel.sql.sqltypes

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7c1e4d2f9a3"
down_revision: str | Sequence[str] | None = "8d2e5b7a4c10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # The full name is shown on the site; only the Pix payload is cut to 25 characters.
    op.alter_column(
        "settings",
        "pix_holder",
        type_=sqlmodel.sql.sqltypes.AutoString(length=120),
        existing_type=sqlmodel.sql.sqltypes.AutoString(length=25),
        existing_nullable=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column(
        "settings",
        "pix_holder",
        type_=sqlmodel.sql.sqltypes.AutoString(length=25),
        existing_type=sqlmodel.sql.sqltypes.AutoString(length=120),
        existing_nullable=False,
        postgresql_using="left(pix_holder, 25)",
    )
