"""Regresiones de endurecimiento: autorización, PII, integridad y abuso.

Cubre C-01 (IDOR al borrar), C-02 (PII en listado autenticado), A-01
(risk_level del cliente), ML sin risk_score del cliente, creación de usuarios
por JSON, política de contraseñas y falsos positivos heurísticos.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-para-pruebas-unitarias-32chars!!")
os.environ.setdefault("ALLOWED_API_KEYS", "aegis_test_api_key_2026")
os.environ.setdefault("ENVIRONMENT", "testing")

from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.core.security import hashear_password
from app.main import app, limiter
from app.models.db import AuditLog, FraudReport, ScanHistory, User
from app.services import ml_model
from app.services.risk_engine import IndicatorOfCompromise, RiskHeuristicEngine

client = TestClient(app)
API_KEY = {"X-API-KEY": "aegis_test_api_key_2026"}
PASSWORD = "claveSegura2026!!XY"
BASE = "/api/v1/reportes"


def _reset() -> None:
    db = SessionLocal()
    try:
        db.query(ScanHistory).delete()
        db.query(AuditLog).delete()
        db.query(FraudReport).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    ml_model.invalidar_cache_modelo()
    try:
        limiter.reset()
    except Exception:
        pass


def _crear_usuario(email: str, rol: str = "analista") -> User:
    db = SessionLocal()
    try:
        usuario = User(
            nombre="Usuario Seguridad",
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
        "phone_number": "+573001112233",
        "bank_account": "Nequi - 3001112233",
        "domain": "seguridad-demo.xyz",
        "description": "Suplantación para robar credenciales bancarias.",
    }
    data.update(overrides)
    return data


def _crear_reporte(headers=None, **overrides) -> dict:
    resp = client.post(BASE, json=_payload(**overrides), headers=headers or {})
    assert resp.status_code == 201, resp.text
    return resp.json()


class TestBorradoAutorizado:
    def setup_method(self):
        _reset()

    def test_dueno_puede_borrar_su_reporte(self):
        dueno = _crear_usuario("dueno-borrado@gmail.com")
        headers = _login(dueno.email)
        reporte = _crear_reporte(headers=headers, domain="propio-borrado.xyz")

        resp = client.delete(f"{BASE}/{reporte['id']}", headers=headers)
        assert resp.status_code == 204, resp.text

    def test_tercero_no_puede_borrar_reporte_ajeno(self):
        dueno = _crear_usuario("dueno-ajeno@gmail.com")
        atacante = _crear_usuario("atacante-ajeno@gmail.com")
        headers_dueno = _login(dueno.email)
        headers_atacante = _login(atacante.email)
        reporte = _crear_reporte(headers=headers_dueno, domain="ajeno-idor.xyz")

        resp = client.delete(f"{BASE}/{reporte['id']}", headers=headers_atacante)
        assert resp.status_code == 403, resp.text

        db = SessionLocal()
        try:
            assert db.query(FraudReport).filter(FraudReport.id == reporte["id"]).first() is not None
        finally:
            db.close()

    def test_admin_puede_borrar_y_queda_auditoria(self):
        dueno = _crear_usuario("dueno-admin@gmail.com")
        admin = _crear_usuario("admin-borrado@gmail.com", rol="super_admin")
        headers_dueno = _login(dueno.email)
        headers_admin = _login(admin.email)
        reporte = _crear_reporte(headers=headers_dueno, domain="admin-borrado.xyz")

        resp = client.delete(f"{BASE}/{reporte['id']}", headers=headers_admin)
        assert resp.status_code == 204, resp.text

        db = SessionLocal()
        try:
            auditoria = (
                db.query(AuditLog)
                .filter(AuditLog.action == "DELETE_REPORT", AuditLog.target_id == str(reporte["id"]))
                .first()
            )
            assert auditoria is not None
            assert auditoria.admin_email == admin.email
        finally:
            db.close()

    def test_api_key_de_servicio_no_puede_borrar(self):
        reporte = _crear_reporte(domain="api-key-borrado.xyz")
        resp = client.delete(f"{BASE}/{reporte['id']}", headers=API_KEY)
        assert resp.status_code == 403, resp.text


class TestPrivacidadListado:
    def setup_method(self):
        _reset()

    def test_pendiente_ajeno_no_se_expone_y_verificado_se_enmascara(self):
        dueno = _crear_usuario("dueno-pii@gmail.com")
        tercero = _crear_usuario("tercero-pii@gmail.com")
        admin = _crear_usuario("admin-pii@gmail.com", rol="super_admin")
        headers_dueno = _login(dueno.email)
        headers_tercero = _login(tercero.email)
        headers_admin = _login(admin.email)

        reporte = _crear_reporte(
            headers=headers_dueno,
            domain="pii-demo.xyz",
            phone_number="+573009998877",
            bank_account="Nequi - 3009998877",
        )

        # Un tercero no debe ver reportes pendientes ajenos.
        listado_tercero = client.get(BASE, headers=headers_tercero).json()
        assert all(item["id"] != reporte["id"] for item in listado_tercero["items"])

        # El dueño sí ve su reporte con PII completa.
        listado_dueno = client.get(BASE, headers=headers_dueno).json()
        propio = next(item for item in listado_dueno["items"] if item["id"] == reporte["id"])
        assert propio["phone_number"] == "+573009998877"
        assert "user_id" in propio

        # Al verificarse, el tercero lo ve enmascarado y sin metadatos internos.
        client.patch(
            f"{BASE}/{reporte['id']}/moderar",
            json={"status": "verified", "note": "dato interno"},
            headers=headers_admin,
        )
        listado_tercero = client.get(BASE, headers=headers_tercero).json()
        ajeno = next(item for item in listado_tercero["items"] if item["id"] == reporte["id"])
        assert ajeno["phone_number"] != "+573009998877"
        assert "*" in ajeno["phone_number"]
        assert "3009998877" not in ajeno["bank_account"]
        assert "user_id" not in ajeno
        assert "verified_by" not in ajeno
        assert "moderation_note" not in ajeno

        # El feed público sigue enmascarando.
        publico = client.get(f"{BASE}/publico/listar").json()
        item_publico = next(i for i in publico["items"] if i["id"] == reporte["id"])
        assert item_publico["phone_number"] != "+573009998877"

    def test_api_key_solo_ve_feed_verificado_y_enmascarado(self):
        dueno = _crear_usuario("dueno-api-key@gmail.com")
        headers_dueno = _login(dueno.email)
        _crear_reporte(headers=headers_dueno, domain="api-key-feed.xyz")
        resp = client.get(BASE, headers=API_KEY)
        assert resp.status_code == 200
        assert resp.json()["items"] == []


class TestIntegridadRiesgoYML:
    def setup_method(self):
        _reset()

    def test_risk_level_del_cliente_no_degrada_un_reporte_malicioso(self):
        resp = client.post(
            BASE,
            json={
                "domain": "banco-falso.xyz",
                "description": "Amenaza con cobro abusivo y extorsión.",
                "risk_level": "LOW",
            },
        )
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["risk_level"] != "LOW"
        assert data["risk_score"] > 25

    def test_risk_level_del_cliente_no_eleva_un_reporte_benigno(self):
        resp = client.post(
            BASE,
            json={
                "domain": "sitio-normal.com",
                "description": "Consulta de soporte sin enlaces ni datos.",
                "risk_level": "CRITICAL",
            },
        )
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["risk_level"] == "LOW"
        assert data["risk_score"] <= 25

    def test_ml_predecir_ignora_risk_score_del_cliente(self):
        ml_model.invalidar_cache_modelo()
        resp = client.post(
            "/api/v1/ml/predecir",
            json={
                "tipo": "mensaje",
                "contenido": "Consulta normal de soporte sin enlaces ni solicitud de datos.",
                "risk_score": 100,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["probabilidad"] < 0.5
        assert data["nivel"] in {"LOW", "MEDIUM"}

    def test_etiquetas_de_backfill_no_entrenan_el_modelo(self):
        db = SessionLocal()
        try:
            db.add(
                FraudReport(
                    domain="backfill.xyz",
                    description="Reporte histórico sin revisión humana.",
                    risk_level="HIGH",
                    status="verified",
                    verified_by="migracion_2.3",
                )
            )
            db.add(
                FraudReport(
                    domain="humano.xyz",
                    description="Reporte revisado por una persona.",
                    risk_level="HIGH",
                    status="verified",
                    verified_by="analista@agielshield.test",
                )
            )
            db.commit()
            pares, reportes = ml_model._etiquetas(db)
            assert [r.id for r in reportes] == [p[0] for p in pares]
            assert all("backfill.xyz" != r.domain for r in reportes)
            assert any(r.domain == "humano.xyz" for r in reportes)
        finally:
            db.close()


class TestPoliticaCuentas:
    def setup_method(self):
        _reset()

    def test_admin_crea_usuario_por_cuerpo_json(self):
        admin = _crear_usuario("admin-usuarios@gmail.com", rol="super_admin")
        headers = _login(admin.email)
        resp = client.post(
            "/api/v1/admin/usuarios",
            json={
                "nombre": "Nuevo Analista",
                "email": "nuevo.analista@gmail.com",
                "password": "claveSegura2026!",
                "rol": "analista",
            },
            headers=headers,
        )
        assert resp.status_code == 201, resp.text
        assert resp.json()["user"]["rol"] == "analista"

    def test_admin_no_puede_crear_super_admin_por_api(self):
        admin = _crear_usuario("admin-super@gmail.com", rol="super_admin")
        headers = _login(admin.email)
        resp = client.post(
            "/api/v1/admin/usuarios",
            json={
                "nombre": "Super Peligroso",
                "email": "super.peligroso@gmail.com",
                "password": "claveSegura2026!",
                "rol": "super_admin",
            },
            headers=headers,
        )
        assert resp.status_code == 422

    def test_password_debil_es_rechazada(self):
        for password in ("sololetrasseguras", "123456789012", "Corta1"):
            resp = client.post(
                "/api/v1/auth/registro",
                json={
                    "nombre": "Password Débil",
                    "email": "debil@gmail.com",
                    "password": password,
                },
            )
            assert resp.status_code == 422, f"{password!r} fue aceptada"


class TestHeuristicasBenignas:
    def test_mensajes_cotidianos_no_son_fraude(self):
        engine = RiskHeuristicEngine()
        for descripcion in (
            "pago de la factura",
            "pagar la deuda",
            "portal del cliente",
        ):
            assessment = engine.evaluate(
                IndicatorOfCompromise(
                    domain="empresa-confiable.com",
                    description=descripcion,
                )
            )
            assert assessment.level == "LOW", descripcion
            assert assessment.score <= 25, descripcion

    def test_patron_malicioso_sigue_detectandose(self):
        engine = RiskHeuristicEngine()
        assessment = engine.evaluate(
            IndicatorOfCompromise(
                domain="cobranza-ilegal.xyz",
                description="Amenaza por WhatsApp con cobro abusivo de intereses.",
            )
        )
        assert assessment.level in {"HIGH", "CRITICAL"}
        assert "extortion" in assessment.matched_fraud_types
