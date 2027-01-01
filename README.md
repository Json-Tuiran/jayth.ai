<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/logotipo-fondo-oscuro.svg">
    <img src="docs/img/logotipo-fondo-claro.svg" width="340" alt="Jayth">
  </picture>
</h1>

**Tu agente de IA gratis, en tu ordenador.** Le encargas algo y lo hace, no solo te lo explica:

- «Analiza las ventas de estos Excel y hazme un informe en Word con gráficos.»
- «Prepara un anuncio en vídeo para mi negocio, con mi voz y música de fondo.»
- «Crea un programa que controle el inventario y comprueba que funciona.»

Funciona en **Windows, macOS y Linux**, con una IA **en tu propio equipo** (sin internet y sin pagar) o con una **en la nube**,
también gratis. Tú decides cuánta libertad le das, y lo delicado siempre te lo pregunta.

Creado por **Ing. Jeison Tuiran** · Software libre con licencia [GPL-3.0](LICENSE) · [Política de marca](MARCA.md)

> **La rapidez depende de tu equipo.** El modelo de IA lee y escribe con tu procesador o tu tarjeta gráfica: en un
> portátil sin gráfica funciona, con modelos pequeños y más despacio; con una gráfica o un Mac con chip Apple va varias
> veces más rápido y admite modelos más capaces. Sin gráfica, también puedes usar una **IA gratis en la nube**, rápida en
> cualquier equipo. Mínimo: 4 núcleos, 8 GB de RAM (16 recomendados) y unos 10 GB libres.
> Detalles en **[Qué equipo necesito](#qué-equipo-necesito)**.

**Español** · [English](README.en.md)

<p align="center"><img src="docs/img/demo_es.gif" width="860"
  alt="Jayth crea una calculadora en Python: piensa, cuenta lo que hace, escribe el archivo, lo abre, lo comprueba con una captura y responde"></p>

## ⬇️ Descargar

| Sistema | Descarga directa (última versión) |
|---|---|
| **Windows 10/11** (64 bits) | **[Instalador (.exe)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-Setup-x64.exe)** · [Versión portátil (.zip)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-windows-x64-portable.zip) |
| **macOS** con chip Apple (M1 o posterior) | **[Jayth para Apple Silicon (.dmg)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-macos-arm64.dmg)** |
| **macOS** con Intel | **[Jayth para Intel (.dmg)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-macos-x64.dmg)** |
| **Linux** (x86_64) | **[AppImage](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-linux-x86_64.AppImage)** · [Comprimido (.tar.gz)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-linux-x86_64.tar.gz) |

Cada enlace baja directamente la última versión para ese sistema. Todas las versiones y sus notas están en
**[Releases](https://github.com/Json-Tuiran/jayth.ai/releases)**. Instrucciones en [Descargar e instalar](#descargar-e-instalar).
[Code signing policy](CODE_SIGNING_POLICY.md) · [Privacidad](CODE_SIGNING_POLICY.md#privacidad)

## Qué hace

**Crea cosas terminadas, no solo texto**

- **Documentos y webs:** Word, Excel, PowerPoint, PDF y páginas web, que ves y editas en el lienzo junto a la conversación.
- **Imágenes:** fotos, ilustraciones, logotipos o portadas, con modelos de licencia libre en tu equipo.
- **Voz:** te lee las respuestas y crea locuciones en 8 idiomas. También con **tu propia voz**, a partir de una grabación corta.
- **Música:** canciones con letra o fondos instrumentales, generados en tu equipo.
- **Vídeo:** monta un MP4 con sus imágenes, su voz, su música y sus subtítulos, en horizontal, vertical o cuadrado.
- **Transcripción:** convierte reuniones, entrevistas y notas de voz en texto con marcas de tiempo o subtítulos.
- **Programas:** escribe el código, lo ejecuta, lee los errores y lo corrige. Para proyectos tienes **Jayth Code**: explorador,
  editor, terminal y cambios de Git.

**Trabaja como tú, a la vista**

- **Usa tus programas:** lee los botones y campos de cualquier programa, hace clic, escribe y maneja ventanas.
- **Usa la web:** tiene un navegador propio que ves en todo momento; puedes intervenir cuando quieras.
- **Revisa cientos de documentos** (contratos, facturas, pedidos) y deja un Excel con cada dato y la frase de donde sale.
- **Cuentas con tus tablas:** cruza y suma Excel y CSV; la cuenta la hace Jayth leyendo los archivos, no el modelo.
- **Lee tus documentos,** también los PDF escaneados, y busca por significado en las carpetas que elijas.
- **Tus servicios, si quieres:** Gmail, Google Drive, Calendar, Notion, Canva y más, con tu cuenta (inicias sesión en su
  página; Jayth no ve tu contraseña). Enviar, publicar o gastar créditos siempre te lo pregunta.
- **Dictado y tareas programadas:** háblale en vez de escribir, o encárgale algo para cada mañana.

**Con el modelo que quieras**

- **En tu equipo:** descarga modelos desde la app (marca los que caben), sin internet después y sin coste.
- **En la nube:** gratis con Gemini o Groq, o con tu clave de Claude, OpenAI, OpenRouter y otros.
- **En tu propio servidor:** Ollama, LM Studio, Magnitude, vLLM, SGLang o llama.cpp, en tu red o por Tailscale.
- **Del portátil al servidor:** detecta la RAM, el procesador y la gráfica (NVIDIA, AMD, Intel Arc o Apple Silicon) y elige la
  configuración. Los modelos enormes se reparten entre varios ordenadores.
- **Uno para toda la oficina:** un PC potente puede atender a otros Jayth de tu red, protegido con una clave.

**Tú mandas**

- **Eliges cuánta libertad le das:** solo leer, planificar, preguntar o automático. Lo delicado pregunta también en automático.
- **Deshacer:** cualquier cambio de archivos, por acción o por respuesta completa.
- **Nada escondido:** ves cada paso, su razonamiento y las capturas de lo que comprueba, y puedes detenerlo cuando quieras.
- **En tu idioma:** español, inglés, portugués, francés, alemán, italiano, japonés y chino.

<details><summary><b>Detalles técnicos</b></summary>

- **Motores:** llama.cpp (texto, voz y música), stable-diffusion.cpp (imágenes) y faster-whisper (dictado y transcripción), en
  sus compilaciones oficiales para tu equipo (Metal, CUDA, Vulkan o CPU). Las descargas se reanudan y se verifican con SHA-256.
- **Arnés del agente:** herramientas según la tarea, acciones de lectura en paralelo, ayudantes para subtareas, detección de
  bucles, resumen del contexto al llenarse y reparación de llamadas mal formadas. Los límites se deducen de cada modelo.
- **Proyectos:** lee `AGENTS.md`, `JAYTH.md` y `CLAUDE.md`, y recuerda tus preferencias. Añade habilidades `SKILL.md` y
  conectores MCP.
- **Siempre al día:** Jayth se actualiza en segundo plano; sus motores y modelos, solos o cuando tú digas, con vuelta atrás si algo
  falla.

</details>

## Así se ve

**Jayth Code:** explorador con iconos por tipo, vista previa de Markdown, Word, Excel, PowerPoint, PDF e imágenes, y
el agente trabajando en tu proyecto (los archivos que cambia quedan marcados en verde).

<p align="center"><img src="docs/img/code_es.png" width="860" alt="Jayth Code: explorador, README formateado y el agente en el panel derecho"></p>

**Lienzo:** las páginas web, documentos y código que crea, junto a la conversación: tamaños de móvil o escritorio, edición, «Pedir un cambio» y exportar a PDF, Word, HTML o PNG.

<p align="center"><img src="docs/img/lienzo_es.png" width="860" alt="El lienzo muestra la web de una cafetería que acaba de crear el agente"></p>

**Navegador integrado:** el agente abre webs, busca, pulsa y rellena formularios a la vista; tú puedes intervenir cuando quieras.

<p align="center"><img src="docs/img/navegador_es.png" width="860" alt="El agente escribe en el buscador de una tienda con su puntero «Jayth»"></p>

## Descargar e instalar

No hace falta instalar Python ni nada más.

| Sistema | Descarga | Cómo |
|---|---|---|
| Windows 10/11 (64 bits) | [Jayth-Setup-x64.exe](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-Setup-x64.exe) | Ábrelo y sigue el asistente. Se instala para tu usuario, sin permisos de administrador. |
| Windows, sin instalar | [Jayth-windows-x64-portable.zip](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-windows-x64-portable.zip) | Descomprime y abre `Jayth.exe`. Guarda los datos junto al programa (ideal para un USB). |
| Windows, con winget | `winget install JeisonTuiran.Jayth` | Escríbelo en una terminal. Microsoft revisa cada versión, así que la última puede tardar unos días en llegar ahí. |
| macOS Apple Silicon (M1 o posterior) | [Jayth-macos-arm64.dmg](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-macos-arm64.dmg) | Abre el `.dmg` y arrastra Jayth a Aplicaciones. |
| macOS Intel | [Jayth-macos-x64.dmg](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-macos-x64.dmg) | Igual que el anterior. |
| Linux x86_64 | [Jayth-linux-x86_64.AppImage](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-linux-x86_64.AppImage) | `chmod +x Jayth-*.AppImage` y ábrelo. También hay un [`.tar.gz`](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-linux-x86_64.tar.gz). |

¿No sabes si tu Mac es Apple Silicon o Intel? Menú Apple → *Acerca de este Mac*: si pone «Chip Apple M…» es Apple Silicon.

En el primer arranque, un **asistente** detecta tu hardware, descarga el motor y el modelo (con reanudación y
verificación SHA-256) y deja todo configurado.

> Los paquetes todavía no están firmados con un certificado de código. **Windows:** si aparece
> «Windows protegió su PC», pulsa *Más información → Ejecutar de todas formas*. **macOS:** la primera vez, clic derecho
> sobre Jayth → *Abrir* (o *Ajustes del Sistema → Privacidad y seguridad → Abrir igualmente*).
>
> **Comprobar la descarga:** cada versión publica `SHA256SUMS.txt` con la huella de cada archivo. En Windows:
> `Get-FileHash .\Jayth-Setup-x64.exe -Algorithm SHA256`; en macOS, `shasum -a 256 archivo`; en Linux, `sha256sum archivo`.
> La huella debe coincidir con la de `SHA256SUMS.txt` de esa versión.

¿Es la primera vez que usas algo así? Lee **[Primeros pasos](docs/primeros-pasos.md)**: una guía corta, sin tecnicismos.

## Qué funciona en cada sistema

| | Windows 10/11 | macOS 14.4+ | Linux X11 | Linux Wayland |
|---|---|---|---|---|
| Chat, Jayth Code, lienzo, navegador, documentos, imágenes, voz | ✅ | ✅ | ✅ | ✅ |
| Modelos locales en CPU | ✅ | ✅ | ✅ | ✅ |
| Aceleración con gráfica | NVIDIA (CUDA), AMD/Intel Arc (Vulkan) | Metal (Apple Silicon) | NVIDIA, Vulkan | NVIDIA, Vulkan |
| Capturas de pantalla | ✅ | ✅ (permiso «Grabación de pantalla») | ✅ | ✅ con `grim`, `gnome-screenshot` o `spectacle` |
| Leer y pulsar botones de otros programas (accesibilidad) | ✅ UI Automation | ✅ (permiso «Accesibilidad») | ✅ AT-SPI | ✅ AT-SPI |
| Ratón y teclado | ✅ | ✅ (permiso «Accesibilidad») | ✅ | ✅ con `dotool` o `ydotool` |
| Listar y manejar ventanas | ✅ | ✅ | ✅ con `wmctrl` o `xdotool` | Sway, Hyprland y KDE (`kdotool`); en GNOME no |
| Actualizaciones automáticas | ✅ (parches pequeños) | ✅ | ✅ (AppImage) | ✅ (AppImage) |

En Linux, Jayth avisa de qué instalar si falta alguna de esas utilidades.

## Velocidad medida

Medida en un portátil normal: **Intel Core i5-8250U (4 núcleos, 2018), 20 GB de RAM, sin tarjeta gráfica**.
«Lee» es lo rápido que procesa lo que le das (el mensaje, los archivos); «escribe», lo rápido que responde.

| Modelo | Tamaño | Lee | Escribe |
|---|---|---|---|
| Gemma 4 E4B (Q4) | 3,9 GB | 22 tokens/s | 4,9 tokens/s (≈ 3–4 palabras por segundo) |
| Qwen3.8 27B (IQ4_XS) | 14,3 GB | — | 0,7 tokens/s en texto; ≈ 1 token/s al reescribir código con la aceleración por n-gramas |
| FLUX.2 [klein] 4B (imagen de 512 px) | — | — | unos 11 minutos por imagen |

Jayth usa **llama.cpp** por dentro, así que con el mismo modelo y los mismos hilos va **igual de rápido que llama.cpp**
(las cifras de Gemma son de `llama-bench`, el medidor de llama.cpp). Ollama también usa llama.cpp, así que debería ir
parecido; no lo hemos medido. Con una tarjeta gráfica o un Mac con Apple Silicon, todo va varias veces más rápido.
**Optimizar para este equipo** (Ajustes › Rendimiento) mide tu equipo y elige los hilos y la aceleración más rápidos.

### Desde el código (para desarrollar)

Con Python 3.10+:

```bash
git clone https://github.com/Json-Tuiran/jayth.ai.git
cd jayth.ai
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

En Windows también puedes usar el instalador desde el código (PowerShell, sin permisos de administrador):

```powershell
irm https://raw.githubusercontent.com/Json-Tuiran/jayth.ai/main/install.ps1 | iex
```

## Uso

| Parte | Para qué |
|---|---|
| Conversaciones (panel izquierdo) | Historial guardado; clic derecho para renombrar o borrar |
| Modelo | Encender/apagar el motor; **Gestionar modelos…** para añadir, cambiar o borrar modelos |
| Permisos | Solo lectura · Planificar · Preguntar · Editar archivos · Automático (de fábrica) |
| Chat | El agente cuenta lo que va haciendo; cada acción es una línea con su icono que se despliega para ver el comando o el cambio exacto y su resultado |
| Navegador de Jayth (botón del globo) | Webs que el agente usa a la vista: buscar, pulsar, rellenar formularios (las contraseñas las escribes tú) |

**Modos de permiso:** las acciones delicadas (borrar, instalar, cerrar programas, scripts que usan la red, actuar en tus
cuentas) piden confirmación, incluso en modo Automático, hasta que respondas «Siempre en esta conversación» o «Permitir
siempre» (lo recordado se puede olvidar en Ajustes › Agente y permisos). Lo grave —formatear, `sudo`, el registro, carpetas del
sistema, los datos privados de Jayth, números de tarjeta— se confirma cada vez. Si dejas a Jayth trabajando solo y nadie
responde a un permiso en 10 minutos (configurable), esa acción no se hace y el agente sigue con lo demás y te lo cuenta
al final. Para abortar el control del ratón al instante, lleva el cursor a la esquina superior izquierda de la pantalla.

## Herramientas del agente

Archivos (leer, escribir, editar, mover, papelera, buscar) · terminal del sistema (PowerShell en Windows, zsh/bash en
macOS y Linux) y procesos en segundo plano · abrir programas/archivos/URLs · documentos e imágenes · web (buscar, leer
páginas, descargar) y navegador integrado · control del PC (capturas de la pantalla o de una ventana, leer los botones y
campos de cualquier programa por accesibilidad, clic, arrastrar, teclado, ventanas, portapapeles) · crear y modificar
imágenes en el propio equipo · voz, música y vídeo · transcribir audio · tareas programadas · ayudantes para subtareas ·
conectores MCP.

La búsqueda web funciona sin configurar nada: usa DuckDuckGo y, si este pide un captcha (la app no se lo salta), Bing. Si lo
prefieres, añade una clave de Brave Search o tu propio SearXNG en Ajustes.

**Control del PC fuera de Windows:**
- **macOS:** concede a Jayth *Grabación de pantalla* y *Accesibilidad* en *Ajustes del Sistema → Privacidad y seguridad*.
- **Linux:** en sesiones X11 solo hace falta `wmctrl` o `xdotool` para listar y enfocar ventanas. En Wayland, el ratón y el
  teclado necesitan `dotool` o `ydotool`; en GNOME no se pueden manejar las ventanas (elige «Ubuntu on Xorg» al iniciar sesión).

## Dónde se guarda todo

| Qué | Windows | macOS | Linux |
|---|---|---|---|
| Ajustes, conversaciones, motor y modelos | `%LOCALAPPDATA%\Jayth` | `~/Library/Application Support/Jayth` | `~/.local/share/jayth` |
| Carpeta de trabajo del agente | `Documentos\Jayth` | `~/Documents/Jayth` | `~/Documentos/Jayth` (o `~/Documents`) |

La carpeta de modelos y la de trabajo se pueden cambiar en Ajustes. **Modo portátil:** un archivo `portable.txt` junto al
programa hace que todo se guarde en `userdata/` a su lado.

## Desinstalar

- **Windows:** *Configuración → Aplicaciones → Jayth → Desinstalar* (o `uninstall.ps1` si lo instalaste desde el código).
- **macOS:** arrastra Jayth a la Papelera.
- **Linux:** borra el `.AppImage`.

Tus datos y modelos no se borran al desinstalar; están en las carpetas de la tabla anterior.

## Requisitos

Windows 10/11 (64 bits), macOS 14.4 o posterior, o una distribución Linux de 64 bits con glibc 2.35+ (Ubuntu 22.04,
Debian 12, Fedora 36 o posteriores). La memoria necesaria depende del modelo: el asistente indica qué cuantizaciones
caben. Con GPU NVIDIA el modelo se reparte automáticamente entre la VRAM y la RAM; en los Mac con Apple Silicon usa la
memoria unificada con Metal.

### Qué equipo necesito

Jayth funciona en casi cualquier ordenador, pero **la rapidez y la soltura del agente dependen del equipo**: el modelo
lee lo que le das (tu mensaje, sus instrucciones, los archivos) y escribe la respuesta con tu procesador o tu tarjeta
gráfica. Con más potencia, respuestas más rápidas y modelos más capaces, que son los que mejor trabajan como agentes.

| Equipo | Qué esperar |
|---|---|
| **Mínimo:** procesador de 4 núcleos (2018 o posterior), 8 GB de RAM (16 recomendados), sin tarjeta gráfica, unos 10 GB libres | Modelos pequeños, como Gemma 4 E4B (unos 4 GB). Lee unos 22 tokens/s y escribe unos 5 (medido, ver [Velocidad medida](#velocidad-medida)). Va bien para tareas cortas y concretas; la primera respuesta de cada conversación puede tardar unos minutos y las tareas largas, bastante más. |
| **Recomendado:** 16 GB de RAM o más y una tarjeta gráfica con 8 GB (NVIDIA, AMD o Intel Arc), o un Mac con chip Apple y 16 GB | Modelos medianos (de unos 8 a 14 mil millones de parámetros), más capaces y varias veces más rápidos. Las gráficas integradas no suelen ayudar. |
| **Ideal:** tarjeta gráfica con 16–24 GB, o Mac con chip Apple y 32 GB o más | Modelos grandes (27–32 mil millones, como Qwen3.8 27B) con respuestas fluidas. Sin gráfica también funcionan, pero muy despacio (menos de 1 token/s en el portátil de prueba). |
| **Sin límites:** estaciones o servidores con mucha RAM (de 256 GB a más de 1 TB) y varias gráficas, un Mac Studio con 192–512 GB, o varios ordenadores juntos | Modelos enormes como Qwen3.5 397B, GLM-5, DeepSeek V4 o Kimi K3 (2,8 billones de parámetros; desde 466 GB en 1 bit). Jayth reparte el modelo entre las gráficas y la RAM, puede repartirlo entre varios equipos de tu red (llama.cpp RPC) y acepta argumentos avanzados del motor: Ajustes › Rendimiento › Equipos grandes y varios ordenadores. |
| **Sin un equipo potente** | Una IA gratis en la nube (Gemini o Groq, con límites diarios) o un servicio de pago (Claude, OpenRouter): rápida en cualquier ordenador; tus mensajes pasan por el servicio. |

El asistente del primer arranque muestra qué modelos caben en tu equipo y su velocidad aproximada, y **Optimizar para
este equipo** (Ajustes › Rendimiento) mide el tuyo y elige la configuración más rápida.

¿Ya tienes tu propio servidor de modelos (llama.cpp, vLLM, SGLang, Ollama, LM Studio o Magnitude) en tu red o por Tailscale?
Conéctalo en **Modelos por API › Otro servidor compatible con OpenAI**: Jayth lo trata como un servidor propio (sin clave
obligatoria y con el esfuerzo de razonamiento que admita).

## Compilar los paquetes

Cada etiqueta `v*` compila y publica automáticamente los paquetes de los tres sistemas
([`.github/workflows/release.yml`](.github/workflows/release.yml)), con copias sin número de versión para los enlaces
fijos de descarga y notas con un enlace por sistema ([`packaging/enlaces_release.sh`](packaging/enlaces_release.sh)):

```bash
git tag v0.2.0
git push origin v0.2.0
```

Para compilar a mano en cada sistema (con `pip install -r requirements.txt pyinstaller`):

| Sistema | Comando | Resultado |
|---|---|---|
| Windows | `powershell -File packaging\windows\build.ps1` | instalador `.exe` (Inno Setup 6) y `.zip` portátil |
| macOS | `bash packaging/macos/build_dmg.sh` | `Jayth.app` y `.dmg` |
| Linux | `bash packaging/linux/build_appimage.sh` | `.AppImage` y `.tar.gz` |

Cada script comprueba el paquete antes de terminar (`Jayth --selftest`).

## Seguridad

Lo que siempre pide permiso (también en modo Automático), cómo se tratan las instrucciones escondidas en páginas web, dónde
se guardan las claves y cómo informar de un fallo: **[SECURITY.md](SECURITY.md)**. Esas protecciones tienen pruebas
automáticas ([`tests/`](tests)) que se ejecutan con cada cambio y en cada compilación.

Qué sale de tu ordenador y cuándo (nada sin que lo pidas; sin cuentas ni estadísticas de uso): **[PRIVACY.md](PRIVACY.md)**.

## Apoyar a Jayth

Jayth es gratis, sin anuncios ni cuentas, y lo mantiene una sola persona. Si te resulta útil:

- dale una ⭐ a este repositorio y cuéntaselo a alguien a quien le pueda servir;
- envía tus ideas y errores desde la app (menú del perfil › **Enviar comentarios…**);
- o haz una aportación, una vez o cada mes, en **[GitHub Sponsors](https://github.com/sponsors/Json-Tuiran)**
  (más formas en [Apoyar a Jayth](https://json-tuiran.github.io/jayth.ai/apoyar.html)).

<!-- patrocinadores:inicio -->
¿Quieres aparecer aquí? Patrocina Jayth con 25 USD al mes en [GitHub Sponsors](https://github.com/sponsors/Json-Tuiran).
<!-- patrocinadores:fin -->

## Licencia y autoría

**Jayth** fue creado por **Ing. Jeison Tuiran**, que conserva los derechos de autor (Copyright (C) 2026 Ing. Jeison Tuiran).

Es software libre con la licencia **[GNU GPL-3.0](LICENSE)**:
- **Puedes** usarlo gratis para lo que quieras, estudiar el código, modificarlo y compartirlo.
- **Si compartes una versión modificada**, tiene que seguir siendo libre: con su código fuente, con la misma licencia
  GPL-3.0 y conservando el aviso de autor. No se puede convertir Jayth, ni una parte de él, en un programa cerrado.
- **El nombre «Jayth», su logotipo y sus iconos** son la marca del proyecto: una versión modificada debe llevar otro
  nombre y otro logo, y no puede presentarse como oficial. Detalles en la [política de marca](MARCA.md).

Las contribuciones al repositorio se aceptan bajo la misma licencia GPL-3.0 y con el
[acuerdo de colaborador](CLA.md). Cómo contribuir: [CONTRIBUTING.md](CONTRIBUTING.md).

**Firma del código — [política de firma](CODE_SIGNING_POLICY.md):** los paquetes todavía se publican sin firmar; cada
versión incluye `SHA256SUMS.txt` para comprobar las descargas. Cuando se active la firma, solo se firmará lo que
compile GitHub Actions y cada versión la aprobará a mano el autor. Detalles, equipo y privacidad en la
[política de firma](CODE_SIGNING_POLICY.md).

## Estructura

```
app.py                  entrada de la app de escritorio
jayth/
  desktop.py            ventana principal (piezas.py: mensajes, tarjetas y caja de escribir)
  chatview.py           cómo se ve el trabajo del agente (actividad, código, comandos y rutas)
  codeview.py           editor y terminal de Jayth Code (explorer.py: explorador; docview.py: vistas previas; cambios.py: Git)
  canvas.py             lienzo · browser.py: navegador integrado que usa el agente
  overlay.py            brillo y puntero del agente mientras controla el equipo
  settings_ui.py        ajustes · wizard.py: asistente y gestor de modelos
  agent.py              bucle del agente (API compatible con OpenAI; claude.py: API nativa de Claude)
  capacidad.py          límites de cada modelo: pasos, salida, imágenes, lecturas en paralelo y ayudantes
  plazas.py             el sitio de cada persona en el motor cuando varias comparten el modelo
  permisos.py           qué acciones piden permiso y por qué
  harness.py            arnés: contexto, memoria, deshacer, procesos, MCP
  tools.py              herramientas (control_posix.py: control del PC en macOS/Linux)
  lectura.py            lectura de documentos, también escaneados · office.py: Word, Excel, PowerPoint y PDF
  conocimiento.py       búsqueda por significado en tus carpetas
  voice.py / habla.py   dictado, transcripción y voces (voces.py) · qué se lee en voz alta y cómo
  imagegen.py           imágenes · musica.py: música · video.py: montaje de vídeos
  schedule.py           tareas programadas
  core.py               ajustes, conversaciones y proceso del motor
  provision.py          descargas (llama.cpp y Hugging Face)
  componentes.py        versiones de motores, modelos y entornos, con vuelta atrás
  hardware.py           detección de hardware y recomendaciones
  osys.py               todo lo que cambia entre Windows, macOS y Linux
  updater.py            actualizaciones de Jayth y novedades de modelos
  i18n.py / theme.py    idiomas y tema
assets/                 logo, iconos, traducciones (i18n/) y la guía que consulta el agente (guia/)
catalogo/               lista de modelos y versiones que Jayth consulta para ofrecer novedades
tests/                  pruebas automáticas (python -m unittest discover -s tests)
packaging/              PyInstaller (jayth.spec), instalador de Windows, .dmg de macOS y AppImage de Linux
install.ps1 / .bat      instalador desde el código (Windows) · uninstall.ps1
```
