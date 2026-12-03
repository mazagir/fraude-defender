# Entorno de staging

Objetivo: probar cambios sin tocar producción (`agishield-api` + Supabase real).

## 1. Backend en Render (plan free)

1. Render → New → Web Service → conecta el repositorio.
2. Runtime: **Docker**. Dockerfile: `backend/Dockerfile`, contexto `backend`.
3. Plan: **Free**. Región: la más cercana disponible.
4. Variables de entorno:
   - `ENVIRONMENT=staging`
   - `DB_PROVIDER=supabase`
   - `SUPABASE_DATABASE_URL` → **usa un proyecto Supabase de staging, NO el de producción**
   - `JWT_SECRET_KEY`
   - `ALLOWED_API_KEYS`
   - `BACKEND_CORS_ORIGINS`
5. Health check: `/health`.
6. Nombre sugerido: `agishield-api-staging`.

> Importante: nunca reutilices la base de producción en staging.

## 2. Frontend en Vercel

- Cada push a una rama genera un **Preview Deployment**.
- En Vercel → Settings → Environment Variables, define `VITE_API_URL` para
  **Preview** apuntando a la API de staging.

## 3. Flujo recomendado

1. Rama `develop` → preview automático.
2. Pruebas en staging.
3. Merge a `main` → producción.

## 4. Keep-alive

El workflow `keep-alive.yml` mantiene despierta la API de producción. Para staging,
puedes añadir otro step con su URL (opcional, consume minutos de GitHub Actions).
