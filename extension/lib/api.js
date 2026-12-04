export const DEFAULT_API_BASE = "https://agishield-api.onrender.com";
export const MAX_LENGTH = 1500;
const TIMEOUT_MS = 60000;

export class AnalyzeError extends Error {
  constructor(code, status = null) {
    super(code);
    this.name = "AnalyzeError";
    this.code = code;
    this.status = status;
  }
}

export function normalizarBase(valor) {
  const texto = String(valor || "").trim();
  if (!/^https?:\/\//i.test(texto)) return DEFAULT_API_BASE;
  return texto.replace(/\/+$/, "");
}

export async function getApiBase() {
  try {
    const store = await chrome.storage.sync.get({ apiBase: DEFAULT_API_BASE });
    return normalizarBase(store.apiBase);
  } catch {
    return DEFAULT_API_BASE;
  }
}

export function detectTipo(texto) {
  const limpio = String(texto || "").trim();
  if (/^(https?:\/\/|www\.)\S+$/i.test(limpio)) return "url";
  if (/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(limpio)) return "correo";
  return "mensaje";
}

export function normalizar(datos) {
  const nivel = String((datos && datos.level) || "").toUpperCase();
  const niveles = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
  const score = Math.max(0, Math.min(100, Math.round(Number(datos && datos.score) || 0)));
  return {
    score,
    level: niveles.includes(nivel) ? nivel : "MEDIUM",
    explanation: String((datos && datos.explanation) || ""),
    recommendations: Array.isArray(datos && datos.recommendations) ? datos.recommendations.map(String).slice(0, 3) : [],
    indicators: Array.isArray(datos && datos.indicators) ? datos.indicators.map(String).slice(0, 5) : [],
    posible_fraude: Boolean(datos && datos.posible_fraude),
  };
}

export async function analizar(texto, opciones = {}) {
  const contenido = String(texto == null ? "" : texto).trim();
  if (!contenido) throw new AnalyzeError("EMPTY");
  if (contenido.length > MAX_LENGTH) throw new AnalyzeError("TOO_LONG");

  const apiBase = normalizarBase(opciones.apiBase);
  const fetchImpl = opciones.fetchImpl || fetch;
  const timeoutMs = opciones.timeoutMs || TIMEOUT_MS;

  let respuesta;
  try {
    respuesta = await fetchImpl(apiBase + "/api/v1/reportes/analizar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tipo: detectTipo(contenido), contenido }),
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (error) {
    const nombre = error && error.name;
    if (nombre === "TimeoutError" || nombre === "AbortError") throw new AnalyzeError("TIMEOUT");
    throw new AnalyzeError("NETWORK");
  }

  if (respuesta.status === 429) throw new AnalyzeError("RATE_LIMIT", 429);
  if (!respuesta.ok) throw new AnalyzeError(respuesta.status >= 500 ? "SERVER" : "INVALID", respuesta.status);

  let datos;
  try {
    datos = await respuesta.json();
  } catch {
    throw new AnalyzeError("INVALID", respuesta.status);
  }
  if (!datos || typeof datos.score !== "number" || typeof datos.level !== "string") {
    throw new AnalyzeError("INVALID", respuesta.status);
  }
  return normalizar(datos);
}