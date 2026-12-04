import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const aqui = dirname(fileURLToPath(import.meta.url));
const raiz = join(aqui, "..");
const manifest = JSON.parse(readFileSync(join(raiz, "manifest.json"), "utf8"));

test("manifest es MV3 y usa i18n", () => {
  assert.equal(manifest.manifest_version, 3);
  assert.equal(manifest.default_locale, "es");
  assert.equal(manifest.name, "__MSG_appName__");
  assert.equal(manifest.description, "__MSG_appDesc__");
});

test("permisos minimos y hosts acotados", () => {
  assert.deepEqual([...manifest.permissions].sort(), ["contextMenus", "notifications", "storage"]);
  const hosts = manifest.host_permissions.join(" ");
  assert.match(hosts, /agishield-api\.onrender\.com/);
  assert.doesNotMatch(hosts, /<all_urls>/);
  assert.equal(manifest.content_scripts, undefined);
});

test("archivos referenciados existen", () => {
  const rutas = [
    manifest.background.service_worker,
    manifest.action.default_popup,
    manifest.options_ui.page,
    ...Object.values(manifest.icons),
    ...Object.values(manifest.action.default_icon),
  ];
  for (const ruta of rutas) {
    assert.ok(existsSync(join(raiz, ruta)), "falta " + ruta);
  }
});

test("locales es y pt_BR tienen las mismas claves", () => {
  const leer = (loc) => JSON.parse(readFileSync(join(raiz, "_locales", loc, "messages.json"), "utf8"));
  const es = leer("es");
  const pt = leer("pt_BR");
  assert.deepEqual(Object.keys(es).sort(), Object.keys(pt).sort());
  for (const clave of Object.keys(es)) {
    assert.ok(es[clave].message && es[clave].message.length > 0, "es." + clave);
    assert.ok(pt[clave].message && pt[clave].message.length > 0, "pt_BR." + clave);
  }
});