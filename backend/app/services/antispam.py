"""ValidaciÃ³n anti-spam para reportes ciudadanos.

No reemplaza al moderador humano: descarta basura evidente antes de guardar.
"""
from __future__ import annotations

import re

from fastapi import HTTPException

from app.models.schemas import FraudReportCreate

MIN_DESCRIPCION = 10
MAX_DESCRIPCION = 2000
MAX_ENLACES = 3
MAX_CARACTER_REPETIDO = 8

_URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)


def validar_antispam(reporte_in: FraudReportCreate) -> None:
    descripcion = (reporte_in.description or "").strip()

    if len(descripcion) < MIN_DESCRIPCION:
        raise HTTPException(
            status_code=422,
            detail=f"La descripciÃ³n debe tener al menos {MIN_DESCRIPCION} caracteres.",
        )

    if len(descripcion) > MAX_DESCRIPCION:
        raise HTTPException(
            status_code=422,
            detail=f"La descripciÃ³n no puede superar {MAX_DESCRIPCION} caracteres.",
        )

    if len(_URL_RE.findall(descripcion)) > MAX_ENLACES:
        raise HTTPException(
            status_code=422,
            detail=f"El reporte no puede incluir mÃ¡s de {MAX_ENLACES} enlaces.",
        )

    if re.search(r"(.)\1{%d,}" % MAX_CARACTER_REPETIDO, descripcion):
        raise HTTPException(
            status_code=422,
            detail="La descripciÃ³n contiene caracteres repetidos de forma anÃ³mala.",
        )

