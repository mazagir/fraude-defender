"""Backfill de reportes históricos como verificados.

Los reportes anteriores a la Fase 2 no tienen `dedup_hash` y ya eran visibles
en el feed público. Al activar el filtro de reportes verificados, se marcan
como `verified` para no vaciar el feed. Es idempotente: solo toca filas
`pending` sin hash, y los reportes nuevos siempre llevan hash.

Revision ID: 0003_verified_backfill
Revises: 0002_report_moderation
Create Date: 2026-12-03
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_verified_backfill"
down_revision: Union[str, None] = "0002_report_moderation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tiene_columnas() -> bool:
    inspector = sa.inspect(op.get_bind())
    if "fraud_reports" not in inspector.get_table_names():
        return False
    columnas = {col["name"] for col in inspector.get_columns("fraud_reports")}
    requeridas = {"status", "dedup_hash", "verified_at", "verified_by", "created_at"}
    return requeridas.issubset(columnas)


def upgrade() -> None:
    if not _tiene_columnas():
        return
    op.execute(
        "UPDATE fraud_reports SET status='verified', "
        "verified_at=COALESCE(verified_at, created_at), "
        "verified_by=COALESCE(verified_by, 'migracion_2.3') "
        "WHERE status='pending' AND dedup_hash IS NULL"
    )


def downgrade() -> None:
    if not _tiene_columnas():
        return
    op.execute(
        "UPDATE fraud_reports SET status='pending', verified_at=NULL, verified_by=NULL "
        "WHERE verified_by='migracion_2.3'"
    )
