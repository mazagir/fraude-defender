# Integraciones y modelo ML (Fase 2.4–2.6)

Documentación operativa de las integraciones externas y del modelo propio.
Ningún secreto se versiona: las claves viven en Render, `.env` local o el
proveedor de despliegue.

## Integraciones (2.4)

Todas son opcionales. Sin clave, el proveedor queda en `not_configured` y el
análisis continúa con heurísticas locales y el catálogo LATAM.

**Solo APWG es de pago.** Las demás funcionan gratis para uso no comercial:
Google Safe Browsing, VirusTotal (con cuota), URLScan (plan comunitario),
PhishTank y URLhaus. Si no tienes membresía APWG, deja esas variables vacías y
el resto sigue operando.

| Proveedor | Variable | Uso |
| --- | --- | --- |
| Google Safe Browsing | `GSB_API_KEY` | `threatMatches:find` para URLs |
| VirusTotal | `VIRUSTOTAL_API_KEY` | Reporte de URL (`/api/v3/urls/{id}`) |
| URLScan.io | `URLSCAN_API_KEY` | Búsqueda de análisis previos |
| PhishTank | `PHISHTANK_API_KEY` | `checkurl` de phishing confirmado |
| URLhaus (abuse.ch) | `URLHAUS_AUTH_KEY` | Base de URLs de malware |
| APWG eCrime Exchange (opcional, de pago) | `APWG_FEED_URL`, `APWG_API_KEY` | Feed JSON por membresía |

Variables de comportamiento:

- `INTEGRATIONS_ENABLED=true|false`
- `INTEGRATIONS_TIMEOUT_SECONDS=4`
- `INTEGRATIONS_CACHE_TTL_SECONDS=900`

## Activación real de las claves

Ninguna clave se escribe en el repositorio. En local van en `backend/.env`; en
producción se cargan como variables de entorno en Render
(**Environment → Add Environment Variable**) y el servicio se reinicia solo.

### Paso a paso por proveedor

**Google Safe Browsing (`GSB_API_KEY`)** — gratis, solo uso no comercial

1. Entrar a `console.cloud.google.com` y crear o elegir un proyecto.
2. **APIs y servicios → Biblioteca → Safe Browsing API → Habilitar**.
3. **Credenciales → Crear credenciales → Clave de API**.
4. Restringir la clave a la Safe Browsing API (no restringir por IP: Render usa
   IPs salientes variables).
5. Copiar la clave en `GSB_API_KEY`.

Cuota por defecto de la API, sin costo. Para uso comercial hay que migrar a
Web Risk (producto de pago).

**VirusTotal (`VIRUSTOTAL_API_KEY`)** — gratis con límites

1. Registrarse en `virustotal.com` (Join us).
2. Abrir el menú de usuario → **API key**.
3. Copiar la clave en `VIRUSTOTAL_API_KEY`.

El API público permite **500 peticiones/día y 4/minuto** y no puede usarse en
productos comerciales. El código consulta `GET /api/v3/urls/{id}`: si la URL
nunca fue analizada, el proveedor responde “sin análisis” en lugar de error.

**URLScan.io (`URLSCAN_API_KEY`)** — plan comunitario gratis

1. Registrarse en `urlscan.io`.
2. Obtener la API key desde el perfil.
3. Copiar la clave en `URLSCAN_API_KEY`.

El código solo busca análisis existentes (Search API), no envía escaneos
nuevos. El uso comunitario es personal; el uso comercial o incrustado en un
producto requiere un plan de pago.

**PhishTank (`PHISHTANK_API_KEY`)** — gratis

1. Registrarse en `phishtank.org`.
2. **Developers → Manage Applications** y registrar una aplicación.
3. Copiar el `app_key` en `PHISHTANK_API_KEY`.

Se consulta `checkurl` con un User-Agent descriptivo (`agielshield/2.0`). Para
volumen alto, PhishTank recomienda descargar la base horaria en vez de consultar
URL por URL.

**URLhaus (`URLHAUS_AUTH_KEY`)** — gratis con Auth-Key

1. Entrar a `auth.abuse.ch` y crear una cuenta (el Auth-Key es gratuito).
2. Copiar el Auth-Key en `URLHAUS_AUTH_KEY`.

Consulta `POST https://urlhaus-api.abuse.ch/v1/url/` y detecta URLs de malware.
Es gratis para uso no comercial con principios de uso razonable. Sus términos
prohíben usar los datos para entrenar modelos de IA; en AgielShield solo se usan
para enriquecer el veredicto de una URL, nunca para entrenar el modelo ML.

**APWG eCrime Exchange (`APWG_FEED_URL`, `APWG_API_KEY`)** — opcional, de pago

- No existe una API pública abierta; el acceso al eCrime Exchange se obtiene
  por membresía de APWG. **Si no la tienes, omite este proveedor**: URLhaus y
  PhishTank cubren malware y phishing sin costo.
- Con acceso, apuntar `APWG_FEED_URL` al endpoint JSON acordado y
  `APWG_API_KEY` al token Bearer si aplica.
- Alternativa sin membresía: un colector propio envía indicadores a
  `POST /api/v1/integrations/apwg/ingest` con `X-API-KEY` (una de las claves de
  `ALLOWED_API_KEYS`) o un JWT de administrador. Los indicadores quedan en el
  feed en memoria del proceso.

### Estado de activación (2026-12-10)

| Proveedor | Local | Producción |
| --- | --- | --- |
| Google Safe Browsing | activo | activo |
| VirusTotal | activo | activo |
| URLScan.io | pendiente | pendiente |
| PhishTank | pendiente | pendiente |
| URLhaus | activo | activo |
| APWG (opcional, de pago) | sin configurar | sin configurar |

Producción quedó con `configured_count=3` y `degraded=false`. La clave de Safe
Browsing está restringida a esa API y la de VirusTotal usa el plan gratuito
(500 consultas/día, 4/minuto, solo uso no comercial). URLhaus usa la Auth-Key
gratuita de `auth.abuse.ch`.

URLScan.io queda pendiente porque la cuenta recién creada no puede generar API
keys hasta que deje de ser nueva (la propia web responde “tu cuenta es
demasiado nueva”). Reintentar la creación de la clave más adelante.

PhishTank queda pendiente porque el registro de nuevos usuarios está
deshabilitado temporalmente en su web (2026-12-10). Reintentar cuando lo
reactiven; el resto de integraciones no depende de PhishTank.

### Comprobar que las claves funcionan

Desde `backend`, con las claves ya cargadas en `.env`:

```powershell
python scripts/verificar_integraciones.py --url https://example.com
```

El script muestra cada proveedor como `ok`, `sin clave` o `error`, con un
resumen, y **nunca imprime el valor de las claves**. Sale con código `1` si
algún proveedor configurado falla.

En producción:

```powershell
$r = Invoke-RestMethod https://agishield-api.onrender.com/api/v1/integrations
"$($r.configured_count)/$($r.providers.Count) configuradas, degradado=$($r.degraded)"

$body = @{ url = "https://example.com" } | ConvertTo-Json
Invoke-RestMethod https://agishield-api.onrender.com/api/v1/integrations/enriquecer `
  -Method Post -ContentType "application/json" -Body $body
```

`configured_count` sube en cuanto Render termine el redeploy; el estado nunca
expone las claves, solo el nombre de la variable requerida.

### Buenas prácticas

- Usar claves distintas para local y producción, y rotarlas si se filtran.
- No pegar claves en issues, capturas, commits ni mensajes de chat.
- Mantener `INTEGRATIONS_CACHE_TTL_SECONDS` alto (900 s) para respetar cuotas.
- El plan free de Render se suspende por inactividad: la primera consulta tras
  un cold start puede tardar; el timeout de 4 s evita bloquear el análisis.
- Si un proveedor falla, el veredicto agregado pasa a `unknown` y el análisis
  local sigue respondiendo; nunca se cae el endpoint.

### Endpoints

- `GET /api/v1/integrations`: estado público, sin claves.
- `POST /api/v1/integrations/enriquecer`: `{ "url": "https://..." }` consulta
  los seis proveedores en paralelo, aplica caché y devuelve `verdict`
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
