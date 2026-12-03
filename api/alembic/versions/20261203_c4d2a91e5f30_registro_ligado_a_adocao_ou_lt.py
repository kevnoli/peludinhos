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
    # Existing rows, best effort: the entry the flow wrote in the same request.
    near = "abs(extract(epoch from t.created_at - {})) < 5"
    op.execute(f"""
        UPDATE timeline t SET adoption_id = a.id FROM adoptions a
        WHERE t.animal_id = a.animal_id AND t.type = 'adoption' AND t.occurred_at = a.adopted_at
          AND {near.format("a.created_at")}""")
    op.execute(f"""
        UPDATE timeline t SET foster_stay_id = s.id FROM foster_stays s
        WHERE t.animal_id = s.animal_id AND t.type = 'foster_change' AND t.occurred_at = s.started_at
          AND t.text IN ('Foi para um LT', 'Mudou de LT', 'Voltou para um LT')
          AND {near.format("s.created_at")}""")
    op.execute(f"""
        UPDATE timeline t SET foster_stay_id = s.id FROM foster_stays s
        WHERE t.animal_id = s.animal_id AND t.type = 'foster_change' AND t.occurred_at = s.ended_at
          AND t.text = 'Saiu do LT' AND t.foster_stay_id IS NULL
          AND {near.format("s.updated_at")}""")


def downgrade() -> None:
    op.drop_index("ix_timeline_foster_stay_id", table_name="timeline")
    op.drop_index("ix_timeline_adoption_id", table_name="timeline")
    op.drop_constraint("timeline_foster_stay_id_fkey", "timeline", type_="foreignkey")
    op.drop_constraint("timeline_adoption_id_fkey", "timeline", type_="foreignkey")
    op.drop_column("timeline", "foster_stay_id")
    op.drop_column("timeline", "adoption_id")
