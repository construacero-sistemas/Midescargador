/*
 * Prueba de frontend: preselección de servidores en el panel de series
 * según la configuración de ZonaLeros.
 *
 * Importa la lógica real de static/seleccion.js y ejecuta el render real
 * (renderAnalisisEnlaces) sobre un jsdom, inyectando en ctx el getter
 * servidoresPreconfig (igual que index.html inyecta () => zonaSeleccionActual).
 *
 * Verifica:
 *   1) Los servidores configurados salen PRE-marcados al pintar el panel
 *      (comparación sin mayúsculas/minúsculas).
 *   2) Los no configurados salen sin marcar.
 *   3) El aviso del panel cambia a "Preseleccionados según tu configuración".
 *   4) Con la configuración VACÍA ninguna casilla sale marcada ("sin marcar
 *      = todos"), comportamiento de siempre.
 *   5) Sin ctx.servidoresPreconfig ( contexts antiguos) el panel funciona
 *      igual que antes: nada pre-marcado.
 *   6) El getter se consulta EN CADA render: cambiar la configuración y
 *      volver a analizar una serie refleja la config nueva.
 *   7) Interacción intacta: desmarcar una pre-marcada y resolver envía
 *      solo las que quedaron marcadas (la preselección no anula al usuario).
 *
 * Ejecutar:  cd test_frontend && node preseleccion.test.js
 */
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const { JSDOM } = require("jsdom");
const { crearSeleccion } = require("../static/seleccion.js");

// Serie de ejemplo: servidores detectados por el catálogo/escaneo
const SERIE = {
  tipo: "serie",
  titulo: "Serie de prueba",
  total_episodios: 2,
  servidores_posibles: ["MediaFire", "Mega", "Rootz", "MegaUp"],
  temporadas: [{
    id: "1", nombre: "Temporada 1",
    episodios: [
      { label: "1x1", url: "https://zona-leros.com/series/episode/uno" },
      { label: "1x2", url: "https://zona-leros.com/series/episode/dos" },
    ],
  }],
};

function crearAmbiente(servidoresPreconfig) {
  const dom = new JSDOM(
    `<div id="panel-analisis-enlaces"></div>
     <div id="panel-enlaces"></div>
     <input id="url" value="https://www.zona-leros.com/series/una-serie">`,
    { runScripts: "outside-only", url: "http://127.0.0.1:17890/" });
  const { window } = dom;
  const doc = window.document;
  const fetchCalls = [];
  const ctx = {
    $: (sel) => doc.querySelector(sel),
    document: doc,
    escapeHtml: (s) => String(s == null ? "" : s),
    t: (key) => key,
    alert: () => {},
    verEnlaces: () => {},
    mostrarEnlaces: () => {},
    fetch: (url, opts) => {
      opts = opts || {};
      let body = null;
      try { body = opts.body ? JSON.parse(opts.body) : null; } catch (_) {}
      fetchCalls.push({ url, method: opts.method || "GET", body });
      return Promise.resolve({ ok: true, json: async () => ({}) });
    },
  };
  if (servidoresPreconfig !== undefined) {
    ctx.servidoresPreconfig = servidoresPreconfig;
  }
  const s = crearSeleccion(ctx);
  return { window, doc, fetchCalls, s };
}

function casillas(doc) {
  return [...doc.querySelectorAll(".analisis-servidor")]
    .map(cb => ({ value: cb.value, checked: cb.checked }));
}

function probar() {
  // ---- 1+2) pre-marcados según la config, el resto sin marcar -----------
  {
    const { doc, s } = crearAmbiente(() => ["Mega", "Rootz"]);
    s.renderAnalisisEnlaces(SERIE);
    const cs = casillas(doc);
    assert.deepStrictEqual(cs.map(c => c.value), SERIE.servidores_posibles,
      "el panel pinta todas las casillas de los servidores detectados");
    const marcadas = cs.filter(c => c.checked).map(c => c.value);
    assert.deepStrictEqual(marcadas.sort(), ["Mega", "Rootz"],
      "solo los servidores de la config salen pre-marcados");
  }
  console.log("ok  los servidores configurados salen pre-marcados");

  // ---- 3) aviso de preselección -----------------------------------------
  {
    const { doc, s } = crearAmbiente(() => ["mediafire"]);
    s.renderAnalisisEnlaces(SERIE);
    const cuerpo = doc.querySelector("#panel-analisis-enlaces").innerHTML;
    assert.ok(/Preseleccionados seg\u00fan tu configuraci\u00f3n/.test(cuerpo),
      "con preselección el aviso lo menciona");
    const cs = casillas(doc);
    assert.deepStrictEqual(cs.filter(c => c.checked).map(c => c.value),
      ["MediaFire"],
      "la comparación con la config es sin mayúsculas (\"mediafire\" marca MediaFire)");
  }
  console.log("ok  comparación case-insensitive y aviso de preselección");

  // ---- 4) config vacía: nada marcado ("sin marcar = todos") --------------
  {
    const { doc, s } = crearAmbiente(() => []);
    s.renderAnalisisEnlaces(SERIE);
    const cs = casillas(doc);
    assert.ok(cs.length > 0 && cs.every(c => !c.checked),
      "config vacía: ninguna casilla pre-marcada (equivale a todos)");
    const cuerpo = doc.querySelector("#panel-analisis-enlaces").innerHTML;
    assert.ok(!/Preseleccionados/.test(cuerpo),
      "sin preselección no se muestra el aviso de preselección");
  }
  console.log("ok  config vacía mantiene el comportamiento de siempre");

  // ---- 5) sin getter inyectado: funciona como antes -----------------------
  {
    const { doc, s } = crearAmbiente(undefined);
    s.renderAnalisisEnlaces(SERIE);
    const cs = casillas(doc);
    assert.ok(cs.length > 0 && cs.every(c => !c.checked),
      "sin ctx.servidoresPreconfig el panel no se pre-marca (retrocompatible)");
  }
  console.log("ok  sin getter inyectado es retrocompatible");

  // ---- 6) el getter se consulta en cada render ---------------------------
  {
    let configActual = ["Mega"];
    const { doc, s } = crearAmbiente(() => configActual);
    s.renderAnalisisEnlaces(SERIE);
    assert.deepStrictEqual(
      casillas(doc).filter(c => c.checked).map(c => c.value), ["Mega"]);
    // el usuario cambia la configuración y vuelve a analizar la serie
    configActual = ["MediaFire", "MegaUp"];
    s.renderAnalisisEnlaces(SERIE);
    assert.deepStrictEqual(
      casillas(doc).filter(c => c.checked).map(c => c.value).sort(),
      ["MediaFire", "MegaUp"],
      "cada render refleja la configuración vigente, no una copia vieja");
  }
  console.log("ok  cada render consulta la configuración vigente");

  // ---- 7) interacción: desmarcar una pre-marcada se respeta --------------
  {
    const { doc, s, fetchCalls } = crearAmbiente(() => ["Mega", "Rootz"]);
    s.renderAnalisisEnlaces(SERIE);
    // desmarcar Rootz (había venido pre-marcada)
    const cbRootz = [...doc.querySelectorAll(".analisis-servidor")]
      .find(cb => cb.value === "Rootz");
    cbRootz.checked = false;
    // resolver la selección
    s.resolverSeleccionAnalisis();
    const post = fetchCalls.find(c => c.url === "/api/enlaces");
    assert.ok(post, "resolver debe POSTear a /api/enlaces");
    assert.deepStrictEqual(post.body.seleccion.servidores.sort(), ["Mega"],
      "la preselección no anula al usuario: se envía lo que quedó marcado");
    assert.strictEqual(post.body.seleccion.urls.length, 2,
      "los episodios siguen yendo completos");
  }
  console.log("ok  la interacción del usuario manda sobre la preselección");

  console.log("ok  preselección de servidores de ZonaLeros en el panel de series");
  process.exit(0);
}

probar();
