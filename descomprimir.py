# -*- coding: utf-8 -*-
"""Descompresión automática tras la descarga.

Usa el WinRAR/UnRAR/7-Zip instalado en el sistema (soportan .rar, .zip, .7z,
.tar, .gz, ...) y contraseñas. Si no hay herramienta externa, extrae .zip
planos con la librería estándar de Python.
"""
import os
import re
import shutil
import stat
import subprocess
import tarfile
import zipfile

_EXT_COMPRIMIDOS = (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2",
                    ".xz", ".tgz", ".tbz2", ".txz", ".001")
_MAX_ENTRADAS_ARCHIVE = 50000
_MAX_BYTES_DESCOMPRIMIDOS = 100 * 1024 * 1024 * 1024  # 100 GB

_RUTA_7Z = None
_RUTA_UNRAR = None
_RUTA_WINRAR = None


def _existe(ruta):
    return bool(ruta) and os.path.exists(ruta)


def _ruta_7z():
    global _RUTA_7Z
    if _RUTA_7Z is not None:
        return _RUTA_7Z if _existe(_RUTA_7Z) else None
    for p in (
        r"C:\Program Files\7-Zip\7z.exe",
        r"C:\Program Files (x86)\7-Zip\7z.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\7-Zip\7z.exe"),
    ):
        if _existe(p):
            _RUTA_7Z = p
            return p
    _RUTA_7Z = shutil.which("7z") or ""
    return _RUTA_7Z or None


def _ruta_unrar():
    global _RUTA_UNRAR
    if _RUTA_UNRAR is not None:
        return _RUTA_UNRAR if _existe(_RUTA_UNRAR) else None
    for p in (
        r"C:\Program Files\WinRAR\UnRAR.exe",
        r"C:\Program Files (x86)\WinRAR\UnRAR.exe",
    ):
        if _existe(p):
            _RUTA_UNRAR = p
            return p
    _RUTA_UNRAR = shutil.which("unrar") or ""
    return _RUTA_UNRAR or None


def _ruta_winrar():
    global _RUTA_WINRAR
    if _RUTA_WINRAR is not None:
        return _RUTA_WINRAR if _existe(_RUTA_WINRAR) else None
    for p in (
        r"C:\Program Files\WinRAR\WinRAR.exe",
        r"C:\Program Files (x86)\WinRAR\WinRAR.exe",
    ):
        if _existe(p):
            _RUTA_WINRAR = p
            return p
    _RUTA_WINRAR = shutil.which("winrar") or ""
    return _RUTA_WINRAR or None


def herramienta_disponible():
    """True si hay alguna herramienta capaz de extraer archivos protegidos."""
    return bool(_ruta_winrar() or _ruta_unrar() or _ruta_7z())


def es_comprimido(nombre):
    """True si el archivo parece un comprimido (por extensión)."""
    n = (nombre or "").lower()
    return n.endswith(_EXT_COMPRIMIDOS)


def es_parte_secundaria(nombre):
    """Partes de CONTINUACIÓN de un conjunto multiparte: no se extraen solas.

    - game.part2.rar, game.part3.rar ...  (solo part1 extrae el conjunto)
    - game.r00, game.r01 ...             (el .rar principal extrae el conjunto)
    - game.001, game.002 ... (excepto .000/.001 inicial)
    El número de parte es el ÚLTIMO antes de la extensión, porque el nombre
    base puede contener "part": game.part1.part2.rar -> parte 2 (secundaria).
    """
    n = (nombre or "").lower()
    base = os.path.splitext(n)[0]
    m = re.search(r"\.part(\d+)$", base)
    if m:
        return int(m.group(1)) > 1
    m = re.search(r"\.r(\d{2,3})$", n)
    if m:
        return True
    m = re.search(r"\.(\d{3})$", n)
    if m and m.group(1) not in ("000", "001"):
        return True
    return False


def _ruta_entrada_es_segura(nombre):
    """True si la ruta de una entrada dentro de un comprimido no escapa."""
    s = (nombre or "").replace("\\", "/")
    if not s:
        return True
    if s.startswith("/") or re.match(r"^[A-Za-z]:", s):
        return False
    if ".." in s.split("/"):
        return False
    return True


def _zip_tiene_escape(ruta_zip):
    """True si el .zip contiene entradas que escapan de la carpeta destino
    (../, rutas absolutas, drives de Windows, symlinks o zip bomb).
    Fail-closed: si el .zip no se puede inspeccionar, se rechaza."""
    try:
        total_bytes = 0
        with zipfile.ZipFile(ruta_zip) as z:
            infos = z.infolist()
            if len(infos) > _MAX_ENTRADAS_ARCHIVE:
                return True
            for info in infos:
                if not _ruta_entrada_es_segura(info.filename):
                    return True
                modo = (info.external_attr >> 16) & 0o170000
                if modo == stat.S_IFLNK:
                    return True
                total_bytes += max(0, info.file_size)
                if total_bytes > _MAX_BYTES_DESCOMPRIMIDOS:
                    return True
    except Exception:
        return True
    return False


def _archivo_externo_tiene_escape(archivo, nombre_lower):
    """Inspecciona .tar*/.rar/.7z antes de extraer para bloquear Zip Slip y symlinks."""
    if nombre_lower.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz")):
        try:
            with tarfile.open(archivo, "r:*") as tf:
                miembros = tf.getmembers()
                if len(miembros) > _MAX_ENTRADAS_ARCHIVE:
                    return True
                total_bytes = 0
                for m in miembros:
                    if not _ruta_entrada_es_segura(m.name) or m.issym() or m.islnk():
                        return True
                    total_bytes += max(0, m.size)
                    if total_bytes > _MAX_BYTES_DESCOMPRIMIDOS:
                        return True
        except Exception:
            return True
        return False
    archivo_abs = os.path.abspath(archivo)
    if nombre_lower.endswith(".rar"):
        unrar = _ruta_unrar()
        if unrar:
            try:
                r = subprocess.run(
                    [unrar, "lb", "-p-", "--", archivo_abs],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=60,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if r.returncode == 0:
                    lineas = r.stdout.splitlines()
                    if len(lineas) > _MAX_ENTRADAS_ARCHIVE:
                        return True
                    for l in lineas:
                        if not _ruta_entrada_es_segura(l.strip()):
                            return True
            except Exception:
                pass
    siete = _ruta_7z()
    if siete and not nombre_lower.endswith(".zip"):
        try:
            r = subprocess.run(
                [siete, "l", "-slt", "-p", "--", archivo_abs],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=60,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0:
                entradas = 0
                for l in r.stdout.splitlines():
                    if l.startswith("Path = "):
                        entradas += 1
                        if entradas > _MAX_ENTRADAS_ARCHIVE:
                            return True
                        p = l[7:].strip()
                        if p != archivo_abs and not _ruta_entrada_es_segura(p):
                            return True
                    elif l.startswith("Symbolic Link = ") and l[16:].strip():
                        return True
        except Exception:
            pass
    return False


def es_multiparte(nombre):
    """True si el archivo forma parte de un conjunto multiparte."""
    n = (nombre or "").lower()
    base = os.path.splitext(n)[0]
    return bool(re.search(r"\.part\d+$", base)) or bool(
        re.search(r"\.r\d{2,3}$", n))


def _destino(archivo):
    """Carpeta de extracción: junto al archivo, con el nombre base limpio.

    game.part1.rar      -> <carpeta>/game
    game.part1.part1.rar -> <carpeta>/game
    game.rar            -> <carpeta>/game
    fotos.tar.gz        -> <carpeta>/fotos
    """
    nombre = os.path.basename(archivo)
    base = nombre
    for ext in (".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz",
                ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"):
        if base.lower().endswith(ext):
            base = base[:-len(ext)]
            break
    # quita los marcadores de parte del final, tantas veces como haya
    while True:
        nuevo = re.sub(r"\.(part\d+|r\d{2,3}|\d{3})$", "", base, flags=re.I)
        if nuevo == base:
            break
        base = nuevo
    base = base.strip() or "extraido"
    return os.path.join(os.path.dirname(archivo), base)


def _clave_contraseña(password, estilo="rar"):
    """Devuelve el flag de contraseña para la CLI; nunca deja prompt interactivo."""
    if not password:
        return ["-p-"] if estilo == "rar" else ["-p"]
    return ["-p" + password]


def _extraer_unrar(archivo, destino, password):
    os.makedirs(destino, exist_ok=True)
    cmd = [_ruta_unrar(), "x", "-y", "-o+"] + _clave_contraseña(password, "rar") + [
        "--", os.path.abspath(archivo), os.path.abspath(destino) + os.sep]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=1800, creationflags=getattr(
                               subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return False, "tiempo de extracción agotado"
    salida = (r.stdout or "") + (r.stderr or "")
    if r.returncode == 0:
        return True, ""
    if r.returncode == 11 or "password" in salida.lower():
        return False, "contraseña incorrecta"
    if "cannot find volume" in salida.lower() or "no files to extract" in salida.lower():
        return False, "faltan partes del archivo (no completaron todas)"
    return False, "error al extraer (código %s)" % r.returncode


def _extraer_winrar(archivo, destino, password):
    os.makedirs(destino, exist_ok=True)
    cmd = [_ruta_winrar(), "x", "-y", "-ibck", "-o+"] + \
        _clave_contraseña(password, "rar") + [
            "--", os.path.abspath(archivo), os.path.abspath(destino) + os.sep]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=1800, creationflags=getattr(
                               subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return False, "tiempo de extracción agotado"
    salida = (r.stdout or "") + (r.stderr or "")
    if r.returncode == 0:
        return True, ""
    if "password" in salida.lower():
        return False, "contraseña incorrecta o archivo protegido"
    return False, "error al extraer (código %s)" % r.returncode


def _extraer_7z(archivo, destino, password):
    os.makedirs(destino, exist_ok=True)
    cmd = [_ruta_7z(), "x", "-y", "-o" + os.path.abspath(destino)] + \
        _clave_contraseña(password, "7z") + ["--", os.path.abspath(archivo)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1800,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return False, "tiempo de extracción agotado"
    if r.returncode == 0:
        return True, ""
    if "password" in ((r.stdout or "") + (r.stderr or "")).lower():
        return False, "contraseña incorrecta"
    return False, "error al extraer (código %s)" % r.returncode


def _extraer_zip_python(archivo, destino, password):
    """Fallback sin herramientas externas: solo .zip SIN contraseña."""
    try:
        with zipfile.ZipFile(archivo) as z:
            if z.testzip() is not None:
                return False, "el .zip está dañado"
            # anti zip-slip: las entradas no pueden escapar de la carpeta
            # destino (../, rutas absolutas o drives de Windows); un .zip
            # malicioso escribiría archivos en cualquier carpeta del usuario
            raiz = os.path.abspath(destino)
            for info in z.infolist():
                nombre = (info.filename or "").replace("\\", "/")
                if not nombre:
                    continue
                if nombre.startswith("/") or re.match(r"^[A-Za-z]:", nombre):
                    return False, ("el .zip contiene rutas absolutas "
                                   "(se cancela la extracción)")
                if ".." in nombre.split("/"):
                    return False, ("el .zip contiene rutas fuera de la "
                                   "carpeta (se cancela la extracción)")
                salida = os.path.abspath(os.path.join(destino, nombre))
                if os.path.commonpath([raiz, salida]) != raiz:
                    return False, ("el .zip contiene rutas fuera de la "
                                   "carpeta (se cancela la extracción)")
            os.makedirs(destino, exist_ok=True)
            z.extractall(destino)
        return True, ""
    except RuntimeError:
        return False, "el .zip está protegido con contraseña (instala WinRAR o 7-Zip)"
    except Exception as e:
        return False, "no se pudo extraer el .zip: %s" % e


def descomprimir(archivo, password=None):
    """Extrae `archivo` a una subcarpeta junto a él.

    Devuelve (ok, mensaje). Corre en el hilo que lo llame (puede tardar
    en archivos grandes); el llamador debe ejecutarlo en segundo plano.
    """
    if not os.path.exists(archivo):
        return False, "el archivo ya no existe"
    nombre = os.path.basename(archivo).lower()
    destino = _destino(archivo)
    # anti zip-slip: rechaza archivos maliciosos ANTES de delegar en cualquier herramienta
    if nombre.endswith(".zip") and _zip_tiene_escape(archivo):
        return False, ("el .zip contiene rutas fuera de la carpeta "
                       "(se cancela la extracción)")
    if not nombre.endswith(".zip") and _archivo_externo_tiene_escape(archivo, nombre):
        return False, ("el archivo comprimido contiene rutas fuera de la carpeta "
                       "(se cancela la extracción)")

    # .zip sin herramienta externa: lo hace Python directamente
    if nombre.endswith(".zip") and not (_ruta_winrar() or _ruta_7z()):
        ok, msg = _extraer_zip_python(archivo, destino, password)
        return ok, ("extraído a " + os.path.basename(destino)) if ok else msg

    if nombre.endswith(".rar"):
        unrar = _ruta_unrar()
        if unrar:
            ok, msg = _extraer_unrar(archivo, destino, password)
            return (ok, ("extraído a " + os.path.basename(destino))
                    if ok else msg)
        winrar = _ruta_winrar()
        if winrar:
            ok, msg = _extraer_winrar(archivo, destino, password)
            return (ok, ("extraído a " + os.path.basename(destino))
                    if ok else msg)
        siete = _ruta_7z()
        if siete:
            ok, msg = _extraer_7z(archivo, destino, password)
            return (ok, ("extraído a " + os.path.basename(destino))
                    if ok else msg)
        return False, "no hay WinRAR/7-Zip instalado para extraer .rar"

    if nombre.endswith(".zip") and not password:
        ok, msg = _extraer_zip_python(archivo, destino, password)
        if ok:
            return True, "extraído a " + os.path.basename(destino)

    winrar = _ruta_winrar()
    if winrar:
        ok, msg = _extraer_winrar(archivo, destino, password)
        return (ok, ("extraído a " + os.path.basename(destino)) if ok else msg)
    siete = _ruta_7z()
    if siete:
        ok, msg = _extraer_7z(archivo, destino, password)
        return (ok, ("extraído a " + os.path.basename(destino)) if ok else msg)
    return False, "no hay herramienta para extraer este formato"
