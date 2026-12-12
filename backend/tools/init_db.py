"""Inicializa el esquema de una base de datos nueva (desarrollo/staging).

En producción el esquema ya existe y se actualiza con migraciones Alembic
versionadas. Este script es para entornos nuevos donde el baseline 0001 es solo
un stamp: crea las tablas desde los modelos SQLAlchemy y luego marca la base como
"head" para que las migraciones posteriores no vuelvan a crearlas.

Uso:
    python tools/init_db.py

No se ejecuta en el arranque de la aplicación (el startup ya no hace DDL).
"""
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.core.config import settings  # noqa: E402
from app.core.database import Base, engine  # noqa: E402
from app.models import db as _models  # noqa: E402,F401 - registra las tablas


def _es_base_local() -> bool:
    """Solo permite SQLite o hosts locales del compose (nunca Supabase/Render)."""
    host = (engine.url.host or "").lower()
    return host in {"", "localhost", "127.0.0.1", "::1", "db"}


def main() -> int:
    if settings.ENVIRONMENT == "production":
        print(
            "Rechazado: init_db.py no debe ejecutarse en producción. "
            "Usa migraciones Alembic revisadas.",
            file=sys.stderr,
        )
        return 2

    if not _es_base_local():
        print(
            "Rechazado: la base configurada no es local "
            f"(host={engine.url.host!r}). Este script solo inicializa SQLite o el "
            "Postgres local de docker-compose. Para una base remota usa Alembic.",
            file=sys.stderr,
        )
        return 2

    Base.metadata.create_all(bind=engine)
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    command.stamp(cfg, "head")
    print(f"Esquema inicializado y marcado en head ({engine.url.render_as_string(hide_password=True)}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
