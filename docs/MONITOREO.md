# Monitoreo

## Backend (Sentry)

1. Crea un proyecto en sentry.io (Python / FastAPI).
2. En Render → `agishield-api` → Environment, agrega `SENTRY_DSN`.
3. Opcional: `SENTRY_TRACES_SAMPLE_RATE=0.1`.

Sin `SENTRY_DSN`, Sentry queda **desactivado** y la app funciona igual. La integración
está en `backend/app/core/observability.py` y se inicializa en `main.py`.

## Frontend (Sentry)

1. Crea un proyecto en sentry.io (React / JavaScript).
2. En Vercel → Project Settings → Environment Variables, agrega `VITE_SENTRY_DSN` en
   **Preview** y **Production**.
3. Redeploy del frontend.

Sin `VITE_SENTRY_DSN`, Sentry queda **desactivado**. La integración está en
`frontend/src/services/sentry.ts` y se inicializa en `frontend/src/main.tsx`.

## Uptime

- **UptimeRobot** (free): monitor HTTPS cada 5 min a `https://agishield-api.onrender.com/health`.
- Alternativa: el workflow `keep-alive.yml` ya hace ping cada 10 min.

## Salud

`GET /health` devuelve estado, versión, entorno y proveedor de base de datos.