import json
import logging
from typing import List
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.db import ScanHistory
from app.models.schemas import ScanHistoryCreate

logger = logging.getLogger("agielshield.scan_history")

def listar_historial(user_id: int, db: Session, page: int = 1, page_size: int = 50) -> dict:
    query = (
        db.query(ScanHistory)
        .filter(ScanHistory.user_id == user_id)
        .order_by(ScanHistory.created_at.desc())
    )
    total = query.count()
    pages = max(1, (total + page_size - 1) // page_size)
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": pages,
    }

def guardar_scan(user_id, scan_in: ScanHistoryCreate, db: Session) -> ScanHistory:
    registro = ScanHistory(
        user_id=user_id,
        scan_type=scan_in.scan_type,
        content=scan_in.content,
        score=scan_in.score,
        level=scan_in.level,
        explanation=scan_in.explanation,
        recommendations=scan_in.recommendations,
        indicators=scan_in.indicators,
    )
    db.add(registro)
    db.commit()
    db.refresh(registro)

    # Evitar crecimiento sin límite del historial (especialmente en /analizar,
    # donde user_id es None y todos los escaneos anónimos comparten cubo).
    limite = max(10, int(settings.MAX_SCAN_HISTORY_PER_USER))
    ids_excedentes = [
        fila[0]
        for fila in (
            db.query(ScanHistory.id)
            .filter(ScanHistory.user_id == user_id)
            .order_by(ScanHistory.created_at.desc(), ScanHistory.id.desc())
            .offset(limite)
            .all()
        )
    ]
    if ids_excedentes:
        db.query(ScanHistory).filter(ScanHistory.id.in_(ids_excedentes)).delete(
            synchronize_session=False
        )
        db.commit()

    logger.info(f"[SCAN_GUARDADO] user_id={user_id} tipo={scan_in.scan_type} score={scan_in.score}")
    return registro

def eliminar_scan(scan_id: int, user_id: int, db: Session) -> None:
    registro = db.query(ScanHistory).filter(ScanHistory.id == scan_id, ScanHistory.user_id == user_id).first()
    if not registro:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan no encontrado.")
    db.delete(registro)
    db.commit()
    logger.info(f"[SCAN_ELIMINADO] scan_id={scan_id} user_id={user_id}")
