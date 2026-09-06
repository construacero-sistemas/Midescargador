/*
 * Prueba de frontend: banner de descarga automática de ZonaLeros.
 *
 * `mostrarEnlaces` y el render del banner viven en el <script> inline de
 * index.html. Esta prueba ejecuta el TROZO real del inline que gestiona el
 * panel de enlaces (de `let datosEnlacesActuales` hasta justo antes de la
 * instanciación de seleccion.js), con stubs mínimos declarados en el mismo
 * script evaluado para las dependencias externas ($, $$, t, refrescar,
 * escapeHtml, formatearPeso, subtituloEnlace), sobre un jsdom.
 *
 * Verifica:
 *   1) Con auto_encolados > 0, mostrarEnlaces pinta el banner de descarga
 *      automática y avisa a refrescar() para que la cola se actualice.
 *   2) Sin auto_encolados no hay banner.
 *
 * Ejecutar:  cd test_frontend && node zona_auto.test.js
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

// Trozo autocontenido del panel de enlaces: de la declaración de las
// variables del panel hasta justo antes de instanciar seleccion.js (que
// depende del botón #btn-enlaces y de verEnlaces, fuera de alcance aquí).
const INICIO = APP.indexOf("let datosEnlacesActuales");
const FIN = APP.indexOf("const Seleccion =");
assert.ok(INICIO > 0 && FIN > INICIO,
  "no se halló el trozo del panel de enlaces en index.html");
const PANEL = APP.slice(INICIO, FIN);

async function run() {
  const dom = new JSDOM(`<!DOCTYPE html><html><body>
    <div id="panel-enlaces"></div>
    <div id="url"></div>
  </body></html>`, { runScripts: "outside-only", url: "http://127.0.0.1:17890/" });
  const { window } = dom;
  const doc = window.document;

  let refrescadas = 0;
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
    function t(key, vars) {
      let s = String(key);
      if (vars) for (const k in vars) s = s.split("{" + k + "}").join(String(vars[k]));
      return s;
    }
    function formatearPeso(bytes) { return null; }
    function subtituloEnlace(e, url) { return (typeof url === "string") ? url : ""; }
    function refrescar() { window.__refrescadas = (window.__refrescadas || 0) + 1; }
  `;
  window.fetch = () => Promise.resolve({ ok: true, json: async () => ({}) });

  vm.runInContext(PRELUDE + "\n" + PANEL, dom.getInternalVMContext());

  assert.strictEqual(typeof window.mostrarEnlaces, "function",
    "mostrarEnlaces debe quedar definida tras evaluar el trozo");

  const panel = doc.querySelector("#panel-enlaces");

  // ---- caso 1: con auto_encolados ------------------------------------
  doc.querySelector("#url").value = "https://www.zona-leros.com/juegos-pc/el-juego";
  window.__refrescadas = 0;
  window.mostrarEnlaces({
    servidores: [{ servidor: "MediaFire", hoster: "MediaFire",
                   enlaces: [{ url: "https://mediafire.com/a" }] }],
    titulo: "El juego",
    auto_encolados: 5,
  });
  assert.ok(panel.innerHTML.includes("enlaces.auto_banner"),
    "con auto_encolados debe pintarse el banner de descarga automática");
  assert.ok(panel.innerHTML.includes("5"),
    "el banner debe mostrar la cantidad de archivos encolados");
  assert.ok(window.__refrescadas >= 1,
    "mostrarEnlaces debe avisar a refrescar() para actualizar la cola");

  // ---- caso 2: sin auto_encolados ------------------------------------
  window.__refrescadas = 0;
  window.mostrarEnlaces({
    servidores: [{ servidor: "MediaFire", hoster: "MediaFire",
                   enlaces: [{ url: "https://mediafire.com/a" }] }],
    titulo: "El juego",
  });
  assert.ok(!panel.innerHTML.includes("enlaces.auto_banner"),
    "sin auto_encolados no debe haber banner");
  assert.strictEqual(window.__refrescadas, 0,
    "sin auto_encolados no se refresca la cola por este motivo");

  console.log("ok  banner de descarga automática se pinta solo con auto_encolados (y refresca la cola)");
  process.exit(0);
}

run().catch(e => { console.error("FAIL", e && e.message); process.exit(1); });
