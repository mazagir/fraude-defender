# Monitoreo

## Backend (Sentry)

1. Crea un proyecto en sentry.io (Python / FastAPI).
2. En Render → `agishield-api` → Environment, agrega `SENTRY_DSN`.
3. Opcional: `SENTRY_TRACES_SAMPLE_RATE=0.1`.

Sin `SENTRY_DSN`, Sentry queda **desactivado** y la app funciona igual. La integración
está en `backend/app/core/observability.py` y se inicializa en `main.py`.

## Frontend (Sentry) — opcional

```bash
cd frontend
npm install @sentry/react
```

En `frontend/src/main.tsx`, antes de renderizar:

```ts
import * as Sentry from "@sentry/react";

if (import.meta.env.VITE_SENTRY_DSN) {
  Sentry.init({
    dsn: import.meta.env.VITE_SENTRY_DSN,
    environment: import.meta.env.MODE,
    tracesSampleRate: 0.0,
  });
}
```

Define `VITE_SENTRY_DSN` en Vercel (Preview y Production).

## Uptime

- **UptimeRobot** (free): monitor HTTPS cada 5 min a `https://agishield-api.onrender.com/health`.
- Alternativa: el workflow `keep-alive.yml` ya hace ping cada 10 min.

## Salud

`GET /health` devuelve estado, versión, entorno y proveedor de base de datos.
