# ⬇ MiDescargador

Un gestor de descargas **gratis, sin anuncios, sin límites y sin registrarse**,
hecho a medida: descarga **segmentada en N conexiones paralelas** (como IDM,
pero nuestro), con reanudación, pausa, y soporte de **videos, torrents y
hosters** vía yt-dlp/aria2c. Incluye una **extensión de Chrome** que pone un
botón de descarga sobre cada video de la página.

Todo pasa **en tu propia computadora**: sin telemetría, sin datos enviados a
ningún sitio, sin publicidad.

---

## 🧑‍💻 Para usuarios

### Descargar e instalar (Windows)

1. Ve a la pestaña **[Releases](https://github.com/construacero-sistemas/Midescargador/releases)** de este repositorio y baja el archivo
   `MiDescargador-Setup-X.Y.Z.exe` (el instalador).
2. **Doble clic** en el instalador y sigue los pasos (elige la carpeta donde
   quieras instalarlo).
3. La app se abre sola con su panel. Pega un enlace arriba y pulsa
   **Descargar**. Eso es todo.

> Windows puede mostrar un aviso azul la primera vez (el programa no está
> firmado): pulsa **Más información → Ejecutar de todas formas**. Es normal.
> También hay una versión **portable** (`...-portable.exe`) que no necesita
> instalación.

### La extensión de Chrome (botón de descarga sobre los videos)

1. Abre la app y ve a **Información → Extensión de Chrome**.
2. Pulsa **«Abrir carpeta de la extensión»** (se abre en el explorador).
3. En Chrome, abre `chrome://extensions`, activa **Modo de desarrollador**
   (arriba a la derecha) y pulsa **«Cargar descomprimida»**, eligiendo esa
   carpeta.
4. Listo. Al **pasar el ratón sobre un video** (YouTube, TikTok, Instagram,
   Twitch…) aparece una pequeña pestaña **⬇ Descargar**. Al pulsarla se
   consultan las **resoluciones disponibles** (240p, 360p, 720p, 1080p… y solo
   audio) y puedes elegir la que quieras.

> La extensión está instalada para siempre en tu Chrome. Si Chrome la
> desactiva sola, vuelve a pulsar «Cargar descomprimida» con la misma carpeta.

### Qué puedes descargar

- **Archivos directos**: cualquier enlace HTTP/HTTPS a un archivo.
- **Videos y audio**: YouTube, TikTok, Instagram, Facebook, Twitter/X, Twitch, Vimeo,
  SoundCloud… (se fusionan video + audio en un solo archivo mediante yt-dlp y ffmpeg).
- **Servidores y hosters**: MediaFire, Mega, Rootz, 1Fichier, MegaUp, GoFile y más.
- **Torrents**: enlaces `magnet:` y archivos `.torrent` (descarga BitTorrent mediante aria2c).
- **Extracción de enlaces**: pega la URL de páginas con múltiples mirrors o servidores y pulsa
  «Extraer enlaces de descarga» para obtenerlos todos automáticamente. Sitios soportados:
  - **ZonaLeros** (`zona-leros.com`) — series, episodios y juegos, con selección de temporadas
    y servidores antes de resolver, y descarga automática de una vez configurable
    (ver «ZonaLeros: servidores configurados y descarga de una vez» más abajo).
  - **PiviGames** (`pivigames.lat`) — juegos.
  - **KaranPC** (`karanpc.com`) — programas; pega la URL del **post individual** del software
    (no el índice `/posts/`). Resuelve también enlaces intermedios como GloTorrents.

### ZonaLeros: servidores configurados y descarga de una vez

Pega un enlace de **ZonaLeros** (`zona-leros.com`) y la app sigue tu
configuración: decides qué servidores usar y, si quieres, ni siquiera
tienes que pulsar otro botón. Todo se arma en **Configuración → tarjeta
ZonaLeros**:

- **Servidores**: casillas con los servidores soportados (MediaFire, Mega,
  GoFile, Rootz, 1Fichier, MegaUp, Fireload, más la entrada genérica
  «Servidor por confirmar»). Si no marcas ninguno se usan
  **todos**; si marcas, solo se resuelven y listan los elegidos. En series,
  el panel de temporadas y capítulos te llega con esos servidores ya
  preseleccionados (puedes quitarlos de la selección igual que siempre).
- **Descarga automática**: activada, el flujo de extracción termina
  encolando la descarga él solo:
  - **Juegos y películas**: al pulsar «Extraer enlaces de descarga» se
    encola el mejor servidor de la página según el orden de tu lista de
    servidores (sin configurar, prefiere MediaFire y después Rootz). Si el
    archivo es multiparte, se encolan todas sus partes juntas.
  - **Series**: primero eliges temporadas y capítulos; al pulsar
    «Resolver selección» se extrae cada episodio con tus servidores y se
    encola el mejor de cada uno. Si un episodio falla, los demás siguen y
    el panel muestra los fallidos con un botón **Reintentar**.

  Al terminar verás el aviso verde «Descarga automática: N archivos en
  cola» y la cola de descargas refrescada con las tarjetas al instante. Lo
  encolado se comporta como cualquier descarga del panel: pausa, reintentos
  automáticos y descompresión automática si la tienes activada.

La configuración se guarda con el resto de tus preferencias y nunca sale de
tu computadora. PiviGames y KaranPC no cambian: esta configuración solo
afecta a ZonaLeros.

### Auto-actualización

La **versión instalada** se actualiza sola: al arrancar, al abrir o restaurar la ventana
(y como mucho cada 30 min en cada apertura, más un chequeo cada 4 horas) consulta los
releases, avisa cuando hay versión nueva, la descarga en segundo plano (con watchdog
de descarga congelada y reintentos) y al reiniciar instala y vuelve a abrir la app.
Tus datos (config, logs, descargas) viven fuera de la carpeta de la app y nunca se tocan.

El **portable** no puede auto-actualizarse; baja la versión nueva a mano.

### Apoyar el proyecto (donaciones)

MiDescargador es gratis, sin anuncios y sin telemetría. Si te es útil y querés
que siga mejorando, podés invitarme un café con una donación voluntaria por
PayPal (botón de donación en la app, Información → Apoyar el proyecto):

[![Donar con PayPal](https://img.shields.io/badge/Donar-PayPal-00457C?logo=paypal&logoColor=white)](https://www.paypal.com/donate/?hosted_button_id=MA97UAYFK7JSC)

### Reportar un problema

Abre un **Issue** en este repositorio usando la plantilla de reporte
(aparece sola al pulsar *New issue*): la **versión** que usas (se ve en
Configuración → Actualizaciones), **qué hiciste**, **qué esperabas** y
**qué pasó** (con el texto del error, si aparece).

Para saber cómo reportar bien o cómo colaborar con código, leé
[CONTRIBUTING.md](CONTRIBUTING.md).

---

## 🛠️ Para desarrolladores

### Arrancar desde el código (sin compilar)

1. **Doble clic en `Iniciar.bat`** — abre el panel en el navegador
   (http://127.0.0.1:17890) y enciende el servidor local.
2. Pega un enlace en el panel y pulsa **Descargar**. Eso es todo.

La primera vez, `Iniciar.bat` prepara todo lo necesario (Python, yt-dlp,
ffmpeg) automáticamente. No se instala nada en el sistema: todo vive en esta
carpeta.

### Cómo funciona el motor por dentro

- **HEAD** para descubrir tamaño y si el servidor soporta rangos.
- Si soporta (`Accept-Ranges: bytes`): parte el archivo en N pedazos y baja
  cada uno **en paralelo** con cabeceras `Range: bytes=...-...`.
- **Reanudación**: si interrumpes, los pedazos `.part` se conservan y la
  próxima vez continúa desde donde iba.
- **Pausa / Reanudar / Cancelar** por descarga desde el panel.
- **Reintentos con backoff**: si un pedazo falla, espera y vuelve a intentarlo
  (hasta 6 veces por segmento).
- **Scheduler de reintentos automáticos (estilo IDM)**: si la descarga entera
  falla por un error transitorio (red caída, servidor ocupado, timeout), el
  servidor la vuelve a lanzar sola con **backoff exponencial** (30 s → 60 s →
  120 s → 240 s → 480 s, tope 10 min, máximo 5 reintentos). El contador se
  persiste en `cola.json`, así que el ciclo sobrevive al reinicio del servidor.
  El panel muestra un aviso azul con la cuenta regresiva
  ("Reintento automático en Xs (intento N/5)"). Los errores **permanentes**
  (404, formato inexistente, sesión vencida…) **no** se reintentan.
- Si el servidor **no** soporta rangos (o responde 200 ignorando el Range),
  cae automáticamente a una sola conexión con reanudación.
- URLs de **YouTube, TikTok, MediaFire, Instagram, Twitter/X, Twitch, Vimeo,
  SoundCloud**… se enrutan a **yt-dlp** y se fusionan con **ffmpeg** (video +
  audio en un solo archivo).
- **Torrents (magnet y .torrent)**: descarga BitTorrent integrada con
  **aria2c** y soporte de extracción automática de archivos comprimidos al
  finalizar.

### Versión de escritorio (Electron)

La app de escritorio lanza el servidor compilado (`servidor.exe`, hecho con
PyInstaller) y abre el panel en su propia ventana, sin necesitar Chrome.

Para **publicar una versión nueva** (requiere `gh` autenticado), hay dos vías:

**Automática (recomendada)** — un solo comando hace todo: bump de
`electron/package.json` + `extension/manifest.json`, reconstruye el backend
(PyInstaller), el instalador (electron-builder), verifica los artefactos,
commitea, pushea y publica el release:

```bash
node build_mei/release.js [--patch | --minor | --major | X.Y.Z] [--notes "..."]
```

- `--patch`/`--minor`/`--major` incrementan desde la versión actual (por
  defecto `--patch`); también se puede pasar una versión exacta `X.Y.Z`.
- `--dry-run` imprime el plan sin ejecutar nada.
- El bump solo toca las dos líneas de versión; los commits de código van
  aparte, como siempre.

**Manual** (el flujo histórico):

```bash
cd electron
npm run dist                                   # genera Setup + portable + latest.yml
gh release create vX.Y.Z \
  dist/MiDescargador-Setup-X.Y.Z.exe \
  dist/MiDescargador-Setup-X.Y.Z.exe.blockmap \
  dist/MiDescargador-X.Y.Z-portable.exe \
  dist/latest.yml \
  --repo construacero-sistemas/Midescargador --title "MiDescargador X.Y.Z"
```

Para reconstruir el backend desde el código:

```bash
venv/Scripts/pyinstaller.exe --noconfirm --clean --name servidor --onedir --console \
  --distpath backend --workpath build_mei --specpath build_mei \
  --add-binary "venv/Scripts/yt-dlp.exe;venv/Scripts/yt-dlp.exe" \
  --add-binary "bin/ffmpeg.exe;bin/ffmpeg.exe" \
  --add-binary "bin/ffprobe.exe;bin/ffprobe.exe" \
  --add-binary "bin/aria2c.exe;bin/aria2c.exe" \
  --add-data "static;static" servidor.py
# (si los binarios quedan anidados en _internal/bin/<nombre>/<nombre>,
#  subirlos un nivel: mover el .exe a la carpeta de su nombre)
# Los binarios de bin/ vienen de los builds essentials de gyan.dev
# (https://www.gyan.dev/ffmpeg/builds/): ffmpeg.exe y ffprobe.exe del mismo
# paquete (ffprobe es necesario para extraer audio a mp3).
```

### Verificación automática de versiones (workflow de GitHub Actions)

El repositorio tiene un workflow (`.github/workflows/check-versiones.yml`) que
**verifica que las versiones estén sincronizadas antes de cada release**. Se
ejecuta en cada PR, en cada push a `main` y, sobre todo, **cuando se empuja el
tag `vX.Y.Z`**: como `gh release create vX.Y.Z` crea y empuja ese tag, la
verificación se dispara automáticamente en el momento de publicar.

Comprueba tres cosas y falla si alguna no cuadra:

1. **`electron/package.json` ↔ `extension/manifest.json`**: la versión del
   manifest debe coincidir con la de package.json en el mismo commit.
2. **`latest.yml` ↔ `package.json`** (si el archivo existe; está en
   `.gitignore` y solo aparece tras un build local).
3. **Tag `vX.Y.Z` ↔ código**: al empujar un tag `v*`, el número del tag debe
   coincidir con `electron/package.json` y `extension/manifest.json`.

Si el workflow falla en el paso 3 (tag ≠ código), la causa casi siempre es
haber publicado el release sin hacer antes el bump; corrígelo con
`electron/package.json` + `node build_mei/sync-version.js`, vuelve a
committear/pushear y repite el `gh release create` con el tag correcto.

### Estructura del proyecto

```
MiDescargador/
├── Iniciar.bat          ← doble clic para arrancar (panel en el navegador)
├── motor.py             ← motor de descargas segmentadas (solo stdlib)
├── torrents.py          ← torrents: resolver zetrrent + aria2c
├── hosters.py           ← extractores de hosters (MediaFire, GoFile, Drive…)
├── mega.py              ← descargas de Mega (criptografía de claves incluida)
├── zonaleros_copia.py   ← extractor ZonaLeros (series/episodios/juegos, vía Chrome/CDP)
├── pivigames.py         ← extractor PiviGames (juegos)
├── karanpc.py           ← extractor KaranPC (posts de programas)
├── catalogo.py          ← catálogo navegable de series/juegos del sitio
├── cuenta.py            ← sesiones de navegador (cookies para yt-dlp)
├── drive.py             ← subida a Google Drive (OAuth + resumable)
├── descomprimir.py      ← extracción automática de .rar/.zip/.7z al terminar
├── servidor.py          ← servidor local + API REST
├── static/index.html    ← interfaz web (panel)
├── static/seleccion.js  ← lógica del panel selección (temporadas + servidores)
├── tests/               ← pruebas backend (unittest) + empaquetado + API HTTP
├── test_frontend/       ← pruebas del panel (jsdom, importa seleccion.js)
├── scripts/             ← run_tests.js, lint.js, e2e_smoke.py
├── extension/           ← extensión de Chrome (MV3)
│   ├── manifest.json
│   ├── content.js       ← detecta videos, pone el botón
│   ├── background.js    ← respaldo con chrome.downloads
│   └── popup.html
├── bin/ffmpeg.exe       ← ffmpeg estático (fusiona video+audio)
├── bin/ffprobe.exe      ← ffprobe estático (extrae audio a mp3)
├── bin/aria2c.exe       ← motor BitTorrent (magnet y .torrent)
├── backend/servidor/    ← servidor.exe compilado (PyInstaller, usado por Electron)
├── electron/            ← app de escritorio (Electron + electron-builder)
│   ├── main.js          ← lanza el backend y abre la ventana del panel
│   ├── update_logic.js  ← lógica pura del aviso de actualización (testeada)
│   ├── package.json     ← configuración de electron-builder
│   └── dist/            ← instalador + portable
└── venv/                ← Python + yt-dlp (todo local, nada global)
```

### API REST (por si quieres automatizar)

Todas las rutas `/api/*` exigen el header `X-MiDescargador-Token` (salvo las marcadas).
```
POST /api/descargar   {"url", "segmentos"?, "carpeta"?}   → {"id"}
GET  /api/estado                                           → [ {id, nombre, estado, descargado, total, velocidad, eta, ...} ]
GET  /api/version                                           → {nombre, version}
GET  /api/log                                              → últimas líneas de errores.log
GET/POST /api/config                                        → preferencias (organizar, conexiones, drive…)
POST /api/pausar      {"id"}
POST /api/reanudar    {"id"}
POST /api/reintentar  {"id"}
POST /api/cancelar    {"id"}
POST /api/borrar      {"id"}
POST /api/abrir       {"id"}       (abre la carpeta en el explorador)
POST /api/carpeta                  (abre la carpeta de descargas)
POST /api/reproducir  {"id"}       (abre el reproductor integrado o VLC)
POST /api/extraer-audio {"id"}    (extrae el audio a mp3 con ffmpeg)
GET  /api/media/<id>                (sirve el archivo con soporte de Range:
                                     el reproductor integrado del panel; sin token)
GET  /api/token                     (bootstrap de la extensión; solo hosts locales)
POST /api/formatos    {"url"}      (resoluciones disponibles de un video)
POST /api/lote        {"urls": [...]}          (encola varias URLs)
POST /api/verificar-enlaces {"servidores":...} (comprueba si los enlaces siguen activos)

# Extracción de enlaces (ZonaLeros / PiviGames / KaranPC)
POST /api/enlaces/escaneo  {"url"}              → inicia el escaneo de la página
POST /api/enlaces          {"url", "episodios"?, "servidores"?} → resuelve con filtros
GET  /api/enlaces/estado?tid=<id>              → progreso/resultado de la tarea
POST /api/enlaces/escaneo/cancelar {"tid"}
GET  /api/hosters                              → hosters soportados
GET  /api/zonaleros/hosters                    → servidores ZonaLeros configurables

# Catálogo (navegación de series/juegos del sitio)
GET  /api/catalogo                             → estado del catálogo
POST /api/catalogo/iniciar  {"revisar"?}
POST /api/catalogo/pausar
POST /api/catalogo/carpeta

# Sesiones de navegador (cookies para yt-dlp)
GET  /api/sesion                               → estado por plataforma
GET  /api/sesion/perfiles                      → perfiles de Chrome con sesión
POST /api/sesion/iniciar  {"plataforma"}      → abre Chrome para iniciar sesión
POST /api/sesion/exportar {"plataforma"}
POST /api/sesion/borrar   {"plataforma"}

# Google Drive (subir descargas a la nube)
GET  /api/drive/estado                                → {conectado, cuenta} (sin token no)
POST /api/drive/autorizar                             → {url} (consentimiento OAuth)
GET  /api/drive/oauth?code=...                        (callback de Google; solo hosts locales, sin token)
POST /api/drive/desconectar
POST /api/drive/subir      {"id"}    → sube el archivo de esa descarga a Drive
```

### ¿Qué tiene que IDM no tiene? (las mejoras)

| | MiDescargador | IDM |
|---|---|---|
| **Precio** | Gratis, para siempre | ~$25 (prueba de 30 días) |
| **Anuncios / adware** | Cero | El instalador histórico arrastra basura |
| **Límite de prueba / "serial"** | No existe (100% libre) | Exige serial o licencias periódicas |
| **Código** | Abierto (MIT) | Cerrado |
| **Videos (YouTube, TikTok…)** | yt-dlp (miles de sitios, actualizado) | Solo los que IDM soporta |
| **Torrents (magnet / .torrent)** | aria2c integrado para descargas BitTorrent y enlaces magnet | No |
| **Fusión video+audio** | ffmpeg automático | Parcial |
| **Reanudación** | Por segmento (`.part`) | Sí, pero propietaria |
| **Reintentos** | 6 intentos con backoff por segmento | Opaco |
| **Telemetría** | Ninguna, todo local | Envía datos de uso |
| **Multiplataforma** | Windows/macOS/Linux (el motor es stdlib) | Windows |
| **Integrable** | API REST abierta | No |

### Limitaciones honestas

- **DRM** (Netflix, Prime Video, Disney+…) no se puede descargar con ninguna
  herramienta legítima — ni con IDM ni con esta. Eso es protección legal.
- Algunos sitios limitan descargas por IP o exigen sesión; para esos, yt-dlp
  lee las cookies de tu navegador si le pasas `--cookies-from-browser`.
- No todos los servidores dejan usar rangos: los que no, se bajan con una
  sola conexión (igual de confiable, solo menos veloz).
- El proyecto es para uso personal. Respeta los términos de cada sitio y el
  contenido que descargues.

### Trucos rápidos

- **Pegar varias URLs a la vez**: sepáralas con espacios o salto de línea en
  el campo de URL (el panel las encola una por una).
- **Cambiar conexiones**: el campo "Conexiones" va de 1 a 32. 8 es buena
  medida; sube a 16 en conexiones rápidas, baja a 2 si el servidor se queja.
- **Prueba del motor**: `python motor.py --selftest` verifica el motor
  segmentado descargando un archivo local en 4 conexiones y comparando el SHA.
- **Detener todo**: cierra la ventana negra (o Ctrl+C) y `taskkill /F /IM
  python.exe` si algo se quedara colgado.

## Licencia

[MIT](LICENSE) — libre de usar, modificar y compartir.
