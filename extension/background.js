// MiDescargador - service worker (fondo)
// Respaldo de descargas usando chrome.downloads cuando el servidor local no responde.
// También sirve de puente: el content script le delega las peticiones a localhost
// para esquivar Chrome Private Network Access (PNA) que bloquea fetch directo
// desde páginas públicas a 127.0.0.1.

importScripts("exclusiones.js", "token.js");

const SERVIDOR = "http://127.0.0.1:17890";
const ID_MENU = "midesc-descargar";
const ID_MENU_NAV = "midesc-descargar-nav";

// ---------- menú contextual (estilo IDM) ----------
// Dos entradas para que la elección MiDescargador/navegador esté siempre a
// un clic derecho: la de MiDescargador respeta exclusiones solo en la
// captura automática (el menú es intención explícita y siempre envía).
chrome.runtime.onInstalled.addListener(() => {
  // removeAll evita el error "duplicate id" al recargar la extensión
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: ID_MENU,
      title: "Descargar con MiDescargador",
      contexts: ["link", "video", "audio", "page", "selection"],
    });
    chrome.contextMenus.create({
      id: ID_MENU_NAV,
      title: "Descargar con el navegador",
      contexts: ["link", "video", "audio", "selection"],
    });
  });
});

chrome.contextMenus.onClicked.addListener((info) => {
  let url = info.linkUrl || info.srcUrl || "";
  if (!url && info.selectionText) {
    const t = (info.selectionText || "").trim();
    if (/^(https?:\/\/|magnet:\?)/i.test(t)) url = t;
  }
  if (!url && info.pageUrl && /^https?:\/\//i.test(info.pageUrl)) {
    url = info.pageUrl;
  }
  if (!url) return;
  if (info.menuItemId === ID_MENU_NAV) {
    descargarConNavegador(url);
    return;
  }
  encolarEnServidor(url, null, "menu");
});

// Descarga por el navegador (chrome.downloads), usada por el menú contextual
// y por el selector "¿Cómo descargar?" del modo Preguntar (content.js).
function descargarConNavegador(url) {
  if (/^blob:/i.test(url || "")) {
    notificar("No se pudo descargar", "los enlaces blob no se pueden reenviar", true);
    return;
  }
  try {
    chrome.downloads.download(
      { url, conflictAction: "uniquify", saveAs: false },
      (id) => {
        if (chrome.runtime.lastError) {
          notificar("No se pudo descargar", chrome.runtime.lastError.message, true);
        }
      }
    );
  } catch (e) {
    notificar("No se pudo descargar", String(e), true);
  }
}

function recortar(s, n) {
  s = String(s || "");
  return s.length > (n || 70) ? s.slice(0, (n || 70) - 1) + "…" : s;
}

function notificar(titulo, cuerpo, esError) {
  try {
    chrome.notifications.create({
      type: "basic",
      iconUrl: chrome.runtime.getURL("icon.png"),
      title: (esError ? "✕ " : "✓ ") + titulo,
      message: String(cuerpo || ""),
    });
  } catch (_e) {
    /* notificaciones opcionales */
  }
}

function encolarEnServidor(url, formato, origen) {
  return fetchDescargar(url, formato, 8, null)
    .then((r) => {
      if (r && r.ok) {
        notificar("Descarga agregada a MiDescargador", recortar(url));
      } else {
        notificar("No se pudo agregar", (r && r.error) || "servidor local no disponible", true);
      }
      return r;
    })
    .catch((e) => {
      notificar("No se pudo agregar", String(e), true);
      return { error: String(e) };
    });
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg || !msg.tipo) return false;

  // --- captura de enlaces desde el content script (Insert / clic en archivo) ---
  if (msg.tipo === "capturar" && msg.url) {
    encolarEnServidor(msg.url, msg.formato || null, msg.origen || "auto")
      .then(sendResponse)
      .catch((e) => sendResponse({ error: String(e) }));
    return true; // respuesta asíncrona
  }

  // --- descarga directa (respaldo del navegador) ---
  if (msg.tipo === "descargar" && msg.url) {
    const url = msg.url;
    if (/^blob:/.test(url)) {
      sendResponse({ ok: false, error: "blob no soportado aquí" });
      return false;
    }
    try {
      chrome.downloads.download(
        { url, conflictAction: "uniquify", saveAs: false },
        (id) => {
          if (chrome.runtime.lastError) {
            sendResponse({ ok: false, error: chrome.runtime.lastError.message });
          } else {
            sendResponse({ ok: true, id });
          }
        }
      );
      return true; // respuesta asíncrona
    } catch (e) {
      sendResponse({ ok: false, error: String(e) });
      return false;
    }
  }

  // --- consultar formatos (puente al servidor local) ---
  if (msg.tipo === "formatos" && msg.url) {
    fetchFormatos(msg.url).then(sendResponse).catch(e => {
      sendResponse({ error: e.message || String(e) });
    });
    return true; // respuesta asíncrona
  }

  // --- descargar con formato específico (puente al servidor local) ---
  if (msg.tipo === "descargar-formato" && msg.url) {
    fetchDescargar(msg.url, msg.formato, msg.segmentos, msg.carpeta)
      .then(sendResponse).catch(e => {
        sendResponse({ error: e.message || String(e) });
      });
    return true;
  }

  return false;
});

async function fetchFormatos(url) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 35000);
  try {
    const r = await mdmFetch(SERVIDOR + "/api/formatos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
      signal: ctrl.signal,
    });
    clearTimeout(timer);
    const d = await r.json().catch(() => ({}));
    if (!r.ok || d.error) return { error: d.error || ("Error del servidor (" + r.status + ")") };
    return { formatos: d.formatos || [] };
  } catch (err) {
    clearTimeout(timer);
    if (err.name === "AbortError") {
      return { error: "El servidor tardó demasiado en responder. Verifica que MiDescargador esté abierto." };
    }
    return { error: "No se pudo conectar al servidor local. Asegúrate de que MiDescargador esté ejecutándose." };
  }
}

async function fetchDescargar(url, formato, segmentos, carpeta) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 10000);
  try {
    const r = await mdmFetch(SERVIDOR + "/api/descargar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, formato, segmentos: segmentos || 8, carpeta }),
      signal: ctrl.signal,
    });
    clearTimeout(timer);
    const d = await r.json().catch(() => ({}));
    if (!r.ok) return { error: d.error || "El servidor rechazó la descarga" };
    return { ok: true, id: d.id };
  } catch (err) {
    clearTimeout(timer);
    return { error: "No se pudo conectar al servidor local." };
  }
}
