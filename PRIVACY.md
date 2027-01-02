# Privacidad en Jayth

Jayth es un programa de escritorio. **No tiene cuentas, no tiene servidor propio que guarde tus datos y no envía
estadísticas de uso.** Tus conversaciones, archivos, memoria y ajustes se quedan en tu ordenador.

*English summary at the end.*

## Qué sale de tu ordenador, y solo cuando

| Cuándo | A dónde | Qué se envía |
|---|---|---|
| Al buscar una versión nueva de Jayth, de los motores o de los modelos (se puede desactivar en Ajustes) | GitHub y Hugging Face | La petición de la lista publicada. Nada tuyo. |
| Al buscar un modelo por su nombre (Añadir modelo…) | Hugging Face | Lo que escribes en ese buscador, a partir de tres letras. |
| Al descargar un motor, un modelo o un componente | GitHub, Hugging Face y, para convertir modelos o analizar datos, los repositorios de Python (PyPI, PyTorch) | La petición del archivo. Nada tuyo. |
| Cuando algo de internet falla, para saber si es la conexión | Cloudflare, Google, OpenDNS y Hugging Face | Solo se intenta abrir una conexión; no se envía ningún dato. |
| Si usas un **modelo por API** (Claude, OpenAI, Gemini…) | Ese servicio | La conversación, los archivos que el agente lea para responder y las capturas que haga. Se rige por la política de privacidad de ese servicio. |
| Si el agente **busca en internet o abre webs** | DuckDuckGo, Bing, Wikipedia (o Brave o tu propio SearXNG, si los configuras) y las webs que visite | La búsqueda y las peticiones a esas webs, como cualquier navegador. |
| Si una **página del lienzo** usa una biblioteca o un tipo de letra de internet | El sitio que los publica (jsDelivr, cdnjs, Google Fonts…) | La petición del archivo. A cualquier otro sitio, solo si pulsas «Permitir». |
| Si **conectas un servicio** (Gmail, Drive, Notion…) o un conector tuyo | Ese servicio | Lo que el agente lea o haga allí, con el permiso que concediste al conectarlo. Lo que lea llega también al modelo que uses. |
| Si eliges las **voces de Microsoft Azure** para leer en voz alta (Ajustes › Voz) | Microsoft (Azure Speech), con tu clave | El texto que se lee en voz alta. Las voces naturales de tu equipo (Kokoro) y las del sistema no envían nada. |
| Si **prestas este equipo** a otro Jayth (Ajustes › Rendimiento) | El equipo de tu red que lo use | Los datos del modelo que ese equipo le pide calcular. La conexión no lleva contraseña: solo en redes de confianza. |
| Si **compartes el modelo** con tus otros equipos (Ajustes › Rendimiento) | De los otros equipos al tuyo | Las conversaciones de quien lo use llegan a este equipo para responderlas; Jayth no las guarda. Pide una clave, pero dentro de tu red viajan sin cifrar: solo en redes de confianza. |
| Si **envías un comentario o un informe de error** | Un repositorio privado del autor (a través de un servicio de Cloudflare) | Solo el texto que ves antes de enviarlo. Nunca se envía nada sin tu clic. |

Con un **modelo local** y sin pedir búsquedas en internet, Jayth funciona sin conexión y nada de tu trabajo sale del
equipo.

## La página web

La web de Jayth (https://json-tuiran.github.io/jayth.ai/) no usa cookies ni guarda nada en tu navegador. Lleva un contador
propio, sin empresas de estadísticas, que solo suma por día: visitas a cada página, descargas de cada instalador, el sitio
desde el que se llega (por ejemplo «youtube»), el país y el tipo de sistema. Cada suma va por su lado: no se relacionan entre
sí, no se guarda la dirección IP ni nada que identifique a una persona, y si tu navegador pide no ser rastreado (*Do Not
Track* o *Global Privacy Control*), tu visita no se suma. El contador funciona en Cloudflare y su código es público:
[`packaging/reportes/worker.js`](packaging/reportes/worker.js). Las páginas las sirve GitHub Pages y las descargas, GitHub,
con sus propias políticas de privacidad.

## Lo que se guarda en tu ordenador

En la carpeta de datos de Jayth (ver «Dónde se guarda todo» en el README): conversaciones, memoria, ajustes, modelos, las
sesiones del navegador integrado y las claves de los servicios. Las claves van en la bóveda de Jayth (cifradas con DPAPI en
Windows; en macOS y Linux, sin cifrar, en un archivo que solo puede leer tu usuario). Puedes borrar todo eso cuando quieras: desinstalar Jayth no lo borra, para que
no pierdas nada por accidente.

## Contacto

Para cualquier duda sobre privacidad: «Hacer una pregunta» dentro de Jayth o una incidencia en
[GitHub](https://github.com/Json-Tuiran/jayth.ai/issues).

---

## English summary

Jayth is a desktop app with **no accounts, no server storing your data and no usage analytics.** Your conversations,
files, memory and settings stay on your computer. Data leaves it only when you use an API model (sent to that provider),
when the agent searches or browses the web, when you connect a service, when you choose the Microsoft Azure voices for
reading aloud (the text read goes to Azure Speech with your key; the local Kokoro and system voices send nothing), when you share
this computer's model (the other computers on your network send it their conversations, protected by a key but not encrypted), when a
canvas page loads a library or font from a well-known CDN (any other site only if you click *Allow*), when it checks for updates
or downloads engines, models or components (GitHub, Hugging Face, PyPI, PyTorch; nothing personal), when you search for a
model by name (what you type in that box goes to Hugging Face), when something online fails
and it checks whether the connection works (it opens a connection to Cloudflare, Google, OpenDNS or Hugging Face and sends
nothing), or when you send feedback or a bug report (only the text you see, to the
author's private repository, never without your click). With a local model and no web searches, nothing about your
work leaves the computer. Keys are stored in Jayth's vault (DPAPI-encrypted on Windows; a user-only, unencrypted file on macOS/Linux).

### Website

The Jayth website uses no cookies and stores nothing in your browser. It has its own counter, with no analytics company involved,
that only adds up per day: visits to each page, downloads of each installer, the site people come from (for example “youtube”),
the country and the type of system. Each total is kept separately and they are never linked together; no IP address or anything
that identifies a person is stored, and if your browser asks not to be tracked (Do Not Track or Global Privacy Control), your
visit is not counted. The counter runs on Cloudflare and its code is public:
[`packaging/reportes/worker.js`](packaging/reportes/worker.js). GitHub Pages serves the pages and GitHub serves the downloads,
under their own privacy policies.
