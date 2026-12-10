"""Catálogo de marcas LATAM (Fase 2.5)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query, status

from app.services.known_brands import (
    COUNTRY_NAMES,
    estadisticas_catalogo,
    listar_marcas,
)

router = APIRouter()


@router.get("", status_code=status.HTTP_200_OK)
def obtener_marcas(
    country: Optional[str] = Query(default=None, max_length=2, description="ISO 3166-1 alpha-2, ej. CO"),
    kind: Optional[str] = Query(default=None, max_length=30, description="banco | fintech | telecom | comercio | gobierno"),
    q: Optional[str] = Query(default=None, max_length=80, description="Búsqueda libre por nombre o dominio"),
):
    """Catálogo ampliado de marcas oficiales y dominios legítimos de LATAM."""
    marcas = listar_marcas(country=country, kind=kind, query=q)
    return {
        "total": len(marcas),
        "filters": {"country": country, "kind": kind, "q": q},
        "brands": marcas,
    }


@router.get("/estadisticas", status_code=status.HTTP_200_OK)
def obtener_estadisticas_catalogo():
    """Resumen por país y tipo del catálogo de marcas."""
    return {
        **estadisticas_catalogo(),
        "countries": COUNTRY_NAMES,
    }
