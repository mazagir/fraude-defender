import { analizar, getApiBase } from "./lib/api.js";
import { metaNivel, claveError } from "./lib/format.js";

const t = (clave) => chrome.i18n.getMessage(clave) || clave;

const entrada = document.getElementById("entrada");
const boton = document.getElementById("analizar");
const estado = document.getElementById("estado");
const resultado = document.getElementById("resultado");
const scoreEl = document.getElementById("score");
const nivelEl = document.getElementById("nivel");
const explicacionEl = document.getElementById("explicacion");
const recomendacionesEl = document.getElementById("recomendaciones");
const tituloRecs = document.getElementById("titulo-recs");

function localizar() {
  const idioma = chrome.i18n.getUILanguage().toLowerCase();
  document.documentElement.lang = idioma.startsWith("pt") ? "pt-BR" : "es";
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  });
  document.title = t("appName") + " - " + t("popupTitle");
}

function mostrarResultado(datos) {
  const meta = metaNivel(datos.level);
  scoreEl.textContent = datos.score + "%";
  nivelEl.textContent = t(meta.clave);
  nivelEl.style.color = meta.color;
  resultado.style.borderColor = meta.color;
  explicacionEl.textContent = datos.explanation;
  recomendacionesEl.replaceChildren(
    ...datos.recommendations.map((texto) => {
      const li = document.createElement("li");
      li.textContent = texto;
      return li;
    }),
  );
  tituloRecs.hidden = datos.recommendations.length === 0;
  resultado.hidden = false;
}

async function ejecutar() {
  estado.style.color = "";
  estado.textContent = t("analyzing");
  boton.disabled = true;
  try {
    const apiBase = await getApiBase();
    const datos = await analizar(entrada.value, { apiBase });
    estado.textContent = "";
    mostrarResultado(datos);
  } catch (error) {
    resultado.hidden = true;
    estado.style.color = "#f87171";
    estado.textContent = t(claveError(error));
  } finally {
    boton.disabled = false;
  }
}

boton.addEventListener("click", ejecutar);
entrada.addEventListener("keydown", (evento) => {
  if (evento.key === "Enter" && (evento.ctrlKey || evento.metaKey)) {
    evento.preventDefault();
    ejecutar();
  }
});
document.getElementById("opciones").addEventListener("click", () => chrome.runtime.openOptionsPage());

localizar();
entrada.focus();