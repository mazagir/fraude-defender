"""test_dedup_antispam.py — deduplicación y anti-spam de reportes."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

TEST_DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "test_dedup_antispam.db"))
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-para-pruebas-unitarias-32chars!!"
os.environ["ALLOWED_API_KEYS"] = "aegis_test_api_key_2026"
os.environ["ENVIRONMENT"] = "testing"

from fastapi.testclient import TestClient

from app.core.database import Base, engine
from app.main import app, limiter
from app.models.db import FraudReport
from app.models.schemas import FraudReportCreate
from app.services.dedup import (
    DEDUP_WINDOW_HOURS,
    hash_de_reporte,
    normalizar_cuenta,
    normalizar_dominio,
    normalizar_telefono,
)

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)
BASE = "/api/v1/reportes"


def _payload(**overrides):
    data = {
        "domain": "banco-seguro.xyz",
        "description": "Suplantación de identidad para robar credenciales bancarias.",
    }
    data.update(overrides)
    return data


def _limpiar():
    from app.core.database import SessionLocal
    db = SessionLocal()
    try:
        db.query(FraudReport).delete()
        db.commit()
    finally:
        db.close()


def _reset_limiter():
    try:
        limiter.reset()
    except Exception:
        pass


class TestNormalizacion:
    def test_dominio_quita_esquema_www_y_mayusculas(self):
        assert normalizar_dominio("https://WWW.Banco.com/ruta?x=1") == "banco.com"

    def test_dominio_sin_esquema(self):
        assert normalizar_dominio("www.banco.com/ruta") == "banco.com"

    def test_telefono_solo_digitos_y_ultimos_diez(self):
        assert normalizar_telefono("+57 (300) 123-4567") == "3001234567"

    def test_cuenta_extrae_digitos(self):
        assert normalizar_cuenta("Nequi - 300 123 4567") == "3001234567"

    def test_cuenta_alfanumerica(self):
        assert normalizar_cuenta("Cuenta-Ahorros-ABC123") == "cuentaahorrosabc123"


class TestDeduplicacion:
    def setup_method(self):
        _limpiar()
        _reset_limiter()

    def test_mismo_dominio_no_crea_fila_nueva(self):
        r1 = client.post(BASE, json=_payload())
        assert r1.status_code == 201, r1.text

        r2 = client.post(BASE, json=_payload(domain="HTTPS://WWW.Banco-Seguro.xyz/entrar"))
        assert r2.status_code == 201, r2.text
        assert r2.json()["id"] == r1.json()["id"]
        assert r2.json()["report_count"] == 2

        from app.core.database import SessionLocal
        db = SessionLocal()
        try:
            assert db.query(FraudReport).count() == 1
        finally:
            db.close()

    def test_ventana_expirada_crea_reporte_nuevo(self):
        r1 = client.post(BASE, json=_payload(domain="ventana-expirada.xyz"))
        assert r1.status_code == 201

        from app.core.database import SessionLocal
        db = SessionLocal()
        try:
            reporte = db.query(FraudReport).filter(FraudReport.id == r1.json()["id"]).one()
            reporte.last_reported_at = (
                datetime.now(timezone.utc) - timedelta(hours=DEDUP_WINDOW_HOURS + 1)
            )
            db.commit()
        finally:
            db.close()

        r2 = client.post(BASE, json=_payload(domain="ventana-expirada.xyz"))
        assert r2.status_code == 201
        assert r2.json()["id"] != r1.json()["id"]
        assert r2.json()["report_count"] == 1

    def test_hash_ignora_mayusculas_y_www(self):
        a = FraudReportCreate(domain="BANCO.com", description="Reporte uno con suficiente texto.")
        b = FraudReportCreate(domain="https://www.banco.com/ruta", description="Reporte dos distinto.")
        assert hash_de_reporte(a) == hash_de_reporte(b)


class TestAntiSpam:
    def setup_method(self):
        _limpiar()
        _reset_limiter()

    def test_descripcion_corta_rechazada(self):
        resp = client.post(BASE, json=_payload(domain="spam-corto.xyz", description="corto"))
        assert resp.status_code == 422
        assert "10" in resp.json()["detail"]

    def test_demasiados_enlaces_rechazado(self):
        descripcion = "Mira http://a.com http://b.com http://c.com http://d.com"
        resp = client.post(BASE, json=_payload(domain="spam-links.xyz", description=descripcion))
        assert resp.status_code == 422

    def test_caracteres_repetidos_rechazado(self):
        descripcion = "a" * 20 + " fraude"
        resp = client.post(BASE, json=_payload(domain="spam-repetido.xyz", description=descripcion))
        assert resp.status_code == 422

    def test_reporte_legitimo_aceptado(self):
        resp = client.post(BASE, json=_payload(domain="legitimo.xyz"))
        assert resp.status_code == 201
        body = resp.json()
        assert body["status"] == "pending"
        assert body["source"] == "web"
        assert body["report_count"] == 1
        assert body["last_reported_at"] is not None
