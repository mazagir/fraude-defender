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

## Versiones soportadas

La versión desplegada desde `main` es la única soportada.
