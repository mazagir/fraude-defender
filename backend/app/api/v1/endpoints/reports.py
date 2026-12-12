import logging

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session
from typing import Optional
from app.api.deps import (
    Principal,
    get_db,
    get_usuario_actual,
    get_usuario_opcional,
    obtener_autenticacion_dual,
    verificar_admin,
)
from app.models.db import User
from app.models.schemas import (
    AnalysisRequest,
    FraudReportCreate,
    FraudReportResponse,
    ReportModerationResponse,
    ReportModerationUpdate,
    ReportStatsResponse,
)
from app.services.gemini_service import GeminiService
from app.services.integrations import enriquecer_url, nivel_desde_score
from app.services.ml_model import predecir_texto
from app.services.event_bus import event_bus, build_event
from app.services.reports import (
    listar_reportes as service_listar,
    crear_reporte as service_crear,
    eliminar_reporte as service_eliminar,
    moderar_reporte as service_moderar,
    estadisticas_usuario as service_estadisticas,
    registrar_ejecucion_contramedida as service_registrar_contramedida,
    obtener_telemetria_defensa as service_obtener_telemetria,
    serializar_reporte,
)
from app.main import limiter

router = APIRouter()

logger = logging.getLogger("agielshield.reports")


@router.get("", status_code=status.HTTP_200_OK)
def listar_reportes(
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=50, ge=1, le=200),
    estado: Optional[str] = Query(default=None, pattern="^(pending|verified|rejected)$"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(obtener_autenticacion_dual),
):
    """
    Lista paginada de reportes de fraude en orden cronológico descendente.
    Soporta autenticación por JWT o API Key (X-API-KEY).

    Un administrador ve todos los reportes con PII completa. Un usuario normal
    ve los verificados y los propios; la PII se enmascara salvo en sus propios
    reportes. Una API Key de servicio solo ve el feed verificado y enmascarado.
    """
    return service_listar(
        db,
        page=page,
        page_size=page_size,
        estado=estado,
        viewer_id=principal.id,
        viewer_es_admin=principal.es_admin,
    )

@router.get("/mi-reputacion", response_model=ReportStatsResponse, status_code=status.HTTP_200_OK)
def mi_reputacion(
    db: Session = Depends(get_db),
    usuario: User = Depends(get_usuario_actual),
):
    """Estadísticas y reputación del usuario autenticado por sus reportes."""
    return service_estadisticas(db, usuario.id)

@router.patch("/{reporte_id}/moderar", response_model=ReportModerationResponse, status_code=status.HTTP_200_OK)
def moderar_reporte(
    reporte_id: int,
    body: ReportModerationUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(verificar_admin),
):
    """Verifica o rechaza un reporte. Requiere rol admin o super_admin."""
    return service_moderar(
        reporte_id=reporte_id,
        db=db,
        estado=body.status,
        moderador_email=admin.email,
        nota=body.note,
    )

@router.post("", response_model=FraudReportResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
def crear_reporte(
    request: Request,
    reporte_in: FraudReportCreate, 
    db: Session = Depends(get_db),
    usuario: Optional[User] = Depends(get_usuario_opcional),
):
    """
    Registra un nuevo indicador de compromiso (IoC) y calcula el riesgo automáticamente.
    Si hay sesión válida, el reporte queda asociado al usuario para reputación.
    Rate limit: 30/min.

    La respuesta solo incluye PII sin enmascarar cuando el reporte pertenece al
    usuario autenticado. Si el IoC ya existía y pertenece a otra persona, se
    devuelve enmascarado para no filtrar datos de terceros.
    """
    reporte = service_crear(reporte_in, db, user_id=usuario.id if usuario else None)
    incluir_pii = bool(usuario and reporte.user_id == usuario.id)
    return serializar_reporte(reporte, incluir_pii=incluir_pii)

@router.delete("/{reporte_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("30/minute")
def eliminar_reporte(
    request: Request,
    reporte_id: int,
    db: Session = Depends(get_db),
    principal: Principal = Depends(obtener_autenticacion_dual),
):
    """
    Elimina un reporte de fraude por su ID de base de datos.

    Requiere ser administrador o el dueño del reporte. Las API Keys de servicio
    no pueden borrar reportes. Rate limit: 30/min.
    """
    service_eliminar(reporte_id, db, actor=principal)

@router.post("/contramedida", status_code=status.HTTP_201_CREATED)
def registrar_ejecucion_contramedida():
    """
    Endpoint público para que las herramientas de envenenamiento (ADB/Decoys) 
    reporten la inyección exitosa de datos falsos.
    """
    return service_registrar_contramedida()

@router.get("/metricas/contramedidas")
def obtener_telemetria_defensa():
    """
    Endpoint público para consultar la telemetría de contramedidas activas y ejecuciones.
    """
    return service_obtener_telemetria()
@router.post("/publico", response_model=FraudReportResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def crear_reporte_publico(
    request: Request,
    reporte_in: FraudReportCreate,
    db: Session = Depends(get_db)
):
    """
    Endpoint público para reportar fraudes sin autenticación.
    Rate limit: 10/min por IP. La respuesta siempre enmascara la PII, incluso
    cuando el IoC ya existía (evita filtrar datos de otros reportantes).
    """
    reporte = service_crear(reporte_in, db)
    return serializar_reporte(reporte, incluir_pii=False)

@router.get("/publico/listar", status_code=status.HTTP_200_OK)
def listar_reportes_publicos(
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db)
):
    """
    Lista pública paginada de reportes verificados. No requiere autenticación.
    Los teléfonos y cuentas bancarias se entregan enmascarados (minimización de datos personales).
    """
    return service_listar(db, page=page, page_size=page_size, anonimizado=True, estado="verified")


@router.post("/simular-ataques", status_code=status.HTTP_201_CREATED)
def simular_ataques():
    """Dispara la simulación de ataques (IoCs falsos) para estresar el motor heurístico.

    Nota: Endpoint pensado para uso interno/QA.
    """
    # Reutilizamos el servicio existente de contramedidas como contador de ejecuciones.
    # Los IoCs serán inyectados por el simulador externo que ya genera reportes.
    # Si el servicio de simulación se implementa 100% server-side, se puede extender aquí.
    return service_registrar_contramedida()

@router.post("/analizar", status_code=status.HTTP_200_OK)
@limiter.limit("20/minute")
async def analizar_sospecha(
    request: Request,
    req_body: AnalysisRequest,
    db: Session = Depends(get_db),
):
    """
    Endpoint público para analizar un elemento sospechoso de fraude (URL, mensaje, WhatsApp, correo, QR).
    Invoca a Gemini AI, guarda el resultado en historial y retorna un informe legible y estructurado.
    Para URLs, además verifica si el dominio es real/legítimo (veredicto_dominio) y marca posible_fraude.
    """
    service = GeminiService()
    resultado = await service.analizar_sospecha(tipo=req_body.tipo, contenido=req_body.contenido)

    # Fase 2.4: enriquecimiento con integraciones externas. Sin claves
    # configuradas responde en modo degradado y no altera el resultado local.
    if req_body.tipo == "url":
        try:
            integraciones = await enriquecer_url(req_body.contenido)
            resultado["integraciones"] = integraciones
            if integraciones.get("verdict") == "malicious":
                resultado["score"] = max(
                    int(resultado.get("score") or 0),
                    int(integraciones.get("risk_score") or 0),
                )
                resultado["level"] = nivel_desde_score(resultado["score"])
                resultado["posible_fraude"] = True
                indicadores = resultado.setdefault("indicators", [])
                if isinstance(indicadores, list):
                    indicadores.append(
                        "Coincidencia en integraciones externas de threat intelligence."
                    )
        except Exception as exc:  # noqa: BLE001 - nunca tumbar el análisis
            logger.warning("Enriquecimiento de integraciones falló: %s", type(exc).__name__)

    # Fase 2.6: probabilidad del modelo propio (o fallback heurístico si aún
    # no hay suficientes reportes moderados para entrenar).
    try:
        resultado["modelo_ml"] = predecir_texto(
            db,
            tipo=req_body.tipo,
            contenido=req_body.contenido,
            risk_score=resultado.get("score"),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Predicción ML falló: %s", type(exc).__name__)

    await event_bus.publish("telemetry", build_event(
        event_type="IOC_MATCH",
        severity=resultado.get("level", "LOW"),
        message=f"Análisis {req_body.tipo}: score={resultado.get('score', 0)}",
        source="risk-engine",
        ioc={"type": req_body.tipo, "value": req_body.contenido[:40]},
        risk_score=resultado.get("score", 0),
    ))

    # Persistir en historial (user_id=None para análisis anónimos)
    try:
        from app.services.scan_history import guardar_scan
        from app.models.schemas import ScanHistoryCreate
        scan_data = ScanHistoryCreate(
            scan_type=req_body.tipo,
            content=req_body.contenido[:500],
            score=resultado.get("score", 0),
            level=resultado.get("level", "LOW"),
            explanation=str(resultado.get("explanation", "")),
            recommendations=str(resultado.get("recommendations", "")),
            indicators=str(resultado.get("indicators", "")),
        )
        guardar_scan(user_id=None, scan_in=scan_data, db=db)
    except Exception as e:
        logger.warning(f"No se pudo guardar scan: {e}")

    return resultado



