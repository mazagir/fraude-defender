# Entorno de staging

Objetivo: probar cambios sin tocar producción (`agishield-api` + Supabase real).

## 1. Staging local con Docker (recomendado)

No consume Render ni crea proyectos Supabase. Usa PostgreSQL 17 local.

| Recurso | URL |
| --- | --- |
| Frontend | http://localhost:5174 |
| API | http://localhost:8001 |
| Health | http://localhost:8001/health |
| PostgreSQL | localhost:5433 (base `agielshield_staging`) |

Archivos:

- `docker-compose.staging.yml`: DB, API y frontend.
- `backend/.env.staging.example`: plantilla sin secretos.
- `backend/.env.staging`: valores locales reales, ignorado por git.
- `backend/.dockerignore`: evita copiar `.env*` a la imagen.

Uso:

```powershell
# primera vez: crear el entorno local
Copy-Item backend\.env.staging.example backend\.env.staging
# editar JWT_SECRET_KEY y ALLOWED_API_KEYS con valores propios

docker compose -f docker-compose.staging.yml up -d --build
docker compose -f docker-compose.staging.yml ps
docker compose -f docker-compose.staging.yml logs -f backend
docker compose -f docker-compose.staging.yml down
```

- `down` conserva los datos. `down -v` borra los volúmenes y reinicia la base.
- Las credenciales del compose son locales y no son secretos de producción.

### Datos de prueba

La base local arranca vacía y el backend crea las tablas de la app. Para probar con
datos reales, restaura un dump verificado con `docker cp` y `pg_restore` (ver
`docs/BACKUPS.md`). Nunca uses la base de producción como staging.

## 2. Alternativa: Render + Vercel (opcional)

Solo si necesitas una URL pública. Render free tiene 750 h/mes y Supabase Free
solo permite 2 proyectos, así que no se usa por defecto.

- Render: Web Service con Docker, `backend/Dockerfile`, plan Free, `ENVIRONMENT=staging`, health `/health`.
- Vercel: Preview Deployment con `VITE_API_URL` apuntando a la API de staging.

## 3. Flujo recomendado

1. Rama `develop` → preview automático (si aplica).
2. Pruebas en staging local o preview.
3. Merge a `main` → producción.