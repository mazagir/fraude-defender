export const NIVELES = {
  CRITICAL: { color: "#dc2626", clave: "levelCritical", badge: "!!" },
  HIGH: { color: "#ea580c", clave: "levelHigh", badge: "!" },
  MEDIUM: { color: "#d97706", clave: "levelMedium", badge: "?" },
  LOW: { color: "#16a34a", clave: "levelLow", badge: "OK" },
};

const ERRORES = {
  EMPTY: "empty",
  TOO_LONG: "tooLong",
  TIMEOUT: "timeout",
  NETWORK: "network",
  RATE_LIMIT: "rateLimit",
  SERVER: "server",
  INVALID: "invalid",
};

export function metaNivel(nivel) {
  return NIVELES[String(nivel || "").toUpperCase()] || NIVELES.MEDIUM;
}

export function claveError(error) {
  return ERRORES[error && error.code] || "server";
}

export function recortar(texto, maximo = 180) {
  const limpio = String(texto || "").replace(/\s+/g, " ").trim();
  return limpio.length > maximo ? limpio.slice(0, maximo - 1) + "\u2026" : limpio;
}