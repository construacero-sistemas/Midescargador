/*
 * Runner de pruebas: ejecuta la suite de backend y/o la de frontend, y termina
 * con código != 0 si alguna falla. Lo lanza `npm test` desde la raíz.
 *
 *   - backend : python -m unittest discover -s tests
 *   - frontend: node test_frontend/seleccion.test.js (jsdom)
 *   - updater: node electron/update_logic.test.js (lógica determinista)
 *
 * Por defecto corre las DOS suites. Se puede ejecutar solo una con flags:
 *   node scripts/run_tests.js --backend            # solo backend
 *   node scripts/run_tests.js --frontend           # solo frontend
 *   node scripts/run_tests.js --solo backend       # igual que --backend
 *   node scripts/run_tests.js --solo frontend      # igual que --frontend
 *   node scripts/run_tests.js --solo-tipo backend  # alias de --solo
 *
 * Vía npm (los args van después de `--`):
 *   npm test -- --backend
 *   npm test -- --solo frontend
 *
 * Se usa spawn para que el funcionamiento sea idéntico en Windows (cmd),
 * Linux y CI (GitHub Actions), sin depender de la sintaxis de `&&` del shell.
 */
"use strict";
const { spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const RAIZ = path.resolve(__dirname, "..");

function ejecutar(nombre, comando, args, cwd) {
  console.log(`\n=== ${nombre} ===`);
  console.log(`$ ${comando} ${args.join(" ")}   (cwd: ${path.relative(RAIZ, cwd) || "."})`);
  const r = spawnSync(comando, args, { cwd, stdio: "inherit", shell: false });
  if (r.status !== 0) {
    console.error(`\n[ERROR] ${nombre} falló (código ${r.status}).`);
    return false;
  }
  return true;
}

function correr(suite) {
  if (suite === "updater") {
    return ejecutar(
      "updater (determinista)",
      process.execPath,
      ["update_logic.test.js"],
      path.join(RAIZ, "electron")
    );
  }
  if (suite === "backend") {
    return ejecutar(
      "backend (unittest)",
      "python",
      ["-m", "unittest", "discover", "-s", "tests", "-p", "test*.py", "-v"],
      RAIZ
    );
  }
  if (suite === "e2e") {
    return ejecutar(
      "e2e (smoke, local)",
      "python",
      [path.join("scripts", "e2e_smoke.py")],
      RAIZ
    );
  }
  if (suite === "lint") {
    return ejecutar(
      "lint (sintaxis js/py)",
      process.execPath,
      [path.join("scripts", "lint.js")],
      RAIZ
    );
  }
  const dirFront = path.join(RAIZ, "test_frontend");
  const archivos = fs.readdirSync(dirFront).filter((f) => f.endsWith(".test.js")).sort();
  let ok = true;
  for (const archivo of archivos) {
    if (!ejecutar(`frontend (${archivo})`, process.execPath, [archivo], dirFront)) {
      ok = false;
    }
  }
  return ok;
}

// ---------------------------------------------------------------------------
// Flags: qué suites correr
// ---------------------------------------------------------------------------
const args = process.argv.slice(2);
const VALOR_RE = /^--solo(?:-tipo)?$/;

let backend = true;
let frontend = true;
let updater = true;
let e2e = true;
let lint = true;

const flagsUnicos = args.filter((a) => a === "--backend" || a === "--frontend");
if (flagsUnicos.length) {
  backend = flagsUnicos.includes("--backend");
  frontend = flagsUnicos.includes("--frontend");
  updater = false;
  e2e = false;
  lint = false;
}

const idxSolo = args.findIndex((a) => VALOR_RE.test(a));
if (idxSolo !== -1) {
  const tipo = args[idxSolo + 1];
  backend = tipo === "backend";
  frontend = tipo === "frontend";
  updater = tipo === "updater";
  e2e = tipo === "e2e";
  lint = tipo === "lint";
  if (!backend && !frontend && !updater && !e2e && !lint) {
    console.error(`[ERROR] --solo <tipo> desconocido: ${tipo || "(falta valor)"} (usa 'backend', 'frontend', 'updater', 'e2e' o 'lint')`);
    process.exit(2);
  }
}

const wasOk = [];
if (lint) wasOk.push(correr("lint"));
if (backend) wasOk.push(correr("backend"));
if (frontend) wasOk.push(correr("frontend"));
if (updater) wasOk.push(correr("updater"));
if (e2e) wasOk.push(correr("e2e"));

if (wasOk.length === 0) {
  console.error("\n[ERROR] No se pidió correr ninguna suite (uso: --backend | --frontend | --solo backend|frontend).");
  process.exit(2);
}

const hayFallo = wasOk.some((ok) => !ok);
if (hayFallo) {
  console.error("\nFallaron una o más suites de pruebas.");
  process.exitCode = 1;
} else {
  console.log("\nTodas las suites de pruebas pasaron.");
}