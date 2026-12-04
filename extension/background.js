import { analizar, getApiBase } from "./lib/api.js";
import { metaNivel, claveError, recortar } from "./lib/format.js";

const MENU_ENLACE = "agielshield-enlace";
const MENU_TEXTO = "agielshield-texto";
const SITIO = "https://frontend-mazagirs-projects.vercel.app";

function t(clave) {
  return chrome.i18n.getMessage(clave) || clave;
}

function pintarBadge(texto, color) {
  chrome.action.setBadgeBackgroundColor({ color });
  chrome.action.setBadgeText({ text: texto });
}

function notificar(titulo, mensaje) {
  chrome.notifications.create({
    type: "basic",
    iconUrl: "icons/icon-128.png",
    title: titulo,
    message: recortar(mensaje, 180),
  });
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({ id: MENU_ENLACE, title: t("contextLink"), contexts: ["link"] });
    chrome.contextMenus.create({ id: MENU_TEXTO, title: t("contextSelection"), contexts: ["selection"] });
  });
});

chrome.contextMenus.onClicked.addListener(async (info) => {
  const texto = info.menuItemId === MENU_ENLACE ? info.linkUrl : info.selectionText;
  if (!texto || !String(texto).trim()) return;

  pintarBadge("...", "#64748b");
  try {
    const apiBase = await getApiBase();
    const resultado = await analizar(texto, { apiBase });
    const meta = metaNivel(resultado.level);
    pintarBadge(meta.badge, meta.color);
    notificar(t("notifTitle") + " - " + resultado.score + "% - " + t(meta.clave), resultado.explanation);
  } catch (error) {
    pintarBadge("?", "#dc2626");
    notificar(t("notifTitle"), t(claveError(error)));
  }
});

chrome.notifications.onClicked.addListener(() => {
  chrome.tabs.create({ url: SITIO });
});