/*
 * Prueba de frontend: banner de episodios fallidos + botón Reintentar.
 *
 * Ejecuta el TROZO real del <script> inline de index.html que gestiona el
 * panel de enlaces (de `let datosEnlacesActuales` a `const Seleccion`),
 * con stubs mínimos ($, t, escapeHtml, ...) sobre un jsdom.
 *
 * Verifica:
 *   1) El banner con el botón Reintentar se pinta cuando hay fallidos.
 *   2) CASO "TODOS fallaron" (servidores: [] + episodios_fallidos): el
 *      banner y su botón TAMBIÉN se pintan (antes se perdían en el
 *      early-return de "sin servidores" y el usuario quedaba atascado).
 *   3) Sin fallidos no hay banner.
 *   4) reintentarFallidos: POSTea solo las URLs fallidas, fusiona los
 *      servidores nuevos con los ya listados y quita el banner al lograrlo.
 *   5) Si un episodio vuelve a fallar, el banner sigue con el botón.
 *   6) Guarda de reentrada: un segundo clic mientras reintenta NO lanza
 *      una segunda petición.
 *   7) Si el reintento falla (error del backend o de red), el panel se
 *      CONSERVA tal como estaba (no se borra) y se avisa con alert().
 *
 * Ejecutar:  cd test_frontend && node reintentar.test.js
 */
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { JSDOM } = require("jsdom");

const HTML = fs.readFileSync(
  path.join(__dirname, "..", "static", "index.html"), "utf8");

// El <script> inline de la app es el ÚLTIMO de index.html.
const SCRIPTS = [...HTML.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
assert.ok(SCRIPTS.length >= 2, "index.html debe tener sus <script> inline");
const APP = SCRIPTS[SCRIPTS.length - 1];

// Trozo autocontenido del panel de enlaces (mismo recorte que zona_auto).
const INICIO = APP.indexOf("let datosEnlacesActuales");
const FIN = APP.indexOf("const Seleccion");
assert.ok(INICIO > 0 && FIN > INICIO,
  "no se halló el trozo del panel de enlaces en index.html");
const PANEL = APP.slice(INICIO, FIN);
assert.ok(PANEL.includes("function reintentarFallidos"),
  "el trozo debe contener reintentarFallidos");

function srv(hoster, ep, url) {
  // grupo de un episodio, como lo entrega el extractor
  return { servidor: ep ? hoster + " · " + ep : hoster, hoster,
           episodio: ep || "", enlaces: [{ url }] };
}

async function run() {
  const dom = new JSDOM(`<!DOCTYPE html><html><body>
    <div id="panel-enlaces"></div>
    <div id="url"></div>
  </body></html>`, { runScripts: "outside-only", url: "http://127.0.0.1:17890/" });
  const { window } = dom;
  const doc = window.document;

  // prelude: dependencias externas del trozo, con lo mínimo que usa
  const PRELUDE = `
    const $ = (s) => document.querySelector(s);
    const $$ = (s) => [...document.querySelectorAll(s)];
    function escapeHtml(s) {
      if (!s) return "";
      return String(s).replace(/[&<>"']/g, c => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
      }[c]));
    }
    // con las plantillas reales que usa el panel (alert de errores incluido)
    const DICT = { "error.generico": "Error: {msg}" };
    function t(key, vars) {
      let s = DICT[key] || String(key);
      if (vars) for (const k in vars) s = s.split("{" + k + "}").join(String(vars[k]));
      return s;
    }
    function formatearPeso(bytes) { return null; }
    function subtituloEnlace(e, url) { return (typeof url === "string") ? url : ""; }
    function refrescar() { window.__refrescadas = (window.__refrescadas || 0) + 1; }
    window.__alerts = [];
    window.alert = (msg) => { window.__alerts.push(String(msg)); };
    // el sondeo del reintento espera 1500 ms entre consultas: instantáneo aquí
    window.setTimeout = (fn) => { fn(); };
  `;
  window.fetch = () => Promise.resolve({ ok: true, json: async () => ({}) });

  vm.runInContext(PRELUDE + "\n" + PANEL, dom.getInternalVMContext());

  assert.strictEqual(typeof window.mostrarEnlaces, "function");
  assert.strictEqual(typeof window.reintentarFallidos, "function",
    "reintentarFallidos debe ser global para el onclick del banner");

  const panel = doc.querySelector("#panel-enlaces");
  doc.querySelector("#url").value = "https://www.zona-leros.com/series/una-serie";

  // ---- 1) banner con algunos fallidos ---------------------------------
  const EP_CAIDO = "https://www.zona-leros.com/series/episode/serie-4-2";
  window.mostrarEnlaces({
    titulo: "Serie",
    servidores: [srv("Mega", "4x1", "https://mega.nz/f/m1")],
    episodios_fallidos: [{ label: "4x2", url: EP_CAIDO }],
  });
  let html = panel.innerHTML;
  assert.ok(html.includes("enlaces.episodios_fallidos"),
    "debe pintarse el aviso de episodios fallidos");
  assert.ok(html.includes("enlaces.reintentar_fallidos"),
    "el banner debe traer el botón Reintentar");
  assert.ok(html.includes("onclick=\"reintentarFallidos()\""),
    "el botón debe invocar reintentarFallidos()");
  assert.ok(html.includes("4x2"), "el banner debe listar el episodio caído");

  // ---- 2) TODOS fallaron: banner también (caso antes atascado) ---------
  const EP1 = "https://www.zona-leros.com/series/episode/serie-4-1";
  const EP2 = "https://www.zona-leros.com/series/episode/serie-4-2";
  window.mostrarEnlaces({
    titulo: "Serie",
    servidores: [],
    episodios_fallidos: [{ label: "4x1", url: EP1 }, { label: "4x2", url: EP2 }],
  });
  html = panel.innerHTML;
  assert.ok(html.includes("enlaces.sin.servidores"),
    "el estado vacío debe seguir avisando que no hay servidores");
  assert.ok(html.includes("enlaces.reintentar_fallidos"),
    "AUN cuando todos fallaron debe verse el botón Reintentar");
  assert.ok(html.includes("onclick=\"reintentarFallidos()\""),
    "el botón debe estar operativo en el caso todos-fallaron");

  // ---- 3) sin fallidos no hay banner -----------------------------------
  window.mostrarEnlaces({
    titulo: "El juego",
    servidores: [srv("MediaFire", "", "https://mediafire.com/f/a")],
  });
  html = panel.innerHTML;
  assert.ok(!html.includes("enlaces.reintentar_fallidos"),
    "sin fallidos no debe haber banner de reintento");

  // ---- utilidades de fetch controlable ---------------------------------
  const posts = [];
  function prepararFetch(responde) {
    // responde(metodo, url, cuerpo) -> objeto de respuesta
    window.fetch = async (url, opts) => {
      const metodo = (opts && opts.method) || "GET";
      let cuerpo = null;
      if (opts && opts.body) { cuerpo = JSON.parse(opts.body); }
      if (metodo === "POST") posts.push({ url, cuerpo });
      const data = await responde(metodo, String(url), cuerpo);
      return { ok: true, json: async () => data };
    };
  }

  // ---- 4) reintento OK: fusiona y quita el banner ----------------------
  window.mostrarEnlaces({
    titulo: "Serie",
    servidores: [srv("Mega", "4x1", "https://mega.nz/f/m1")],
    episodios_fallidos: [{ label: "4x2", url: EP2 }],
  });
  posts.length = 0;
  prepararFetch(async (metodo, url, cuerpo) => {
    if (metodo === "POST" && url.endsWith("/api/enlaces")) {
      return { tarea: "t1" };
    }
    if (url.includes("/api/enlaces/estado")) {
      return { estado: "listo", resultado: {
        titulo: "Serie",
        servidores: [srv("MediaFire", "4x2", "https://mediafire.com/f/f2")],
      } };
    }
    return {};
  });
  await window.reintentarFallidos();
  const post = posts[0] || {};
  assert.strictEqual(post.cuerpo && post.cuerpo.url, EP2,
    "el reintento debe POSTear la URL del episodio caído");
  assert.deepStrictEqual(post.cuerpo && post.cuerpo.seleccion &&
      post.cuerpo.seleccion.urls, [EP2],
    "el reintento debe mandar seleccion.urls con SOLO los caídos");
  html = panel.innerHTML;
  assert.ok(html.includes("https://mega.nz/f/m1"),
    "el resultado fusionado conserva los servidores ya listados");
  assert.ok(html.includes("https://mediafire.com/f/f2"),
    "el resultado fusionado añade los servidores del reintento");
  assert.ok(!html.includes("enlaces.reintentar_fallidos"),
    "recuperado el episodio, el banner desaparece");
  assert.ok(!html.includes("enlaces.sin.servidores"));

  // ---- 5) reintento con episodio que vuelve a fallar -------------------
  window.mostrarEnlaces({
    titulo: "Serie",
    servidores: [srv("Mega", "4x1", "https://mega.nz/f/m1")],
    episodios_fallidos: [{ label: "4x2", url: EP2 }],
  });
  posts.length = 0;
  prepararFetch(async (metodo, url) => {
    if (metodo === "POST" && url.endsWith("/api/enlaces")) return { tarea: "t2" };
    if (url.includes("/api/enlaces/estado")) {
      return { estado: "listo", resultado: {
        titulo: "Serie", servidores: [],
        episodios_fallidos: [{ label: "4x2", url: EP2 }] } };
    }
    return {};
  });
  await window.reintentarFallidos();
  html = panel.innerHTML;
  assert.ok(html.includes("https://mega.nz/f/m1"),
    "lo ya extraído sigue tras un reintento que volvió a fallar");
  assert.ok(html.includes("enlaces.reintentar_fallidos"),
    "el banner sigue con el botón para otra pasada");

  // ---- 6) guarda de reentrada ------------------------------------------
  window.mostrarEnlaces({
    titulo: "Serie",
    servidores: [srv("Mega", "4x1", "https://mega.nz/f/m1")],
    episodios_fallidos: [{ label: "4x2", url: EP2 }],
  });
  posts.length = 0;
  let soltarEstado;
  const puerta = new Promise(res => { soltarEstado = res; });
  prepararFetch(async (metodo, url) => {
    if (metodo === "POST" && url.endsWith("/api/enlaces")) return { tarea: "t3" };
    if (url.includes("/api/enlaces/estado")) {
      await puerta;   // el reintento queda "en vuelo" hasta que sueltemos
      return { estado: "listo", resultado: {
        titulo: "Serie",
        servidores: [srv("MediaFire", "4x2", "https://mediafire.com/f/f2")] } };
    }
    return {};
  });
  const vuelo = window.reintentarFallidos();
  await window.reintentarFallidos();   // segundo clic mientras vuela: no-op
  assert.strictEqual(posts.length, 1,
    "la guarda de reentrada evita un segundo POST solapado");
  soltarEstado();
  await vuelo;
  assert.strictEqual(posts.length, 1);
  assert.ok(panel.innerHTML.includes("https://mediafire.com/f/f2"),
    "el reintento en vuelo termina bien a pesar del clic extra");

  // ---- 7a) error del backend: el panel NO se borra ----------------------
  window.mostrarEnlaces({
    titulo: "Serie",
    servidores: [srv("Mega", "4x1", "https://mega.nz/f/m1")],
    episodios_fallidos: [{ label: "4x2", url: EP2 }],
  });
  posts.length = 0;
  window.__alerts.length = 0;
  prepararFetch(async (metodo, url) => {
    if (metodo === "POST" && url.endsWith("/api/enlaces")) {
      return { error: "Cloudflare no dejó pasar" };
    }
    return {};
  });
  await window.reintentarFallidos();
  html = panel.innerHTML;
  assert.ok(html.includes("https://mega.nz/f/m1"),
    "un error al lanzar el reintento NO borra lo ya extraído");
  assert.ok(html.includes("enlaces.reintentar_fallidos"),
    "el banner con el botón sigue tras el error");
  assert.ok(window.__alerts.some(a => a.includes("Cloudflare")),
    "el error se avisa con alert()");

  // ---- 7b) corte de red: el panel NO se borra ---------------------------
  window.mostrarEnlaces({
    titulo: "Serie",
    servidores: [srv("Mega", "4x1", "https://mega.nz/f/m1")],
    episodios_fallidos: [{ label: "4x2", url: EP2 }],
  });
  posts.length = 0;
  window.__alerts.length = 0;
  window.fetch = async () => { throw new Error("Failed to fetch"); };
  await window.reintentarFallidos();
  html = panel.innerHTML;
  assert.ok(html.includes("https://mega.nz/f/m1"),
    "un corte de red durante el reintento NO borra lo ya extraído");
  assert.ok(html.includes("enlaces.reintentar_fallidos"),
    "el banner sigue disponible para volver a intentar");
  assert.ok(window.__alerts.some(a => a.includes("Failed to fetch")),
    "el corte de red se avisa con alert()");

  // ---- sin fallidos, reintentarFallidos no hace nada --------------------
  window.mostrarEnlaces({
    titulo: "El juego",
    servidores: [srv("MediaFire", "", "https://mediafire.com/f/a")],
  });
  posts.length = 0;
  await window.reintentarFallidos();
  assert.strictEqual(posts.length, 0,
    "sin episodios caídos no se lanza ninguna petición");

  console.log("ok  banner de fallidos + botón Reintentar (render, todos-fallaron, fusión, reentrada, errores)");
  process.exit(0);
}

run().catch(e => { console.error("FAIL", e && e.message); process.exit(1); });
