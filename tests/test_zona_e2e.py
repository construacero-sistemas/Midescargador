# -*- coding: utf-8 -*-
"""Pruebas deterministas de extremo a extremo del flujo ZonaLeros
configurado (servidores preferidos + descarga automática).

A diferencia de test_zona_config.py (unidades puras), aquí se prueba el
FLUJO COMPLETO de servidor.py con los límites de red/Chrome mockeados:

- POST /api/enlaces/escaneo → panel de series con SOLO los servidores
  configurados.
- POST /api/enlaces (juego/película) → extrae con el filtro configurado,
  encola el mejor servidor y responde auto_encolados.
- POST /api/enlaces con seleccion {urls, servidores} → extrae cada
  episodio con el filtro, encola el mejor por episodio.
- Series: la descarga automática NO encola antes de elegir (solo el
  escaneo); POST /api/enlaces/escaneo/cancelar cancela un escaneo vivo.

Cada prueba levanta el Manejador real en un puerto efímero (como
test_api.py), reemplaza los límites con Chrome/Red por dobles síncronos y
los restaura en finally. Sin sockets externos, sin Chrome, sin esperas
arbitrarias: el sondeo espera el estado "listo" de la tarea.

Ejecutar:  python -m unittest tests.test_zona_e2e -v
"""
import http.client
import json
import os
import sys
import threading
import time
import unittest
import urllib.parse
from http.server import ThreadingHTTPServer

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _RAIZ)

import servidor


ZONA = "https://www.zona-leros.com"
SERIE = ZONA + "/series/una-serie"
JUEGO = ZONA + "/juegos-pc/un-juego"

SERVIDORES = ["MediaFire", "Mega", "Rootz"]   # configuración de la prueba


def _url_episodio(n):
    return "%s/series/episode/serie-4-%d" % (ZONA, n)


class _BaseApi(unittest.TestCase):
    """API real en un puerto efímero + restoradores de límites mockeados."""

    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        cls.puerto = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        # el POST /api/config persiste a config.json: redirigir a temporal
        cls._cfg = servidor.CONFIG_RUTA
        import tempfile
        with tempfile.NamedTemporaryFile(
                mode="w", suffix=".json", delete=False,
                encoding="utf-8") as f:
            f.write("{}")
            cls.tmp_cfg = f.name
        servidor.CONFIG_RUTA = cls.tmp_cfg

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        servidor.CONFIG_RUTA = cls._cfg
        try:
            os.unlink(cls.tmp_cfg)
        except OSError:
            pass

    def setUp(self):
        self._restaurar = []
        self._estado = (servidor.ZONA_SERVIDORES, servidor.ZONA_AUTO)

    def tearDown(self):
        for obj, attr, val in self._restaurar:
            setattr(obj, attr, val)
        servidor.ZONA_SERVIDORES, servidor.ZONA_AUTO = self._estado
        servidor._ENLACES_TAREAS.clear()
        servidor._ENLACES_CACHE.clear()
        # limpiar cualquier descarga encolada por las pruebas
        try:
            for tid in list(servidor.GESTOR.trabajos.keys()):
                servidor.GESTOR.borrar(tid)
        except Exception:
            pass

    def _parchar(self, obj, attr, valor):
        self._restaurar.append((obj, attr, getattr(obj, attr)))
        setattr(obj, attr, valor)

    # ---- clientes HTTP --------------------------------------------------
    def _get(self, ruta):
        c = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=5)
        try:
            c.request("GET", ruta,
                      headers={"X-MiDescargador-Token": servidor.TOKEN_API})
            r = c.getresponse()
            return r.status, json.loads(r.read().decode("utf-8"))
        finally:
            c.close()

    def _post(self, ruta, cuerpo):
        c = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=5)
        try:
            c.request("POST", ruta, json.dumps(cuerpo), {
                "Content-Type": "application/json",
                "X-MiDescargador-Token": servidor.TOKEN_API})
            r = c.getresponse()
            return r.status, json.loads(r.read().decode("utf-8"))
        finally:
            c.close()

    # ---- utilidades deterministas ---------------------------------------
    def _esperar_tarea(self, tid, timeout=5.0):
        """Espera (sin sleep fijo largo) a que la tarea esté 'listo'."""
        fin = time.time() + timeout
        while time.time() < fin:
            t = servidor._ENLACES_TAREAS.get(tid)
            if t and t["estado"] == "listo":
                return t["resultado"]
            time.sleep(0.02)
        self.fail("la tarea %s no terminó en %.1fs" % (tid, timeout))

    def _configurar(self, servidores=None, auto=False):
        servidor.ZONA_SERVIDORES = list(servidores or [])
        servidor.ZONA_AUTO = auto

    def _capturar_enlaces(self, resultado_por_url):
        """Parchea _pagina_enlaces/_es_url_archivo/_enlaces_extraer con un
        doble determinista que registra las llamadas (url, filtro)."""
        llamadas = []

        def fake_extraer(url, on_progreso=None, hosters_permitidos=None,
                         episodios_permitidos=None, guardar_cache=True):
            llamadas.append({"url": url, "hosters": hosters_permitidos,
                             "eps": episodios_permitidos})
            r = resultado_por_url[url]
            # MISMO contrato de caché que el extractor real: la extracción
            # completa (sin filtro) queda en _ENLACES_CACHE para que la
            # siguiente petición salga por la vía rápida
            if (guardar_cache and isinstance(r, dict)
                    and not r.get("error") and not r.get("incompleto")
                    and any(s.get("enlaces") for s in r.get("servidores", []))):
                with servidor._ENLACES_LOCK:
                    servidor._ENLACES_CACHE[url] = (time.time(), r)
            return r

        self._parchar(servidor, "_pagina_enlaces",
                      lambda u: servidor.zonaleros if "zona-leros" in u else None)
        self._parchar(servidor, "_es_url_archivo", lambda u: False)
        self._parchar(servidor, "_enlaces_extraer", fake_extraer)
        # evitar red real al encolar URLs ficticias de mediafire/mega/rootz
        self._parchar(servidor.hosters, "resolver", lambda u: None)
        self._parchar(servidor, "_verificar_enlaces_detalle",
                      lambda urls: {u: {"estado": "activo", "motivo": ""} for u in urls})
        self._parchar(servidor, "_es_mega", lambda u: False)
        self._parchar(servidor, "_usar_ytdlp", lambda u: False)
        self._parchar(servidor.motor.Descarga, "iniciar", lambda self_d: self_d)
        return llamadas

    def _encolados(self):
        """URLs actualmente en cola/descargando en el GESTOR real."""
        vivos = {"descargando", "esperando", "en cola", "uniendo", "pausada"}
        salida = []
        for t in servidor.GESTOR.trabajos.values():
            if t.estado in vivos:
                salida.append(getattr(t, "pagina", None) or getattr(t, "url", ""))
        return salida


class TestEscaneoSerieConConfiguracion(_BaseApi):
    """El escaneo del panel ofrece solo los servidores configurados."""

    def _parchear_escaneo(self):
        episodios = [{"label": "4x1", "url": _url_episodio(1)},
                     {"label": "4x2", "url": _url_episodio(2)}]

        def fake_extraer_episodios(cdp):
            return episodios

        self._parchar(servidor.zonaleros, "_extraer_episodios",
                      fake_extraer_episodios)
        self._parchar(servidor.zonaleros, "_episodios_serie_completa",
                      lambda cdp, u, fin: (episodios, None))
        self._parchar(servidor.zonaleros, "_bloqueado_duro",
                      lambda cdp: False)

        class _CdpFalso:
            def eval(self, expr):
                return "Serie de prueba | ZonaLeRoS" if expr == "document.title" else ""

            def navegar(self, *a, **k):
                return True

            def cerrar(self):
                pass

        self._parchar(servidor.zonaleros, "_lanzar", lambda u, tiempo_max=50: ("ws", None))
        self._parchar(servidor.zonaleros, "_Cdp", lambda ws: _CdpFalso())
        self._parchar(servidor.zonaleros, "_finalizar", lambda: None)

    def test_escaneo_ofrece_solo_servidores_configurados(self):
        self._configurar(["Mega", "Rootz"])
        self._parchear_escaneo()
        estado, datos = self._post("/api/enlaces/escaneo", {"url": SERIE})
        self.assertEqual(estado, 200)
        tid = datos["tarea"]
        res = self._esperar_tarea(tid)
        self.assertEqual(res["tipo"], "serie")
        self.assertEqual(res["servidores_posibles"], ["Mega", "Rootz"])
        self.assertEqual(res["total_episodios"], 2)

    def test_escaneo_sin_configuracion_ofrece_todos(self):
        self._configurar([])
        self._parchear_escaneo()
        estado, datos = self._post("/api/enlaces/escaneo", {"url": SERIE})
        res = self._esperar_tarea(datos["tarea"])
        self.assertEqual(res["servidores_posibles"],
                         list(servidor.zonaleros.HOSTERES_CONOCIDOS))

    def test_series_no_se_encolan_automaticamente_al_escanear(self):
        # la descarga automática en series espera la elección del usuario:
        # el escaneo resuelve enlaces pero el GESTOR debe quedar vacío
        self._configurar(auto=True)
        self._parchear_escaneo()
        estado, datos = self._post("/api/enlaces/escaneo", {"url": SERIE})
        res = self._esperar_tarea(datos["tarea"])
        self.assertEqual(res["tipo"], "serie")
        self.assertEqual(self._encolados(), [])


class TestJuegoAutoEncolado(_BaseApi):
    """Juego/película: extraer encola de una vez el mejor servidor."""

    def _resultado_juego(self):
        return {
            "titulo": "Un juego",
            "servidores": [
                {"servidor": "Rootz", "hoster": "Rootz",
                 "enlaces": [{"url": "https://rootz.so/p1"}, {"url": "https://rootz.so/p2"}],
                 "es_multipartes": True},
                {"servidor": "MediaFire", "hoster": "MediaFire",
                 "enlaces": [{"url": "https://mediafire.com/f/a"}]},
                {"servidor": "Mega", "hoster": "Mega",
                 "enlaces": [{"url": "https://mega.nz/f/m"}]},
            ],
        }

    def test_extraer_con_auto_encola_mejor_servidor(self):
        self._configurar(auto=True)
        llamadas = self._capturar_enlaces({JUEGO: self._resultado_juego()})
        estado, datos = self._post("/api/enlaces", {"url": JUEGO})
        self.assertEqual(estado, 200)
        res = self._esperar_tarea(datos["tarea"])
        # extracción aplicó el filtro configurado (ZONA_SERVIDORES vacío aquí
        # = sin filtro de extracción; la prioridad la decide _mejores_por_grupo)
        self.assertEqual(llamadas[0]["url"], JUEGO)
        # auto-encolado: MediaFire (recomendado) y SOLO sus enlaces
        self.assertEqual(res.get("auto_encolados"), 1)
        encoladas = self._encolados()
        self.assertEqual(encoladas, ["https://mediafire.com/f/a"])
        self.assertIn("zonaleros", json.dumps(
            [t.__dict__.get("origen", "") for t in servidor.GESTOR.trabajos.values()]))

    def test_prioridad_configurada_manda_al_encolar(self):
        self._configurar(servidores=["Mega", "MediaFire"], auto=True)
        self._capturar_enlaces({JUEGO: self._resultado_juego()})
        estado, datos = self._post("/api/enlaces", {"url": JUEGO})
        res = self._esperar_tarea(datos["tarea"])
        self.assertEqual(res.get("auto_encolados"), 1)
        self.assertEqual(self._encolados(), ["https://mega.nz/f/m"])

    def test_multipartes_se_encolan_completas(self):
        self._configurar(servidores=["Rootz"], auto=True)
        self._capturar_enlaces({JUEGO: self._resultado_juego()})
        estado, datos = self._post("/api/enlaces", {"url": JUEGO})
        res = self._esperar_tarea(datos["tarea"])
        encoladas = self._encolados()
        self.assertEqual(res.get("auto_encolados"), 2)
        self.assertEqual(sorted(encoladas),
                         ["https://rootz.so/p1", "https://rootz.so/p2"])

    def test_sin_auto_no_encola_nada(self):
        self._configurar(auto=False)
        self._capturar_enlaces({JUEGO: self._resultado_juego()})
        estado, datos = self._post("/api/enlaces", {"url": JUEGO})
        res = self._esperar_tarea(datos["tarea"])
        self.assertNotIn("auto_encolados", res)
        self.assertEqual(self._encolados(), [])

    def test_extraccion_con_error_no_encola(self):
        self._configurar(auto=True)
        self._capturar_enlaces({JUEGO: {"error": "Cloudflare no dejó pasar"}})
        estado, datos = self._post("/api/enlaces", {"url": JUEGO})
        res = self._esperar_tarea(datos["tarea"])
        self.assertIn("error", res)
        self.assertNotIn("auto_encolados", res)
        self.assertEqual(self._encolados(), [])


class TestSeleccionSerieAutoEncolado(_BaseApi):
    """Series: tras elegir temporadas/capítulos, encola lo elegido."""

    def _resultado_episodio(self, hoster, url_enlace, url_pagina):
        # cada episodio trae su PROPIA etiqueta ("4x1", "4x2"...), como el
        # extractor real: agrupar dos episodios bajo la misma etiqueta haría
        # que _mejores_por_grupo los tratara como uno solo
        etiqueta = servidor._label_de_url_episodio(url_pagina)
        return {"servidores": [{"servidor": "%s · %s" % (hoster, etiqueta),
                                "episodio": etiqueta, "hoster": hoster,
                                "enlaces": [{"url": url_enlace}]}],
                "titulo": "Serie"}

    def test_seleccion_encola_mejor_por_episodio(self):
        self._configurar(auto=True)
        ep1, ep2 = _url_episodio(1), _url_episodio(2)
        llamadas = self._capturar_enlaces({
            ep1: self._resultado_episodio("Mega", "https://mega.nz/f/m1", ep1),
            ep2: self._resultado_episodio("MediaFire", "https://mediafire.com/f/f1", ep2),
        })
        estado, datos = self._post("/api/enlaces", {
            "url": ep1, "seleccion": {"urls": [ep1, ep2], "servidores": []}})
        self.assertEqual(estado, 200)
        res = self._esperar_tarea(datos["tarea"])
        # cada episodio se extrajo con el filtro de servidores de la
        # selección (vacío = sin filtro de panel)
        self.assertEqual([c["url"] for c in llamadas], [ep1, ep2])
        # un enlace por episodio, en el orden de extracción
        self.assertEqual(res.get("auto_encolados"), 2)
        self.assertEqual(self._encolados(),
                         ["https://mega.nz/f/m1", "https://mediafire.com/f/f1"])

    def test_seleccion_respeta_servidores_elegidos_del_panel(self):
        self._configurar(auto=True)
        ep1 = _url_episodio(1)
        llamadas = self._capturar_enlaces({
            ep1: self._resultado_episodio("MediaFire", "https://mediafire.com/f/f1", ep1)})
        estado, datos = self._post("/api/enlaces", {
            "url": ep1,
            "seleccion": {"urls": [ep1], "servidores": ["MediaFire"]}})
        res = self._esperar_tarea(datos["tarea"])
        self.assertEqual(llamadas[0]["hosters"], ["MediaFire"])
        self.assertEqual(res.get("auto_encolados"), 1)
        self.assertEqual(self._encolados(), ["https://mediafire.com/f/f1"])

    def test_seleccion_sin_auto_no_encola(self):
        self._configurar(auto=False)
        ep1 = _url_episodio(1)
        self._capturar_enlaces({
            ep1: self._resultado_episodio("MediaFire", "https://mediafire.com/f/f1", ep1)})
        estado, datos = self._post("/api/enlaces", {
            "url": ep1, "seleccion": {"urls": [ep1], "servidores": []}})
        res = self._esperar_tarea(datos["tarea"])
        self.assertNotIn("auto_encolados", res)
        self.assertEqual(self._encolados(), [])

    def test_episodio_fallido_no_bloquea_los_demas(self):
        self._configurar(auto=True)
        ep1, mala = _url_episodio(1), _url_episodio(2)
        llamadas = self._capturar_enlaces({
            ep1: self._resultado_episodio("Mega", "https://mega.nz/f/m1", ep1),
            mala: {"error": "Cloudflare"},
        })
        estado, datos = self._post("/api/enlaces", {
            "url": ep1, "seleccion": {"urls": [ep1, mala], "servidores": []}})
        res = self._esperar_tarea(datos["tarea"])
        self.assertEqual(res.get("auto_encolados"), 1)
        self.assertEqual(self._encolados(), ["https://mega.nz/f/m1"])
        self.assertEqual(len(res["episodios_fallidos"]), 1)
        self.assertEqual(res["episodios_fallidos"][0]["url"], mala)


class TestFiltroExtraccionConfigurado(_BaseApi):
    """La extracción (con o sin auto) solo entrega servidores configurados."""

    def test_filtro_configurado_aplica_sin_auto(self):
        self._configurar(servidores=["Mega"], auto=False)
        resultado = {
            "titulo": "Un juego",
            "servidores": [
                {"servidor": "MediaFire", "hoster": "MediaFire",
                 "enlaces": [{"url": "https://mediafire.com/f/a"}]},
                {"servidor": "Mega", "hoster": "Mega",
                 "enlaces": [{"url": "https://mega.nz/f/m"}]},
            ],
        }
        # fake_extraer NO aplica el filtro (simula el extractor crudo): el
        # filtro configurado debe aplicarse en el camino del resultado
        llamadas = self._capturar_enlaces({JUEGO: resultado})
        estado, datos = self._post("/api/enlaces", {"url": JUEGO})
        res = self._esperar_tarea(datos["tarea"])
        # el filtro llega al extractor vía hosters_permitidos
        self.assertEqual(llamadas[0]["hosters"], ["Mega"])
        # y la respuesta del backend solo contiene Mega
        self.assertEqual([s["hoster"] for s in res["servidores"]], ["Mega"])

    def test_cache_aplica_filtro_configurado(self):
        # 1ª extracción SIN filtro (config vacía) guarda la lista completa
        self._configurar([])
        self._capturar_enlaces({JUEGO: self._resultado_completo()})
        estado, datos = self._post("/api/enlaces", {"url": JUEGO})
        res = self._esperar_tarea(datos["tarea"])
        self.assertEqual(len(res["servidores"]), 3)
        # 2ª petición con configuración: sale de caché YA filtrada
        self._configurar(["Mega"], auto=False)
        estado, datos = self._post("/api/enlaces", {"url": JUEGO})
        self.assertIn("servidores", datos)   # respuesta inmediata de caché
        self.assertEqual([s["hoster"] for s in datos["servidores"]], ["Mega"])

    def _resultado_completo(self):
        return {
            "titulo": "Un juego",
            "servidores": [
                {"servidor": "MediaFire", "hoster": "MediaFire",
                 "enlaces": [{"url": "https://mediafire.com/f/a"}]},
                {"servidor": "Mega", "hoster": "Mega",
                 "enlaces": [{"url": "https://mega.nz/f/m"}]},
                {"servidor": "Rootz", "hoster": "Rootz",
                 "enlaces": [{"url": "https://rootz.so/p1"}]},
            ],
        }


if __name__ == "__main__":
    unittest.main(verbosity=2)
