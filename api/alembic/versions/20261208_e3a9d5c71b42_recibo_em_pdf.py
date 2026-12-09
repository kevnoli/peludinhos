"""recibo em pdf

Revision ID: e3a9d5c71b42
Revises: b7c1e4d2f9a3
Create Date: 2026-12-08 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e3a9d5c71b42"
down_revision: str | Sequence[str] | None = "b7c1e4d2f9a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("photos", sa.Column("is_pdf", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.alter_column("photos", "is_pdf", server_default=None)
    op.create_check_constraint(
        "photos_pdf_only_for_receipts", "photos", "owner_kind = 'receipt' OR NOT is_pdf"
    )


def downgrade() -> None:
    """Downgrade schema."""
    # PDF receipts have no image to fall back to: detach and drop them. Their
    # files become orphans that the nightly job removes.
    op.execute(
        "UPDATE expenses SET receipt_photo_id = NULL, receipt_public = false WHERE receipt_photo_id IN (SELECT id FROM photos WHERE is_pdf)"
    )
    op.execute("DELETE FROM photos WHERE is_pdf")
    op.drop_constraint("photos_pdf_only_for_receipts", "photos", type_="check")
    op.drop_column("photos", "is_pdf")
