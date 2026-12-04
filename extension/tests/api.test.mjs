import test from "node:test";
import assert from "node:assert/strict";
import { analizar, detectTipo, normalizar, AnalyzeError, DEFAULT_API_BASE } from "../lib/api.js";

const BASE = "https://api.test";
const RESULTADO = {
  score: 87,
  level: "high",
  explanation: "El dominio imita a un banco.",
  recommendations: ["No ingreses datos", "Verifica el dominio", "Reporta el enlace", "Cuarta"],
  indicators: ["typosquatting"],
};

function respuesta(data, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => data };
}

test("detectTipo clasifica url, correo y mensaje", () => {
  assert.equal(detectTipo("https://banco-falso.xyz/login"), "url");
  assert.equal(detectTipo("www.banco-falso.xyz"), "url");
  assert.equal(detectTipo("soporte@banco.com"), "correo");
  assert.equal(detectTipo("Ganaste un premio, haz clic"), "mensaje");
});

test("analizar envia el contenido y normaliza la respuesta", async () => {
  let visto;
  const resultado = await analizar("https://banco-falso.xyz", {
    apiBase: BASE + "/",
    fetchImpl: async (url, opciones) => {
      visto = { url, opciones };
      return respuesta(RESULTADO);
    },
  });
  assert.equal(visto.url, BASE + "/api/v1/reportes/analizar");
  assert.equal(visto.opciones.method, "POST");
  assert.deepEqual(JSON.parse(visto.opciones.body), { tipo: "url", contenido: "https://banco-falso.xyz" });
  assert.equal(resultado.level, "HIGH");
  assert.equal(resultado.score, 87);
  assert.equal(resultado.recommendations.length, 3);
});

test("texto vacio no llama a la red", async () => {
  let llamado = false;
  await assert.rejects(
    () => analizar("   ", { fetchImpl: async () => { llamado = true; } }),
    (err) => err instanceof AnalyzeError && err.code === "EMPTY",
  );
  assert.equal(llamado, false);
});

test("texto demasiado largo se rechaza", async () => {
  await assert.rejects(
    () => analizar("a".repeat(1501), { fetchImpl: async () => respuesta({}) }),
    (err) => err.code === "TOO_LONG",
  );
});

test("mapea 429, 500 y 400", async () => {
  const casos = [[429, "RATE_LIMIT"], [500, "SERVER"], [400, "INVALID"]];
  for (const [status, code] of casos) {
    await assert.rejects(
      () => analizar("hola", { fetchImpl: async () => respuesta({}, status) }),
      (err) => err.code === code,
    );
  }
});

test("mapea errores de red y timeout", async () => {
  await assert.rejects(
    () => analizar("hola", { fetchImpl: async () => { throw new TypeError("fetch failed"); } }),
    (err) => err.code === "NETWORK",
  );
  await assert.rejects(
    () => analizar("hola", { fetchImpl: async () => { const e = new Error("x"); e.name = "TimeoutError"; throw e; } }),
    (err) => err.code === "TIMEOUT",
  );
});

test("respuesta invalida se rechaza", async () => {
  await assert.rejects(
    () => analizar("hola", { fetchImpl: async () => respuesta({ level: "HIGH" }) }),
    (err) => err.code === "INVALID",
  );
  await assert.rejects(
    () => analizar("hola", { fetchImpl: async () => ({ ok: true, status: 200, json: async () => { throw new Error("json"); } }) }),
    (err) => err.code === "INVALID",
  );
});

test("normalizar acota score y corrige nivel desconocido", () => {
  const r = normalizar({ score: 150, level: "???", explanation: 123, recommendations: "no-lista" });
  assert.equal(r.score, 100);
  assert.equal(r.level, "MEDIUM");
  assert.equal(r.explanation, "123");
  assert.deepEqual(r.recommendations, []);
});

test("DEFAULT_API_BASE apunta a Render", () => {
  assert.equal(DEFAULT_API_BASE, "https://agishield-api.onrender.com");
});