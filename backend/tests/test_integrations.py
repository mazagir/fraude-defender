"""Pruebas de las integraciones externas (Fase 2.4).

Todas las llamadas usan ``httpx.MockTransport``: no se contacta ningún
servicio real ni se requieren claves verdaderas.
"""
import asyncio

import httpx
import pytest

from app.core.config import settings
from app.services import integrations


@pytest.fixture(autouse=True)
def _entorno_limpio(monkeypatch):
    integrations.limpiar_cache_integraciones()
    monkeypatch.setattr(settings, "INTEGRATIONS_ENABLED", True)
    for nombre in ("GSB_API_KEY", "VIRUSTOTAL_API_KEY", "URLSCAN_API_KEY", "PHISHTANK_API_KEY", "URLHAUS_AUTH_KEY", "APWG_FEED_URL", "APWG_API_KEY"):
        monkeypatch.setattr(settings, nombre, None)
    yield
    integrations.limpiar_cache_integraciones()


def _cliente(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), timeout=2)


def test_estado_sin_claves_es_degradado_seguro():
    estado = integrations.estado_integraciones()
    assert estado["enabled"] is True
    assert estado["configured_count"] == 0
    assert estado["degraded"] is True
    assert len(estado["providers"]) == 6
    texto = str(estado).lower()
    assert "clave-falsa" not in texto
    assert all(p["configured"] is False for p in estado["providers"])


def test_enriquecer_sin_claves_no_hace_red():
    resultado = asyncio.run(integrations.enriquecer_url("https://ejemplo.com/login"))
    assert resultado["status"] == "degraded"
    assert resultado["verdict"] == "unavailable"
    assert resultado["risk_score"] == 0
    assert resultado["configured_count"] == 0
    assert all(p["status"] == "not_configured" for p in resultado["providers"])


def test_google_safe_browsing_mock(monkeypatch):
    monkeypatch.setattr(settings, "GSB_API_KEY", "clave-falsa")

    async def handler(request: httpx.Request):
        assert "safebrowsing.googleapis.com" in request.url.host
        return httpx.Response(
            200,
            json={"matches": [{"threatType": "SOCIAL_ENGINEERING"}]},
        )

    async def ejecutar():
        async with _cliente(handler) as client:
            return await integrations.enriquecer_url("https://banco-falso.xyz/login", client=client)

    resultado = asyncio.run(ejecutar())
    assert resultado["verdict"] == "malicious"
    assert resultado["risk_score"] >= 90
    gsb = next(p for p in resultado["providers"] if p["provider"] == "google_safe_browsing")
    assert gsb["malicious"] is True
    assert gsb["details"]["threat_types"] == ["SOCIAL_ENGINEERING"]


def test_virustotal_mock(monkeypatch):
    monkeypatch.setattr(settings, "VIRUSTOTAL_API_KEY", "clave-falsa")

    async def handler(request: httpx.Request):
        assert "virustotal.com" in request.url.host
        return httpx.Response(
            200,
            json={
                "data": {
                    "attributes": {
                        "last_analysis_stats": {
                            "malicious": 4,
                            "suspicious": 1,
                            "harmless": 60,
                            "undetected": 5,
                        }
                    }
                }
            },
        )

    async def ejecutar():
        async with _cliente(handler) as client:
            return await integrations.enriquecer_url("https://robo-datos.top", client=client)

    resultado = asyncio.run(ejecutar())
    vt = next(p for p in resultado["providers"] if p["provider"] == "virustotal")
    assert vt["status"] == "ok"
    assert vt["malicious"] is True
    assert vt["detections"] == 5
    assert resultado["verdict"] == "malicious"


def test_phishtank_mock(monkeypatch):
    monkeypatch.setattr(settings, "PHISHTANK_API_KEY", "clave-falsa")

    async def handler(request: httpx.Request):
        assert "phishtank.com" in request.url.host
        return httpx.Response(
            200,
            json={"results": {"valid": True, "in_database": True, "phish_id": 12345}},
        )

    async def ejecutar():
        async with _cliente(handler) as client:
            return await integrations.enriquecer_url("https://phishing.example", client=client)

    resultado = asyncio.run(ejecutar())
    phish = next(p for p in resultado["providers"] if p["provider"] == "phishtank")
    assert phish["malicious"] is True
    assert phish["risk_score"] == 95
    assert resultado["verdict"] == "malicious"


def test_urlhaus_mock(monkeypatch):
    monkeypatch.setattr(settings, "URLHAUS_AUTH_KEY", "clave-falsa")

    async def handler(request: httpx.Request):
        assert "urlhaus-api.abuse.ch" in request.url.host
        assert request.headers.get("Auth-Key") == "clave-falsa"
        return httpx.Response(
            200,
            json={
                "query_status": "ok",
                "threat": "malware_download",
                "url_status": "online",
                "tags": ["elf"],
                "urlhaus_reference": "https://urlhaus.abuse.ch/url/1/",
            },
        )

    async def ejecutar():
        async with _cliente(handler) as client:
            return await integrations.enriquecer_url("http://malware.example/payload", client=client)

    resultado = asyncio.run(ejecutar())
    urlhaus = next(p for p in resultado["providers"] if p["provider"] == "urlhaus")
    assert urlhaus["status"] == "ok"
    assert urlhaus["malicious"] is True
    assert urlhaus["risk_score"] == 88
    assert urlhaus["details"]["threat"] == "malware_download"
    assert resultado["verdict"] == "malicious"


def test_apwg_feed_mock(monkeypatch):
    monkeypatch.setattr(settings, "APWG_FEED_URL", "https://apwg.example/feed.json")
    monkeypatch.setattr(settings, "APWG_API_KEY", "clave-falsa")

    async def handler(request: httpx.Request):
        assert "apwg.example" in request.url.host
        assert request.headers.get("authorization") == "Bearer clave-falsa"
        return httpx.Response(200, json={"indicators": ["https://fraude-apwg.example/pago"]})

    async def ejecutar():
        async with _cliente(handler) as client:
            return await integrations.enriquecer_url("https://fraude-apwg.example/pago", client=client)

    resultado = asyncio.run(ejecutar())
    apwg = next(p for p in resultado["providers"] if p["provider"] == "apwg")
    assert apwg["malicious"] is True
    assert apwg["risk_score"] == 85
    assert resultado["verdict"] == "malicious"


def test_cache_evita_llamadas_repetidas(monkeypatch):
    monkeypatch.setattr(settings, "GSB_API_KEY", "clave-falsa")
    llamadas = {"total": 0}

    async def handler(request: httpx.Request):
        llamadas["total"] += 1
        return httpx.Response(200, json={"matches": []})

    async def ejecutar():
        async with _cliente(handler) as client:
            await integrations.consultar_google_safe_browsing("https://cache.example", client=client)
            await integrations.consultar_google_safe_browsing("https://cache.example", client=client)

    asyncio.run(ejecutar())
    assert llamadas["total"] == 1


def test_error_de_proveedor_no_tumba_el_analisis(monkeypatch):
    monkeypatch.setattr(settings, "GSB_API_KEY", "clave-falsa")

    async def handler(request: httpx.Request):
        raise httpx.ConnectError("sin red", request=request)

    async def ejecutar():
        async with _cliente(handler) as client:
            return await integrations.enriquecer_url("https://caido.example", client=client)

    resultado = asyncio.run(ejecutar())
    gsb = next(p for p in resultado["providers"] if p["provider"] == "google_safe_browsing")
    assert gsb["status"] == "error"
    assert resultado["verdict"] == "unknown"
    assert "no respondieron" in resultado["summary"]


def test_ingesta_apwg_actualiza_feed():
    respuesta = integrations.ingestar_indicadores_apwg(
        ["https://malo.example", {"domain": "otro-malo.example"}]
    )
    assert respuesta["total_feed"] == 2
    assert respuesta["fuente"].startswith("APWG")
