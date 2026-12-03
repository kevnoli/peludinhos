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
    # Only unambiguous pairs (one entry for one record): a wrong link would make
    # a delete hide another record's entry; an unlinked one can go by hand.
    near = "abs(extract(epoch from t.created_at - {})) < 5"
    link(
        "adoption_id",
        f"""SELECT t.id AS tid, a.id AS rid FROM timeline t JOIN adoptions a
            ON t.animal_id = a.animal_id AND t.type = 'adoption' AND t.occurred_at = a.adopted_at
           AND {near.format("a.created_at")}""",
    )
    link(
        "foster_stay_id",
        f"""SELECT t.id AS tid, s.id AS rid FROM timeline t JOIN foster_stays s
            ON t.animal_id = s.animal_id AND t.type = 'foster_change' AND t.occurred_at = s.started_at
           AND t.text IN ('Foi para um LT', 'Mudou de LT', 'Voltou para um LT')
           AND {near.format("s.created_at")}""",
    )
    link(
        "foster_stay_id",
        f"""SELECT t.id AS tid, s.id AS rid FROM timeline t JOIN foster_stays s
            ON t.animal_id = s.animal_id AND t.type = 'foster_change' AND t.occurred_at = s.ended_at
           AND t.text = 'Saiu do LT' AND {near.format("s.updated_at")}""",
    )


def link(column: str, candidates: str) -> None:
    op.execute(f"""
        WITH m AS ({candidates}),
        u AS (
            SELECT tid, rid FROM m
            WHERE tid IN (SELECT tid FROM m GROUP BY tid HAVING count(*) = 1)
              AND rid IN (SELECT rid FROM m GROUP BY rid HAVING count(*) = 1)
        )
        UPDATE timeline SET {column} = u.rid FROM u WHERE timeline.id = u.tid AND timeline.{column} IS NULL""")


def downgrade() -> None:
    op.drop_index("ix_timeline_foster_stay_id", table_name="timeline")
    op.drop_index("ix_timeline_adoption_id", table_name="timeline")
    op.drop_constraint("timeline_foster_stay_id_fkey", "timeline", type_="foreignkey")
    op.drop_constraint("timeline_adoption_id_fkey", "timeline", type_="foreignkey")
    op.drop_column("timeline", "foster_stay_id")
    op.drop_column("timeline", "adoption_id")
