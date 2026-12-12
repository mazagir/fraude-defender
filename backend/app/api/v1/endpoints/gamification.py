from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_usuario_actual
from app.models.db import User
from app.models.schemas import GamificationUpdate, GamificationResponse

router = APIRouter()


@router.get("", response_model=GamificationResponse)
def get_gamification(
    usuario_actual: User = Depends(get_usuario_actual),
):
    return GamificationResponse(
        reputation=usuario_actual.reputation or 0,
        badges=usuario_actual.badges or "[]",
        streak=usuario_actual.streak or 0,
        last_scan_date=usuario_actual.last_scan_date,
    )


@router.put("", response_model=GamificationResponse)
def update_gamification(
    data: GamificationUpdate,
    usuario_actual: User = Depends(get_usuario_actual),
    db: Session = Depends(get_db),
):
    # La reputación, insignias y racha son datos de integridad: no se aceptan
    # desde el cliente. Solo se actualiza la fecha del último escaneo, que se
    # usa de forma cosmética. La reputación real se calcula desde moderación.
    if data.last_scan_date is not None:
        usuario_actual.last_scan_date = data.last_scan_date
    db.commit()
    db.refresh(usuario_actual)
    return GamificationResponse(
        reputation=usuario_actual.reputation or 0,
        badges=usuario_actual.badges or "[]",
        streak=usuario_actual.streak or 0,
        last_scan_date=usuario_actual.last_scan_date,
    )
