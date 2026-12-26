# -*- coding: utf-8 -*-
"""Pruebas de regresión para los fixes de la auditoría E2E."""
import http.client
import inspect
import json
import os
import tempfile
import threading
import unittest
import zipfile
from http.server import ThreadingHTTPServer

import catalogo
import descomprimir
import karanpc
import motor
import servidor
import torrents
import zonaleros_copia


class TestMotorFixes(unittest.TestCase):
    def test_sanitizar_reservados_windows_y_longitud(self):
        self.assertEqual(motor._sanitizar("CON.txt"), "_CON.txt")
        self.assertEqual(motor._sanitizar("nul"), "_nul")
        largo = "a" * 250 + ".mp4"
        res = motor._sanitizar(largo)
        self.assertLessEqual(len(res), 200)
        self.assertTrue(res.endswith(".mp4"))

    def test_clave_parts_incluye_id_para_evitar_colision(self):
        d1 = motor.Descarga("http://ejemplo/video.mp4", tempfile.gettempdir(), nombre="video.mp4")
        d2 = motor.Descarga("http://ejemplo/video.mp4", tempfile.gettempdir(), nombre="video.mp4")
        d1.id = "aaa11111"
        d2.id = "bbb22222"
        self.assertNotEqual(d1._ruta_part(0), d2._ruta_part(0))


class TestDescomprimirFixes(unittest.TestCase):
    def test_zip_slip_fail_closed_y_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            # zip corrupto -> fail-closed (True)
            corrupto = os.path.join(tmp, "roto.zip")
            with open(corrupto, "wb") as f:
                f.write(b"no es un zip")
            self.assertTrue(descomprimir._zip_tiene_escape(corrupto))

            # zip con traversal ../ -> True
            malo = os.path.join(tmp, "malo.zip")
            with zipfile.ZipFile(malo, "w") as z:
                z.writestr("../escape.txt", "boom")
            self.assertTrue(descomprimir._zip_tiene_escape(malo))

            # zip con symlink -> True
            sym = os.path.join(tmp, "sym.zip")
            with zipfile.ZipFile(sym, "w") as z:
                zi = zipfile.ZipInfo("enlace")
                zi.external_attr = (0o120777 << 16)
                z.writestr(zi, "/etc/passwd")
            self.assertTrue(descomprimir._zip_tiene_escape(sym))

            # zip limpio -> False
            bueno = os.path.join(tmp, "ok.zip")
            with zipfile.ZipFile(bueno, "w") as z:
                z.writestr("carpeta/hola.txt", "hola")
            self.assertFalse(descomprimir._zip_tiene_escape(bueno))

    def test_extensiones_multiparte(self):
        self.assertTrue(descomprimir.es_comprimido("juego.7z.001"))
        self.assertTrue(descomprimir.es_parte_secundaria("juego.r00"))
        self.assertFalse(descomprimir.es_parte_secundaria("juego.part1.rar"))
        self.assertTrue(descomprimir.es_parte_secundaria("juego.part2.rar"))


class TestTorrentsFixes(unittest.TestCase):
    def test_rechaza_inyeccion_de_flags(self):
        self.assertFalse(torrents.es_torrent("--on-download-complete=calc.exe#.torrent"))
        self.assertFalse(torrents.es_torrent("-d /tmp/foo.torrent"))
        self.assertTrue(torrents.es_torrent("magnet:?xt=urn:btih:1234567890"))
        self.assertTrue(torrents.es_torrent("https://ejemplo.com/archivo.torrent"))


class TestExtractoresJsRegex(unittest.TestCase):
    def test_regex_js_sin_doble_escape_roto(self):
        src_z = inspect.getsource(zonaleros_copia._leer_enlaces_paste)
        self.assertNotIn(r"\\/\\/", src_z)
        src_k = inspect.getsource(karanpc._extraer_urls_dom)
        self.assertNotIn(r"\\/\\/", src_k)


class TestCatalogoEpisodio(unittest.TestCase):
    def test_series_ep_invoca_extraer_ficha_episodio(self):
        with tempfile.TemporaryDirectory() as tmp:
            cat = catalogo.Catalogo(tmp)
            url = "https://www.zona-leros.com/series/episode/demo-1-1"
            cat._progreso["items"][url] = {
                "cat": "series_ep",
                "estado": "pendiente",
                "carpeta": os.path.join(tmp, "series", "demo"),
            }
            llamado = []
            cat._extraer_ficha_episodio = lambda cdp, u, c: (llamado.append(u) or "Ep 1", "")
            cat._extraer_ficha = lambda *a, **kw: self.fail("no debe llamar _extraer_ficha")
            import queue
            cat._procesar_uno(None, url, queue.Queue())
            self.assertEqual(llamado, [url])


class TestServidorFixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        cls.puerto = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_drive_oauth_escapa_xss(self):
        c = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=5)
        try:
            c.request("GET", "/api/drive/oauth?error=%3Cscript%3Ealert(1)%3C/script%3E")
            r = c.getresponse()
            body = r.read().decode("utf-8")
            self.assertEqual(r.status, 200)
            self.assertNotIn("<script>alert(1)</script>", body)
            self.assertIn("&lt;script&gt;", body)
        finally:
            c.close()

    def test_al_completar_llama_drive_tras_completar(self):
        src = inspect.getsource(servidor._al_completar)
        self.assertIn("_drive_tras_completar", src)

    def test_youtube_id_y_validaciones_api(self):
        self.assertEqual(servidor._yt_id_desde_url("https://youtu.be/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(servidor._yt_id_desde_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10"), "dQw4w9WgXcQ")
        self.assertEqual(servidor._yt_id_desde_url("https://www.youtube.com/shorts/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertIsNone(servidor._yt_id_desde_url("https://ejemplo.com/video"))

        c = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=5)
        try:
            headers = {
                "Content-Type": "application/json",
                "X-MiDescargador-Token": servidor.TOKEN_API,
            }
            c.request("POST", "/api/youtube/buscar", json.dumps({"query": ""}), headers)
            r = c.getresponse()
            r.read()
            self.assertEqual(r.status, 400)

            c.request("POST", "/api/youtube/stream", json.dumps({"url": "https://ejemplo.com/no-yt"}), headers)
            r2 = c.getresponse()
            r2.read()
            self.assertEqual(r2.status, 422)
        finally:
            c.close()

    def test_candidatos_ytdlp_prioriza_bin(self):
        cands = servidor._candidatos_ytdlp()
        idx_bin = next(i for i, p in enumerate(cands) if p.endswith(os.path.join("bin", "yt-dlp.exe")))
        idx_venv = next(i for i, p in enumerate(cands) if p.endswith(os.path.join("venv", "Scripts", "yt-dlp.exe")))
        self.assertLess(idx_bin, idx_venv)

    def test_limpiar_chrome_no_bloquea_bind(self):
        src = inspect.getsource(servidor.main)
        idx_srv = src.index("ThreadingHTTPServer(")
        idx_limp = src.index("limpiar_chrome_huerfanos")
        self.assertLess(idx_srv, idx_limp)
        self.assertIn("_limpiar_chrome_bg", src)

        import zonaleros_copia
        src_z = inspect.getsource(zonaleros_copia.limpiar_chrome_huerfanos)
        self.assertIn("CreationDate", src_z)

    def test_single_instance_guard_en_electron_main(self):
        ruta = os.path.join(os.path.dirname(os.path.dirname(__file__)), "electron", "main.js")
        with open(ruta, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("const tieneInstanciaUnica = app.requestSingleInstanceLock();", src)
        self.assertIn("if (!tieneInstanciaUnica) return;", src)
        idx_wr = src.index("app.whenReady().then(")
        self.assertIn("if (!tieneInstanciaUnica) return;", src[idx_wr:idx_wr + 260])
        idx_bq = src.index('app.on("before-quit"')
        self.assertIn("if (!tieneInstanciaUnica) return;", src[idx_bq:idx_bq + 100])
        self.assertIn("if (tieneInstanciaUnica && app.isPackaged && !esPortable)", src)

    def test_aplicar_filtro_servidores_reporta_ocultos_sin_mutar(self):
        orig = {
            "titulo": "Pelicula",
            "servidores": [
                {"servidor": "Mega", "hoster": "Mega", "enlaces": [{"url": "https://mega.nz/1"}]},
                {"servidor": "1Fichier", "hoster": "1Fichier", "enlaces": [{"url": "https://1fichier.com/?1"}]},
            ],
        }
        filtrado = servidor._aplicar_filtro_servidores(orig, ["MediaFire", "Rootz"])
        self.assertEqual(filtrado["servidores"], [])
        self.assertEqual(filtrado["filtro_aplicado"], ["MediaFire", "Rootz"])
        self.assertEqual(filtrado["servidores_ocultos"], ["Mega", "1Fichier"])
        self.assertEqual(len(orig["servidores"]), 2)

    def test_zonaleros_filtra_redes_sociales_y_normaliza_hoster(self):
        import zonaleros_copia
        self.assertFalse(zonaleros_copia._es_url_paste_valida(
            "https://www.facebook.com/ZPastenet-100976991408752/"))
        self.assertFalse(zonaleros_copia._es_url_paste_valida("https://x.com/alguien"))
        self.assertFalse(zonaleros_copia._es_url_paste_valida("https://twitter.com/alguien"))
        self.assertFalse(zonaleros_copia._es_url_paste_valida("https://instagram.com/alguien"))
        self.assertFalse(zonaleros_copia._es_url_paste_valida("https://discord.gg/abc"))
        self.assertFalse(zonaleros_copia._es_url_paste_valida("https://zpaste.net/p/123"))
        self.assertTrue(zonaleros_copia._es_url_paste_valida("https://www.mediafire.com/file/abc/peli.rar/file"))
        self.assertTrue(zonaleros_copia._es_url_paste_valida("https://mega.nz/file/abc"))
        self.assertTrue(zonaleros_copia._es_url_paste_valida("https://dropbox.com/s/abc"))

        self.assertEqual(zonaleros_copia._hoster_para_boton("MEDIAFIRE", []), "MediaFire")
        self.assertEqual(zonaleros_copia._hoster_para_boton("MEGAUP", []), "MegaUp")
        self.assertEqual(zonaleros_copia._hoster_para_boton(
            "DESCARGA", [{"url": "https://1fichier.com/?abc"}]), "1Fichier")
        self.assertEqual(zonaleros_copia._hoster_para_boton("ONEDRIVE", []), "OneDrive")

    def test_nombre_corto_url_no_expone_error_en_titulo(self):
        self.assertEqual(
            servidor._nombre_corto_url(
                "https://www.mediafire.com/file/abc123/PTRLSNGRNTO7720_ZL.part1.rar/file"),
            "PTRLSNGRNTO7720_ZL.part1.rar")
        self.assertEqual(
            servidor._nombre_corto_url("https://mega.nz/file/abc"),
            "abc")
        import zonaleros_copia
        self.assertIn("1800", inspect.getsource(zonaleros_copia.limpiar_chrome_huerfanos))

    def test_max_reintentos_error_y_verificador_403(self):
        self.assertEqual(servidor._max_reintentos_error("HTTP Error 404: Not Found"), 0)
        self.assertEqual(servidor._max_reintentos_error("sin rangos: HTTP Error 403: Forbidden"), 1)
        self.assertEqual(servidor._max_reintentos_error("Connection timed out"), servidor.REINTENTOS_MAX)

        orig_res = servidor.hosters.resolver
        orig_prob = servidor._probar_url_directa
        try:
            servidor.hosters.resolver = lambda u: {"url": "https://cdn.ejemplo/archivo.rar"}
            servidor._probar_url_directa = lambda u, cookies=None: {"estado": "caido", "motivo": "HTTP 403 (bloqueado o caído)"}
            d = servidor._verificar_un_enlace_detalle("https://www.mediafire.com/file/abc/archivo.rar/file")
            self.assertEqual(d["estado"], "caido")
            self.assertIn("403", d["motivo"])

            servidor._probar_url_directa = lambda u, cookies=None: {"estado": "activo", "motivo": ""}
            d_ok = servidor._verificar_un_enlace_detalle("https://www.mediafire.com/file/abc/archivo.rar/file")
            self.assertEqual(d_ok["estado"], "activo")
        finally:
            servidor.hosters.resolver = orig_res
            servidor._probar_url_directa = orig_prob

        res = servidor._resumir_verificacion({
            "https://a": {"estado": "activo", "motivo": ""},
            "https://b": {"estado": "caido", "motivo": "HTTP 403"},
        })
        self.assertEqual(res["resumen"]["activos"], 1)
        self.assertEqual(res["resumen"]["caidos"], 1)


if __name__ == "__main__":
    unittest.main()
