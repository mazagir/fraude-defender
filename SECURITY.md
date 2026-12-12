# Seguridad de AgielShield

## Reportar una vulnerabilidad

No abras un issue público. Escribe al canal de seguridad de AgielShield, **mazagiradon@gmail.com**, con:

- Descripción del problema y pasos para reproducirlo.
- Impacto estimado.
- Versión o URL afectada.

Responderemos en un plazo de **72 horas hábiles**. No realizamos acciones legales contra
investigadores que actúen de buena fe y respeten la privacidad de terceros.

## Alcance

- API: https://agishield-api.onrender.com
- Frontend: https://frontend-mazagirs-projects.vercel.app

## Buenas prácticas del proyecto

- Secretos solo en variables de entorno; `.env` fuera de Git.
- Contraseñas con hash bcrypt; JWT con expiración; MFA disponible.
- Rate limiting y headers de seguridad (nosniff, DENY, HSTS en producción).
- Dependencias revisadas con Dependabot.

## Controles de la Fase 2.7

- Autorización por propiedad en borrado de reportes y auditoría de borrado/moderación.
- Minimización de PII: el feed autenticado solo muestra verificados o reportes propios;
  teléfonos, cuentas y secuencias numéricas en descripciones se enmascaran.
- El nivel y puntaje de riesgo los calcula el servidor; se ignora `risk_level` del cliente.
- API Keys actúan como principal de servicio (`service`) sin heredar usuarios ni privilegios.
- `/docs` y `/openapi.json` desactivados por defecto en producción (`DOCS_ENABLED`).
- Rate limit por IP real detrás de proxy (`TRUST_PROXY_HEADERS`, activo por defecto en producción).
- Contraseñas de al menos 12 caracteres con letras y números; creación de usuarios admin por JSON.
- El modelo ML no acepta `risk_score` del cliente y excluye etiquetas de backfill no humanas.
- El arranque no ejecuta DDL/backfill; el esquema se gestiona con Alembic.

## Versiones soportadas

La versión desplegada desde `main` es la única soportada.
