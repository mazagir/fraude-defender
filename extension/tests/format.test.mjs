import test from "node:test";
import assert from "node:assert/strict";
import { metaNivel, claveError, recortar, NIVELES } from "../lib/format.js";

test("metaNivel devuelve color y clave conocidos", () => {
  assert.equal(metaNivel("LOW").clave, "levelLow");
  assert.equal(metaNivel("critical").badge, "!!");
  assert.equal(metaNivel("desconocido").clave, "levelMedium");
  assert.equal(NIVELES.LOW.color, "#16a34a");
});

test("claveError mapea codigos y cae en server", () => {
  assert.equal(claveError({ code: "TIMEOUT" }), "timeout");
  assert.equal(claveError({ code: "RATE_LIMIT" }), "rateLimit");
  assert.equal(claveError({ code: "OTRO" }), "server");
  assert.equal(claveError(null), "server");
});

test("recortar limpia espacios y corta con elipsis", () => {
  assert.equal(recortar("  hola   mundo  "), "hola mundo");
  const corto = recortar("abcdefghij", 5);
  assert.equal(corto.length, 5);
  assert.ok(corto.endsWith("\u2026"));
});