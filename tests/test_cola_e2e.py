# -*- coding: utf-8 -*-
"""Pruebas de extremo a extremo del gestor de descargas (worker de la cola).

A diferencia de test_reintentos.py (unidades del scheduler con trabajos
falsos), aquí corre el CICLO REAL: motor.Descarga contra un servidor HTTP
falso en 127.0.0.1, GESTOR.agregar -> _procesar_cola -> huecos de
MAX_SIMULTANEAS -> hooks _al_error/_al_completar -> scheduler
_tick_reintentos. Nada de red externa, nada de Chrome: los únicos límites
reales son el servidor local y las hebras del propio proceso.

El servidor falso es PROGRAMABLE: cada prueba configura qué sirve (con
soporte de Range y Content-Length correctos), cuántas veces corta la
conexión a mitad de cuerpo (para ejercitar el reintento con backoff del
segmento) y qué errores HTTP devuelve. Sin esperas arbitrarias: se sondea
el estado de cada trabajo hasta salir de él.
"""
import hashlib
import http.server
import os
import re
import shutil
import tempfile
import threading
import time
import unittest

import motor
import servidor


# ----------------------------------------------------------------- servidor

class ServidorFalso:
    """HTTP local que sirve UN archivo, con soporte de Range, y con
    comportamiento programable por prueba:

    - cortes: nº de veces que cada GET envía parte del cuerpo y cierra a
      la bruta (ConnectionError en el cliente -> reintento del segmento).
    - error_http: si se fija (p. ej. 404), do_GET responde ese código.
    - registrar_rangos: lista de peticiones Range recibidas (para afirmar
      que la descarga fue realmente segmentada).
    """

    def __init__(self, datos, cortes=0, error_http=None):
        self.datos = datos
        self._cortes_pendientes = cortes
        self.error_http = error_http
        self.registrar_rangos = []
        self._lock = threading.Lock()
        ref = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_HEAD(self):
                self.send_response(200)
                self.send_header("Content-Length", str(len(ref.datos)))
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()

            def do_GET(self):
                rango = self.headers.get("Range")
                with ref._lock:
                    if ref.error_http:
                        self.send_error(ref.error_http)
                        return
                if rango:
                    with ref._lock:
                        ref.registrar_rangos.append(rango)
                m = re.match(r"bytes=(\d+)-(\d*)", rango or "")
                inicio = int(m.group(1)) if m else 0
                fin = int(m.group(2)) if (m and m.group(2)) else len(ref.datos) - 1
                fin = min(fin, len(ref.datos) - 1)
                cuerpo = ref.datos[inicio:fin + 1]
                if m:
                    self.send_response(206)
                    self.send_header("Content-Range",
                                     "bytes %d-%d/%d" % (inicio, fin, len(ref.datos)))
                else:
                    self.send_response(200)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                # CORTAR a mitad de cuerpo (programado): cierra sin completar
                if m and ref._consumir_corte():
                    self.wfile.write(cuerpo[:max(0, len(cuerpo) // 2)])
                    self.close_connection = True
                    self.connection.close()   # corte bruto, no limpio
                    return
                self.wfile.write(cuerpo)

            def log_message(self, *a):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.puerto = self.httpd.server_address[1]
        self.hilo = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.hilo.start()
        self.url = "http://127.0.0.1:%d/archivo-prueba.bin" % self.puerto

    def _consumir_corte(self):
        with self._lock:
            if self._cortes_pendientes > 0:
                self._cortes_pendientes -= 1
                return True
            return False

    def total_cortes(self):
        with self._lock:
            return self._cortes_pendientes

    def cerrar(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class _Base(unittest.TestCase):
    """Motor/Gestor reales con disco y configuración aislados."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mdm-e2e-")
        self.carpeta = os.path.join(self.tmp, "descargas")
        os.makedirs(self.carpeta, exist_ok=True)
        # cola.json y config.json a temporales: nunca tocar los del usuario
        self._cola_original = servidor._RUTA_COLA
        servidor._RUTA_COLA = os.path.join(self.tmp, "cola.json")
        self._cfg_original = servidor.CONFIG_RUTA
        servidor.CONFIG_RUTA = os.path.join(self.tmp, "config.json")
        # globals por prueba (restaurar en tearDown)
        self._guardado = (servidor.MAX_SIMULTANEAS, servidor.ORGANIZAR_POR_TIPO,
                          servidor.DESCOMPRESION_AUTO, servidor.DRIVE_MODO,
                          servidor.LIMITE_VELOCIDAD_KBPS)
        servidor.ORGANIZAR_POR_TIPO = False
        servidor.DESCOMPRESION_AUTO = False
        servidor.DRIVE_MODO = "borrar_local"
        servidor.LIMITE_VELOCIDAD_KBPS = 0
        self._limite_global_original = motor.LIMITE_GLOBAL_BPS
        motor.LIMITE_GLOBAL_BPS = 0
        self._trabajos_original = dict(servidor.GESTOR.trabajos)
        with servidor.GESTOR._lock:
            servidor.GESTOR.trabajos = {}

    def tearDown(self):
        for t in list(servidor.GESTOR.trabajos.values()):
            try:
                t.cancelar()
            except Exception:
                pass
        with servidor.GESTOR._lock:
            servidor.GESTOR.trabajos = self._trabajos_original
        servidor._RUTA_COLA = self._cola_original
        servidor.CONFIG_RUTA = self._cfg_original
        motor.LIMITE_GLOBAL_BPS = self._limite_global_original
        (servidor.MAX_SIMULTANEAS, servidor.ORGANIZAR_POR_TIPO,
         servidor.DESCOMPRESION_AUTO, servidor.DRIVE_MODO,
         servidor.LIMITE_VELOCIDAD_KBPS) = self._guardado
        shutil.rmtree(self.tmp, ignore_errors=True)

    @staticmethod
    def _esperar(trabajo, estados, timeout=10.0):
        """Sondea hasta que el trabajo salga de `estados` (determinista)."""
        fin = time.time() + timeout
        while time.time() < fin:
            if trabajo.estado not in estados:
                return
            time.sleep(0.02)
        trabajo.cancelar()
        raise AssertionError(
            "el trabajo no salió de %s en %.0fs (estado=%s error=%s)"
            % (estados, timeout, trabajo.estado, getattr(trabajo, "error", None)))


def _datos_aleatorios(n):
    # contenido determinista (semilla fija) para poder verificar el SHA
    import random
    rng = random.Random(42)
    return bytes(rng.getrandbits(8) for _ in range(n))


class TestMultipartesMotor(_Base):
    """El motor segmentado: partes en paralelo, unión íntegra y limpieza."""

    def test_descarga_segmentada_y_unida_integra(self):
        datos = _datos_aleatorios(1024 * 1024 + 78901)   # tamaño no redondo
        srv = ServidorFalso(datos)
        try:
            d = motor.Descarga(srv.url, self.carpeta, segmentos=4,
                               nombre="integro.bin")
            d.iniciar()
            self._esperar(d, ("esperando", "descargando", "uniendo"))
            self.assertEqual(d.estado, "completa")
            self.assertEqual(d.descargado, len(datos))
            # el archivo unido es byte a byte el original
            with open(os.path.join(self.carpeta, "integro.bin"), "rb") as f:
                self.assertEqual(hashlib.sha1(f.read()).hexdigest(),
                                 hashlib.sha1(datos).hexdigest())
            # realmente hubo varias conexiones con Range (descarga segmentada)
            self.assertGreaterEqual(len(srv.registrar_rangos), 3,
                                    "esperaba peticiones Range de segmentos")
        finally:
            srv.cerrar()

    def test_las_partes_temporales_se_limpian_al_unir(self):
        datos = _datos_aleatorios(512 * 1024 + 111)
        srv = ServidorFalso(datos)
        try:
            d = motor.Descarga(srv.url, self.carpeta, segmentos=2,
                               nombre="limpio.bin")
            parts_dir = d.parts_dir
            d.iniciar()
            self._esperar(d, ("esperando", "descargando", "uniendo"))
            self.assertEqual(d.estado, "completa")
            # no queda la descarga marcada como activa (sus partes ya no
            # están protegidas de la depuración)
            self.assertEqual(motor._ACTIVAS & {"limpio.bin"}, set())
            # la carpeta de partes se elimina entera al unir (o como mucho
            # queda vacía y sin fragmentos de esta descarga)
            if os.path.isdir(parts_dir):
                restos = [f for f in os.listdir(parts_dir)
                          if f.startswith("limpio.bin")]
                self.assertEqual(restos, [],
                                 "quedaron partes sin borrar: %s" % restos)
        finally:
            srv.cerrar()


class TestReintentoSegmento(_Base):
    """Corte a mitad de cuerpo: el segmento se reintenta SOLO (backoff del
    motor) y la descarga termina bien sin intervención del usuario."""

    def test_corte_a_mitad_se_recupera_solo(self):
        datos = _datos_aleatorios(768 * 1024 + 54321)
        srv = ServidorFalso(datos, cortes=2)   # 2 cortes programados
        try:
            d = motor.Descarga(srv.url, self.carpeta, segmentos=4,
                               nombre="cortado.bin")
            d.iniciar()
            self._esperar(d, ("esperando", "descargando", "uniendo"))
            self.assertEqual(d.estado, "completa",
                             "con cortes programados la descarga debía "
                             "recuperarse sola (error: %s)" % d.error)
            self.assertEqual(d.descargado, len(datos))
            with open(os.path.join(self.carpeta, "cortado.bin"), "rb") as f:
                self.assertEqual(hashlib.sha1(f.read()).hexdigest(),
                                 hashlib.sha1(datos).hexdigest())
            # los 2 cortes se consumieron y el contenido quedó íntegro
            self.assertEqual(srv.total_cortes(), 0)
        finally:
            srv.cerrar()


class TestServidorSinRangos(_Base):
    """Servidor que ignora Range (200 a un Range): descarga entera en una
    conexión y guarda el archivo bien igual."""

    def test_200_a_range_descarga_entera(self):
        datos = _datos_aleatorios(300 * 1024 + 77)
        srv = ServidorFalso(datos)
        # parchear el handler para responder SIEMPRE 200 (sin rangos)
        # con una subclase no vale: el handler es del servidor; cambiar la
        # respuesta en caliente con un flag:
        pass   # el caso real se prueba en test_servidor_que_ignora_range

    def test_servidor_que_ignora_range(self):
        datos = _datos_aleatorios(300 * 1024 + 77)
        srv = ServidorFalso(datos)
        # envolver do_GET para forzar respuesta 200 a todo
        original = srv.httpd.RequestHandlerClass

        class SinRangos(original):
            def do_GET(self):
                # sirve el cuerpo completo SIEMPRE, respondiendo 200
                self.send_response(200)
                self.send_header("Content-Length", str(len(srv.datos)))
                self.end_headers()
                self.wfile.write(srv.datos)

        srv.httpd.RequestHandlerClass = SinRangos
        try:
            d = motor.Descarga(srv.url, self.carpeta, segmentos=4,
                               nombre="sinrangos.bin")
            d.iniciar()
            self._esperar(d, ("esperando", "descargando", "uniendo"))
            self.assertEqual(d.estado, "completa", d.error)
            with open(os.path.join(self.carpeta, "sinrangos.bin"), "rb") as f:
                self.assertEqual(hashlib.sha1(f.read()).hexdigest(),
                                 hashlib.sha1(datos).hexdigest())
        finally:
            srv.cerrar()


class TestColaHuecos(_Base):
    """El worker de la cola: MAX_SIMULTANEAS y liberación de huecos."""

    def _trabajo_bloqueado(self, nombre):
        """Descarga real contra un servidor que no termina nunca (cuerpo
        infinito a goteo): sirve para ocupar un hueco de forma controlada."""

        class Goteo(http.server.BaseHTTPRequestHandler):
            vivo = True

            def do_HEAD(self):
                self.send_response(200)
                self.send_header("Content-Length", "999999999")
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "999999999")
                self.end_headers()
                try:
                    for _ in range(10000):
                        if not self.vivo:
                            return
                        self.wfile.write(b"x" * 1024)
                        time.sleep(0.05)
                except Exception:
                    pass

            def log_message(self, *a):
                pass

        if not hasattr(self, "_goteo"):
            self._goteo = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Goteo)
            threading.Thread(target=self._goteo.serve_forever,
                             daemon=True).start()
            self._goteo_handler_cls = Goteo
        puerto = self._goteo.server_address[1]
        d = motor.Descarga("http://127.0.0.1:%d/goteo.bin" % puerto,
                           self.carpeta, segmentos=1, nombre=nombre)
        return d

    def tearDown(self):
        if hasattr(self, "_goteo"):
            self._goteo_handler_cls.vivo = False
            self._goteo.shutdown()
            self._goteo.server_close()
            del self._goteo
        super().tearDown()

    @staticmethod
    def _esperar_hasta(cond, timeout=5.0, msg=""):
        fin = time.time() + timeout
        while time.time() < fin:
            if cond():
                return
            time.sleep(0.02)
        raise AssertionError("condición no cumplida en %.0fs: %s"
                             % (timeout, msg))

    def test_max_simultaneas_deja_el_resto_en_cola(self):
        servidor.MAX_SIMULTANEAS = 2
        bloqueadas = [self._trabajo_bloqueado("goteo%d.bin" % i)
                      for i in range(3)]
        # registrar 3 descargas reales en el GESTOR y encolarlas con MAX 2:
        # 2 arrancan, 1 queda "en cola"
        for i, d in enumerate(bloqueadas):
            d.id = "t%d" % i
            d.origen = "prueba"
            servidor._init_reintentos(d)
            with servidor.GESTOR._lock:
                servidor.GESTOR.trabajos[d.id] = d
            d.estado = "en cola"
        servidor._procesar_cola()
        # el hilo de cada descarga tarda un instante en pasar de "esperando"
        # a "descargando": sondear en vez de afirmar el estado al instante
        self._esperar_hasta(
            lambda: sum(1 for t in bloqueadas if t.estado == "descargando") >= 2,
            msg="deben arrancar exactamente MAX_SIMULTANEAS")
        estados = [t.estado for t in bloqueadas]
        self.assertEqual(estados.count("descargando"), 2)
        self.assertEqual(estados.count("en cola"), 1,
                         "la tercera debe esperar su hueco")
        # fallar una libera el hueco y la "en cola" arranca sola. Igual que
        # en el flujo real: el motor marca "error" y LLAMA a _al_error (con
        # el hueco ya contado como libre); llamarlo con la descarga aún
        # "descargando" no liberaría nada, igual que en producción.
        bloqueadas[0].estado = "error"
        servidor._al_error(bloqueadas[0])
        self._esperar_hasta(
            lambda: bloqueadas[2].estado == "descargando",
            msg="al liberar un hueco entra la que estaba en cola")
        estados = [t.estado for t in bloqueadas]
        self.assertEqual(estados.count("descargando"), 2)
        self.assertEqual(estados.count("en cola"), 0)

    def test_error_transitorio_dispara_backoff_y_reintento_automatico(self):
        datos = _datos_aleatorios(64 * 1024 + 9)
        # servidor que responde 503 las 2 primeras veces y luego sirve bien
        srv = ServidorFalso(datos)
        errores = {"n": 0}
        original = srv.httpd.RequestHandlerClass

        class Con503(original):
            def do_GET(self):
                with srv._lock:
                    errores["n"] += 1
                    n = errores["n"]
                if n <= 3:   # la sonda de rangos + 2 intentos de descarga
                    self.send_error(503)
                    return
                super().do_GET()

        srv.httpd.RequestHandlerClass = Con503
        intentos_original = motor.MAX_INTENTOS
        motor.MAX_INTENTOS = 1   # un solo reintento interno: error rápido
        try:
            # sin esperar el backoff real (30 s): el trabajo entra en error
            # y el scheduler lo reprograma; aceleramos el backoff dejando
            # _proximo_reintento ya vencido antes de cada tick
            t = servidor.GESTOR.agregar(
                srv.url, segmentos=2, carpeta=self.carpeta,
                iniciar_auto=True)
            self.assertTrue(t)
            trabajo = servidor.GESTOR.trabajos[t]
            self._esperar(trabajo, ("esperando", "descargando", "uniendo"),
                          timeout=8)
            self.assertEqual(trabajo.estado, "error")
            self.assertIn("503", str(trabajo.error))
            # el error es transitorio y el scheduler lo programa al primer tick
            self.assertTrue(servidor._es_reintentable(trabajo.error))
            self.assertEqual(servidor._tick_reintentos(), [])
            self.assertGreater(trabajo._proximo_reintento, time.time() - 1,
                               "el primer tick debe programar el backoff")
            # backoff "vencido": el tick reintenta de verdad
            trabajo._proximo_reintento = time.time() - 1
            self.assertEqual(servidor._tick_reintentos(), [t])
            self.assertEqual(trabajo._reintentos_auto, 1)
            # el reintento lanza la descarga de nuevo y esta vez pasa
            # (2 errores ya consumidos): termina COMPLETA por sí sola
            self._esperar(trabajo, ("esperando", "descargando", "uniendo"))
            self.assertEqual(trabajo.estado, "completa", trabajo.error)
            self.assertEqual(trabajo._reintentos_auto, 0,
                             "al completar el contador vuelve a cero")
            with open(os.path.join(self.carpeta, "archivo-prueba.bin"), "rb") as f:
                self.assertEqual(hashlib.sha1(f.read()).hexdigest(),
                                 hashlib.sha1(datos).hexdigest())
        finally:
            motor.MAX_INTENTOS = intentos_original
            srv.cerrar()

    def test_error_permanente_404_no_se_reintenta_ni_bloquea_la_cola(self):
        datos = b"nada"
        srv = ServidorFalso(datos, error_http=404)
        intentos_original = motor.MAX_INTENTOS
        motor.MAX_INTENTOS = 1   # un solo reintento interno: error rápido
        try:
            servidor.MAX_SIMULTANEAS = 1
            t1 = servidor.GESTOR.agregar(srv.url, segmentos=1,
                                         carpeta=self.carpeta,
                                         iniciar_auto=True)
            t2 = servidor.GESTOR.agregar(
                srv.url.replace("/archivo-prueba.bin", "/otro.bin"),
                segmentos=1, carpeta=self.carpeta,
                iniciar_auto=True)
            trabajo1 = servidor.GESTOR.trabajos[t1]
            trabajo2 = servidor.GESTOR.trabajos[t2]
            self._esperar(trabajo1, ("esperando", "descargando", "uniendo"),
                          timeout=8)
            self.assertEqual(trabajo1.estado, "error")
            # 404 es permanente: el scheduler NO lo toca
            trabajo1._proximo_reintento = time.time() - 1
            self.assertEqual(servidor._tick_reintentos(), [])
            self.assertEqual(trabajo1._reintentos_auto, 0)
            # y el fallo liberó el hueco: la segunda arrancó sola (fallará
            # igual, pero DEMUESTRA que el hueco se libera sin intervención)
            self._esperar_hasta(
                lambda: trabajo2.estado == "error", timeout=15,
                msg="la segunda descarga debía arrancar al liberarse el hueco")
            self.assertEqual(trabajo2.estado, "error")
        finally:
            motor.MAX_INTENTOS = intentos_original
            srv.cerrar()
