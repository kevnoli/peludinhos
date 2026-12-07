"""contato do pedido de ajuda

Revision ID: 3f6a8c1d9e24
Revises: 66d20a1bf666
Create Date: 2026-12-07 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel.sql.sqltypes

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3f6a8c1d9e24"
down_revision: str | Sequence[str] | None = "66d20a1bf666"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "fundraisers",
        sa.Column(
            "contact_name", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=False, server_default=""
        ),
    )
    # Existing rows get "" above; new rows get it from the model, like the other text columns.
    op.alter_column("fundraisers", "contact_name", server_default=None)
    op.add_column(
        "fundraisers",
        sa.Column("contact_whatsapp", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("fundraisers", "contact_whatsapp")
    op.drop_column("fundraisers", "contact_name")
