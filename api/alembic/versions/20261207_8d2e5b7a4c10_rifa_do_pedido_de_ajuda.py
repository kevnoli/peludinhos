"""rifa do pedido de ajuda

Revision ID: 8d2e5b7a4c10
Revises: 3f6a8c1d9e24
Create Date: 2026-12-07 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8d2e5b7a4c10"
down_revision: str | Sequence[str] | None = "3f6a8c1d9e24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("fundraisers", sa.Column("raffle", postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("fundraisers", "raffle")
