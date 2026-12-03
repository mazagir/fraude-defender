"""Baseline de AgielShield (sin cambios en el esquema).

La base existente ya fue creada con SQLAlchemy ``create_all``. Para adoptar
Alembic sin recrear tablas, ejecuta una sola vez:

    alembic stamp 0001_baseline

A partir de ahí, las nuevas migraciones se generan con:

    alembic revision --autogenerate -m "descripcion"
    alembic upgrade head

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-03
"""

from typing import Sequence, Union

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
