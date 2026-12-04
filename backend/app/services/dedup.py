"""Deduplicación de reportes por indicador principal.

Normaliza el IoC principal (dominio, teléfono o cuenta), calcula un hash
SHA-256 estable y agrupa reportes repetidos dentro de una ventana de tiempo.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from app.models.db import FraudReport
from app.models.schemas import FraudReportCreate

DEDUP_WINDOW_HOURS = 24


def normalizar_dominio(valor: Optional[str]) -> Optional[str]:
    """https://WWW.Banco.com/ruta -> banco.com (sin esquema, www ni ruta)."""
    if not valor:
        return None
    texto = valor.strip().lower()
    if not texto:
        return None
    if "://" not in texto:
        texto = "//" + texto
    host = (urlsplit(texto).hostname or "").strip().strip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host:
        return None
    try:
        return host.encode("idna").decode("ascii")
    except UnicodeError:
        return host


def normalizar_telefono(valor: Optional[str]) -> Optional[str]:
    """+57 (300) 123-4567 -> 3001234567."""
    if not valor:
        return None
    digitos = re.sub(r"\D", "", valor)
    if not digitos:
        return None
    return digitos[-10:] if len(digitos) > 10 else digitos


def normalizar_cuenta(valor: Optional[str]) -> Optional[str]:
    """Nequi - 300 123 4567 -> 3001234567."""
    if not valor:
        return None
    texto = valor.strip().lower()
    digitos = re.sub(r"\D", "", texto)
    if len(digitos) >= 6:
        return digitos
    return re.sub(r"[^a-z0-9]+", "", texto) or None


def _ioc_principal(reporte_in: FraudReportCreate) -> Optional[tuple[str, str]]:
    for tipo, normalizador in (
        ("domain", normalizar_dominio),
        ("phone_number", normalizar_telefono),
        ("bank_account", normalizar_cuenta),
    ):
        valor = normalizador(getattr(reporte_in, tipo))
        if valor:
            return tipo, valor
    return None


def calcular_hash(tipo: str, valor: str) -> str:
    return hashlib.sha256(f"{tipo}:{valor}".encode("utf-8")).hexdigest()


def hash_de_reporte(reporte_in: FraudReportCreate) -> Optional[str]:
    principal = _ioc_principal(reporte_in)
    if not principal:
        return None
    return calcular_hash(*principal)


def _to_aware(valor: Optional[datetime]) -> Optional[datetime]:
    if valor is None:
        return None
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


def buscar_duplicado(
    db: Session,
    hash_reporte: str,
    ahora: Optional[datetime] = None,
) -> Optional[FraudReport]:
    ahora = ahora or datetime.now(timezone.utc)
    candidato = (
        db.query(FraudReport)
        .filter(FraudReport.dedup_hash == hash_reporte)
        .order_by(FraudReport.created_at.desc())
        .first()
    )
    if not candidato:
        return None
    referencia = _to_aware(candidato.last_reported_at) or _to_aware(candidato.created_at)
    if referencia is None:
        return None
    if ahora - referencia <= timedelta(hours=DEDUP_WINDOW_HOURS):
        return candidato
    return None


def registrar_duplicado(
    db: Session,
    reporte: FraudReport,
    ahora: Optional[datetime] = None,
) -> FraudReport:
    ahora = ahora or datetime.now(timezone.utc)
    reporte.report_count = (reporte.report_count or 1) + 1
    reporte.last_reported_at = ahora
    db.add(reporte)
    db.commit()
    db.refresh(reporte)
    return reporte
