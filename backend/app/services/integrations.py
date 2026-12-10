"""Integraciones de threat intelligence de la Fase 2.4.

Proveedores soportados:
- Google Safe Browsing (GSB_API_KEY)
- VirusTotal (VIRUSTOTAL_API_KEY)
- URLScan.io (URLSCAN_API_KEY)
- PhishTank (PHISHTANK_API_KEY)
- APWG eCrime Exchange (APWG_FEED_URL, APWG_API_KEY opcional)

Principios de diseño:
- Ninguna integración es obligatoria. Sin clave el proveedor queda en estado
  ``not_configured`` y el análisis sigue funcionando con heurísticas locales.
- Timeouts cortos y llamadas concurrentes para no degradar la latencia.
- Caché en memoria con TTL para respetar cuotas de las APIs.
- Los errores de red/HTTP se capturan y se reportan como ``error``; nunca
  tumban el análisis ni exponen credenciales.
"""
from __future__ import annotations

import asyncio
import base64
import logging
import time
from typing import Any, Awaitable, Callable, Iterable, Optional
from urllib.parse import urlsplit

import httpx

from app.core.config import settings

logger = logging.getLogger("agielshield.integrations")

_CACHE: dict[str, tuple[float, Any]] = {}


# ─────────────────────────────────────────────────────────────────────────────
# Utilidades internas
# ─────────────────────────────────────────────────────────────────────────────
def _ttl() -> int:
    return max(1, int(getattr(settings, "INTEGRATIONS_CACHE_TTL_SECONDS", 900)))


def _cache_get(key: str) -> Any | None:
    item = _CACHE.get(key)
    if not item:
        return None
    expires_at, value = item
    if expires_at < time.monotonic():
        _CACHE.pop(key, None)
        return None
    return value


def _cache_set(key: str, value: Any, ttl: Optional[int] = None) -> None:
    _CACHE[key] = (time.monotonic() + (ttl if ttl is not None else _ttl()), value)


def limpiar_cache_integraciones() -> None:
    """Vacía la caché; usado por pruebas y por el entrenamiento del modelo."""
    _CACHE.clear()


def _normalizar_url(valor: str) -> tuple[str, str]:
    texto = (valor or "").strip()
    if not texto:
        return "", ""
    if "://" not in texto:
        texto = "https://" + texto
    partes = urlsplit(texto)
    host = (partes.hostname or "").strip().strip(".").lower()
    return texto, host


def _resultado(
    provider: str,
    label: str,
    status: str,
    *,
    malicious: bool | None = None,
    risk_score: int = 0,
    detections: int = 0,
    summary: str = "",
    details: Optional[dict] = None,
) -> dict:
    return {
        "provider": provider,
        "label": label,
        "status": status,
        "malicious": malicious,
        "risk_score": max(0, min(100, int(risk_score))),
        "detections": max(0, int(detections)),
        "summary": summary,
        "details": details or {},
    }


def _error(provider: str, label: str, exc: Exception) -> dict:
    logger.warning("[INTEGRACION] %s falló: %s", provider, type(exc).__name__)
    return _resultado(
        provider,
        label,
        "error",
        summary="El proveedor no respondió; se continúa con las demás señales.",
        details={"error": type(exc).__name__},
    )


async def _request_json(
    method: str,
    url: str,
    *,
    client: Optional[httpx.AsyncClient] = None,
    params: Optional[dict] = None,
    headers: Optional[dict] = None,
    json_body: Any = None,
    data: Any = None,
) -> Any:
    own_client = client is None
    if own_client:
        timeout = float(getattr(settings, "INTEGRATIONS_TIMEOUT_SECONDS", 4))
        client = httpx.AsyncClient(timeout=timeout)
    try:
        response = await client.request(
            method,
            url,
            params=params,
            headers=headers,
            json=json_body,
            data=data,
        )
        response.raise_for_status()
        return response.json()
    finally:
        if own_client:
            await client.aclose()


# ─────────────────────────────────────────────────────────────────────────────
# Google Safe Browsing
# ─────────────────────────────────────────────────────────────────────────────
async def consultar_google_safe_browsing(
    url: str, client: Optional[httpx.AsyncClient] = None
) -> dict:
    provider, label = "google_safe_browsing", "Google Safe Browsing"
    api_key = getattr(settings, "GSB_API_KEY", None)
    if not api_key:
        return _resultado(provider, label, "not_configured", summary="Sin GSB_API_KEY configurada.")

    cache_key = f"{provider}:{url}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    payload = {
        "client": {"clientId": "agielshield", "clientVersion": settings.VERSION},
        "threatInfo": {
            "threatTypes": [
                "MALWARE",
                "SOCIAL_ENGINEERING",
                "UNWANTED_SOFTWARE",
                "POTENTIALLY_HARMFUL_APPLICATION",
            ],
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": url}],
        },
    }
    try:
        data = await _request_json(
            "POST",
            "https://safebrowsing.googleapis.com/v4/threatMatches:find",
            client=client,
            params={"key": api_key},
            json_body=payload,
        )
    except Exception as exc:  # noqa: BLE001 - se degrada de forma segura
        return _error(provider, label, exc)

    matches = data.get("matches") or []
    resultado = _resultado(
        provider,
        label,
        "ok",
        malicious=bool(matches),
        risk_score=90 if matches else 0,
        detections=len(matches),
        summary=(
            "Google Safe Browsing reporta la URL como amenaza."
            if matches
            else "Google Safe Browsing no reporta amenazas para la URL."
        ),
        details={"threat_types": sorted({m.get("threatType", "") for m in matches if m.get("threatType")})},
    )
    _cache_set(cache_key, resultado)
    return resultado


# ─────────────────────────────────────────────────────────────────────────────
# VirusTotal
# ─────────────────────────────────────────────────────────────────────────────
def _virustotal_url_id(url: str) -> str:
    return base64.urlsafe_b64encode(url.encode("utf-8")).decode("ascii").rstrip("=")


async def consultar_virustotal(
    url: str, client: Optional[httpx.AsyncClient] = None
) -> dict:
    provider, label = "virustotal", "VirusTotal"
    api_key = getattr(settings, "VIRUSTOTAL_API_KEY", None)
    if not api_key:
        return _resultado(provider, label, "not_configured", summary="Sin VIRUSTOTAL_API_KEY configurada.")

    cache_key = f"{provider}:{url}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    vt_id = _virustotal_url_id(url)
    try:
        data = await _request_json(
            "GET",
            f"https://www.virustotal.com/api/v3/urls/{vt_id}",
            client=client,
            headers={"x-apikey": api_key},
        )
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            resultado = _resultado(
                provider,
                label,
                "ok",
                malicious=None,
                summary="VirusTotal aún no tiene análisis para esta URL.",
            )
            _cache_set(cache_key, resultado)
            return resultado
        return _error(provider, label, exc)
    except Exception as exc:  # noqa: BLE001
        return _error(provider, label, exc)

    stats = (
        data.get("data", {})
        .get("attributes", {})
        .get("last_analysis_stats", {})
    )
    malicious = int(stats.get("malicious", 0)) + int(stats.get("suspicious", 0))
    total = sum(int(v or 0) for v in stats.values() if isinstance(v, (int, float)))
    risk = 90 if malicious >= 3 else 70 if malicious >= 1 else 0
    resultado = _resultado(
        provider,
        label,
        "ok",
        malicious=malicious > 0,
        risk_score=risk,
        detections=malicious,
        summary=(
            f"VirusTotal: {malicious} motor(es) marcan la URL como maliciosa/sospechosa."
            if malicious
            else "VirusTotal no registra detecciones para la URL."
        ),
        details={"malicious": int(stats.get("malicious", 0)), "suspicious": int(stats.get("suspicious", 0)), "total_engines": total},
    )
    _cache_set(cache_key, resultado)
    return resultado


# ─────────────────────────────────────────────────────────────────────────────
# URLScan.io
# ─────────────────────────────────────────────────────────────────────────────
async def consultar_urlscan(
    url: str, client: Optional[httpx.AsyncClient] = None
) -> dict:
    provider, label = "urlscan", "URLScan.io"
    api_key = getattr(settings, "URLSCAN_API_KEY", None)
    if not api_key:
        return _resultado(provider, label, "not_configured", summary="Sin URLSCAN_API_KEY configurada.")

    cache_key = f"{provider}:{url}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    try:
        data = await _request_json(
            "GET",
            "https://urlscan.io/api/v1/search/",
            client=client,
            params={"q": f'page.url:"{url}"', "size": 10},
            headers={"api-key": api_key},
        )
    except Exception as exc:  # noqa: BLE001
        return _error(provider, label, exc)

    results = data.get("results") or []
    flagged = 0
    for item in results:
        verdict = (((item or {}).get("verdicts") or {}).get("overall") or {})
        if verdict.get("malicious") is True:
            flagged += 1
    resultado = _resultado(
        provider,
        label,
        "ok",
        malicious=flagged > 0,
        risk_score=80 if flagged else 0,
        detections=flagged or len(results),
        summary=(
            f"URLScan.io tiene {len(results)} análisis previos; {flagged} marcados como maliciosos."
            if results
            else "URLScan.io no tiene análisis previos de la URL."
        ),
        details={"scans_found": len(results), "flagged": flagged},
    )
    _cache_set(cache_key, resultado)
    return resultado


# ─────────────────────────────────────────────────────────────────────────────
# PhishTank
# ─────────────────────────────────────────────────────────────────────────────
async def consultar_phishtank(
    url: str, client: Optional[httpx.AsyncClient] = None
) -> dict:
    provider, label = "phishtank", "PhishTank"
    api_key = getattr(settings, "PHISHTANK_API_KEY", None)
    if not api_key:
        return _resultado(provider, label, "not_configured", summary="Sin PHISHTANK_API_KEY configurada.")

    cache_key = f"{provider}:{url}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    try:
        data = await _request_json(
            "POST",
            "https://checkurl.phishtank.com/checkurl/",
            client=client,
            data={"url": url, "format": "json", "app_key": api_key},
            headers={"User-Agent": "agielshield/2.0"},
        )
    except Exception as exc:  # noqa: BLE001
        return _error(provider, label, exc)

    results = data.get("results") or {}
    in_database = bool(results.get("in_database"))
    valid = results.get("valid")
    es_phishing = in_database and valid is not False
    resultado = _resultado(
        provider,
        label,
        "ok",
        malicious=es_phishing,
        risk_score=95 if es_phishing else 0,
        detections=1 if es_phishing else 0,
        summary=(
            "PhishTank confirma que la URL está en su base de phishing."
            if es_phishing
            else "PhishTank no tiene la URL como phishing confirmado."
        ),
        details={"in_database": in_database, "phish_id": results.get("phish_id")},
    )
    _cache_set(cache_key, resultado)
    return resultado


# ─────────────────────────────────────────────────────────────────────────────
# URLhaus (abuse.ch) - gratis con Auth-Key, uso no comercial
# ─────────────────────────────────────────────────────────────────────────────
async def consultar_urlhaus(
    url: str, client: Optional[httpx.AsyncClient] = None
) -> dict:
    provider, label = "urlhaus", "URLhaus (abuse.ch)"
    api_key = getattr(settings, "URLHAUS_AUTH_KEY", None)
    if not api_key:
        return _resultado(provider, label, "not_configured", summary="Sin URLHAUS_AUTH_KEY configurada.")

    cache_key = f"{provider}:{url}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    try:
        data = await _request_json(
            "POST",
            "https://urlhaus-api.abuse.ch/v1/url/",
            client=client,
            headers={"Auth-Key": api_key},
            data={"url": url},
        )
    except Exception as exc:  # noqa: BLE001
        return _error(provider, label, exc)

    estado = data.get("query_status")
    if estado == "ok":
        resultado = _resultado(
            provider,
            label,
            "ok",
            malicious=True,
            risk_score=88,
            detections=1,
            summary="URLhaus tiene la URL registrada como malware.",
            details={
                "threat": data.get("threat"),
                "url_status": data.get("url_status"),
                "tags": data.get("tags") or [],
                "reference": data.get("urlhaus_reference"),
            },
        )
    else:
        resultado = _resultado(
            provider,
            label,
            "ok",
            malicious=False if estado == "no_results" else None,
            summary=(
                "URLhaus no tiene la URL registrada."
                if estado == "no_results"
                else f"URLhaus respondió '{estado}'."
            ),
            details={"query_status": estado},
        )
    _cache_set(cache_key, resultado)
    return resultado


# ─────────────────────────────────────────────────────────────────────────────
# APWG eCrime Exchange (feed JSON configurable)
# ─────────────────────────────────────────────────────────────────────────────
def _normalizar_item_feed(item: Any) -> Optional[str]:
    if isinstance(item, str):
        return item.strip().lower() or None
    if isinstance(item, dict):
        for key in ("indicator", "value", "url", "domain", "host"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip().lower()
    return None


def _extraer_indicadores(payload: Any) -> list[str]:
    if isinstance(payload, dict):
        for key in ("entries", "indicators", "results", "data", "items"):
            if isinstance(payload.get(key), list):
                payload = payload[key]
                break
        else:
            payload = [payload]
    if not isinstance(payload, list):
        return []
    indicadores = []
    for item in payload:
        normalizado = _normalizar_item_feed(item)
        if normalizado:
            indicadores.append(normalizado)
    return list(dict.fromkeys(indicadores))


def ingestar_indicadores_apwg(indicadores: Iterable[Any]) -> dict:
    """Permite que un colector APWG empuje indicadores al feed en memoria."""
    existentes = _cache_get("apwg:feed") or []
    nuevos = _extraer_indicadores(list(indicadores))
    combinados = list(dict.fromkeys(list(existentes) + nuevos))
    _cache_set("apwg:feed", combinados, ttl=max(_ttl(), 3600))
    return {
        "recibidos": len(nuevos),
        "total_feed": len(combinados),
        "fuente": "APWG eCrime Exchange",
    }


async def consultar_apwg(
    url: str, client: Optional[httpx.AsyncClient] = None
) -> dict:
    provider, label = "apwg", "APWG eCrime Exchange"
    feed_url = getattr(settings, "APWG_FEED_URL", None)
    api_key = getattr(settings, "APWG_API_KEY", None)
    if not feed_url:
        return _resultado(provider, label, "not_configured", summary="Sin APWG_FEED_URL configurada.")

    indicadores = _cache_get("apwg:feed")
    if indicadores is None:
        try:
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            payload = await _request_json(
                "GET",
                feed_url,
                client=client,
                headers=headers,
            )
            indicadores = _extraer_indicadores(payload)
            _cache_set("apwg:feed", indicadores, ttl=max(_ttl(), 1800))
        except Exception as exc:  # noqa: BLE001
            return _error(provider, label, exc)

    url_lower = url.lower()
    host = (urlsplit(url_lower).hostname or "").lower()
    matched = None
    for indicador in indicadores:
        ind_host = (urlsplit(indicador if "://" in indicador else "//" + indicador).hostname or "").lower()
        if indicador == url_lower or (ind_host and ind_host == host):
            matched = indicador
            break
        if ind_host and ind_host in url_lower:
            matched = indicador
            break

    resultado = _resultado(
        provider,
        label,
        "ok",
        malicious=matched is not None,
        risk_score=85 if matched else 0,
        detections=1 if matched else 0,
        summary=(
            "La URL aparece en el feed de APWG eCrime Exchange."
            if matched
            else "La URL no aparece en el feed cargado de APWG."
        ),
        details={"feed_size": len(indicadores), "matched": matched},
    )
    _cache_set(f"{provider}:{url}", resultado)
    return resultado


# ─────────────────────────────────────────────────────────────────────────────
# Orquestador
# ─────────────────────────────────────────────────────────────────────────────
_PROVIDERS: list[tuple[str, str, Callable[..., Awaitable[dict]]]] = [
    ("google_safe_browsing", "Google Safe Browsing", consultar_google_safe_browsing),
    ("virustotal", "VirusTotal", consultar_virustotal),
    ("urlscan", "URLScan.io", consultar_urlscan),
    ("phishtank", "PhishTank", consultar_phishtank),
    ("urlhaus", "URLhaus (abuse.ch)", consultar_urlhaus),
    ("apwg", "APWG eCrime Exchange", consultar_apwg),
]

_REQUIRED_ENV = {
    "google_safe_browsing": "GSB_API_KEY",
    "virustotal": "VIRUSTOTAL_API_KEY",
    "urlscan": "URLSCAN_API_KEY",
    "phishtank": "PHISHTANK_API_KEY",
    "urlhaus": "URLHAUS_AUTH_KEY",
    "apwg": "APWG_FEED_URL",
}


def nivel_desde_score(score: int) -> str:
    if score <= 25:
        return "LOW"
    if score <= 50:
        return "MEDIUM"
    if score <= 75:
        return "HIGH"
    return "CRITICAL"


def estado_integraciones() -> dict:
    """Estado público de las integraciones, sin exponer credenciales."""
    proveedores = []
    for provider_id, label, _ in _PROVIDERS:
        env_name = _REQUIRED_ENV[provider_id]
        proveedores.append(
            {
                "id": provider_id,
                "label": label,
                "configured": bool(getattr(settings, env_name, None)),
                "required_env": env_name,
            }
        )
    configurados = sum(1 for p in proveedores if p["configured"])
    return {
        "enabled": bool(settings.INTEGRATIONS_ENABLED),
        "providers": proveedores,
        "configured_count": configurados,
        "degraded": configurados == 0,
        "timeout_seconds": float(settings.INTEGRATIONS_TIMEOUT_SECONDS),
        "cache_ttl_seconds": int(settings.INTEGRATIONS_CACHE_TTL_SECONDS),
    }


async def enriquecer_url(
    url: str,
    *,
    client: Optional[httpx.AsyncClient] = None,
    use_cache: bool = True,
) -> dict:
    """Consulta todos los proveedores en paralelo y agrega un veredicto.

    Nunca lanza excepciones por fallos de proveedores. Si no hay ninguna clave
    configurada devuelve ``status="degraded"`` y ``verdict="unavailable"``.
    """
    url_normalizada, host = _normalizar_url(url)
    if not url_normalizada or not host:
        return {
            "url": url,
            "host": None,
            "status": "invalid",
            "verdict": "unavailable",
            "risk_score": 0,
            "level": "LOW",
            "summary": "URL inválida; no se consultaron integraciones.",
            "providers": [],
            "configured_count": 0,
            "degraded": True,
        }

    if not settings.INTEGRATIONS_ENABLED:
        return {
            "url": url_normalizada,
            "host": host,
            "status": "disabled",
            "verdict": "unavailable",
            "risk_score": 0,
            "level": "LOW",
            "summary": "Integraciones externas deshabilitadas por configuración.",
            "providers": [],
            "configured_count": 0,
            "degraded": True,
        }

    aggregate_cache_key = f"enrich:{url_normalizada}"
    if use_cache:
        cached = _cache_get(aggregate_cache_key)
        if cached is not None:
            return {**cached, "cached": True}

    tareas = [consultar(url_normalizada, client=client) for _, _, consultar in _PROVIDERS]
    crudos = await asyncio.gather(*tareas, return_exceptions=True)
    resultados = []
    for (provider_id, label, _), crudo in zip(_PROVIDERS, crudos):
        if isinstance(crudo, Exception):
            resultados.append(_error(provider_id, label, crudo))
        else:
            resultados.append(crudo)

    configurados = [r for r in resultados if r["status"] != "not_configured"]
    maliciosos = [r for r in configurados if r.get("malicious") is True]
    errores = [r for r in resultados if r["status"] == "error"]

    risk_score = max((r.get("risk_score", 0) for r in maliciosos), default=0)
    if maliciosos:
        verdict = "malicious"
        summary = (
            "Se encontraron señales maliciosas en "
            + ", ".join(r["label"] for r in maliciosos)
            + "."
        )
    elif configurados and errores:
        verdict = "unknown"
        summary = "Las integraciones configuradas no respondieron por completo; resultado no concluyente."
    elif configurados:
        verdict = "unknown"
        summary = "Ninguna integración configurada reporta la URL como maliciosa; no equivale a un certificado de seguridad."
    else:
        verdict = "unavailable"
        summary = (
            "No hay integraciones externas configuradas. El análisis usa solo "
            "heurísticas locales y el catálogo LATAM."
        )

    salida = {
        "url": url_normalizada,
        "host": host,
        "status": "ok" if configurados else "degraded",
        "verdict": verdict,
        "risk_score": risk_score,
        "level": nivel_desde_score(risk_score),
        "summary": summary,
        "providers": resultados,
        "configured_count": len(configurados),
        "degraded": not configurados,
        "cached": False,
    }
    _cache_set(aggregate_cache_key, salida)
    return salida
