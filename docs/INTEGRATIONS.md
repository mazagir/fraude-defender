# Integraciones y modelo ML (Fase 2.4–2.6)

Documentación operativa de las integraciones externas y del modelo propio.
Ningún secreto se versiona: las claves viven en Render, `.env` local o el
proveedor de despliegue.

## Integraciones (2.4)

Todas son opcionales. Sin clave, el proveedor queda en `not_configured` y el
análisis continúa con heurísticas locales y el catálogo LATAM.

| Proveedor | Variable | Uso |
| --- | --- | --- |
| Google Safe Browsing | `GSB_API_KEY` | `threatMatches:find` para URLs |
| VirusTotal | `VIRUSTOTAL_API_KEY` | Reporte de URL (`/api/v3/urls/{id}`) |
| URLScan.io | `URLSCAN_API_KEY` | Búsqueda de análisis previos |
| PhishTank | `PHISHTANK_API_KEY` | `checkurl` de phishing confirmado |
| APWG eCrime Exchange | `APWG_FEED_URL`, `APWG_API_KEY` | Feed JSON propio o convenido |

Variables de comportamiento:

- `INTEGRATIONS_ENABLED=true|false`
- `INTEGRATIONS_TIMEOUT_SECONDS=4`
- `INTEGRATIONS_CACHE_TTL_SECONDS=900`

### Endpoints

- `GET /api/v1/integrations`: estado público, sin claves.
- `POST /api/v1/integrations/enriquecer`: `{ "url": "https://..." }` consulta
  los cinco proveedores en paralelo, aplica caché y devuelve `verdict`
  (`malicious`, `unknown`, `unavailable`), `risk_score` y detalle por proveedor.
- `POST /api/v1/integrations/apwg/ingest`: ingesta autenticada (JWT o
  `X-API-KEY`) de indicadores para el colector APWG.

El endpoint público `/api/v1/reportes/analizar` incluye el bloque
`integraciones` para URLs. Solo sube el score si el veredicto agregado es
`malicious`; un fallo o una clave ausente nunca rompe el análisis.

### Formato del feed APWG

```json
{
  "indicators": [
    "https://fraude.example/pago",
    { "domain": "otro-fraude.example" }
  ]
}
```

También se aceptan listas planas o claves `entries`, `results`, `data` o
`items`. El feed se cachea en memoria y respeta el TTL configurado.

## Modelo ML (2.6)

Implementado en `backend/app/services/ml_model.py` como regresión logística en
Python puro (sin dependencias nuevas).

- Etiquetas: `verified = 1`, `rejected = 0` (feedback de moderación).
- Features: presencia de dominio/teléfono/cuenta, longitud de descripción, TLD
  sospechoso, suplantación de marca, patrones de fraude, riesgo heurístico,
  duplicado y volumen de reportes.
- Entrenamiento: partición holdout determinista (`id % 5`), pesos de clase para
  compensar desbalance y regularización L2.
- Métricas: exactitud, precisión, recall, falsos positivos, tasa de falsos
  positivos y tamaño del holdout.
- Sin etiquetas suficientes (`ML_MIN_LABELS`, por defecto 10 y ambas clases) el
  sistema usa `heuristic_fallback` y lo informa con transparencia.
- La caché se invalida sola (`ML_CACHE_TTL_SECONDS`, por defecto 60) para que
  cada moderación se refleje en el siguiente entrenamiento.

### Endpoints

- `GET /api/v1/ml/modelo`: estado, etiquetas, métricas y pesos por feature.
- `POST /api/v1/ml/modelo/entrenar`: re-entrenamiento forzado (admin).
- `POST /api/v1/ml/predecir`: `{ "tipo": "url", "contenido": "...", "risk_score": 75 }`.

El análisis público agrega `modelo_ml` con `probabilidad`, `nivel`, `entrenado`,
`metodo` y `modelo_version`. No reemplaza el score heurístico: lo complementa
con una señal aprendida y auditable.

## Catálogo de marcas (2.5)

`backend/app/services/known_brands.py` contiene marcas de 18 países de LATAM
(CO, MX, BR, AR, CL, PE, EC, PY, UY, VE, CR, PA, DO, GT, SV, HN, NI, BO) con
dominios oficiales y alias para detectar typosquatting.

- `GET /api/v1/marcas?country=CO&kind=banco&q=nequi`
- `GET /api/v1/marcas/estadisticas`

La verificación de dominio usa dominios y alias para detectar marcas incrustadas
y variantes por distancia de edición. El catálogo también alimenta la feature
`suplantacion_marca` del modelo ML.

## Pruebas

```powershell
cd backend
python -m pytest -q
```

Las pruebas de integraciones usan `httpx.MockTransport` (sin red ni claves
reales) y las del modelo usan SQLite en memoria. No se ejecutan llamadas
externas durante la suite.
