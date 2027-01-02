# Guía de Jayth

Esta guía describe la versión instalada de Jayth: qué hace cada parte, dónde está y cómo se usa. Los nombres de
botones y menús son los que se ven en la interfaz (en este idioma). Los datos de este equipo (versión, modelo activo,
carpetas, atajos…) se añaden aparte, sacados de la propia app en el momento de consultarla.

## Qué es Jayth

Jayth es una aplicación de escritorio para Windows, macOS y Linux que convierte un modelo de IA local (formato GGUF,
con llama.cpp) en un agente que trabaja en el equipo del usuario: programa, crea y edita archivos, ejecuta comandos,
usa otros programas, navega por la web con su propio navegador y lee y crea documentos de Word, Excel, PowerPoint y
PDF. Todo ocurre en el equipo y funciona sin internet una vez descargado el modelo. El usuario aprueba cada acción
(o le da vía libre en el modo automático). También puede usar modelos por API (OpenAI, Claude, Gemini, Ollama…).
Creado por Ing. Jeison Tuiran. Software libre con licencia GPL-3.0. Web: https://github.com/Json-Tuiran/jayth.ai

## La ventana principal

- **Barra lateral (izquierda):** arriba, el botón ≡ para ocultarla (Ctrl+Shift+S) y el selector **Chat / Code**.
  Debajo, **Nueva conversación** (Ctrl+N), **Buscar en tus conversaciones** (Ctrl+K) y el historial agrupado por fecha
  (Hoy, Ayer, Últimos 7 días…; clic en un grupo para plegarlo). Clic derecho en una conversación: **Renombrar** o
  **Borrar**. Abajo del todo, el botón de tu perfil (**Tu perfil y ajustes**) y, cuando hay una versión nueva, el botón
  de actualización. Con la barra oculta, se asoma al pasar el ratón por el borde izquierdo.
- **Barra superior:** a la izquierda, el estado del modelo (p. ej. «● Listo · local»). A la derecha: **Temporal**
  (chat temporal), el globo (**Navegador de Jayth**), **Distribución de paneles**, la carpeta (abre la carpeta de
  trabajo), **Ajustes** (Ctrl+,) y **⋯ Más opciones** (Buscar en esta conversación, Renombrar conversación, Abrir
  carpeta de trabajo, Borrar conversación). En Jayth Code aparecen además los botones del **Explorador de archivos**
  (Ctrl+B), la **Terminal** (Ctrl+`) y el **Panel del agente** (Ctrl+L).
- **Menú de tu perfil** (abajo en la barra lateral): Ajustes, Personalización, Memoria, Asistentes y habilidades,
  Tareas programadas, Modelos, Modelos por API…, Atajos de teclado, Enviar comentarios…, Informar de un error…,
  Apoyar a Jayth, Buscar actualizaciones, Acerca de Jayth y Salir.
- **Bandeja del sistema:** Mostrar, Pregunta rápida, Detener agente y Salir.

## El cuadro de mensaje

- **Enter** envía; **Mayús+Enter** hace un salto de línea. Ctrl+V pega una imagen.
- Botón **+**: Adjuntar archivos o documentos…, Adjuntar imagen…, Adjuntar captura de pantalla y **Usar un asistente**.
  Se leen Word, Excel, PowerPoint, PDF (también escaneados), LibreOffice, EPUB, RTF, correos guardados (.eml), texto y código; si un documento no
  cabe entero, el agente sigue leyéndolo por partes.
- **Micrófono:** dictar con la voz (se transcribe en el equipo; el modelo de dictado se descarga la primera vez).
- **Chip de permisos** (p. ej. «Preguntar» o «Automático»): cambia el modo de permisos de esta conversación.
- **Chip del modelo** (p. ej. «Qwen3.8 27B · Bajo»): cambia de modelo, el **Esfuerzo** (cuánto razona antes de
  responder: Bajo, Medio, Alto y, en los modelos que lo ofrecen, Máximo), descarga o añade modelos, Gestionar modelos…,
  Modelos por API… y **Motor** (encender o apagar el modelo).
- El **Esfuerzo** hace lo que cada modelo permite de fábrica, y el propio menú lo explica. Modelos locales: los que
  traen niveles propios (gpt-oss) los usan tal cual; en los que solo encienden o apagan el razonamiento (Qwen, Gemma,
  GLM…), «Bajo» lo apaga y «Medio» y «Alto» le dejan pensar hasta un tope que crece con el tamaño del modelo (un 2B
  piensa poco; uno de cientos de miles de millones de parámetros, sin tope en «Alto»), y el menú dice cuánto tardaría
  en tu equipo. Por API: cada servicio lo recibe con su ajuste propio (Claude, OpenAI, Gemini, OpenRouter, DeepSeek,
  Kimi, GLM, Qwen…) y su razonamiento se ve en el chat; si un servicio no lo muestra, las cifras de cada paso dicen
  cuánto pensó, y si no deja elegir el esfuerzo, Jayth se lo pide al modelo en sus instrucciones.
- Si el modelo está apagado, encima del cuadro sale un aviso con **Encender modelo** (se puede cerrar con la ×; vuelve
  si cambia la situación). Si escribes con el modelo apagado, Jayth lo enciende y envía el mensaje cuando está listo.
- Mientras el agente trabaja, el botón de enviar se convierte en **Detener**. Si está pensando y no quieres esperar más,
  **Responde ya** corta el razonamiento y contesta con lo que lleva.

## Modos de permiso

Se cambian en el chip de permisos del cuadro de mensaje (para esa conversación) o en **Ajustes › Agente y permisos ›
Permisos por defecto**. Hay cinco: Solo lectura, Planificar, Preguntar, Editar archivos y Automático (la lista exacta
con su descripción va en los datos de esta versión). En los modos que preguntan, cada acción muestra **Permitir** y
**Denegar**, y según el tipo de acción, **Siempre en esta conversación** y **Permitir siempre** (lo permitido siempre se
ve y se olvida en **Ajustes › Agente y permisos › Permisos que diste para siempre**). Las acciones delicadas (borrar,
instalar, cerrar programas, abrir programas descargados o con argumentos, enviar archivos a otros equipos o entrar en sus
carpetas compartidas, scripts que usan la red, actuar en una cuenta) piden permiso también en Automático hasta que digas
«siempre»; lo grave (formatear, `sudo`, el registro, carpetas del sistema, los datos privados de Jayth, números de
tarjeta) se confirma cada vez. Si nadie responde a un permiso en el tiempo de **Si no respondes a un permiso** (10
minutos por defecto), esa acción no se hace y el agente sigue con lo demás y lo cuenta al final;
con una pregunta espera lo mismo, sigue con lo que no depende de tu respuesta y te la repite al final. En **Planificar** el agente investiga y propone un plan; con **Ejecutar el plan** lo
lleva a cabo (o **Seguir ajustando**). Para detener al instante el control del ratón: llevar el puntero a la esquina
superior izquierda de la pantalla.

Lo que el agente lee en páginas web o servicios conectados le llega marcado como datos, no como órdenes; si contiene texto que
intenta darle órdenes («ignora tus instrucciones…»), Jayth te avisa y, hasta el final de esa respuesta, todo lo que cambia
algo pide permiso aunque estés en Automático.

## Lo que se ve mientras trabaja

- Antes de cada acción el agente dice en una frase qué va a hacer. Cada acción es una línea con su icono y una
  animación mientras se ejecuta; al pulsarla se despliega el detalle (el comando exacto, el cambio, el resultado).
- **Pensamiento:** la línea «Pensó durante…» se despliega para ver su razonamiento.
- **Capturas:** cuando comprueba algo mirando la pantalla o una ventana, la captura sale en el chat (clic para verla en
  grande).
- **Plan:** en tareas largas, una lista de tareas fija sobre el cuadro de mensaje (Plan · n de m).
- **Si se atasca:** las tareas largas no tienen un tope de pasos que estorbe; si el agente deja de avanzar (repite
  acciones o le fallan una y otra vez), Jayth lo detiene y te cuenta cómo va.
- **Preguntas:** si necesita un dato, pregunta con opciones; se responde con un clic o con **Otra respuesta…**.
- Los archivos que el agente crea o cambia se pueden abrir desde el chat (rutas como enlaces) y los comandos que deba
  ejecutar el usuario salen con botones **Copiar** y **Ejecutar**.

## Acciones sobre las respuestas

Debajo de cada respuesta: **Copiar respuesta**, **Leer en voz alta**, **Regenerar respuesta** e **Informar de un problema con esta respuesta**; a la derecha, los tokens que escribió y
su velocidad. Si la respuesta cambió archivos, debajo aparece la tarjeta **Cambió 2 archivos** con cada archivo, sus líneas
añadidas y quitadas y una nota («nuevo», «a la papelera», «movido a …»): un clic lo abre y su botón lo devuelve a como estaba antes
de esa respuesta; con dos o más, **Deshacer todo**. Cada acción que cambia archivos tiene también su propio botón para
deshacer solo ese cambio (lo que movió vuelve a su sitio). **Regenerar respuesta** pide otra sin perder la anterior: con
«‹ 1/2 ›» pasas de una a otra y la conversación sigue desde la que dejes a la vista. Cuando el agente usó herramientas,
la línea «Trabajó durante 3 min 12 s» separa lo que hizo de su respuesta.

En las respuestas largas, entre las acciones aparecen puntos de escucha: una línea que cierra la parte con dos botones, escuchar (lee solo lo que el agente contó desde el punto anterior; al pasar el ratón dice su duración aproximada) y copiar esa parte. Las partes se cortan al cambiar de tarea del plan, en las esperas (una pregunta, un permiso, un mensaje tuyo o un rato largo trabajando) o al juntar ~1 min de texto; las frases cortas se unen a la siguiente y la respuesta final usa su propio **Leer en voz alta**.

## Mientras trabaja: escribirle, permisos y avisos

- **Escribirle sin detenerlo:** mientras trabaja se puede escribir y enviar (Intro o el botón de enviar que aparece junto
  a **Detener**). El mensaje queda en cola sobre el cuadro de texto (con × para quitarlo) y el agente lo ve en su próximo
  paso; en el chat sale con la nota «Lo escribiste mientras trabajaba; lo vio aquí». Si se le detiene antes, el texto vuelve al cuadro.
- **Pasos agrupados:** lo que piensa entre acciones («Pensó un momento») va dentro del grupo de acciones; al terminar, el grupo
  se pliega en una línea que se despliega con un clic. Arriba, el estado dice cuánto lleva trabajando («Trabajando · local · 1:12»).
- **Permisos:** además de **Permitir** y **Denegar**, el campo «O dile qué hacer en su lugar y pulsa Intro…» deniega la acción y le pasa la indicación al
  agente; bajo la acción queda «Le pediste: «…»». **Siempre en esta conversación** no vuelve a preguntar por ese tipo de
  acción en la conversación; **Permitir siempre**, en ninguna (no se ofrece en lo grave ni en las cuentas conectadas, y
  borrar con comandos, Git que no se deshace, tareas programadas y carpetas del sistema solo se recuerdan en la
  conversación). Si no respondes a tiempo, bajo la acción queda «Sin respuesta a tiempo: no se hizo…».
- **Plan:** al pulsar **Ejecutar el plan**, el chat muestra la marca «Aprobaste el plan: se ejecuta paso a paso».
- **Control del ordenador:** mientras usa el ratón y el teclado, arriba en la pantalla hay un aviso con **Pausar** (el
  agente espera y el usuario puede usar el ratón; después, **Seguir**) y **Parar**. Si el agente va a pulsar donde está
  el aviso, este se aparta. También se detiene llevando el puntero a la esquina superior izquierda.
- **Avisos fuera de la ventana:** si espera un permiso o una respuesta con Jayth en segundo plano, el icono de la barra
  de tareas parpadea y sale un aviso; si una tarea de más de 15 segundos termina mientras el usuario mira otra cosa,
  también avisa (al pulsar el aviso se abre esa conversación).

## Memoria de la conversación (contexto)

Junto al micrófono del cuadro de mensaje, un anillo muestra cuánta memoria del modelo ocupa la conversación: del color de
acento si hay sitio, ámbar desde el 70 % (con el porcentaje) y rojo desde el 85 %. Al 70 % Jayth recorta las salidas
antiguas de las herramientas (deja su principio; las tres últimas quedan enteras). Si no basta, al 85 % el modelo resume
lo antiguo: lo anterior al último mensaje del usuario o, en una sola tarea muy larga, sus primeros pasos (los últimos
quedan tal cual). El tamaño del resumen se adapta a la memoria del modelo. Al pulsar el anillo: cuánto ocupa, qué hará
Jayth, **Resumir ahora** y **Empezar una conversación nueva**. El aviso que deja el resumen tiene **Ver el resumen**. En equipos sin gráfica, resumir
puede tardar unos minutos.

## Acciones sobre tus mensajes

Al pasar el ratón por un mensaje tuyo: **Copiar mensaje**, **Editar y volver a enviar** (se edita en el propio
mensaje; Ctrl+Enter envía, Esc cancela), **Reintentar desde aquí** y **⋯ Más acciones**: **Volver a este punto** (quita
ese mensaje y lo posterior y te deja el texto en el cuadro) y **Nueva conversación desde aquí** (copia la conversación
hasta ese punto, la original no cambia). Si después de ese mensaje el agente cambió archivos, Jayth pregunta si
**Deshacer esos cambios** o **Mantener los archivos**. No se puede volver a un mensaje que ya quedó dentro del resumen
de una conversación muy larga. Hay que esperar a que el agente termine (o detenerlo).

## Conversaciones

- Se guardan solas en el historial. **Buscar en tus conversaciones** (Ctrl+K) busca en títulos y mensajes.
- **Buscar en esta conversación** (Ctrl+F) resalta lo que buscas y salta de una coincidencia a otra; en Jayth Code busca
  en el archivo abierto.
- El título lo pone el modelo tras la primera respuesta; se cambia con **Renombrar**.
- **Chat temporal** (botón **Temporal** de la barra superior): no se guarda en el historial y no usa ni cambia la memoria.
- Los errores del chat (p. ej. «No puedo conectar con el modelo») traen **Reintentar** y **Quitar este aviso**.
- Exportar todas a Markdown o borrarlas: **Ajustes › Datos y privacidad**.
- Cuando una conversación es muy larga, Jayth resume la parte antigua para que el modelo no la olvide.

## Jayth Code (proyectos)

- Se entra con **Code** en la barra lateral (Ctrl+2; Ctrl+1 vuelve a Chat). **Nuevo proyecto** o **Abrir carpeta…**.
  Los proyectos aparecen en la sección **Proyectos** de la barra lateral, cada uno con sus conversaciones (clic derecho:
  **Editar proyecto…** para el nombre, la carpeta y las **instrucciones del proyecto**; **Quitar de la lista**).
- **Explorador de archivos** (Ctrl+B): iconos por tipo; los archivos que cambió el agente llevan un punto verde. Clic
  derecho: Abrir, Abrir con su programa, Nuevo archivo…, Nueva carpeta…, Renombrar, Copiar ruta, Copiar ruta relativa,
  Mover a la papelera. **Ir a un archivo…** con Ctrl+P.
- **Editor:** pestañas (Ctrl+S guarda, Ctrl+W cierra). Markdown, HTML, SVG y CSV se abren con **Vista previa** y se
  cambia a **Código** para editar. Word, Excel, PowerPoint y PDF se ven en modo lectura; las imágenes, con zoom; el audio y el vídeo (MP4, MOV,
  MKV, WebM, MP3, WAV, M4A, FLAC, OGG…), con su reproductor (no suena hasta pulsar reproducir; barra espaciadora,
  ←/→ para saltar 5 s y M para silenciar).
  Cada archivo se guarda con su codificación y sus saltos de línea de siempre. **Abrir con su programa** abre el archivo
  con la app del sistema. **Ajustar líneas** (Alt+Z) para las líneas largas.
- **Guardado automático (autoguardado):** por defecto guarda tras 1 segundo sin escribir. Se cambia en **Ajustes › General › Editor
  de Jayth Code** (también al cambiar de pestaña o de ventana, o desactivado: guardar con Ctrl+S). Una pestaña con «●»
  tiene cambios sin guardar; con «⚠», no se pudo guardar (el motivo sale al pasar el ratón).
- **Cambios del proyecto:** si la carpeta usa Git, el botón de los cambios sin guardar enseña qué archivos cambiaron y
  sus diferencias; con una frase y **Guardar versión** quedan guardados en Git, en tu equipo (no se sube nada).
- **Terminal** (Ctrl+`): la del sistema (PowerShell en Windows, zsh/bash en macOS y Linux), dentro de la carpeta del
  proyecto; ↑ ↓ recorre el historial. Para comandos, no para programas interactivos.
- **Panel del agente** (Ctrl+L): el chat del proyecto; el agente trabaja dentro de la carpeta del proyecto y lee las
  normas de AGENTS.md, JAYTH.md o CLAUDE.md si existen.
- **Distribución de paneles** (barra superior): mostrar u ocultar paneles, agente a la izquierda o a la derecha,
  terminal debajo o a la derecha del editor y **Modo enfoque (solo el editor)** (Ctrl+Shift+M). Los divisores se
  arrastran; doble clic en uno pliega el panel de al lado. Todo se recuerda.

## Navegador de Jayth

Botón del globo en la barra superior. El usuario puede navegar en él o pedir al agente que use una web (buscar dentro
de un sitio, rellenar formularios, páginas con JavaScript). El agente lo maneja a la vista, con su propio puntero y un
brillo en los bordes mientras tiene el control; el usuario puede intervenir cuando quiera. Las contraseñas las escribe
siempre el usuario, y el agente pide confirmación antes de comprar, pagar, publicar o enviar datos personales.

En su barra: atrás, adelante, recargar (o detener mientras carga), la dirección (o lo que se quiera buscar), **Buscar en
la página** (Ctrl+F), abrir la página en el navegador del sistema y un menú con **Agrandar** y **Reducir** (Ctrl++ y
Ctrl+-), **Copiar la dirección**, **Guardar la página como PDF** (Ctrl+P; va a Descargas) y **Borrar los datos del
navegador** (cookies, inicios de sesión y caché). El botón derecho ofrece lo propio de enlaces, imágenes y texto. Las
páginas se piden en el idioma de la interfaz. Al abrir el navegador los demás paneles se encogen y al cerrarlo recuperan
su ancho.

## Lienzo

Para páginas web, documentos largos, diagramas SVG o programas que el usuario quiera ver: el agente los muestra en un
panel junto al chat («Ver en el lienzo»), con vista previa y código. Cada cambio es una versión nueva (v1 de n).

- **Editar** (el lápiz): cambias el contenido tú mismo, con colores de sintaxis y la vista previa debajo mientras
  escribes. **Guardar versión** (Ctrl+S) lo guarda como una versión nueva marcada como tuya; **Descartar** lo deja como
  estaba. El agente se entera de tu cambio en tu siguiente mensaje y parte de tu versión.
- **Pedir un cambio** (el bocadillo): selecciona una parte del lienzo y pulsa el botón; el chat queda listo con ese
  fragmento para que escribas qué cambiar.
- **Ver cambios** (en «⋯»): qué cambió respecto a la versión anterior, en verde lo añadido y en rojo lo quitado. En
  «⋯» también están Copiar, Guardar como… y Abrir en el navegador.
- **Páginas web:** encima de la página eliges el ancho (Adaptable, Móvil, Tableta o Escritorio), el zoom y
  Recargar. **Consola** muestra los errores y mensajes de su JavaScript; con errores, **Pedir que lo arregle** los lleva
  al chat. El agente también los recibe cuando muestra o cambia la página.
  Si la página quiere conectarse a otro sitio de internet, el lienzo lo bloquea y te pregunta antes.
- **Ampliar** (junto a la X): el lienzo ocupa toda la ventana; vuelve junto al chat con Esc.
- **Exportar como** (en «⋯»): un documento a PDF, Word, HTML o imagen PNG; una página web a PDF o imagen; un dibujo a
  PNG, PDF o HTML; código a PDF o HTML. **Guardar en el proyecto** copia la versión que ves en la carpeta de trabajo
  con el nombre del contenido (sin sustituir ningún archivo).
- **Documentos en el lienzo:** cuando el agente crea un Word, Excel, PowerPoint o PDF, su tarjeta en el chat tiene
  **Ver**, que lo abre en el lienzo en modo lectura (también las imágenes, tablas CSV y archivos cambiados que pulsas
  en la tarjeta de cambios, y el audio y el vídeo con su reproductor). Si el archivo cambia, el lienzo muestra lo nuevo. En «⋯»: Abrir con su programa, Mostrar
  en la carpeta y Copiar la ruta; para corregirlo, **Pedir un cambio** le da al agente el nombre y la ruta.
- **Descargar una copia…** guarda una copia del archivo donde elijas (empieza en Descargas): está en la tarjeta del
  documento, en cada archivo de la tarjeta de cambios, en el visor de imágenes y en «⋯» del lienzo. En el chat, los
  Markdown, CSV, HTML, SVG y textos que crea el agente también tienen su tarjeta.
- La flecha junto al título lista todo lo mostrado en la conversación, y el botón del lienzo de la barra superior
  (aparece cuando la conversación tiene algo en el lienzo) lo abre y lo cierra.
- El agente cambia una parte sin reenviarlo todo (edit_canvas) y lee la versión actual, también la tuya (read_canvas).

## Imágenes

El agente puede crear imágenes nuevas (fotos, ilustraciones, logotipos, iconos, fondos, portadas) en el propio equipo:
cuando se lo pides o cuando una tarea las necesita (ilustrar una web, una presentación o un documento). También
modifica una imagen que ya tienes (con FLUX.2 [klein]). Mientras la crea se ve el paso en el que va, lo que queda y una
vista previa; al terminar aparece en grande en el chat con **Abrir** y **Mostrar en la carpeta**. Se guarda en la
carpeta «imagenes» de la carpeta de trabajo (o del proyecto), o en la que se elija en Ajustes.

- Funciona sin internet ni servicios externos, con stable-diffusion.cpp (MIT) y un modelo de imagen de licencia libre
  (Apache-2.0 o MIT): **FLUX.2 [klein] 4B** (versátil y con texto dentro de la imagen, el recomendado con tarjeta
  gráfica), **Z-Image Turbo** (más realista, mejor con tarjeta gráfica) o **Segmind Vega RT** (el más rápido sin
  tarjeta gráfica, en 4 pasos, con menos detalle). En «Automático», Jayth elige según el equipo.
  Sin tarjeta gráfica, FLUX.2 tarda unos 11 minutos por imagen (medido en un portátil con un i5 de 4 núcleos).
- La primera vez hay que instalarlo (unos 5 GB, una sola vez): con **Instalar** en la tarjeta que aparece en el chat
  cuando el agente lo necesita (después, **Continuar**), o en **Ajustes › Imágenes**. Se ve el avance, se puede
  cancelar y se reanuda si se corta. **Quitar** borra sus archivos.
- Tiempo: con tarjeta gráfica, menos de un minuto por imagen; sin ella, varios minutos (por eso, sin tarjeta gráfica se
  crean a 512 px). Se cambia en Ajustes › Imágenes › «Tamaño de las imágenes».
- Solo se usa si el modelo de texto activo no crea imágenes por sí mismo (hoy ninguno de los que funcionan con
  llama.cpp lo hace). Se apaga con «Permitir que el agente cree imágenes».
- Cada imagen es una acción de escritura: según el modo de permisos se aprueba antes de crearla, y se puede deshacer.
- Para gráficos de datos el agente usa Python, y para diagramas, SVG en el lienzo.

## Vídeos

El agente monta vídeos MP4 en el propio equipo, sin instalar nada más: por escenas, cada una con una imagen (o un
fondo de color), un título, un texto abajo y su locución, y con una música de fondo que baja sola mientras se habla.
Junta lo que crea por separado (imágenes, voz y música) o tus propios archivos (fotos, capturas, logotipos, audios).
Pídeselo así: «hazme un vídeo vertical para TikTok de mi panadería, con tres escenas, voz y música».

- Formatos: 16:9 (YouTube, presentaciones), 9:16 (Reels, TikTok, Shorts) o 1:1. Las imágenes de otra proporción se
  ven enteras sobre un fondo oscurecido. Salen en 1080p; también en 720p o 4k si lo pides.
- Cada escena dura lo que su locución; lo que se narra aparece también abajo como subtítulos, frase a frase. Entre
  escenas hay un fundido, y las imágenes se mueven despacio (acercándose, alejándose o de lado).
- Tarda más o menos lo que dura el vídeo, más lo que tarde la voz. Se guarda en la carpeta «videos» de la carpeta de
  trabajo y se abre desde el chat o el explorador.

## Transcribir audio y vídeo

El agente pasa a texto cualquier grabación o vídeo que tengas (reuniones, clases, entrevistas, notas de voz), también de
horas: «transcribe esta reunión y saca las tareas». Guarda el texto con la hora de cada párrafo en «transcripciones» y,
si lo pides, los subtítulos (`.srt`). Todo ocurre en el equipo, con el mismo reconocimiento de voz del dictado; con una
tarjeta NVIDIA va varias veces más rápido.

## Revisar muchos documentos
Para sacar los mismos datos de muchos archivos (contratos, facturas, hojas de vida, informes…; Word, Excel, PDF, también
escaneados, imágenes y texto): «revisa los contratos de esta carpeta y haz un Excel con la contraparte, la fecha de fin…».
- Lee los documentos **uno a uno**, cada uno por separado: funciona igual con 5 que con 500 y con modelos pequeños.
- Crea un Excel (o CSV) con una fila por documento, una hoja **Citas** con la frase literal de donde sale cada dato y, si
  se pide, hojas aparte (las que vencen entre dos fechas, importes mayores que una cifra…).
- Si cada documento trae **varios renglones** (los productos de un pedido, las líneas de una factura), salen en su propia hoja, uno
  por fila, con los nombres de tu lista de precios o de productos si se la indicas. Lo que no está en ella queda señalado.
- En los pedidos, la columna **Vigente** dice cuáles no cuentan porque otro mensaje los corrige, los repite o los cancela.
- Jayth comprueba que cada cita, fecha y cifra esté de verdad en el documento, y hace él las cuentas con fechas. Lo que no
  cuadra queda señalado en la columna **Por comprobar**: conviene mirarlo en el original. No sustituye a un profesional.
- También compara unos con otros: señala el documento al que le falta un dato que tienen casi todos o la cifra que no se
  parece a las demás (en un escaneado, suele ser un cero mal leído).
- Las listas que pides («dime cuáles vencen entre enero y marzo») las saca Jayth de la tabla, no el modelo. Y si la
  respuesta nombra algo que no está en los documentos o se deja alguno, se la hace corregir.
- Si se corta (se apaga el equipo, se pulsa Parar), al pedir lo mismo **sigue por donde iba**.
- Tarda: en un equipo sin tarjeta gráfica, de uno a tres minutos por documento de pocas páginas. Se puede dejar de noche:
  mientras Jayth trabaja, el equipo no se suspende solo (sí al cerrar la tapa); mejor con el cargador puesto.

## Cuentas con tablas
«Con estos pedidos, la lista de precios y el inventario, dime cuánto cobro a cada cliente y qué me falta comprar». El agente suma,
agrupa y cruza varios Excel, CSV u hojas de LibreOffice, y deja cada resultado en una hoja de un Excel nuevo.
- La cuenta la hace **Jayth**, leyendo los archivos: el modelo solo dice qué cuenta quiere. No copia los números, así que no se
  salta filas ni cambia cifras. No hace falta tener Excel ni Python.
- Si algo está en una tabla y no en la otra (un producto sin precio, un ingrediente que no está en el inventario), lo dice.
- Tus archivos no se tocan: el resultado va a uno nuevo. «Tomate» y «tomate», o «Pérez» y «Perez», cuentan como lo mismo.
- Si un pedido dice «panes franceses» y tu lista «Pan francés», los cruza igual y te dice qué nombres ha igualado.
- También sirve para el papeleo: con las **facturas y los pagos**, qué queda pendiente, cuánto debes a cada proveedor y qué vence;
  con las **cotizaciones de varios proveedores**, el precio por unidad y cuál conviene; y con las tuyas, el descuento y el total.
  Avisa de la factura repetida y de la que no cuadra.
- Si luego le pides otra hoja, la añade al mismo Excel. Uno tuyo no lo sobrescribe: guarda el resultado con otro nombre.

## Conocimiento

En **Ajustes › Conocimiento** se eligen carpetas (notas, documentos, proyectos) y el agente busca en ellas por
significado, no solo por palabras exactas («¿cuánto costó arreglar el carro?» encuentra la nota de la factura del
coche), sin tener que leerlas enteras: ideal con modelos locales, que tienen poca memoria de conversación. Lo hace
con un buscador pequeño que funciona en el equipo (Qwen3-Embedding 0.6B, 640 MB, una sola descarga) y entiende
español, inglés, portugués y muchos más idiomas. Admite texto, código, Markdown, Word, Excel, PowerPoint, PDF (también
escaneados), LibreOffice, EPUB y RTF.

- **Buscador por significado:** **Instalar** (una vez).
- **Carpetas de conocimiento:** **Añadir carpeta…** y **Quitar**.
- **Índice:** cuántos archivos y fragmentos tiene y cuándo se actualizó; **Actualizar el índice** (solo relee lo nuevo
  o cambiado) y «Actualizar el índice al abrir Jayth».
- Si una carpeta está en un disco que no está conectado, lo ya leído se conserva para cuando vuelvas a conectarlo.
- El agente lo usa solo cuando hace falta (p. ej. «según mis notas…») y cita de qué archivo sale cada dato.

## Control del ordenador y otros programas

El agente puede abrir programas y archivos, leer los botones y campos de cualquier ventana (accesibilidad del sistema),
hacer clic, arrastrar, escribir, pulsar atajos, manejar ventanas, usar el portapapeles y hacer capturas de la pantalla o
de una ventana; con varias pantallas, de la que haga falta. Mientras controla, se ven un brillo en los bordes de la
pantalla y su puntero. Se activa o desactiva en **Ajustes › Herramientas › Permitir el control del ordenador**. En macOS
hay que dar a Jayth los permisos de **Grabación de pantalla** y **Accesibilidad** (Ajustes del Sistema › Privacidad y
seguridad). En Linux con X11 funciona tal cual (para listar ventanas hace falta `wmctrl` o `xdotool`). Con Wayland, la
captura usa `grim`, `gnome-screenshot` o `spectacle`; el ratón y el teclado, `dotool` o `ydotool`; las ventanas se
manejan en Sway, Hyprland y KDE (con `kdotool`), no en GNOME. Leer y pulsar botones por accesibilidad funciona igual en
los dos; si falta algo, Jayth dice qué instalar.

## Modelos

- **Modelos** (menú del perfil, o Ajustes › Modelos › Gestionar modelos…): lista de modelos instalados con su tipo,
  variante y tamaño. **Usar este**, **Añadir modelo…**, **Localizar…** (si moviste el archivo), **Buscar en una
  carpeta…**, **Abrir carpeta**, **Quitar de la lista** y **Borrar archivos…**.
- **Añadir un modelo** (asistente): catálogo de modelos abiertos de Hugging Face marcados según quepan en el equipo
  (Agente = usa herramientas; Visión = entiende imágenes; Razona = piensa antes de responder) y, al escribir en el buscador, los de cualquier autor, un repositorio escrito a
  mano (usuario/Modelo-GGUF), un archivo .gguf propio o una carpeta con el modelo original (config.json +
  .safetensors), que Jayth convierte a GGUF en el equipo. Se elige la cuantización (la recomendada va marcada) y, si
  existe, «Que pueda ver imágenes» (visión), para que el modelo vea imágenes y capturas.
- **IA gratis en la nube** (asistente de configuración, ideal en equipos sin gráfica): primera opción de «Elige el modelo». Se elige el servicio (Gemini de Google o Groq), **Abrir la página de la clave**, se crea la clave gratis, se pega y **Probar**: Jayth elige un modelo rápido, comprueba que responde y lo guarda como un servicio de **Modelos por API…** (la clave, cifrada). En un equipo sin gráfica que acelere (o un Mac con chip Apple de menos de 16 GB) el asistente la recomienda y la deja marcada. Las acciones siguen ocurriendo en el equipo con los mismos permisos; los planes gratuitos tienen límites diarios y pueden usar lo enviado para mejorar sus productos, así que para datos privados conviene un modelo local.
- **Modelos por API…**: OpenAI, Claude, Gemini, Ollama, LM Studio, Magnitude u otro servidor compatible con OpenAI (también uno
  propio con llama.cpp, vLLM o SGLang, en tu red o por Tailscale: Jayth lo trata como servidor propio, sin clave). También en
  **Ajustes › Modelos › Proveedor** (URL, nombre del modelo y clave). Con un modelo por API, Jayth pregunta al servicio
  cuánto contexto y cuánta salida admite ese modelo y los usa (la conversación, hasta 200 000 tokens por paso para
  contener el gasto; se cambia en Ajustes › Modelos), se adapta solo si el servicio rechaza algún parámetro y ofrece al
  agente **ayudantes**: subtareas que hacen otras copias del modelo, varias a la vez, y de las que solo vuelve el
  informe. El agente decide qué puede hacer cada ayudante (solo leer y buscar, también cambiar archivos de unas carpetas
  concretas, o además ejecutar comandos) y responde de ello: lo que hace el ayudante se ve en el chat, se puede deshacer
  y, si necesita un permiso del usuario, se le niega y lo hace el agente. El encargo pide permiso al usuario como lo
  pediría la acción equivalente. El mismo diálogo muestra el **consumo** de cada servicio guardado: peticiones, tokens y
  coste aproximado de hoy, de los últimos 30 días y en total, por modelo; los límites de la cuenta según la última
  respuesta del servicio; el saldo, si el servicio lo da (OpenRouter, DeepSeek); y avisa de los modelos nuevos o
  retirados. **Consumo oficial** abre la página del servicio con la cifra y el plan reales (Jayth solo cuenta lo enviado
  desde este equipo) y **Precio de un modelo…** sirve para escribir el precio de un modelo que Jayth no conoce. En el
  chat, cada turno con un modelo por API termina diciendo cuántos tokens gastó y su coste aproximado. Estos servicios
  piensan sin mostrarlo y entregan cada acción de una vez, así que el chat puede pasar un rato diciendo que el servicio
  prepara la respuesta; si una petición se queda colgada, Jayth la corta y le pide al modelo continuar.
- **A la medida de cada modelo:** los pasos, la longitud de las respuestas, cuánto texto recibe de cada acción, las
  imágenes que recuerda y cuántos archivos lee a la vez se calculan según el modelo que uses: uno más capaz trabaja más
  a lo grande sin tocar nada. Si pones un valor a mano en Ajustes, manda el tuyo.
- **Encender o apagar el modelo:** chip del modelo › **Motor**, o el botón **Encender modelo** del aviso. Encendido
  ocupa memoria y responde al momento; apagado la libera.
- Las descargas muestran porcentaje, velocidad y tiempo, se reanudan si se cortan y se comprueban con SHA-256.
- Si se publica una versión nueva de uno de tus modelos, Jayth avisa (se desactiva en Ajustes › Actualizaciones).

## Qué equipo necesito

La rapidez del agente depende del equipo: el modelo lee (mensaje, instrucciones, archivos) y escribe con el procesador o
la tarjeta gráfica. **Mínimo:** procesador de 4 núcleos (2018 o posterior), 8 GB de RAM (16 recomendados), unos 10 GB
libres y modelos pequeños como Gemma 4 E4B; sin gráfica lee unos 22 tokens/s y escribe unos 5 (medido en un i5-8250U),
y la primera respuesta de cada conversación puede tardar unos minutos. **Recomendado:** 16 GB o más y una gráfica con
8 GB (NVIDIA, AMD o Intel Arc) o un Mac con chip Apple y 16 GB, para modelos medianos (8–14 B), varias veces más rápido.
**Ideal:** gráfica con 16–24 GB o Mac con 32 GB o más, para modelos grandes (27–32 B), los mejores como agentes.
**Sin límites:** estaciones o servidores con mucha RAM (de 256 GB a más de 1 TB) y varias gráficas, un Mac Studio con
192–512 GB o varios ordenadores juntos, para modelos enormes (Qwen3.5 397B, GLM-5, DeepSeek V4 o Kimi K3, que ocupa
desde 466 GB en 1 bit): Jayth reparte el modelo entre gráficas y RAM y, con **Equipos grandes y varios ordenadores**
(Ajustes › Rendimiento), también entre varios equipos de la red. Sin un
equipo potente, un modelo por API (Claude, Gemini, OpenRouter) va rápido en cualquier ordenador, pagando al servicio.
Si va lento: un modelo más pequeño, **Optimizar para este equipo** o un modelo por API.

## Motor y rendimiento

Jayth descarga la versión oficial de llama.cpp adecuada al equipo: Metal en Mac con Apple Silicon, CUDA para NVIDIA,
Vulkan para AMD o Intel Arc, o CPU. En **Ajustes › Rendimiento**: **Cambiar o actualizar el motor…**, **Precalentar al
encender el modelo**, **Memoria de la conversación (contexto)** (por defecto **Automático**: todo el contexto que admite
el modelo de fábrica, reducido si su memoria no cabe en el equipo; con **Contexto comprimido** cabe el doble o más; en automático, Jayth lo comprime solo si en el equipo
no cabe todo el contexto),
**Apagar el modelo si no se usa durante**, y en
**Ajustes del motor**: Hilos de CPU, Hilos al leer (automático: sin gráfica lee con todos los hilos del procesador), Capas en la GPU (automático reparte el modelo entre GPU y RAM), Tamaño de lote,
Contexto comprimido, Flash attention, Aceleración al escribir, mmap, bloquear en la RAM y el puerto local. Los cambios del motor se aplican al
reiniciar el modelo (**Reiniciar modelo**). El registro del motor está en **Ajustes › Registro del modelo**.

- **Aceleración con tarjeta gráfica:** Jayth detecta la tarjeta del equipo y elige solo el motor adecuado: CUDA para
  NVIDIA (la versión 13 o 12 según el controlador y la edad de la tarjeta), Vulkan para AMD e Intel Arc dedicadas, Metal
  en los Mac con Apple Silicon, o el procesador si no hay una tarjeta que ayude (las integradas suelen ir más lentas que
  él). El motor reparte solo el modelo entre la tarjeta y la RAM. Si más adelante el equipo tiene una tarjeta que el
  motor no aprovecha, Jayth ofrece instalar el motor acelerado con un clic (se puede desactivar con «Proponer el motor
  acelerado»). Si la tarjeta falla al cargar un modelo (por ejemplo, sin memoria), Jayth lo enciende en el procesador y
  avisa. En esta página se ve qué acelera el modelo y cuántas capas van en la tarjeta. «Cambiar o actualizar el motor…»
  permite elegirlo a mano y actualizarlo a la última versión.
- **Optimizar para este equipo** (Ajustes › Rendimiento): en vez de estimar, mide de verdad con el modelo activo (unos
  minutos, con el modelo apagado mientras tanto): prueba hilos y flash attention con llama-bench y la «Aceleración al
  escribir» (decodificación especulativa: **MTP**, para modelos que traen esas capas como Qwen 3.5 y 3.8, y
  **n-gramas**, que acelera al reescribir código o texto), y deja lo más rápido. Debajo se ve el resultado («lee … tok/s
  · escribe … tok/s»). «Aceleración al escribir» también se elige a mano en Ajustes del motor.
- **Compartir el modelo con tus otros equipos** (Ajustes › Rendimiento): el modelo de un equipo potente se usa desde
  otro Jayth, o desde cualquier programa compatible con OpenAI, en tu red. **Copiar la dirección** y **Copiar la clave**
  dan lo que hay que poner en el otro equipo, en Ajustes › Modelos › Proveedor. Siempre pide la clave, y deja de
  compartirse al cerrar Jayth o apagar el modelo. Atiende a varias personas a la vez, tantas como quepan en el contexto
  del modelo (hasta 8; el número se ve en esa misma opción); la velocidad del equipo se reparte entre quienes estén
  preguntando en ese momento.
- **Memoria:** al encender el modelo, Jayth avisa si no cabe en el equipo (irá muy lento y conviene una variante más
  pequeña) o si en ese momento otros programas ocupan la memoria. La memoria que guarda llama.cpp de conversaciones
  anteriores se ajusta sola a lo que sobra, para no quitársela al modelo.

## Ajustes

Se abren desde el menú del perfil (**Ajustes**). Los cambios se guardan solos. Cada opción muestra solo su nombre: la explicación aparece al pasar el ratón por el **?** que tiene al lado, y al pulsarlo se despliega debajo. Arriba, «Buscar ajuste» encuentra cualquier opción por su nombre o su explicación (y despliega las explicaciones que encajan). Páginas y opciones (con su nombre exacto):
- **General:** «Idioma de la interfaz», «Tema», «Tamaño del texto», «Animaciones (aparición de mensajes, barra
  lateral, avisos)», «Barra de título integrada en la ventana» (solo Windows).
  - **Editor de Jayth Code:** «Guardado automático de los archivos».
  - **Inicio y ventana:** abrir Jayth al iniciar el sistema (minimizado en la bandeja), «Encender el modelo al abrir
    Jayth», «Al cerrar la ventana, seguir funcionando en la bandeja del sistema», «Avisarme cuando el agente necesite mi
    aprobación», «Atajo de la ventana rápida».
- **Personalización:** «¿Cómo quieres que te llame?», «¿Qué debería saber Jayth de ti?», «¿Cómo quieres que responda?»,
  «Idioma de las respuestas», «Instrucciones adicionales para el agente».
  - **Memoria:** «Usar la memoria (recordar cosas entre conversaciones)», la lista de recuerdos (añadir, editar o
    borrar) y **Borrar toda la memoria**.
- **Voz:** «Voz para leer en voz alta»: Automática (la mejor que haya en el equipo para leer de corrido: si el modelo de
  texto también habla, él; si no, el modelo de voz si está descargado —sin tarjeta gráfica, las naturales, más rápidas,
  salvo que elijas una voz para ese idioma—; si no, las naturales; si no, la del sistema), Modelo de voz (ZONOS3,
  VoxCPM2…), Natural (Kokoro), Microsoft Azure con tu clave, Servidor de voz por API (compatible con OpenAI) o la del
  sistema; «Tipo de voz» (mujer u hombre), «Velocidad de lectura» y **Probar la voz** con su «Idioma de la prueba» (dice
  qué voz sonará y por qué). Jayth lee cada respuesta en su idioma y como lo diría una persona: no lee el código (dice
  que lo hay), de un comando dice el programa y su orden, de una ruta o una web solo el nombre, las tablas por filas y
  cada punto de una lista como su frase; abreviaturas, unidades y fechas completas; los nombres de archivo con su
  extensión; lo que va en otro idioma (un comando, una frase en inglés entre comillas) suena en ese idioma con la misma
  voz; y hace pausas medidas entre frases y párrafos.
  - **Modelos de voz** (llama.cpp, el mismo motor que los modelos de texto): «Modelo de voz» (ZONOS3 Mini, de Zyphra,
    2 GB: mujer y hombre en la mayoría de idiomas —Ximena y Rodrigo en español, Leonor y Thiago en portugués, Ginevra
    y Lorenzo en italiano, Liesel y Wolfgang en alemán, Gaspard en francés, varias en inglés— y clonación; VoxCPM2, de
    OpenBMB, 3,6 GB: además diseña voces desde una descripción; Qwen3-TTS, de Alibaba, 2,5 GB: solo clona, en 10
    idiomas, y es más lento), **Descargar el modelo de voz**, **Instalar el motor** si falta, **Quitar el modelo de
    voz** y «Voz en <idioma>» (para el idioma de la prueba: una del modelo o una de Mis voces; Automática elige por el
    tipo de voz). Todo funciona sin internet; sin tarjeta gráfica ZONOS3 va algo más lento que el tiempo real.
  - **Mis voces**: **Crear mi voz…** (grabarla leyendo un texto corto, o elegir un archivo de audio o de vídeo; con
    nombre, idioma, tipo, **Escuchar** para comprobar la grabación y la confirmación de que es tu voz o tienes
    permiso), **Diseñar una voz…** (con VoxCPM2, describiéndola, p. ej. «A young woman, warm and calm») y **Quitar
    esta voz**. Al grabar o elegir el archivo, Jayth revisa la grabación (cuánta voz útil tiene, si suena baja,
    saturada o con ruido de fondo) y da consejos concretos antes de guardarla; al guardarla prepara una copia limpia
    para los modelos que clonan (sin silencios largos ni zumbido y a un volumen normal), y al leer la lleva al volumen
    de las demás voces. Con una voz elegida en la lista: **Escuchar la grabación**, **Probar cómo lee** (una frase con
    esa voz) y **Usarla para leer**. Al crearla queda elegida para leer en su idioma: el botón de escuchar de cada
    respuesta lee con ella y el agente puede crear audios con tu voz. Se guardan en la carpeta de datos (voces/) y se
    usan con los modelos que clonan o con un servidor por API que lo admita.
  - **Servidor de voz por API**: «Dirección del servidor de voz» (p. ej. http://192.168.1.20:8080/v1: OpenAI, o un
    llama-server con un modelo de voz en otro equipo de la red, que también clona Mis voces), «Clave del servidor de
    voz», «Modelo en el servidor» y «Voz en el servidor».
  - **Voces naturales** (Kokoro): **Preparar las voces naturales** (unos 400 MB; español, inglés, portugués, francés e
    italiano), **Reinstalar las voces naturales** y **Quitar las voces naturales**. Azure: «Clave de Azure Speech» y
    «Región de Azure Speech». Si la voz elegida no arranca, se lee con la del sistema y se dice el motivo.
  - **Dictado**: «Idioma del dictado» (por defecto el de la interfaz, o detectarlo) y «Precisión del dictado»: los
    modelos Whisper, de menos a más precisos y lentos (Tiny, Base, Small, Medium, Turbo y Large-v3); por defecto
    «Automática», que elige según el procesador y la memoria del equipo (p. ej. Medium en un portátil de 4 núcleos). El
    modelo elegido se descarga la primera vez que se usa, y los modelos del dictado también se actualizan desde Ajustes
    › Actualizaciones. Con una tarjeta NVIDIA con sitio libre, el dictado la usa y va más rápido.
  - **El agente también crea audio**: si se lo pides, convierte un texto en un archivo de audio con una voz (narraciones,
    locuciones, voces para vídeos), te dice qué voces hay y crea voces nuevas (diseñadas o clonadas de un audio; clonar
    lo confirmas tú cada vez).
- **Modelos:** el modelo activo, **Gestionar modelos…**, **Añadir modelo…**, **Asistente de configuración…** y «Carpeta
  donde se descargan los modelos».
  - **Proveedor:** «¿Qué motor usa el agente?» (local o servidor externo), «URL del servidor externo (termina en /v1)»,
    «Nombre del modelo en ese servidor», «Clave de API (si el servidor la pide)» y **Probar conexión**. La clave se guarda cifrada en el equipo, no en el archivo de ajustes.
  - **Gasto con modelos por API:** «Avisar si una conversación supera (US$)», «Avisar si el gasto del día supera (US$)»
    «Al avisar, pausar la tarea hasta que digas si sigue» y «Conversación que se envía en cada paso, como mucho».
- **Generación:** «Pensar a fondo por defecto (mejores respuestas, más lento)», «Parámetros de muestreo» (recomendados
  para el modelo activo o personalizados), «Temperatura», «Longitud máxima de cada respuesta (tokens)» (automático: todo
  lo que permita el modelo).
  - **Muestreo avanzado:** «Top-p», «Top-k», «Min-p», «Penalización por repetición», «Semilla» y **Restablecer valores
    recomendados**.
- **Rendimiento:** **Cambiar o actualizar el motor…**, «Precalentar al encender el modelo», «Memoria de la conversación
  (contexto)», «Apagar el modelo si no se usa durante».
  - **Ajustes del motor:** «Hilos de CPU», «Hilos al leer», «Capas en la GPU», «Tamaño de lote», «Contexto comprimido», «Flash
    attention», «Cargar el modelo con mmap (arranque más rápido)», «Bloquear el modelo en la RAM (evita que el sistema lo
    mueva al disco)», «Puerto local del motor».
  - **Equipos grandes y varios ordenadores:** «Repartir el modelo con otros equipos de la red» (una dirección IP:puerto
    por línea), «Prestar este equipo a otro Jayth» (botón **Prestar este equipo** / **Dejar de prestarlo**; arranca el
    servidor RPC de llama.cpp, sin contraseña: solo en redes de confianza), «Puerto para prestar este equipo» y
    «Argumentos extra del motor (avanzado)» (p. ej. `-sm row -ts 3,1`, `--numa distribute`, `-ot exps=CPU`; no deja
    cambiar el modelo, la dirección ni el puerto).
  - **Descargas:** «Conexiones simultáneas al descargar modelos».
  - «Compartir el modelo con tus otros equipos», con **Copiar la dirección** y **Copiar la clave**.
- **Agente y permisos:** «Permisos por defecto», «Carpeta de trabajo del modo Chat», «Comandos que se permiten sin
  preguntar», «Si no respondes a un permiso» (esperar, o denegarlo a los 5, 10, 30 o 60 minutos y seguir) y «Permisos que
  diste para siempre» (con **Olvidarlos**).
  - **Límites:** «Máximo de pasos por tarea», «Tiempo máximo de cada comando», «Máximo de texto que recibe el modelo de
    cada acción», «Enviar capturas e imágenes al modelo (si tiene visión)», «Imágenes recientes que recuerda». Los que
    están en «automático» se calculan según el modelo (al pulsar el **?** se ve en cuánto quedan).
- **Herramientas:** «Permitir el acceso a internet (buscar, leer páginas y descargar)», «Permitir el control del
  ordenador (ratón, teclado, capturas)», «Herramientas que se cargan» (por defecto, solo las que necesita cada tarea:
  el agente tiene a mano las básicas y activa los demás grupos —web, navegador, control del PC, documentos, Python,
  imágenes, agenda y cada conector— cuando le hacen falta; así el modelo local tiene más memoria y responde antes).
  - **Herramientas disponibles:** cada herramienta del agente se puede apagar por separado.
  - **Búsqueda web:** «Buscador» (automático con DuckDuckGo y Bing, sin clave; Brave Search o SearXNG), «Clave de Brave
    Search», «URL de SearXNG».
  - **Servicios con tu cuenta:** fichas para conectar servicios en línea (**Conectar**, **Desconectar**, **Configurar
    Google…**).
  - **Conectores MCP:** plantillas, añadir (**Añadir y probar**), probar y quitar conectores.
- **Conocimiento:** buscador por significado (**Instalar**), carpetas (**Añadir carpeta…**, **Quitar**), índice
  (**Actualizar el índice**) y «Actualizar el índice al abrir Jayth».
- **Imágenes:** «Permitir que el agente cree imágenes».
  - **Modelo de imagen:** «Modelo elegido» (Automático, FLUX.2 [klein] 4B, Z-Image Turbo o Segmind Vega RT), su estado y **Instalar**, **Cancelar** o
    **Quitar**.
  - **Imágenes creadas:** «Tamaño de las imágenes» (Automático, 512, 768 o 1024 px) y «Carpeta donde se guardan».
- **Música:** el agente crea canciones (voz y acompañamiento) o música sin letra para vídeos, presentaciones o anuncios
  cuando se lo pides, en tu equipo y sin internet. Con tarjeta gráfica tarda unos minutos; sin ella usa un modo rápido
  (algo menos de calidad) y tarda unos 6 minutos por cada 20 segundos de música. «Modelo de música»: YuE2
  3B (5 GB, solo uso no comercial) o MiniMax Music 3 (15 GB, más calidad, uso comercial permitido mostrando su nombre;
  mejor con una gráfica de 16 GB), con **Descargar el modelo de música**, **Instalar el motor** si falta y **Quitar el
  modelo de música**; avisa si el equipo tiene poca memoria. No imita a artistas reales ni copia canciones: el estilo se
  describe con géneros, tempo, instrumentos y voz, y la letra es original.
- **Datos y privacidad:** «Qué sale de este equipo» (qué recibe cada servicio con los ajustes de ahora) y «En este
  equipo»: la carpeta de datos (**Abrir carpeta**).
  - **Conversaciones:** **Exportar conversaciones (Markdown)…**, liberar espacio de imágenes sin usar y borrar todas las
    conversaciones.
- **Registro del modelo:** el registro del motor llama.cpp (para diagnosticar) y **Actualizar**.
- **Atajos de teclado:** la lista de atajos.
- **Actualizaciones:** todo lo que se actualiza, en un solo sitio.
  - **Jayth:** la versión instalada, **Buscar actualizaciones**, «Avisarme cuando haya una versión nueva de Jayth» y
    «Descargar las actualizaciones en segundo plano e instalarlas al cerrar Jayth».
  - **Motores y modelos:** lo que Jayth usa por dentro para cada cosa: el motor de los modelos (llama.cpp, también para
    la voz y la memoria), el de las imágenes (stable-diffusion.cpp), los modelos de imágenes, voz y memoria, y los
    entornos de Python del dictado, las voces naturales y el análisis de datos. «Cuando haya una versión nueva»:
    Avisarme (por defecto), instalarla sola en segundo plano o nada (la buscas tú). «Versiones anteriores»: conservar la
    anterior para poder volver a ella (por defecto), borrarlas al actualizar para ahorrar espacio o conservarlas todas.
    **Buscar versiones nuevas ahora** y la lista de lo instalado: versión, tamaño, la versión nueva si la hay y las
    anteriores guardadas; cada uno con su propio modo (Como el general, Automático, Avisarme o Solo cuando lo pida) y
    los botones **Actualizar a…**, **Volver a…** y **Borrar las anteriores**.
    - Cómo funciona: se busca una vez por semana. Lo nuevo se instala al lado de lo que funciona, se comprueba que
      arranca y solo entonces se usa; si falla, sigues con lo que tenías. De los motores se ofrecen las compilaciones
      oficiales con al menos un día publicadas; los modelos nuevos llegan por el catálogo del proyecto (sin esperar a
      una versión de Jayth) y los entornos de Python, a versiones ya probadas. Todo se descarga de fuentes oficiales y
      se comprueba con SHA-256. Si el modelo no arranca con un motor recién actualizado, Jayth vuelve solo al anterior
      y no vuelve a ofrecer esa versión. Al volver a una versión anterior, ese componente queda en «Solo cuando lo
      pida». Una compilación propia del motor no se toca.
  - **Modelos de texto:** «Avisarme cuando se publique una versión nueva de mis modelos» (misma familia, tamaño y
    variante; se avisa, no se cambia solo).
- **Acerca de:** versión, autor y licencia (**Ver la licencia**, **Política de marca**), **Actualizaciones** y **Abrir
  en GitHub**.
  - **Comentarios:** **Informar de un error…** y **Sugerir una mejora…**.
  - **Apoyar a Jayth:** **Apoyar a Jayth** (abre la página con las formas de apoyar el proyecto) y **Dar una estrella en GitHub**.

## Personalización y memoria

En **Personalización** se le dice al agente cómo llamarte, qué saber de ti, cómo responder (estilo), en qué idioma
responder (Automático = el idioma de tu mensaje) e instrucciones adicionales. La **memoria** guarda preferencias
duraderas entre conversaciones (el agente las guarda cuando se las dices, p. ej. «uso pnpm»); se revisa, edita o borra
en Personalización › Memoria y se puede apagar. El chat temporal no la usa.

## Asistentes y habilidades

Menú del perfil › **Asistentes y habilidades**. Un **asistente** es un agente con instrucciones y archivos de referencia
propios (p. ej. «Corrector de estilo»); se elige con **+ › Usar un asistente** en el cuadro de mensaje. Una
**habilidad** es un procedimiento que el agente usa cuando encaja con la tarea (p. ej. «Redactar informes ejecutivos y
entregarlos en Word»); se crean, importan, activan o desactivan en la pestaña Habilidades (**Añadir ejemplos** trae
algunas de muestra).
**Importar…** acepta una carpeta con `SKILL.md`, un `.md` suelto o un `.zip` como los de las tiendas de habilidades
(también paquetes con varias); si una trae frases típicas de inyección de instrucciones, Jayth lo avisa.

## Tareas programadas

Menú del perfil › **Tareas programadas**. Una tarea es un encargo que el agente hace solo a su hora (Una vez, Cada día,
De lunes a viernes, Cada semana en los días elegidos o Cada cierto tiempo) y avisa al terminar: **Nueva tarea**, nombre, qué debe hacer, cuándo, cómo actúa (permisos),
**Ejecutar ahora** y **Ver último resultado**. Las tareas se ejecutan mientras Jayth esté abierto (también en la bandeja).
El agente también puede programarlas si se le pide. Si una tarea falla (sin internet, el modelo no responde…), Jayth la
vuelve a intentar a los 2, 10, 30 y 120 minutos antes de darla por perdida, y te avisa.

## Ventana rápida

Una barrita para preguntar a Jayth desde cualquier programa: atajo **Ctrl+Alt+J** (se cambia o desactiva en Ajustes ›
General › Atajo de la ventana rápida) o **Pregunta rápida** en la bandeja. **Con captura** adjunta una imagen de lo que
había en la pantalla (Ctrl+S). Enter envía, Esc cierra.

## Conectores MCP y búsqueda web

- **Conectores MCP** (Ajustes › Herramientas): amplían las herramientas del agente con el estándar Model Context
  Protocol (archivos, memoria, navegador Playwright, Git, Fetch, GitHub…). Hay plantillas que rellenan el formulario;
  pueden ser un programa del equipo (comando y argumentos, muchos necesitan Node.js o uv) o un servicio remoto
  (dirección y clave). **Añadir y probar** los conecta; si el servicio pide iniciar sesión, se abre su página
  (después, **Iniciar sesión** o **Cerrar sesión** en su fila).
- **Servicios con tu cuenta** (Ajustes › Herramientas): todo es opcional; Jayth funciona en local y sin internet. Hay
  fichas para Higgsfield (imágenes y vídeo con IA en la nube, con tus créditos), Notion, Canva, Gmail, Google Drive,
  Google Calendar, Linear, Jira y Confluence, y Hugging Face (sin cuenta). **Conectar** abre la página del servicio en
  el navegador: el usuario inicia sesión allí y autoriza; Jayth nunca ve la contraseña y guarda el permiso cifrado en
  el equipo (se renueva solo). **Desconectar** lo olvida. Gmail, Drive y Calendar piden antes **Configurar Google…**:
  crear una vez un «ID de cliente de OAuth» de tipo «App de escritorio» en Google Cloud (con las API de MCP activadas y
  el correo como usuario de prueba) y pegar su ID y su secreto; sirve para los tres.
- Si una tarea lo necesita, el agente puede proponer conectar un servicio: aparece su ficha en el chat con
  **Conectar** y, al terminar, **Continuar**. Lo que cambie algo en la cuenta (enviar, publicar, gastar créditos)
  siempre pide aprobación, también en modo Automático; leer no.
- **Búsqueda web:** funciona sin configurar nada: DuckDuckGo y, si pide verificación (Jayth no se la salta), Bing a través del motor del navegador integrado, sin mostrarlo. Wikipedia queda como último recurso. Una clave de Brave Search o una instancia propia de SearXNG son opcionales.

## Idioma de la interfaz

Jayth está en español, inglés, portugués (Brasil), francés, alemán, italiano,
japonés y chino simplificado. La primera vez usa el idioma del
sistema (si no es ninguno de estos, inglés); se cambia en **Ajustes ›
General › Idioma de la interfaz** y Jayth ofrece reiniciarse para aplicarlo. El idioma en que responde el agente es
aparte: por defecto, el del mensaje del usuario (Ajustes › Personalización › Idioma de las respuestas).

## Actualizaciones

Cuando hay una versión nueva, Jayth la descarga en segundo plano (el botón de la barra lateral muestra «Descargando
actualización… %») sin interrumpir nada. Al terminar, el botón pasa a **Reiniciar para actualizar**: al pulsarlo, Jayth se
cierra, se instala la versión nueva (con una ventanita «Actualizando…») y se vuelve a abrir. Si no se pulsa, se instala
sola al cerrar Jayth. Al abrir la versión nueva sale un aviso con enlace a las **Novedades**. Se puede buscar a mano en el
menú del perfil › **Buscar actualizaciones** y desactivar la descarga automática en Ajustes › Actualizaciones.
Conversaciones, ajustes y modelos se conservan al actualizar.

## Dónde se guarda todo

- **Ajustes, conversaciones, motor y modelos:** Windows `%LOCALAPPDATA%\Jayth`, macOS `~/Library/Application
  Support/Jayth`, Linux `~/.local/share/jayth` (la ruta real de este equipo va en los datos de esta versión).
- **Carpeta de trabajo del modo Chat:** por defecto `Documentos/Jayth`; se cambia en Ajustes › Agente y permisos.
- **Carpeta de modelos:** se cambia en Ajustes › Modelos. Los modelos de imagen van en su subcarpeta `imagen`, y el
  motor de imágenes, junto al de llama.cpp (`runtime/imagen`).
- **Si algo se daña:** Jayth guarda una copia del archivo dañado y recupera lo que se pueda leer. Si el disco se llena,
  lo avisa y vuelve a intentar el guardado solo.
- **Modo portátil:** un archivo `portable.txt` junto al programa guarda todo en `userdata/` a su lado (para un USB).
- **Privacidad:** todo se queda en el equipo; Jayth no envía conversaciones ni archivos a ningún servidor. Solo usa
  internet para descargar modelos y motores, buscar actualizaciones y las herramientas web que el usuario permita (o al
  usar un modelo por API, que recibe los mensajes de esa conversación). Los comentarios e informes solo salen del equipo cuando el usuario pulsa **Enviar**.
- **Desinstalar:** Windows, Configuración › Aplicaciones › Jayth › Desinstalar; macOS, arrastrar Jayth a la Papelera;
  Linux, borrar el AppImage. Los datos y modelos no se borran al desinstalar.

## Comentarios y ayuda

Menú del perfil › **Enviar comentarios…** o **Informar de un error…** (también en Ajustes › Acerca de): el usuario
revisa el texto antes de enviarlo. Debajo de cada respuesta, **Informar de un problema con esta respuesta**. Con **Enviar**, el comentario llega directamente y en privado al equipo de Jayth (no se publica ni hace falta cuenta); **Publicar en GitHub** abre en su lugar una incidencia pública en GitHub. Si Jayth tiene un error inesperado, lo guarda en el equipo (sin rutas personales) y ofrece **Enviar informe…**; nunca lo envía solo. El
proyecto está en https://github.com/Json-Tuiran/jayth.ai (descargas en Releases).

## Problemas frecuentes

- **«El modelo está apagado» o no responde:** pulsar **Encender modelo** (o escribir: Jayth lo enciende solo). Si no
  arranca, el motivo sale en el aviso y en Ajustes › Registro del modelo; suele ser memoria insuficiente: elegir una
  cuantización más pequeña, bajar la **Memoria de la conversación (contexto)** o usar **Contexto comprimido**.
- **Va lento:** en equipos sin GPU los modelos grandes tardan; probar un modelo más pequeño, bajar el esfuerzo a Bajo
  o, con GPU NVIDIA, comprobar que el motor es CUDA (Ajustes › Rendimiento › Cambiar o actualizar el motor…).
- **No encuentra el modelo («No encuentro el archivo…»):** pulsar **Buscarlo** o, en Modelos, **Localizar…** o
  **Buscar en una carpeta…**.
- **No ve las imágenes:** el modelo necesita visión (proyector); al añadirlo, marcar «Que pueda ver imágenes». Comprobar
  Ajustes › Agente y permisos › Enviar capturas e imágenes al modelo.
- **No crea imágenes o falla al crearlas:** instalar el generador en Ajustes › Imágenes y comprobar que «Permitir que el
  agente cree imágenes» está marcado. Si se queda sin memoria, elegir un tamaño menor o FLUX.2 [klein] y cerrar otros
  programas; el detalle del último intento está en el registro `imagen.log` de la carpeta de datos.
- **No puede usar internet o el ratón:** revisar Ajustes › Herramientas (acceso a internet, control del ordenador y la
  lista de herramientas).
- **Windows muestra «Windows protegió su PC»:** el instalador aún no está firmado: Más información › Ejecutar de todas
  formas. **macOS:** la primera vez, clic derecho sobre Jayth › Abrir.
- **El agente no deja volver a un mensaje:** esperar a que termine o detenerlo; los mensajes ya resumidos no se pueden
  rebobinar (usar Nueva conversación).
- **Una pestaña del editor marca ⚠:** no se pudo guardar (archivo de solo lectura o carpeta protegida); el motivo sale
  al pasar el ratón por la pestaña.
