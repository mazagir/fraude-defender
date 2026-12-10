"""Pruebas de contrato HTTP para catálogo, integraciones y modelo ML."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_catalogo_marcas_expone_paises_y_filtros():
    response = client.get("/api/v1/marcas")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 100
    assert len(data["brands"]) == data["total"]

    filtrado = client.get("/api/v1/marcas", params={"country": "CO", "q": "nequi"})
    assert filtrado.status_code == 200
    nombres = [b["name"] for b in filtrado.json()["brands"]]
    assert any("Nequi" in nombre for nombre in nombres)


def test_estadisticas_catalogo():
    response = client.get("/api/v1/marcas/estadisticas")
    assert response.status_code == 200
    data = response.json()
    assert data["marcas"] >= 100
    assert data["paises"] >= 10
    assert "CO" in data["por_pais"]


def test_estado_integraciones_sin_secretos():
    response = client.get("/api/v1/integrations")
    assert response.status_code == 200
    data = response.json()
    assert set(data) >= {"enabled", "providers", "configured_count", "degraded"}
    assert len(data["providers"]) == 6
    for proveedor in data["providers"]:
        assert set(proveedor) == {"id", "label", "configured", "required_env"}
        assert proveedor["required_env"].isupper()


def test_enriquecer_sin_claves_responde_degradado():
    response = client.post(
        "/api/v1/integrations/enriquecer",
        json={"url": "https://ejemplo-inofensivo.com"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in {"degraded", "ok"}
    assert data["verdict"] in {"unavailable", "unknown", "malicious"}


def test_ingesta_apwg_requiere_autenticacion():
    response = client.post(
        "/api/v1/integrations/apwg/ingest",
        json={"indicators": ["https://malo.example"]},
    )
    assert response.status_code == 401


def test_modelo_ml_responde_metricas_o_fallback():
    response = client.get("/api/v1/ml/modelo")
    assert response.status_code == 200
    data = response.json()
    assert "trained" in data
    assert "labels" in data
    assert "feedback_loop" in data
    if data["trained"]:
        assert data["metrics"] is not None
        assert len(data["feature_importance"]) > 0


def test_predecir_expone_probabilidad():
    response = client.post(
        "/api/v1/ml/predecir",
        json={"tipo": "url", "contenido": "https://banco-falso.xyz/otp", "risk_score": 75},
    )
    assert response.status_code == 200
    data = response.json()
    assert 0.0 <= data["probabilidad"] <= 1.0
    assert data["nivel"] in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}


def test_analisis_url_incluye_integraciones_y_modelo():
    response = client.post(
        "/api/v1/reportes/analizar",
        json={"tipo": "url", "contenido": "https://banco-falso.xyz/otp"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "integraciones" in data
    assert "modelo_ml" in data
    assert data["integraciones"]["url"].startswith("https://")
    assert data["modelo_ml"]["metodo"] in {"logistic_regression", "heuristic_fallback"}
