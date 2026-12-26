# -*- coding: utf-8 -*-
"""Pruebas de la configuración ZonaLeros y de la descarga automática.

Cubre:

- servidor._limpiar_servidores_zona: normaliza la lista de servidores
  elegidos en Configuración (nombres válidos, sin duplicados, orden
  preservado; desconocidos fuera).
- Persistencia: _cargar_config / _guardar_config con las claves nuevas
  (zonaleros_servidores / zonaleros_auto) en un config.json temporal.
- zonaleros_copia._mejores_por_grupo: el corazón puro de la descarga
  automática (un mejor grupo por episodio, prioridad configurable,
  multipartes enteras, orden estable).
- servidor._auto_encolar_zona: con la opción activa encola el mejor grupo
  por episodio vía _encolar_lote (mockeado) y anota "auto_encolados";
  desactivada, o con error/ya anotado, no toca nada.
- API: POST /api/config valida zonaleros_servidores y devuelve el eco
  (Manejador real en un puerto efímero, como test_api.py).

Ejecutar:  python -m unittest discover -s tests -v
"""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _RAIZ)

import servidor
import zonaleros_copia as zonaleros


class TestLimpiarServidoresZona(unittest.TestCase):
    def test_validos_y_orden(self):
        self.assertEqual(
            servidor._limpiar_servidores_zona(["mega", "MediaFire"]),
            ["Mega", "MediaFire"])

    def test_desconocidos_fuera(self):
        self.assertEqual(servidor._limpiar_servidores_zona(
            ["Mega", "H0stile", "NoExiste"]), ["Mega"])

    def test_duplicados_fuera(self):
        self.assertEqual(
            servidor._limpiar_servidores_zona(["Mega", "mega", " MEGA "]),
            ["Mega"])

    def test_vacio_y_no_lista(self):
        self.assertEqual(servidor._limpiar_servidores_zona([]), [])
        self.assertEqual(servidor._limpiar_servidores_zona(None), [])
        self.assertEqual(servidor._limpiar_servidores_zona("Mega"), [])


class TestConfigZonaPersiste(unittest.TestCase):
    """_cargar_config / _guardar_config con un config.json temporal."""

    def setUp(self):
        self._cfg = servidor.CONFIG_RUTA
        self.tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8")
        self.tmp.close()
        servidor.CONFIG_RUTA = self.tmp.name
        self._serv = servidor.ZONA_SERVIDORES
        self._auto = servidor.ZONA_AUTO
        servidor.ZONA_SERVIDORES = []
        servidor.ZONA_AUTO = False

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass
        servidor.CONFIG_RUTA = self._cfg
        servidor.ZONA_SERVIDORES = self._serv
        servidor.ZONA_AUTO = self._auto

    def test_guardar_y_cargar(self):
        servidor.ZONA_SERVIDORES = ["MediaFire", "Rootz"]
        servidor.ZONA_AUTO = True
        servidor._guardar_config()
        servidor.ZONA_SERVIDORES = []
        servidor.ZONA_AUTO = False
        servidor._cargar_config()
        self.assertEqual(servidor.ZONA_SERVIDORES, ["MediaFire", "Rootz"])
        self.assertTrue(servidor.ZONA_AUTO)

    def test_cargar_descarta_desconocidos(self):
        with open(self.tmp.name, "w", encoding="utf-8") as f:
            json.dump({"zonaleros_servidores": ["mega", "NoExiste"],
                       "zonaleros_auto": True}, f)
        servidor._cargar_config()
        self.assertEqual(servidor.ZONA_SERVIDORES, ["Mega"])
        self.assertTrue(servidor.ZONA_AUTO)

    def test_cargar_acepta_no_lista_sin_romper(self):
        with open(self.tmp.name, "w", encoding="utf-8") as f:
            json.dump({"zonaleros_servidores": "MediaFire"}, f)
        servidor._cargar_config()   # no debe lanzar
        self.assertEqual(servidor.ZONA_SERVIDORES, [])


GRUPOS_SERIE = [
    {"servidor": "Mega · 4x1", "episodio": "4x1", "hoster": "Mega",
     "enlaces": [{"url": "https://mega.nz/f/m1"}]},
    {"servidor": "MediaFire · 4x1", "episodio": "4x1", "hoster": "MediaFire",
     "enlaces": [{"url": "https://mediafire.com/f/mf1"}]},
    {"servidor": "Rootz · 4x2", "episodio": "4x2", "hoster": "Rootz",
     "enlaces": [{"url": "https://rootz.so/f/r1"}]},
    {"servidor": "Mega · 4x2", "episodio": "4x2", "hoster": "Mega",
     "enlaces": [{"url": "https://mega.nz/f/m2"}]},
]


class TestMejoresPorGrupo(unittest.TestCase):
    def test_un_mejor_por_episodio(self):
        elegidos = [g["servidor"] for g in
                    zonaleros._mejores_por_grupo(GRUPOS_SERIE)]
        self.assertEqual(elegidos, ["MediaFire · 4x1", "Rootz · 4x2"])

    def test_prioridad_configurada_manda(self):
        elegidos = [g["servidor"] for g in zonaleros._mejores_por_grupo(
            GRUPOS_SERIE, prioridad=["Mega"])]
        self.assertEqual(elegidos, ["Mega · 4x1", "Mega · 4x2"])

    def test_recomendados_desempatan_sin_config(self):
        # sin configuración: MediaFire antes que Rootz; el resto por llegada
        grupos = [
            {"servidor": "GoFile", "hoster": "GoFile",
             "enlaces": [{"url": "g"}]},
            {"servidor": "Rootz", "hoster": "Rootz",
             "enlaces": [{"url": "r"}]},
            {"servidor": "MediaFire", "hoster": "MediaFire",
             "enlaces": [{"url": "m"}]},
        ]
        elegidos = [g["servidor"] for g in zonaleros._mejores_por_grupo(grupos)]
        self.assertEqual(elegidos, ["MediaFire"])

    def test_juego_o_pelicula_queda_un_solo_grupo(self):
        # sin campo 'episodio' todos compiten: queda el mejor de la página
        grupos = [
            {"servidor": "Rootz", "hoster": "Rootz",
             "enlaces": [{"url": "r"}, {"url": "r2"}]},
            {"servidor": "MediaFire", "hoster": "MediaFire",
             "enlaces": [{"url": "m"}]},
        ]
        elegidos = zonaleros._mejores_por_grupo(grupos)
        self.assertEqual(len(elegidos), 1)
        self.assertEqual(elegidos[0]["hoster"], "MediaFire")

    def test_multipartes_se_conserva_entero(self):
        grupos = [
            {"servidor": "Rootz", "hoster": "Rootz", "es_multipartes": True,
             "enlaces": [{"url": "p1"}, {"url": "p2"}, {"url": "p3"}]},
            {"servidor": "Mega", "hoster": "Mega",
             "enlaces": [{"url": "m"}]},
        ]
        elegidos = zonaleros._mejores_por_grupo(grupos)
        self.assertEqual(len(elegidos), 1)
        self.assertEqual(len(elegidos[0]["enlaces"]), 3)

    def test_prioridad_case_insensitive(self):
        elegidos = [g["servidor"] for g in zonaleros._mejores_por_grupo(
            GRUPOS_SERIE, prioridad=["mega"])]
        self.assertEqual(elegidos[0], "Mega · 4x1")

    def test_vacio(self):
        self.assertEqual(zonaleros._mejores_por_grupo([]), [])

    def test_no_muta_la_entrada(self):
        copia = [dict(g) for g in GRUPOS_SERIE]
        zonaleros._mejores_por_grupo(GRUPOS_SERIE)
        self.assertEqual(GRUPOS_SERIE, copia)


class TestAutoEncolarZona(unittest.TestCase):
    def setUp(self):
        self._auto = servidor.ZONA_AUTO
        self._serv = servidor.ZONA_SERVIDORES
        self.encolados = []

    def tearDown(self):
        servidor.ZONA_AUTO = self._auto
        servidor.ZONA_SERVIDORES = self._serv

    def _mock_lote(self, resultado):
        def fake(urls, segmentos, origen=None, limite_kbps=0):
            self.encolados.append((list(urls), origen))
            return len(urls)
        self._orig = servidor._encolar_lote
        self._orig_verif = servidor._verificar_enlaces_detalle
        servidor._encolar_lote = fake
        servidor._verificar_enlaces_detalle = (
            lambda urls: {u: {"estado": "activo", "motivo": ""} for u in urls})
        self._resultado = resultado
        return fake

    def tearDownMock(self):
        servidor._encolar_lote = self._orig
        servidor._verificar_enlaces_detalle = self._orig_verif

    def test_activa_encola_mejor_por_episodio(self):
        servidor.ZONA_AUTO = True
        servidor.ZONA_SERVIDORES = []
        self._mock_lote(None)
        try:
            res = servidor._auto_encolar_zona(
                "https://www.zona-leros.com/series/una-serie",
                {"servidores": [dict(g) for g in GRUPOS_SERIE],
                 "titulo": "Serie"})
            self.assertEqual(res["auto_encolados"], 2)
            urls, origen = self.encolados[0]
            self.assertEqual(len(urls), 2)
            self.assertIn("mediafire.com", urls[0])
            self.assertIn("rootz.so", urls[1])
            self.assertEqual(origen, "zonaleros")
        finally:
            self.tearDownMock()

    def test_desactivada_no_hace_nada(self):
        servidor.ZONA_AUTO = False
        self._mock_lote(None)
        try:
            res = servidor._auto_encolar_zona(
                "https://www.zona-leros.com/juegos-pc/x",
                {"servidores": [dict(g) for g in GRUPOS_SERIE]})
            self.assertNotIn("auto_encolados", res)
            self.assertEqual(self.encolados, [])
        finally:
            self.tearDownMock()

    def test_otra_pagina_no_hace_nada(self):
        servidor.ZONA_AUTO = True
        self._mock_lote(None)
        try:
            res = servidor._auto_encolar_zona(
                "https://pivigames.blog/juego",
                {"servidores": [dict(g) for g in GRUPOS_SERIE]})
            self.assertNotIn("auto_encolados", res)
            self.assertEqual(self.encolados, [])
        finally:
            self.tearDownMock()

    def test_con_error_no_encola(self):
        servidor.ZONA_AUTO = True
        self._mock_lote(None)
        try:
            res = servidor._auto_encolar_zona(
                "https://www.zona-leros.com/juegos-pc/x", {"error": "x"})
            self.assertNotIn("auto_encolados", res)
            self.assertEqual(self.encolados, [])
        finally:
            self.tearDownMock()

    def test_idempotente_no_reencola(self):
        servidor.ZONA_AUTO = True
        self._mock_lote(None)
        try:
            res = {"servidores": [dict(GRUPOS_SERIE[0])], "auto_encolados": 3}
            servidor._auto_encolar_zona(
                "https://www.zona-leros.com/series/s", res)
            self.assertEqual(res["auto_encolados"], 3)   # sin cambio
            self.assertEqual(self.encolados, [])
        finally:
            self.tearDownMock()


class TestApiConfigZona(unittest.TestCase):
    """POST /api/config valida la lista y devuelve el eco (API real)."""

    @classmethod
    def setUpClass(cls):
        cls.servidor_http = ThreadingHTTPServer(
            ("127.0.0.1", 0), servidor.Manejador)
        cls.puerto = cls.servidor_http.server_address[1]
        threading.Thread(target=cls.servidor_http.serve_forever,
                         daemon=True).start()
        # el POST /api/config persiste: redirigir config.json a un temporal
        # para no tocar la configuración real del usuario
        cls._cfg = servidor.CONFIG_RUTA
        cls.tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8")
        cls.tmp.close()
        servidor.CONFIG_RUTA = cls.tmp.name

    @classmethod
    def tearDownClass(cls):
        cls.servidor_http.shutdown()
        cls.servidor_http.server_close()
        servidor.CONFIG_RUTA = cls._cfg
        try:
            os.unlink(cls.tmp.name)
        except OSError:
            pass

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

    def setUp(self):
        self._serv = servidor.ZONA_SERVIDORES
        self._auto = servidor.ZONA_AUTO

    def tearDown(self):
        servidor.ZONA_SERVIDORES = self._serv
        servidor.ZONA_AUTO = self._auto

    def test_post_lista_valida(self):
        estado, datos = self._post("/api/config", {
            "zonaleros_servidores": ["mega", "MediaFire"],
            "zonaleros_auto": True})
        self.assertEqual(estado, 200)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["zonaleros_servidores"], ["Mega", "MediaFire"])
        self.assertTrue(datos["zonaleros_auto"])

    def test_post_descarta_desconocidos(self):
        estado, datos = self._post("/api/config", {
            "zonaleros_servidores": ["NoExiste", "rootz"], "zonaleros_auto": False})
        self.assertEqual(estado, 200)
        self.assertEqual(datos["zonaleros_servidores"], ["Rootz"])
        self.assertFalse(datos["zonaleros_auto"])

    def test_post_no_lista_da_400(self):
        estado, datos = self._post("/api/config", {"zonaleros_servidores": "Mega"})
        self.assertEqual(estado, 400)
        self.assertIn("error", datos)

    def test_get_incluye_campos(self):
        c = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=5)
        try:
            c.request("GET", "/api/config",
                      headers={"X-MiDescargador-Token": servidor.TOKEN_API})
            r = c.getresponse()
            datos = json.loads(r.read().decode("utf-8"))
            self.assertEqual(r.status, 200)
            self.assertIn("zonaleros_servidores", datos)
            self.assertIn("zonaleros_auto", datos)
        finally:
            c.close()


if __name__ == "__main__":
    unittest.main()
