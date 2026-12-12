import os
import sys

from dotenv import load_dotenv

load_dotenv()


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value or not value.strip():
        print(
            f"\n[FATAL] Required environment variable '{name}' is not configured.\n"
            f"        Set '{name}' in your .env file or hosting provider before starting AgielShield.\n",
            file=sys.stderr,
        )
        sys.exit(1)
    return value.strip()


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _env_bool(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).lower() in {"1", "true", "yes", "on"}


def _load_api_keys(environment: str) -> list[str]:
    configured_keys = os.getenv("ALLOWED_API_KEYS")
    if configured_keys and configured_keys.strip():
        return _split_csv(configured_keys)

    if environment == "production":
        print(
            "\n[FATAL] Required environment variable 'ALLOWED_API_KEYS' is not configured in production.\n"
            "        Define one or more B2B API keys separated by commas.\n",
            file=sys.stderr,
        )
        sys.exit(1)

    # Sin clave por defecto: una API key conocida en el código es una puerta
    # trasera para cualquier despliegue que olvide configurarla.
    return []


class Settings:
    PROJECT_NAME: str = "AgielShield Threat Intelligence Platform"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api/v1"

    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")

    # Render (y la mayoría de PaaS) terminan TLS en un proxy: la IP real llega en
    # X-Forwarded-For. Solo se confía en esa cabecera cuando el despliegue está
    # detrás de un proxy controlado; en local se usa la IP de la conexión.
    TRUST_PROXY_HEADERS: bool = _env_bool(
        "TRUST_PROXY_HEADERS", "true" if os.getenv("ENVIRONMENT", "development") == "production" else "false"
    )

    SECRET_KEY: str = _require_env("JWT_SECRET_KEY")
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./aegis_shield.db")
    DB_PROVIDER: str = os.getenv("DB_PROVIDER", "direct").lower()
    SUPABASE_DATABASE_URL: str | None = os.getenv("SUPABASE_DATABASE_URL")
    NEON_DATABASE_URL: str | None = os.getenv("NEON_DATABASE_URL")
    GEMINI_API_KEY: str | None = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

    # ── Integraciones de threat intelligence (Fase 2.4) ──────────────────
    # Todas son opcionales: sin clave el proveedor queda "not_configured" y
    # el análisis continúa con heurísticas locales (degradación segura).
    INTEGRATIONS_ENABLED: bool = _env_bool("INTEGRATIONS_ENABLED", "true")
    INTEGRATIONS_TIMEOUT_SECONDS: float = float(os.getenv("INTEGRATIONS_TIMEOUT_SECONDS", "4"))
    INTEGRATIONS_CACHE_TTL_SECONDS: int = int(os.getenv("INTEGRATIONS_CACHE_TTL_SECONDS", "900"))
    GSB_API_KEY: str | None = os.getenv("GSB_API_KEY") or None
    VIRUSTOTAL_API_KEY: str | None = os.getenv("VIRUSTOTAL_API_KEY") or None
    URLSCAN_API_KEY: str | None = os.getenv("URLSCAN_API_KEY") or None
    PHISHTANK_API_KEY: str | None = os.getenv("PHISHTANK_API_KEY") or None
    URLHAUS_AUTH_KEY: str | None = os.getenv("URLHAUS_AUTH_KEY") or None
    APWG_FEED_URL: str | None = os.getenv("APWG_FEED_URL") or None
    APWG_API_KEY: str | None = os.getenv("APWG_API_KEY") or None

    # ── Modelo ML propio (Fase 2.6) ──────────────────────────────────────
    ML_MIN_LABELS: int = int(os.getenv("ML_MIN_LABELS", "10"))
    ML_CACHE_TTL_SECONDS: int = int(os.getenv("ML_CACHE_TTL_SECONDS", "60"))

    # ── Límites operativos ───────────────────────────────────────────────
    MAX_SCAN_HISTORY_PER_USER: int = int(os.getenv("MAX_SCAN_HISTORY_PER_USER", "200"))

    # Swagger/OpenAPI se apaga por defecto en producción para no exponer el
    # contrato completo a Internet. Se puede reactivar con DOCS_ENABLED=true.
    DOCS_ENABLED: bool = _env_bool(
        "DOCS_ENABLED", "false" if ENVIRONMENT == "production" else "true"
    )

    API_KEYS: list[str] = _load_api_keys(ENVIRONMENT)

    WS_AUTH_REQUIRED: bool = _env_bool("WS_AUTH_REQUIRED", "true")

    BACKEND_CORS_ORIGINS: list[str] = _split_csv(
        os.getenv(
            "BACKEND_CORS_ORIGINS",
            "http://localhost:5173,http://localhost:5174,http://localhost:3000,https://fraude-defender-1176.vercel.app",
        )
    )
    CORS_ALLOW_ORIGIN_REGEX: str | None = os.getenv("CORS_ALLOW_ORIGIN_REGEX") or r"https://.*\.(vercel\.app|onrender\.com)"

    # Email configuration
    EMAILS_FROM: str = os.getenv("EMAILS_FROM", "no-reply@agishield.com")
    EMAIL_HOST: str = os.getenv("EMAIL_HOST", "smtp.gmail.com")
    EMAIL_PORT: int = int(os.getenv("EMAIL_PORT", "587"))
    EMAIL_USER: str = os.getenv("EMAIL_USER", "")
    EMAIL_PASSWORD: str = os.getenv("EMAIL_PASSWORD", "")

    # Email domains allowed for registration
    ALLOWED_EMAIL_DOMAINS: list[str] = os.getenv("ALLOWED_EMAIL_DOMAINS", "gmail.com,outlook.com,hotmail.com,yahoo.com").split(",")

    # SUPER_ADMIN credentials (password stored as bcrypt hash only)
    ADMIN_USER: str = os.getenv("ADMIN_USER", "admin")
    ADMIN_PASSWORD_HASH: str = os.getenv("ADMIN_PASSWORD_HASH", "")
    # Contraseña en claro solo para el sembrado inicial; nunca se versiona.
    ADMIN_PASSWORD_RAW: str = os.getenv("ADMIN_PASSWORD_RAW", "")


settings = Settings()
