"""test_webhooks.py — Pruebas del webhook de WhatsApp (Twilio TwiML)."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

TEST_DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "test_webhooks.db"))
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-para-pruebas-unitarias-32chars!!"
os.environ["ALLOWED_API_KEYS"] = "aegis_test_api_key_2026"
os.environ["ENVIRONMENT"] = "testing"
os.environ.pop("TWILIO_AUTH_TOKEN", None)

from fastapi.testclient import TestClient
from app.main import app
from app.core.database import Base, engine

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)


class TestWebhookWhatsApp:
    def test_saludo_bienvenida(self):
        resp = client.post(
            "/api/v1/webhooks/whatsapp",
            data={"From": "whatsapp:+573001234567", "Body": "hola"},
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/xml")
        assert "<Response>" in resp.text and "<Message>" in resp.text
        assert "Bienvenido a AgielShield" in resp.text

    def test_comando_ayuda(self):
        resp = client.post(
            "/api/v1/webhooks/whatsapp",
            data={"From": "whatsapp:+573001234567", "Body": "ayuda"},
        )
        assert resp.status_code == 200
        assert "AgielShield Bot" in resp.text

    def test_analisis_mensaje_sospechoso(self):
        resp = client.post(
            "/api/v1/webhooks/whatsapp",
            data={
                "From": "whatsapp:+573001234567",
                "Body": "http://banco-seguro-verificacion.xyz/login tu cuenta fue bloqueada ingresa tu clave",
            },
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/xml")
        assert "Análisis de riesgo" in resp.text
        assert "<Message>" in resp.text

    def test_cuerpo_vacio_devuelve_bienvenida(self):
        resp = client.post(
            "/api/v1/webhooks/whatsapp",
            data={"From": "whatsapp:+573001234567", "Body": ""},
        )
        assert resp.status_code == 200
        assert "Bienvenido a AgielShield" in resp.text

    def test_escaped_xml_en_respuesta(self):
        from app.api.v1.endpoints.webhooks import _twiml
        xml = _twiml('mensaje con <etiquetas> & "comillas" http://x.xyz/?a=1&b=2')
        assert "<Message>mensaje con &lt;etiquetas&gt; &amp; \"comillas\" http://x.xyz/?a=1&amp;b=2</Message>" in xml
        assert "<etiquetas>" not in xml

    def test_firma_invalida_rechazada_cuando_token_configurado(self, monkeypatch):
        monkeypatch.setenv("TWILIO_AUTH_TOKEN", "token_secreto_test")
        resp = client.post(
            "/api/v1/webhooks/whatsapp",
            data={"From": "whatsapp:+573001234567", "Body": "hola"},
            headers={"X-Twilio-Signature": "firma-invalida=="},
        )
        assert resp.status_code == 403


class TestWebhookTelegram:
    def _capturar(self, monkeypatch):
        import app.api.v1.endpoints.webhooks as wh
        enviados = []

        async def fake(chat_id, texto):
            enviados.append((chat_id, texto))
            return True

        monkeypatch.setattr(wh, "_enviar_telegram", fake)
        return enviados

    def test_saludo_envia_bienvenida(self, monkeypatch):
        enviados = self._capturar(monkeypatch)
        resp = client.post(
            "/api/v1/webhooks/telegram",
            json={"message": {"chat": {"id": 123}, "text": "/start"}},
        )
        assert resp.status_code == 200
        assert resp.json() == {"ok": True}
        assert enviados and enviados[0][0] == 123
        assert "Bienvenido a AgielShield" in enviados[0][1]

    def test_comando_ayuda(self, monkeypatch):
        enviados = self._capturar(monkeypatch)
        resp = client.post(
            "/api/v1/webhooks/telegram",
            json={"message": {"chat": {"id": 123}, "text": "ayuda"}},
        )
        assert resp.status_code == 200
        assert "AgielShield Bot" in enviados[0][1]

    def test_analisis_mensaje(self, monkeypatch):
        enviados = self._capturar(monkeypatch)
        resp = client.post(
            "/api/v1/webhooks/telegram",
            json={"message": {"chat": {"id": 123}, "text": "http://banco-falso.xyz/login verifica tu clave"}},
        )
        assert resp.status_code == 200
        assert "Análisis de riesgo" in enviados[0][1]

    def test_sin_chat_no_envia(self, monkeypatch):
        enviados = self._capturar(monkeypatch)
        resp = client.post("/api/v1/webhooks/telegram", json={})
        assert resp.status_code == 200
        assert enviados == []

    def test_secreto_invalido_rechazado(self, monkeypatch):
        monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "secreto_test")
        resp = client.post(
            "/api/v1/webhooks/telegram",
            json={},
            headers={"X-Telegram-Bot-Api-Secret-Token": "otro"},
        )
        assert resp.status_code == 403

    def test_envia_sendmessage_real(self, monkeypatch):
        import asyncio
        import httpx

        llamadas = []

        class FakeResponse:
            status_code = 200

        class FakeClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, url, json=None):
                llamadas.append((url, json))
                return FakeResponse()

        monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token_falso_test")
        monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

        from app.api.v1.endpoints.webhooks import _enviar_telegram
        ok = asyncio.run(_enviar_telegram(123, "hola"))

        assert ok is True
        assert llamadas[0][0] == "https://api.telegram.org/bottoken_falso_test/sendMessage"
        assert llamadas[0][1]["chat_id"] == 123
        assert llamadas[0][1]["text"] == "hola"