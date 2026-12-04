import base64
import hashlib
import hmac
import logging
import os
import httpx

from fastapi import APIRouter, Form, Request, Response, status

from app.main import limiter
from app.services.gemini_service import GeminiService

logger = logging.getLogger(__name__)

router = APIRouter()

WELCOME_TEXT = (
    "🛡️ *Bienvenido a AgielShield* — Tu escudo contra estafas y phishing.\n\n"
    "Envíame cualquier enlace, SMS o mensaje sospechoso y te responderé con su "
    "nivel de riesgo al instante.\n\n"
    "Escribe *ayuda* para ver el menú."
)
HELP_TEXT = (
    "🛡️ *AgielShield Bot*\n\n"
    "Pega el texto, enlace o mensaje que desconfías (sin necesidad de comandos) "
    "y lo analizaré con IA:\n"
    "• URLs de phishing bancario\n"
    "• Extorsiones y montadeudas por WhatsApp\n"
    "• SMS falsos de paquetería\n\n"
        "_Servicio gratuito de la comunidad AgielShield._"
)


def _risk_emoji(level: str) -> str:
    return {"CRITICAL": "🚨", "HIGH": "⚠️", "MEDIUM": "🟠", "LOW": "✅"}.get(level.upper(), "🔎")


def _format_reply(result: dict) -> str:
    level = str(result.get("level", "LOW")).upper()
    lines = [
        f"{_risk_emoji(level)} *AgielShield — Análisis de riesgo*",
        f"Nivel: *{level}* ({result.get('score', 0)}%)",
        "",
        str(result.get("explanation", "") or "").strip() or "Sin detalles disponibles.",
    ]
    indicators = result.get("indicators") or []
    if indicators:
        lines.append("")
        lines.append("*Indicadores detectados:*")
        lines.extend(f"• {str(ind)[:80]}" for ind in indicators[:4])
    recommendations = result.get("recommendations") or []
    if recommendations:
        lines.append("")
        lines.append("*Recomendaciones:*")
        lines.extend(f"✓ {str(rec)[:80]}" for rec in recommendations[:3])
    lines.append("")
    lines.append("Verifícalo tú mismo: https://frontend-mazagirs-projects.vercel.app")
    return "\n".join(lines)


def _twiml(message: str) -> str:
    safe = message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f"<Response><Message>{safe}</Message></Response>"
    )


def _validar_firma_twilio(request: Request, params: dict[str, str]) -> bool:
    token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
    if not token:
        logger.warning("TWILIO_AUTH_TOKEN no configurado: webhook acepta solicitudes sin validar firma.")
        return True
    firma = request.headers.get("x-twilio-signature", "")
    if not firma:
        return False
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    url = str(request.url).replace(f"{request.url.scheme}://", f"{scheme}://", 1)
    datos = url + "".join(f"{key}{value}" for key, value in sorted(params.items()))
    esperada = base64.b64encode(
        hmac.new(token.encode(), datos.encode(), hashlib.sha1).digest()
    ).decode()
    return hmac.compare_digest(esperada, firma)


@router.post("/whatsapp", status_code=status.HTTP_200_OK)
@limiter.limit("60/minute")
async def whatsapp_webhook(
    request: Request,
    From: str = Form(default=""),
    Body: str = Form(default=""),
):
    """Webhook Twilio para el bot de WhatsApp.

    Responde con TwiML XML analizando el texto recibido con el motor de IA.
    Firma opcionalmente validada si TWILIO_AUTH_TOKEN está configurado.
    """
    try:
        form = {str(k): str(v) for k, v in (await request.form()).items()}
    except Exception:
        form = {"From": From, "Body": Body}
    if not _validar_firma_twilio(request, form):
        return Response(
            content=_twiml("🔒 No pude verificar la solicitud."),
            media_type="application/xml",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    texto = Body.strip()
    if not texto or texto.lower() in {"hola", "menu", "menú"}:
        respuesta = WELCOME_TEXT
    elif texto.lower() in {"ayuda", "help"}:
        respuesta = HELP_TEXT
    else:
        servicio = GeminiService()
        resultado = await servicio.analizar_sospecha(tipo="whatsapp", contenido=texto[:1500])
        respuesta = _format_reply(resultado)

    return Response(content=_twiml(respuesta), media_type="application/xml")


TELEGRAM_API = "https://api.telegram.org"


async def _enviar_telegram(chat_id: int, texto: str) -> bool:
    """Envía un mensaje vía Telegram Bot API. No-op si falta el token."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        logger.warning("TELEGRAM_BOT_TOKEN no configurado: no se envía respuesta.")
        return False
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                f"{TELEGRAM_API}/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": texto[:4000], "disable_web_page_preview": True},
            )
        if resp.status_code >= 400:
            logger.warning("Telegram sendMessage falló: %s", resp.status_code)
        return resp.status_code < 400
    except Exception:
        logger.exception("Error enviando mensaje a Telegram")
        return False


@router.post("/telegram", status_code=status.HTTP_200_OK)
@limiter.limit("60/minute")
async def telegram_webhook(request: Request):
    """Webhook de Telegram Bot API (setWebhook).

    Valida X-Telegram-Bot-Api-Secret-Token si TELEGRAM_WEBHOOK_SECRET está configurado.
    """
    secret = os.getenv("TELEGRAM_WEBHOOK_SECRET", "").strip()
    if secret:
        recibido = request.headers.get("x-telegram-bot-api-secret-token", "")
        if not hmac.compare_digest(recibido, secret):
            return Response(status_code=status.HTTP_403_FORBIDDEN)

    try:
        update = await request.json()
    except Exception:
        return {"ok": True}

    message = update.get("message") or update.get("edited_message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    texto = str(message.get("text") or "").strip()
    if not chat_id:
        return {"ok": True}

    bajo = texto.lower()
    if not texto or bajo in {"/start", "hola", "menu", "menú"}:
        respuesta = WELCOME_TEXT
    elif bajo in {"/help", "ayuda", "help"}:
        respuesta = HELP_TEXT
    else:
        servicio = GeminiService()
        resultado = await servicio.analizar_sospecha(tipo="whatsapp", contenido=texto[:1500])
        respuesta = _format_reply(resultado)

    await _enviar_telegram(chat_id, respuesta)
    return {"ok": True}