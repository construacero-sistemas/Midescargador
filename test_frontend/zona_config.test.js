/*
 * Prueba de frontend: tarjeta ZonaLeros de Configuración.
 *
 * Ejecuta el TROZO real del <script> inline de index.html que gestiona la
 * tarjeta (de "Config ZonaLeros (servidores)" hasta "Google Drive (Config)"),
 * con stubs mínimos, sobre un jsdom. Verifica:
 *
 *   1) La tarjeta pinta las casillas desde GET /api/zonaleros/hosters y las
 *      marca según zonaleros_servidores de /api/config.
 *   2) Marcar casillas guarda vía POST /api/config con la lista elegida
 *      (la prioridad es el orden canónico de la lista que pinta la tarjeta).
 *   3) actualizarZonaConfig refleja el switch de descarga automática y no
 *      re-enciende handlers ya cableados.
 *
 * Ejecutar:  cd test_frontend && node zona_config.test.js
 */
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { JSDOM } = require("jsdom");

const HTML = fs.readFileSync(
  path.join(__dirname, "..", "static", "index.html"), "utf8");
const SCRIPTS = [...HTML.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
const APP = SCRIPTS[SCRIPTS.length - 1];

const INICIO = APP.indexOf("let zonaHosters");
const FIN = APP.indexOf("$(\"#config-limite\").onchange");
assert.ok(INICIO > 0 && FIN > INICIO,
  "no se halló el trozo de Config ZonaLeros en index.html");
const TROZO = APP.slice(INICIO, FIN);

async function run() {
  const dom = new JSDOM(`<!DOCTYPE html><html><body>
    <div id="config-zona-servidores"></div>
    <input type="checkbox" id="config-zona-auto" />
    <span id="config-zona-estado"></span>
  </body></html>`, { runScripts: "outside-only", url: "http://127.0.0.1:17890/" });
  const { window } = dom;
  const doc = window.document;

  const posts = [];
  window.fetch = (url, opts) => {
    opts = opts || {};
    let body = null;
    try { body = opts.body ? JSON.parse(opts.body) : null; } catch (_) {}
    if ((opts.method || "GET") === "POST") posts.push({ url: String(url), body });
    if (/zonaleros\/hosters/.test(url)) {
      return Promise.resolve({ ok: true, json: async () => ({
        hosters: ["MediaFire", "Mega", "GoFile", "Rootz", "1Fichier", "MegaUp", "Fireload"],
        seleccionados: ["Mega"], auto: false }) });
    }
    return Promise.resolve({ ok: true, json: async () => ({}) });
  };

  const PRELUDE = `
    const $ = (s) => document.querySelector(s);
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
  `;
  vm.runInContext(PRELUDE + "\n" + TROZO, dom.getInternalVMContext());

  // el IIFE que pide /api/zonaleros/hosters es async: esperar a que pinte
  await new Promise(r => setTimeout(r, 30));

  // ---- 1) casillas pintadas desde el backend, marcadas según config ----
  const cont = doc.querySelector("#config-zona-servidores");
  const cbs = [...cont.querySelectorAll(".config-zona-host")];
  assert.strictEqual(cbs.length, 7, "deben pintarse los 7 servidores del backend");
  const marcadas = cbs.filter(c => c.checked).map(c => c.value);
  assert.deepStrictEqual(marcadas, ["Mega"],
    "solo Mega debe estar marcado según la configuración inicial");

  // ---- 2) cablear el switch como hace la app (cargarConfig) y marcar más --
  // actualizarZonaConfig es quien añade el listener 'change' al switch
  // (una sola vez, con guardia), replicando el arranque real.
  window.actualizarZonaConfig({ zonaleros_servidores: ["Mega"], zonaleros_auto: false });
  posts.length = 0;   // ese paso no debe POSTear (solo refleja estado)
  // el repintado anterior reemplazó los nodos: re-consultarlos
  const cbs2 = [...cont.querySelectorAll(".config-zona-host")];
  const porValor = Object.fromEntries(cbs2.map(c => [c.value, c]));
  porValor["MediaFire"].click();
  porValor["Rootz"].click();
  doc.querySelector("#config-zona-auto").click();
  // cada 'change' dispara un guardarZonaConfig async; esperar a que terminen
  await new Promise(r => setTimeout(r, 30));
  const postsConfig = posts.filter(p => p.url === "/api/config");
  assert.strictEqual(postsConfig.length, 3,
    "cada cambio (2 casillas + switch) debe POSTear a /api/config");
  const ultimo = postsConfig[postsConfig.length - 1];
  assert.deepStrictEqual(ultimo.body.zonaleros_servidores,
    ["MediaFire", "Mega", "Rootz"],
    "la lista guardada refleja las casillas marcadas en orden canónico (prioridad)");
  assert.strictEqual(ultimo.body.zonaleros_auto, true,
    "el switch de descarga automática debe viajar en el POST");

  // ---- 3) actualizarZonaConfig no duplica handlers ya cableados ---------
  window.actualizarZonaConfig({ zonaleros_servidores: ["Mega"], zonaleros_auto: false });
  assert.strictEqual(doc.querySelector("#config-zona-auto").checked, false,
    "actualizarZonaConfig refleja el switch guardado");
  window.actualizarZonaConfig({ zonaleros_servidores: ["Mega"], zonaleros_auto: true });
  assert.strictEqual(doc.querySelector("#config-zona-auto").checked, true,
    "actualizarZonaConfig refleja el switch encendido");
  const postsAntes = posts.length;
  window.actualizarZonaConfig({ zonaleros_servidores: ["Mega"], zonaleros_auto: false });
  await new Promise(r => setTimeout(r, 20));
  assert.strictEqual(posts.length, postsAntes,
    "actualizarZonaConfig solo refleja estado, no guarda por sí misma");

  console.log("ok  tarjeta ZonaLeros pinta, guarda y refleja la configuración");
  process.exit(0);
}

run().catch(e => { console.error("FAIL", e && e.message); process.exit(1); });
