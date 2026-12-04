# Extensión de navegador (Chrome MV3)

Extensión para analizar enlaces, correos y mensajes sospechosos sin salir de la página.

## Alcance v1

- Chrome y navegadores basados en Chromium (Edge, Brave) con Manifest V3.
- Popup para pegar texto, enlace o correo.
- Menú contextual: clic derecho sobre un enlace o sobre texto seleccionado.
- Resultado con puntaje, nivel y recomendaciones.
- Badge de color y notificación con el nivel de riesgo.
- Interfaz en español (es) y portugués de Brasil (pt_BR) vía `chrome.i18n`.

Fuera de alcance v1: escaneo automático de cada página, Firefox/Safari y envío de reportes comunitarios desde la extensión.

## Estructura

| Archivo | Función |
| --- | --- |
| `manifest.json` | Manifest V3, permisos mínimos y locales. |
| `background.js` | Service worker: menús contextuales, badge y notificaciones. |
| `popup.html/css/js` | Interfaz principal de análisis. |
| `options.html/js` | URL del servidor (producción o local). |
| `lib/api.js` | Cliente del endpoint público, timeout y errores. |
| `lib/format.js` | Niveles, colores y textos de error. |
| `_locales/es`, `_locales/pt_BR` | Traducciones. |
| `tests/` | Pruebas con `node --test`. |

## Instalación para pruebas

1. Abre `chrome://extensions`.
2. Activa "Modo de desarrollador".
3. Pulsa "Cargar descomprimida" y elige la carpeta `extension/`.
4. Fija la extensión en la barra.

Para probar contra el backend local: Opciones, escribe `http://localhost:8000` y guarda.

## Permisos

- `contextMenus`: menú de clic derecho.
- `notifications`: aviso con el resultado.
- `storage`: guardar solo la URL del servidor.
- `host_permissions`: únicamente `agishield-api.onrender.com` y `localhost:8000`.

No se pide `tabs`, `history`, `<all_urls>` ni acceso al contenido de las páginas.

## Privacidad

- No se guarda el texto analizado.
- No hay analytics ni telemetría propia.
- El contenido se envía al endpoint público `POST /api/v1/reportes/analizar`, que lo analiza y lo registra como escaneo anónimo (historial sin usuario).
- El resultado es orientativo; no reemplaza la verificación con el banco.

## Límites y errores

- Máximo 1500 caracteres por análisis.
- Límite del backend: 20 análisis por minuto por IP.
- Render gratuito puede tardar en despertar; la extensión espera hasta 60 s.
- 429: demasiados análisis; 5xx: error de servidor; sin red: error de conexión.

## Pruebas

```powershell
cd extension
npm test
```

16 pruebas con `node --test`: cliente API (éxito, validación, 429/500/400, red, timeout, respuesta inválida), formato de niveles/errores y consistencia del manifest y los locales.

Checklist manual:

1. Cargar la extensión sin empaquetar.
2. Pegar un enlace y analizar: aparecen score y nivel.
3. Clic derecho en un enlace, "Analizar enlace con AgielShield": badge y notificación.
4. Seleccionar texto y usar el menú contextual: mismo flujo.
5. Opciones: guardar `http://localhost:8000` y volver a producción.
6. Cambiar el idioma del navegador a portugués y verificar los textos.

## Publicación en Chrome Web Store

1. Cuenta de desarrollador (pago único de US$5, lo decide el propietario).
2. Empaquetar solo lo necesario (sin `tests/` ni `package.json`).
3. Ficha: nombre, descripción, capturas 1280x800 e icono 128x128.
4. Justificar permisos y declarar uso de datos: no recolecta datos personales; envía contenido al backend para análisis.
5. URL de política de privacidad: la página legal del sitio.
6. Revisión de Google (puede tardar días).

## Pendientes

- Empaquetado `.zip` y versionado automatizado.
- Escaneo de la página actual bajo demanda (requiere `scripting` y acción del usuario).
- Firefox (WebExtensions) y Safari.