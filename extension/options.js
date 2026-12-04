import { DEFAULT_API_BASE, getApiBase, normalizarBase } from "./lib/api.js";

const t = (clave) => chrome.i18n.getMessage(clave) || clave;
const campo = document.getElementById("apiBase");
const estado = document.getElementById("estado");

function localizar() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.title = t("appName") + " - " + t("optionsTitle");
}

async function guardar(valor) {
  const base = normalizarBase(valor);
  await chrome.storage.sync.set({ apiBase: base });
  campo.value = base;
  estado.textContent = t("saved");
  window.setTimeout(() => {
    estado.textContent = "";
  }, 2000);
}

document.getElementById("guardar").addEventListener("click", () => guardar(campo.value));
document.getElementById("restablecer").addEventListener("click", () => guardar(DEFAULT_API_BASE));

localizar();
getApiBase().then((base) => {
  campo.value = base;
});