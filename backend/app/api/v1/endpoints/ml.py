"""Endpoints del modelo ML propio y su feedback loop (Fase 2.6)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, verificar_admin
from app.main import limiter
from app.models.db import User
from app.services.ml_model import (
    estado_modelo,
    invalidar_cache_modelo,
    predecir_texto,
)

router = APIRouter()


class PrediccionRequest(BaseModel):
    tipo: str = Field(default="url", max_length=30)
    contenido: str = Field(min_length=1, max_length=2000)
    # ``risk_score`` ya no se acepta desde el cliente: el servidor calcula el
    # puntaje heurístico y el modelo no puede ser manipulado enviando 100.


@router.get("/modelo", status_code=status.HTTP_200_OK)
def obtener_modelo(db: Session = Depends(get_db)):
    """Métricas, etiquetas y pesos del modelo entrenado con moderación."""
    return estado_modelo(db)


@router.post("/modelo/entrenar", status_code=status.HTTP_200_OK)
def reentrenar_modelo(
    db: Session = Depends(get_db),
    _: User = Depends(verificar_admin),
):
    """Fuerza un re-entrenamiento usando los reportes ya moderados."""
    invalidar_cache_modelo()
    return estado_modelo(db, force=True)


@router.post("/predecir", status_code=status.HTTP_200_OK)
@limiter.limit("60/minute")
def predecir(request: Request, body: PrediccionRequest, db: Session = Depends(get_db)):
    """Probabilidad de fraude del modelo para un contenido concreto."""
    return predecir_texto(
        db,
        tipo=body.tipo,
        contenido=body.contenido,
    )
