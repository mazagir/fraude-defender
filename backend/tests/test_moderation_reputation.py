"""test_moderation_reputation.py — feed verificado, moderación y reputación."""
import os
import sys

from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

TEST_DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "test_moderation_reputation.db"))
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["DB_PROVIDER"] = "direct"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-para-pruebas-unitarias-32chars!!"
os.environ["ALLOWED_API_KEYS"] = "aegis_test_api_key_2026"
os.environ["ENVIRONMENT"] = "testing"

from fastapi.testclient import TestClient

from app.core.database import Base, SessionLocal, engine
from app.core.security import hashear_password
from app.main import _run_migrations, app, limiter
from app.models.db import FraudReport, User

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)
BASE = "/api/v1/reportes"
PASSWORD = "claveSegura2026!!XY"


def _reset() -> None:
    db = SessionLocal()
    try:
        db.query(FraudReport).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    try:
        limiter.reset()
    except Exception:
        pass


def _crear_usuario(email: str, rol: str = "analista") -> User:
    db = SessionLocal()
    try:
        usuario = User(
            nombre="Usuario Prueba",
            email=email,
            hashed_password=hashear_password(PASSWORD),
            rol=rol,
            es_activo=True,
        )
        db.add(usuario)
        db.commit()
        db.refresh(usuario)
        db.expunge(usuario)
        return usuario
    finally:
        db.close()


def _login(email: str) -> dict:
    resp = client.post("/api/v1/auth/login", data={"username": email, "password": PASSWORD})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _payload(**overrides) -> dict:
    data = {
        "domain": "moderacion-demo.xyz",
        "description": "Suplantación de identidad para robar credenciales bancarias.",
    }
    data.update(overrides)
    return data


def _crear_reporte(headers=None, **overrides):
    resp = client.post(BASE, json=_payload(**overrides), headers=headers or {})
    assert resp.status_code == 201, resp.text
    return resp.json()


class TestFeedVerificado:
    def setup_method(self):
        _reset()

    def test_reporte_pendiente_no_aparece_en_feed_publico(self):
        _crear_reporte(domain="pendiente-feed.xyz")
        publico = client.get(f"{BASE}/publico/listar").json()
        assert all(item["domain"] != "pendiente-feed.xyz" for item in publico["items"])

    def test_reporte_verificado_aparece_en_feed_publico(self):
        admin = _crear_usuario("admin-feed@gmail.com", rol="super_admin")
        headers = _login(admin.email)
        reporte = _crear_reporte(domain="verificado-feed.xyz")

        resp = client.patch(
            f"{BASE}/{reporte['id']}/moderar",
            json={"status": "verified", "note": "Confirmado por el equipo"},
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "verified"
        assert resp.json()["verified_by"] == admin.email

        publico = client.get(f"{BASE}/publico/listar").json()
        item = next(i for i in publico["items"] if i["domain"] == "verificado-feed.xyz")
        assert item["report_count"] == 1
        assert item["verified_at"] is not None
        assert "*" not in item["domain"]

    def test_reporte_rechazado_no_aparece_ni_en_listado_autenticado_por_defecto(self):
        admin = _crear_usuario("admin-rechazo@gmail.com", rol="super_admin")
        headers = _login(admin.email)
        reporte = _crear_reporte(domain="rechazado-feed.xyz")

        resp = client.patch(
            f"{BASE}/{reporte['id']}/moderar",
            json={"status": "rejected", "note": "Duplicado de otro caso"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["verified_at"] is None

        publico = client.get(f"{BASE}/publico/listar").json()
        assert all(i["domain"] != "rechazado-feed.xyz" for i in publico["items"])

        autenticado = client.get(f"{BASE}?estado=rejected", headers=headers).json()
        assert any(i["domain"] == "rechazado-feed.xyz" for i in autenticado["items"])


class TestModeracionPermisos:
    def setup_method(self):
        _reset()

    def test_moderar_sin_token_retorna_401(self):
        reporte = _crear_reporte(domain="sin-token.xyz")
        resp = client.patch(f"{BASE}/{reporte['id']}/moderar", json={"status": "verified"})
        assert resp.status_code == 401

    def test_moderar_como_analista_retorna_403(self):
        analista = _crear_usuario("analista@gmail.com", rol="analista")
        headers = _login(analista.email)
        reporte = _crear_reporte(domain="analista-403.xyz")
        resp = client.patch(
            f"{BASE}/{reporte['id']}/moderar",
            json={"status": "verified"},
            headers=headers,
        )
        assert resp.status_code == 403

    def test_estado_de_moderacion_invalido_retorna_422(self):
        admin = _crear_usuario("admin-invalido@gmail.com", rol="admin")
        headers = _login(admin.email)
        reporte = _crear_reporte(domain="invalido.xyz")
        resp = client.patch(
            f"{BASE}/{reporte['id']}/moderar",
            json={"status": "aprobado"},
            headers=headers,
        )
        assert resp.status_code == 422


class TestReputacion:
    def setup_method(self):
        _reset()

    def test_reporte_autenticado_se_asocia_al_usuario(self):
        usuario = _crear_usuario("autor@gmail.com")
        headers = _login(usuario.email)
        reporte = _crear_reporte(headers=headers, domain="autor.xyz")

        db = SessionLocal()
        try:
            guardado = db.query(FraudReport).filter(FraudReport.id == reporte["id"]).one()
            assert guardado.user_id == usuario.id
        finally:
            db.close()

        stats = client.get(f"{BASE}/mi-reputacion", headers=headers).json()
        assert stats == {
            "total": 1,
            "verified": 0,
            "pending": 1,
            "rejected": 0,
            "duplicates": 0,
            "reputation": 5,
        }

    def test_reputacion_suma_al_verificar_y_aparece_en_leaderboard(self):
        usuario = _crear_usuario("verificado@gmail.com")
        admin = _crear_usuario("admin-rep@gmail.com", rol="super_admin")
        headers_usuario = _login(usuario.email)
        headers_admin = _login(admin.email)

        reporte = _crear_reporte(headers=headers_usuario, domain="reputacion.xyz")
        client.patch(
            f"{BASE}/{reporte['id']}/moderar",
            json={"status": "verified"},
            headers=headers_admin,
        )

        stats = client.get(f"{BASE}/mi-reputacion", headers=headers_usuario).json()
        assert stats["verified"] == 1
        assert stats["pending"] == 0
        assert stats["reputation"] == 30

        ranking = client.get("/api/v1/admin/leaderboard").json()["rankings"]
        fila = next(r for r in ranking if r["id"] == usuario.id)
        assert fila["reports"] == 1
        assert fila["xp"] == 30

    def test_duplicado_no_crea_reporte_ni_doble_reputacion(self):
        usuario = _crear_usuario("dup@gmail.com")
        headers = _login(usuario.email)

        primero = _crear_reporte(headers=headers, domain="duplicado-rep.xyz")
        segundo = _crear_reporte(
            headers=headers,
            domain="HTTPS://WWW.Duplicado-Rep.xyz/ruta",
            description="Segundo reporte del mismo dominio fraudulento.",
        )
        assert segundo["id"] == primero["id"]
        assert segundo["report_count"] == 2

        db = SessionLocal()
        try:
            assert db.query(FraudReport).count() == 1
        finally:
            db.close()

        stats = client.get(f"{BASE}/mi-reputacion", headers=headers).json()
        assert stats["total"] == 1
        assert stats["duplicates"] == 1


class TestBackfillLegacy:
    def setup_method(self):
        _reset()

    def test_backfill_verifica_reportes_historicos_sin_hash(self):
        db = SessionLocal()
        try:
            db.add(FraudReport(
                domain="legacy-sin-hash.xyz",
                description="Reporte histórico previo a Fase 2.",
                risk_level="HIGH",
                status="pending",
                dedup_hash=None,
                created_at=datetime.now(timezone.utc),
            ))
            db.commit()
        finally:
            db.close()

        _run_migrations()
        _run_migrations()

        db = SessionLocal()
        try:
            reporte = db.query(FraudReport).filter(FraudReport.domain == "legacy-sin-hash.xyz").one()
            assert reporte.status == "verified"
            assert reporte.verified_by == "migracion_2.3"
            assert reporte.verified_at is not None
        finally:
            db.close()
