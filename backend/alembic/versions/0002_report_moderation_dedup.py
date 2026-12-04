"""Moderación, origen y deduplicación de reportes.

Añade estado de moderación, autor/origen, hash de deduplicación y contador de
reincidencia a `fraud_reports`. Es idempotente: si la app ya agregó las
columnas al arrancar (`_run_migrations`), esta revisión no falla.

Revision ID: 0002_report_moderation
Revises: 0001_baseline
Create Date: 2026-12-03
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_report_moderation"
down_revision: Union[str, None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNAS = (
    ("user_id", sa.Column("user_id", sa.Integer(), nullable=True)),
    ("source", sa.Column("source", sa.String(), nullable=False, server_default="web")),
    ("status", sa.Column("status", sa.String(), nullable=False, server_default="pending")),
    ("dedup_hash", sa.Column("dedup_hash", sa.String(), nullable=True)),
    ("report_count", sa.Column("report_count", sa.Integer(), nullable=False, server_default="1")),
    ("last_reported_at", sa.Column("last_reported_at", sa.DateTime(timezone=True), nullable=True)),
    ("verified_at", sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True)),
    ("verified_by", sa.Column("verified_by", sa.String(), nullable=True)),
    ("moderation_note", sa.Column("moderation_note", sa.Text(), nullable=True)),
)

INDICES = (
    ("ix_fraud_reports_user_id", ["user_id"]),
    ("ix_fraud_reports_status", ["status"]),
    ("ix_fraud_reports_dedup_hash", ["dedup_hash"]),
)


def _inspector():
    return sa.inspect(op.get_bind())


def upgrade() -> None:
    inspector = _inspector()
    if "fraud_reports" not in inspector.get_table_names():
        return
    existentes = {col["name"] for col in inspector.get_columns("fraud_reports")}
    indices_existentes = {idx["name"] for idx in inspector.get_indexes("fraud_reports")}
    with op.batch_alter_table("fraud_reports") as batch:
        for nombre, columna in COLUMNAS:
            if nombre not in existentes:
                batch.add_column(columna)
        for nombre, columnas in INDICES:
            if nombre not in indices_existentes:
                batch.create_index(nombre, columnas)


def downgrade() -> None:
    inspector = _inspector()
    if "fraud_reports" not in inspector.get_table_names():
        return
    existentes = {col["name"] for col in inspector.get_columns("fraud_reports")}
    indices_existentes = {idx["name"] for idx in inspector.get_indexes("fraud_reports")}
    with op.batch_alter_table("fraud_reports") as batch:
        for nombre, _ in INDICES:
            if nombre in indices_existentes:
                batch.drop_index(nombre)
        for nombre, _ in COLUMNAS:
            if nombre in existentes:
                batch.drop_column(nombre)
