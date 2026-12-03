"""registro ligado à adoção ou ao LT que o escreveu

Revision ID: c4d2a91e5f30
Revises: 7e1b8baffe6b
Create Date: 2026-12-03 21:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4d2a91e5f30"
down_revision: str | Sequence[str] | None = "7e1b8baffe6b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """The entry a flow writes points at its adoption or stay, so deleting a
    mistaken one takes exactly its own entries (spec §5)."""
    op.add_column("timeline", sa.Column("adoption_id", sa.Uuid(), nullable=True))
    op.add_column("timeline", sa.Column("foster_stay_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "timeline_adoption_id_fkey", "timeline", "adoptions", ["adoption_id"], ["id"], ondelete="SET NULL"
    )
    op.create_foreign_key(
        "timeline_foster_stay_id_fkey",
        "timeline",
        "foster_stays",
        ["foster_stay_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_timeline_adoption_id", "timeline", ["adoption_id"])
    op.create_index("ix_timeline_foster_stay_id", "timeline", ["foster_stay_id"])
    # No backfill: entries written before this stay unlinked. Matching them by
    # date and time can't rule out linking the wrong one, and a wrong link
    # would hide another record's public entry. If an old adoption or stay is
    # deleted, its entry stays and can be deleted by hand.


def downgrade() -> None:
    op.drop_index("ix_timeline_foster_stay_id", table_name="timeline")
    op.drop_index("ix_timeline_adoption_id", table_name="timeline")
    op.drop_constraint("timeline_foster_stay_id_fkey", "timeline", type_="foreignkey")
    op.drop_constraint("timeline_adoption_id_fkey", "timeline", type_="foreignkey")
    op.drop_column("timeline", "foster_stay_id")
    op.drop_column("timeline", "adoption_id")
