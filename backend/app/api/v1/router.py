from fastapi import APIRouter

from app.api.v1.endpoints.admin import router as admin_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.reports import router as reports_router
from app.api.v1.endpoints.telemetry import router as telemetry_router
from app.api.v1.endpoints.threat_intel import router as threat_intel_router
from app.api.v1.endpoints.scan_history import router as scan_history_router
from app.api.v1.endpoints.webhooks import router as webhooks_router
from app.api.v1.endpoints.gamification import router as gamification_router
from app.api.v1.endpoints.integrations import router as integrations_router
from app.api.v1.endpoints.ml import router as ml_router
from app.api.v1.endpoints.brands import router as brands_router


api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["Autenticacion"])
api_router.include_router(reports_router, prefix="/reportes", tags=["Indicadores de Fraude"])
api_router.include_router(admin_router, prefix="/admin", tags=["Administracion"])
api_router.include_router(telemetry_router, prefix="/ws", tags=["Telemetria SOC"])
api_router.include_router(threat_intel_router, prefix="/threat-intel", tags=["Threat Intelligence"])
api_router.include_router(scan_history_router, prefix="/scan-history", tags=["Historial de Escaneo"])
api_router.include_router(webhooks_router, prefix="/webhooks", tags=["Webhooks"])
api_router.include_router(gamification_router, prefix="/gamification", tags=["Gamificacion"])
api_router.include_router(integrations_router, prefix="/integrations", tags=["Integraciones"])
api_router.include_router(ml_router, prefix="/ml", tags=["Modelo ML"])
api_router.include_router(brands_router, prefix="/marcas", tags=["Catalogo de Marcas"])
