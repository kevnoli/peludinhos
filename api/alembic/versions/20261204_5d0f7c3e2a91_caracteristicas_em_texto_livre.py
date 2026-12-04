"""características em texto livre

Revision ID: 5d0f7c3e2a91
Revises: bb921abe5bae
Create Date: 2026-12-04 10:00:00.000000

`animals.traits` goes from four booleans ({"docile": true, ...}) to a list of
short texts (["Dócil", "Castrada"]). Same jsonb column; only the data changes.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "5d0f7c3e2a91"
down_revision: str | Sequence[str] | None = "bb921abe5bae"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# key, label for males, label for females, in the order the form showed them.
_LABELS = """(VALUES
    (1, 'docile', 'Dócil', 'Dócil'),
    (2, 'neutered', 'Castrado', 'Castrada'),
    (3, 'deparasitized', 'Desparasitado', 'Desparasitada'),
    (4, 'dewormed', 'Vermifugado', 'Vermifugada')
) AS v(ord, key, male, female)"""


def upgrade() -> None:
    # Every row, soft-deleted ones included, so a restore brings back the new shape.
    op.execute(f"""
        UPDATE animals a SET traits = (
            SELECT coalesce(
                jsonb_agg(CASE WHEN a.sex = 'female' THEN v.female ELSE v.male END ORDER BY v.ord),
                '[]'::jsonb)
            FROM {_LABELS}
            WHERE coalesce((a.traits ->> v.key)::boolean, false)
        )
        WHERE jsonb_typeof(a.traits) = 'object'
    """)


def downgrade() -> None:
    # Lossy: only the four old words map back; anything else typed is dropped.
    op.execute(f"""
        UPDATE animals a SET traits = (
            SELECT jsonb_object_agg(
                v.key,
                EXISTS (
                    SELECT 1 FROM jsonb_array_elements_text(a.traits) t
                    WHERE lower(t) IN (lower(v.male), lower(v.female))
                ))
            FROM {_LABELS}
        )
        WHERE jsonb_typeof(a.traits) = 'array'
    """)
