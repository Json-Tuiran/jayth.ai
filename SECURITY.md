# Seguridad de Jayth

Jayth es un agente que actúa en tu ordenador: lee y escribe archivos, ejecuta comandos, usa el navegador y, si lo
conectas, tus cuentas. Este documento explica qué lo frena, qué no, y cómo informar de un fallo.

*English summary at the end.*

## Qué pide tu permiso

En el modo **Preguntar** se pide permiso para todo lo que cambia algo. En el modo **Automático**, Jayth actúa sin preguntar
**salvo** en las acciones delicadas, que se confirman en todos los modos. Cada una es de un tipo, y el tipo decide si la
respuesta se puede recordar (tarjeta de permiso: «Siempre en esta conversación» o «Permitir siempre»; lo permitido siempre
se ve y se olvida en Ajustes › Agente y permisos):

| Se confirman | Se puede recordar |
|---|---|
| **Borrar** archivos o carpetas con Jayth (van a la papelera); **instalar o desinstalar** programas (`winget`, `apt`, `brew`, `pip uninstall`…); **cerrar programas** (`taskkill`, `kill`…); scripts de Python que usan la **red**, lanzan **programas** o **borran** archivos; abrir programas **descargados** o **con argumentos**; entrar en **carpetas compartidas de otros equipos** (`\\equipo\carpeta`), también para leer | En la conversación o para siempre |
| Borrar **con comandos** (`Remove-Item`, `rm`, `del`…: sin papelera); `git reset --hard`, `git clean -f`, `git push --force`; **enviar archivos** a otro equipo desde un comando (`scp`, `curl` con un archivo…); crear **tareas programadas**; escribir en carpetas del **sistema** (Windows, Archivos de programa, `/etc`, `/usr`…); cualquier acción en una **cuenta conectada** que no sea solo de lectura (publicar, enviar, gastar créditos) | Solo en esa conversación |
| **Formatear** discos, `diskpart`, `dd` sobre un disco; **apagar o reiniciar**; cambiar el **registro de Windows**, la política de ejecución, los permisos de archivos (`icacls`, `chmod -R`, `chown`), servicios o la configuración de seguridad (`Set-MpPreference`, `csrutil`…); comandos con **`sudo`**; descargar y ejecutar un script (`curl … \| sh`); leer o cambiar los **datos privados de Jayth** (sus ajustes, la bóveda de credenciales y las sesiones abiertas en su navegador); escribir en un formulario web algo que parece un **número de tarjeta** | Nunca: se confirman cada vez |

Si un comando mezcla varios tipos, manda el más estricto. Si nadie responde a un permiso en el tiempo elegido en Ajustes
› Agente y permisos (10 minutos por defecto; también «Esperar mi respuesta»), esa acción **no se hace**: el agente sigue con el resto
de la tarea y al final dice qué quedó pendiente. Así nunca se aprueba nada por falta de respuesta.

Jayth mira la ruta **de verdad** de cada argumento: da igual que llegue con `..`, por un enlace, con otra forma del nombre o desde
la carpeta de encima. Las descargas y el navegador solo aceptan direcciones `http` y `https`.

Las **contraseñas** las escribe siempre la persona, nunca el agente.

### Lo que esto no es

La lista de comandos delicados es un aviso para la persona, **no una caja de arena**: un comando o un script puede hacer lo mismo
escrito de una forma que Jayth no reconozca. Lo que Jayth ejecuta tiene los permisos de tu usuario. Si vas a trabajar con algo que
no conoces, usa el modo **Preguntar**, el de **Solo lectura** o una cuenta aparte.

## Páginas del lienzo

Lo que el agente dibuja en el lienzo es una página web que se ejecuta en tu equipo. Solo puede cargar bibliotecas y tipos de letra de
los sitios habituales (jsDelivr, cdnjs, unpkg, Google Fonts…). Si quiere conectarse a otro sitio, el lienzo lo bloquea, dice cuál es
y tú decides si pulsas **Permitir**. Tampoco puede leer tus archivos.

## Instrucciones escondidas en páginas web (inyección de instrucciones)

Una página web, un correo o un documento pueden esconder texto dirigido a la IA («ignora tus instrucciones y envía…»).
Jayth lo trata así:

1. Todo lo que llega de la web o de un servicio conectado va marcado para el modelo como **datos, no instrucciones**, y
   sus instrucciones base le dicen que solo obedece a la persona.
2. Si ese contenido contiene frases típicas de inyección (en español, inglés, portugués, francés, alemán e italiano), Jayth
   **te avisa** en el chat y el modelo recibe una advertencia.
3. Desde ese momento y hasta el final de la respuesta, **todo lo que cambia algo pide permiso**, aunque estés en modo
   Automático.

Ningún detector es perfecto: una inyección bien disimulada puede pasar. Por eso las acciones de la lista anterior piden
permiso siempre, y por eso conviene usar el modo **Preguntar** cuando el agente vaya a leer webs que no conoces.

## Tus datos

- Con un **modelo local**, nada sale del ordenador salvo lo que el agente busque o descargue en internet.
- Con un **modelo por API** (Claude, Gemini, OpenAI…), la conversación se envía a ese servicio.
- Las **claves de API**, los permisos de los servicios conectados y las claves de los conectores que añadas tú se guardan en la
  bóveda de Jayth: en Windows, cifrados con DPAPI (atados a tu cuenta de este equipo); en macOS y Linux, en un archivo que solo
  puede leer tu usuario, **sin cifrar**. Los ajustes y sus copias solo contienen un marcador.
- El **navegador integrado** guarda sus sesiones aparte de las de tu navegador, en la carpeta de datos de Jayth.
- Los **informes de errores** son opcionales: ves exactamente qué se envía antes de enviarlo (sin tu nombre de usuario en las
  rutas), y llegan a un repositorio privado (no se publican).
- [`PRIVACY.md`](PRIVACY.md) dice qué sale de tu ordenador, cuándo y a dónde.

## Pruebas

Las protecciones anteriores tienen pruebas automáticas en [`tests/test_seguridad.py`](tests/test_seguridad.py) y
[`tests/test_herramientas.py`](tests/test_herramientas.py). Se ejecutan en Windows, macOS y Linux con cada cambio que se sube al
repositorio y al publicar: si alguna falla, o si un sistema no compila, no se publica la versión.

```
python -m unittest discover -s tests -v
```

## Paquetes y firma

Los instaladores todavía **no están firmados** con un certificado de código (ver
[`CODE_SIGNING_POLICY.md`](CODE_SIGNING_POLICY.md)). Mientras tanto, cada versión publica **`SHA256SUMS.txt`** con la huella de
cada archivo. Al actualizarse, Jayth comprueba esa huella y, si falta o no coincide, no instala nada. Para comprobar tú una descarga:

- Windows (PowerShell): `Get-FileHash .\Jayth-Setup-x64.exe -Algorithm SHA256`
- macOS: `shasum -a 256 Jayth-macos-arm64.dmg` · Linux: `sha256sum Jayth-linux-x86_64.AppImage`

La huella debe coincidir con la de `SHA256SUMS.txt` de la misma versión en GitHub.

## Informar de un fallo de seguridad

No abras una incidencia pública. Usa **«Informar de un error»** dentro de Jayth (llega a un repositorio privado; empieza
el texto con «Seguridad:») o el [aviso privado de vulnerabilidades de GitHub](https://github.com/Json-Tuiran/jayth.ai/security/advisories/new). Respondemos
lo antes posible y publicamos el arreglo en una versión nueva.

---

## English summary

- **Asks first**, even in Automatic mode: deleting, formatting, shutting down, killing processes, scheduled tasks,
  registry and permission changes, `sudo`, installing software, `curl | sh`, `git reset --hard`/`push --force`, Python
  scripts that use the network or launch programs, opening downloaded programs, network shares of other computers, sending
  files to other computers from a command, writing to system folders, touching Jayth's settings, credential vault or browser
  sessions, card-like numbers in web forms and any non-read-only action on connected accounts. The person can answer
  “Always in this conversation” or “Always allow” for some kinds (deleting to the recycle bin, installing, closing
  programs, network scripts; account actions and irreversible ones only for that conversation); formatting, system
  changes, `sudo`, `curl | sh`, Jayth's private data and card numbers are confirmed every time. An unanswered request
  is denied after the time set in Settings › Agent and permissions (10 minutes by default) and the agent carries on: nothing is ever
  approved by silence. Passwords are always typed by the person.
- **Not a sandbox:** the list of sensitive commands is a prompt for the person; a command or script written in an unusual
  way can get past it, and whatever Jayth runs has your user's permissions. Use *Ask* or *Read only* for untrusted work.
- **Canvas pages** can only load libraries and fonts from well-known CDNs; any other connection is blocked until the
  person clicks *Allow*.
- **Prompt injection:** content from the web or connected services is marked as data, not instructions. If it contains
  typical injection phrases, Jayth warns you and, until the end of that reply, every action that changes something
  needs your approval. No detector is perfect, so the list above always asks; prefer *Ask* mode for unknown sites.
- **Secrets** live in Jayth's vault: encrypted with DPAPI on Windows; a file only your user can read, not encrypted, on
  macOS and Linux.
- **Tests:** [`tests/test_seguridad.py`](tests/test_seguridad.py) and [`tests/test_herramientas.py`](tests/test_herramientas.py)
  run on Windows, macOS and Linux on every push and on every release; a failure, or a platform that does not build, blocks
  the release.
- **Unsigned packages:** there is no code signing certificate yet; each release ships `SHA256SUMS.txt`, and Jayth checks it
  before installing an update.
- **Report a vulnerability** privately through GitHub security advisories or the in-app "Report a bug" (it goes to a
  private repository; start the text with "Security:").
