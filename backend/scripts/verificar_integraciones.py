"""Verificador local de integraciones de threat intelligence (Fase 2.4).

Lee las claves desde ``backend/.env`` o desde las variables de entorno y
consulta cada proveedor configurado con una URL de prueba. Sirve para
comprobar que una clave real funciona antes de confiar en ella en Render.

Uso (desde la carpeta ``backend``)::

    python scripts/verificar_integraciones.py
    python scripts/verificar_integraciones.py --url https://sitio-sospechoso.xyz
    python scripts/verificar_integraciones.py --url https://ejemplo.com --timeout 8

El script NUNCA imprime valores de claves: solo indica si estan configuradas
y que respondio cada proveedor. No modifica datos ni envia reportes.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

# Permite ejecutar el script desde backend/ sin instalar el paquete.
RAIZ_BACKEND = Path(__file__).resolve().parents[1]
if str(RAIZ_BACKEND) not in sys.path:
    sys.path.insert(0, str(RAIZ_BACKEND))

# El objeto Settings exige JWT_SECRET_KEY al importarse. Este valor solo vive
# en el proceso de diagnostico y no se usa para autenticar nada.
os.environ.setdefault("JWT_SECRET_KEY", "diagnostico-local-sin-uso-real")

try:  # Mejor salida con acentos en consolas modernas de Windows.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # pragma: no cover - consolas antiguas
    pass

from app.core.config import settings  # noqa: E402
from app.services import integrations  # noqa: E402


async def _probar(url: str, timeout: float) -> int:
    estado = integrations.estado_integraciones()
    configurados = [p for p in estado["providers"] if p.get("configured")]

    print(f"URL de prueba: {url}")
    print(f"Timeout por proveedor: {timeout:.1f}s")
    print(f"Integraciones habilitadas: {settings.INTEGRATIONS_ENABLED}")
    print()
    print(f"{'PROVEEDOR':<26} {'ESTADO':<16} {'RESULTADO':<18} DETALLE")
    print("-" * 100)

    if not settings.INTEGRATIONS_ENABLED:
        print("Integraciones deshabilitadas por INTEGRATIONS_ENABLED=false.")
        return 0

    if not configurados:
        for proveedor in estado["providers"]:
            print(
                f"{proveedor['label']:<26} {'sin clave':<16} {'no consultado':<18} "
                f"define {proveedor['required_env']}"
            )
        print("-" * 100)
        print("No hay claves configuradas: todo el analisis funciona en modo degradado.")
        print("Anade las claves a backend/.env (nunca las subas al repositorio) y repite.")
        return 0

    agregado = await integrations.enriquecer_url(url, use_cache=False)
    fallos = 0
    for resultado in agregado["providers"]:
        nombre = resultado.get("label", resultado.get("provider", "?"))
        estado_proveedor = resultado.get("status", "?")
        if estado_proveedor == "error":
            fallos += 1
        veredicto = "malicioso" if resultado.get("malicious") is True else (
            "sin coincidencia" if resultado.get("malicious") is False else "indeterminado"
        )
        detalle = (resultado.get("summary") or "").strip()
        print(f"{nombre:<26} {estado_proveedor:<16} {veredicto:<18} {detalle}")

    print("-" * 100)
    print(
        "Agregado: "
        f"status={agregado['status']} verdict={agregado['verdict']} "
        f"risk={agregado['risk_score']} configurados={agregado['configured_count']}/{len(estado['providers'])}"
    )
    print(agregado["summary"])
    if fallos:
        print()
        print(f"{fallos} proveedor(es) configurado(s) fallaron. Revisa la clave, la cuota y la red.")
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Prueba las claves reales de integraciones.")
    parser.add_argument(
        "--url",
        default="https://example.com/",
        help="URL de prueba (por defecto https://example.com/).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=float(getattr(settings, "INTEGRATIONS_TIMEOUT_SECONDS", 4)),
        help="Timeout por proveedor en segundos.",
    )
    args = parser.parse_args()

    settings.INTEGRATIONS_TIMEOUT_SECONDS = args.timeout
    return asyncio.run(_probar(args.url, args.timeout))


if __name__ == "__main__":
    raise SystemExit(main())
