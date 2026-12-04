# Bots de mensajería

## WhatsApp (Twilio)

- Endpoint: `POST /api/v1/webhooks/whatsapp` (TwiML).
- Variable opcional: `TWILIO_AUTH_TOKEN` (si existe, se valida `X-Twilio-Signature`).
- Configurar en Twilio Console → Messaging → WhatsApp sandbox/webhook:
  - "When a message comes in": `https://agishield-api.onrender.com/api/v1/webhooks/whatsapp`
  - Método: `POST`.
- Comandos: `hola`/`menu` → bienvenida; `ayuda`/`help` → menú; cualquier otro texto se analiza con IA.

## Telegram

- Endpoint: `POST /api/v1/webhooks/telegram` (JSON Update).
- Variables: `TELEGRAM_BOT_TOKEN` (BotFather) y `TELEGRAM_WEBHOOK_SECRET` (opcional).
- Registrar el webhook (ejecutar una vez, con tu token real fuera del repo):

```bash
curl -X POST "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://agishield-api.onrender.com/api/v1/webhooks/telegram","secret_token":"<TELEGRAM_WEBHOOK_SECRET>"}'
```

- Comandos: `/start`, `hola`, `menu`, `/help`, `ayuda`; cualquier otro texto se analiza con IA.

## Seguridad

- Nunca versionar tokens ni secretos. Configurarlos en Render → Environment.
- Si el secreto no está configurado, el webhook de Telegram acepta el update (igual que WhatsApp sin `TWILIO_AUTH_TOKEN`).