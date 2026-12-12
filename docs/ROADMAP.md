# AgielShield — Roadmap de producto

Este documento ordena el paso de **proyecto académico** a **aplicación oficial usable**.
Estado base: app desplegada (Vercel + Render free + Supabase), autenticación con JWT,
MFA, rate limiting, pruebas automatizadas y datos demo.

## Principios

1. **Primero confiar, después agregar funciones.** Sin legal, backups y monitoreo no se
   invita a usuarios reales.
2. **Render se mantiene en plan free.** El cold start se mitiga con keep-alive
   (`.github/workflows/keep-alive.yml`), no con un plan pago.
3. **Cada fase debe dejar algo verificable**: documento, prueba o métrica.

## Fase 0 — Base para operar (completada en este bloque)

- [x] Documentos legales: privacidad, términos y aviso de resultados orientativos.
- [x] Aceptación de términos en el registro.
- [x] Keep-alive de Render y Supabase (GitHub Action cada 10 min).
- [x] Monitoreo de errores opcional con Sentry (backend y frontend).
- [x] Migraciones con Alembic (baseline + stamp, sin borrar datos).
- [x] Guía de entorno staging.
- [x] Staging local con Docker (`docker-compose.staging.yml`).
- [x] Backups verificados y restauración probada (`scripts/backup.ps1`, `scripts/restore_test.ps1`).
- [x] `SECURITY.md`, Dependabot y headers de seguridad.
- [x] Este roadmap.

## Fase 1 — Producto usable (completada)

- [x] Onboarding de 3 pasos y modo "no técnico" (`frontend/src/components/onboarding/`).
- [x] PWA instalable (`frontend/public/manifest.webmanifest`, `frontend/public/sw.js`).
- [x] Bot de WhatsApp y Telegram ([BOTS.md](BOTS.md)).
- [x] Extensión de navegador Chrome MV3 ([EXTENSION.md](EXTENSION.md)).
- [x] Accesibilidad WCAG 2.2 AA ([A11Y.md](A11Y.md)).
- [x] Multi-idioma español/portugués (`frontend/src/i18n/`).
- [x] Reportes compartibles (`frontend/src/utils/shareReport.ts`).

## Fase 2 — Inteligencia propia (3–6 meses)

- [x] Feed de reportes verificados LATAM con moderación y reputación (cola `pending`, moderación admin, feed público solo `verified`, reputación por aportes).
- [x] Deduplicación y anti-spam de reportes comunitarios.
- [x] Integraciones: Google Safe Browsing, VirusTotal, URLScan, PhishTank, APWG (clientes tolerantes a fallos, caché, degradación sin claves y endpoints `/api/v1/integrations`).
- [x] Modelo ML propio con feedback loop y métricas de precisión/falsos positivos (`/api/v1/ml/modelo`, re-entrenamiento admin).
- [x] Catálogo de marcas LATAM ampliado y actualizado (18 países y endpoints `/api/v1/marcas`).

## Fase 2.7 — Endurecimiento para SaaS (completada)

- [x] Autorización por propiedad: borrar reportes requiere ser admin o dueño; auditoría de borrado y moderación.
- [x] Minimización de PII: feed autenticado solo muestra verificados/propios, enmascara teléfono/cuenta/descripción y oculta metadatos internos.
- [x] Integridad de riesgo: el nivel/puntaje lo calcula siempre el servidor; se ignora `risk_level` del cliente.
- [x] API Keys como principal de servicio con rol `service`; dejan de suplantar al primer usuario.
- [x] ML sin `risk_score` del cliente, etiquetas humanas (excluye backfill) y holdout estratificado.
- [x] Arranque sin DDL/backfill: el esquema se gestiona con Alembic; `tools/init_db.py` para bases nuevas.
- [x] Creación de usuarios admin por JSON con rol validado y política de contraseña (12+ caracteres, letras y números).
- [x] Gamificación no escribible por el cliente; reputación/insignias se derivan del servidor.
- [x] `/docs` y `/openapi.json` desactivados por defecto en producción; rate limit detrás de proxy configurable.
- [x] Límite de historial de escaneos y heurísticas con límites de palabra para reducir falsos positivos.
- [ ] Verificación de correo y CAPTCHA (siguiente iteración de abuso; hoy hay rate limiting y política de contraseñas).

## Fase 3 — Sostenibilidad y certificaciones (6–12 meses)

- [ ] Modelo de negocio definido (freemium B2C o B2B bancos/telcos).
- [ ] Métricas de producto y retención.
- [ ] Dominio y marca propios; publicación en tiendas.
- [ ] Pruebas E2E con Playwright y evaluación SUS con usuarios reales.
- [ ] Ruta OWASP ASVS, NIST CSF e ISO 27001.
- [ ] Pentest antes de apertura pública.

## Decisiones pendientes

- **Público objetivo:** B2C (ciudadanía/comunidad) vs. B2B (bancos/telcos). Cambia el
  orden de la Fase 1: B2C prioriza WhatsApp; B2B prioriza API/SLA.
- **Región de Render:** hoy `oregon`; evaluar una región más cercana a LATAM cuando el
  plan lo permita.
