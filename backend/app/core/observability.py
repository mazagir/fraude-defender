"""Inicialización opcional de Sentry.

Si `SENTRY_DSN` no está definido, no se hace nada y la app arranca igual.
No imprime el DSN ni datos sensibles.
"""

import logging
import os

logger = logging.getLogger("agielshield.sentry")


def init_sentry() -> bool:
    dsn = (os.getenv("SENTRY_DSN") or "").strip()
    if not dsn:
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.starlette import StarletteIntegration
    except Exception as exc:  # pragma: no cover - dependencia opcional
        logger.warning("Sentry no disponible: %s", exc)
        return False

    try:
        sample_rate = float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.0"))
    except ValueError:
        sample_rate = 0.0

    try:
        sentry_sdk.init(
            dsn=dsn,
            environment=os.getenv("ENVIRONMENT", "development"),
            traces_sample_rate=sample_rate,
            integrations=[StarletteIntegration(), FastApiIntegration()],
            send_default_pii=False,
        )
        logger.info("Sentry inicializado.")
        return True
    except Exception as exc:  # pragma: no cover - nunca debe tumbar la app
        logger.warning("No se pudo inicializar Sentry: %s", exc)
        return False
