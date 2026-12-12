"""Endpoints públicos de integraciones de threat intelligence (Fase 2.4)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.api.deps import obtener_autenticacion_dual
from app.main import limiter
from app.services.integrations import (
    enriquecer_url,
    estado_integraciones,
    ingestar_indicadores_apwg,
)

router = APIRouter()


class EnriquecerRequest(BaseModel):
    url: str = Field(min_length=3, max_length=2048)


class ApwgIngestRequest(BaseModel):
    indicators: list[Any] = Field(min_length=1, max_length=500)


@router.get("", status_code=status.HTTP_200_OK)
def obtener_estado_integraciones():
    """Estado de las integraciones, sin exponer claves ni secretos."""
    return estado_integraciones()


@router.post("/enriquecer", status_code=status.HTTP_200_OK)
@limiter.limit("20/minute")
async def enriquecer_indicador(request: Request, body: EnriquecerRequest):
    """Consulta Google Safe Browsing, VirusTotal, URLScan, PhishTank y APWG.

    Si no hay claves configuradas responde 200 en modo degradado; el análisis
    nunca falla por una integración ausente o caída.
    """
    return await enriquecer_url(body.url)


@router.post("/apwg/ingest", status_code=status.HTTP_201_CREATED)
def ingestar_feed_apwg(
    body: ApwgIngestRequest,
    principal=Depends(obtener_autenticacion_dual),
):
    """Recibe indicadores de un colector APWG autenticado (solo servicio/admin)."""
    if not (principal.is_service_account or principal.es_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo una API Key de servicio o un administrador puede ingerir feeds APWG.",
        )
    return ingestar_indicadores_apwg(body.indicators)
