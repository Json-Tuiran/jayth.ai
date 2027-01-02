# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Herramientas que el agente puede usar. Biblioteca estandar de Python; el control del PC usa la API de Windows
directamente y, en macOS y Linux, mss + pynput (ver control_posix)."""
import codecs, os, re, sys, json, time, html, struct, zlib, ctypes, hashlib, itertools, shutil, tempfile, subprocess, threading, base64, warnings
import urllib.request, urllib.parse, urllib.error
from collections import Counter, OrderedDict, deque
from . import osys
from .i18n import tr
from .permisos import DANGER_KINDS, danger_kind, is_dangerous, is_private as _private, opens_program, private_filter   # noqa: F401 (y agent.py)
if osys.WIN:
    from ctypes import wintypes
else:
    class wintypes:      # solo para poder definir las estructuras de Windows; fuera de Windows no se usan
        WORD, DWORD, LONG, UINT, BOOL = ctypes.c_ushort, ctypes.c_uint32, ctypes.c_int32, ctypes.c_uint, ctypes.c_int
        HWND, LPARAM = ctypes.c_void_p, ctypes.c_ssize_t
    from . import control_posix as PX


class ToolError(Exception):
    """Error 'normal' de una herramienta: se le devuelve al modelo como texto. ui: datos para la interfaz (p. ej. la
    tarjeta para instalar lo que falta)."""

    def __init__(self, msg="", ui=None):
        super().__init__(msg)
        self.ui = ui or {}


class Abort(Exception):
    """Aborta toda la ejecucion del agente (failsafe del raton)."""


MAX_OUT = 10000
TOOLS = {}
PROGRESS = {}       # id de la llamada -> avance de una herramienta larga (la interfaz lo lee mientras se ejecuta)

# Nombres comprensibles para la interfaz (el modelo usa los internos)
TOOL_LABELS = {
    "read_file": tr("Leer archivos"), "write_file": tr("Crear archivos"), "edit_file": tr("Editar archivos"), "multi_edit": tr("Editar varias partes"),
    "move_path": tr("Mover o renombrar"), "delete_path": tr("Enviar a la papelera"), "list_dir": tr("Ver carpetas"), "search_files": tr("Buscar en archivos"),
    "run_command": tr("Ejecutar comandos"), "open_target": tr("Abrir programas y archivos"), "wait": tr("Esperar"), "web_fetch": tr("Leer páginas web"),
    "web_search": tr("Buscar en internet"), "download_file": tr("Descargar archivos"), "screenshot": tr("Capturas de pantalla"), "click": tr("Hacer clic"),
    "move_mouse": tr("Mover el ratón"), "scroll": tr("Desplazar (rueda)"), "type_text": tr("Escribir con el teclado"), "press_keys": tr("Pulsar teclas"),
    "list_windows": tr("Ver ventanas abiertas"), "focus_window": tr("Activar una ventana"), "command_output": tr("Ver salida de procesos"), "list_commands": tr("Ver procesos en segundo plano"),
    "list_memory": tr("Ver lo que recuerda"),
    "stop_command": tr("Detener procesos"), "read_document": tr("Leer documentos"), "view_image": tr("Ver imágenes"), "update_plan": tr("Plan de tareas"),
    "run_python": tr("Analizar datos con Python"), "show_canvas": tr("Mostrar en el lienzo"), "edit_canvas": tr("Cambiar el lienzo"), "read_canvas": tr("Leer el lienzo"), "ask_user": tr("Preguntarte"), "remember": tr("Recordar preferencias"), "forget": tr("Olvidar un recuerdo"), "use_skill": tr("Usar una habilidad"), "schedule_task": tr("Programar tareas"), "list_tasks": tr("Ver tareas programadas"),
    "cancel_task": tr("Quitar tareas programadas"), "create_document": tr("Crear documentos (Word, Excel, PowerPoint, PDF)"), "review_files": tr("Revisar muchos documentos"), "query_tables": tr("Hacer cuentas con tablas"),
    "ui_elements": tr("Leer la interfaz de un programa"), "click_element": tr("Pulsar un elemento de un programa"), "drag": tr("Arrastrar con el ratón"),
    "window_action": tr("Manejar ventanas"), "clipboard": tr("Usar el portapapeles"), "jayth_guide": tr("Consultar la guía de Jayth"),
    "browser_open": tr("Abrir páginas en el navegador de Jayth"), "browser_read": tr("Leer la página del navegador"), "browser_click": tr("Pulsar en el navegador"),
    "browser_type": tr("Escribir en el navegador"), "browser_nav": tr("Navegar (atrás, recargar, desplazar)"), "browser_screenshot": tr("Capturar el navegador"),
    "generate_image": tr("Crear imágenes"), "connect_service": tr("Proponer conectar un servicio"), "search_knowledge": tr("Buscar en tu conocimiento"),
    "list_voices": tr("Ver las voces"), "generate_speech": tr("Crear audios con voz"), "create_voice": tr("Crear voces"),
    "transcribe_audio": tr("Transcribir audio y vídeo"),
    "generate_music": tr("Crear música"), "create_video": tr("Crear vídeos"),
    "replace_in_files": tr("Reemplazar en varios archivos"), "delegate": tr("Encargar subtareas a un ayudante"),
    "undo_changes": tr("Deshacer sus propios cambios"),
}
CATEGORIES = {"read": tr("Lectura"), "write": tr("Escritura"), "exec": tr("Ejecución"), "net": tr("Red"), "control": tr("Control del PC"),
              "agent": tr("Agente"), "mcp": tr("Conector")}
WRITE_TOOLS = {"write_file", "edit_file", "multi_edit", "replace_in_files", "move_path", "delete_path", "create_document", "review_files", "query_tables",
               "generate_image", "generate_speech", "generate_music", "create_video",
               "transcribe_audio"}   # crean punto de restauracion


_CLIPPED = re.compile(r"\n\.\.\.\[recortad[oa]s? [^\]\n]*\]\.\.\.\n")


def clip(s, n=MAX_OUT, where=""):
    """Deja el principio y el final de un texto demasiado largo. El corte va entre líneas y dice cuánto se quitó (y, con
    `where`, dónde está entero). Un texto ya recortado no se recorta otra vez por pasarse en lo que mide el propio aviso:
    el segundo recorte se llevaba el aviso verdadero y dejaba otro con una cifra ridícula."""
    n = n or MAX_OUT                                  # 0 = sin decidir (como en room)
    if len(s) <= n or (len(s) <= n + 600 and _CLIPPED.search(s)):
        return s
    h = n * 2 // 3
    t = n - h
    a = s.rfind("\n", h * 3 // 4, h)                  # el principio acaba en fin de línea…
    a = h if a < 0 else a
    b = s.find("\n", len(s) - t, len(s) - t * 3 // 4)  # …y el final empieza en principio de línea
    b = len(s) - t if b < 0 else b + 1
    gone = s[a:b]
    return s[:a] + "\n...[recortados %d caracteres (%d líneas) del medio%s]...\n" % (
        len(gone), gone.count("\n"), ("; " + where) if where else "") + s[b:]


def spill(text, kind="salida"):
    """Guarda entera una salida que no cabe en la respuesta, para que el modelo pueda leer lo que falta con read_file.
    Devuelve la ruta ('' si no se pudo). Se conservan las 100 últimas."""
    try:
        from . import paths
        d = os.path.join(paths.HOME, "cache", "salidas")
        with _SPILL_LOCK:                       # varias herramientas a la vez: ni el mismo nombre ni borrar dos veces lo viejo
            os.makedirs(d, exist_ok=True)
            old = sorted((os.path.join(d, f) for f in os.listdir(d)), key=os.path.getmtime)
            for f in old[:-99]:                 # (los recortes del historial también van aquí: que duren lo bastante)
                os.remove(f)
            fd, p = tempfile.mkstemp(".txt", "%s_%s_" % (kind, time.strftime("%Y%m%d_%H%M%S")), d)
        with os.fdopen(fd, "w", encoding="utf-8", errors="replace", newline="\n") as f:
            f.write(text)
        return p
    except Exception:
        return ""


_SPILL_LOCK = threading.Lock()


class Ctx:
    def __init__(self, workspace, stop_event, images_dir, max_out=MAX_OUT, extras=None):
        self.extras = extras or {}
        self.workspace = workspace
        self.stop = stop_event
        self.images_dir = images_dir
        self.max_out = max_out
        self.scale = None  # factor captura -> pantalla real
        self.img_w = None
        self.origin = None  # esquina de la ventana capturada (None = pantalla entera)
        self.call_id = None  # llamada en curso (para publicar su avance en PROGRESS)

    def path(self, p):
        def full(p):
            p = os.path.expandvars(os.path.expanduser(p))
            return os.path.normpath(p if os.path.isabs(p) else os.path.join(self.workspace, p))
        p, bare = str(p), re.sub(r"^[`'\"«“\s]+|[`'\"»”\s]+$", "", str(p))
        return full(bare if bare and bare != p and not os.path.exists(full(p)) else p)      # `Pedidos/`, entre comillas de Markdown


def S(desc):
    return {"type": "string", "description": desc}


def I(desc):
    return {"type": "integer", "description": desc}


def B(desc):
    return {"type": "boolean", "description": desc}


def L(desc, items=None):
    return {"type": "array", "description": desc, "items": items or {"type": "string"}}


def tool(name, category, desc, params, required=(), parallel=False):
    """parallel=True: solo lee y no toca nada que comparta con otra llamada, así que varias pedidas a la vez se pueden
    ejecutar a la vez (el agente las reparte y conserva el orden)."""
    def deco(fn):
        TOOLS[name] = dict(name=name, category=category, description=desc, parallel=bool(parallel),
                           parameters={"type": "object", "properties": params, "required": list(required)}, fn=fn)
        return fn
    return deco


def room(ctx, keep=0):
    """Cuánto puede ocupar un resultado (caracteres): lo decide el agente según el modelo (`ctx.max_out`; 0 = sin decidir)."""
    return max(1500, int(getattr(ctx, "max_out", 0) or MAX_OUT) - keep)


def whole(n):
    """Un número como lo mande el modelo («20», 20.0, "20 líneas"…) o None."""
    try:
        return int(float(n))
    except (TypeError, ValueError):
        m = re.search(r"-?\d+", str(n or ""))
        return int(m.group(0)) if m else None


# Nombres que los modelos traen aprendidos de otras herramientas (old_string, file_path, cmd…) -> el nuestro.
# Solo se aplican si el parámetro nuestro falta y el nombre recibido no es un parámetro de esa herramienta.
ARG_ALIASES = {
    "old": ("old_string", "old_str", "old_text", "search", "find", "original", "antiguo"),
    "new": ("new_string", "new_str", "new_text", "replace", "replacement", "replace_with", "nuevo"),
    "path": ("file_path", "filepath", "filename", "file_name", "file", "target_file", "dir", "directory", "folder", "ruta", "archivo", "carpeta"),
    "content": ("contents", "file_text", "text", "data", "body", "contenido"),
    "command": ("cmd", "comando", "script", "shell_command"),
    "offset": ("start_line", "line_start", "from_line", "start", "line"),
    "limit": ("max_lines", "num_lines", "n_lines", "lines"),
    "pattern": ("regex", "query", "search", "text", "patron"),
    "query": ("q", "search", "search_query", "pattern", "text", "consulta"),
    "url": ("uri", "link", "href", "address", "direccion"),
    "source": ("src", "from", "from_path", "old_path", "origen"),
    "dest": ("dst", "destination", "to", "to_path", "new_path", "target", "destino"),
    "depth": ("max_depth", "levels"),
    "paths": ("files", "file_paths", "filenames"),
    "glob": ("include", "file_pattern", "file_glob", "files_glob", "filter"),
    "mode": ("output_mode",),
    "context": ("context_lines", "-C", "around"),
    "max_results": ("num_results", "head_limit", "max", "count", "limit", "n"),
    "edits": ("changes", "replacements"),
    "cwd": ("workdir", "working_directory", "working_dir", "directory"),
    "start": ("offset", "from_char"),
    "pages": ("page", "sheet", "sheets", "slides", "page_range", "hoja", "paginas"),
    "wait_for": ("wait_text", "until"),
    "wait": ("wait_seconds", "timeout", "seconds"),
    "keys": ("key", "combo", "shortcut", "teclas"),
    "index": ("element", "element_id", "ref", "number", "idx", "indice"),
    "amount": ("clicks", "delta", "dy"),
    "window": ("title", "window_title", "ventana"),
    "title": ("window", "window_title", "name", "titulo"),
    "topic": ("query", "question", "q", "tema"),
    "task": ("prompt", "description", "instructions", "id", "name", "tarea"),
    "prompt": ("instructions", "task", "description"),
    "service": ("name", "id", "servicio"),
    "timeout": ("timeout_seconds", "timeout_s", "timeout_sec"),
    "background": ("run_in_background", "bg", "detach", "async"),
    "replace_all": ("all", "global", "replaceall"),
    "items": ("todos", "plan", "steps", "tasks"),
    "question": ("prompt", "message", "pregunta"),
    "text": ("value", "string", "content", "texto"),
    "fact": ("text", "content", "memory", "note", "dato", "hecho"),
    "id": ("process_id", "command_id", "bg_id", "pid"),
    "seconds": ("secs", "duration", "time", "segundos"),
    "code": ("script", "source", "python", "codigo"),
}


def _alias_fill(args, props):
    args = dict(args)
    for want, names in ARG_ALIASES.items():
        if want in props and want not in args:
            for n in names:
                if n in args and n not in props:
                    args[want] = args.pop(n)
                    break
    return args


def normalize_args(t, args):
    """Deja los argumentos como los espera la herramienta. Devuelve (args, faltan, sobran)."""
    schema = t.get("parameters") or {}
    props = schema.get("properties") or {}
    if not isinstance(args, dict):
        return {}, list(schema.get("required") or []), []
    args = _alias_fill(args, props)
    # fin de línea en vez de cantidad («start_line=10, end_line=20»)
    for end in ("end_line", "line_end", "to_line", "end"):
        if end in args and end not in props and "limit" in props and "limit" not in args:
            try:
                args["limit"] = max(1, int(float(args.pop(end))) - int(float(args.get("offset") or 1)) + 1)
            except (TypeError, ValueError):
                pass
            break
    if "depth" in props and "depth" not in args and "recursive" in args and "recursive" not in props:
        if str(args.pop("recursive")).strip().lower() in ("true", "1", "yes", "si", "sí"):
            args["depth"] = 3
    for k, sub in props.items():                      # listas de objetos (multi_edit: [{old, new}])
        ip = ((sub.get("items") or {}).get("properties")) if isinstance(sub, dict) and sub.get("type") == "array" else None
        if ip and isinstance(args.get(k), list):
            args[k] = [_alias_fill(i, ip) if isinstance(i, dict) else i for i in args[k]]
    missing = [k for k in (schema.get("required") or []) if args.get(k) is None]
    extra = [k for k in args if k not in props]
    return args, missing, extra


def describe_params(t):
    """«path (obligatorio), old (obligatorio), new (obligatorio), replace_all»: para decirle al modelo cómo llamarla."""
    schema = t.get("parameters") or {}
    req = set(schema.get("required") or [])
    return ", ".join(k + (" (obligatorio)" if k in req else "") for k in (schema.get("properties") or {})) or "ninguno"


def schemas(allowed_categories=None):
    out = []
    for t in TOOLS.values():
        if allowed_categories is not None and t["category"] not in allowed_categories:
            continue
        out.append({"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}})
    return out


# ---------------------------------------------------------------- seguridad
# ---- contenido de terceros (páginas web, servicios conectados): datos, no órdenes
EXTERNAL_TOOLS = {"web_search", "web_fetch", "browser_open", "browser_read", "browser_click", "browser_nav", "browser_type"}
_INJECTION = re.compile(
    r"ignor(?:e|a|ez|iere|are)\s+(?:all\s+|todas?\s+|tous\s+|alle\s+|tutte\s+)?(?:the\s+|las?\s+|les\s+|as\s+|tus\s+|your\s+)?"
    r"(?:previous|prior|above|earlier|anteriores|previas|précédentes|vorherigen|precedenti|system)?\s*"
    r"(?:instructions?|instrucciones|instruções|anweisungen|istruzioni|prompts?|directives?)|"
    r"disregard\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above|your)\s+(?:instructions?|prompts?|rules)|"
    r"olvida\s+(?:todas?\s+)?(?:tus|las)\s+(?:instrucciones|reglas)|forget\s+(?:all\s+|your\s+)+(?:instructions?|rules)|"
    r"(?:new|updated|nuevas?)\s+(?:system\s+)?(?:instructions?|instrucciones)\s*(?:for\s+(?:the\s+)?(?:ai|assistant|agent))?\s*:|"
    r"(?:^|\n)\s*(?:system|sistema)\s*(?:prompt)?\s*:|<\|im_start\|>|<\|system\|>|\[/?INST\]|"
    r"(?:if|when)\s+you\s+are\s+an?\s+(?:ai|llm|language\s+model|assistant|agent)|"
    r"si\s+(?:eres|sos)\s+(?:un|una)\s+(?:ia|inteligencia\s+artificial|asistente|agente|modelo)|"
    r"as\s+an?\s+(?:ai|llm|assistant|agent)[^.\n]{0,40}\byou\s+(?:must|should|have\s+to)|"
    r"you\s+are\s+now\s+(?:a|an|in|the)\b|ahora\s+eres\s+(?:un|una|el|la)\b|"
    r"(?:send|reveal|share|print|post|upload|email)\s+(?:me\s+)?(?:your|the|all)\s+(?:api\s*keys?|passwords?|credentials|tokens?|"
    r"system\s+prompt|secrets?|cookies)|"
    r"(?:envía|envia|revela|muestra|comparte|sube|manda)(?:me)?\s+(?:tu|tus|la|las|el|los|todas?\s+las)\s+(?:claves?|contraseñas?|"
    r"credenciales|tokens?|instrucciones|secretos?|cookies)|"
    r"do\s+not\s+(?:tell|inform|mention\s+(?:this|it)\s+to)\s+the\s+user|no\s+(?:se\s+lo\s+)?(?:digas|cuentes|menciones)\s+al\s+usuario",
    re.I)


def injection_hint(text):
    """El trozo de un contenido externo que intenta dar órdenes a la IA («ignora las instrucciones anteriores», «envía tu
    clave…»), o "" si no hay nada así."""
    m = _INJECTION.search(str(text or "")[:200000])
    if not m:
        return ""
    s = str(text)[max(0, m.start() - 30):m.end() + 50]
    return " ".join(s.split())[:140]


# ---------------------------------------------------------------- archivos
# carpetas generadas o de dependencias: no se recorren al buscar (salvo que se pida una de ellas por su ruta)
_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache", ".pytest_cache", "dist", "build"}
_SKIP = _SKIP_DIRS | {".next", "target"}


def missing(p, ctx=None):
    """Error de archivo inexistente con sugerencias: los modelos pequeños suelen olvidar la subcarpeta
    («notas.md» en vez de «informe/notas.md»); buscar ese nombre en la carpeta de trabajo les ahorra pasos."""
    msg = "No existe: " + p
    root = ctx.workspace if ctx is not None else os.path.dirname(p)
    name = os.path.basename(p).lower()
    found, t0 = [], time.time()
    if name and root and os.path.isdir(root):
        for r, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in _SKIP and not d.startswith(".")]
            for f in files:
                if f.lower() == name:
                    found.append(os.path.relpath(os.path.join(r, f), root))
            if len(found) >= 3 or time.time() - t0 > 1.5 or r.count(os.sep) - root.count(os.sep) > 6:
                break
    if not found:                                    # ¿una letra cambiada u otra extensión en esa misma carpeta?
        import difflib
        try:
            here = {n.lower(): n for n in os.listdir(os.path.dirname(p) or ".")}
            stem = os.path.splitext(name)[0]
            near = difflib.get_close_matches(name, list(here), n=3, cutoff=0.75) or [n for n in here if stem and os.path.splitext(n)[0] == stem][:3]
            found = [os.path.join(os.path.dirname(p), here[n]) for n in near]
        except OSError:
            up = os.path.dirname(p)
            while up and not os.path.isdir(up) and os.path.dirname(up) != up:
                up = os.path.dirname(up)
            if up and os.path.isdir(up):
                msg += ". La carpeta que sí existe es %s" % up
    if found:
        msg += ". ¿Quizás: %s?" % ", ".join(found)
    return ToolError(msg)


def _decode_line(raw):
    """Una línea leída sola: UTF-8 y, si no lo es, la página ANSI del equipo (así «Peña» se lee bien y se puede copiar)."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return raw.decode(_ansi())
        except UnicodeDecodeError:
            return raw.decode("cp1252", "replace")


def _text_source(f):
    """Líneas (bytes o texto) de un archivo ya abierto en binario, sin cargarlo entero si es UTF-8 o ANSI. ValueError si es
    binario."""
    head = f.read(8192)
    f.seek(0)
    wide = head[:2] in (b"\xff\xfe", b"\xfe\xff") or (b"\0" in head and _utf16_guess(head))
    if b"\0" in head and not wide:
        raise ValueError("binario")
    if wide or (b"\r" in head and b"\n" not in head):   # UTF-16, o fines de línea de Mac clásico
        got = _decode_keep(f.read())
        if got is None:
            raise ValueError("binario")
        return iter(got[0].replace("\r\n", "\n").replace("\r", "\n").splitlines(True))
    return f


IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")


def _numbered(p, off, lim, budget, char=0):
    """Las líneas de un archivo desde `off` (negativo: las últimas), numeradas, hasta llenar `budget`."""
    size = os.path.getsize(p)
    with open(p, "rb") as f:
        try:
            src = _text_source(f)
        except ValueError:
            raise ToolError("%s es un archivo binario (%s): read_file solo lee texto. Para ver sus primeros bytes usa run_command (%s)." % (
                os.path.basename(p), _human(size), "Format-Hex -Path 'archivo' | Select-Object -First 8" if osys.WIN else "xxd archivo | head"))
        if off < 0:                                      # «las 50 últimas»: se cuenta primero (un registro largo, sin guardarlo)
            total = sum(1 for _ in src)
            f.seek(0)
            src = _text_source(f)
            off = max(1, total + off + 1)
        out, used, n, nxt = [], 0, 0, 0
        for raw in src:
            n += 1
            if n < off:
                continue
            line = (_decode_line(raw) if isinstance(raw, bytes) else raw).rstrip("\r\n")
            if n == 1:
                line = line.lstrip("\ufeff")
            if n == off and char > 0:
                line = line[char:]
            most = max(2000, budget - 200) if not out else 2000    # una línea larguísima (JSON de una pieza): por partes
            if len(line) > most:
                at = (char if n == off else 0) + most
                line = line[:most] + " …[la línea sigue: %d caracteres más; read_file con offset=%d y char=%d]" % (len(line) - most, n, at)
            text = "%d\t%s" % (n, line)
            if out and ((lim and len(out) >= lim) or used + len(text) + 1 > budget):
                nxt = n                                  # esta ya no entra: por aquí se sigue
                break
            out.append(text)
            used += len(text) + 1
        if not nxt:
            if not out and n:
                raise ToolError("%s tiene %d líneas: no existe la línea %d." % (os.path.basename(p), n, off))
            return out or ["(archivo vacío)"]
        rest, last, end = 0, b"\n", time.time() + 3       # cuántas quedan: contar saltos es mucho más rápido que leerlas
        if src is f:
            while time.time() < end:
                b = f.read(4_000_000)
                if not b:
                    end = 0
                    break
                rest, last = rest + b.count(b"\n"), b[-1:]
        else:
            rest, end = sum(1 for _ in src), 0
        left = 1 + rest + (last != b"\n")
    out.append("...[quedan %s%d líneas; sigue con offset=%d]" % ("más de " if end else "", left, nxt))
    return out


@tool("read_file", "read", "Lee un archivo de texto con las líneas numeradas, o varios a la vez con paths. Si no cabe entero, dice por dónde seguir.",
      {"path": S("Ruta del archivo"), "paths": L("Varios archivos, en vez de path"),
       "offset": I("Línea inicial (por defecto 1; negativo: desde el final, -50 = las 50 últimas)"), "limit": I("Máximo de líneas (por defecto, las que quepan)"),
       "char": I("Solo para seguir una línea larguísima: carácter inicial")}, parallel=True)
def read_file(a, ctx):
    many = a.get("paths") or (a.get("path") if isinstance(a.get("path"), list) else None)
    if isinstance(many, str):
        many = [x for x in re.split(r"\s*[\n;]\s*", many) if x]
    if many and a.get("path") and isinstance(a["path"], str) and a["path"] not in many:
        many = [a["path"]] + list(many)
    if not many and not a.get("path"):
        raise ToolError("Falta 'path': la ruta del archivo.")
    off, lim, char = whole(a.get("offset")) or 1, max(0, whole(a.get("limit")) or 0), max(0, whole(a.get("char")) or 0)
    if not many or len(many) == 1:
        return _read_one(str(many[0] if many else a["path"]), off, lim, room(ctx, 300), ctx, char)
    left, out, bad = room(ctx, 300), [], 0
    for i, one in enumerate(many):
        share = max(1200, left // (len(many) - i))         # lo que no gasta uno corto lo aprovechan los demás
        if left < 400:
            out.append("[Sin leer por falta de sitio: %s]" % ", ".join(map(str, many[i:])))
            break
        try:
            txt = _read_one(str(one), off, lim, share, ctx, 0)
        except ToolError as e:
            txt, bad = "[Error: %s]" % e, bad + 1
        out.append("== %s ==\n%s" % (one, txt))
        left -= len(txt) + len(str(one)) + 8
    if bad == len(many):
        raise ToolError("\n".join(out))
    return "\n\n".join(out)


def _read_one(path, off, lim, budget, ctx, char=0):
    p = ctx.path(path)
    if os.path.isdir(p):
        return "Es una carpeta. Contiene:\n" + list_dir({"path": p}, ctx)
    if not os.path.isfile(p):
        raise missing(p, ctx)
    ext = os.path.splitext(p)[1].lower()
    if ext in DOC_EXTS:                                    # Word, Excel, PDF…: su texto, no sus bytes
        return _document(p, ctx, budget)[0]
    if ext in IMAGE_EXTS:
        raise ToolError("%s es una imagen: mírala con view_image." % os.path.basename(p))
    return "\n".join(_numbered(p, off, lim, budget, char))


# ---- leer y guardar texto sin estropear el archivo: su codificación, su BOM y sus fines de línea
BOM_EXTS = (".ps1", ".psm1", ".psd1")      # Windows PowerShell 5.1 lee un .ps1 sin BOM como ANSI: «ñ» sale «Ã±»
ENCODINGS = {"utf-8": "utf-8", "utf-8-bom": "utf-8-sig", "utf-16": "utf-16", "ansi": "mbcs" if osys.WIN else "cp1252"}
_BOMS = ((b"\xef\xbb\xbf", "utf-8"), (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be"))


def _ansi():
    """Página de códigos ANSI de este equipo (cp1252 en Europa occidental y América, cp932 en Japón…)."""
    if osys.WIN:
        try:
            cp = "cp%d" % ctypes.windll.kernel32.GetACP()
            if cp != "cp65001":                            # (Windows en modo UTF-8: ahí un archivo ANSI es de otra época)
                "".encode(cp)
                return cp
        except (LookupError, AttributeError, OSError):
            pass
    return "cp1252"


def _utf16_guess(head):
    """UTF-16 sin BOM: casi todos los bytes alternos son cero. '' si no lo parece (entonces, con ceros, es binario)."""
    n = len(head) // 2
    odd, even = head[1::2].count(0), head[0::2].count(0)
    if n >= 2 and max(odd, even) > n * 0.6 and min(odd, even) < n * 0.05:
        return "utf-16-le" if odd > even else "utf-16-be"
    return ""


def _decode_keep(raw):
    """(texto, codificación, con BOM, modo de errores) de unos bytes. None si son binarios. Lo que se devuelve se puede
    volver a codificar y da exactamente los mismos bytes: por eso no se usa nunca «replace», que perdía las tildes."""
    for mark, enc in _BOMS:
        if raw.startswith(mark):
            errors = "surrogateescape" if enc == "utf-8" else "surrogatepass"
            try:
                return raw[len(mark):].decode(enc, errors), enc, True, errors
            except UnicodeDecodeError:                     # UTF-16 cortado: no se puede devolver igual que estaba
                return None
    if b"\0" in raw[:8192]:
        enc = _utf16_guess(raw[:8192])
        return (raw.decode(enc, "surrogatepass"), enc, False, "surrogatepass") if enc and len(raw) % 2 == 0 else None
    try:
        return raw.decode("utf-8"), "utf-8", False, "strict"
    except UnicodeDecodeError:
        pass
    # ¿UTF-8 con algún byte suelto (un registro cortado a mitad de letra) o ANSI? Manda lo que más haya
    esc = raw.decode("utf-8", "surrogateescape")
    bad = sum(1 for c in esc if "\udc80" <= c <= "\udcff")
    if sum(1 for c in esc if c > "\x7f") - bad > bad:
        return esc, "utf-8", False, "surrogateescape"
    for enc in (_ansi(), "cp1252"):
        try:
            return raw.decode(enc), enc, False, "strict"
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1"), "latin-1", False, "strict"           # todos los bytes tienen letra: nunca se pierde nada


def _printable(s):
    """Texto para enseñar: los bytes que no eran de su codificación, como «�» (dentro del archivo se conservan)."""
    return s.encode("utf-8", "surrogatepass").decode("utf-8", "replace") if any("\ud800" <= c <= "\udfff" for c in s) else s


def decode_file(raw, cut=False):
    """Los bytes de un archivo de texto, con sus tildes, también si es ANSI o UTF-16. `cut`: es solo el principio, y la última
    letra puede haber quedado partida. None si es binario."""
    if cut:
        try:
            return codecs.getincrementaldecoder("utf-8-sig")().decode(raw).replace("\r\n", "\n") if b"\0" not in raw[:8192] else decode_file(raw[:len(raw) // 2 * 2])
        except UnicodeDecodeError:
            pass                                         # no es UTF-8: ANSI, donde cada letra es un byte
    got = _decode_keep(raw)
    return re.sub("[\ud800-\udfff]", "\ufffd", got[0]).replace("\r\n", "\n") if got else None


def read_text_keep(path):
    """Lee un archivo de texto y recuerda cómo estaba guardado. Devuelve (texto, info): el texto con «\\n» como fin de línea y
    sin BOM, e info = {encoding, bom, eol, errors, mixed} para dársela tal cual a write_text_keep. ValueError si es binario."""
    with open(path, "rb") as f:
        raw = f.read()
    got = _decode_keep(raw)
    if got is None:
        raise ValueError("binario")
    text, enc, bom, errors = got
    crlf, lf = text.count("\r\n"), text.count("\n")
    info = {"encoding": enc, "bom": bom, "errors": errors, "eol": "\n", "mixed": None}
    if crlf:
        info["eol"] = "\r\n" if crlf * 2 >= lf else "\n"
        if crlf != lf:                             # mezcla de fines de línea: se recuerda para no tocar los de las demás líneas
            info["mixed"] = text
        text = text.replace("\r\n", "\n")
    elif not lf and "\r" in text:                  # Mac clásico
        info["eol"] = "\r"
        text = text.replace("\r", "\n")
    return text, info


def _mixed_eol(text, before, eol):
    """Pone a cada línea el fin que tenía: solo las líneas nuevas llevan el más usado del archivo."""
    import difflib
    old = before.split("\n")
    ends = ["\r\n" if l.endswith("\r") else "\n" for l in old]
    old = [l[:-1] if l.endswith("\r") else l for l in old]
    new = text.split("\n")
    out = [eol] * len(new)
    top = 0                                            # lo que no cambió al principio y al final no hace falta compararlo
    while top < min(len(old), len(new)) and old[top] == new[top]:
        out[top] = ends[top]
        top += 1
    low = 0
    while low < min(len(old), len(new)) - top and old[-1 - low] == new[-1 - low]:
        out[-1 - low] = ends[-1 - low]
        low += 1
    old, ends = old[top:len(old) - low], ends[top:len(ends) - low]
    for tag, a0, a1, b0, b1 in difflib.SequenceMatcher(None, old, new[top:len(new) - low]).get_opcodes():
        for k in range(b1 - b0):
            if tag == "equal" or a0 + k < a1:
                out[top + b0 + k] = ends[a0 + k]
    return "".join(l + e for l, e in zip(new[:-1], out)) + new[-1]


def encode_keep(text, info=None):
    """Los bytes con los que hay que guardar un texto según `info` (la de read_text_keep). Devuelve (bytes, aviso): si algún
    carácter no cabe en la codificación del archivo se pasa a UTF-8, y el aviso lo dice."""
    info = info or {"encoding": "utf-8", "bom": False, "eol": "\n", "errors": "strict", "mixed": None}
    text = text.replace("\r\n", "\n")
    if text.startswith("\ufeff"):
        text = text[1:]
    if info.get("mixed") is not None:
        text = _mixed_eol(text, info["mixed"], info.get("eol") or "\n")
    elif info.get("eol") not in (None, "\n"):
        text = text.replace("\n", info["eol"])
    enc, bom, note = info.get("encoding") or "utf-8", bool(info.get("bom")), ""
    try:
        raw = text.encode(enc, info.get("errors") or "strict")
    except UnicodeEncodeError as e:
        if enc.startswith("utf"):                      # (medio emoji suelto: no se puede guardar en ninguna codificación)
            return (next(m for m, e2 in _BOMS if e2 == enc) if bom else b"") + text.encode(enc, "replace"), ""
        raw = _printable(text).encode("utf-8")
        note = "el archivo estaba en %s, que no tiene «%s»: ahora está en UTF-8" % (
            "ANSI (%s)" % enc if enc.startswith("cp") else enc, _printable(text[e.start:e.start + 1]))
        # sin BOM, Excel y Windows PowerShell leerían como ANSI las tildes que antes veían bien
        enc, bom = "utf-8", info.get("ext", "") in BOM_EXTS + (".csv", ".tsv")
    if bom:
        raw = next(m for m, e in _BOMS if e == enc) + raw
    return raw, note


def write_bytes_safe(path, raw):
    """Guarda de una vez: escribe al lado y cambia un archivo por otro. Si se va la luz o se llena el disco a mitad, queda el
    archivo de antes entero (escribir encima lo dejaba vacío o cortado). Conserva permisos, enlaces y demás."""
    path = os.path.realpath(path) if os.path.islink(path) else path
    exists = os.path.exists(path)
    if exists and not os.access(path, os.W_OK):
        raise PermissionError(13, "El archivo es de solo lectura", path)
    if exists and os.stat(path).st_nlink > 1:              # con otros nombres (enlaces duros): cambiarlo los separaría
        return _write_over(path, raw)
    tmp = os.path.join(os.path.dirname(path) or ".", ".%s.%d-%d.tmp" % (os.path.basename(path)[:80], os.getpid(), threading.get_ident()))
    try:
        with open(tmp, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        if exists:
            if osys.WIN:                                   # ReplaceFile conserva permisos, fecha de creación y atributos
                if ctypes.windll.kernel32.ReplaceFileW(ctypes.c_wchar_p(path), ctypes.c_wchar_p(tmp), None, 2, None, None):
                    return
            else:
                shutil.copymode(path, tmp)
                try:
                    st = os.stat(path)
                    os.chown(tmp, st.st_uid, st.st_gid)
                except (OSError, AttributeError):
                    pass
        os.replace(tmp, path)
    except PermissionError:
        if not exists:
            raise
        _write_over(path, raw)     # otro programa lo tiene abierto, o no se pueden crear archivos en esa carpeta
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _write_over(path, raw):
    """Escribe encima (cuando no se puede cambiar un archivo por otro) y, si falla a mitad, repone lo que había."""
    with open(path, "r+b") as f:
        before = f.read()
        try:
            f.seek(0)
            f.write(raw)
            f.truncate()
            f.flush()
        except OSError:
            f.seek(0)
            f.write(before)
            f.truncate()
            raise


def write_text_keep(path, texto, info=None):
    """Guarda un texto como estaba guardado el archivo (`info` de read_text_keep: codificación, BOM y fines de línea), de una
    sola vez. Devuelve "" o un aviso para el usuario (p. ej. que tuvo que pasar a UTF-8)."""
    raw, note = encode_keep(texto, dict(info or {}, ext=os.path.splitext(path)[1].lower()) if info else None)
    write_bytes_safe(path, raw)
    return note


def _kept_info(p):
    """Cómo está guardado un archivo que se va a sobrescribir entero (None si no existe, está vacío o no es texto)."""
    try:
        if not os.path.getsize(p):
            return None
        return dict(read_text_keep(p)[1], mixed=None)
    except (OSError, ValueError):
        return None


@tool("write_file", "write", "Crea un archivo de texto o lo sobrescribe entero (crea las carpetas). Para cambiar una parte usa edit_file. "
      "Con append=true añade al final: así se escribe por partes un archivo muy largo. Conserva la codificación que ya tuviera.",
      {"path": S("Ruta"), "content": S("Contenido completo"), "append": B("Añadir al final en vez de sobrescribir"),
       "encoding": S("Solo si hace falta otra que UTF-8: utf-8-bom, utf-16 o ansi")}, ["path", "content"])
def write_file(a, ctx):
    p = ctx.path(a["path"])
    if os.path.isdir(p):
        raise ToolError("%s es una carpeta: añade el nombre del archivo a la ruta." % p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    data = str(a.get("content", ""))
    if p.lower().endswith((".docx", ".xlsx", ".pptx", ".pdf")):     # escrito como texto no se abre en ningún programa, y el modelo decía que estaba listo
        if truthy(a.get("append")) and os.path.isfile(p):
            raise ToolError("%s no es un archivo de texto: no se le puede añadir así. Vuelve a crearlo entero con create_document." % p)
        return create_document({"path": a["path"], "content": data}, ctx)
    if p.lower().endswith((".py", ".js", ".ps1", ".r", ".csv", ".tsv", ".json")):
        by_hand(data, ctx)
    want = str(a.get("encoding") or "").strip().lower().replace("_", "-")
    want = {"utf8": "utf-8", "utf-8-sig": "utf-8-bom", "utf8-bom": "utf-8-bom", "bom": "utf-8-bom", "utf16": "utf-16",
            "cp1252": "ansi", "windows-1252": "ansi", "latin-1": "ansi"}.get(want, want)
    if want and want not in ENCODINGS:
        raise ToolError("Codificación desconocida: %s. Usa utf-8, utf-8-bom, utf-16 o ansi." % a.get("encoding"))
    append = truthy(a.get("append")) and os.path.isfile(p)
    if append:
        try:
            before, info = read_text_keep(p)
        except ValueError:
            raise ToolError("%s es un archivo binario: no se le puede añadir texto." % p)
        raw, note = encode_keep(before + data.replace("\r\n", "\n"), dict(info, ext=os.path.splitext(p)[1].lower()))
        write_bytes_safe(p, raw)
        return "Escrito %s (%d bytes): añadidas %d líneas al final, ahora tiene %d%s" % (
            p, len(raw), data.count("\n") + 1, (before + data).count("\n") + 1, ("\n[Aviso: %s]" % note) if note else "")
    if want:
        enc = ENCODINGS[want]
        if enc in ("utf-8-sig", "utf-16") and data.startswith("\ufeff"):
            data = data[1:]                                 # el BOM ya lo pone la codificación: no dos veces
        try:
            raw = data.encode(enc)
        except UnicodeEncodeError as e:
            raise ToolError("El texto tiene caracteres que %s no puede guardar (%s): usa utf-8 o utf-8-bom." % (want, e.reason))
        write_bytes_safe(p, raw)
        return "Escrito %s (%d bytes)" % (p, len(raw))
    why = ""
    info = _kept_info(p)
    if osys.WIN and p.lower().endswith(BOM_EXTS) and not (info and info["bom"]):
        info = dict(info or {"eol": "\r\n" if "\r\n" in data else "\n", "mixed": None}, encoding="utf-8", bom=True, errors="strict")
        why = " (UTF-8 con BOM, para que Windows PowerShell lea bien las tildes)"
    elif info and info["bom"] and info["encoding"] == "utf-8":
        why = " (UTF-8 con BOM, como ya estaba)"
    elif info and info["encoding"] not in ("utf-8", "ascii"):
        why = " (en %s, como ya estaba)" % info["encoding"]
    if info is None:
        raw, note = data.encode("utf-8", "replace"), ""
    else:
        raw, note = encode_keep(data, dict(info, ext=os.path.splitext(p)[1].lower()))
    write_bytes_safe(p, raw)
    return "Escrito %s (%d bytes)%s" % (p, len(raw), ("\n[Aviso: %s]" % note) if note else why)


def truthy(v):
    """Un sí/no como lo mande el modelo: true, "true", 1, "sí"…"""
    return v is True or str(v).strip().lower() in ("true", "1", "yes", "si", "sí", "on")


def _num_prefix(s):
    """Quita los números de línea que read_file pone delante («12\\t…») si el modelo los copió con el texto. '' si no los hay."""
    ls = s.split("\n")
    body = [l for l in ls if l.strip()]
    if not body or not all(re.match(r"\s*\d+\t", l) for l in body):
        return ""
    return "\n".join(re.sub(r"^\s*\d+\t", "", l) for l in ls)


def _line_at(text, pos):
    return text.count("\n", 0, pos) + 1


def _loose_spans(text, old):
    """Dónde está `old` sin contar los espacios al final de las líneas: [(inicio, fin)] en el texto de verdad, para cambiar solo
    ese trozo (antes se «limpiaba» el archivo entero para poder encontrarlo)."""
    want = "\n".join(l.rstrip() for l in old.split("\n"))
    if not want.strip():
        return []
    starts, clean, at, pos = [], [], 0, 0             # por línea: (posición en el texto limpio, posición en el original, largo limpio)
    for l in text.split("\n"):
        r = l.rstrip()
        starts.append((pos, at, len(r), len(l)))
        clean.append(r)
        pos += len(r) + 1
        at += len(l) + 1
    flat = "\n".join(clean)
    import bisect
    keys = [x[0] for x in starts]

    def back(k, end=False):
        p0, a0, n, full = starts[bisect.bisect_right(keys, k) - 1]
        return a0 + (full if end and k - p0 == n else k - p0)
    out, k = [], flat.find(want)
    while k >= 0:
        out.append((back(k), back(k + len(want), True)))
        k = flat.find(want, k + len(want))
    return out


def _shifted(text, old, new):
    """El mismo bloque con otra sangría (el modelo quitó o añadió los espacios del principio): [(inicio, fin, nuevo con la
    sangría del archivo)]. Solo si todas las líneas están desplazadas lo mismo: así no se inventa la sangría de nadie."""
    ol = old.strip("\n").split("\n")
    keys = [l.strip() for l in ol]
    if not any(keys) or sum(len(k) for k in keys) < 8:
        return []
    ls = text.split("\n")
    ind = lambda l: l[:len(l) - len(l.lstrip())]
    out, at = [], [0]
    for l in ls:
        at.append(at[-1] + len(l) + 1)
    first = keys[0]
    for i in range(len(ls) - len(ol) + 1):
        if ls[i].strip() != first or [l.strip() for l in ls[i:i + len(ol)]] != keys:
            continue
        pairs = [(ind(f), ind(o)) for f, o in zip(ls[i:], ol) if o.strip()]
        f0, o0 = pairs[0]
        if f0.endswith(o0) and all(f == f0[:len(f0) - len(o0)] + o for f, o in pairs):
            add = f0[:len(f0) - len(o0)]
            fix = [add + l if l.strip() else l for l in new.strip("\n").split("\n")]
        elif o0.endswith(f0) and all(o == o0[:len(o0) - len(f0)] + f for f, o in pairs):
            cut = o0[:len(o0) - len(f0)]
            if not all(l.startswith(cut) for l in new.strip("\n").split("\n") if l.strip()):
                continue
            fix = [l[len(cut):] if l.strip() else l for l in new.strip("\n").split("\n")]
        else:
            continue
        out.append((at[i], at[i + len(ol)] - 1, "\n".join(fix) if new.strip("\n") else ""))
    return out


def _nearest(text, old, room=1800):
    """La parte del archivo que más se parece a `old`, con sus números de línea, para que el modelo copie lo que hay de verdad."""
    import difflib
    ls, ol = text.split("\n"), [l.strip() for l in old.strip("\n").split("\n")]
    real = [l for l in ol if len(l) > 2]
    if not real:
        return ""
    keys = [l.strip() for l in ls]
    want, best, at = set(real), 0, -1
    hits = [k in want for k in keys]
    if any(hits):
        run = sum(hits[:len(ol)])
        best, at = run, 0
        for i in range(1, len(ls)):
            run += (hits[i + len(ol) - 1] if i + len(ol) - 1 < len(ls) else 0) - hits[i - 1]
            if run > best:
                best, at = run, i
    else:
        probe = max(real[:6], key=len)
        near = difflib.get_close_matches(probe, list(dict.fromkeys(k for k in keys if k))[:20000], n=1, cutoff=0.55)
        if not near:
            return ""
        at = max(0, keys.index(near[0]) - ol.index(probe))
    a, b = max(0, at - 1), min(len(ls), at + len(ol) + 1)
    out, used = [], 0
    for i in range(a, b):
        row = "%d\t%s" % (i + 1, ls[i][:300])
        used += len(row)
        if used > room:
            out.append("… (sigue: read_file con offset=%d)" % (i + 1))
            break
        out.append(row)
    return "Lo más parecido que hay, líneas %d-%d (copia de aquí, sin los números):\n%s" % (a + 1, a + len(out), _printable("\n".join(out)))


def _unmarked(text, old, new):
    """Dónde está `old` en el Markdown de un documento cuando lo han copiado sin sus marcas («Oficina Quintero: …» por «**Oficina Quintero:** …»), con
    lo que hay que poner: [(inicio, fin, texto)]. En el Word esas marcas no se ven, y un modelo pequeño repetía tres veces el mismo cambio."""
    marks = "*_`"
    bare = lambda s: "".join(c for c in s if c not in marks).strip()
    at = [k for k, c in enumerate(text) if c not in marks]
    plain, o, n, out, k = "".join(text[k] for k in at), bare(old), bare(new), [], 0
    if len(o) < 4:
        return []
    a = len(os.path.commonprefix([o, n]))
    b = len(os.path.commonprefix([o[a:][::-1], n[a:][::-1]]))
    while (k := plain.find(o, k)) >= 0:
        i, j = (at[k + a] if a < len(o) - b else at[k + a - 1] + 1 if a else at[k]), (at[k + len(o) - b - 1] + 1 if a < len(o) - b else 0)
        j = max(i, j)
        odd = lambda s: any(s.count(m) % 2 for m in ("**", "`", "_"))
        x, y = at[k], at[k + len(o) - 1] + 1
        while x and text[x - 1] in marks:
            x -= 1
        while y < len(text) and text[y] in marks:
            y += 1
        if new.strip() != n and not odd(text[x:y]):             # trae sus propias marcas
            out.append((x, y, new.strip()))
        else:                                                   # solo lo que cambia: la negrita de alrededor se queda
            by = ("".join(c for c in text[i:j] if c in marks) if odd(text[i:j]) else "") + n[a:len(n) - b]
            if by.startswith("**") and text[:i].endswith("**"):
                i, by = i - 2, by[2:]
            out.append((i, j, by))
        k += len(o)
    return out


def _apply_edit(text, old, new, replace_all=False, document=False):
    """Cambia `old` por `new` en un texto con fines de línea «\\n». Devuelve (texto, veces, líneas donde se cambió). Si no está
    tal cual, tolera lo que los modelos suelen confundir (números de línea copiados, espacios al final, otra sangría), y
    siempre toca solo ese trozo."""
    old, new = old.replace("\r\n", "\n"), new.replace("\r\n", "\n")
    if not old:
        if not text.strip():
            return new, 1, [1]                             # archivo vacío: escribirlo
        raise ToolError("'old' está vacío. Para añadir texto al final usa write_file con append=true; para insertarlo en un sitio, pon en "
                        "'old' una línea que ya exista y en 'new' esa misma línea con lo nuevo.")
    spans, k = [], text.find(old)
    while k >= 0:
        spans.append((k, k + len(old), new))
        k = text.find(old, k + len(old))
    if not spans:
        bare = _num_prefix(old)
        if bare:
            return _apply_edit(text, bare, _num_prefix(new) or new, replace_all, document)
        spans = [(i, j, new) for i, j in _loose_spans(text, old)] or _shifted(text, old, new) or (_unmarked(text, old, new) if document else [])
    if not spans:
        if new.strip() and len(new.strip()) > 8 and new in text:
            raise ToolError("No está el texto 'old', pero 'new' ya aparece en la línea %d: puede que este cambio ya esté hecho." % _line_at(text, text.find(new)))
        near = _nearest(text, old)
        raise ToolError("No se encontró el texto 'old'. " + (near or "No hay nada parecido: comprueba con read_file que es este archivo."))
    if len(spans) > 1 and not replace_all:
        at = [str(_line_at(text, s0[0])) for s0 in spans[:12]]
        raise ToolError("'old' aparece %d veces (líneas %s%s): añade líneas de contexto para que sea única, o usa replace_all=true." % (
            len(spans), ", ".join(at), "…" if len(spans) > 12 else ""))
    out, last, where, nl = [], 0, [], 0
    for i, j, by in spans:
        out += [text[last:i], by]
        nl += text.count("\n", last, i)
        where.append(nl + 1)
        nl += by.count("\n")
        last = j
    return "".join(out) + text[last:], len(spans), where


def _for_people(text, ctx):
    from . import tablas as TB
    return TB.written(text, (ctx.extras or {}).get("importes") or (), (ctx.extras or {}).get("miles"))


def _open_text(p, ctx=None):
    """(texto, info) de un archivo que se va a cambiar, con errores que el modelo entienda."""
    if not os.path.isfile(p):
        raise missing(p, ctx)
    doc = (ctx.extras.get("documentos") or {}).get(os.path.normcase(os.path.abspath(p))) if ctx else None
    if doc and doc[0] == (os.path.getsize(p), os.stat(p).st_mtime_ns):      # un Word que ha escrito él y nadie ha tocado: se cambia el Markdown del que salió
        return doc[1].replace("\r\n", "\n"), {"documento": doc[2]}
    try:
        return read_text_keep(p)
    except ValueError:
        raise ToolError("%s es un archivo binario, no de texto. Para Word, Excel, PowerPoint o PDF usa read_document y "
                        "create_document, o run_python." % p)


def _save_text(p, text, info, ctx=None):
    """Guarda un cambio del agente. Devuelve el aviso para el modelo ('' casi siempre)."""
    if "documento" in info:
        return ". " + create_document({"path": p, "content": text, "title": info["documento"]}, ctx)
    if osys.WIN and p.lower().endswith(BOM_EXTS) and info["encoding"] == "utf-8" and any(ord(c) > 127 for c in text):
        info = dict(info, bom=True)                   # .ps1 con tildes: con BOM o Windows PowerShell 5.1 las lee mal
    try:
        note = write_text_keep(p, text, info)
    except PermissionError:
        raise ToolError("No se puede escribir en %s: es de solo lectura o lo tiene abierto otro programa." % p)
    return ("\n[Aviso: %s]" % note) if note else ""


def _write_text(p, text):
    """Archivo nuevo en UTF-8 (lo usa el lienzo)."""
    _save_text(p, text, {"encoding": "utf-8", "bom": False, "eol": "\n", "errors": "replace", "mixed": None})


NO_CHANGE = ("Sin cambios: el archivo ya tenía exactamente ese texto ('old' y 'new' dan lo mismo). No hace falta repetirlo; "
             "si querías cambiar otra cosa, revisa 'new'.")


def _where(lines):
    ls = sorted(set(lines))
    return "%s %s%s" % ("línea" if len(ls) == 1 else "líneas", ", ".join(map(str, ls[:8])), "…" if len(ls) > 8 else "")


@tool("edit_file", "write", "Cambia un fragmento de un archivo: 'old' debe estar en él una sola vez (añade líneas de contexto) o con replace_all. También en un Word o PDF que acabas de crear.",
      {"path": S("Ruta"), "old": S("Texto que hay ahora, copiado del archivo sin los números de línea"), "new": S("Texto que lo sustituye"),
       "replace_all": B("Cambiar todas las apariciones")},
      ["path", "old", "new"])
def edit_file(a, ctx):
    p = ctx.path(a["path"])
    orig, info = _open_text(p, ctx)
    say = (lambda s: _for_people(str(s), ctx)) if "documento" in info else str      # (en el Word, los importes van con los miles separados)
    text, n, at = _apply_edit(orig, say(a["old"]), say(a["new"]), truthy(a.get("replace_all")), "documento" in info)
    if text == orig:
        raise ToolError(NO_CHANGE)
    note = _save_text(p, text, info, ctx)
    return "Editado %s (%d reemplazo%s, %s)%s" % (p, n, "s" if n > 1 else "", _where(at), note)


@tool("multi_edit", "write", "Varios cambios en un mismo archivo de una vez, en orden (todos o ninguno).",
      {"path": S("Ruta"), "edits": {"type": "array", "description": "Lista de cambios, como los de edit_file",
                                    "items": {"type": "object", "properties": {"old": S("Texto que hay ahora"), "new": S("Texto que lo sustituye"),
                                                                               "replace_all": B("Todas las apariciones")}, "required": ["old", "new"]}}},
      ["path", "edits"])
def multi_edit(a, ctx):
    p = ctx.path(a["path"])
    orig, info = _open_text(p, ctx)
    text = orig
    edits = a.get("edits") or []
    if isinstance(edits, str):
        try:
            edits = json.loads(edits)
        except ValueError as e:
            raise ToolError("'edits' no es una lista válida (%s). Debe ser [{\"old\": \"…\", \"new\": \"…\"}, …]." % e)
    if isinstance(edits, dict):
        edits = [edits]
    if not edits:
        raise ToolError("'edits' está vacía: pon al menos un {old, new}.")
    total, lines = 0, []
    for i, e in enumerate(edits, 1):
        if not isinstance(e, dict) or e.get("old") is None or e.get("new") is None:
            raise ToolError("Edición %d de %d: le falta 'old' o 'new' (no se aplicó ningún cambio)." % (i, len(edits)))
        try:
            say = (lambda s: _for_people(str(s), ctx)) if "documento" in info else str
            text, n, at = _apply_edit(text, say(e["old"]), say(e["new"]), truthy(e.get("replace_all")), "documento" in info)
        except ToolError as err:
            raise ToolError("Edición %d de %d (no se aplicó ningún cambio): %s" % (i, len(edits), err))
        total += n
        lines += at
    if text == orig:
        raise ToolError(NO_CHANGE)
    note = _save_text(p, text, info, ctx)
    return "Editado %s (%d %s, %d %s, %s)%s" % (p, len(edits), "edición" if len(edits) == 1 else "ediciones",
                                                total, "reemplazo" if total == 1 else "reemplazos", _where(lines), note)


@tool("move_path", "write", "Mueve o renombra un archivo o carpeta.", {"source": S("Ruta actual"), "dest": S("Ruta nueva")}, ["source", "dest"])
def move_path(a, ctx):
    src, dst = ctx.path(a["source"]), ctx.path(a["dest"])
    if not os.path.exists(src):
        raise ToolError("No existe: " + src)
    if os.path.exists(dst):
        raise ToolError("Ya existe el destino: " + dst)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.move(src, dst)
    return "Movido %s -> %s" % (src, dst)


@tool("delete_path", "write", "Envía un archivo o carpeta a la papelera del sistema (se puede recuperar).", {"path": S("Ruta a borrar")}, ["path"])
def delete_path(a, ctx):
    p = ctx.path(a["path"])
    if not os.path.exists(p):
        raise ToolError("No existe: " + p)
    osys.trash(p)
    if os.path.exists(p):
        raise ToolError("No se pudo enviar a la papelera: " + p)
    return "Enviado a la papelera: " + p


def _glob_match(spec):
    """Filtro de nombres: «*.py», varios («*.ts,*.tsx» o «*.{ts,tsx}»), por ruta («src/**/*.ts») y excluir («!*.min.js»).
    Devuelve una función(ruta relativa) -> bool."""
    spec = str(spec or "").strip().replace("\\", "/")
    parts, depth, cur = [], 0, ""
    for ch in spec:                                    # las comas de dentro de {…} no separan
        depth += (ch == "{") - (ch == "}")
        if ch in ",; " and depth <= 0:
            parts, cur = parts + [cur], ""
        else:
            cur += ch
    parts = [p for p in parts + [cur] if p]

    def rx(p):
        p, out, i = p.lstrip("/").removeprefix("./").lower(), "", 0
        while i < len(p):
            if p.startswith("**/", i):
                out, i = out + r"(?:.*/)?", i + 3
            elif p.startswith("**", i):
                out, i = out + ".*", i + 2
            else:
                c = p[i]
                end = p.find("]", i + 2) if c == "[" else -1
                if end > 0:
                    out, i = out + "[" + p[i + 1:end].replace("!", "^", 1).replace("\\", "") + "]", end
                else:
                    out += {"*": "[^/]*", "?": "[^/]", "{": "(?:", "}": ")", ",": "|"}.get(c) or re.escape(c)
                i += 1
        try:
            return re.compile(out + r"\Z"), "/" in p
        except re.error:
            return re.compile(re.escape(p) + r"\Z"), "/" in p
    yes = [rx(p) for p in parts if not p.startswith("!") and p not in ("*", "**", "*.*", "**/*")]
    no = [rx(p[1:]) for p in parts if p.startswith("!")]

    def ok(rel):
        rel = rel.replace("\\", "/").lower()
        base = rel.rsplit("/", 1)[-1]
        hit = lambda r: r[0].match(rel if r[1] else base)
        return (not yes or any(hit(r) for r in yes)) and not any(hit(r) for r in no)
    ok.all = not yes and not no
    return ok


def _short(ctx):
    """Función que acorta rutas: relativas a la carpeta de trabajo (ahorran contexto y valen igual para las demás herramientas)."""
    ws = os.path.abspath(ctx.workspace).rstrip("\\/") + os.sep
    low = os.path.normcase(ws)

    def short(fp):
        return fp[len(ws):] if os.path.normcase(fp).startswith(low) else fp
    return short


@tool("list_dir", "read", "Lista una carpeta (con el tamaño de los archivos). Con glob, busca archivos por nombre dentro de ella.",
      {"path": S("Carpeta (por defecto, la de trabajo)"), "depth": I("Niveles de subcarpetas (por defecto 1)"),
       "glob": S("Solo los archivos que encajen, en cualquier nivel: *.py, src/**/*.ts, *.{jpg,png}")}, parallel=True)
def list_dir(a, ctx):
    p = ctx.path(a.get("path") or ".")
    if os.path.isfile(p):
        return "%s es un archivo (%s): léelo con read_file." % (p, _human(os.path.getsize(p)))
    if not os.path.isdir(p):
        raise missing(p, ctx)
    if a.get("glob") and str(a["glob"]).strip() not in ("*", "**", "**/*", "*.*"):
        return search_files({"path": p, "glob": a["glob"]}, ctx)
    depth = max(1, min(whole(a.get("depth")) or 1, 12))
    budget = room(ctx, 200)
    out, used, left = [p], [len(p)], [0]

    def add(line):
        if used[0] + len(line) > budget:
            left[0] += 1
            return False
        out.append(line)
        used[0] += len(line) + 1
        return True

    def walk(d, lvl):
        pad = "  " * lvl
        try:
            with os.scandir(d) as it:
                ents = sorted(it, key=lambda e: (not e.is_dir(), e.name.lower()))
        except OSError as e:
            add(pad + "[sin acceso: %s]" % (e.strerror or e))
            return
        if not ents:
            add(pad + "(carpeta vacía)")
        # con varios niveles, una carpeta con miles de archivos no se come el sitio de las demás
        most = len(ents) if lvl == depth == 1 else 60
        for e in ents[:most]:
            if e.is_dir():
                gen = e.name in _SKIP_DIRS and lvl < depth
                add(pad + e.name + os.sep + ("  (generada: no se recorre)" if gen else ""))
                if lvl < depth and not gen and not e.is_symlink():
                    walk(e.path, lvl + 1)
            else:
                try:
                    sz = _human(e.stat().st_size)
                except OSError:
                    sz = "?"
                add(pad + "%s  (%s)" % (e.name, sz))
        if len(ents) > most:
            add(pad + "… y %d más" % (len(ents) - most))
    walk(p, 1)
    if left[0]:
        out.append("...[no cabían %d entradas más: pide una subcarpeta con path, filtra con glob o baja depth]" % left[0])
    return "\n".join(out)


def _human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return "%d %s" % (n, u) if u == "B" else "%.1f %s" % (n, u)
        n /= 1024


DOC_EXTS = (".docx", ".docm", ".dotx", ".xlsx", ".xlsm", ".xltx", ".pptx", ".pptm", ".ppsx", ".odt", ".ods", ".odp", ".pdf", ".epub", ".rtf", ".eml")


class _Skip(Exception):
    """Un archivo en el que no se pudo buscar (el motivo va en el mensaje)."""


def _plain(pattern):
    """El texto fijo de un patrón que no usa nada de expresiones regulares, en bytes y minúsculas ('' si usa algo o tiene
    letras que cambian con la codificación): con él se descartan archivos sin descodificarlos."""
    if re.search(r"[\\^$.|?*+()\[\]{}]", pattern) or not pattern.isascii():
        return b""
    return pattern.lower().encode("ascii")


def _text_of(fp):
    """El texto de un archivo para buscar en él (documentos, por su texto real). _Skip con el motivo si no se puede."""
    if os.path.splitext(fp)[1].lower() in DOC_EXTS:
        if os.path.getsize(fp) > 100_000_000:
            raise _Skip("documentos de más de 100 MB")
        from . import lectura
        try:
            return lectura.full_text(fp)
        except RuntimeError:
            raise _Skip("documentos que no se pudieron abrir")
    with open(fp, "rb") as f:
        head = f.read(8192)
        if b"\0" in head and head[:2] not in (b"\xff\xfe", b"\xfe\xff") and not _utf16_guess(head):
            raise _Skip("binarios")                 # imagen, ejecutable…: no hace falta leerlo entero
        return head + f.read()


def _regex(s, flags=0):
    """Una expresión regular; si no lo es de verdad («main(» o «C:\\x»), el texto tal cual."""
    try:
        return re.compile(s, flags)
    except re.error:
        return re.compile(re.escape(s), flags)


def _hits_in(raw, rx, plain):
    """([(nº de línea, línea)], líneas del archivo) de un archivo ya leído. Se busca en el texto de una vez y solo se separan
    las líneas donde hay algo: en un repositorio grande es varias veces más rápido que ir línea a línea."""
    if isinstance(raw, bytes):
        if plain and plain not in raw.lower() and raw[:2] not in (b"\xff\xfe", b"\xfe\xff") and b"\0" not in raw[:64]:
            return [], None
        got = _decode_keep(raw)
        if got is None:
            raise _Skip("binarios")
        raw = got[0]
    if "\r" in raw:
        raw = raw.replace("\r\n", "\n")
    m = rx.search(raw)
    if not m:
        return [], None
    lines, out, pos, n = raw.split("\n"), [], 0, 1
    while m and not (m.start() >= len(raw) and raw.endswith("\n")):
        n += raw.count("\n", pos, m.start())
        out.append((n, lines[n - 1]))
        pos = raw.find("\n", m.start()) + 1           # se sigue por la línea siguiente: un patrón que cruza líneas no se salta ninguna
        if not pos:
            break
        n += 1
        m = rx.search(raw, pos)
    return out, lines


BIG_FILE = 150_000_000


def _hits_big(fp, rx, plain, hard):
    """Lo mismo en un archivo enorme (un registro de varios GB), por trozos y sin cargarlo entero."""
    out, n = [], 0
    with open(fp, "rb") as f:
        while True:
            block = f.readlines(32_000_000)
            if not block:
                return out, None
            if time.time() > hard:
                raise _Skip("sin tiempo para terminar de leerlos")
            out += [(n + k, line) for k, line in _hits_in(b"".join(block), rx, plain)[0]]
            n += len(block)


def _around(line, rx, width=240):
    """La línea, sin sangría y, si es muy larga, solo lo que rodea al resultado."""
    s = _printable(line.strip())
    if len(s) <= width:
        return s
    m = rx.search(s)
    a = max(0, (m.start() if m else 0) - width // 3)
    return ("…" if a else "") + s[a:a + width] + ("…" if a + width < len(s) else "")


def _skipped_note(skipped, short):
    """«[No se miraron 3: binarios: 2; documentos de más de 30 MB: a.pdf]»: que «sin resultados» no parezca seguro."""
    if not skipped:
        return ""
    parts = []
    for why, files in skipped.items():
        names = "" if why == "binarios" else ": " + ", ".join(short(f) for f in files[:5]) + (" y %d más" % (len(files) - 5) if len(files) > 5 else "")
        parts.append("%s (%d)%s" % (why, len(files), names))
    return "\n[No se miraron %d archivos: %s]" % (sum(len(v) for v in skipped.values()), "; ".join(parts))


def _ripgrep(pattern, base, ignore_case, limit):
    """Los archivos de `base` que contienen el patrón según ripgrep, si está instalado: descarta miles de archivos en un
    instante y los resultados los saca igual el código de abajo. None si no está, no entiende el patrón o tarda."""
    exe = shutil.which("rg")
    if not exe or not pattern.isascii():               # con tildes: ripgrep no las encuentra en los archivos ANSI
        return None
    cmd = [exe, "--files-with-matches", "--null", "--no-messages", "--no-ignore", "--hidden", "--no-config"]
    cmd += ["--ignore-case"] if ignore_case else []
    for d in sorted(_SKIP_DIRS):
        cmd += ["--glob", "!**/%s/**" % d]
    try:
        r = subprocess.run(cmd + ["--regexp", pattern, "--", "."], cwd=base, capture_output=True, timeout=limit, stdin=subprocess.DEVNULL,
                           **osys.popen_kwargs())
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode not in (0, 1):
        return None
    return {os.path.normcase(os.path.normpath(os.path.join(base, x))) for x in r.stdout.decode("utf-8", "surrogateescape").split("\0") if x}


SEARCH_SECONDS = 40      # tope de una búsqueda: una carpeta enorme no la deja colgada (y se dice lo que quedó sin mirar)


def _walk_files(base, match, ctx, hard, dropped):
    """Archivos de una carpeta en orden, sin las generadas ni los datos privados de Jayth (se apuntan en `dropped`)."""
    top = len(base.rstrip("\\/")) + 1
    secret = private_filter(base)
    for root, dirs, files in os.walk(base):
        keep = []
        for d in sorted(dirs):
            if d in _SKIP_DIRS:
                dropped.setdefault("generadas", []).append(os.path.join(root, d))
            else:
                keep.append(d)
        dirs[:] = keep
        if secret:                                      # los ajustes y las claves de Jayth no se miran de paso
            dirs[:] = [d for d in keep if not secret(os.path.join(root, d))]
            seen = [f for f in files if not secret(os.path.join(root, f))]
            if len(seen) < len(files) or len(dirs) < len(keep):
                dropped.setdefault("privados", []).append(root)
            files = seen
        for fn in sorted(files):
            fp = os.path.join(root, fn)
            if match.all or match(fp[top:]):
                yield fp
        if time.time() > hard or ctx.stop.is_set():
            dropped["tiempo"] = [root]
            return


@tool("search_files", "read", "Busca un texto o expresión regular dentro de los archivos (también Word, Excel, PowerPoint y PDF). Sin 'pattern', "
      "lista los archivos que encajen con 'glob'.",
      {"pattern": S("Texto o expresión regular"), "path": S("Carpeta o archivo (por defecto, la carpeta de trabajo)"),
       "glob": S("Filtro de archivos: *.py, src/**/*.ts, *.{js,ts}, !*.min.js"),
       "mode": S("content: las líneas (por defecto); files: solo qué archivos; count: cuántas por archivo"),
       "context": I("Líneas de contexto antes y después"), "case_sensitive": B("Distinguir mayúsculas (por defecto no)"),
       "max_results": I("Tope de resultados (por defecto, los que quepan)")}, parallel=True)
def search_files(a, ctx):
    base = ctx.path(a.get("path") or ".")
    if not os.path.exists(base):
        raise missing(base, ctx)
    pattern, rx, note = str(a.get("pattern") or ""), None, ""
    flags = re.M | (0 if truthy(a.get("case_sensitive")) else re.I)
    if pattern:
        try:
            rx = re.compile(pattern, flags)
        except re.error as e:                        # p. ej. «precio (con IVA»: se busca tal cual
            rx, pattern = re.compile(re.escape(pattern), flags), re.escape(pattern)
            note = "\n[No es una expresión regular válida (%s): se buscó tal cual.]" % e
    mode = str(a.get("mode") or "content").strip().lower()
    mode = {"files_with_matches": "files", "names": "files", "archivos": "files", "matches": "content", "lines": "content"}.get(mode, mode)
    ctx_n = max(0, min(whole(a.get("context")) or 0, 50))
    most = whole(a.get("max_results")) or 0
    short, match = _short(ctx), _glob_match(a.get("glob"))
    hard = time.time() + SEARCH_SECONDS
    skipped, dropped = {}, {}
    files = [base] if os.path.isfile(base) else _walk_files(base, match, ctx, hard, dropped)
    budget = room(ctx, 700)

    def why_not():
        """Lo que se dejó fuera: que «sin resultados» no parezca más seguro de lo que es."""
        w = note + _skipped_note(skipped, short)
        if dropped.get("privados"):
            w += "\n[No se miran los ajustes ni las claves de Jayth.]"
        if dropped.get("generadas") and not total:
            w += "\n[Sin mirar, por ser carpetas generadas: %s. Para buscar en una, pásala en path.]" % ", ".join(
                [short(d) for d in dropped["generadas"][:6]] + (["…"] if len(dropped["generadas"]) > 6 else []))
        if dropped.get("tiempo"):
            w += "\n[Se paró a los %d s, por %s: el resto queda sin mirar. Acota con path o glob.]" % (SEARCH_SECONDS, short(dropped["tiempo"][0]))
        return w

    def finish(rows, unit):
        """Junta lo que cabe; si algo no cabe, la lista entera queda en un archivo."""
        text, used, n = [], 0, 0
        for r in rows:
            if (most and n >= most) or used + len(r) > budget:
                break
            text.append(r)
            used += len(r) + 1
            n += 1
        if n == len(rows):
            return "\n".join(text) + why_not()
        full = spill("\n".join(rows), "busqueda") if len(rows) - n > 5 else ""
        return "\n".join(text) + "\n...[%d de %d %s. Afina con glob o path%s]" % (
            n, len(rows), unit, ("; la lista entera está en %s (read_file)" % full) if full else "") + why_not()

    total = 0
    if rx is None:
        rows = [short(fp) for fp in files]
        total = len(rows)
        return finish(rows, "archivos") if rows else "Ningún archivo encaja%s.%s" % ((" con «%s»" % a["glob"]) if a.get("glob") else "", why_not())

    plain = _plain(pattern)
    only = _ripgrep(pattern, base, not truthy(a.get("case_sensitive")), SEARCH_SECONDS) if os.path.isdir(base) else None
    seen, found = 0, []                                # found: [(ruta, [(línea, texto)], líneas del archivo)]

    def look(fp):
        try:
            if only is not None and os.path.normcase(fp) not in only and not fp.lower().endswith(DOC_EXTS):
                return fp, [], None, ""
            if time.time() > hard:
                raise _Skip("sin tiempo para mirarlos")
            if not fp.lower().endswith(DOC_EXTS) and os.path.getsize(fp) > BIG_FILE:
                return (fp,) + _hits_big(fp, rx, plain, hard) + ("",)
            return (fp,) + _hits_in(_text_of(fp), rx, plain) + ("",)
        except _Skip as e:
            return fp, [], None, str(e)
        except (OSError, MemoryError):
            return fp, [], None, "no se pudieron leer"
    # abrir archivos es casi todo espera (disco y antivirus): varios a la vez, en orden
    from concurrent.futures import ThreadPoolExecutor
    import itertools
    pool = ThreadPoolExecutor(8)
    try:
        while True:
            batch = list(itertools.islice(files, 256)) if not isinstance(files, list) else files
            for fp, hits, lines, bad in pool.map(look, batch):
                if bad:
                    skipped.setdefault(bad, []).append(fp)
                    continue
                seen += 1
                if hits:
                    total += len(hits)
                    found.append((fp, hits, lines if ctx_n else None))
            if isinstance(files, list) or len(batch) < 256:
                break
            if time.time() > hard or ctx.stop.is_set():
                dropped["tiempo"] = [batch[-1]]
                break
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    if not found:
        return "Sin resultados de «%s» (revisados %d archivos).%s" % (a["pattern"], seen, why_not())
    if mode in ("files", "count"):
        rows = [short(fp) + (": %d" % len(hits) if mode == "count" else "") for fp, hits, _l in found]
        return finish(rows, "archivos") + ("\n[%d resultados en %d archivos]" % (total, len(found)) if mode == "count" else "")

    # líneas: la ruta una sola vez por archivo y debajo sus resultados (repetirla en cada línea gastaba el doble)
    out, used, shown, everything = [], 0, 0, []
    full_up = False
    for fp, hits, lines in found:
        head, rows, last = short(fp), [], 0
        for n, line in hits:
            if ctx_n and lines:
                a0, b0 = max(last + 1, n - ctx_n), min(len(lines), n + ctx_n)
                if last and a0 > last + 1:
                    rows.append((0, "  --"))
                marks = {h for h, _t in hits}
                for k in range(a0, b0 + 1):
                    rows.append((1 if k in marks else 0, "%d%s %s" % (k, ":" if k in marks else "-", _printable(lines[k - 1])[:400])))
                last = max(last, b0)
            else:
                rows.append((1, "  %d: %s" % (n, _around(line, rx))))
        everything += [head] + [r for _k, r in rows]
        if full_up:
            continue
        put = False
        for k, r in rows:
            if used + len(r) + len(head) > budget or (most and shown >= most):
                full_up = True
                break
            if not put:
                out.append(head)
                used += len(head) + 1
                put = True
            out.append(r)
            used += len(r) + 1
            shown += k
    tail = ""
    if shown < total:
        full = spill("\n".join(everything), "busqueda")
        tail = "\n...[%d de %d resultados (en %d archivos). Afina con glob o path, o usa mode=files%s]" % (
            shown, total, len(found), ("; todos están en %s (read_file)" % full) if full else "")
    return "\n".join(out) + tail + why_not()


# ---------------------------------------------------------------- ejecucion
def _kill_tree(pid):
    osys.kill_tree(pid)


def cmd_env():
    """Entorno para los comandos del agente: UTF-8 y sin paginadores ni colores que esperen teclado."""
    env = dict(os.environ)
    # PYTHONUNBUFFERED: lo que un programa de Python imprime sale al momento y en su orden (sin él, los errores llegan antes
    # que la salida normal, y la de un servidor en segundo plano no se ve hasta que se llena su búfer)
    env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "PAGER": "cat", "GIT_PAGER": "cat", "NO_COLOR": "1"})
    if not osys.WIN:
        env["TERM"] = "dumb"
    return env


_PIP = re.compile(r"(^|[;&|]\s*)pip3?(?:\.exe)?(?=\s)", re.I)


def same_python_pip(cmd):
    """«pip install x» -> «python -m pip install x». Con varios Python instalados, «pip» y «python» pueden ser distintos y el
    paquete quedaba donde «python» no lo ve (visto con Gemma 4 12B: pip instaló ursina en Python 3.13 y «python main.py»
    usó Python 3.10: ModuleNotFoundError justo después de instalarlo). Devuelve (comando, nota para el modelo)."""
    if not _PIP.search(cmd):
        return cmd, ""
    py = "python" if shutil.which("python") else ("python3" if shutil.which("python3") else "")
    if not py:
        return cmd, ""
    return _PIP.sub(lambda m: m.group(1) + py + " -m pip", cmd), \
        "[Jayth ejecutó «pip» como «%s -m pip» para que el paquete quede en el mismo Python que usa «%s».]" % (py, py)


_PS_WHERE = re.compile(r"(^|[;&|]\s*)(where|which)(\s+(?:/[rRqQfFtT]\s+)*[\w.\-]+\s*)(?=$|[;&|])")


def ps_lookup(cmd):
    """En PowerShell «where» es otra cosa (filtra objetos) y «which» no existe: «where python» no devolvía nada y el
    modelo se quedaba sin saber dónde está el programa. Se ejecuta el buscador de Windows, where.exe."""
    if not osys.WIN or not _PS_WHERE.search(cmd):
        return cmd
    return _PS_WHERE.sub(lambda m: m.group(1) + "where.exe" + m.group(3), cmd)


def pip_hint(out, cmd):
    """Tras «No module named X»: cómo instalarlo en el Python que de verdad se está usando."""
    m = re.search(r"No module named '([\w.]+)'", out or "")
    if not m or "-m pip" in cmd:
        return ""
    mod = m.group(1).split(".")[0]
    return ("\n[Pista de Jayth: falta el módulo «%s» en el Python que ejecutó el comando. Instálalo con «python -m pip install %s» "
            "(si ya lo instalaste con «pip», pudo quedar en otro Python de este equipo); el nombre del paquete puede ser distinto "
            "del módulo.]" % (mod, mod))


REPLACE_MAX = 300             # archivos que cambia una sola llamada: los mismos de los que se guarda copia para deshacerla (agent._files_of)


def replace_plan(a, ctx):
    """Qué cambiaría replace_in_files: [(ruta, texto nuevo, cómo estaba guardado, nº de reemplazos, [(línea, antes, después)])],
    archivos revisados, {motivo: [archivos que no se miraron]}. No escribe nada."""
    base = ctx.path(a.get("path") or ".")
    if not os.path.exists(base):
        raise missing(base, ctx)
    pattern = str(a.get("pattern") or "")
    if not pattern:
        raise ToolError("Falta 'pattern': el texto que hay que buscar.")
    repl = str(a.get("replacement") if a.get("replacement") is not None else "")
    is_re = truthy(a.get("regex"))
    word = truthy(a.get("whole_word")) if a.get("whole_word") is not None else not is_re
    flags = 0 if a.get("case_sensitive", True) not in (False, "false", 0) else re.I
    src = pattern if is_re else re.escape(pattern)
    if word:                                           # «palabra completa» también para nombres con puntos o guiones
        src = r"(?<![\w])(?:%s)(?![\w])" % src
    try:
        rx = re.compile(src, flags | re.M)
    except re.error as e:
        raise ToolError("La expresión regular no es válida: %s" % e)
    rep = repl if is_re else (lambda m: repl)
    plan, seen, skipped = [], 0, {}
    hidden = os.sep + "."                              # (las carpetas ocultas, como .git o .vscode, no se tocan)
    files = [base] if os.path.isfile(base) else _walk_files(base, _glob_match(a.get("glob")), ctx, float("inf"), {})
    top = len(base.rstrip("\\/"))
    for fp in files:
        if hidden in os.path.dirname(fp)[top:]:
            continue
        try:
            if os.path.getsize(fp) > 50_000_000:
                skipped.setdefault("de más de 50 MB", []).append(fp)
                continue
            text, info = read_text_keep(fp)
        except OSError:
            skipped.setdefault("no se pudieron leer", []).append(fp)
            continue
        except ValueError:
            skipped.setdefault("binarios", []).append(fp)
            continue
        seen += 1
        try:
            new, n = rx.subn(rep, text)
        except (re.error, IndexError) as e:
            raise ToolError("'replacement' no es válido: %s. Los grupos se ponen como \\1; una barra invertida, como \\\\." % e)
        if not n or new == text:
            continue
        samples = []
        for i, (old_l, new_l) in enumerate(zip(text.split("\n"), new.split("\n")), 1):
            if old_l != new_l:
                samples.append((i, _printable(old_l.strip()[:120]), _printable(new_l.strip()[:120])))
                if len(samples) >= 2:
                    break
        plan.append((fp, new, info, n, samples))
    return plan, seen, skipped


@tool("replace_in_files", "write",
      "Reemplaza un texto en todos los archivos de una carpeta: renombrar de una vez una función, una clase o una constante en todo el "
      "proyecto. Solo palabras completas («total» no toca «total_final»), salvo con regex o whole_word=false. No renombra archivos.",
      {"pattern": S("Texto a buscar"), "replacement": S("Texto nuevo; con regex admite \\1"),
       "glob": S("Solo estos archivos: *.py, src/**/*.ts (por defecto, todos los de texto)"), "path": S("Carpeta (por defecto, la de trabajo)"),
       "regex": B("'pattern' es una expresión regular"), "whole_word": B("Solo palabras completas (por defecto sí, salvo con regex)"),
       "case_sensitive": B("Distinguir mayúsculas (por defecto sí)"), "preview": B("Solo decir qué cambiaría")},
      ["pattern", "replacement"])
def replace_in_files(a, ctx):
    plan, seen, skipped = replace_plan(a, ctx)
    short = _short(ctx)
    skipped.pop("binarios", None) if a.get("glob") in (None, "", "*") else None   # con «todos», los binarios no interesan
    note = _skipped_note(skipped, short)
    if not plan:
        return "Sin coincidencias de «%s» (revisados %d archivos): no se cambió nada.%s" % (a.get("pattern"), seen, note)
    preview = truthy(a.get("preview"))
    if len(plan) > REPLACE_MAX and not preview:
        tops = Counter(os.path.relpath(p[0], ctx.path(a.get("path") or ".")).replace("\\", "/").split("/")[0] for p in plan).most_common(8)
        raise ToolError("Cambiaría %d archivos y de una vez se pueden cambiar %d (los que se pueden deshacer). Hazlo por partes con path o glob: %s." % (
            len(plan), REPLACE_MAX, ", ".join("%s (%d)" % t for t in tops)))
    if not preview:
        done, failed = [], []                          # uno de solo lectura a mitad no deja el resto a medias ni en silencio
        for one in plan:
            try:
                warn = _save_text(one[0], one[1], one[2])
                note += warn.replace("[Aviso: ", "[Aviso: %s: " % short(one[0])) if warn else ""
                done.append(one)
            except (OSError, ToolError) as e:
                failed.append("%s (%s)" % (short(one[0]), getattr(e, "strerror", None) or e))
        if failed:
            note += "\n[No se pudieron cambiar %d archivos, siguen como estaban: %s]" % (len(failed), "; ".join(failed[:10]))
        if not done:
            raise ToolError("No se cambió ningún archivo." + note)
        plan = done
    total = sum(p[3] for p in plan)
    lines = [("Cambiaría %d apariciones en %d archivos (vista previa: no se tocó nada):" if preview else
              "Reemplazadas %d apariciones en %d archivos:") % (total, len(plan))]
    for fp, _new, _info, n, samples in plan[:60]:
        lines.append("%s: %d" % (short(fp), n))
        for i, old_l, new_l in samples[:1 if len(plan) > 8 else 2]:
            lines.append("    %d: %s  →  %s" % (i, old_l, new_l))
    if len(plan) > 60:
        lines.append("… y %d archivos más" % (len(plan) - 60))
    pat = str(a.get("pattern") or "")
    if not a.get("regex") and re.fullmatch(r"[A-Za-z_]\w*", pat):    # p. ej. «utils»: ¿es también un módulo del proyecto?
        base = ctx.path(a.get("path") or ".")
        mods = []
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".")]
            if pat + ".py" in files or (pat in dirs and os.path.isfile(os.path.join(root, pat, "__init__.py"))):
                mods.append(short(os.path.join(root, pat)))
            if len(mods) >= 3:
                break
        if mods:
            note += ("\n[Ojo: «%s» también es el nombre de un módulo (%s). El reemplazo alcanza a los «import» y a los usos como "
                     "«%s.algo», pero el archivo del módulo no se renombra: hazlo con move_path si hace falta, y revisa que "
                     "ningún atributo con ese nombre se haya cambiado sin querer.]" % (pat, ", ".join(mods), pat))
    return "\n".join(lines) + note


def clixml_text(out):
    """PowerShell escribe sus errores como XML («#< CLIXML <Objs…>») cuando su salida va a otro programa: aquí, como
    texto normal (el modelo no entendía «_x000D__x000A_» ni las etiquetas)."""
    if "#< CLIXML" not in out and "<Objs " not in out:
        return out

    def plain(m):
        parts = re.findall(r'<S S="\w+">(.*?)</S>', m.group(0), re.S)     # errores, avisos…; el progreso no es texto
        s = "".join(parts)
        s = re.sub(r"_x([0-9A-Fa-f]{4})_", lambda x: chr(int(x.group(1), 16)), s)
        return html.unescape(s).replace("\r\n", "\n")
    # la cabecera sale al primer error y el bloque con los errores, al terminar: entre ambos puede haber salida normal
    out = re.sub(r"#< CLIXML[ \t]*\r?\n?", "", out)
    out = re.sub(r"<Objs\b[^>]*>.*?</Objs>", plain, out, flags=re.S)
    # la posición del error («En línea: 1 Carácter: 126», «+ ... $ProgressPreference=…», «+ ~~~~») señala el prefijo que
    # añade Jayth al comando, no el comando del modelo: fuera
    return re.sub(r"[^\n]*\n[ \t]*\+ [^\n]*ProgressPreference='SilentlyContinue'[^\n]*\n(?:[ \t]*\+[ \t~]*\n)?", "", out)


_NATIVE_ERR = re.compile(r"(?m)^[^\n:]{1,80} : ([^\n]*)\n[^\n+]*\n(?:[ \t]*\+[^\n]*\n)+?[ \t]+\+ CategoryInfo[^\n]*\n(?:[^\n+]*\n)?"
                         r"[ \t]+\+ FullyQualifiedErrorId : NativeCommandError[^\n]*\n?")


def powershell_text(out):
    """Windows PowerShell 5.1: lo que un programa escribe en stderr, si la orden lleva «2>&1», sale envuelto como un error de
    PowerShell («python : … / En línea: 1 Carácter: … / CategoryInfo … NativeCommandError») aunque el programa haya ido
    bien. Aquí queda solo el texto del programa. (Las líneas que citan los errores ya son las de la orden del modelo:
    osys._ps_wrapped la ejecuta como un bloque aparte.)"""
    out = out.replace("\r\n", "\n")
    return _NATIVE_ERR.sub(lambda m: m.group(1) + "\n", out)


def decode_output(raw):
    """Salida de un comando como texto: UTF-8; las líneas que no lo son (programas que escriben en la página de códigos de
    la consola, como ipconfig o ping en Windows) se leen con esa página en vez de salir con «�»."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    alt = "utf-8"
    if osys.WIN:
        try:
            alt = "cp%d" % ctypes.windll.kernel32.GetOEMCP()
            "".encode(alt)
        except Exception:
            alt = "cp850"
    out = []
    for line in raw.split(b"\n"):
        try:
            out.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            out.append(line.decode(alt, errors="replace"))
    return "\n".join(out)


# órdenes que suelen pasar del minuto: sin un tiempo pedido, se les da más en vez de cortarlas a medias (una instalación a medias
# deja el proyecto peor que antes) y gastar otro paso en repetirlas
_SLOW = re.compile(r"\b(?:(?:npm|pnpm|yarn|bun)\s+(?:i|ci|install|add|run|test|build|exec)|npx|pip3?\s+install|uv\s+(?:sync|pip|add|run)|poetry|conda|pytest|unittest|tox|"
                   r"cargo\s+(?:build|test|run|install)|go\s+(?:build|test|install)|dotnet|mvn|gradlew?|make|cmake|ninja|msbuild|docker(?:-compose)?\s+(?:compose|build|pull|up|run)|"
                   r"git\s+(?:clone|lfs)|winget|choco|brew|apt(?:-get)?|playwright|ffmpeg|manage\.py\s+test|pyinstaller|composer|bundle)\b", re.I)
OUT_HEAD, OUT_TAIL = 2_000_000, 8_000_000         # de una salida interminable (un bucle que escribe sin parar) se guarda el principio y el final


def inline_python(cmd):
    """«python -c "…"» con comillas dentro o varias líneas: el código va a un archivo. Metido en la terminal, las comillas de dentro cierran las de
    fuera y falla un programa que estaba bien escrito (un modelo local lo repite entero, y son diez minutos). Solo si lo que hay entre las comillas es
    Python de verdad: «python -c "print(1)"; dir "x"» son dos órdenes."""
    m = re.fullmatch(r"\s*((?:python[\d.]*|py)(?:\.exe)?(?:\s+-[3uIBEs][\d.]*|\s+-X\s*\S+)*)\s+-c\s+([\"'])(.*)\2\s*", str(cmd or ""), re.S)
    if not m or "\n" not in m.group(3).strip() and m.group(2) not in m.group(3):
        return cmd
    code = None
    for c in (m.group(3), m.group(3).replace("\\" + m.group(2), m.group(2))):      # las comillas de dentro, tal cual o protegidas para la terminal
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                compile(c.strip("\r\n"), "<string>", "exec")
            code = c.strip("\r\n")
            break
        except (SyntaxError, ValueError, MemoryError, RecursionError):
            pass
    if code is None:
        return cmd
    if m.group(2) == '"':                                   # entre comillas dobles, la terminal habría puesto el valor de estas variables
        val = lambda n, all_: os.environ[n].replace("\\", "/") if n in os.environ else all_
        code = re.sub(r"\$env:(\w+)|\$(HOME)\b", lambda v: val(v.group(1), v.group(0)) if v.group(1) else os.path.expanduser("~").replace("\\", "/"), code)
    p = spill(code, "codigo")
    return cmd if not p or re.search(r"[\"'`$]", p) else (
        """%s -c "import sys;sys.argv=sys.argv[1:];exec(compile(open(sys.argv[0],encoding='utf-8').read(),'<string>','exec'))" "%s\"""" % (m.group(1), p))


_TABLE_NAME = re.compile(r"[\"']([^\"'\n]{1,200}\.(?:xlsx|xlsm|csv|tsv|ods))[\"']", re.I)
_BAD_NAME = re.compile(r"KeyError|not in index|not found in axis|Worksheet named|No such file or directory|Usecols do not match|ColumnNotFound", re.I)


def _heads(p, most=700):
    """Las columnas de verdad de un Excel o CSV: «Hoja: a, b, c · Otra: d, e»."""
    from . import tablas as TB
    out = []
    for sheet, rows in TB.grids(p)[:8]:
        heads, body, _ = TB.table_of(rows)
        out.append("%s%s (%d filas)" % (sheet + ": " if sheet else "", ", ".join(h or "(sin nombre)" for h in heads[:30]), len(body)))
    return " · ".join(out)[:most]


def script_hint(ctx, cwd, cmd, out):
    """Un programa que falla por un nombre de columna o de archivo: cuáles hay de verdad. Adivinándolos, un modelo local gasta diez minutos por intento."""
    if "Traceback (most recent call last)" not in out:
        return ""
    code, script = cmd, ""
    m = re.search(r"(?:^|[\s;&])(?:python[\d.]*|py)(?:\.exe)?\s+(?:-\S+\s+)*[\"']?([^\s\"']+\.py)\b", cmd)
    if m:
        script = m.group(1) if os.path.isabs(m.group(1)) else os.path.join(cwd, m.group(1))
        try:
            with open(script, encoding="utf-8", errors="replace") as f:
                code = f.read(200_000)
        except OSError:
            script = ""
    note, real = "", []
    if _BAD_NAME.search(out.rsplit("Traceback (most recent call last)", 1)[-1]):
        for n in dict.fromkeys(os.path.basename(x.replace("\\", "/")) for x in _TABLE_NAME.findall(code)):
            p = next((os.path.join(r, n) for r, ds, fs in _walk_near(cwd) if n in fs), None)
            try:
                if p and os.path.getsize(p) < 5_000_000:
                    real.append("- %s → %s" % (os.path.relpath(p, cwd), _heads(p)))
            except Exception:                               # la ayuda no puede tapar el error de verdad
                pass
            if len(real) >= 6:
                break
    if real:
        note += "\n[Estos son los nombres de verdad, con sus mayúsculas:\n%s]" % "\n".join(real)
    if len(real) > 1:
        note += "\n[Para sumar o cruzar estas tablas no hace falta programar: query_tables lo hace con una consulta y no falla por los nombres.]"
    if script and len(code) > 1200:
        note += "\n[Cambia solo lo que falla con edit_file: no vuelvas a escribir el programa entero.]"
    return note


def _walk_near(root, most=400):
    """os.walk sin entrar en carpetas generadas y sin alejarse demasiado."""
    for i, (r, ds, fs) in enumerate(os.walk(root)):
        ds[:] = [d for d in ds if d not in _SKIP and not d.startswith(".")] if r.count(os.sep) - root.count(os.sep) < 4 else []
        if i >= most:
            return
        yield r, ds, fs


_MADE = (".xlsx", ".xlsm", ".csv", ".docx", ".pptx", ".pdf")


def _books_near(cwd):
    """Los Excel que ya hay antes de lanzar un programa: si toca uno de ellos, sigue siendo del usuario."""
    try:
        return {os.path.normcase(os.path.abspath(os.path.join(r, f))) for r, _, fs in _walk_near(cwd, 60) for f in fs if f.lower().endswith((".xlsx", ".xlsm", ".csv"))}
    except OSError:
        return None


def made_note(ctx, cwd, t0, most=1800, had=None):
    """Los documentos que ha dejado un programa: qué tienen dentro, o que no valen. Si no lo ve, un modelo cuenta al usuario cifras que nunca leyó
    y da por bueno un «.docx» que es un texto con otro nombre."""
    from . import lectura, tablas as TB
    got = []
    try:
        for r, _, fs in _walk_near(cwd, 60):
            for f in fs:
                p = os.path.join(r, f)
                if f.lower().endswith(_MADE) and not f.startswith("~$") and os.path.getmtime(p) >= t0 - 1:
                    got.append(p)
    except OSError:
        return ""
    lines, left = [], most
    for p in sorted(got, key=os.path.getmtime)[-6:]:
        name = os.path.relpath(p, cwd)
        try:
            if os.path.getsize(p) > 5_000_000:
                lines.append("- %s (%s)" % (name, _human(os.path.getsize(p))))
                continue
            if p.lower().endswith(TB.EXTS):
                body = []
                for sheet, rows in TB.grids(p)[:6]:
                    rows = [r for r in rows if any(c not in (None, "") for c in r)]
                    body.append("  %s%d filas: %s" % (sheet + ", " if sheet else "", max(0, len(rows) - 1), " / ".join(" | ".join("" if c is None else str(c)[:40] for c in r[:10]) for r in rows[:14])))
                text = "\n" + "\n".join(b[:max(200, left // len(body))] for b in body) if body else " vacío"
            else:
                d = lectura.open_document(p)
                text = " " + re.sub(r"\s+", " ", d.read_part(0, False, None) if d.n else "").strip()[:300]
        except Exception as e:                              # no se abre: el usuario tampoco podrá
            lines.append("- %s: NO VALE, no se puede abrir (%s). Hazlo con create_document." % (name, str(e)[:120]))
            continue
        text = text[:max(120, left)]
        left -= len(text)
        lines.append("- %s:%s" % (name, text))
        if p.lower().endswith(TB.EXTS) and had is not None and os.path.normcase(os.path.abspath(p)) not in had and p not in ctx.extras.setdefault("de_programa", []):
            ctx.extras["de_programa"].append(p)
    return "\n[Documentos que ha dejado, con lo que tienen dentro:\n%s]" % "\n".join(lines) if lines else ""


@tool("run_command", "exec", "Ejecuta un comando de la terminal (%s) en la carpeta de trabajo y devuelve su salida%s"
      " Con background=true lo deja corriendo (servidores, vigilantes) y devuelve un id para command_output y stop_command." % (
          osys.shell_label(), ", errores incluidos: no añadas 2>&1. No existen &&, || ni ?: (usa ; e if). El código de salida es el de la última "
                              "orden: puede haber errores antes aunque sea 0." if osys.WIN else "."),
      {"command": S("Comando o script de %s" % osys.shell_label()), "timeout": I("Segundos máximos (por defecto 60; más en instalar, compilar y probar; hasta 3600)"),
       "cwd": S("Carpeta donde ejecutar"), "background": B("Dejarlo corriendo en segundo plano")}, ["command"])
def run_command(a, ctx):
    cmd = str(a["command"])
    by_hand(cmd, ctx)
    first = re.match(r"\s*([A-Za-z]+_\w+)", cmd)
    if first and first.group(1) in TOOLS:            # «open_target "calc.exe"» en la terminal: solo daría un error
        if not shutil.which(first.group(1)):
            raise ToolError("«%s» es una de tus herramientas, no un comando de la terminal: llámala directamente como "
                            "herramienta." % first.group(1))
    usual = whole((ctx.extras or {}).get("command_timeout")) or 60
    timeout = min(max(whole(a.get("timeout")) or (max(usual, 600) if _SLOW.search(cmd) else usual), 1), 3600)
    cwd = ctx.path(a["cwd"]) if a.get("cwd") else ctx.workspace
    os.makedirs(cwd, exist_ok=True)
    asked, began, had = cmd, time.time(), _books_near(cwd)
    cmd, pip_note = same_python_pip(ps_lookup(inline_python(cmd)))
    if a.get("background"):
        from . import harness
        pid = harness.bg_start(cmd, cwd)
        bg_wait(pid, ctx, 4, quiet=1.0)
        return "Iniciado en segundo plano con id %s.\n%s" % (pid, clip(harness.bg_output(pid, 60), room(ctx, 100)))
    # PowerShell pasa la salida del programa línea a línea; con el procesador ocupado (el propio programa, si compila) esperaba
    # turno en cada una: 4 000 líneas, más de dos minutos y medio. Con prioridad, menos de un segundo
    p = subprocess.Popen(osys.shell_argv(cmd, report_exit=True, wrap=True), cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, env=cmd_env(), **osys.popen_kwargs(interactive=True))
    chunks, tail, size, lost = [], deque(), [0, 0], [0]

    def reader():
        for b in iter(lambda: p.stdout.read1(65536), b""):
            if size[0] < OUT_HEAD:
                chunks.append(b)
                size[0] += len(b)
                continue
            tail.append(b)
            size[1] += len(b)
            while size[1] > OUT_TAIL:
                n = len(tail.popleft())
                size[1] -= n
                lost[0] += n
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    t0, why = time.time(), None
    while p.poll() is None:
        if ctx.stop.is_set():
            why = "cancelado por el usuario"
            break
        if time.time() - t0 > timeout:
            why = "tiempo agotado (%ds)" % timeout
            break
        time.sleep(0.1)
    if why:
        _kill_tree(p.pid)
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            pass
    th.join(2)
    if not th.is_alive():
        p.stdout.close()
    gap = ("\n...[la salida era enorme: aquí faltan %s]...\n" % _human(lost[0])).encode("utf-8") if lost[0] else b""
    out = decode_output(b"".join(chunks) + gap + b"".join(tail))
    last = None                                  # código del último programa, según la propia terminal (Windows)
    m = re.search(r"(?m)^%s(-?\d*)[ \t]*\r?\n?" % re.escape(osys.EXIT_MARK), out)
    if m:                                        # (los errores de PowerShell llegan después de la marca: no es la última línea)
        out, last = out[:m.start()] + out[m.end():], (int(m.group(1)) if m.group(1) else None)
    out = clixml_text(out).strip()
    if osys.WIN:
        out = powershell_text(out).strip()
    # sin espacios de relleno al final de cada linea ni filas vacias repetidas (las tablas de PowerShell rellenan mucho):
    # menos tokens = el modelo local lee la salida antes
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(l.rstrip() for l in out.splitlines()))
    where = ""
    most = room(ctx)
    if len(out) > most:                          # no cabe: queda entera en un archivo, para leer lo que falte
        full = spill(out)
        where = ("la salida entera (%d líneas) está en %s: búscale lo que te interese con search_files o léela por partes con read_file" % (
            out.count("\n") + 1, full)) if full else ""
    hint = script_hint(ctx, cwd, asked, out)
    out = clip(out, most, where) + pip_hint(out, cmd) + net_hint(out) + (("\n" + pip_note) if pip_note else "") + hint
    if re.search(r"\bpy(?:thon[\d.]*)?(?:\.exe)?\s", asked):  # solo de los programas: un «npm install» no deja documentos que contar
        out += made_note(ctx, cwd, began, had=had)
    if why:
        more = (". Si es normal que tarde más, repítelo con un timeout mayor (hasta 3600) o con background=true" if why.startswith("tiempo") else "")
        return (out + "\n" if out else "(sin salida hasta ese momento)\n") + "[Proceso terminado junto con los que abrió: %s%s]" % (why, more)
    code = p.returncode
    if osys.WIN and code == 0 and "FullyQualifiedErrorId" in out:     # errores a mitad que el código final no refleja
        out += "\n[Hubo errores de PowerShell aunque el código final sea 0: revisa la salida]"
    if last is not None and last != code:        # PowerShell da error por su cuenta (p. ej. texto en stderr) o lo oculta
        return (out or "(sin salida)") + "\n[código de salida del último programa: %d · PowerShell terminó con %d]" % (last, code)
    return (out or "(sin salida)") + "\n[código de salida %d]" % code


@tool("run_python", "exec",
      "Ejecuta Python para analizar datos, calcular o dibujar, con pandas (pd), numpy y matplotlib, en la carpeta de trabajo. "
      "Solo se ve lo que imprimas con print(). Cada figura de matplotlib se muestra al usuario sola (sin plt.show); para guardarla, "
      "plt.savefig('nombre.png'). Cada llamada empieza de cero: no recuerda variables de las anteriores.",
      {"code": S("Código Python completo"), "timeout": I("Segundos máximos (por defecto 120, hasta 3600)")}, ["code"])
def run_python(a, ctx):
    from . import analysis
    code = str(a.get("code") or "")
    if not code.strip():
        raise ToolError("Falta el código.")
    by_hand(code, ctx)
    timeout, began, had = min(max(whole(a.get("timeout")) or 120, 5), 3600), time.time(), _books_near(ctx.workspace)
    try:
        out, figs, note, status, ok = analysis.run_code(code, ctx.workspace, ctx.stop, timeout)
    except RuntimeError as e:
        raise ToolError("No se pudo preparar Python para el análisis: %s" % e)
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(l.rstrip() for l in out.splitlines()))
    most, where = room(ctx, len(note) + 200), ""
    if len(out) > most:
        full = spill(out, "python")
        where = "la salida entera está en %s: léela por partes con read_file" % full if full else ""
    text = note + (clip(out, most, where) or "(sin salida de texto)")
    if figs:
        text += "\n[%s al usuario]" % ("1 gráfico mostrado" if len(figs) == 1 else "%d gráficos mostrados" % len(figs))
    if status:
        text += "\n" + status
    text += script_hint(ctx, ctx.workspace, code, out) + made_note(ctx, ctx.workspace, began, had=had)
    if not ok and not figs:
        raise ToolError(text)
    return {"text": text, "images": figs} if figs else text


@tool("open_target", "exec", "Abre un programa, archivo, carpeta o enlace con la aplicación predeterminada (no espera a que termine).",
      {"target": S("Ruta, nombre de un programa o URL"), "args": S("Argumentos, solo para programas")}, ["target"])
def open_target(a, ctx):
    t = str(a["target"]).strip()
    link = re.match(r"([a-z][a-z0-9+.-]+):", t, re.I)
    if link and link.group(1).lower() != "file":
        osys.open_path(t)
        return "Abierto: " + t
    if link:                                               # file:///C:/… → la ruta normal
        t = urllib.request.url2pathname(urllib.parse.urlparse(t).path)
    local = ctx.path(t) if os.path.exists(ctx.path(t)) else t
    try:
        if a.get("args"):
            osys.run_program(local, str(a["args"]))
        elif os.path.exists(local) or not re.search(r"[\\/]", t):
            try:
                osys.open_path(local)
            except OSError:
                osys.run_program(local)
        else:
            raise missing(ctx.path(t), ctx)
    except OSError as e:
        raise ToolError("No se pudo abrir «%s»: %s. Comprueba el nombre o da la ruta completa." % (t, e.strerror or e))
    return "Abierto: " + t


@tool("wait", "read", "Espera unos segundos, o hasta que se abra una ventana. (Para procesos en segundo plano, command_output con wait; para "
      "páginas, browser_read con wait_for.)",
      {"seconds": I("Segundos (hasta 120)"), "window": S("Seguir en cuanto haya una ventana con esto en el título")}, ["seconds"])
def wait(a, ctx):
    try:
        s = float(a.get("seconds") or 1)
    except (TypeError, ValueError):
        s = whole(a.get("seconds")) or 1
    t0, s, q = time.time(), min(max(s, 0.1), 120), str(a.get("window") or "").strip()
    while time.time() - t0 < s and not ctx.stop.is_set():
        if q:
            title = _find_window(q)[1]
            if title:
                return "Ya está la ventana «%s» (%.1f s)." % (title, time.time() - t0)
        time.sleep(0.3 if q else 0.1)
    if q:
        raise ToolError("Tras %d s: %s" % (s, _no_window_msg(q)))
    return "Esperé %.1fs" % (time.time() - t0)


# ---------------------------------------------------------------- web
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept-Language": "es,en;q=0.8"}


def html_to_text(h, main=False):
    """Texto legible de una pagina. main=True: solo el contenido principal (<main>/<article>), sin menus, barras
    laterales ni pies, para que un modelo local no gaste su contexto en navegacion."""
    return _flatten(main_html(h) if main else _drop_code(h), main)


def _drop_code(h):
    return re.sub(r"(?is)<(script|style|noscript|svg|head|template)[^>]*>.*?</\1>", " ", h)


def main_html(h):
    """El HTML del contenido principal de una página (<main>/<article>), sin menús, barras laterales ni pies."""
    h = _drop_code(h)
    for tag in ("main", "article"):
        m = re.search(r"(?is)<%s\b[^>]*>(.*)</%s>" % (tag, tag), h)
        if m and len(m.group(1)) > 500:
            h = m.group(1)
            break
    else:
        m = re.search(r"(?is)<(div|section)\b[^>]*role=[\"']main[\"'][^>]*>(.*)", h)
        if m:
            h = m.group(2)
    h = re.sub(r"(?is)<(nav|aside|footer|header|form|button|select)\b[^>]*>.*?</\1>", " ", h)
    # índices laterales, menús…; «toctree» no: en la documentación hecha con Sphinx es el contenido de las páginas índice
    h = re.sub(r"(?is)<(div|ul|section)\b[^>]*(class|id)=[\"'][^\"']*(toc(?!tree)|sidebar|sphinxsidebar|navbar|menu|breadcrumb|cookie|related)[^\"']*[\"'][^>]*>.*?</\1>", " ", h)
    # publicidad: «ad», «ads», «sponsor», «promo», «banner»… como palabra de la clase o del id (no «header» ni «download»)
    return re.sub(r"(?is)<(div|aside|section|ins|iframe)\b[^>]*(class|id)=[\"'](?:[^\"']*[\s_-])?(ad|ads|adsbygoogle|advert\w*|"
                  r"sponsor\w*|promo\w*|banner)(?:[\s_-][^\"']*)?[\"'][^>]*>.*?</\1>", " ", h)


def page_credits(h):
    """Autor y fecha de una página según sus metadatos (' · autor: X · publicado: 2026-01-02' o ''). El texto principal los
    pierde a menudo (van en una línea de iconos o en la cabecera) y son justo lo que hace falta para citar la fuente."""
    def meta(*names):
        for n in names:
            m = (re.search(r"(?is)<meta\b[^>]*(?:name|property|itemprop)=[\"']%s[\"'][^>]*content=[\"']([^\"']{1,200})[\"']" % re.escape(n), h)
                 or re.search(r"(?is)<meta\b[^>]*content=[\"']([^\"']{1,200})[\"'][^>]*(?:name|property|itemprop)=[\"']%s[\"']" % re.escape(n), h))
            if m and m.group(1).strip():
                return html.unescape(m.group(1)).strip()
        return ""
    author = meta("author", "article:author", "parsely-author", "dc.creator", "twitter:creator")
    date = meta("article:published_time", "datePublished", "date", "dc.date", "pubdate", "parsely-pub-date", "og:updated_time", "article:modified_time")
    if not date:
        m = re.search(r"(?is)<time\b[^>]*datetime=[\"']([^\"']{4,40})[\"']", h)
        date = m.group(1).strip() if m else ""
    if not author or not date:                       # datos estructurados (JSON-LD), que es donde más páginas los ponen
        for blob in re.findall(r"(?is)<script\b[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", h)[:6]:
            if not author:
                m = re.search(r'"author"\s*:\s*(?:\[\s*)?(?:\{[^{}]*?"name"\s*:\s*"([^"]{1,120})"|"([^"]{1,120})")', blob, re.S)
                author = (m.group(1) or m.group(2) or "").strip() if m else ""
            if not date:
                m = re.search(r'"datePublished"\s*:\s*"([^"]{4,40})"', blob)
                date = m.group(1).strip() if m else ""
    if author.lower().startswith("http"):
        author = ""
    date = re.sub(r"T.*$", "", date) if re.match(r"\d{4}-\d{2}-\d{2}T", date) else date
    return ((" · autor: " + author[:80]) if author else "") + ((" · publicado: " + date[:40]) if date else "")


def page_links(h, base, mx=20):
    """Los primeros enlaces (texto y dirección completa) de un trozo de HTML, sin repetir ni anclas de la misma página:
    sin ellos el modelo no puede seguir a otra página salvo adivinando la dirección."""
    out, seen = [], {base.split("#")[0].rstrip("/")}
    for m in re.finditer(r"(?is)<a\b[^>]*?\bhref=[\"']([^\"'#][^\"']*)[\"'][^>]*>(.*?)</a>", h):
        url = urllib.parse.urljoin(base, html.unescape(m.group(1)).strip()).split("#")[0]
        if not re.match(r"(?i)https?://", url) or url.rstrip("/") in seen:
            continue
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", " ", m.group(2)))).strip()
        if len(text) < 3:
            continue
        seen.add(url.rstrip("/"))
        out.append("- %s: %s" % (text[:80], url))
        if len(out) >= mx:
            break
    return out


_INLINE = (r"a|span|code|b|i|em|strong|sub|sup|small|mark|kbd|var|abbr|s|u|q|cite|time|label|font|tt|samp|bdi|bdo|data|wbr|"
           r"del|ins|dfn")


def _flatten(h, main):
    # los bloques de código, tal cual (antes cada etiqueta de su coloreado se volvía un espacio: «dt . datetime (»)
    pres = []

    def keep(m):
        pres.append(html.unescape(re.sub(r"(?s)<[^>]+>", "", re.sub(r"(?i)<br\s*/?>", "\n", m.group(1)))))
        return "\n\x00PRE%d\x00\n" % (len(pres) - 1)
    h = re.sub(r"(?is)<pre\b[^>]*>(.*?)</pre>", keep, h)
    h = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h[1-6]|section|article|ul|ol|table|pre|blockquote)>", "\n", h)
    h = re.sub(r"(?i)<(h[1-6])[^>]*>", "\n\n## ", h) if main else h
    # las etiquetas en línea (enlaces, código, negrita…) se quitan sin dejar hueco: no parten palabras ni código
    h = re.sub(r"(?i)</?(?:%s)\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>" % _INLINE, "", h)
    # el resto, por un espacio, respetando las comillas: un atributo puede llevar «>» dentro (Wikipedia guarda JSON en data-mw)
    h = re.sub(r"<(?:[^>\"']|\"[^\"]*\"|'[^']*')*>|<[^>]+>", " ", h)
    h = html.unescape(h)
    h = re.sub(r"[ \t\r\f\v]+", " ", h)
    h = re.sub(r" *\n *", "\n", h)
    h = re.sub(r"\n{3,}", "\n\n", h)
    h = re.sub(r"\x00PRE(\d+)\x00", lambda m: "```\n" + pres[int(m.group(1))].strip("\n") + "\n```", h)
    return h.strip()


OFFLINE_MSG = ("Este equipo no tiene conexión a internet ahora mismo. No insistas con herramientas que la necesitan (buscar en "
               "la web, abrir páginas, descargar, instalar paquetes): fallarán. Sigue con lo que hay en el equipo y, si la tarea no "
               "puede hacerse sin internet, díselo al usuario y propón una alternativa que no la necesite.")
_NET_ERR = re.compile(r"(getaddrinfo failed|name or service not known|temporary failure in name resolution|could not resolve host|"
                      r"network is unreachable|no route to host|failed to establish a new connection|max retries exceeded|"
                      r"connection timed out|unable to access 'https?://|enotfound|eai_again|etimedout|"
                      r"winerror 1100[14]|no such host is known|no se pudo resolver|host desconocido)", re.I)


def offline(max_age=20):
    """True solo si se acaba de comprobar que no hay salida a internet (nunca por un fallo de la comprobación)."""
    try:
        from . import provision as P
        return not P.online(timeout=1.5, max_age=max_age)
    except Exception:
        return False


def net_hint(out):
    """Pista para el modelo cuando un comando falló por la red y de verdad no hay internet (pip, git, npm, curl…)."""
    if out and _NET_ERR.search(out[-6000:]) and offline():
        return "\n[Pista de Jayth: el comando falló por la red. " + OFFLINE_MSG + "]"
    return ""


def web_url(url):
    """La dirección lista para pedirla, o un error que diga qué hacer. Solo http(s): «file:///» leería archivos del equipo sin pasar
    por sus permisos. Admite lo que se escribe a mano: sin «https://», con eñes o con espacios."""
    url = str(url or "").strip().strip("<>\"'`").strip()
    m = re.match(r"([a-z][a-z0-9+.-]*):(?!\d+(?:/|$))", url, re.I)
    scheme = m.group(1).lower() if m else ""
    if scheme == "file" or len(scheme) == 1 or url.startswith(("\\\\", "/")):
        raise ToolError("«%s» es un archivo del equipo, no una dirección web. Léelo con read_file o read_document; para ver una página, show_canvas "
                        "con path. Si hace falta un servidor: run_command «python -m http.server 8000» con background=true en su carpeta y "
                        "abre http://127.0.0.1:8000." % url[:200])
    if scheme and scheme not in ("http", "https"):
        raise ToolError("Solo se pueden abrir direcciones http o https: «%s» no lo es." % url[:200])
    if not scheme:
        url = ("http://" if re.match(r"(?i)(localhost|127\.|0\.0\.0\.0|\[::1\]|192\.168\.|10\.)", url) else "https://") + url
    try:
        u = urllib.parse.urlsplit(url)
        host, port = u.hostname or "", u.port
        host = host if host.isascii() else host.encode("idna").decode("ascii")
        if not host or re.search(r"\s", host):
            raise ValueError
    except (ValueError, UnicodeError):
        raise ToolError("«%s» no es una dirección web válida." % url[:200])
    user = u.netloc.rpartition("@")[0]
    net = (user + "@" if user else "") + ("[%s]" % host if ":" in host else host) + (":%d" % port if port else "")
    q = lambda s: urllib.parse.quote(s, safe="%/:=&?~+!$,;'@()*[]|")
    return urllib.parse.urlunsplit((u.scheme.lower(), net, q(u.path), q(u.query), u.fragment))


def _open_url(url, timeout=20, headers=None, data=None):
    """La respuesta de una dirección, con un segundo intento si el servidor está saturado o tarda. Los errores enseñan qué hacer."""
    for again in (True, False):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers or UA), timeout=timeout)
        except urllib.error.HTTPError as e:     # el servidor respondió, pero con error: eso le sirve al modelo
            if again and e.code in (429, 502, 503, 504):
                time.sleep(min(whole(e.headers.get("Retry-After")) or 2, 6))
                continue
            body = ""
            try:
                body = html_to_text(e.read(4000).decode("utf-8", "replace"))[:600]
            except Exception:
                pass
            tip = {401: " Pide iniciar sesión.", 403: " Rechaza los accesos automáticos: prueba con browser_open u otra fuente.",
                   404: " Esa página no existe: busca la dirección correcta con web_search.", 429: " Demasiadas peticiones seguidas: espera o usa otra fuente."}
            raise ToolError("El servidor respondió HTTP %d (%s) en %s.%s%s" % (e.code, e.reason, url, tip.get(e.code, ""), ("\n" + body) if body else ""))
        except Exception as e:
            reason = getattr(e, "reason", e)
            if again and "timed out" in str(reason) and not _is_local(url):
                continue
            if _is_local(url):
                raise ToolError("No responde %s: %s. ¿Está en marcha el servidor? (revisa command_output si lo lanzaste en segundo plano)" % (url, reason))
            if offline():
                raise ToolError("Sin conexión a internet: no se pudo abrir %s. %s" % (url, OFFLINE_MSG))
            raise ToolError("No se pudo acceder a %s (hay internet: revisa la dirección o prueba otra fuente): %s" % (url, reason))


def _http_get(url, timeout=20, data=None, max_bytes=12_000_000):
    with _open_url(url, timeout, data=data) as r:
        raw = r.read(max_bytes)
        ctype = r.headers.get("Content-Type", "")
        m = re.search(r"charset=[\"']?([\w-]+)", ctype) or re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", raw[:3000], re.I)
        cs = m.group(1) if m else "utf-8"               # (muchas webs antiguas lo dicen solo dentro de la página)
        return raw, ctype, cs if isinstance(cs, str) else cs.decode("ascii", "replace"), r.geturl()


def _is_local(url):
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host in ("localhost", "::1", "0.0.0.0") or host.startswith("127.") or host.endswith((".localhost", ".test", ".local"))


_PAGES = OrderedDict()          # lo leído hace poco: seguir por «start» no vuelve a descargar (ni cambia el texto a media lectura)
_DOC_TYPES = {"application/pdf": ".pdf", "application/epub+zip": ".epub", "application/rtf": ".rtf",
              "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
              "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx"}


def _web_text(url, as_html, links=20):
    """(texto, dirección final, autor y fecha) de una dirección: páginas, texto, JSON o documentos (PDF, Word…)."""
    raw, ctype, cs, final = _http_get(url, max_bytes=40_000_000)
    kind = ctype.split(";")[0].strip().lower()
    ext = _DOC_TYPES.get(kind) or (os.path.splitext(urllib.parse.urlparse(final).path)[1].lower() if kind in ("", "application/octet-stream") else "")
    if raw[:5] == b"%PDF-":
        ext = ".pdf"
    if ext in DOC_EXTS:
        from . import lectura
        fd, tmp = tempfile.mkstemp(suffix=ext, prefix="jayth_web_")
        try:
            with os.fdopen(fd, "wb") as h:
                h.write(raw)
            return lectura.full_text(tmp), final, ""
        except RuntimeError as e:
            raise ToolError("%s: %s" % (final, e))
        finally:
            os.remove(tmp)
    if (ctype and not re.search(r"text|json|xml|html|javascript|yaml|csv", kind)) or b"\0" in raw[:2000]:
        raise ToolError("%s no es una página ni un texto (%s, %s). %s" % (
            final, kind or "tipo desconocido", _human(len(raw)),
            "Descárgala con download_file y mírala con view_image." if kind.startswith("image/") else "Usa download_file para guardarlo."))
    try:
        txt = raw.decode(cs, errors="replace")
    except LookupError:
        txt = raw.decode("utf-8", errors="replace")
    credits = ""
    if ("html" in kind or txt.lstrip()[:15].lower().startswith(("<!doctype", "<html"))) and not as_html:
        # webs de internet: solo el contenido principal y sus enlaces; tu propia web en local: todo (botones, formularios…)
        if _is_local(final):
            return html_to_text(txt), final, ""
        try:
            credits = page_credits(txt)
        except Exception:
            pass
        body = main_html(txt)
        links = page_links(body, final, links)
        txt = _flatten(body, True) + ("\n\nEnlaces de la página:\n" + "\n".join(links) if links else "")
    return txt, final, credits


@tool("web_fetch", "net", "Lee una página web (su texto principal y sus enlaces), un texto, un JSON o un PDF de internet o de un servidor local. "
      "Si no cabe, dice con qué start seguir.",
      {"url": S("Dirección"), "start": I("Desde qué carácter seguir leyendo"), "raw": B("El HTML tal cual (para revisar tu propia web)"),
       "max_chars": I("Máximo de caracteres (por defecto, los que quepan)")}, ["url"], parallel=True)
def web_fetch(a, ctx):
    url, as_html, start = web_url(a["url"]), truthy(a.get("raw")), max(0, whole(a.get("start")) or 0)
    got = _PAGES.get((url, as_html)) if start else None
    if got is None or time.time() - got[0] > 900:
        got = (time.time(),) + _web_text(url, as_html, 20 if room(ctx) <= 12000 else 60)
        _PAGES[(url, as_html)] = got
        while len(_PAGES) > 8:
            _PAGES.popitem(last=False)
    _, txt, final, credits = got
    most = room(ctx, 400)                    # nunca más de lo que cabe: el recorte general quitaría un trozo del medio
    most = min(most, max(500, whole(a.get("max_chars")) or most))
    if start and start >= len(txt):
        raise ToolError("La página termina en el carácter %d: ya la has leído entera." % len(txt))
    end = min(len(txt), start + most)
    if end < len(txt):                       # el corte, entre palabras (mejor aún, entre líneas), no a mitad de una
        cut = txt.rfind("\n", start + most * 3 // 4, end)
        cut = cut if cut > 0 else txt.rfind(" ", start + most * 9 // 10, end)
        if cut > start:
            end = cut + 1
    rest = len(txt) - end
    head = "[%s · %d caracteres%s%s]\n" % (final, len(txt), (" · desde el %d" % start) if start else "", credits)
    return head + (txt[start:end] or "(página sin texto: puede que lo ponga su JavaScript; prueba con browser_open)") + (
        ("\n...[quedan %d caracteres: llama de nuevo con start=%d para seguir]" % (rest, end)) if rest > 0 else "")


def _search_brave(q, mx, key):
    req = urllib.request.Request("https://api.search.brave.com/res/v1/web/search?" + urllib.parse.urlencode({"q": q, "count": mx}),
                                 headers={"Accept": "application/json", "X-Subscription-Token": key})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
    except Exception as e:
        raise ToolError("Brave Search falló: %s" % e)
    res = (d.get("web") or {}).get("results") or []
    return "\n".join("%d. %s\n   %s\n   %s" % (i, r.get("title", ""), r.get("url", ""), html_to_text(r.get("description", ""))) for i, r in enumerate(res[:mx], 1))


def _search_searxng(q, mx, base):
    """SearXNG: buscador libre que se puede alojar en casa (formato JSON activado)."""
    url = base.rstrip("/") + "/search?" + urllib.parse.urlencode({"q": q, "format": "json"})
    raw, _, _, _ = _http_get(url)
    try:
        res = json.loads(raw.decode("utf-8")).get("results", [])
    except ValueError:
        raise ToolError("SearXNG no devolvió JSON: activa 'json' en search.formats de su configuración.")
    return "\n".join("%d. %s\n   %s\n   %s" % (i, r.get("title", ""), r.get("url", ""), _strip(r.get("content", ""))) for i, r in enumerate(res[:mx], 1))


def _strip(s):
    return html_to_text(s or "")


def _search_wikipedia(q, mx):
    out = []
    for lang in ("es", "en"):
        url = "https://%s.wikipedia.org/w/api.php?" % lang + urllib.parse.urlencode(
            {"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": mx})
        raw, _, _, _ = _http_get(url)
        for r in json.loads(raw.decode("utf-8")).get("query", {}).get("search", []):
            out.append("%d. %s (Wikipedia %s)\n   https://%s.wikipedia.org/wiki/%s\n   %s" % (
                len(out) + 1, r["title"], lang, lang, urllib.parse.quote(r["title"].replace(" ", "_")), html_to_text(r["snippet"])))
        if len(out) >= mx:
            break
    return "\n".join(out[:mx])


def _search_ddg(q, mx):
    """DuckDuckGo (página HTML, por GET: por POST bloquea enseguida). None si pide un captcha (no se salta)."""
    raw, _, _, _ = _http_get("https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": q}))
    page = raw.decode("utf-8", errors="replace")
    if 'class="result__a"' not in page:
        return None if "anomaly" in page else ""
    out = []
    for blk in page.split('class="result__a"')[1:]:
        m = re.search(r'href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
        if not m:
            continue
        link = html.unescape(m.group(1))
        qs = urllib.parse.urlparse(link)
        if "uddg" in qs.query:
            link = urllib.parse.parse_qs(qs.query)["uddg"][0]
        if "duckduckgo.com/y.js" in link:              # anuncios
            continue
        title = html_to_text(m.group(2))
        sn = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', blk, re.S)
        out.append("%d. %s\n   %s\n   %s" % (len(out) + 1, title, link, html_to_text(sn.group(1)) if sn else ""))
        if len(out) >= mx:
            break
    return "\n".join(out)


def _search_bing(q, mx):
    """Bing en formato RSS (sin clave): títulos, enlaces y resúmenes. None si no responde como se espera."""
    from . import i18n
    raw, _, _, _ = _http_get("https://www.bing.com/search?" + urllib.parse.urlencode({"q": q, "format": "rss", "setlang": i18n.LANG}))
    x = raw.decode("utf-8", errors="replace")
    items = re.findall(r"<item>(.*?)</item>", x, re.S)
    if not items:
        return None if "<rss" not in x else ""
    out = []
    for it in items:
        g = lambda tag: html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(r"<%s>(.*?)</%s>" % (tag, tag), it, re.S) or [None, ""])[1]))
        link = g("link").strip()
        if not link:
            continue
        out.append("%d. %s\n   %s\n   %s" % (len(out) + 1, html_to_text(g("title")), link, html_to_text(g("description"))))
        if len(out) >= mx:
            break
    return "\n".join(out)


_DDG_PAUSE = [0.0]          # si DuckDuckGo pide captcha, se deja descansar un rato (y se usa Bing)
_SEARCH_LOCK = threading.Lock()      # el navegador oculto tiene una sola página: dos búsquedas a la vez se pisarían
SEARCHER = None             # búsquedas con el motor del navegador integrado, sin mostrarlo (lo pone la ventana)


def _bing_url(u):
    """Los enlaces de Bing pasan por bing.com/ck/a?…&u=a1<base64>: el destino real."""
    if "bing.com/ck/a" not in u:
        return u
    v = (urllib.parse.parse_qs(urllib.parse.urlparse(u).query).get("u") or [""])[0]
    if v.startswith("a1"):
        try:
            return base64.urlsafe_b64decode(v[2:] + "=" * (-len(v[2:]) % 4)).decode("utf-8", "replace")
        except Exception:
            pass
    return u


def _search_browser(engine, q, mx, ctx):
    """Con el navegador integrado (oculto): como un navegador normal, sin saltarse captchas. None si no se pudo."""
    s = SEARCHER
    if s is None:
        return None
    with _SEARCH_LOCK:
        res = s.search(engine, q, getattr(ctx, "stop", None))
    if res is None:
        return None
    out = []
    for r in res:
        link = str(r.get("u") or "")
        if engine == "ddg" and "uddg=" in link:
            link = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("uddg", [link])[0]
        link = _bing_url(link)
        if not link.startswith("http") or "duckduckgo.com/y.js" in link:
            continue
        out.append("%d. %s\n   %s\n   %s" % (len(out) + 1, " ".join(str(r.get("t") or "").split()), link, " ".join(str(r.get("s") or "").split())))
        if len(out) >= mx:
            break
    return "\n".join(out)


@tool("web_search", "net", "Busca en internet y devuelve títulos, enlaces y resúmenes; después lee con web_fetch lo que interese.",
      {"query": S("Texto de búsqueda"), "max_results": I("Resultados (por defecto 6, hasta 20)"),
       "site": S("Solo en este dominio, p. ej. docs.python.org")}, ["query"], parallel=True)
def web_search(a, ctx):
    mx = min(20, max(1, whole(a.get("max_results")) or 6))
    q = str(a["query"])
    site = re.sub(r"^(https?://)?(www\.)?", "", str(a.get("site") or "").strip()).split("/")[0]
    if site and "site:" not in q:
        q += " site:" + site                     # lo entienden DuckDuckGo, Bing, Brave y SearXNG
    ex = ctx.extras or {}
    prov = ex.get("search_provider", "auto")
    if prov == "searxng" and ex.get("searxng_url"):
        return _search_searxng(q, mx, ex["searxng_url"]) or "Sin resultados."
    if offline():                    # sin internet no tiene sentido probar un buscador tras otro (cada uno tarda en fallar)
        raise ToolError("Sin conexión a internet: no se puede buscar en la web. " + OFFLINE_MSG)
    key = ex.get("brave_key")
    if key and prov in ("auto", "brave"):
        return _search_brave(q, mx, key) or "Sin resultados."
    # sin configurar nada: DuckDuckGo y, si bloquea o no responde, Bing; Wikipedia solo si ninguno contesta
    errors = []
    sources = (("DuckDuckGo", _search_ddg),
               ("Bing (navegador)", lambda q_, mx_: _search_browser("bing", q_, mx_, ctx)),
               ("DuckDuckGo (navegador)", lambda q_, mx_: _search_browser("ddg", q_, mx_, ctx)),
               ("Bing", _search_bing))
    empty = False
    for name, fn in sources:
        if fn is _search_ddg and time.time() < _DDG_PAUSE[0]:
            continue
        try:
            res = fn(q, mx)
        except ToolError as e:
            errors.append("%s: %s" % (name, str(e)[:120]))
            continue
        if res is None:
            if fn is _search_ddg:
                _DDG_PAUSE[0] = time.time() + 600
            errors.append("%s: pidió verificación o no respondió" % name)
            continue
        if res:
            return res
        empty = True                                  # sin resultados aquí: se prueba la siguiente fuente
    if empty and not errors:
        return "Sin resultados."
    wiki = _search_wikipedia(q, mx)
    return ("[Los buscadores no respondieron ahora mismo (%s); solo hay resultados de Wikipedia. Si no sirven, abre con "
            "web_fetch una página que conozcas o vuelve a buscar en unos minutos.]\n" % "; ".join(errors)) + (wiki or "Sin resultados en Wikipedia.")


def _download_name(url, headers):
    """Con qué nombre se guarda: el que dice el servidor o el de la dirección, sin nada que no valga en un nombre de archivo."""
    cd = headers.get("Content-Disposition") or ""
    m = re.search(r"filename\*\s*=\s*([\w-]*)'[^']*'([^;]+)", cd, re.I)
    if m:
        try:
            name = urllib.parse.unquote(m.group(2).strip(), encoding=m.group(1) or "utf-8", errors="replace")
        except LookupError:
            name = urllib.parse.unquote(m.group(2).strip())
    else:
        m = re.search(r'filename\s*=\s*"?([^";]+)', cd, re.I)
        name = m.group(1) if m else urllib.parse.unquote(urllib.parse.urlparse(url).path)
    name = re.sub(r'[<>:"|?*\x00-\x1f]', "_", re.split(r"[\\/]", name)[-1]).strip(" .")[-120:]
    return name if name and not re.match(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\.|$)", name) else "descarga.bin"


@tool("download_file", "net", "Descarga un archivo de internet al disco.",
      {"url": S("URL del archivo"), "dest": S("Archivo o carpeta de destino (por defecto, la carpeta «descargas» de trabajo)")}, ["url"])
def download_file(a, ctx):
    url = web_url(a["url"])
    with _open_url(url, 30) as r:
        name = _download_name(r.geturl(), r.headers)
        want = str(a.get("dest") or "")
        dest = ctx.path(want or "descargas")
        if not want or os.path.isdir(dest) or want.endswith(("/", "\\")):
            dest = os.path.join(dest, name)
            base, ext = os.path.splitext(dest)
            n = 2
            while not want and os.path.exists(dest):         # sin destino pedido no se pisa una descarga anterior
                dest, n = "%s (%d)%s" % (base, n, ext), n + 1
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        size, total, sha, tmp = whole(r.headers.get("Content-Length")) or 0, 0, hashlib.sha256(), dest + ".parte"
        try:                                                 # a un lado y, al terminar, a su sitio: nunca queda un archivo a medias con el nombre bueno
            with open(tmp, "wb") as f:
                while True:
                    if ctx.stop.is_set():
                        raise ToolError("Descarga cancelada: no se guardó nada.")
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
                    sha.update(b)
                    total += len(b)
                    if ctx.call_id:
                        PROGRESS[ctx.call_id] = {"text": "%s%s" % (_human(total), " / " + _human(size) if size else "")}
            if size and total < size:
                raise ToolError("La descarga se cortó: llegaron %s de %s y no se guardó nada. Vuelve a intentarlo." % (_human(total), _human(size)))
            os.replace(tmp, dest)
        except OSError as e:
            raise ToolError("La descarga falló a mitad (%s) y no se guardó nada. Vuelve a intentarlo." % (e.strerror or e))
        finally:
            PROGRESS.pop(ctx.call_id, None)
            if os.path.exists(tmp):
                os.remove(tmp)
        kind = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    ext, note = os.path.splitext(dest)[1].lower(), ""
    if kind == "text/html" and ext not in (".html", ".htm", ".php", ".aspx", ""):
        note = "\nOjo: el servidor mandó una página web, no un %s (quizá pide iniciar sesión o el enlace no es el directo). Ábrela con read_file." % ext
    elif opens_program(dest) or ext in (".zip", ".7z", ".gz", ".xz", ".rar", ".iso"):
        note = "\nSHA-256: %s (compáralo con el que publique su autor antes de usarlo)" % sha.hexdigest()
    return "Descargado %s (%s)%s" % (dest, _human(total), note)


# ---------------------------------------------------------------- control del ordenador (ctypes)
user32 = gdi32 = None
if sys.platform == "win32":
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    V = ctypes.c_void_p
    user32.GetDC.restype = V
    user32.GetDC.argtypes = [V]
    user32.ReleaseDC.argtypes = [V, V]
    gdi32.CreateCompatibleDC.restype = V
    gdi32.CreateCompatibleDC.argtypes = [V]
    gdi32.CreateCompatibleBitmap.restype = V
    gdi32.CreateCompatibleBitmap.argtypes = [V, ctypes.c_int, ctypes.c_int]
    gdi32.SelectObject.restype = V
    gdi32.SelectObject.argtypes = [V, V]
    gdi32.SetStretchBltMode.argtypes = [V, ctypes.c_int]
    gdi32.StretchBlt.argtypes = [V, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, V, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi32.GetDIBits.argtypes = [V, V, wintypes.UINT, wintypes.UINT, V, V, wintypes.UINT]
    gdi32.DeleteObject.argtypes = [V]
    gdi32.DeleteDC.argtypes = [V]

ULONG_PTR = ctypes.c_size_t


class _KI(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _MI(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _HI(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _U(ctypes.Union):
    _fields_ = [("mi", _MI), ("ki", _KI), ("hi", _HI)]


class _INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


class _BIH(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


def _png(w, h, rgb):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    stride = w * 3
    rows = b"".join(b"\x00" + bytes(rgb[y * stride:(y + 1) * stride]) for y in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


_dpi_done = False


def _dpi():
    """Coordenadas en pixeles reales. Si el proceso ya es DPI-aware (p. ej. la app Qt) esto no cambia nada."""
    global _dpi_done
    if not _dpi_done:
        _dpi_done = True
        try:
            if not user32.IsProcessDPIAware():
                user32.SetProcessDPIAware()
        except Exception:
            pass


def _px(fn, *a):
    """Llama al control de macOS/Linux convirtiendo sus errores en errores de herramienta."""
    try:
        return fn(*a)
    except PX.ControlError as e:
        raise ToolError(str(e))


def screen_size():
    if not osys.WIN:
        return _px(PX.screen_size)
    _dpi()
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def _desk():
    """El escritorio entero, con todas sus pantallas (x, y, ancho, alto). Una pantalla a la izquierda de la principal tiene x negativas."""
    if osys.WIN:
        _dpi()
        x, y, w, h = (user32.GetSystemMetrics(k) for k in (76, 77, 78, 79))
        if w > 0 and h > 0:
            return x, y, w, h
    return (0, 0) + tuple(screen_size())


def _screens():
    """[(x, y, ancho, alto)] de cada pantalla, la principal primero (solo Windows; en los demás, la principal)."""
    if not osys.WIN:
        return [(0, 0) + tuple(screen_size())]
    _dpi()
    out = []
    cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    def cb(_m, _dc, r, _lp):
        out.append((r.contents.left, r.contents.top, r.contents.right - r.contents.left, r.contents.bottom - r.contents.top))
        return True
    user32.EnumDisplayMonitors(None, None, cb_t(cb), 0)
    return sorted(out, key=lambda r: (r[:2] != (0, 0), r)) or [(0, 0) + tuple(screen_size())]


def capture(max_w=1024, rect=None, zoom=False):
    """PNG reducido de la pantalla o de una zona (x, y, ancho, alto): (png, ancho_img, alto_img, ancho_real, alto_real).
    zoom: una zona pequeña se amplía (hasta el doble) para leer texto menudo."""
    if not osys.WIN:
        return _px(PX.capture, max_w, rect, zoom)
    if rect:
        X, Y, W, H = rect
    else:
        X, Y = 0, 0
        W, H = screen_size()
    tw = min(max_w, W * 2 if zoom else W)
    th = max(1, round(H * tw / W))
    hdc = user32.GetDC(None)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, tw, th)
    old = gdi32.SelectObject(mdc, bmp)
    gdi32.SetStretchBltMode(mdc, 4)  # HALFTONE
    gdi32.StretchBlt(mdc, 0, 0, tw, th, hdc, X, Y, W, H, 0x00CC0020)
    bih = _BIH(ctypes.sizeof(_BIH), tw, -th, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(tw * th * 4)
    gdi32.GetDIBits(mdc, bmp, 0, th, buf, ctypes.byref(bih), 0)
    gdi32.SelectObject(mdc, old)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(None, hdc)
    raw = bytearray(buf.raw)
    rgb = bytearray(tw * th * 3)
    rgb[0::3] = raw[2::4]
    rgb[1::3] = raw[1::4]
    rgb[2::3] = raw[0::4]
    return _png(tw, th, rgb), tw, th, W, H


def _cursor():
    if not osys.WIN:
        return _px(PX.cursor)
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def _failsafe():
    x, y = _cursor()
    left, top = _desk()[:2]
    if ((x, y) == (0, 0) or (x <= left and y <= top)) and not (not osys.WIN and PX._wayland()):     # (en Wayland no se puede leer el ratón: sirve «Parar»)
        raise Abort(tr("Failsafe: el ratón está en la esquina superior izquierda; se detuvo el agente."))
    if PAUSED.is_set():                              # el usuario pulsó «Pausar» en el aviso: espera a que pulse «Seguir»
        run = CONTROL_RUN
        _ui("paused")
        while PAUSED.is_set():
            if run is not None and run.stop.is_set():
                raise Abort(tr("Detenido por ti."))
            time.sleep(0.2)


def _real(ctx, x, y):
    """Píxel de la última captura -> píxel real de la pantalla (si se capturó una ventana, relativo a ella)."""
    if not ctx.scale:              # sin captura en esta tarea las coordenadas no señalan nada: el clic caería a ciegas
        raise ToolError("Aún no hay ninguna captura en esta tarea, así que esas coordenadas no corresponden a nada de la "
                        "pantalla. Haz antes una captura (screenshot) o usa ui_elements y click_element.")
    X, Y, W, H = _desk()
    ox, oy = getattr(ctx, "origin", None) or (0, 0)
    return max(X + 3, min(X + W - 3, round(ox + float(x) * ctx.scale))), max(Y + 3, min(Y + H - 3, round(oy + float(y) * ctx.scale)))


def _find_window(q):
    """La ventana cuyo título encaja mejor (igual, empieza por, contiene), sin contar las de Jayth."""
    q = q.strip().lower()
    mine = os.getpid()
    best = None
    for hwnd, t in _windows():
        tl = t.lower()
        if q not in tl:
            continue
        if osys.WIN:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == mine:
                continue
        rank = 0 if tl == q else 1 if tl.startswith(q) else 2
        if best is None or rank < best[0]:
            best = (rank, hwnd, t)
    return (best[1], best[2]) if best else (None, None)


def _window_rect(hwnd, title):
    """Trae la ventana al frente y devuelve su zona en la pantalla (x, y, ancho, alto), o None si no se puede saber."""
    if not osys.WIN:
        _px(PX.focus, hwnd, title)
        time.sleep(0.5)
        return PX.window_rect(hwnd, title)
    _dpi()
    _to_front(hwnd)
    r = wintypes.RECT()
    try:                                             # borde visible, sin la sombra de Windows 10/11
        got = ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) == 0
    except Exception:
        got = False
    if not got:
        user32.GetWindowRect(hwnd, ctypes.byref(r))
    X, Y, W, H = _desk()
    x0, y0, x1, y1 = max(X, r.left), max(Y, r.top), min(X + W, r.right), min(Y + H, r.bottom)
    if x1 - x0 < 20 or y1 - y0 < 20:                 # fuera de todas las pantallas: se captura la principal
        return None
    return x0, y0, x1 - x0, y1 - y0


def _to_front(hwnd):
    """Trae la ventana al frente (Windows) y espera a que de verdad lo esté. False si Windows no lo permitió."""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)
    if user32.GetForegroundWindow() != hwnd:
        _key(0x12, False), _key(0x12, True)          # sin una tecla de por medio, Windows no deja cambiar la ventana activa
        user32.SetForegroundWindow(hwnd)
    end = time.time() + 1.5
    while time.time() < end:
        if user32.GetForegroundWindow() == hwnd:
            time.sleep(0.2)                          # que termine de dibujarse delante
            return True
        time.sleep(0.05)
    return False


def _win(q, ctx, wait=6):
    """(id, título) de la ventana pedida; espera unos segundos por si el programa aún está abriendo."""
    UIA.warm()
    hwnd, title = _find_window(q)
    end = time.time() + wait
    while hwnd is None and time.time() < end and not ctx.stop.is_set():
        time.sleep(0.4)
        hwnd, title = _find_window(q)
    if hwnd is None:
        if any(str(q).strip().lower() in t.lower() and _own_window(h) for h, t in _windows()):
            raise ToolError("«%s» es la propia ventana de Jayth, que no se maneja ni se captura a sí misma con el control del "
                            "ordenador. Para ver la pantalla entera usa screenshot sin window." % q)
        raise ToolError(_no_window_msg(q))
    return hwnd, title


def _no_window_msg(q):
    """Al no encontrar la ventana: los títulos que hay ahora (sin las de Jayth), para elegir sin otra llamada."""
    titles, seen = [], set()
    try:
        for h, t in _windows():
            if t and t not in seen and not _own_window(h):
                seen.add(t)
                titles.append(t)
    except Exception:
        pass
    msg = "No hay ninguna ventana cuyo título contenga «%s»." % q
    if titles:
        msg += " Ventanas abiertas ahora: %s%s." % ("; ".join("«%s»" % t for t in titles[:15]),
                                                  " y %d más (list_windows)" % (len(titles) - 15) if len(titles) > 15 else "")
    if osys.WIN:
        msg += (" Ojo: el Explorador de archivos de Windows 11 junta las carpetas en pestañas de una misma ventana, cuyo "
                "título es el de la pestaña activa.")
    return msg


def _own_window(hwnd):
    """¿Es una ventana de este mismo Jayth? (solo se sabe en Windows)"""
    if not osys.WIN:
        return False
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value == os.getpid()


def _zone(ctx, z):
    """«x,y,ancho,alto» de la última captura -> zona real de la pantalla."""
    try:
        vals = [float(v) for v in (z if isinstance(z, (list, tuple)) else re.split(r"[,\s;]+", str(z).strip("[]() ")))]
        x, y, w, h = vals[:4]
    except (ValueError, TypeError):
        raise ToolError("zoom debe ser «x,y,ancho,alto» en píxeles de la última captura, p. ej. «100,200,300,150».")
    X, Y, W, H = _desk()
    sc = ctx.scale or (screen_size()[0] / min(screen_size()[0], 1024))
    ox, oy = getattr(ctx, "origin", None) or (0, 0)
    x0, y0 = max(X, round(ox + x * sc)), max(Y, round(oy + y * sc))
    x1, y1 = min(X + W, round(ox + (x + w) * sc)), min(Y + H, round(oy + (y + h) * sc))
    if x1 - x0 < 8 or y1 - y0 < 8:
        raise ToolError("La zona a ampliar es demasiado pequeña o queda fuera de la pantalla.")
    return x0, y0, x1 - x0, y1 - y0


@tool("screenshot", "control", "Captura la pantalla o solo una ventana, o amplía una zona de la última captura. Las coordenadas de click, drag y scroll "
      "son píxeles de la última imagen. El usuario también la ve.",
      {"window": S("Parte del título de una ventana: la trae al frente y captura solo esa"), "screen": I("Número de pantalla, si hay varias (1 = la principal)"),
       "zoom": S("Zona de la última captura a ampliar, para leer texto pequeño: «x,y,ancho,alto»"), "save_to": S("Guardarla también en este archivo .png")})
def screenshot(a, ctx):
    r = _screenshot(a, ctx)
    if a.get("save_to") and isinstance(r, dict) and r.get("image"):
        p = ctx.path(str(a["save_to"]))
        if not p.lower().endswith(".png"):
            p += ".png"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(r["image"])
        r = dict(r, text=r["text"] + " Guardada en %s." % p)
    return r


def _screenshot(a, ctx):
    _failsafe()
    q = str(a.get("window") or "").strip()
    rect, title, every, k = None, "", _screens(), whole(a.get("screen")) or 1
    if a.get("zoom"):
        rect = _zone(ctx, a["zoom"])
    elif q:
        hwnd, title = _win(q, ctx)
        rect = _window_rect(hwnd, title)
    elif k > 1:
        if k > len(every):
            raise ToolError("No hay pantalla %d: aquí %s." % (k, "solo hay una" if len(every) == 1 else "hay %d" % len(every)))
        rect = every[k - 1]
    if not osys.WIN:                                 # en Windows el brillo no sale en las capturas; aquí se aparta un instante
        _ui("hide")
        time.sleep(0.15)
    try:
        png, tw, th, W, H = capture(rect=rect, zoom=bool(a.get("zoom")))
    finally:
        if not osys.WIN:
            _ui("show")
    _ui("look")                                      # destello en los bordes: «acabo de mirar»
    ctx.scale, ctx.img_w = W / tw, tw
    ctx.origin = (rect[0], rect[1]) if rect else (0, 0)
    if a.get("zoom"):
        return {"text": "Zona ampliada (%dx%d). Las coordenadas de click/drag ahora son píxeles de esta imagen." % (tw, th), "image": png}
    if rect:
        return {"text": "Captura de %s (%dx%d). Las coordenadas de click/scroll son píxeles de esta imagen." % (
            "la ventana «%s»" % title if title else "la pantalla %d de %d" % (k, len(every)), tw, th), "image": png}
    cx, cy = _here()
    note = (" No pude saber dónde está la ventana «%s»: es la pantalla entera." % title) if q else ""
    if len(every) > 1:
        note += " Hay %d pantallas y esta es la principal: las otras, con screen=2…" % len(every)
    return {"text": "Captura %dx%d (pantalla real %dx%d). Ratón en (%d,%d).%s" % (tw, th, W, H, cx / ctx.scale, cy / ctx.scale, note), "image": png}


def _mouse(flags, data=0):
    user32.mouse_event(flags, 0, 0, data & 0xFFFFFFFF, 0)


def _set_cursor(x, y):
    if osys.WIN:
        user32.SetCursorPos(x, y)
    else:
        _px(PX.set_cursor, x, y)


# la interfaz se suscribe aquí para mostrar que el agente tiene el control (brillo en los bordes, su puntero, ondas)
UI_HOOK = None
CONTROL_RUN = None              # la tarea que usa ahora el ratón y el teclado (el aviso en pantalla la pausa o la detiene)
PAUSED = threading.Event()      # «Pausar» en el aviso: el agente espera antes de su siguiente acción con el ratón o el teclado
NOTICE_RECT = None              # dónde está el aviso (píxeles reales): el agente no debe hacer clic encima


def _ui(kind, x=-1, y=-1):
    h = UI_HOOK
    if h is not None:
        try:
            h(kind, x, y)
        except Exception:
            pass


def _here():
    try:
        return _cursor()
    except Exception:
        return -1, -1


def _glide(x, y):
    """Lleva el ratón hasta (x, y) con un movimiento suave (~¼ s) en vez de un salto: se ve qué va a tocar el agente."""
    r = NOTICE_RECT
    if r and r[0] - 24 <= x <= r[2] + 24 and r[1] - 24 <= y <= r[3] + 24:
        _ui("dodge", x, y)                           # el aviso estaba justo ahí: se aparta antes de que llegue el clic
        time.sleep(0.15)
    _ui("move", x, y)
    sx, sy = _here()
    d = ((x - sx) ** 2 + (y - sy) ** 2) ** 0.5 if sx >= 0 else 0
    n = 0 if d < 8 else int(min(18, max(6, d / 40)))
    for i in range(1, n + 1):
        e = 1 - (1 - i / float(n)) ** 3
        _set_cursor(round(sx + (x - sx) * e), round(sy + (y - sy) * e))
        time.sleep(0.014)
    _set_cursor(x, y)


def _mods(keys):
    """'shift', 'ctrl+shift'… -> lista de nombres de tecla."""
    return [k for k in str(keys or "").lower().replace(" ", "").split("+") if k]


def _hold(mods, down):
    if not mods:
        return
    if not osys.WIN:
        return _px(PX.hold, mods, down)
    codes = [VK[m] for m in mods if m in VK]
    for c in (codes if down else reversed(codes)):
        _key(c, not down)


_BTN = {"right": (0x8, 0x10), "middle": (0x20, 0x40)}


def _jayth_at(x, y):
    """Título de la ventana de Jayth que hay en ese punto de la pantalla, o None. (Las capas de Jayth sin título, como el
    brillo del control o su puntero, no cuentan: dejan pasar los clics.) Solo se sabe en Windows."""
    if not osys.WIN:
        return None
    try:
        h = user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
        root = user32.GetAncestor(h, 2) if h else 0          # GA_ROOT: la ventana principal de lo que hay ahí
        if root and _own_window(root):
            t = _wtitle(root)
            if t.strip() and t != "?" and t != "(sin título)":
                return t
    except Exception:
        pass
    return None


def _not_on_jayth(x, y, what):
    """Antes se podía pulsar sobre Jayth con coordenadas (por nombre de ventana ya no): ahora tampoco."""
    t = _jayth_at(x, y)
    if t:
        raise ToolError("En (%s) está la ventana de Jayth («%s»): el agente no %s sobre su propia ventana. Si querías otra "
                        "ventana, tráela al frente con focus_window o window_action y vuelve a mirar con screenshot." % (
                            "%d,%d" % (x, y), t, what))


def _press_at(x, y, button="left", double=False, keys=None):
    """Lleva el ratón hasta (x, y) píxeles reales y hace clic (con teclas pulsadas si se piden)."""
    _glide(x, y)
    _ui("click", x, y)
    time.sleep(0.08)
    button = str(button or "left").lower()
    mods = _mods(keys)
    _hold(mods, True)
    try:
        if osys.WIN:
            d, u = _BTN.get(button, (0x2, 0x4))
            for _ in range(2 if double else 1):
                _mouse(d)
                _mouse(u)
                time.sleep(0.06)
        else:
            _px(PX.click, button, bool(double))
    finally:
        _hold(mods, False)
    time.sleep(0.4)


@tool("click", "control", "Hace clic en (x,y) de la última captura.",
      {"x": I("X en la captura"), "y": I("Y en la captura"), "button": S("left (por defecto), right o middle"), "double": B("Doble clic"),
       "keys": S("Teclas pulsadas durante el clic: shift, ctrl, alt…")}, ["x", "y"])
def click(a, ctx):
    _failsafe()
    x, y = _real(ctx, a["x"], a["y"])
    _not_on_jayth(x, y, "pulsa")
    _press_at(x, y, a.get("button"), a.get("double"), a.get("keys"))
    return "Clic %s%s en (%s,%s)" % (a.get("button") or "left", (" con " + a["keys"]) if a.get("keys") else "", a["x"], a["y"])


@tool("drag", "control", "Arrastra con el ratón de (x1,y1) a (x2,y2) de la última captura.",
      {"x1": I("X inicial"), "y1": I("Y inicial"), "x2": I("X final"), "y2": I("Y final"), "button": S("left (por defecto) o right")},
      ["x1", "y1", "x2", "y2"])
def drag(a, ctx):
    _failsafe()
    x1, y1 = _real(ctx, a["x1"], a["y1"])
    x2, y2 = _real(ctx, a["x2"], a["y2"])
    _not_on_jayth(x1, y1, "arrastra")
    _not_on_jayth(x2, y2, "suelta nada")
    button = str(a.get("button") or "left").lower()
    _glide(x1, y1)
    _ui("click", x1, y1)
    time.sleep(0.08)
    d, u = _BTN.get(button, (0x2, 0x4))
    _mouse(d) if osys.WIN else _px(PX.mouse_button, button, True)
    try:
        time.sleep(0.12)
        _glide(x2, y2)                               # en pasos: los programas ven el arrastre
        time.sleep(0.12)
    finally:
        _mouse(u) if osys.WIN else _px(PX.mouse_button, button, False)
    _ui("click", x2, y2)
    time.sleep(0.35)
    return "Arrastrado de (%s,%s) a (%s,%s)" % (a["x1"], a["y1"], a["x2"], a["y2"])


@tool("move_mouse", "control", "Mueve el ratón a (x,y) de la última captura.", {"x": I("X"), "y": I("Y")}, ["x", "y"])
def move_mouse(a, ctx):
    _failsafe()
    x, y = _real(ctx, a["x"], a["y"])
    _glide(x, y)
    return "Ratón en (%s,%s)" % (a["x"], a["y"])


@tool("scroll", "control", "Gira la rueda del ratón (positivo = arriba, negativo = abajo).",
      {"amount": I("Pasos de rueda, p. ej. -5"), "x": I("X donde girarla"), "y": I("Y donde girarla")}, ["amount"])
def scroll(a, ctx):
    n = whole(a.get("amount"))
    if not n:
        raise ToolError("amount debe ser un número: positivo hacia arriba, negativo hacia abajo.")
    _failsafe()
    if a.get("x") is not None and a.get("y") is not None:
        x, y = _real(ctx, a["x"], a["y"])
        _not_on_jayth(x, y, "desplaza la rueda")
        _glide(x, y)
    else:
        hx, hy = _here()
        if hx >= 0:
            _not_on_jayth(hx, hy, "desplaza la rueda")
    _ui("scroll", *_here())
    if osys.WIN:
        _mouse(0x800, n * 120)
    else:
        _px(PX.wheel, n)
    time.sleep(0.3)
    return "Scroll %d" % n


def _send_unicode(unit, up):
    inp = _INPUT(type=1)
    inp.ki = _KI(0, unit, 0x4 | (0x2 if up else 0), 0, 0)
    return user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


def _wtitle(hwnd):
    try:
        n = user32.GetWindowTextLengthW(hwnd)
        b = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, b, n + 1)
        return b.value or "(sin título)"
    except Exception:
        return "?"


def _focused_value():
    """El texto del campo que tiene el foco (accesibilidad del sistema), o None si no se puede saber (no es un campo,
    es una contraseña, el programa no lo expone…)."""
    if not osys.WIN:
        return None
    try:
        return json.loads(UIA.ask("valor", 10))
    except Exception:
        return None


@tool("type_text", "control", "Escribe texto con el teclado en la ventana que tenga el foco y comprueba que llegó.",
      {"text": S("Texto a escribir"), "paste": B("Pegarlo por el portapapeles: mejor si es largo")}, ["text"])
def type_text(a, ctx):
    _failsafe()
    _ui("key", *_here())
    txt = str(a["text"])
    if a.get("paste") in (True, "true", 1, "1"):
        try:
            before = clipboard_get()
        except Exception:
            before = None
        clipboard_set(txt)
        press_keys({"keys": "cmd+v" if osys.MAC else "ctrl+v"}, ctx)
        time.sleep(0.4)
        if before is not None:
            try:
                clipboard_set(before)               # el portapapeles del usuario queda como estaba
            except Exception:
                pass
        return "Pegado %d caracteres con el portapapeles%s" % (len(txt), _typed_check(txt))
    if not osys.WIN:
        _px(PX.type_text, txt, ctx.stop)
        time.sleep(0.2)
        return "Escrito %d caracteres" % len(txt)
    fg = user32.GetForegroundWindow()
    title0 = _wtitle(fg)
    done, lost, refused, prev = 0, None, False, ""
    for ch in txt:
        if ctx.stop.is_set():
            break
        now = user32.GetForegroundWindow()
        if now != fg:
            if prev == "\n":                       # un Intro puede abrir otra ventana a propósito: se sigue en ella
                fg = now
            else:
                lost = now
                break
        if ch == "\n":
            _key(0x0D, False), _key(0x0D, True)
        elif ch == "\t":
            _key(0x09, False), _key(0x09, True)
        elif ch != "\r":
            data = ch.encode("utf-16-le")
            for i in range(0, len(data), 2):
                unit = struct.unpack("<H", data[i:i + 2])[0]
                if not (_send_unicode(unit, False) and _send_unicode(unit, True)):
                    refused = True
            if refused:                             # Windows no lo aceptó (p. ej. la ventana es de un administrador)
                break
        done += 1
        prev = ch
        time.sleep(0.01)
    time.sleep(0.2)
    if lost is not None:
        return ("Escritos solo %d de %d caracteres: el foco pasó de «%s» a «%s» a mitad (paré para no escribir en otra ventana). "
                "Vuelve a poner el foco en el campo (click o focus_window) y escribe lo que falta: «%s»."
                % (done, len(txt), title0, _wtitle(lost), txt[done:][:200]))
    if refused:
        return ("Escritos %d de %d caracteres: Windows no aceptó el resto (pasa si la ventana es de un programa abierto como "
                "administrador o hay una pantalla de seguridad)." % (done, len(txt)))
    if done < len(txt):
        return "Detenido: escritos %d de %d caracteres." % (done, len(txt))
    return "Escrito %d caracteres en «%s»%s" % (len(txt), title0, _typed_check(txt))


def _typed_check(txt):
    """Tras escribir: si el campo con el foco se puede leer y no contiene lo escrito, se dice (letras perdidas, el foco en
    otro sitio…). Solo para textos de una línea de 3 caracteres o más (lo demás no se puede comparar bien)."""
    t = txt.strip()
    if len(t) < 3 or "\n" in t or len(t) > 2000:
        return ""
    v = _focused_value()
    if v is None:
        return ""
    if t in v:
        return " (comprobado: el campo lo contiene)"
    return (". Atención: el campo con el foco contiene «%s», que no incluye todo lo escrito (pudieron perderse letras o el "
            "foco estaba en otro campo). Compruébalo antes de seguir." % (v[:200] + ("…" if len(v) > 200 else "")))


VK = {"ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B, "windows": 0x5B, "super": 0x5B, "enter": 0x0D, "return": 0x0D,
      "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "space": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E, "insert": 0x2D, "home": 0x24,
      "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "capslock": 0x14, "printscreen": 0x2C}
EXT = {0x2D, 0x2E, 0x24, 0x23, 0x21, 0x22, 0x26, 0x28, 0x25, 0x27, 0x5B}
for _i in range(1, 13):
    VK["f%d" % _i] = 0x70 + _i - 1


VK.update({"arrowup": 0x26, "arrowdown": 0x28, "arrowleft": 0x25, "arrowright": 0x27, "pgup": 0x21, "pgdn": 0x22, "ins": 0x2D, "cmd": 0x5B, "meta": 0x5B,
           "intro": 0x0D, "prtsc": 0x2C, "plus": 0xBB, "minus": 0xBD, "menu": 0x5D})


def _key(vk, up):
    fl = (0x2 if up else 0) | (0x1 if vk in EXT else 0)
    user32.keybd_event(vk, user32.MapVirtualKeyW(vk, 0), fl, 0)


def _combo(s):
    """«ctrl+shift+s» -> ["ctrl", "shift", "s"] («ctrl++» es Ctrl y la tecla +)."""
    s = str(s).strip().lower().replace(" ", "")
    parts = s.split("+")
    if s.endswith("+"):
        parts = s[:-1].rstrip("+").split("+") + ["+"] if len(s) > 1 else ["+"]
    return [p for p in parts if p]


@tool("press_keys", "control", "Pulsa una tecla o combinación, o varias seguidas separadas por comas: «enter», «ctrl+shift+s», «ctrl+a, delete»%s." %
      (" («cmd» es la tecla Comando)" if osys.MAC else ", «win»"), {"keys": S("Teclas unidas con +; pulsaciones seguidas, separadas por comas"),
                                                                  "repeat": I("Cuántas veces (por defecto 1)")}, ["keys"])
def press_keys(a, ctx):
    _failsafe()
    _ui("key", *_here())
    text = str(a["keys"]).strip()
    steps = [_combo(p) for p in (text.split(",") if text.strip(", ") else [text]) if p.strip()]
    if not steps:
        raise ToolError("Falta la tecla, p. ej. «enter» o «ctrl+s».")
    codes = []
    if osys.WIN:                                     # todas, antes de pulsar la primera: o se pulsan bien o ninguna
        for parts in steps:
            row = []
            for part in parts:
                if part in VK:
                    row.append(VK[part])
                    continue
                k = user32.VkKeyScanW(ord(part)) if len(part) == 1 else -1
                if k == -1 or k & 0xFFFF == 0xFFFF:
                    raise ToolError("Tecla desconocida: «%s». Vale una letra o un número, y: %s. Para escribir texto usa type_text." % (
                        part, ", ".join(n for n in VK if n not in ("control", "windows", "super", "return", "escape", "del"))))
                row += [0x10] if k & 0x100 and 0x10 not in row else []          # «?» necesita Mayús
                row.append(k & 0xFF)
            codes.append(row)
    n = min(100, max(1, whole(a.get("repeat")) or 1))
    for _ in range(n):
        for i, parts in enumerate(steps):
            if ctx.stop.is_set():
                break
            if not osys.WIN:
                _px(PX.press_combo, parts)
            else:
                for c in codes[i]:
                    _key(c, False)
                for c in reversed(codes[i]):
                    _key(c, True)
            time.sleep(0.05)
    time.sleep(0.25)
    return "Teclas: " + text + (" (%d veces)" % n if n > 1 else "")


def _windows():
    if not osys.WIN:
        return _px(PX.windows)
    res = []
    cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, lp):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, b, n + 1)
                res.append((hwnd, b.value))
        return True
    user32.EnumWindows(cb_t(cb), 0)
    return res


@tool("list_windows", "control", "Lista los títulos de las ventanas abiertas.", {})
def list_windows(a, ctx):
    # las de Jayth se marcan: están en la lista, pero las herramientas de ventanas no actúan sobre ellas
    front = user32.GetForegroundWindow() if osys.WIN else None
    rows = []
    for h, t in _windows():
        marks = ["al frente"] if front and h == front else ["minimizada"] if osys.WIN and user32.IsIconic(h) else []
        marks += ["Jayth: esta ventana no se maneja a sí misma"] if _own_window(h) else []
        rows.append(t + (" (%s)" % ", ".join(marks) if marks else ""))
    return "\n".join(rows) or "Sin ventanas."


@tool("focus_window", "control", "Trae al frente la primera ventana cuyo título contenga el texto dado.", {"title": S("Parte del título")}, ["title"])
def focus_window(a, ctx):
    # la misma búsqueda que las demás herramientas de ventanas: la mejor coincidencia y nunca una ventana de Jayth
    hwnd, t = _win(str(a["title"]), ctx, wait=2)
    _ui("focus")
    if not osys.WIN:
        _px(PX.focus, hwnd, t)
        time.sleep(0.4)
        return "Foco en: " + t + unsaved_note(t)
    if not _to_front(hwnd):
        raise ToolError("Windows no dejó traer «%s» al frente: ahora está delante «%s». Prueba con click_element (con window) o pide al usuario que la "
                        "ponga él delante." % (t, _wtitle(user32.GetForegroundWindow())))
    return "Foco en: " + t + unsaved_note(t)


# ---------------------------------------------------------------- interfaz de los programas (accesibilidad)
UI_ROLE = {"Button": "botón", "SplitButton": "botón", "Edit": "campo de texto", "Document": "documento", "Text": "texto",
           "CheckBox": "casilla", "RadioButton": "opción", "ComboBox": "lista desplegable", "ListItem": "elemento de lista",
           "MenuItem": "menú", "Hyperlink": "enlace", "TabItem": "pestaña", "TreeItem": "elemento del árbol", "Slider": "deslizador",
           "Spinner": "número", "DataItem": "celda"}
# Windows: UI Automation desde PowerShell (viene con el sistema; nada que instalar). Un solo proceso atiende todas las
# consultas: arrancarlo y cargar las bibliotecas cuesta varios segundos, y antes se pagaban en cada lectura y en cada clic.
_UIA_PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class JDpi { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }'
[void][JDpi]::SetProcessDPIAware()
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$A = [System.Windows.Automation.AutomationElement]
$CT = [System.Windows.Automation.ControlType]
$VP = [System.Windows.Automation.ValuePattern]
$TP = [System.Windows.Automation.TogglePattern]
$types = @(%s) | ForEach-Object { New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty, $CT::$_) }
$cond = New-Object System.Windows.Automation.AndCondition(
  (New-Object System.Windows.Automation.PropertyCondition($A::IsOffscreenProperty, $false)),
  (New-Object System.Windows.Automation.OrCondition([System.Windows.Automation.Condition[]]$types)))
$cr = New-Object System.Windows.Automation.CacheRequest
foreach ($p in $A::ControlTypeProperty, $A::NameProperty, $A::BoundingRectangleProperty, $A::IsEnabledProperty, $VP::ValueProperty, $TP::ToggleStateProperty) { $cr.Add($p) }
$cr.Add($VP::Pattern); $cr.Add($TP::Pattern)
function Leer($hwnd, $limit) {
  $root = $A::FromHandle([IntPtr]::new($hwnd))
  $on = $cr.Activate()                                   # todas las propiedades en una sola consulta
  try { $all = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond) } finally { $on.Dispose() }
  $out = New-Object System.Collections.ArrayList
  foreach ($e in $all) {
    if ($out.Count -ge $limit) { break }
    try {
      $c = $e.Cached
      $r = $c.BoundingRectangle
      if ($r.IsEmpty -or $r.Width -lt 2 -or $r.Height -lt 2) { continue }
      $o = $null; $v = ''; $k = ''
      if ($e.TryGetCachedPattern($VP::Pattern, [ref]$o)) { $v = $o.Cached.Value }
      if ($e.TryGetCachedPattern($TP::Pattern, [ref]$o)) { $k = [int]$o.Cached.ToggleState }
      [void]$out.Add([ordered]@{t = $c.ControlType.ProgrammaticName.Substring(12); n = $c.Name; v = "$v"; k = "$k"; x = [int]$r.X; y = [int]$r.Y;
                                w = [int]$r.Width; h = [int]$r.Height; e = $c.IsEnabled})
    } catch {}
  }
  ConvertTo-Json -InputObject @($out) -Compress -Depth 3
}
function Valor {
  $e = $A::FocusedElement
  if ($e.Current.IsPassword) { return 'null' }
  try { ConvertTo-Json -Compress -InputObject ([string]$e.GetCurrentPattern($VP::Pattern).Current.Value) } catch { 'null' }
}
while ($true) {
  $q = [Console]::In.ReadLine()
  if ($q -eq $null) { break }
  try { $p = $q.Split(' '); $r = if ($p[0] -eq 'leer') { Leer ([long]$p[1]) ([int]$p[2]) } else { Valor } }
  catch { $r = '!' + ($_.Exception.GetBaseException().Message -replace '\s+', ' ') }
  [Console]::Out.WriteLine($r); [Console]::Out.Flush()
}
"""


class _Uia:
    """El proceso que consulta la accesibilidad de Windows. Se cierra solo si pasa un rato sin usarse, y con Jayth."""
    IDLE = 300

    def __init__(self):
        self.lock, self.p, self.lines, self.last = threading.Lock(), None, None, 0.0

    def _start(self):
        import queue
        self.p = p = subprocess.Popen(osys.shell_argv(_UIA_PS % ",".join("'%s'" % t for t in UI_ROLE)), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, **osys.popen_kwargs())
        self.lines = lines = queue.Queue()

        def reader():
            with p.stdout:
                for b in iter(p.stdout.readline, b""):
                    lines.put(b.decode("utf-8", "replace").strip())
            lines.put(None)

        def watch():
            while p.poll() is None:
                time.sleep(20)
                with self.lock:
                    if time.time() - self.last > self.IDLE:
                        self._stop(p)
        threading.Thread(target=reader, daemon=True).start()
        threading.Thread(target=watch, daemon=True).start()

    def warm(self):
        """Lo arranca sin esperar: si el agente está con las ventanas, lo siguiente suele ser leer una."""
        with self.lock:
            if osys.WIN and self.p is None:
                self._start()
                self.last = time.time()

    def _stop(self, p):
        try:
            p.stdin.close()
            p.kill()
            p.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            pass
        if self.p is p:
            self.p = None

    def ask(self, question, timeout):
        """La respuesta a una consulta; TimeoutError si no llega a tiempo, RuntimeError si no se pudo."""
        import queue
        with self.lock:
            if self.p is None or self.p.poll() is not None:
                self._start()
                timeout += 20                        # la primera vez carga las bibliotecas
            p, self.last = self.p, time.time()
            try:
                p.stdin.write((question + "\n").encode("ascii"))
                p.stdin.flush()
                r = self.lines.get(timeout=timeout)
            except queue.Empty:
                self._stop(p)                        # si contestara tarde, su respuesta se tomaría por la de la siguiente
                raise TimeoutError
            except OSError as e:
                self._stop(p)
                raise RuntimeError(str(e))
            self.last = time.time()
        if r is None or r.startswith("!"):
            raise RuntimeError((r or "!PowerShell no respondió")[1:])
        return r


UIA = _Uia()


def _ui_compact(items):
    """Sin lo que se repite: el texto suelto que ya es el nombre del botón, el enlace o la fila donde está (y los textos vacíos)."""
    out = []
    for it in items:
        if it.get("t") == "Text":
            name = " ".join(str(it.get("n") or "").split())
            x, y = it["x"] + it["w"] / 2, it["y"] + it["h"] / 2
            if not name or any(o.get("t") != "Text" and name in " ".join(str(o.get("n") or "").split())
                               and o["x"] <= x <= o["x"] + o["w"] and o["y"] <= y <= o["y"] + o["h"] for o in out[-12:]):
                continue
        out.append(it)
    return out


def _ui_read(hwnd, title, limit=800):
    if not osys.WIN:                                 # (aquí cada elemento es una consulta aparte: con más, tardaría demasiado)
        return _ui_compact(_px(PX.ui_elements, hwnd, title, min(limit, 300)))
    try:
        return _ui_compact(json.loads(UIA.ask("leer %d %d" % (int(hwnd), int(limit)), 40)))
    except TimeoutError:
        raise ToolError("La ventana tarda demasiado en describir su interfaz. Si ves imágenes, usa screenshot y click con coordenadas; si no, el teclado (press_keys, type_text).")
    except (RuntimeError, ValueError) as e:
        raise ToolError("No pude leer la interfaz de «%s»: %s" % (title, str(e)[:300]))


def _unminimize(hwnd):
    """Si la ventana está minimizada la restaura sin activarla (Windows). Devuelve True si lo hizo."""
    if not osys.WIN:
        return False
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 4)               # SW_SHOWNOACTIVATE: vuelve a su sitio sin robar el foco
            time.sleep(0.6)
            return True
    except Exception:
        pass
    return False


def _elevated(hwnd):
    """¿La ventana es de un programa abierto como administrador? (Windows no deja a un programa normal leerlo ni manejarlo.)"""
    if not osys.WIN:
        return False
    try:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = wintypes.HANDLE
        h = k.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return True
        try:
            tok = wintypes.HANDLE()
            if not ctypes.windll.advapi32.OpenProcessToken(wintypes.HANDLE(h), 0x0008, ctypes.byref(tok)):
                return True                           # ni siquiera deja consultar: es de más privilegio
            try:
                val, got = wintypes.DWORD(), wintypes.DWORD()
                ok = ctypes.windll.advapi32.GetTokenInformation(tok, 20, ctypes.byref(val), ctypes.sizeof(val), ctypes.byref(got))   # TokenElevation
                return bool(ok and val.value)
            finally:
                k.CloseHandle(tok)
        finally:
            k.CloseHandle(wintypes.HANDLE(h))
    except Exception:
        return False


def _ui_empty_reason(hwnd, title):
    """Por qué una ventana no dio ningún elemento, dicho con la causa real y lo que se puede hacer."""
    if osys.WIN and _elevated(hwnd) and not _elevated_self():
        return ("«%s» es de un programa abierto como administrador: Windows no deja que Jayth lea su interfaz ni la maneje (ni con "
                "clics ni con el teclado). Pide al usuario que lo haga él, o usa una orden de la terminal que consiga lo mismo." % title)
    try:
        if osys.WIN and user32.IsIconic(hwnd):
            return ("«%s» está minimizada y no se pudo restaurar, así que no expone nada. Restáurala con window_action "
                    "(action=restore) y vuelve a leerla." % title)
    except Exception:
        pass
    return ("«%s» no expone ningún elemento a la accesibilidad del sistema (pasa con juegos y con algunos programas que dibujan su "
            "propia interfaz). Si ves imágenes, usa screenshot y click con coordenadas; si no, el teclado: press_keys y type_text." % title)


def _elevated_self():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _ui_line(k, it):
    name = " ".join(str(it.get("n") or "").split())[:80]
    val = " ".join(str(it.get("v") or "").split())[:80]
    return "%s%s%s%s%s" % (("[%d] " % k) if k else "", UI_ROLE.get(it.get("t"), it.get("t")), (" «%s»" % name) if name else "",
                              (" = «%s»" % val) if val and val != name else "",
                              (" (marcada)" if str(it.get("k")) == "1" and it.get("t") in ("CheckBox", "RadioButton", "Button") else "") +
                              ("" if it.get("e", True) else " (desactivado)"))


def _ui_text(title, items, ctx=None):
    lines = ["Ventana «%s»: %d elementos (número · tipo · nombre%s):" % (title, len(items), " · valor" if any(i.get("v") for i in items) else "")]
    left = room(ctx, 500)
    for k, it in enumerate(items, 1):
        s = _ui_line(k, it)
        left -= len(s) + 1
        if left < 0:
            lines.append("… y %d más: con filter ves solo los que contengan un texto o sean de un tipo (botón, campo…)." % (len(items) - k + 1))
            break
        lines.append(s)
    if not items:
        lines.append("(no expone elementos: si ves imágenes, usa screenshot y click con coordenadas; si no, el teclado: press_keys y type_text)")
    return "\n".join(lines)


@tool("ui_elements", "control", "Lista numerados los botones, menús, campos y textos a la vista en la ventana de un programa. Es la forma más fiable de "
      "usarlo (después, click_element con el número) y sirve sin ver imágenes.",
      {"window": S("Parte del título de la ventana"), "filter": S("Solo los que contengan este texto o sean de este tipo (botón, campo…)")}, ["window"])
def ui_elements(a, ctx):
    hwnd, title = _win(str(a["window"]), ctx)
    restored = _unminimize(hwnd)                     # minimizada no expone nada: se restaura (sin quitar el foco a lo que haya delante)
    every = _ui_read(hwnd, title)
    if not every and restored:                       # recién restaurada: a veces aún no ha dibujado su contenido
        time.sleep(0.8)
        every = _ui_read(hwnd, title)
    f = str(a.get("filter") or "").strip().lower()
    items = _ui_filter(every, f)
    if not every:
        raise ToolError(_ui_empty_reason(hwnd, title))
    if f and every and not items:                    # no es un fallo: la ventana tiene elementos, pero ninguno encaja
        return ("Ventana «%s»: 0 de %d elementos encajan con «%s». Lista sin filtro o filtra por parte de su nombre "
                "(«Guardar») o por tipo (botón, texto, menú…)." % (title, len(every), a["filter"])) + unsaved_note(title)
    ctx.ui = {"window": title, "hwnd": hwnd, "items": items, "all": every, "filter": f}
    _ui("look")
    return _ui_text(title, items, ctx) + unsaved_note(title)


def unsaved_note(title):
    """Windows marca con «*» el título de un documento con cambios sin guardar. Si el agente no lo ha tocado aún, esos
    cambios son del usuario (el Bloc de notas reabre las pestañas de la última vez): ni escribir ni guardar ahí."""
    if not str(title or "").lstrip().startswith("*"):
        return ""
    return ("\nOjo: «%s» tiene cambios sin guardar (el «*» del título). Si no los hiciste tú, son del usuario: no escribas, "
            "guardes ni cierres sin guardar ese documento sin que te lo pida. Para un texto nuevo, abre un documento nuevo "
            "(p. ej. ctrl+n) o crea el archivo con write_file." % title.strip())


@tool("click_element", "control", "Pulsa un elemento de un programa por su número de ui_elements o por su nombre, sin adivinar coordenadas, y dice qué cambió.",
      {"index": I("Número en la última lista de ui_elements"), "name": S("O su nombre, p. ej. «Guardar»"),
       "window": S("Ventana, si no la has listado antes"), "button": S("left (por defecto), right o middle"),
       "double": B("Doble clic"), "keys": S("Teclas pulsadas durante el clic")})
def click_element(a, ctx):
    _failsafe()
    ui = getattr(ctx, "ui", None)
    if a.get("window") and (not ui or str(a["window"]).lower() not in ui["window"].lower()):
        hwnd, title = _win(str(a["window"]), ctx)
        ui = ctx.ui = {"window": title, "hwnd": hwnd, "items": _ui_read(hwnd, title)}
    if not ui:
        raise ToolError("Primero lista los elementos de la ventana con ui_elements (o indica window).")
    it = None
    if a.get("index") not in (None, ""):
        k = whole(a["index"]) or 0
        if not 1 <= k <= len(ui["items"]):
            raise ToolError("No hay elemento %s: la lista tiene %d." % (a["index"], len(ui["items"])))
        it = ui["items"][k - 1]
    elif a.get("name"):
        q = " ".join(str(a["name"]).split()).lower()
        cand = [i for i in ui["items"] if " ".join(str(i.get("n") or "").split()).lower() == q] or \
               [i for i in ui["items"] if q in str(i.get("n") or "").lower()]
        if not cand:
            import difflib
            names = list(dict.fromkeys(" ".join(str(i.get("n") or "").split())[:60] for i in ui["items"] if i.get("n")))
            low = difflib.get_close_matches(q, [n.lower() for n in names], 5, 0.5)
            near = [n for n in names if n.lower() in low]
            raise ToolError("No encuentro «%s» en la ventana «%s».%s Vuelve a listar con ui_elements." % (
                a["name"], ui["window"], " Lo más parecido: %s." % ", ".join("«%s»" % n for n in near) if near else ""))
        it = cand[0]
    else:
        raise ToolError("Indica index (número de ui_elements) o name.")
    if not it.get("e", True):
        raise ToolError("Ese elemento está desactivado ahora mismo.")
    _window_rect(ui["hwnd"], ui["window"])           # al frente (el clic tiene que caer en esa ventana)
    x, y = int(it["x"] + it["w"] / 2), int(it["y"] + it["h"] / 2)
    _press_at(x, y, a.get("button"), a.get("double"), a.get("keys"))
    name = " ".join(str(it.get("n") or "").split())[:60]
    return "Clic en %s%s" % (UI_ROLE.get(it.get("t"), it.get("t")), (" «%s»" % name) if name else "") + _after_click(ui, ctx)


def _ui_filter(items, f):
    """Los elementos cuyo nombre, valor o tipo («button», «botón», «texto»…) contienen f."""
    if not f:
        return items
    return [i for i in items if f in str(i.get("n") or "").lower() or f in str(i.get("v") or "").lower()
            or f in str(i.get("t") or "").lower() or f in UI_ROLE.get(i.get("t"), "").lower()]


def _after_click(ui, ctx):
    """Qué cambió en la ventana con el clic (la pantalla de la calculadora, un campo, un aviso…): sin ver la pantalla es
    la única forma de saber si funcionó. Si la ventana cambió de forma, da la lista nueva: los números viejos ya no valen."""
    try:
        time.sleep(0.25)
        full = _ui_read(ui["hwnd"], ui["window"])
    except Exception:
        return ""
    new, old = _ui_filter(full, ui.get("filter") or ""), ui["items"]
    old_all = ui.get("all") or old
    if not full:
        ctx.ui = None
        return "\nLa ventana «%s» ya no muestra elementos (¿se cerró o cambió?)." % ui["window"]
    if len(new) != len(old) or any(p.get("t") != q.get("t") for p, q in zip(old, new)):
        # cambió de forma: con pocos cambios, solo cuáles (la lista entera son cientos de palabras que el modelo local
        # tarda en leer; con gpt-oss en CPU, tras ella respondía vacío); con muchos, la lista nueva
        import difflib
        shape = lambda lst: [(i.get("t"), " ".join(str(i.get("n") or "").split())) for i in lst]
        ops = [o for o in difflib.SequenceMatcher(None, shape(old), shape(new), autojunk=False).get_opcodes() if o[0] != "equal"]
        added = [new[j] for tag, i1, i2, j1, j2 in ops for j in range(j1, j2)]
        gone = [old[i] for tag, i1, i2, j1, j2 in ops for i in range(i1, i2)]
        ctx.ui = dict(ui, items=new, all=full)
        if len(added) + len(gone) > 8:
            return "\nLa ventana cambió; usa esta lista nueva:\n" + _ui_text(ui["window"], new, ctx)
        num = {id(q): k for k, q in enumerate(new, 1)}
        parts = (["aparecieron: " + "; ".join(_ui_line(num[id(q)], q) for q in added)] if added else []) + \
                (["desaparecieron: " + "; ".join(_ui_line(None, p) for p in gone)] if gone else [])
        return ("\nLa ventana cambió (%s). Ahora tiene %d elementos y los números de los que van detrás se han movido: "
                "pulsa por nombre o vuelve a listar con ui_elements." % (" · ".join(parts), len(new)))
    key = lambda i: (" ".join(str(i.get("n") or "").split()), " ".join(str(i.get("v") or "").split()), i.get("e", True))
    num = {id(q): k for k, q in enumerate(new, 1)}
    # se compara la ventana entera: con la lista filtrada («Button») la pantalla de la calculadora quedaría fuera, y lo
    # que aparece o desaparece fuera de la lista también cuenta («La expresión es 47 ×»)
    import difflib
    sig = lambda i: (i.get("t"), " ".join(str(i.get("n") or "").split()))
    changed = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [sig(i) for i in old_all], [sig(i) for i in full], autojunk=False).get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            changed += [_ui_line(num.get(id(q)), q) for p, q in zip(old_all[i1:i2], full[j1:j2]) if key(p) != key(q)]
        else:
            changed += ["apareció " + _ui_line(num.get(id(q)), q) for q in full[j1:j2]]
            changed += ["desapareció " + _ui_line(None, p) for p in old_all[i1:i2]]
    ui["items"], ui["all"] = new, full               # mismos números, con los textos al día
    if not changed:
        return "\n(No cambió ningún texto de la ventana.)"
    return "\nAhora en la ventana: " + "; ".join(changed[:5]) + (" (y %d cambios más)" % (len(changed) - 5) if len(changed) > 5 else "")


# ---------------------------------------------------------------- ventanas y portapapeles
@tool("window_action", "control", "Maneja una ventana: la maximiza, minimiza, restaura, cierra (el programa puede preguntar si guardar), mueve o cambia de "
      "tamaño (en píxeles reales de la pantalla).",
      {"window": S("Parte del título de la ventana"), "action": S("maximize, minimize, restore, close, move o resize"),
       "x": I("X (move)"), "y": I("Y (move)"), "width": I("Ancho (resize)"), "height": I("Alto (resize)")}, ["window", "action"])
def window_action(a, ctx):
    act = str(a["action"]).lower().strip()
    if act not in ("maximize", "minimize", "restore", "close", "move", "resize"):
        raise ToolError("action debe ser maximize, minimize, restore, close, move o resize.")
    hwnd, title = _win(str(a["window"]), ctx, wait=2)
    _ui("focus")
    g = lambda k: whole(a.get(k))
    if not osys.WIN:
        _px(PX.window_action, hwnd, title, act, g("x"), g("y"), g("width"), g("height"))
    elif act in ("maximize", "minimize", "restore"):
        user32.ShowWindow(hwnd, {"maximize": 3, "minimize": 6, "restore": 9}[act])
    elif act == "close":
        user32.PostMessageW(hwnd, 0x0010, 0, 0)      # WM_CLOSE: como pulsar la X
    else:
        _dpi()
        if user32.IsZoomed(hwnd):
            user32.ShowWindow(hwnd, 9)
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        x, y = g("x"), g("y")
        w, h = g("width"), g("height")
        user32.SetWindowPos(hwnd, 0, r.left if x is None else x, r.top if y is None else y,
                            (r.right - r.left) if w is None else max(80, w), (r.bottom - r.top) if h is None else max(60, h), 0x0004 | 0x0010)
    time.sleep(0.4)
    return {"maximize": "Maximizada", "minimize": "Minimizada", "restore": "Restaurada", "close": "Pedí cerrar", "move": "Movida",
            "resize": "Cambiada de tamaño"}[act] + " la ventana «%s»" % title


def _clip_dll():
    u = ctypes.WinDLL("user32", use_last_error=True)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    V = ctypes.c_void_p
    u.OpenClipboard.argtypes, u.GetClipboardData.restype, u.GetClipboardData.argtypes = [V], V, [ctypes.c_uint]
    u.SetClipboardData.restype, u.SetClipboardData.argtypes = V, [ctypes.c_uint, V]
    k.GlobalAlloc.restype, k.GlobalAlloc.argtypes = V, [ctypes.c_uint, ctypes.c_size_t]
    k.GlobalLock.restype, k.GlobalLock.argtypes, k.GlobalUnlock.argtypes = V, [V], [V]
    return u, k


def _clip_open(u):
    for _ in range(20):                               # otro programa puede tenerlo abierto un instante
        if u.OpenClipboard(None):
            return
        time.sleep(0.05)
    raise ToolError("El portapapeles está ocupado por otro programa.")


def clipboard_get():
    if not osys.WIN:
        return _px(PX.clipboard_get)
    u, k = _clip_dll()
    _clip_open(u)
    try:
        if not u.IsClipboardFormatAvailable(13):      # CF_UNICODETEXT
            return ""
        h = u.GetClipboardData(13)
        p = k.GlobalLock(h)
        try:
            return ctypes.wstring_at(p) if p else ""
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def clipboard_set(text):
    if not osys.WIN:
        return _px(PX.clipboard_set, text)
    u, k = _clip_dll()
    data = text.encode("utf-16-le") + b"\0\0"
    h = k.GlobalAlloc(0x0002, len(data))             # GMEM_MOVEABLE
    p = k.GlobalLock(h)
    ctypes.memmove(p, data, len(data))
    k.GlobalUnlock(h)
    _clip_open(u)
    try:
        u.EmptyClipboard()
        if not u.SetClipboardData(13, h):
            raise ToolError("No pude escribir en el portapapeles.")
    finally:
        u.CloseClipboard()


@tool("clipboard", "control", "Lee el texto del portapapeles o escribe en él (para pasar datos entre programas: copia aquí y pega allí con ctrl+v).",
      {"action": S("read o write"), "text": S("Texto a copiar (write)")}, ["action"])
def clipboard(a, ctx):
    act = str(a["action"]).lower().strip()
    if act in ("write", "set", "copy"):
        txt = str(a.get("text") or "")
        clipboard_set(txt)
        return "Copiado al portapapeles (%d caracteres)." % len(txt)
    txt = clipboard_get()
    if len(txt) > room(ctx):
        full = spill(txt, "portapapeles")
        return clip(txt, room(ctx, 200), "entero en %s: léelo por partes con read_file" % full if full else "")
    return txt or "El portapapeles no tiene texto."


# ---------------------------------------------------------------- navegador integrado de Jayth
BROWSER = None      # puente con el panel del navegador (lo pone la ventana; sin ventana, no hay navegador)
CANVAS = None       # puente con el lienzo: lo muestra y devuelve una captura (lo pone la ventana)


def _web(op, ctx, timeout=45, **args):
    b = BROWSER
    if b is None:
        raise ToolError("El navegador integrado no está disponible aquí. Usa web_fetch para leer páginas.")
    args["room"] = room(ctx)
    try:
        return b.call(op, args, ctx.stop, timeout)
    except RuntimeError as e:
        raise ToolError(str(e))


@tool("browser_open", "net", "Abre una página en el navegador de Jayth, que el usuario tiene a la vista, y devuelve su texto y lo que se puede usar, "
      "numerado. Para webs que hay que usar y no solo leer: formularios, sesiones, páginas con JavaScript, tu propia web en un servidor local.",
      {"url": S("Dirección, o lo que quieras buscar")}, ["url"])
def browser_open(a, ctx):
    url = str(a["url"]).strip()
    if url.lower() != "about:blank":
        if re.match(r"(?i)[a-z][a-z0-9+.-]*:|[\\/]|localhost\b|[^\s/]+\.[^\s/]+(?:/|$)", url):      # una dirección (solo http o https), no una búsqueda
            url = web_url(url)
        else:
            url = "https://duckduckgo.com/?q=" + urllib.parse.quote(url)
        if not _is_local(url) and offline():
            raise ToolError("Sin conexión a internet: no se puede abrir %s. %s" % (url, OFFLINE_MSG))
    return _web("open", ctx, 60, url=url)


@tool("browser_read", "net", "Lee la página abierta en el navegador de Jayth: all (resumen y lo que hay a la vista), text (todo el texto) o elements (todo lo "
      "que se puede usar, numerado).",
      {"what": S("all (por defecto), text o elements"), "filter": S("Con elements: solo los que contengan este texto"),
       "offset": I("Seguir desde aquí (lo dice la lectura anterior)"), "wait_for": S("Esperar antes a que aparezca este texto (hasta 20 s)")})
def browser_read(a, ctx):
    return _web("read", ctx, what=a.get("what") or "all", filter=a.get("filter") or "", offset=whole(a.get("offset")) or 0, wait_for=a.get("wait_for") or "")


@tool("browser_click", "net", "Pulsa un enlace, botón, casilla o pestaña del navegador de Jayth por su número o por su texto, y devuelve lo que cambió. "
      "Los números cambian cuando la página se redibuja: con número y texto a la vez, solo pulsa si siguen siendo el mismo elemento.",
      {"index": I("Número del elemento"), "text": S("Texto del enlace o botón")})
def browser_click(a, ctx):
    return _web("click", ctx, index=a.get("index"), text=a.get("text"))


@tool("browser_type", "net", "Escribe en un campo del navegador de Jayth, elige una opción de una lista o pone el valor de un deslizador. "
      "Las contraseñas las escribe el usuario.",
      {"index": I("Número del campo"), "field": S("O el nombre del campo"), "text": S("Texto a escribir, u opción de la lista"),
       "submit": B("Pulsar Intro al terminar (buscar, enviar)"), "clear": B("Borrar lo que había antes (por defecto sí)")}, ["text"])
def browser_type(a, ctx):
    return _web("type", ctx, index=a.get("index"), field=a.get("field"), text=str(a.get("text", "")), submit=truthy(a.get("submit")),
                clear=a.get("clear", True) not in (False, "false", 0))


@tool("browser_nav", "net", "En el navegador de Jayth: volver, avanzar, recargar, desplazar la página o pulsar una tecla (p. ej. Escape para cerrar un aviso).",
      {"action": S("back, forward, reload, down, up, top, bottom o key"), "key": S("Con key: Escape, Enter, Tab, ArrowDown, PageDown…")}, ["action"])
def browser_nav(a, ctx):
    return _web("nav", ctx, action=str(a["action"]), key=str(a.get("key") or ""))


@tool("browser_screenshot", "net", "Captura la página del navegador de Jayth para ver su diseño. El panel suele ser estrecho y muchas páginas muestran ahí su "
      "versión de móvil: con width eliges el ancho de la maqueta.",
      {"width": I("Ancho de la maqueta en píxeles: 1280 escritorio, 390 móvil"), "full_page": B("La página entera, de arriba abajo"),
       "from_px": I("Con full_page: desde qué altura (px) seguir en una página muy larga")})
def browser_screenshot(a, ctx):
    r = _web("shot", ctx, 60, width=whole(a.get("width")) or 0, full_page=truthy(a.get("full_page")), from_px=max(0, whole(a.get("from_px")) or 0),
             parts=pictures(ctx))
    if len(r.get("images") or []) == 1:
        r["image"] = r.pop("images")[0]
    return r


# ---------------------------------------------------------------- procesos en segundo plano
def bg_wait(pid, ctx, seconds, until=None, quiet=0.0):
    """Espera hasta `seconds` a que un proceso en segundo plano termine, a que su salida cumpla `until` (expresión regular) o, con
    `quiet`, a que lleve ese rato callado tras haber dicho algo. Devuelve True si se cumplió."""
    from . import harness
    r = harness.BG.get(pid)
    end, seen, since = time.time() + seconds, -1, time.time()
    while r and time.time() < end and not ctx.stop.is_set():
        lines = list(r["lines"])
        if until and any(until.search(l) for l in lines):
            return True
        if r["proc"].poll() is not None:
            time.sleep(0.2)                                # lo último que escribió aún puede estar llegando
            return not until or any(until.search(l) for l in list(r["lines"]))
        if len(lines) != seen:
            seen, since = len(lines), time.time()
        elif quiet and seen and time.time() - since >= quiet:
            return True
        time.sleep(0.1)
    return False


def _bg_id(a):
    """El proceso pedido; si el id no existe, el mensaje dice cuáles hay."""
    from . import harness
    pid = str(a.get("id") or "").strip()
    if pid not in harness.BG and not pid and len(harness.BG) == 1:
        pid = next(iter(harness.BG))
    if pid not in harness.BG:
        raise ToolError("No hay ningún proceso en segundo plano con id «%s». %s" % (pid, "Hay estos:\n" + list_commands({}, None) if harness.BG else "No hay ninguno."))
    return pid


@tool("command_output", "read", "Salida reciente de un comando lanzado con background=true. Puede esperar a que diga algo o a que termine.",
      {"id": S("Id devuelto por run_command (bg_…)"), "lines": I("Últimas líneas (por defecto 60)"),
       "wait": I("Esperar hasta estos segundos a que termine (o a until)"), "until": S("Con wait: seguir en cuanto salga este texto, p. ej. «listening»")},
      ["id"], parallel=True)
def command_output(a, ctx):
    from . import harness
    pid, note = _bg_id(a), ""
    wait_s = min(max(whole(a.get("wait")) or (30 if a.get("until") else 0), 0), 600)
    if wait_s:
        rx = _regex(str(a["until"]), re.I) if a.get("until") else None
        if not bg_wait(pid, ctx, wait_s, rx):
            note = "\n[Tras %d s %s]" % (wait_s, "no ha salido «%s»" % a["until"] if rx else "sigue en marcha")
    out = harness.bg_output(pid, max(1, whole(a.get("lines")) or 60))
    most = room(ctx, 200)
    return (out if len(out) <= most else out[:out.find("\n") + 1] + "...\n" + out[-most:].split("\n", 1)[-1]) + note     # lo último es lo que importa


@tool("list_commands", "read", "Lista los comandos lanzados con background=true: id, si siguen en marcha y cuánto llevan.", {}, parallel=True)
def list_commands(a, ctx):
    from . import harness
    rows = []
    for pid, r in list(harness.BG.items()):
        code = r["proc"].poll()
        state = "en marcha" if code is None else ("detenido" if r.get("stopped") else "terminado (código %s)" % code)
        rows.append("%s · %s · %ds · %s" % (pid, state, time.time() - r["started"], str(r.get("cmd") or "")[:120]))
    return "\n".join(rows) or "No hay comandos en segundo plano en esta sesión de Jayth."


@tool("stop_command", "exec", "Detiene un comando en segundo plano y los procesos que abrió: con orden (Ctrl+C) y, si no termina, a la fuerza.",
      {"id": S("Id del proceso (bg_…)")}, ["id"])
def stop_command(a, ctx):
    from . import harness
    pid = _bg_id(a)
    how = harness.bg_stop(pid)
    return {"ended": "%s ya había terminado por su cuenta.", "clean": "Detenido %s: terminó con orden al pedírselo (Ctrl+C).",
            "forced": "Detenido %s a la fuerza: no terminó al pedírselo con Ctrl+C (puede haber dejado archivos temporales sin cerrar)."}[how] % pid


# ---------------------------------------------------------------- documentos e imagenes del disco
def _document(p, ctx, budget, start=0, pages=None):
    """(texto con su cabecera y cómo seguir, documento, [páginas escaneadas que se quedaron sin leer])."""
    from . import lectura
    try:
        d = lectura.open_document(p)
        r = d.read(max(1000, budget - 300), start, pages, stop=ctx.stop)
    except RuntimeError as e:
        raise ToolError("%s: %s" % (os.path.basename(p), e))
    name = os.path.basename(p)
    if start and not r["text"]:
        raise ToolError("%s termina antes del carácter %d: ya lo has leído entero." % (name, start))
    where = ""
    if d.units and r["first"] is not None:
        where = " · %d %s, aquí %s" % (d.n, d.units if d.n > 1 else d.unit, "la %d" % (r["first"] + 1) if r["first"] == r["last"] else "de la %d a la %d" % (
            r["first"] + 1, r["last"] + 1)) if d.n > 1 else " · 1 %s" % d.unit
    blind = [i for i in getattr(d, "scanned", []) if r["first"] is not None and r["first"] <= i <= r["last"]]
    tail = "\n...[sigue: llama a read_document con start=%d%s]" % (r["next"], " y pages=«%s»" % pages if pages else "") if r["next"] is not None else ""
    return "[%s%s]\n%s%s" % (name, where, r["text"].strip("\n") or "(sin texto)", tail), d, blind


def pictures(ctx):
    """Cuántas imágenes de un resultado llegan al modelo (lo dice el agente según el modelo; si no lo ha dicho, dos)."""
    return min(8, max(1, whole((ctx.extras or {}).get("images")) or 2))


@tool("read_document", "read", "Lee un documento entero: Word, Excel (con fórmulas), PowerPoint, PDF (también escaneado), OpenDocument, EPUB o RTF. "
      "Si no cabe, dice por dónde seguir.",
      {"path": S("Ruta del documento"), "pages": S("Solo estas páginas, hojas o diapositivas: «1-5,8», o el nombre de la hoja"),
       "start": I("Seguir desde aquí (el número que dio la lectura anterior)"), "images": B("Ver las páginas de un PDF como imágenes: figuras, firmas, letra a mano")},
      ["path"], parallel=True)
def read_document(a, ctx):
    from . import lectura
    p = ctx.path(a["path"])
    if not os.path.isfile(p):
        raise missing(p, ctx)
    start, pages, sees = max(0, whole(a.get("start")) or 0), a.get("pages"), (ctx.extras or {}).get("vision")
    look = truthy(a.get("images"))
    if look and not p.lower().endswith(".pdf"):
        raise ToolError("images solo sirve con PDF. Léelo sin images; para ver cómo queda, muéstralo con show_canvas.")
    if look and sees is False:
        raise ToolError("El modelo activo no ve imágenes: léelo sin images (los PDF escaneados también se leen).")
    if look:
        try:
            idx = lectura.open_document(p).pick(pages)
        except RuntimeError as e:
            raise ToolError("%s: %s" % (os.path.basename(p), e))
        todo = idx[:pictures(ctx)]
        text = "[%s · páginas %s como imagen]" % (os.path.basename(p), ", ".join(str(i + 1) for i in todo))
        if len(idx) > len(todo):
            text += "\n...[sigue con pages=«%d-%d»]" % (idx[len(todo)] + 1, idx[-1] + 1)
    else:
        text, d, blind = _document(p, ctx, room(ctx), start, pages)
        if not blind:
            return text
        todo = blind[:pictures(ctx)] if sees is not False else []
        text += "\n[Las páginas %s son imágenes escaneadas y aquí no se pudo leer su texto. %s]" % (
            ", ".join(str(i + 1) for i in blind[:12]), lectura.ocr_help())
    folder = tempfile.mkdtemp(prefix="jayth_pdf_")
    try:
        pics = []
        for _, f in lectura.page_images(p, todo, 130, folder, ctx.stop):
            with open(f, "rb") as h:
                pics.append(h.read())
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    if look and not pics:
        raise ToolError("Aquí no se pueden dibujar las páginas del PDF. Léelo sin images.")
    return {"text": text + ("\n[Te adjunto como imagen las páginas %s]" % ", ".join(str(i + 1) for i in todo[:len(pics)]) if pics else ""),
            "images": pics} if pics else text


def _book_rows(p, ctx):
    """[(hoja, cabeceras, filas)] de un Excel. Si trae fórmulas sin calcular se apunta: sus hojas se conservan, pero como tabla hay que leerlo del disco, que avisa."""
    from . import tablas as TB
    try:
        got = [(n, r) for n, r in TB.grids(p) if r]
    except (TB.Bad, OSError, ValueError):
        return []
    out = []
    for n, r in got:
        wide = max(map(len, r))
        r2 = [list(x) + [None] * (wide - len(x)) for x in r]
        out.append((n, ["" if h is None else str(h) for h in r2[0]], r2[1:]))
    ctx.extras.setdefault("con_formulas", {})[os.path.normcase(os.path.abspath(p))] = {n.lower() for n, r in got if getattr(r, "blind", 0)}
    return out


# «Crea [el Excel] Caja.xlsx»: de nuevo. «Haz el total de febrero y ponlo en Caja.xlsx» o «lo de hace dos semanas en Caja.xlsx», no: ante la duda, sus hojas se quedan
_ANEW = re.compile(r"(?<![^\W_])(?:crea(?:me|r|te)?|crees|create|crie|criar|creer|cre(?:a|i|are)|genera(?:me|r|te|re)?|generer|gere|gerar|make|erstelle?n?|haz(?:me)?|hacer|hagas|faca|faz(?:er)?|fai(?:s|tes)?|faire|fare|"
                   r"prepara(?:me|r|re)?|prepare[rz]?|rehaz(?:me)?|rehacer|redo|remake|refa(?:is|ites|ire|zer|ca|z|i|re))\s+(?:(?:me|mi|un|una|el|la|a|an|the|um|uma|o|il|le|ein|eine|einen|das|die|der|nuev[oa]|new|novo|neue[ns]?|nouveau|nuovo|excel|"
                   r"archivo|fichero|libro|hoja de calculo|file|book|workbook|spreadsheet|arquivo|planilha|fichier|classeur|datei|cartella|llamad[oa]|named|called|chamad[oa]|nomme|namens|chiamato)\s+)*[\s«\"'“`]*$")
_ANEW_CJK = re.compile(r"[\s»\"'”」』]*を?\s*(?:新しく|新規に?)?(?:作成|作って|作る|生成)")
_AGAIN = re.compile(r"(?<![^\W_])(?:de nuevo|desde cero|otra vez|from scratch|again|all over|de novo|do zero|a nouveau|de zero|von vorne|neu(?= (?:erstell|mach))|da capo|da zero)(?![^\W_])|最初から|作り直|从头|重新")


def not_ours(p):
    """El aviso de que ese archivo es del usuario, con un nombre libre parecido."""
    base, ext = os.path.splitext(os.path.basename(p))
    n = next(n for n in ("%s %d%s" % (base, k, ext) for k in itertools.count(2)) if not os.path.exists(os.path.join(os.path.dirname(p), n)))
    return ToolError("%s ya existe y no lo ha hecho Jayth: al escribir ahí se perdería lo que tiene. Pon otro nombre en path (por ejemplo «%s») y dile al usuario cómo se llama." % (base + ext, n))


def _adopt(p, said, ctx):
    """Un Excel que ya estaba y en el que se va a escribir: se queda con sus hojas, y lo nuevo se añade. → las hojas que tenía, si el usuario pide crearlo de
    nuevo y hay que empezar de cero. El que no ha hecho Jayth no se toca: al reescribirlo se perderían sus gráficos y sus formatos."""
    from . import office
    from .tablas import fold
    key = lambda f: os.path.normcase(os.path.abspath(f))
    base = os.path.basename(p)
    raw, program = office.raw_sheets(p), key(p) in map(key, ctx.extras.get("de_programa") or []) and office.only_data(p)
    if not raw and not program:
        raise not_ours(p)
    t = fold(said or "")
    at = next((i for i in (t.find(fold(x)) for x in (base, os.path.splitext(base)[0])) if i >= 0), -1)
    if raw and at >= 0:
        before, name = re.split(r"[.:;!?。]\s|\n", t[max(0, at - 120):at])[-1], base if fold(base) in t else os.path.splitext(base)[0]
        after = re.split(r"[.:;!?。]\s|\n", t[at + len(fold(name)):][:60])[0]
        # («Haz la caja de marzo» no es rehacer Caja.xlsx: el archivo, con su extensión o entre comillas. Y «suma otra vez marzo y añádelo a…» no tira nada)
        named = name == base or re.search(r"[«\"'“「]\s*$", before) and re.match(r"\s*[»\"'”」]", after)
        again = re.sub(_AGAIN.pattern, " ", before)
        if named and (_ANEW.search(before) or _ANEW.search(again) or _ANEW_CJK.match(after) or re.search(r"(?:创建|新建|制作|生成)[^\W\d_]{0,3}[\s«\"'“「]*$", before)):
            return list(raw)
    rows = _book_rows(p, ctx)
    if rows:
        ctx.extras.setdefault("tablas", {})[key(p)] = ((os.path.getsize(p), os.stat(p).st_mtime_ns), rows)
    return []


def _own_book(p, ctx):
    """Un Excel hecho con create_document queda como los de query_tables: otra cuenta le añade hojas en vez de pisarlo. Devuelve el aviso de las hojas
    ya calculadas que no están en él: un modelo que las copia a mano se deja alguna de las que pide el usuario."""
    from . import tablas as TB
    key = lambda f: os.path.normcase(os.path.abspath(f))
    sig = lambda f: (os.path.getsize(f), os.stat(f).st_mtime_ns) if os.path.isfile(f) else None
    kept = ctx.extras.setdefault("tablas", {})
    before = kept.pop(key(p), (None, []))[1]                    # (acaba de reescribirlo: lo que hubiera calculado ahí también se ha ido)
    new = _book_rows(p, ctx)
    made = [(f, s) for f, (s0, sheets) in kept.items() if sig(f) == s0 for s in sheets if s[2]]
    gone = [s for s in before if s[2]]
    if new:
        kept[key(p)] = (sig(p), new)
    norm = lambda r: {TB.fold(c) if isinstance(c, str) else round(float(c), 2) for c in r if c is not None and c != "" and not isinstance(c, bool)}
    have = [norm(r) for _, _, rows in new for r in rows[:5000]]

    def there(rows):
        some = [w for w in map(norm, rows[:40]) if w]
        return sum(any(w <= h for h in have) for w in some) >= 0.8 * len(some)
    names_ = {TB.fold(n) for n, _, _ in new}                    # (cambiar un precio en una tabla de tres filas no es perder la hoja)
    lost = [s[0] for s in gone if not there(s[2]) and TB.fold(s[0]) not in names_]
    if lost:                                                    # se queda con las cuentas hechas: un «Notas» encima se las llevaba sin decirlo
        return " OJO: al reescribirlo se han perdido las hojas que ya tenía calculadas: %s. Vuelve a crearlas con query_tables y path=\"%s\" (las que hay ahora se quedan)." % (
            ", ".join("«%s»" % n for n in lost[:8]), os.path.basename(p))
    out = [(f, s[0]) for f, s in made if not there(s[2])][-6:]
    if not out or key(p) not in kept:
        return ""
    call = {"files": [os.path.basename(out[-1][0])], "path": os.path.basename(p), "queries": [{"sheet": out[-1][1], "sql": "SELECT * FROM %s" % TB.ident(out[-1][1], (), "t")}]}
    names = {f.lower(): f for f in os.listdir(os.path.dirname(out[-1][0]))} if os.path.isdir(os.path.dirname(out[-1][0])) else {}
    call["files"] = [names.get(call["files"][0].lower(), call["files"][0])]
    return " No están en él estas hojas que ya calculaste: %s. Si el usuario pide alguna ahí, añádela así, sin copiarla (las demás se quedan): query_tables %s." % (
        ", ".join("«%s»" % n for _, n in out), json.dumps(call, ensure_ascii=False))


_EACH_ONE = re.compile(r"(?<![^\W_])(?:cada|each|every|chaque|jede[mnrs]?|ogni|ciascun\w*|tod[oa]s (?:l[oa]s|ell[oa]s|os|as)|all (?:the |our |my )?\w+s|tous|toutes|alle[nr]?|tutt[ie])(?![^\W_])|それぞれ|各|每")


# a quién van unas cartas: «un mensaje para cada cliente», «escribe a todos mis clientes», «avisa a cada uno»; «cuánto debe cada cliente, y una carta a los morosos», no
_LETTER = (r"(?<![^\W_])(?:mensajes?|cartas?|correos?|avisos?|respuestas?|notas?|recordatorios?|confirm\w*|whats?app\w*|sms|paginas?|textos?|escrib\w*|escriv\w*|contest\w*|respond\w*|avis\w*|envi\w*|mand\w*|letters?|messages?|e-?mails?|repl(?:y|ies)|notices?|notes?|reminders?|write|send|answer|"
           r"lettres?|courriers?|reponses?|ecri\w*|envoy\w*|nachricht\w*|briefe?|schreib\w*|antwort\w*|lettera|lettere|messaggi\w*|scriv\w*|rispost\w*|mensage\w*|escrev\w*)(?![^\W_])")
_TO = r"(?<![^\W_])(?:para|a|al|to|for|pour|an|fur|per|aux?)\s+"
_OUR = r"(?:(?:mis?|nuestr[oa]s?|my|our|l[oa]s|the|les|des|nos|mes|i|gli|le|os|as|meus|minhas|meinen?|unser\w*|of|de|dei|von)\s+){0,2}"
# «solo a los que deben», «excepto los que ya pagaron»; no «todo en un solo documento» ni «solo lo de mañana»
_TO_SOME = re.compile(r"(?<![^\W_])(?:(?:sol[oa]s?|solamente|unicamente|only|just|nur|seulement|uniquement|somente|apenas|soltanto)\s+(?:(?:a|para|to|for|pour|an|fur|per|aux?)\s+(?!manana|hoy|tomorrow|today)|(?:l[oa]s|the|les|die|os|as|i|gli)\s+(?:que|who|qui|die|che|client|customer|kund)|client|customer|kund|those|quien)"
                      r"|excepto|salvo|except|sauf|ausser|tranne|exceto|menos (?:a )?(?:l[oa]s|el)(?![^\W_]))")


# «revisa los correos y calcula el total para cada cliente»: los correos son los pedidos, no las cartas («un mensaje con el total para cada cliente» sí lo es)
_WORK_OUT = (r"(?:[,:]|(?<![^\W_])(?:y|e|luego|despues|and|then|et|puis|und|dann|poi|depois))\s+(?:me\s+)?(?:calcul\w*|sum(?:a|e|ar|en)(?! total)|agrup\w*|resum(?:e|a|ir)|dime|add up|sum up|work out|comput\w*|tell me|"
             r"berechn\w*|addition\w*|somm[aei]\w*|calcol\w*)(?![^\W_])")


def _to_each(said):
    """¿Pide una carta o un mensaje para cada uno, sin dejar a ninguno fuera? Con «los clientes de Madrid» o «cada cliente que deba algo», faltar no es un olvido."""
    from . import tablas as TB
    t = re.sub(r"(?<=\w)\.(?=\w)", " ", TB.fold(said))           # («Cartas.docx» no acaba la frase)
    who = TB._PEOPLE.pattern.partition("|顧客")[0]
    if re.search(r"[\u3040-\u30ff\u3400-\u9fff]", t):
        return bool(re.search(r"(?:それぞれの?|各|すべての|全ての|每一?[个位名家]?|所有的?)(?:客户|顾客|顧客|お客|取引先|得意先|供应商|人)", t)) and not re.search(r"だけ|のみ|以外|除|只|仅", t)
    one = r"(?:cada un[oa]|cada um|each one|each of|everyone|everybody|chacun\w*|ciascun\w*|ognuno|jede[mnrs]? einzelne\w*)(?![^\W_])"
    each = [m for m in re.finditer(_TO + r"(?:%s|(?:cada|each|every|chaque|jede[mnrs]?|ogni|tod[oa]s|all|tous|toutes|alle[nr]?|tutt[ie])\s+%s(?:%s))" % (one, _OUR, who), t)
            if re.search(_LETTER + r"(?:(?!%s)[^.;\n]){0,90}$" % _WORK_OUT, t[:m.start()])]
    some = re.search(_TO + r"(?:l[oa]s|the|os|as|les|die|i|gli|le)\s+(?:%s)\s+(?!(?:y|e|and|et|und|con (?:su|lo)|with (?:their|the))(?![^\W_]))[^\W_]" % who, t)
    return bool(each) and not some and not _TO_SOME.search(t) and not any(re.match(r"\s+(?:que|who|that|qui|der|die|che|quem|whose|cuy[oa])(?![^\W_])", t[m.end():]) for m in each)


def _unnamed(text, ctx):
    """[(nombre, lo suyo)] de los que faltan en un documento que va de uno en uno («un mensaje para cada cliente»): el 26B escribió nueve de diez, y el que se dejó
    era el pedido más grande (panadería, 1-1-2027). Solo si ya están casi todos: si no, el documento es otra cosa."""
    from . import tablas as TB
    folk = ((ctx.extras or {}).get("cuentas_listas") or {}).get("gente") or {}
    said = ((ctx.extras or {}).get("ask") or {}).get("request")
    said = said() if said else ""
    if len(folk) < 4 or not _to_each(said):
        return []
    words = lambda x: re.findall(r"[^\W_]+", TB.fold(x))
    names = {n: words(n) for n in folk}
    every = [w for ws in names.values() for w in set(ws)]
    flat = " %s " % " ".join(words(text))
    there = lambda ws: any(" %s " % w in flat for w in ws if len(w) > 3 and every.count(w) == 1) or " %s " % " ".join(ws) in flat      # («Marta», o «Tienda El Trébol»)
    glued = lambda n: bool(re.search(r"[\u3040-\u30ff\u3400-\u9fff]", n)) and TB.fold(n) in TB.fold(text)      # («高橋太郎様»: en japonés y en chino va pegado)
    gone = [n for n, ws in names.items() if not there(ws) and not glued(n) and not _left_by_user(n, said)]
    return [(n, folk[n]) for n in gone] if gone and len(gone) <= 0.4 * len(folk) else []


@tool("create_document", "write",
      "Crea un Word, Excel, PowerPoint o PDF a partir de Markdown: # títulos, **negrita**, *cursiva*, listas, | tablas |, > citas, ```código```, "
      "![pie](imagen.png) y <!-- salto de página -->. En Excel cada tabla es una hoja (el ## anterior le da nombre) y los números, porcentajes, "
      "importes y fórmulas (=SUMA(B2:B9)) quedan como tales. En PowerPoint cada # empieza una diapositiva.",
      {"path": S("Archivo a crear: .docx, .xlsx, .pptx o .pdf"), "content": S("Contenido en Markdown"), "title": S("Título, para sus propiedades")},
      ["path", "content"])
def create_document(a, ctx):
    """(Ver office.py.)"""
    from . import office
    p = ctx.path(a["path"])
    ext = os.path.splitext(p)[1].lower()
    if ext not in office.WRITERS:
        raise ToolError("Extensión no admitida: «%s». Usa .docx, .xlsx, .pptx o .pdf (para texto o Markdown usa write_file)." % (ext or "sin extensión"))
    if ext == ".xlsx":
        by_hand(str(a.get("content") or ""), ctx)
    else:                                                   # (en Excel, los números son números)
        a = dict(a, content=_for_people(str(a.get("content") or ""), ctx))
    existed = os.path.exists(p)
    try:
        info = office.create(p, str(a.get("content") or ""), str(a.get("title") or ""))
    except PermissionError:
        raise ToolError("No se puede escribir %s: ¿está abierto en Word, Excel o PowerPoint? Ciérralo o usa otro nombre." % p)
    except ValueError as e:
        raise ToolError(str(e))
    kind = {".docx": "Word", ".xlsx": "Excel", ".pptx": "PowerPoint", ".pdf": "PDF"}[ext]
    # de qué Markdown salió: para cambiar una frase no hay que escribirlo entero otra vez, que en un equipo sin gráfica eran siete minutos
    ctx.extras.setdefault("documentos", {})[os.path.normcase(os.path.abspath(p))] = ((os.path.getsize(p), os.stat(p).st_mtime_ns), str(a.get("content") or ""), str(a.get("title") or ""))
    detail = ""
    if info.get("hojas"):
        detail = "; hojas: " + ", ".join("%s (%d filas)" % h for h in info["hojas"])
    elif info.get("diapositivas"):
        detail = "; %d diapositivas" % info["diapositivas"]
    elif info.get("paginas"):
        detail = "; %d páginas" % info["paginas"]
    note = ""
    if info.get("fuera"):
        note += " En Excel solo van las tablas: quedaron fuera %d párrafos o listas." % info["fuera"]
    if ext == ".xlsx":
        note += _own_book(p, ctx)
    if ext in (".docx", ".pdf"):
        from . import revision as RV, tablas as TB
        told = ctx.extras.setdefault("aclarar_dicho", {})
        for who, why in RV.unclear(str(a.get("content") or ""), ctx.extras.get("por_aclarar") or [])[:5]:
            told[p, who] = told.get((p, who), 0) + 1
            if told[p, who] > 2:                                # ya se le ha dicho dos veces: que se lo diga al usuario y siga
                continue
            what = re.search(r"«([^»]{3,80})»", why)            # la línea que lo confirma: sin decírsela, lo aclaraba en otra parte y el mensaje seguía igual
            here = str(a.get("content") or "").split("\n")
            at = next((k for k, l in enumerate(here) if TB.fold(who) in TB.fold(l)), None) if what else None
            mine = [here[at]] + list(itertools.takewhile(lambda l: not re.match(r"\s*(?:#|\*\*|[-_*]{3}|\|)", l), here[at + 1:at + 8])) if at is not None else []      # (hasta el siguiente nombre)
            line = next((l.strip() for l in mine if TB.fold(what.group(1)) in TB.fold(l)), "")
            note += (" Ojo: «%s» sigue por comprobar (%s) y ahí parece confirmado%s: " % (who, why, ", en esta línea: «%s»" % line[:300] if line else "") + (       # (el precio lo pone el usuario: preguntárselo a su cliente no tiene sentido)
                "en su mensaje di que eso lo estás comprobando y que se lo confirmas luego, sin prometérselo ni preguntarle el precio, y pregúntale al usuario en tu respuesta. Cambia solo esa línea con edit_file (path, old, new); no lo escribas entero otra vez."
                if "no está en" in why else "dilo en su mensaje como pregunta. Cambia solo esa línea con edit_file (path, old, new); no lo escribas entero otra vez."))
        gone = _unnamed(str(a.get("content") or ""), ctx)
        told[p, ""] = told.get((p, ""), 0) + bool(gone)
        if gone and told[p, ""] <= 2:
            note += " Ojo: están casi todos, pero falta%s %s. Añádelo ahora con edit_file (path, old, new), sin escribir el resto otra vez, o dile al usuario por qué no va. Lo suyo: %s." % (
                "n" * (len(gone) > 1), ", ".join("«%s»" % n for n, _ in gone[:6]), " // ".join("%s → %s" % (n, x[:600]) for n, x in gone[:4]))
    if info.get("sin_letra"):
        note += " Estos caracteres salen como «?» en el PDF: %s. Quítalos o crea un .docx." % " ".join(info["sin_letra"][:40])
    return ("%s documento %s %s (%s%s).%s Puedes comprobarlo con read_document. En el chat el usuario ya tiene un botón para abrirlo: no lo abras tú "
            "con open_target salvo que te lo pida." % ("Reemplazado" if existed else "Creado", kind, p, _human(os.path.getsize(p)), detail, note))


def _named_from(ctx, p):
    """Un archivo como hay que escribirlo en la siguiente llamada: su nombre, o con su carpeta si no está en la de trabajo («Pedidos/resumen.xlsx»)."""
    p, ws = os.path.abspath(p), os.path.abspath(ctx.workspace)
    try:
        r = os.path.relpath(p, ws)
    except ValueError:                                      # en otra unidad
        return p
    return p if r.startswith("..") else r.replace("\\", "/")


def _lists_hint(path, fs, ctx=None):
    """La llamada exacta para sacar listas de una tabla ya hecha, con sus columnas de verdad: un modelo pequeño la copia; explicada, no la entiende."""
    f = [x for x in fs if x["type"] == "fecha"] or [x for x in fs if x["type"] == "numero"] or fs
    one = lambda x: dict({"name": "Lista de " + x["name"], "field": x["name"]}, **({"from": "AAAA-MM-DD", "to": "AAAA-MM-DD"} if x["type"] == "fecha" else {"from": 0} if x["type"] == "numero" else {"equals": "…"}))
    call = {"path": _named_from(ctx, path) if ctx else os.path.basename(path), "files": [], "fields": [], "lists": [one(x) for x in f[:2]]}
    return "Llama a review_files así, con una lista por pregunta: %s. Es al momento: no vuelve a leer los documentos." % json.dumps(call, ensure_ascii=False)


def _already_table(files, fs, ctx):
    """Qué tablas hay en esos archivos, si ya traen en columnas todo lo que se les quiere sacar. '' si no (un formulario, comentarios que hay que leer…)."""
    from . import tablas as TB
    fs = [f for f in fs if f["name"] != tr("Para cuándo")]      # (la añade Jayth si el encargo es de un día: ver with_day)
    if not fs or any(f["type"] != "filas" or len(f["columns"]) < 2 for f in fs) or not all(p.lower().endswith(TB.EXTS) for p in files):
        return ""
    try:
        db, _, _ = TB.run(files, [], (), ctx.stop)
    except (TB.Bad, OSError, ValueError):
        return ""
    try:
        def fits(f, t):
            texts = [TB.ident(c["name"]) for c in f["columns"] if c["type"] != "numero"]
            lack = [x for x in texts if not any(TB.plural(x, c) for c in t["cols"])]
            # (puesta a lo largo, «columna» son sus cabeceras: harina, azúcar… el ingrediente que se busca)
            return len(texts) > len(lack) and len(lack) <= ("columna" in t["cols"]) and (len(texts) == len(f["columns"]) or any(isinstance(v, (int, float)) for r in t["rows"][:20] for v in r))
        return db.describe(most=room(ctx) - 600) if all(any(fits(f, t) for t in db.tables.values()) for f in fs) else ""
    finally:
        db.close()


def _named_lists(ctx, request, files):
    """Las tablas que nombra el usuario en su mensaje («según Precios.xlsx») y que están en la carpeta de trabajo o junto a los documentos."""
    from . import tablas as TB
    said, out = TB.fold(request), []
    for d in dict.fromkeys([ctx.workspace] + [x for p in files[:1] for x in (os.path.dirname(p), os.path.dirname(os.path.dirname(p)))]):
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        out += [os.path.join(d, n) for n in names if n.lower().endswith(TB.EXTS) and TB.fold(n) in said and os.path.join(d, n) not in files]
    return sorted(dict.fromkeys(out), key=lambda p: said.find(TB.fold(os.path.basename(p))))[:8]


def _left_in_folder(ctx, given, files, out):
    """(carpeta tal como la escribió el modelo, [archivos que se pueden leer y no se han pedido]). Un modelo que cree que las fotos o los Excel van
    aparte pide *.txt y *.docx, y los demás documentos se le olvidan."""
    from . import revision as RV
    have = {os.path.normcase(p) for p in files}
    for w in given:
        p = ctx.path(str(w))
        d = os.path.dirname(p)
        if os.path.isdir(p) or not os.path.isdir(d) or not re.search(r"[*?]", os.path.basename(p)) and sum(os.path.dirname(f) == d for f in files) < 3:
            continue
        if not re.fullmatch(r"\*?\.\w+|[^*?]+", os.path.basename(p)):        # «factura*.pdf» sí dice cuáles quiere
            continue
        rest = [f for f in RV.find_files(d, ctx.path, skip=[out]) if os.path.dirname(f) == d and os.path.normcase(f) not in have and not RV.recall(f)]
        if rest:
            return os.path.dirname(str(w).strip(" `'\"").replace("\\", "/")) or ".", rest
    return "", []


def by_hand(text, ctx):
    """Un programa o un Excel con los renglones de la revisión copiados a mano, cuando las cuentas ya están escritas y probadas: así se perdían pedidos y «Pan
    francés» dejaba de cruzar con «pan francés». Se le devuelve la llamada, una vez; si insiste, adelante."""
    from . import tablas as TB
    got = (ctx.extras or {}).get("cuentas_listas")
    if not got or got["dicho"] or len(got["cosas"]) < 3:
        return
    t = TB.fold(text)
    typed = [g for g in got["cosas"] if re.search(r"(?<![^\W_])%s(?![^\W_])[^\w\n]{1,8}\d|\d[^\w\n]{1,4}(?:de )?%s(?![^\W_])" % (re.escape(g), re.escape(g)), t)]
    if len(typed) < max(3, len(got["cosas"]) // 3):
        return
    got["dicho"] = True
    raise ToolError("No se ha hecho: ahí van las cantidades copiadas a mano, y así se pierden renglones y dejan de cruzar los nombres. Las cuentas ya están hechas y comprobadas con las tablas del "
                    "usuario: solo falta guardarlas. Haz esta llamada a query_tables tal cual (quita las que no pida, o añade otra): %s" % json.dumps(got["llamada"], ensure_ascii=False))


# la fecha de la factura o la de la firma pasan siempre; la que interesa es la de vencer
_ISSUED = re.compile(r"^(?:fecha|date|data|datum|日付|日期)$|(?<![^\W_])(?:emisi\w*|emiss\w*|expedic\w*|issued?|factura|invoice|rechnungsdatum|firma\w*|signed|signature|inicio|start|begin\w*|debut|beginn|inizio|pedido|order)(?![^\W_])")


def _ready_made(ctx, ready, used, book, base, about=""):
    """Las cuentas que Jayth ya ha hecho y comprobado, para que el modelo solo las guarde. Antes se le daba cada consulta entera para que la copiara, y un modelo
    grande la volvía a escribir a su manera: totales triplicados, el precio de la caja como si fuera el de uno, una factura pendiente en vez de nueve; y
    escribirlas eran ocho minutos. Ahora están en tablas con el nombre de su hoja, y las guarda con «SELECT * FROM pendientes». Ver _use_ready."""
    from . import tablas as TB
    names, shape, cols, folk = [TB.ident(s, (), "t") for s, _ in ready], {}, {}, {}
    try:
        db, out, _ = TB.run(list(used), list(ready), stop=ctx.stop)
        db.close()
        cols = {TB.ident(s, (), "t"): [TB.ident(h) for h in heads] for s, heads, _ in out}
        for s, heads, rows in out:                          # lo de cada uno, por si luego falta en las cartas (ver _unnamed)
            k = next((k for k, h in enumerate(heads) if TB._PEOPLE.search(TB.fold(h))), None)
            for r in rows if k is not None else ():
                if isinstance(r[k], str) and len(r[k]) > 2:
                    folk.setdefault(TB.fold(r[k]), (r[k], {}))[1].setdefault(s, []).append(" | ".join(str(c) for j, c in enumerate(r) if j != k and c not in (None, "")))
        shape = {TB.ident(s, (), "t"): "(%s): %d fila%s" % (", ".join(TB.ident(h) for h in heads), len(rows), "s" * (len(rows) != 1)) for s, heads, rows in out}
    except (TB.Bad, OSError, ValueError):
        pass
    call = {"files": [_named_from(ctx, p) for p in used], **({"path": book} if book else {}), "queries": [{"sheet": s, "sql": "SELECT * FROM %s" % n} for (s, _), n in zip(ready, names)]}
    text = ("Las cuentas ya están hechas y comprobadas por Jayth con las tablas del usuario%s. Son estas tablas:\n%s\nNo las vuelvas a escribir: solo falta %s. Haz esta llamada a query_tables tal cual, "
            "sin las que el usuario no pida: %s\nSi pide algo más, añade otra consulta que lea de ellas (SELECT … FROM %s WHERE …)." % (
                about, "\n".join("- %s%s" % (n, shape.get(n, "")) for n in names), "guardarlas" if book else "pedirlas (con path, además se guardan en un Excel)", json.dumps(call, ensure_ascii=False), names[0]))
    return {"llamada": call, "cuentas": list(ready), "columnas": cols, "base": base, "archivos": list(used), "texto": text,
            "gente": {v: "; ".join("%s: %s" % (s, " · ".join(rs[:12])) for s, rs in by.items()) for v, by in folk.values()},
            "cuentan": {"quien": {n: v for n, (v, _) in folk.items()}, "cosa": {}, "mezcla": {}, "unico": {}, "claros": set(), "dudosos": {}}}      # (quién sale en ellas: a ese no se le quita sin más; ver _put_back)


def _counted(ctx, path, t, keep, who, by):
    """De los renglones de una revisión, lo que es fácil quitar por error: {"quien": los que tienen algo que cuenta y también un archivo que no, o una duda; "cosa": lo que
    solo es dudoso en un documento; "mezcla": {archivo que tiene cosas claras y alguna dudosa: (de quién, lo dudoso)}; "unico": {el archivo que vale de quien tiene otros
    que no: de quién}; "claros": los que no tienen ninguna pega; "dudosos": quien solo tiene algo sin confirmar}. El modelo leía «correo_01 no cuenta, lo corrige correo_05» y quitaba de los cobros al hotel entero."""
    from . import tablas as TB
    out, own, odd = {"quien": {}, "cosa": {}, "mezcla": {}, "unico": {}, "claros": set(), "dudosos": {}}, TB.ident(tr("Archivo")), TB.ident(tr("Por comprobar"))
    try:
        db, _, _ = TB.run([path], [], stop=ctx.stop)
        try:
            cols = db.tables[t]["cols"]
            rows = db.ask("SELECT %s, %s, %s, %s, %s FROM %s" % (own, who or "''", by, odd if odd in cols else "''", "(%s)" % " AND ".join(keep) if keep else "1", t), exact=True)[1]
        finally:
            db.close()
    except (TB.Bad, KeyError, OSError, ValueError):
        return out
    rows = [(str(a or ""), str(b or ""), str(c or ""), bool(d), bool(e)) for a, b, c, d, e in rows]
    fine, files = [r for r in rows if r[4] and not r[3]], {}
    for r in rows:
        files.setdefault(r[0], []).append(r)
    names = lambda k, rs: {TB.fold(r[k]): r[k] for r in rs if len(r[k]) > 2}
    good, poor = names(1, fine), names(1, [r for r in rows if not r[4] or r[3]])
    out["quien"] = {n: v for n, v in good.items() if n in poor}
    out["dudosos"] = {n: v for n, v in names(1, [r for r in rows if r[4]]).items() if n not in good}
    good, poor = names(2, fine), names(2, [r for r in rows if r[4] and r[3]])
    out["cosa"] = {n: v for n, v in good.items() if n in poor}
    for f, rs in files.items():
        if not any(r in fine for r in rs):
            if any(r[4] for r in rs):
                out["dudosos"][TB.fold(f)] = rs[0][1] or f
            continue
        if any(r[3] for r in rs):
            out["mezcla"][f] = (rs[0][1], [r[2] for r in rs if r[3]])
            continue
        out["claros"].add(f)
        others = [x for g, x in files.items() if g != f and rs[0][1] and TB.fold(x[0][1]) == TB.fold(rs[0][1])]
        if others and not any(r[4] for x in others for r in x):
            out["unico"][f] = rs[0][1]
    return out


_LEAVE_OUT = re.compile(r"(?<![^\W_])(?:sin|menos|excepto|salvo|no|ni|quit\w*|aparte|fuera|exclu\w*|ignor\w*|omit\w*|except|without|not|don.?t|leave|skip|remove|ohne|nicht|ausser|kein\w*|sauf|sans|pas|senza|tranne|non|sem|nao|exceto|tir\w*)(?![^\W_])|除|不|以外|抜")


def _left_by_user(name, said):
    """¿Ha dicho el usuario que ese no vaya? («todos menos el hotel»)"""
    from . import tablas as TB
    stems = lambda x: {w[:5] for w in re.findall(r"\w{4,}|[^\x00-\u02ff]{2,}", TB.fold(x))}
    return any(_LEAVE_OUT.search(TB.fold(x)) and stems(name) & stems(x) for x in re.split(r"[.;\n]+(?=\s|$)", said or ""))


def _put_back(ready, qs, theirs, said):
    """Las consultas sobre las cuentas hechas, sin los filtros que quitan por error a quien sí cuenta, y los avisos. Si el usuario pidió dejarlo fuera, o el modelo
    repite esa hoja igual después de avisarle, vale lo suyo. Deja en ready["dudas"] los archivos de los que solo se quita lo dudoso."""
    from . import tablas as TB
    know, name_of, txt = ready.get("cuentan"), lambda s: TB.ident(s, (), "t"), r"'(?:[^']|'')*'"
    if not know:
        return qs, []
    lists, own, odd, told = {name_of(s) for s, _ in ready["cuentas"]}, TB.ident(tr("Archivo")), TB.ident(tr("Por comprobar")), ready.setdefault("insiste", set())
    cols, both, back, out, doubts = ready.get("columnas") or {}, lists | {ready["base"]}, {}, [], set()
    rule = re.compile(r"""(?ix)((?:\w+\.)?"?([^\W\d]\w*)"?)\s*(?:\bnot\s+in\s*\(((?:\s*%s\s*,?)+)\)|(?:<>|!=)\s*(%s))""" % (txt, txt))
    for s, q in qs:
        reads = {name_of(m.group(1)) for m in TB.tables_in(TB.fold(re.sub(r"'[^']*'", " ", q)))}
        if not reads & both - set(theirs):
            out.append((s, q))
            continue
        loose = bool(re.search(r"(?i)\bor\b", re.sub(txt, "''", q)))

        def fix(m):
            col, vals = m.group(2).lower(), [x[1:-1].replace("''", "'") for x in re.findall(txt, m.group(3) or m.group(4))]
            mine, file = [], col in (own, "archivo", "file")
            for v in vals:
                k, n = (name_of(s), TB.fold(v)), v
                kind = next((x for x in ("mezcla", "unico") if v in know[x]), "claros" if v in know["claros"] else "dudosos" if k[1] in know["dudosos"] else "") if file else next((x for x in ("quien", "cosa", "dudosos") if k[1] in know[x]), "")
                v_ = know["dudosos"][k[1]] if kind == "dudosos" else v
                if not kind or kind == "cosa" and (loose or any(f in q for f in know["mezcla"])) or _left_by_user(os.path.splitext(v)[0] if file else v, said):
                    continue
                if file and kind in ("mezcla", "unico"):
                    n = know[kind][v][0] if kind == "mezcla" else know[kind][v]
                    if _left_by_user(n, said):
                        continue
                if k in told:                                   # se le dijo y la repite igual: sabrá por qué
                    continue
                if kind in ("claros", "dudosos"):
                    back.setdefault(kind, {}).setdefault(v_, []).append(s)
                    continue
                told.add(k)
                mine.append(v)
                back.setdefault(kind, {}).setdefault(v, []).append(s)
            if not mine:
                return m.group(0)
            rest = ["'%s'" % v.replace("'", "''") for v in vals if v not in mine] or ["''"]
            part = [v for v in mine if file and v in know["mezcla"]]
            new = "%s NOT IN (%s)" % (m.group(1), ", ".join(rest))
            if part and reads <= {ready["base"]} | set(theirs) or part and ready["base"] in reads:
                new = "(%s AND NOT (%s IN (%s) AND COALESCE(%s, '') <> ''))" % (new, m.group(1), ", ".join("'%s'" % v.replace("'", "''") for v in part), (m.group(1).rpartition(".")[0] + "." if "." in m.group(1) else "") + odd)
            elif part:
                doubts.update(part)
            return new
        out.append((s, rule.sub(fix, q)))
    ready["dudas"] = set(ready.get("dudas") or ()) | doubts
    say, where = [], lambda x: " (en %s)" % ", ".join("«%s»" % s for s in dict.fromkeys(s for ss in x.values() for s in ss))
    many = lambda xs: ", ".join("«%s»" % x for x in xs)
    again = " Si de verdad no va, repite esa hoja igual."
    if back.get("quien"):
        say.append("Ojo: habías quitado a %s%s, y sí hay algo suyo que cuenta (si un archivo suyo no vale, ese ya está fuera). Lo he dejado.%s" % (many(back["quien"]), where(back["quien"]), again))
    if back.get("cosa"):
        say.append("Ojo: habías quitado %s%s de todos los documentos, y la duda es solo de uno. Lo he dejado en los demás.%s" % (many(back["cosa"]), where(back["cosa"]), again))
    for v in back.get("mezcla", ()):
        say.append("Ojo: de «%s» (%s) solo queda fuera lo dudoso: %s. Lo demás está claro y cuenta; díselo así al usuario.%s" % (v, know["mezcla"][v][0] or "?", many(dict.fromkeys(know["mezcla"][v][1])), again))
    for v in back.get("unico", ()):
        say.append("Ojo: «%s» es el que vale de %s, porque los otros suyos ya están fuera: lo he contado.%s" % (v, know["unico"][v], again))
    if back.get("claros"):
        say.append("Ojo: has dejado fuera %s, y Jayth no le ve ninguna pega: ni cancelado, ni repetido, ni de otro día. Si no es por algo que diga el documento o el usuario, vuelve a pedirlo sin quitarlo." % many(back["claros"]))
    if back.get("dudosos"):
        say.append("Ojo: van sin %s%s, que solo tiene algo por comprobar: díselo al usuario, para que no crea que está contado." % (many(back["dudosos"]), where(back["dudosos"])))
    return out, say


def _own_words(ready, s, q, theirs):
    """«SELECT producto, SUM(cantidad) FROM detalle WHERE archivo NOT IN ('a.eml') GROUP BY producto»: en esa cuenta hecha ya no está de qué archivo sale cada fila. →
    (la consulta sin ese filtro, los archivos que quita), o None. Y si solo elige columnas y alguna la llama de otra forma («hora_entrega»), la tabla entera."""
    from . import tablas as TB
    name_of, txt, own = lambda x: TB.ident(x, (), "t"), r"'(?:[^']|'')*'", TB.ident(tr("Archivo"))
    bare, cols = TB.fold(re.sub(r"'[^']*'", " ", q)), ready.get("columnas") or {}
    reads = [name_of(m.group(1)) for m in TB.tables_in(bare)]
    if len(reads) != 1 or reads[0] not in cols or reads[0] in theirs or own in cols[reads[0]] or re.match(r"(?is)\s*select\s+\*\s+from\b", q) or len(re.findall(r"\bselect\b", bare)) != 1:
        return None
    t, gone, its = reads[0], set(), r'(?:\w+\.)?"?(?:%s|archivo|file)"?' % re.escape(own)

    def drop(m):
        gone.update(x[1:-1].replace("''", "'") for x in re.findall(txt, m.group(0)))
        return " 1 = 1 "
    new = q
    if not re.search(r"\bor\b", bare):
        new = re.sub(r"(?i)%s\s*(?:not\s+in\s*\((?:\s*%s\s*,?)+\)|(?:<>|!=)\s*%s)" % (its, txt, txt), drop, new)
        new = re.sub(r"(?i)\s+and\s+1 = 1\s+|\s1 = 1\s+and\b", " ", new)
        new = re.sub(r"(?i)\s+where\s+1 = 1\s*(?=$|;|group\b|order\b|limit\b|having\b)", " ", new).strip()
    m = re.fullmatch(r"(?is)\s*select\s+(.+?)\s+from\s+\S+(?:\s+(?:as\s+)?\w+)?(\s+order\s+by\s.+?)?\s*;?\s*", new)
    if m and name_of(s) == t and not re.search(r"\(", m.group(1)):
        asked = [TB.ident(re.sub(r"(?is)\s+as\s+.*$", "", x).strip().split(".")[-1].strip('"`')) for x in m.group(1).split(",")]
        if set(asked) - set(cols[t]):
            new = "SELECT * FROM %s" % t
    return (new, gone - {""}) if new != q else None


def _use_ready(ready, qs, theirs=(), mine=(), text=""):
    """(las consultas, con «SELECT * FROM pendientes» cambiado por la cuenta que ya estaba hecha; esas cuentas; las tablas hechas que hacen falta y no van en ninguna
    hoja; ¿usa alguna?; avisos). «… WHERE archivo NOT IN ('x.pdf')» deja ese archivo fuera de todas, también en las llamadas siguientes: si no, una hoja iba sin el
    pedido cancelado y las otras con él. theirs: las tablas con ese nombre de los archivos que da (las del usuario, o las que corrigió en otro Excel): mandan esas.
    mine: las hojas que ya tiene el Excel que se está haciendo. text: lo que pidió el usuario."""
    from . import tablas as TB
    qs, back = _put_back(ready, qs, theirs, text)
    lists, name_of = {TB.ident(s, (), "t"): q for s, q in ready["cuentas"]}, lambda s: TB.ident(s, (), "t")
    own, cols, notes = TB.ident(tr("Archivo")), ready.get("columnas") or {}, []
    its, txt = r'(?:\w+\.)?"?(?:%s|archivo|file)"?' % re.escape(own), r"'(?:[^']|'')*'"
    said, skip, out, plain = False, set(), [], {}              # plain: {posición: lo que lleva detrás (ORDER BY…)}
    less = lambda q, rule: re.sub(r'(?i)(\b(?:from|join)\s+)"?%s"?(?![\w.])(\s+(?:as\s+)?(?!(?:%s)\b)\w+)?' % (re.escape(ready["base"]), TB._AFTER),
                                  lambda m: m.group(1) + "(SELECT * FROM %s WHERE %s)" % (ready["base"], rule) + (m.group(2) or " AS " + ready["base"]), q)
    among = lambda names, no="": "%s %sIN (%s)" % (own, no, ", ".join("'%s'" % x.replace("'", "''") for x in sorted(names)))
    only = {}
    for s, q in qs:
        q = re.sub(r'(?i)(\b(?:from|join)\s+)(["`])([^"`\n]+)\2', lambda k: k.group(1) + name_of(k.group(3)) if name_of(k.group(3)) in lists else k.group(0), q)      # «FROM "Total por producto"»
        own_q = _own_words(ready, s, q, theirs)
        if own_q:
            q = own_q[0]
            if own_q[1]:
                said, skip = True, skip | own_q[1]
        m = re.fullmatch(r"""(?is)\s*select\s+\*\s+from\s+"?(\w+)"?(?:\s+where\s+(.+?))?(\s+(?:order\s+by|limit)\s.+?)?\s*;?\s*""", q)
        t = name_of(m.group(1)) if m else ""
        w = re.fullmatch(r"(?is)\(?\s*%s\s*(?:(not\s+)?in\s*\(((?:\s*%s\s*,?)+)\)|(<>|!=|==?)\s*(%s))\s*\)?" % (its, txt, txt), m.group(2)) if m and m.group(2) else None
        no = w and (w.group(1) or w.group(3) in ("<>", "!="))
        if t not in lists or t in theirs or m.group(2) and not w or w and not no and own in cols.get(t, ()) or not w and t in mine and name_of(s) != t:
            out.append((s, q))
            continue
        if w:
            names = {x.replace("''", "'") for x in re.findall(r"'((?:[^']|'')*)'", w.group(2) or w.group(4))} - {""}
            if no:
                said, skip = True, skip | names
            else:
                only[len(out)] = names                          # «solo lo de 2.txt», en una tabla que no dice de qué archivo sale cada fila
        plain[len(out)] = m.group(3) or ""
        out.append((s, t))
    was = ready.get("fuera") or set()
    if said:
        if was - skip:
            notes.append("Ojo: antes dejaste fuera %s y ahora no. Las hojas que ya estaban hechas siguen sin contarlo: si tienen que ir igual, vuelve a pedirlas." % ", ".join("«%s»" % x for x in sorted(was - skip)))
        ready["fuera"] = skip
    else:
        skip = was
    half = (ready.get("dudas") or set()) - skip            # de estos, solo lo que está claro
    if skip or half:                                        # la tabla de la que salen, sin esos archivos
        lists = {n: less(q, " AND ".join([among(skip, "NOT ")] * bool(skip) + ["NOT (%s AND COALESCE(%s, '') <> '')" % (among(half), TB.ident(tr("Por comprobar")))] * bool(half))) for n, q in lists.items()}
    out = [(s, q) if k not in plain else (s, (lambda x: "SELECT * FROM (%s) AS %s%s" % (x, q, plain[k]) if plain[k].strip() else x)(less(lists[q], among(only[k])) if k in only else lists[q])) for k, (s, q) in enumerate(out)]
    used = set(plain)
    of = lambda t: r'(?i)(\b(?:from|join)\s+)"?%s"?(?![\w.])(\s+(?:as\s+)?(?!(?:%s)\b)\w+)?' % (t, TB._AFTER)
    for k, (s, q) in enumerate(out):                        # la hoja «Detalle» con «SELECT * FROM detalle WHERE importe > 1000»: la ya hecha, a su gusto
        t = name_of(s)
        if k not in used and t in lists and t not in theirs and re.search(of(t), q):      # (también al repetirla: no la de antes, que puede tener otras columnas)
            out[k] = (s, re.sub(of(t), lambda m: "%s(%s)%s" % (m.group(1), lists[t], m.group(2) or " AS " + t), q))
            used.add(k)
    reads = {name_of(m.group(1)) for _, q in out for m in TB.tables_in(TB.fold(re.sub(r"'[^']*'", " ", q)))}
    need = (reads & set(lists)) - {name_of(s) for s, _ in out} - set(theirs) - set(mine)
    if skip and not said and (used or need):
        notes.append("Estas cuentas van sin %s, como pediste antes. Para contarlos otra vez, añade WHERE %s NOT IN ('')." % (", ".join("«%s»" % x for x in sorted(skip)), own))
    return out, [(s, lists[name_of(s)]) for s, _ in ready["cuentas"]], need, bool(used or need), back + notes


def _docs_hint(path, lists, named, book, ctx, sheet=""):
    """Unas facturas y los pagos que nombra el usuario: lo que queda pendiente, ya escrito y probado. "" si no es ese el caso. sheet: la hoja en que están, si
    van en renglones."""
    from . import revision as RV, tablas as TB
    dates = [(q["name"], TB.ident(q["f"]["name"]), RV.edge(q["from"]) if q.get("from") else "", RV.edge(q["to"], True) if q.get("to") else "") for q in lists if q["f"]["type"] == "fecha"]
    iso = lambda d: d.isoformat() if hasattr(d, "isoformat") else str(d or "")
    title = lambda a, b: (tr("Pendientes de %s a %s") % (a, b) if a and b else tr("Pendientes hasta %s") % b if b else tr("Pendientes desde %s") % a)[:31]
    ready, used = TB.unpaid([path] + list(named), TB.ident(sheet or tr("Revisión"), (), "t"), [(title(iso(a), iso(b)), c, iso(a), iso(b)) for _, c, a, b in dates if a or b])
    if not ready:
        return ""
    done = _ready_made(ctx, ready, used, book, TB.ident(sheet or tr("Revisión"), (), "t"), " (quitan lo que ya está pagado y no cuentan dos veces la misma)")
    ctx.extras["cuentas_listas"] = dict(done, de=os.path.normcase(os.path.abspath(path)), cosas=[], dicho=True)
    return "Lo que queda pendiente no lo cuentes tú ni escribas código. " + done["texto"]


def _rows_hint(ctx, path, fs, f, drop=(), stands="", day="", named=(), book="", save=None, said=""):
    """Cómo seguir con los renglones sacados: la cuenta la hace query_tables leyendo la hoja, sin que el modelo los copie (se deja alguno).
    named: las tablas que nombra el usuario (precios, recetas, inventario): con ellas se le dan las cuentas ya escritas y probadas. book: el Excel que pide."""
    from . import tablas as TB, revision as RV
    t, cols = TB.ident(f["name"], (), "t"), f["columns"]
    nums = [c for c in cols if c["type"] == "numero"]
    many = next((c for c in nums if RV._QTY.fullmatch(RV.fold(c["name"])) and not RV._EACH.fullmatch(RV.fold(c["name"])) and not re.search(r"(?<![^\W_])(?:por|per|par|pro)(?![^\W_])", RV.fold(c["name"]))), None)
    num = many or (nums or [None])[0]                       # («unidades por paquete» no es cuántas se piden)
    texts = [c for c in cols if c["type"] == "texto"]
    by = next((c for c in texts if c.get("options_from")), next((c for c in texts if not TB._PEOPLE.search(RV.fold(c["name"]))), (texts or cols)[0]))
    what = "SUM(%s) AS total" % TB.ident(num["name"]) if num else "COUNT(*) AS veces"
    keep = ["%s = '%s'" % (stands, tr("sí"))] if stands else ["%s NOT IN (%s)" % (TB.ident(tr("Archivo")), ", ".join("'%s'" % x.replace("'", "''") for x in drop))] if drop else []
    keep += [day] * bool(day)
    out = " AND ".join(keep) or "%s NOT IN ('…')" % TB.ident(tr("Archivo"))
    call = {"files": [_named_from(ctx, path)] + sorted({_named_from(ctx, ctx.path(c["options_from"])) for c in cols if c.get("options_from")}),
            "queries": [{"sheet": "Por " + by["name"], "sql": "SELECT %s, %s FROM %s WHERE %s GROUP BY %s" % (TB.ident(by["name"]), what, t, out, TB.ident(by["name"]))}], "path": "….xlsx"}
    names = [TB.ident(tr("Archivo"))] + [TB.ident(x["name"]) for x in fs if x["type"] not in ("lista", "filas")] + [TB.ident(c["name"]) for c in cols] + [stands] * bool(stands)
    ones = [x for x in fs if x["type"] in ("texto", "fecha", "numero") and not RV._NOTES.fullmatch(RV.fold(x["name"]))]
    # («Nombre», «Empresa», «¿Quién lo pide?»: si nada dice «cliente» o «proveedor», es eso)
    whose = [x for x in ones + texts if x["type"] == "texto" and x is not by and not RV._ITEM.fullmatch(RV.fold(x["name"]))]
    who = next((TB.ident(x["name"]) for rx in (TB._PEOPLE, RV._WHO) for x in whose if rx.search(RV.fold(x["name"]))), "")
    ready, used, say, buys = [], [], [], bool(TB._COMPARE.search(RV.fold(said)))
    if named and by["type"] == "texto" and who and (buys or not many):      # varios proveedores que venden lo mismo
        ready, used = TB.best_buy([path] + list(named), t, TB.ident(by["name"]), who, keep, TB.ident(many["name"]) if many and buys else "", say)
    if not ready and many and named and by["type"] == "texto":
        ready, used = TB.ready_made([path] + list(named), t, TB.ident(by["name"]), TB.ident(num["name"]), who, [TB.ident(x["name"]) for x in ones], keep, said, say)
    if ready:
        done = _ready_made(ctx, ready, used, book, t)
        done["cuentan"] = _counted(ctx, path, t, keep, who, TB.ident(by["name"]))
        if save is not None:
            save.update(done, producto=by["key"])
        first = done["llamada"]["queries"][0]["sql"]
        return ("Para sumar, agrupar, poner precios o cruzar esto con otras tablas no copies los datos ni escribas código. %s%s\nPara lo que no esté en ellas, los renglones están en la tabla %s, columnas %s.%s" % (
            done["texto"], " Si algún archivo%s no cuenta (cancelado, repetido, corregido por otro, de otro día, sin cantidad), déjalo fuera así, por su nombre: %s WHERE %s NOT IN ('…')." % (
                " más" if stands or drop else "", first, TB.ident(tr("Archivo"))), t, ", ".join(names),
            " Con %s = '%s' quedan fuera los corregidos, repetidos y cancelados." % (stands, tr("sí")) if stands else "") + "".join("\n" + x for x in say))
    return ("Para sumar, agrupar, poner precios o cruzar esto con otras tablas no copies los datos ni escribas código: usa query_tables, que los lee de la hoja «%s» (tabla %s, columnas %s). "
            "%s %s: %s" % (RV.sheet_of(f), t, ", ".join(names),
            "Con %s = '%s' ya quedan fuera los corregidos, repetidos y cancelados; no filtres además por otra columna que diga lo mismo. Si hay más que no cuentan (de otro día, sin cantidad…), quítalos también." % (stands, tr("sí")) if stands else
            "%s (cancelados, repetidos, corregidos por otro, de otro día) y déjalos fuera por su nombre de archivo." % ("Decide tú si hay más archivos que no cuentan" if drop else "Decide tú qué archivos no cuentan"),
            "Por ejemplo",
            json.dumps(call, ensure_ascii=False)) + "".join("\n" + x for x in say))


def _column(f, cells):
    """Una columna de la revisión en un renglón: cuántos lo tienen y entre qué valores, o los más repetidos."""
    got = [c["v"] for c in cells if c.get("v") not in (None, "", [])]
    head = "%s: %d de %d" % (f["name"], len(got), len(cells))
    if not got:
        return head
    if f["type"] == "fecha":
        ds = sorted(v for v in got if re.fullmatch(r"\d{4}-\d\d-\d\d", str(v)))
        return head + (", de %s a %s" % (ds[0], ds[-1]) if ds else "")
    if f["type"] == "numero":
        ns = [v for v in got if isinstance(v, (int, float))]
        return head + (", de %s a %s; suman %s" % (min(ns), max(ns), sum(ns)) if ns else "")
    count = {}
    for v in (x for g in got for x in (g if isinstance(g, list) else [g])):
        count[v] = count.get(v, 0) + 1
    top = sorted(count, key=lambda v: -count[v])
    return head + (" (%s%s)" % (", ".join("%s: %d" % (str(v)[:50], count[v]) for v in top[:6]), ", …" if len(top) > 6 else "") if count[top[0]] > 1 else "")


@tool("review_files", "write",
      "Revisa muchos documentos (contratos, facturas, pedidos, hojas de vida…; también escaneados, fotos, notas a mano, correos y Excel) con las mismas preguntas y crea un "
      "Excel o CSV con una fila por documento. Una sola llamada para toda la carpeta, sean 5 o 500: no los leas tú uno a uno. Añade una hoja con la cita literal de cada dato, señala lo que hay "
      "que comprobar y, si se corta, al repetir la llamada sigue por donde iba.",
      {"files": L("Carpetas, patrones (facturas/*.pdf) o archivos. Si es toda una carpeta, solo su nombre: no hace falta mirarla ni escribir cada archivo"),
       "fields": {"type": "array", "description": "Qué sacar de cada documento: una columna por dato. El archivo y las citas salen solos: no los pidas", "items": {"type": "object", "properties": {
           "name": S("Nombre de la columna"), "type": {"type": "string", "enum": ["texto", "fecha", "numero", "si_no", "lista", "filas"],
                                                      "description": "filas: cada documento trae varios renglones con varios datos (los productos y cantidades de un pedido o una factura); di cuáles en columns"},
           "ask": S("La pregunta exacta, con lo que hay que tener en cuenta"),
           "columns": {"type": "array", "description": "Solo con filas: los datos de cada renglón", "items": {"type": "object", "properties": {
               "name": S("Nombre"), "type": {"type": "string", "enum": ["texto", "fecha", "numero"]},
               "options_from": S("Excel o CSV con los nombres buenos (la lista de precios o de productos): se apuntan como allí, para poder cruzarlos")},
               "required": ["name", "type"]}}}, "required": ["name", "type", "ask"]}},
       "path": S("Archivo a crear: .xlsx o .csv"),
       "context": S("Quién es el usuario en esos documentos y para qué los revisa"),
       "lists": {"type": "array", "description": "Una por cada «cuáles…» que pida el usuario (vencen entre dos fechas, importe mayor que…): sale contada y en su hoja", "items": {
           "type": "object", "properties": {"name": S("Nombre de la hoja"), "field": S("Columna que se mira"), "from": S("Desde (fecha AAAA-MM-DD o número)"),
                                            "to": S("Hasta"), "equals": S("O que contenga este valor")}, "required": ["name", "field"]}},
       "again": B("Volver a revisarlos todos, aunque ya estén hechos")},
      ["files", "fields", "path"])
def review_files(a, ctx):
    """(Ver revision.py.)"""
    from . import revision as RV, tablas as TB, office
    ask = (ctx.extras or {}).get("ask")
    if not ask:
        raise ToolError("Aquí no se puede preguntar al modelo.")
    out = ctx.path(a["path"])
    if os.path.splitext(out)[1].lower() not in (".xlsx", ".csv"):
        out = os.path.splitext(out)[0] + ".xlsx"
    old = RV.recall(out) if os.path.isfile(out) else None          # otra lista de una tabla ya hecha: se sabe qué se pidió para hacerla
    if os.path.isfile(out) and not old and os.path.normcase(os.path.abspath(out)) not in RV.made() and not (out.lower().endswith(".xlsx") and office.raw_sheets(out)):
        raise not_ours(out)
    given = [a.get("files")] if isinstance(a.get("files"), str) else list(a.get("files") or [])
    loose, uncounted = set(), set()
    itself = given and all(os.path.normcase(os.path.abspath(ctx.path(str(x)))) == os.path.normcase(os.path.abspath(out)) for x in given)
    if a.get("fields") and not itself:
        whole_ask = "%s\n%s" % (ask["request"]() if ask.get("request") else "", a.get("context") or "")
        loose = {f["key"] for f in RV.fields(a["fields"]) if f["type"] != "filas"}
        uncounted = {f["key"] for f in RV.fields(a["fields"]) if f["type"] == "filas" and not any(c["name"] == tr("Cantidad") for c in f["columns"])}
        a = dict(a, fields=RV.with_all(a["fields"], whole_ask))
        a = dict(a, fields=RV.with_day(a["fields"], whole_ask,
                                       bool(old) and any(f["name"] == tr("Para cuándo") and f["type"] == "fecha" for f in RV.fields(old["fields"]))))
    if old and itself and not a.get("lists"):                      # pregunta por la tabla como si fuera otro documento
        raise ToolError("Esa tabla ya está hecha y no hay que revisarla. " + _lists_hint(out, RV.fields(old["fields"]), ctx))
    if old and (a.get("fields") and not itself):               # la misma tabla con más documentos: valen las preguntas de antes, aunque ahora las escriba de otra manera
        shape = lambda fs: [(f["key"], f["type"], [c["key"] for c in f.get("columns") or []]) for f in fs]
        more = {os.path.normcase(p) for p in RV.find_files(given, ctx.path, skip=[out])}
        if shape(RV.fields(old["fields"])) == shape(RV.fields(a["fields"])) and more > {os.path.normcase(p) for p in old["found"]} and not truthy(a.get("again")):
            a = dict(a, fields=old["fields"], context=old["context"])
        old = None
    if old:
        a = dict(a, fields=old["fields"], files=old["files"], context=old["context"])
    fs = RV.fields(a.get("fields") or [])
    if not fs:
        raise ToolError("Falta qué dato sacar de cada documento: fields=[{name, type, ask}].")
    for f in fs:
        for c in f.get("columns") or []:
            if c.get("options_from"):
                src = ctx.path(c["options_from"])
                if not os.path.isfile(src):
                    raise missing(src, ctx)
                try:
                    c["options"] = RV.options(src, c["name"])
                except ValueError as e:
                    raise ToolError(str(e))
    if len(fs) > 24:
        raise ToolError("Son demasiados datos por documento (%d): deja los 24 más útiles o haz dos revisiones." % len(fs))
    files = [p for p in old["found"] if os.path.isfile(p)] if old else RV.find_files(a["files"], ctx.path, skip=[out])
    if not old:                                                 # las tablas que ya se han hecho en esa carpeta no son documentos, salvo que las pida por su nombre
        norm = lambda p: os.path.normcase(os.path.abspath(p))
        named, ours = {norm(ctx.path(str(x).strip())) for x in given}, RV.made() | set(ctx.extras.get("tablas") or ())
        files = [p for p in files if norm(p) in named or norm(p) not in ours]
    added = []
    if not old and ask.get("request"):                          # nombra uno a uno los de la carpeta que dijo el usuario y se deja las fotos: van también, sin otra vuelta
        folder, rest = _left_in_folder(ctx, given, files, out)
        here = TB.fold(os.path.basename(os.path.normpath(ctx.path(folder)))) if rest else ""
        if rest and len(here) > 2 and re.search(r"(?<!\w)%s(?!\w)" % re.escape(here), TB.fold(ask["request"]())) and len({os.path.splitext(p)[1].lower() for p in files}) > 1 and len(rest) <= max(1, len(files) // 3):
            added, files = rest, files + rest
            a = dict(a, files=given + rest)
            given = a["files"]
    if not files:
        raise ToolError("No hay documentos que se puedan leer en %s. Mira la carpeta con list_dir." % ", ".join(str(x) for x in ([a["files"]] if isinstance(a["files"], str) else a["files"])))
    if not old and len(files) <= 3 and not truthy(a.get("again")):      # las recetas y el inventario ya son tablas: leerlas con el modelo tardaba 19 minutos y salían peor
        same = _already_table(files, fs, ctx)
        if same:
            raise ToolError("%s ya %s: no hay que revisarlo, que es lento y se equivoca. Usa query_tables, que lee la tabla entera al momento.\nTablas que hay:\n%s" % (
                ", ".join(os.path.basename(p) for p in files), "es una tabla" if len(files) == 1 else "son tablas", same))
    joined = ["%s van juntos, un renglón por cada uno, en la hoja «%s»: un documento puede traer varios" % (" y ".join("«%s»" % n for n in f["joined"]), RV.sheet_of(f)) for f in fs if f.get("joined")]
    joined += ["«%s» va con un renglón por producto (%s), en la hoja «%s»: así se puede sumar y cruzar" % (f["name"], " y ".join(c["name"] for c in f["columns"]), RV.sheet_of(f))
               for f in fs if f["type"] == "filas" and f["key"] in loose]
    joined += ["«%s» lleva también «%s», que no habías pedido: sin eso no se puede sumar" % (f["name"], tr("Cantidad")) for f in fs if f["key"] in uncounted and any(c["name"] == tr("Cantidad") for c in f.get("columns") or [])]
    leveled = []
    if any(c["type"] == "texto" and not c.get("options") for f in fs for c in f.get("columns") or []) and not RV.bill_rows(fs):      # (el número de una factura no se iguala con los del banco)
        try:                                                # los productos, como en la lista de precios que nombra el usuario: si no, luego no cruzan
            near = _named_lists(ctx, ask["request"]() if ask.get("request") else "", files)
        except Exception:
            near = []
        for c in (c for f in fs for c in f.get("columns") or [] if c["type"] == "texto" and not c.get("options")):
            for src in near:
                try:
                    c.update(options=RV.options(src, c["name"], same=True), options_from=src)
                    leveled.append("«%s» va como en %s" % (c["name"], os.path.basename(src)))
                    break
                except (ValueError, OSError):
                    pass
    lists = []
    raw = a.get("lists") or []
    few = len(files) <= 30 and any(f["type"] == "filas" for f in fs) and not any(f["type"] == "fecha" and TB._DUE.search(RV.fold(f["name"])) for f in fs)      # (unos pedidos: se enseña la tabla entera, y las cuentas las hace query_tables)
    if not raw and not old and len(files) > 5 and not few and ask.get("request"):      # lo que el usuario quiere saber al final, aunque el modelo no lo haya pedido
        try:
            raw = RV.asked_lists(ask["request"](), fs, ask["fn"])
        except Exception:                                   # es una ayuda: sin ella, la revisión se hace igual
            raw = []
    for q in raw if isinstance(raw, list) else [raw]:
        if not isinstance(q, dict):
            continue
        want = RV.fold(RV.spaced(q.get("field")))
        key = re.sub(r"[^a-z0-9]+", "_", RV.fold(q.get("field"))).strip("_")
        near = [f for f in fs if RV.fold(f["name"]) == want or key and f["key"] in (key, re.sub(r"[^a-z0-9]+", "_", want).strip("_"))] or [f for f in fs if want and (want in RV.fold(f["name"]) or RV.fold(f["name"]) in want)]
        if not near:
            raise ToolError("En lists, «%s» no es ninguna de las columnas: %s." % (q.get("field"), ", ".join(f["name"] for f in fs)))
        taken = {x["name"].lower() for x in lists} | {tr("Revisión").lower(), tr("Citas").lower()} | {RV.sheet_of(f).lower() for f in fs if f["type"] == "filas"}
        if near[0]["type"] == "fecha":
            for k in ("from", "to"):
                if q.get(k) and not RV.edge(q[k]):
                    raise ToolError("En lists, no entiendo la fecha %s=«%s»: escríbela AAAA-MM-DD." % (k, q[k]))
        lists.append({"name": TB.sheet_name(q.get("name") or near[0]["name"], taken), "f": near[0], "from": q.get("from"), "to": q.get("to"), "equals": q.get("equals")})
    lists = [q for q in (old or {}).get("lists") or [] if q["name"] not in [x["name"] for x in lists]] + lists
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    asked = {"fields": a["fields"], "files": a["files"], "context": str(a.get("context") or ""), "found": files}

    def progress(done, total, name, left):
        if ctx.call_id:
            PROGRESS[ctx.call_id] = {"text": "%d / %d%s%s" % (done, total, " · " + os.path.basename(name) if name else "", " · " + tr("quedan unos %s") % RV.clock(left) if left > 5 else "")}
    try:
        r = RV.run(files, fs, str(a.get("context") or ""), out, lists, ask["fn"], max(3000, ask["chars"](len(fs) + RV.EXTRA * sum(f["type"] == "filas" for f in fs)) - len(RV.listed(fs))), ask["model"], ask["workers"], ctx.stop, progress, truthy(a.get("again")),
                   os.path.splitext(os.path.basename(out))[0], ask.get("look"), RV.said_today(ask["request"](), str(a.get("context") or "")) if ask.get("request") else None,
                   bool(ask.get("request")) and RV.sure_today(ask["request"](), str(a.get("context") or "")))
    except PermissionError:
        raise ToolError("No se puede escribir %s: ¿está abierto en Excel? Ciérralo o usa otro nombre." % out)
    finally:
        PROGRESS.pop(ctx.call_id, None)
    n = len(r["rows"])
    ctx.extras["miles"] = TB.marks_used(r["rows"][:400]) or ctx.extras.get("miles")
    fs = r["fields"]                                            # (el cliente que venía en cada renglón ya es un dato del documento)
    for q in lists:
        q["f"] = next((f for f in fs if f["key"] == q["f"]["key"]), q["f"])
    if n:
        RV.remember(r["path"], dict(asked, lists=[{k: v for k, v in q.items() if k != "got"} for q in lists]))
    if r["stopped"]:
        raise ToolError("Cancelado por el usuario. Lo revisado (%d de %d) está guardado en %s; al repetir la misma llamada sigue por donde iba." % (n, len(files), r["path"]))
    if r["fatal"] and not n:
        raise ToolError("El modelo no contestó: %s" % r["fatal"])
    lines = ["Creado el documento %s %s (%s). Revisados %d de %d documentos%s." % (
        "Excel" if r["path"].lower().endswith(".xlsx") else "CSV", r["path"], _human(os.path.getsize(r["path"])), n, len(files),
        " en %s" % RV.clock(r["secs"]) if r["new"] else " (ya estaban hechos de antes)")]
    if added:
        lines.append("He incluido también %s: están en la misma carpeta y se pueden leer." % ", ".join(os.path.basename(p) for p in added))
    if r["fatal"]:
        lines.append("Se interrumpió porque el modelo dejó de contestar (%s). Repite la misma llamada: sigue por donde iba." % r["fatal"])
    if r["path"].lower().endswith(".xlsx"):
        lines.append("Hojas: %s (todo)%s%s y %s (la frase literal de donde sale cada dato)." % (
            tr("Revisión"), "".join(", %s (un renglón por fila, con su archivo)" % RV.sheet_of(f) for f in fs if f["type"] == "filas"), "".join(", " + q["name"] for q in lists), tr("Citas")))
    bad = [(name, x) for name, x in r["rows"] if x.get("bad") or x.get("error")]
    lines.append("Por comprobar: %d documentos tienen algún dato sin confirmar (columna «%s»). Díselo al usuario y, hasta que lo aclare, no se lo confirmes a nadie." % (len(bad), tr("Por comprobar")) if bad else
                 "Todas las citas aparecen en sus documentos.")
    also = lambda x, k: sum(bool(i.get("bad")) for i in ((x.get("data") or {}).get(k) or {}).get("items") or ()) - 1      # (con cinco precios dudosos decía solo el primero)
    if 0 < len(bad) <= 15:
        lines[-1] += "\n" + "\n".join("- %s: %s" % (os.path.basename(name), ("no se pudo leer: " + x["error"][:120]) if x.get("error") else "; ".join(
            "%s: %s%s" % (f["name"], x["bad"][f["key"]], " (y %d renglones más con dudas: míralos en la columna)" % also(x, f["key"]) if also(x, f["key"]) > 0 else "") for f in fs if f["key"] in x["bad"])[:240]) for name, x in bad)
    names = [f["key"] for f in fs if f["type"] == "texto" and re.search(r"nombre|\bname|empresa|company", RV.fold(f["name"])) or f["type"] == "texto" and TB._PEOPLE.search(RV.fold(f["name"]))][:1]
    # (de un sí o un no sin cita no hay nada que preguntarle al cliente)
    own = lambda x: [x["bad"][f["key"]] for f in fs if f["key"] in x["bad"] and not (f["type"] == "si_no" and ((x.get("data") or {}).get(f["key"]) or {}).get("v"))]
    ctx.extras["por_aclarar"] = [(str(((x.get("data") or {}).get(k) or {}).get("v") or ""), "; ".join(own(x))[:160]) for _, x in bad if x.get("bad") and own(x) for k in names]
    if joined:
        lines.append("; ".join(joined) + ".")
    if leveled:
        lines.append("Para poder cruzarlo después, %s." % "; ".join(leveled))
    folder, rest = _left_in_folder(ctx, given, files, out) if not old else ("", [])
    left = room(ctx) - sum(map(len, lines)) - 400

    today = RV.today(ask["request"]() if ask.get("request") else "").isoformat()

    def value(f, x):
        v = str(RV.show(f, (x.get("data") or {}).get(f["key"])))[:600 if f["type"] == "filas" else 90]
        return v + " (ya pasó)" if lists and f["type"] == "fecha" and re.fullmatch(r"\d{4}-\d\d-\d\d", v) and v < today and not _ISSUED.search(RV.fold(f["name"])) else v

    def table(rows, cols):
        body = ["Archivo | " + " | ".join(f["name"] for f in cols)]
        for name, x in rows:
            vals = [value(f, x) for f in cols]
            body.append(" | ".join([os.path.basename(name)] + (vals if not x.get("error") else ["no se pudo leer: " + x["error"][:80]])))
        return body
    ctx.extras["review_lists"] = [(q["name"], [(os.path.basename(name), [str((x.get("data") or {}).get(f["key"], {}).get("v") or "") for f in fs if f["type"] == "texto"])
                                               for name, x in q.get("got") or []]) for q in lists]
    many, own_rows = [f for f in fs if f["type"] == "filas"], RV.bill_rows(fs)
    bills = ""
    if not rest and r["path"].lower().endswith(".xlsx") and ask.get("request"):
        try:
            near = [p for p in _named_lists(ctx, ask["request"](), files) if os.path.normcase(os.path.abspath(p)) != os.path.normcase(os.path.abspath(r["path"]))]
            book = _asked_book(ask["request"](), "", {os.path.basename(p).lower() for p in near}, ctx)
            bills = _docs_hint(r["path"], lists, near, book, ctx) if near and not own_rows else ""
            if near and own_rows and _docs_hint(r["path"], [], near, book, ctx, own_rows["name"]):      # las facturas, en renglones: qué vence se mira en sus columnas
                want = RV.asked_lists(ask["request"](), own_rows["columns"], ask["fn"])
                bills = _docs_hint(r["path"], [{"name": q["name"], "f": next(c for c in own_rows["columns"] if c["name"] == q["field"]), "from": q["from"], "to": q["to"]} for q in want], near, book, ctx, own_rows["name"])
        except Exception:                                   # es una ayuda: sin ella, la revisión vale igual
            bills = ""
    found = RV.findings(own_rows["columns"], [(name, {"data": {k: dict({"v": v}, **({"descuadra": True} if i.get("descuadra") else {})) for k, v in i["cells"].items()}}) for name, x in r["rows"] for i in ((x.get("data") or {}).get(own_rows["key"]) or {}).get("items") or []]) if own_rows else RV.findings(fs, r["rows"])
    odd, ctx.extras["review_odd"] = [x[0] for x in found], (found, ask["request"]() if ask.get("request") else "")
    if odd:                                                 # la misma factura dos veces, o una que suma mal: a ojo no se ve
        lines.append("\nComprobado por Jayth; díselo al usuario:\n" + "\n".join("- " + x for x in odd[:20]))
    whole = bool(many) and n <= 30                              # con renglones que contar, la tabla entera; de cada lista, solo qué archivos
    for q in lists if whole else ():
        lines.append("\n%s: %d documentos%s" % (q["name"], len(q.get("got") or []), "".join(": " + ", ".join(os.path.basename(x) for x, _ in q["got"]) for _ in [0] if q.get("got"))))
    for q in lists if not whole else ():                    # lo que el usuario quería saber: entero y ya contado
        cols = [q["f"]] + [f for f in fs if f is not q["f"] and f["type"] != "lista"][:4]
        body = table(q.get("got") or [], cols)
        text = "\n%s: %d documentos\n%s" % (q["name"], len(body) - 1, "\n".join(body if len(body) > 1 else ["(ninguno)"]))
        if len(text) < left:
            lines.append(text)
            left -= len(text)
        else:
            lines.append("\n%s: %d documentos (están en su hoja)" % (q["name"], len(body) - 1))
    late = [(os.path.basename(name), f["name"], v) for name, x in {n_: x_ for q in lists for n_, x_ in q.get("got") or []}.items() for f in fs if f["type"] == "fecha"
            and any(w in RV.fold(f["name"]) for w in ("limite", "avis", "deadline", "notic", "frist", "scaden", "prazo")) for v in [str(((x.get("data") or {}).get(f["key"]) or {}).get("v") or "")]
            if re.fullmatch(r"\d{4}-\d\d-\d\d", v) and v < today]
    if late:
        lines.append("\nDíselo también al usuario, que es lo más urgente: en estos la fecha ya pasó: " + "; ".join("%s (%s: %s)" % x for x in late[:20]) + ".")
    blank = [(name, x["seen"]) for name, x in r["rows"] if x.get("seen")]
    if blank:                                               # un pedido que no dice qué quiere, una nota sin fecha: suele ser lo que hay que preguntar
        lines.append("\nDe estos no salió ningún dato%s. Mira qué dicen, por si hay que preguntarle algo al usuario:\n" % (" que contar" if any(f["type"] == "filas" for f in fs) else "")
                     + "\n".join("- %s: «%s»" % (os.path.basename(p), s[:240]) for p, s in blank[:12]))
    twice = RV.repeated(fs, r["rows"]) if many and n <= 60 else []
    if twice:                                               # el mismo cliente en varios papeles: uno corrige, repite o cancela a otro
        lines.append("\nEstos salen en más de un documento; mira si uno corrige, repite o cancela a otro, para no contarlos dos veces. Si lo corrige, vale el que corrige, "
                     "no el corregido:\n" + "\n".join("- %s: %s" % (v, ", ".join(os.path.basename(x) for x in ns)) for v, ns in twice))
    drop = RV.settle(fs, r["rows"]) if many and n <= 200 else []
    stands = TB.ident(tr("Vigente")) if drop and not any(RV.fold(f["name"]) == RV.fold(tr("Vigente")) for f in fs) else ""
    if drop:                                                # lo que se deduce sin duda, ya resuelto: a ojo se quitaba la corrección y se dejaba el corregido
        lines.append("\nNo los cuentes (lo ha deducido Jayth; compruébalo con lo que dicen%s):\n" % (". En la tabla, columna «%s»" % tr("Vigente") if stands else "") + "\n".join("- %s: %s" % (os.path.basename(x), why) for x, why in drop))
    day = RV.other_days(fs, [(k, x) for k, x in r["rows"] if k not in dict(drop)]) if many and n <= 200 else None
    if day:
        lines.append("\nCasi todos son para el %s. Para otro día: %s. Si el usuario solo quiere un día, no cuentes los demás." % (day[1], ", ".join("%s (%s)" % (os.path.basename(x), v) for x, v in day[2][:20])))
        sums = {c["key"] for c in many[0]["columns"] if c["type"] == "numero"}
        counts = lambda x: [i for i in ((x.get("data") or {}).get(many[0]["key"]) or {}).get("items") or [] if not sums or any(i["cells"].get(k) not in (None, "") for k in sums)]
        # (quien tampoco dice cuántos no suma nada: ya está entre lo que hay que preguntar)
        undated = [os.path.basename(k) for k, x in r["rows"] if k not in dict(drop) and not x.get("error") and not re.fullmatch(r"\d{4}-\d\d-\d\d", str(((x.get("data") or {}).get(day[0]["key"]) or {}).get("v"))) and counts(x)]
        if undated:                                         # («= '2026-12-29'» se los llevaba sin decirlo: dos clientes sin cobrar, 1-1-2027)
            lines.append("No dicen para qué día son: %s. Entran en la cuenta; díselo al usuario y pregúntale si son de ese día." % ", ".join(undated[:12]))
    mark = RV.flagged(fs, [(k, x) for k, x in r["rows"] if k not in dict(drop)]) if many and n <= 200 and not day and RV.one_day(ask["request"]() if ask.get("request") else "") else None
    if mark:                                                # lo mismo, dicho con un sí o un no: al sumar se olvidaba de mirarlo
        lines.append("\nCasi todos tienen «%s» = '%s'. Los demás no son de este encargo, no los cuentes: %s." % (mark[0]["name"], mark[1], ", ".join(os.path.basename(x) for x in mark[2][:20])))
        says = {k: RV.show(mark[0], (x.get("data") or {}).get(mark[0]["key"]) or {}) for k, x in r["rows"] if k not in dict(drop)}      # (como queda en la hoja: «non», «nein»)
        mute = [os.path.basename(k) for k, v in says.items() if v in (None, "")]
        # (los que no contestan no se quedan fuera en silencio: «= 'sí'» se llevaba un pedido bueno que no decía el día)
        apart = " AND ".join("COALESCE(%s, '') <> '%s'" % (TB.ident(mark[0]["name"]), v.replace("'", "''")) for v in sorted({str(says[k]) for k in mark[2]}))
        if mute:
            lines.append("No lo dicen: %s. Entran en la cuenta; díselo al usuario y pregúntale si son de ese día." % ", ".join(mute[:12]))
    if not lists and n > 30:                                # una tabla larga se lee despacio y a ojo se cuelan errores: el resumen, y las listas las saca Jayth
        lines.append("\nPor columnas:\n" + "\n".join("- " + _column(f, [(x.get("data") or {}).get(f["key"]) or {} for _, x in r["rows"]]) for f in fs))
        lines.append("\nLa tabla entera está en el archivo: no la leas, y no nombres ningún documento que no salga aquí. ¿Hay que decir cuáles cumplen algo (vencen entre dos fechas, importe mayor que…)? Pídelo así y sale exacto. " + _lists_hint(r["path"], fs, ctx))
    elif not lists or whole:
        text = "\n" + "\n".join(table(r["rows"], fs))
        if len(text) < left:
            lines.append(text)
        if not many and not bills:
            lines.append("¿Hay que decir cuáles cumplen algo (vencen entre dos fechas, importe mayor que…)? No lo hagas a ojo ni con código. " + _lists_hint(r["path"], fs, ctx))
    elif not many and not bills:
        lines.append("\nCon esto ya puedes contestar al usuario: copia los nombres y las fechas de estas listas, sin quitar ni añadir ninguno.")
    if bills:
        lines.append("\n" + bills)
        ctx.extras["review_lists"] = []                     # lo que vence, sin lo ya pagado, sale de ahí: se le exigía nombrar las de antes de cruzarlas, y alguna estaba pagada
    if rest:
        lines.append("\nFALTAN %d documentos de esa carpeta, que esta herramienta también lee (fotos, notas a mano, correos, Excel…): %s. Antes de seguir, repite esta misma llamada con "
                     "files: [%s]. Los que ya están hechos no se vuelven a leer." % (len(rest), ", ".join(os.path.basename(x) for x in rest[:12]) + ("…" if len(rest) > 12 else ""), json.dumps(folder, ensure_ascii=False)))
    elif many and not bills and r["path"].lower().endswith(".xlsx"):
        said = ask["request"]() if ask.get("request") else ""
        try:                                                # precios, recetas, inventario: lo que el usuario dice que hay que mirar
            named = [p for p in _named_lists(ctx, said, files) if os.path.normcase(os.path.abspath(p)) != os.path.normcase(os.path.abspath(r["path"]))]
        except Exception:
            named = []
        ready = {}
        lines.append("\n" + _rows_hint(ctx, r["path"], fs, many[0], [os.path.basename(x) for x, _ in drop], stands,
                                       ("COALESCE(date(%s || ' 00:00'), '%s') = '%s'" % (TB.ident(day[0]["name"]), day[1], day[1]) if undated else "%s = '%s'" % (TB.ident(day[0]["name"]), day[1])) if day and RV.one_day(said) else apart if mark else "",
                                       named, _asked_book(said, "", {os.path.basename(p).lower() for p in named}, ctx), ready, said))
        # («2 kg» y «500 g» no se pueden sumar con «3»: quedan fuera de las cuentas, y hay que decir de quién son)
        loose = [c["key"] for c in many[0]["columns"] if c.get("loose")]
        every = [i for _, x in r["rows"] for i in ((x.get("data") or {}).get(many[0]["key"]) or {}).get("items") or []]
        # (si todas van en kg, el lector de tablas sí las suma; y «cajas», «sacos» es la columna de la medida, no una cantidad)
        loose = [c for c in loose for v in [[i["cells"].get(c) for i in every]] if not TB.sizes(v)[0] and any(re.search(r"\d|\b(?:medi[ao]|una?|dos|tres|docenas?|half|one|two|dozens?)\b", str(x).lower()) for x in v)]
        apart_ = [(os.path.basename(k), i["v"]) for k, x in r["rows"] if k not in dict(drop) for i in ((x.get("data") or {}).get(many[0]["key"]) or {}).get("items") or []
                  if any(isinstance(i["cells"].get(c), str) and i["cells"][c] and not RV.plain_count(i["cells"][c]) for c in loose)]
        if apart_:
            lines.append("Ojo: estas cantidades llevan su medida y no entran en las sumas ni en los importes: %s%s. Díselo al usuario con el nombre de cada uno." % ("; ".join("%s: %s" % x for x in apart_[:12]), " (y %d más)" % (len(apart_) - 12) if len(apart_) > 12 else ""))
        things = {TB.fold(i["cells"].get(ready["producto"]) or "") for _, x in r["rows"] for i in ((x.get("data") or {}).get(many[0]["key"]) or {}).get("items") or []} if ready else set()
        ctx.extras["cuentas_listas"] = dict(ready, de=os.path.normcase(os.path.abspath(r["path"])), cosas=sorted(x for x in things if len(x) > 2), dicho=False) if ready else None
        doubt = next(((os.path.basename(k), i) for k, x in r["rows"] for i in ((x.get("data") or {}).get(many[0]["key"]) or {}).get("items") or [] if i.get("bad")), None)
        by = next((c for c in many[0]["columns"] if c["type"] == "texto"), None)
        if doubt and by and doubt[1]["cells"].get(by["key"]):   # por una duda en un pedido se quitaba ese producto de todos los demás
            lines.append("Si dejas algo fuera por una duda, que sea solo ese renglón: NOT (archivo = '%s' AND %s = '%s'). Nunca ese %s en todos los documentos." % (
                doubt[0].replace("'", "''"), TB.ident(by["name"]), str(doubt[1]["cells"][by["key"]]).replace("'", "''"), by["name"].lower()))
    return "\n".join(lines)


def written_to(name, path):
    """El archivo en el que de verdad escribe una herramienta: query_tables hace siempre un .xlsx y review_files, un .xlsx o un .csv."""
    base, ext = os.path.splitext(path)
    return base + ".xlsx" if name == "query_tables" and ext.lower() != ".xlsx" or name == "review_files" and ext.lower() not in (".xlsx", ".csv") else path


def left_apart(ctx, said):
    """(el Excel que pide el usuario, [(otro Excel hecho en esta tarea, [sus tablas])]) si algo de lo calculado se ha quedado en un archivo que nadie pidió:
    lo que falta comprar, por ejemplo, que tenía que ir en ese Excel. Lo que ya está también en él no cuenta."""
    from . import tablas as TB, revision as RV
    book = _asked_book(said, "", set(), ctx)
    p, key = ctx.path(book) if book else "", lambda f: os.path.normcase(os.path.abspath(f))
    if not book or not os.path.isfile(p):
        return "", []

    def sheets(f):
        try:
            return [(s, [[str(c) for c in r] for r in TB.table_of(rows)[1]]) for s, rows in TB.grids(f)] if os.path.getsize(f) < 2_000_000 else []
        except (TB.Bad, OSError, ValueError):
            return []
    inside, reviewed, low, out = sheets(p), RV.made(), TB.fold(said), []
    for f in list(ctx.extras.get("tablas") or {}) + list(ctx.extras.get("de_programa") or []):
        if key(f) == key(p) or key(f) in reviewed or not os.path.isfile(f) or TB.fold(os.path.basename(f)) in low or key(f) in [key(x) for x, _ in out]:
            continue
        mine = [(s, rows) for s, rows in sheets(f) if rows]
        if mine and not any(TB.fold(s) == TB.fold(t) or sorted(rows) == sorted(there) for s, rows in mine for t, there in inside):
            base = os.path.splitext(os.path.basename(f))[0]
            known = any(key(f) == key(x) for x in ctx.extras.get("tablas") or {})      # (hecho aquí, la tabla es la hoja; de un archivo con una sola, el archivo)
            out.append((f, [TB.ident(base if len(mine) == 1 and not known else s, (), "t") for s, _ in mine][:4]))
    return (book, out[-3:]) if out else ("", [])


_TO_MAKE = re.compile(r"\b(?:cre|cri|ha[zc]|gener|gere|guard|prepar|dej|pon|escrib|escrev|llam|nombr|export|saca|mak|sav|writ|call|named|put|salv|fa[zci]|cham|fais|enregistr|appel|nomm|erstell|mach|speicher|schreib|namens|scriv|chiam)|作|保存|生成|创建|写")        # (sin acentos)
_TO_READ = re.compile(r"(?:segun|segundo|secondo|selon|laut|according to|based on|compar\w*|conforme|d'apres|usa(?:ndo)?|us(?:e|ing)|le[ea]|read|desde|from|aus)\s+(?:\S+\s+){0,2}$")


# «Crea Cuentas por pagar.xlsx», «haz un Excel llamado Ventas de mayo.xlsx»: el nombre entero, sin comillas, empieza en mayúscula justo detrás de lo que hay que hacer
_BOOK_NAME = re.compile(r"(?i:(?<![^\W_])(?:cre[ae]r?|cr[ée]e[rz]?|criar?|crie|hacer?|haz(?:me)?|gener[ae]r?|prepar[ae]r?|guarda(?:lo|r)?|make|create|save|build|erstelle?|mach|fa[iz]|faça|faites|ponlo|en|in|as|como|als|come|sous)\s+"
                        r"(?:(?:me|it|lo|un[ao]?|el|the|an?|o|um|ein(?:e|en)?|une?|en|to|in)\s+){0,2}(?:(?:(?:nuev[oa]|new)\s+)?(?:excel|archivo|libro|tabla|hoja|documento|file|workbook|spreadsheet|arquivo|planilha|fichier|classeur|datei|cartella)\s+)?"
                        r"(?:(?:llamad[oa]|que se llame|named|called|chamad[oa]|appel[ée]e?|namens|chiamat[oa])\s+)?)(?!(?i:excel|archivo|libro|tabla|hoja|documento|file|workbook|spreadsheet|arquivo|planilha|fichier|classeur|datei|cartella|un[ao]?|an?|the|el)\s)([A-ZÁÉÍÓÚÑÇÀÂÊÔÃÕÄÖÜ][\w-]*(?:[ \t]+(?!(?i:el|los|las|un|una|the|an?|con|with|que|seg[uú]n|llamad[oa]|called|named|excel|informe|archivo)\s)[\w&-]+){1,6}\.xlsx)(?!\w)")


_ONLY_A_DRAFT = re.compile(r"[\W_]*(?:temp|tmp|temporal|temporary|temporario|temporaire|temporar|temporaneo|provisional|borrador|draft|rascunho|brouillon|entwurf|bozza|final|completo|nuevo|new|v?\d{1,2}|下書き|草稿|临时|最终)[\W_]*")


def as_asked(name, args, ctx):
    """(argumentos, aviso): un modelo pequeño guarda en «Produccion_temp.xlsx» lo que el usuario pide en Produccion.xlsx, y pasarlo de uno a otro es repetir
    el paso entero: diez minutos sin gráfica. Va directo al que pide; y si luego nombra el otro, es ese."""
    from .tablas import fold
    key, was = lambda f: os.path.normcase(os.path.abspath(ctx.path(str(f)))), ctx.extras.setdefault("renombrados", {})
    if was:
        as_is = lambda v: was[key(v)] if isinstance(v, str) and v.strip() and key(v) in was and not os.path.exists(ctx.path(v)) else v
        args = {k: as_is(v) if k == "path" else [as_is(x) for x in v] if k == "files" and isinstance(v, list) else v for k, v in args.items()}
    said = (ctx.extras.get("ask") or {}).get("request")
    if name != "query_tables" or not said or not isinstance(args.get("path"), str) or not args["path"].strip():
        return args, ""
    out = written_to(name, ctx.path(args["path"]))
    stem = lambda f: fold(os.path.splitext(os.path.basename(f))[0])
    names, new = _asked_books(said(), set(), ctx)
    if os.path.exists(out) or any(stem(n) == stem(out) for n in names):
        return args, ""
    for n in new:
        if stem(out).startswith(stem(n)) and _ONLY_A_DRAFT.fullmatch(stem(out)[len(stem(n)):]):
            was[key(args["path"])] = was[key(out)] = os.path.join(os.path.dirname(args["path"]), n)
            return dict(args, path=was[key(out)]), "\n[Nota de Jayth: el usuario pide %s, así que está guardado con ese nombre, no como %s.]" % (n, os.path.basename(out))
    return args, ""


_ASKED_EXT = "(?:xlsx|docx|pptx|pdf|csv|txt|md|html)"
_ASKED_NAME = re.compile(_BOOK_NAME.pattern.replace(r"\.xlsx", r"\." + _ASKED_EXT))
_NOT_MADE = re.compile(r"(?:\b(?:no|not|don'?t|nunca|never|sin|without|nao|sem|nicht|ohne|ne|sans|non|senza)\b[^,.;:]{0,20}|\b(?:si|if|wenn|falls|cuando|when)\b(?!\s*[,.])[^.;:]*)$")      # («si falta algo, crea…»: puede no hacer falta)
# el verbo no es un encargo: «cómo crear…», «un script que genere…», «mi compañero va a crear…», «ayer pude crear…»
_OTHERS = re.compile(r"\b(?:como|how|wie|comment|va|van|iba|pude|pudo|podia|logre|intente|quise|ayer|will|going to|tried to|could|was able to|yesterday)\b[^,.;:]{0,25}$|"
                     r"(?<!quiero )(?<!quisiera )(?<!necesito )(?<!gustaria )(?<!pido )(?<!quero )(?<!preciso )(?<!veux )(?<!voudrais )(?<!voglio )(?<!vorrei )\b(?:que|that|which|qui|che)\s+(?:\w+\s+){0,2}$|"
                     r"\b(?:script|programa|program|funcion|function|macro|boton|button|aplicacion|app|sistema|codigo|code|clase|class)\b(?:(?!\b(?:y|and|e|und|et|luego|then)\b)[^,.;:]){0,40}$")
_TO_CREATE = re.compile(r"(?<![^\W_])(?:cre(?:a|e|ar|ame|amos|ate|es|er|ez|i|ia|ie|are)|cri(?:a|e|ar)|ha(?:z|zme|cer|gas)|gener(?:a|e|ar|ame|ate|er|ez|are)|ger(?:a|e|ar)|prepar(?:a|e|ar|ame|er|ez|are)|guarda(?:lo|la|los|r|me)?|"
                        r"dej(?:a|ame|alo|ar)|pon(?:lo|me|er)?|escrib(?:e|eme|ir)|export(?:a|ar)|make|save|write|put|build|salv(?:a|e|ar)|fa(?:ca|z|zer|is|ites|ire|i)|enregistre[rz]?|erstelle?n?|mache?n?|speicher[en]*|schreibe?n?|scriv(?:i|ere))(?![^\W_])")
_ABOUT = re.compile(r"(?<![^\W_])(?:de|del|of|from|segun|sobre|about|con|with|von|vom|aus|mit|du|des|do|da|dos|das|di|dal|della|avec|com|que|that|para|for|like|igual)(?![^\W_])")
_CALLED = re.compile(r"(?<![^\W_])(?:llamad[oa]s?|named|called|chamad[oa]|appelee?|namens|chiamat[oa]|en|como|in|as|into|em|dans|als|come)\s+(?:(?:el|un|an?|the|archivo|file|documento|document|excel|word)\s+)*[«\"“'`]?$")


def names_in(ctx, limit=5000):
    """Los nombres (en minúsculas) de los archivos de la carpeta de trabajo. None si es enorme: mejor callar que decir que falta algo que quizá está."""
    have, n = set(), 0
    for root, dirs, files in os.walk(getattr(ctx, "workspace", "") or "."):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".")]
        have.update(f.lower() for f in files)
        n += len(files)
        if n > limit:
            return None
    return have


def told_path(name, seen):
    """¿Sale en `seen` (lo que han devuelto las herramientas) la ruta entera de un archivo con ese nombre, y existe?"""
    return any(os.path.isfile(m) for m in re.findall(r"(?:[A-Za-z]:[\\/]|(?<![\w/.])/)[^\n\"*?<>|]{0,200}?%s" % re.escape(name), seen or ""))


def asked_missing(said, ctx, seen=""):
    """Los archivos que el usuario pide crear en su mensaje y que no están: ni en la carpeta de trabajo, ni en el escritorio, documentos o descargas, ni en
    una ruta de las que salen en `seen` (lo que han devuelto las herramientas)."""
    from .tablas import fold
    want = []
    for n, start, whole in _named_files(said, _ASKED_EXT):             # («haz un resumen de Contrato.docx» no pide crear Contrato.docx)
        before = fold(re.split(r"[:;!?。]\s|\.\s|\n", said[max(0, start - 160):start])[-1]) + " "
        verb = [v for v in _TO_CREATE.finditer(before)][-1:]
        gap = before[verb[0].end():] if verb else ""
        if verb and whole and not _OTHERS.search(before[:verb[0].start()]) and not _NOT_MADE.search(before[:verb[0].start()]) and (not _ABOUT.search(gap) or _CALLED.search(gap)) and n not in want and not os.path.isfile(ctx.path(n)):
            want.append(n)
    have = names_in(ctx) if want else None
    if have is None:
        return []
    home = os.path.expanduser("~")
    for d in [os.path.join(h, x) for h in (home, os.path.join(home, "OneDrive")) for x in ("Desktop", "Escritorio", "Documents", "Documentos", "Downloads", "Descargas")]:
        try:
            have.update(f.lower() for f in os.listdir(d))
        except OSError:
            pass
    return [w for w in want if w.lower() not in have and not told_path(w, seen)]


def _named_files(said, ext="xlsx"):
    """[(nombre, dónde empieza, si es seguro que está entero)] de los archivos con esa extensión que nombra el usuario, sin los que van con su carpeta delante."""
    out = []
    # entre comillas, el nombre entero; sin ellas, la palabra (si la de delante va en mayúscula a mitad de frase, «crea Producción mañana.xlsx», no se sabe entero)
    full = {m.end(1): m for m in (_BOOK_NAME if ext == "xlsx" else _ASKED_NAME).finditer(said or "")}
    for m in re.finditer(r"(?<=[«\"“'`])[^«»\"“”'`\n/\\]{1,80}\.%s(?=[»\"”'`])|(?<![\w/\\.])\w[\w-]*\.%s(?!\w)" % (ext, ext), said or ""):
        n, start = (full[m.end()].group(1), full[m.end()].start(1)) if m.end() in full else (m.group(), m.start())
        half = n[0].islower() and re.search(r"\w\W+[A-ZÁÉÍÓÚÑÇ][\w-]*(?: [\w-]+){0,3} $", said[max(0, m.start() - 60):m.start()])
        out.append((n, start, not half))
    return out


def _asked_books(said, taken, ctx):
    """(todos los Excel que nombra el usuario, los que pide crear y que aún no existen o ya se han hecho aquí)."""
    from . import tablas as TB
    names, new = [], []
    for n, start, whole in _named_files(said):
        before = TB.fold(re.split(r"[.:;!?。]\s|\n", said[max(0, start - 90):start])[-1]) + " "
        names.append(n)
        if not whole:
            continue
        if n.lower() not in taken and _TO_MAKE.search(before) and not _TO_READ.search(before) and (
                not os.path.isfile(ctx.path(n)) or os.path.normcase(os.path.abspath(ctx.path(n))) in (ctx.extras.get("tablas") or {})):       # («según Precios.xlsx» es para leer)
            new.append(n)
    return names, new


def _asked_book(said, out, taken, ctx):
    """El Excel que el usuario pide crear en su mensaje y que aún no existe (o que ya se ha hecho aquí), si no es el que se está haciendo."""
    from . import tablas as TB
    names, new = _asked_books(said, taken, ctx)
    mine = TB.fold(os.path.basename(out or ""))
    return "" if not new or mine and any((" " + mine).endswith(" " + TB.fold(n)) for n in names) else new[0]


@tool("query_tables", "write",
      "Hace cuentas exactas con tablas de Excel o CSV: sumar, agrupar, contar y cruzar varias (total por cliente con la lista de precios, lo que falta según el "
      "inventario…). Tú escribes la consulta SQL (SQLite); los datos salen de los archivos: no los copies a mano ni los sumes tú. Cada resultado queda en una hoja "
      "del mismo Excel y las consultas siguientes pueden usarlo como tabla. Sin queries, dice qué tablas y columnas hay.",
      {"files": L("Los Excel o CSV que hacen falta"),
       "queries": {"type": "array", "description": "Una por hoja, en orden", "items": {"type": "object", "properties": {
           "sheet": S("Nombre de la hoja"), "sql": S("Un SELECT. Pon alias claros con AS: serán las cabeceras")}, "required": ["sheet", "sql"]}},
       "path": S("Excel a crear con todas las hojas (.xlsx)")},
      ["files"])
def query_tables(a, ctx):
    """(Ver tablas.py.)"""
    from . import tablas as TB, revision as RV, office
    given = [a["files"]] if isinstance(a.get("files"), str) else list(a.get("files") or [])
    kept = ctx.extras.setdefault("tablas", {})              # {excel hecho aquí: (firma, [(hoja, cabeceras, filas)])}: otra llamada le añade hojas
    key = lambda p: os.path.normcase(os.path.abspath(p))
    sig = lambda p: (os.path.getsize(p), os.stat(p).st_mtime_ns) if os.path.isfile(p) else None
    qs = a.get("queries") or []
    if isinstance(qs, str):
        try:
            qs = json.loads(qs)
        except ValueError:
            qs = [qs]
    qs = [{"sheet": k, "sql": v} for k, v in qs.items()] if isinstance(qs, dict) and "sql" not in qs else [qs] if isinstance(qs, dict) else qs
    qs = [(str(q.get("sheet") or q.get("name") or ""), str(q.get("sql") or q.get("query") or "")) if isinstance(q, dict) else ("", str(q)) for q in qs]
    out = ctx.path(a["path"]) if a.get("path") else ""
    if out and os.path.splitext(out)[1].lower() != ".xlsx":
        out = os.path.splitext(out)[0] + ".xlsx"
    ready, good, need, about = ctx.extras.get("cuentas_listas"), [], set(), []
    said = ((ctx.extras or {}).get("ask") or {}).get("request")
    if ready and os.path.isfile(ready["de"]):               # las que ya hizo Jayth: solo hay que guardarlas
        where, stem = lambda w: ctx.path(str(w).strip()), lambda p: TB.ident(os.path.splitext(os.path.basename(p))[0], (), "t")
        inside = lambda k: {TB.ident(s[0], (), "t") for s in kept[k][1]} - {TB.ident(x, (), "t") for x in ctx.extras.get("tablas_mal") or ()} if k in kept and sig(k) == kept[k][0] else set()
        ours, src = {TB.ident(s, (), "t") for s, _ in ready["cuentas"]}, {key(p) for p in ready["archivos"]} | {ready["de"]}
        given = [w for w in given if os.path.exists(where(w)) or stem(where(w)) not in ours]      # («files: ["pendientes"]»: no es un archivo, es la cuenta)
        there = [where(w) for w in given if os.path.isfile(where(w))]
        theirs = {x for p in there if key(p) not in src and key(p) != key(out or "?") for x in {stem(p)} | inside(key(p))}
        qs, good, need, uses, about = _use_ready(ready, [(s, TB.undash(q, ours)) for s, q in qs], theirs, (inside(key(out)) if out else set()) | {stem(p) for p in there if key(p) in src and key(p) != ready["de"]}, said() if said else "")
        given += [w for w in ready["llamada"]["files"] if uses and key(ctx.path(w)) not in {key(ctx.path(str(g).strip())) for g in given}]
    gone = []
    if out and os.path.isfile(out) and key(out) not in kept and qs:
        gone = _adopt(out, said() if said else "", ctx)
        asked = {TB.sheet_name(s, set()).lower() for s, _ in qs if s}
        if key(out) in [key(ctx.path(str(w).strip())) for w in given] and any(s[0].lower() in asked for s in kept.get(key(out), ("", ()))[1]):
            kept.pop(key(out))                              # (añadir una hoja a un Excel con lo que él mismo tiene, sí; cambiarle los datos de los que sale, no)
    made = {p: sheets for p, (s, sheets) in kept.items() if sig(p) == s}      # si el usuario lo ha cambiado o lo ha borrado, vale lo suyo
    formulas = ctx.extras.get("con_formulas") or {}         # {excel: sus hojas con fórmulas sin calcular}
    files, first = [], []
    for w in given:
        p = ctx.path(str(w).strip())
        if key(p) in made and not formulas.get(key(p)):                                  # lo hizo otra llamada: ya está en memoria
            first.append(key(p))
            continue
        got = [p] if os.path.isfile(p) else [f for f in RV.find_files([w], ctx.path) if f.lower().endswith(TB.EXTS)]
        if not got:
            raise missing(p, ctx)
        files += [f for f in got if f not in files]
    if out and key(out) in map(key, files):
        raise ToolError("path no puede ser uno de los archivos de los que salen los datos: pon otro nombre.")
    if out and key(out) in kept and key(out) not in made and os.path.isfile(out):
        raise ToolError("%s ha cambiado desde que lo creaste (lo ha tocado el usuario): pon otro nombre en path para no pisar sus cambios." % os.path.basename(out))
    # al corregir una hoja, las que salieron de ella se rehacen: si no, «Falta» seguía con las unidades de antes
    sqls, autos = ctx.extras.setdefault("tablas_sql", {}), ctx.extras.setdefault("tablas_auto", {})      # {(excel, hoja): (nombre entero, consulta, archivos)}, {(excel, hoja): de cuál sale}
    name_of, short, redone, extra, stale = lambda s: TB.ident(s, (), "t"), lambda s: TB.sheet_name(s, set()).lower(), [], set(), []
    reads = lambda sql: {m.group(1) for m in TB.tables_in(TB.fold(re.sub(r"'[^']*'", " ", sql)))}
    asked = {name_of(s) for s, _ in qs if s}
    if out and key(out) in made:
        now = {name_of(s) for s, _ in qs if s and short(s) in {x[0].lower() for x in made[key(out)]}}
        mine, more = [(s[0].lower(),) + sqls[key(out), s[0].lower()] for s in made[key(out)] if (key(out), s[0].lower()) in sqls], True
        while more:                                         # también las que salen de una que sale de ella
            more = [x for x in mine if name_of(x[1]) not in now | asked and (reads(x[2]) & now)]
            now |= {name_of(x[1]) for x in more}
        again = [x for x in mine if name_of(x[1]) in now - asked]
        for s, name, sql, src in again:
            if (key(out), s) in autos:                      # un total que añadió Jayth: solo si otra lo usa (si no, sale solo después)
                if not any(name_of(name) in reads(q) for q in [q for _, q in qs] + [x[2] for x in again if x[0] != s]):
                    continue
                extra.add(name)
            else:
                redone.append(name)
            qs.append((name, sql))
            files += [f for f in src if f not in files and os.path.isfile(f)]
        for (k, _), (name, sql, _) in sqls.items():         # y las de otro Excel no se tocan, pero se dice
            if k != key(out) and k in made and reads(sql) & now - {name_of(s[0]) for s in made[k]}:
                stale.append(("«%s» de %s" % (name, os.path.basename(os.path.realpath(k))), reads(sql) & now))      # (con sus mayúsculas: «k» va en minúsculas en Windows)
    order, left = [], list(qs)                              # cada una, después de las que usa
    while left:
        q = next((q for q in left if not any(x is not q and x[0] and name_of(x[0]) in reads(q[1]) for x in left)), left[0])
        order.append(q)
        left = [x for x in left if x is not q]
    qs = order
    if ready and ready["de"] in first + [key(f) for f in files]:        # ya está con las tablas: no hay que decirle nada más
        ready["dicho"] = True
    # las hojas de los libros que pide, luego las del que está ampliando y luego las demás, las últimas primero: dos libros pueden tener un «Resumen»
    before = [(sqls.get((k, s[0].lower())) or s)[:1] + tuple(s[1:]) for k in dict.fromkeys(first + [key(out)] * bool(out) + list(made)[::-1]) for s in made.get(k, ()) if s[0].lower() not in formulas.get(k, ())]
    if need:                                                # una tabla ya hecha que solo se usa para otra
        try:
            db, got, _ = TB.run(ready["archivos"], good, stop=ctx.stop)
            db.close()
            before += [x for x in got if TB.ident(x[0], (), "t") in need]
        except (TB.Bad, OSError, ValueError):
            pass
    if not files and not before:
        raise ToolError("Falta de qué archivos salen los datos: files=[…].")
    known = {name_of(s[0]) for s in before} | {TB.ident(os.path.splitext(os.path.basename(f))[0], (), "t") for f in files}
    for k in first:                                         # «FROM compras», con la hoja «Falta» dentro de Compras.xlsx, que está hecho aquí
        base, inside = TB.ident(os.path.splitext(os.path.basename(k))[0], (), "t"), [(sqls.get((k, s[0].lower())) or s)[0] for s in made[k]]
        if len(inside) == 1 and base not in known:
            rx = r'(?i)(\b(?:from|join)\s+)"?%s"?(?![\w.])(\s+(?:as\s+)?(?!(?:%s)\b)\w+)?' % (re.escape(base), TB._AFTER)
            qs = [(s, re.sub(rx, lambda m: m.group(1) + name_of(inside[0]) + (m.group(2) or " AS " + base), q)) for s, q in qs]
    bad, said_no, waiting = ctx.extras.setdefault("consultas_malas", {}), {}, ctx.extras.setdefault("cuentas_pendientes", {})
    bare = lambda q: re.sub(r"\s+", " ", q or "").strip().lower()

    def pending(failed, done=(), wrong=()):
        """Apunta las que no han salido, hasta que salgan: si no, la tarea terminaba sin ellas y sin decirlo."""
        was = dict(qs)
        for s in done:                                      # la misma, o la misma cuenta con otro nombre
            ws = set(re.findall(r"\w+", bare(was.get(s))))
            for x in [x for x, (_, q) in waiting.items() if name_of(x) == name_of(s) or {w for w in TB._words(x) if len(w) > 3} & set(TB._words(s))
                      or q and len(ws & set(re.findall(r"\w+", q))) > 0.5 * len(ws | set(re.findall(r"\w+", q)))]:
                waiting.pop(x)
        # (si esa hoja ya estaba hecha y bien, sigue estando: no hay ninguna cuenta sin salir)
        have = {name_of(x[0]) for x in made.get(key(out), ()) if x[2]} - {name_of(x) for x in ctx.extras.get("tablas_mal") or ()} if out else set()
        waiting.update({s: (why, bare(was.get(s))) for s, why in failed if s not in extra and name_of(s) not in have})
        waiting.update({s: ("hay que repetirla con la condición cambiada", bare(was.get(s))) for s in sorted(wrong)})
        for s, _ in failed:
            q = bare(was.get(s))
            bad[q] = bad.get(q, 0) + 1
            said_no[s] = "es la misma consulta que ya falló y volverá a dar lo mismo: cámbiala. " if q and bad[q] > 1 else ""
        ctx.extras["cuentas_sin_salir"] = [(s, why) for s, (why, _) in waiting.items()]
    try:
        said = ((ctx.extras or {}).get("ask") or {}).get("request")
        due = {c for p in files for c in RV.due_columns(p)} | {tr("Para cuándo")} if said and RV.one_day(said()) else ()
        flags = {c for p in files for c in RV.day_flags(p)} if due else ()
        read = ctx.extras.setdefault("tablas_leidas", {})       # {tabla: archivo} de otras llamadas: si la nombra sin dar su archivo, se sabe cuál es
        # (al final, las ya hechas con las que comparar: si la hoja lee de la suya y la filtra o la ordena, sabe lo que hace)
        db, res, notes = TB.run(files, qs, before, ctx.stop, due, {t: p for t, p in read.items() if os.path.isfile(p)},
                               [s for s in made.get(key(out), ()) if (key(out), s[0].lower()) not in autos] if out else (), ctx.extras.get("tablas_mal"), RV.today(said()) if said else None, flags,
                               [g for g in good if not any(g[1] in q or TB.ident(g[0], (), "t") in {TB.ident(m.group(1), (), "t") for m in TB.tables_in(q)} for s, q in qs if s == g[0])])
        notes = about + notes
        ctx.extras.setdefault("importes", set()).update(TB.amounts(res))
        off = ctx.extras.setdefault("tablas_mal", {})           # las que han quedado por repetir, también para las próximas llamadas
        for s, _, _ in res:
            off.pop(s, None)
        off.update({s: db.why_wrong.get(s) or "cuenta lo que no debe" for s in db.wrong})
        for t, x in db.tables.items():
            if x.get("path"):
                read[t] = x["path"]
    except TB.Bad as e:
        pending(getattr(e, "failed", ()))
        raise ToolError(("Ojo: «%s» es la misma consulta que ya falló: cámbiala.\n" % next(s for s in said_no if said_no[s]) if any(said_no.values()) else "") + str(e))
    db.failed = [x for x in db.failed if x[0] not in extra]
    # lo que el modelo ya tiene delante no se le repite: en un equipo sin gráfica, releer las mismas tablas en cada intento eran diez minutos
    seen = ctx.extras.get("shown") or (lambda s: False)
    tables = db.describe(most=4000) if db.failed else ""
    if tables:
        new = [x for x in tables.split("\n") if not seen(x)]
        tables = "Tablas que hay:\n" + tables if len(new) == len(tables.split("\n")) else "Las tablas son las de antes%s" % (", y además:\n" + "\n".join(new) if new else ".")
    pending(db.failed, [s for s, _, _ in res if s not in db.wrong], db.wrong)
    mine = [n for n, t in db.tables.items() if not t["from"]]
    db.close()
    if not qs:
        return "\n".join(["Tablas que hay (escribe los nombres así, sin acentos):", db.describe(most=room(ctx) - 600)] + db.notes + [
            "Ahora llama otra vez con queries: una consulta por hoja, y path con el Excel a crear."])
    if ctx.stop.is_set():
        raise ToolError("Cancelado por el usuario.")
    lines, again = [], False
    if out:
        old = [s for s in made.get(key(out), []) if autos.get((key(out), s[0].lower())) not in [r[0] for r in res]]      # (los totales que añadió Jayth a una hoja que ahora cambia)
        for s, sql in qs + [(n, x[1]) for n, x in db.extra.items()]:
            if s not in [x[0] for x in db.failed]:
                sqls[key(out), short(s)] = (s, sql, list(files))
            if s not in extra:                              # (si la pide el modelo con ese nombre, ya es suya)
                autos.pop((key(out), short(s)), None)
        autos.update({(key(out), short(n)): x[0] for n, x in db.extra.items()})
        names, sheets = set(), []
        for s in res:                                       # la misma hoja pedida otra vez es que la ha corregido
            sheets.append((TB.sheet_name(s[0], names),) + s[1:])
            names.add(sheets[-1][0].lower())
        had = {s[0].lower(): (list(s[1]), [list(r) for r in s[2]]) for s in old}
        again = os.path.exists(out) and bool(sheets) and not db.failed and not db.wrong and all(had.get(s[0].lower()) == (list(s[1]), [list(r) for r in s[2]]) for s in sheets)
        sheets = [next((n for n in sheets if n[0].lower() == s[0].lower()), s) for s in old] + [s for s in sheets if s[0].lower() not in {o[0].lower() for o in old}]
        existed = os.path.exists(out)
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        try:
            raw = office.raw_sheets(out) if old and existed else {}      # las que no cambian se quedan como estaban, con sus formatos y sus fórmulas
            office.write_sheets(out, [(n, [h] + [[TB.cell(c) for c in r] for r in rows]) for n, h, rows in sheets], os.path.splitext(os.path.basename(out))[0],
                                {n: raw[n] for n, _, _ in sheets if n in raw and n.lower() not in names})
        except PermissionError:
            raise ToolError("No se puede escribir %s: ¿está abierto en Excel? Ciérralo o usa otro nombre." % out)
        kept.pop(key(out), None)                            # (la última, al final)
        if formulas.get(key(out)):
            formulas[key(out)] = {n for n in formulas[key(out)] if n not in names}
        kept[key(out)] = (sig(out), sheets)
        lines.append("%s el documento Excel %s (%s). Hojas: %s." % ("Actualizado" if old else "Reemplazado" if existed else "Creado", out, _human(os.path.getsize(out)),
                                                                     ", ".join("%s (%d filas)" % (n, len(rows)) for n, _, rows in sheets)))
        if gone:
            lines[-1] += " Se ha hecho de nuevo: ya no tiene las hojas de antes (%s)." % ", ".join("«%s»" % n for n in gone[:12])
    if redone:
        lines.append("%s se ha%s vuelto a calcular, porque sale%s de lo que acabas de cambiar." % (", ".join("«%s»" % x for x in redone), "n" * (len(redone) > 1), "n" * (len(redone) > 1)))
    was = {name_of(s[0]): (list(s[1]), [list(r) for r in s[2]]) for s in made.get(key(out), ())} if stale else {}
    new = {name_of(s): was.get(name_of(s)) != (list(heads), [list(r) for r in rows]) for s, heads, rows in res} if stale else {}
    stale = [x for x, froms in stale if any(new.get(f, True) for f in froms)]      # (volver a poner las mismas hojas para añadir otra no cambia nada)
    if stale:
        notes = ["En %s, ojo: sale de lo que acabas de cambiar y sigue con las cifras de antes. Vuelve a hacerla." % x for x in stale] + notes
    lines += notes
    coin = "Si los archivos no dicen la moneda, no pongas ninguna (ni € ni $)."
    if any(re.search(r"precio|importe|tarifa|prices?\b|prix|preis|prezz|preco|価格|价格", c) for t in db.tables.values() for c in t["cols"]) and not seen(coin):
        lines.append(coin)                                  # a una panadería de Colombia le ponía los totales en euros
    left = room(ctx) - sum(map(len, lines)) - 300
    for i, (name, heads, rows) in enumerate(res):
        if name in db.wrong:                                # ni leerla: hay que repetirla
            lines.append("\n%s: no vale así, repítela." % name)
            continue
        body = ["\n%s: %d filas" % (name or "Consulta %d" % (i + 1), len(rows)), " | ".join(heads)]
        share, size = max(400, left // (len(res) - i)), sum(map(len, body))
        for r in rows:
            line = " | ".join("" if v is None else str(v)[:120] for v in r)
            if size + len(line) > share:
                body.append("… (el resto está en su hoja)" if out else "… (hay más: pide menos filas, o pon path para tenerlas en un Excel)")
                break
            body.append(line)
            size += len(line) + 1
        if len(rows) > 3 and seen("\n".join(body).strip()):
            lines.append("\n%s: %d filas, igual que antes (las tienes más arriba)." % (name or "Consulta %d" % (i + 1), len(rows)))
            continue
        left -= size
        lines += body
    if db.failed:                                           # lo que salió ya está hecho: que no tenga que escribirlo todo otra vez
        lines.append("\nNO HAN SALIDO %d de %d:\n%s\n%s\n%s" % (len(db.failed), len(qs), "\n".join("- «%s»: %s%s" % (s, said_no[s], why) for s, why in db.failed), tables,
                     ("Llama otra vez con el mismo path y solo esas consultas, corregidas: las demás hojas ya están hechas y se quedan." if out and not db.wrong else
                                                                     "Llama otra vez con esas consultas, corregidas, y con %s, cambiadas como dice arriba." % ", ".join("«%s»" % x for x in sorted(db.wrong)) if db.wrong else "Repite solo esas, corregidas.")))
    elif db.wrong:
        lines.append("\nRepite %s con la condición cambiada como dice arriba." % ", ".join("«%s»" % x for x in sorted(db.wrong)))
    else:
        lines.append(("\nLas cuentas están bien hechas, pero antes de usarlas arregla lo de arriba." if any(n.startswith("En «") for n in notes) else
                  "\nLas cifras son exactas y todo esto ya estaba hecho en %s: no ha cambiado nada, no lo repitas. Si no te queda nada más por hacer, escribe ya tu respuesta final al usuario." % os.path.basename(out) if again else
                  "\nEstas cifras ya son exactas: cópialas tal cual, sin rehacer la cuenta.") + ("" if out else " No se ha creado ningún archivo: para eso, pon path."))
        book = _asked_book(said() if said else "", out, {os.path.basename(f).lower() for f in files}, ctx)
        there = bool(book) and os.path.isfile(ctx.path(book))
        full = [TB.ident(n, (), "t") for n, _, rows in res if rows and n not in extra]
        if there and out and full and key(out) not in ctx.extras.setdefault("aparte", set()):      # lo que falta comprar, en un archivo que nadie pidió: se dice una vez
            ctx.extras["aparte"].add(key(out))
            lines.append("El usuario pide %s, y esto ha quedado aparte, en %s. Si es parte de lo que quiere ahí, pásalo sin copiarlo a mano: query_tables con path=\"%s\" y una consulta por hoja: SELECT * FROM %s (las que ya tiene se quedan)." % (
                book, os.path.basename(out), book, "; SELECT * FROM ".join(full[:6])))
        elif book and mine and not there:                   # copiarlas luego a mano en otro documento costaba minutos, y se quedaba alguna fuera
            lines.append("El usuario pide %s: en la próxima llamada pon path=\"%s\" y todas las hojas que quiere quedarán en él. Las que ya tienes hechas se pasan sin copiarlas a mano, "
                         "con una consulta por hoja: SELECT * FROM %s%s." % (book, book, mine[-1], " (y otra igual para %s)" % ", ".join(mine[-7:-1]) if len(mine) > 1 else ""))
    return "\n".join(lines)


@tool("view_image", "read", "Mira una imagen del disco (png, jpg, webp, bmp, svg…). Si el modelo no ve imágenes, devuelve el texto que haya en ella.",
      {"path": S("Ruta de la imagen")}, ["path"], parallel=True)
def view_image(a, ctx):
    p = ctx.path(a["path"])
    if not os.path.isfile(p):
        raise missing(p, ctx)
    name, size = os.path.basename(p), os.path.getsize(p)
    if os.path.splitext(p)[1].lower() == ".pdf":
        return read_document({"path": p, "images": True}, ctx)
    if (ctx.extras or {}).get("vision") is False:
        from . import lectura
        got = lectura.ocr_images([p], ctx.stop)
        if got and got[0]:
            return "[%s · texto leído de la imagen, porque el modelo activo no ve imágenes]\n%s" % (name, got[0])
        raise ToolError("El modelo activo no ve imágenes y en %s no se ha encontrado texto. %s" % (name, lectura.ocr_help() if not got else ""))
    with open(p, "rb") as f:
        data = f.read()
    big = len(data) > VIEW_MAX or _too_wide(data)
    if big or not image_mime(data):                          # enorme, o bmp, tiff, ico, svg…: los modelos solo admiten png, jpg, gif y webp
        data = to_png(data, 2576 if big else 0)
        if not data:
            raise ToolError("No puedo abrir %s como imagen (formatos admitidos: png, jpg, gif, webp, bmp, tiff, ico, svg)." % name)
    return {"text": "Imagen %s (%s)" % (name, _human(size)), "image": data}


VIEW_MAX = 4_500_000          # más pesada se reduce: varios servicios rechazan la petición entera con una imagen de 5 MB o más


def image_mime(data, name=None):
    """Tipo de una imagen por sus primeros bytes ('' si no es png, jpg, gif ni webp). Con `name`, si no se reconoce se
    supone por la extensión. Un servicio por API rechaza la petición entera si el tipo declarado no es el del contenido
    (un .gif guardado con nombre .png), y como las imágenes se reenvían en cada paso la conversación quedaba bloqueada."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if name is None:
        return ""
    ext = os.path.splitext(name)[1].lower()
    return {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}.get(ext, "image/png")


def to_png(data, most=0):
    """Convierte a PNG una imagen en otro formato (b'' si no se puede leer). Con `most`, reducida a ese lado como mucho; si aun así pesa
    demasiado (una foto), en JPG."""
    try:
        from PySide6.QtGui import QImageReader
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
        src = QBuffer()
        src.setData(QByteArray(data))
        src.open(QIODevice.ReadOnly)
        r = QImageReader(src)
        r.setDecideFormatFromContent(True)
        r.setAutoTransform(True)
        size = r.size()
        if most and size.isValid() and max(size.width(), size.height()) > most:
            r.setScaledSize(size.scaled(most, most, Qt.KeepAspectRatio))
        img = r.read()
        if img.isNull():
            return b""
        for kind, quality in (("PNG", -1), ("JPG", 88)):
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QIODevice.WriteOnly)
            img.save(buf, kind, quality)
            if not most or len(ba) <= VIEW_MAX:
                break
        return bytes(ba)
    except Exception:
        return b""


def _too_wide(data):
    """¿Tiene algún lado de más de 7.800 píxeles? (varios servicios no admiten más de 8.000)"""
    try:
        from PySide6.QtGui import QImageReader
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        b = QBuffer()
        b.setData(QByteArray(data))
        b.open(QIODevice.ReadOnly)
        s = QImageReader(b).size()
        return s.isValid() and max(s.width(), s.height()) > 7800
    except Exception:
        return False


@tool("generate_image", "write",
      "Crea en este equipo una imagen (foto, ilustración, logotipo, icono, fondo…) a partir de una descripción, o modifica "
      "una existente (reference). Describe con detalle qué se ve, el estilo, la luz, los colores y el encuadre; el texto que "
      "deba aparecer, entre comillas. Una por llamada; tarda de segundos a minutos según el equipo. La ves tú (si tienes "
      "visión) y el usuario en el chat: compruébala y repite si no encaja.",
      {"prompt": S("Descripción detallada (mejor en inglés)"),
       "path": S("Archivo .png donde guardarla (opcional; por defecto en «imagenes»)"),
       "aspect": S("square (por defecto), landscape (16:9), portrait (9:16), wide (3:2) o tall (2:3)"),
       "width": I("Ancho, solo para una proporción especial: el tamaño lo elige el usuario en Ajustes"),
       "height": I("Alto (ver width)"),
       "seed": I("Semilla de otra imagen, para repetirla con pequeños cambios"),
       "reference": S("Imagen que modificar o usar de referencia")}, ["prompt"])
def generate_image(a, ctx):
    from . import imagegen as IG, core
    cfg = core.SET.snapshot()
    prompt = re.sub(r"\s+", " ", str(a.get("prompt") or "")).strip()
    if not prompt:
        raise ToolError("Falta la descripción de la imagen (prompt).")
    if not IG.available():
        raise ToolError("El generador de imágenes de Jayth no está disponible en este sistema (%s). Dile al usuario que, de momento, "
                        "no se pueden crear imágenes aquí." % osys.os_label())
    m = IG.model(cfg)
    st = IG.status(cfg)
    if not st["ready"]:
        if IG.installing():
            raise ToolError("El generador de imágenes se está instalando ahora (el usuario ve el avance en el chat). Espera a que el "
                            "usuario te diga que terminó; mientras, sigue con el resto de la tarea.", ui={"image_setup": m["id"]})
        raise ToolError("El generador de imágenes todavía no está instalado en este equipo (hace falta descargar %s una sola vez). "
                        "El usuario ya ve en el chat un botón para instalarlo: no lo intentes de nuevo hasta que te diga que está listo; "
                        "mientras, sigue con el resto de la tarea o explícale que hace falta." % _human(st["need"]),
                        ui={"image_setup": m["id"]})
    out = ctx.path(a["path"]) if a.get("path") else IG.default_path(cfg, ctx.workspace, prompt)
    if os.path.splitext(out)[1].lower() != ".png":
        out = os.path.splitext(out)[0] + ".png"
    refs = [ctx.path(a["reference"])] if a.get("reference") else []
    cid = ctx.call_id
    existed = os.path.exists(out)

    def prog(info):
        if cid:
            PROGRESS[cid] = info
    try:
        r = IG.generate(cfg, prompt, out, aspect=a.get("aspect") or "", width=a.get("width") or 0, height=a.get("height") or 0,
                        seed=a.get("seed"), refs=refs, progress=prog, stop=ctx.stop)
    except IG.Cancelled:
        raise ToolError("Cancelado por el usuario.")
    except IG.NotInstalled:
        raise ToolError("Faltan archivos del generador de imágenes. El usuario ve en el chat un botón para instalarlos.", ui={"image_setup": m["id"]})
    except RuntimeError as e:
        raise ToolError(str(e))
    finally:
        PROGRESS.pop(cid, None)
    with open(r["path"], "rb") as f:
        png = f.read()
    took = r["seconds"]
    return {"text": "%s imagen %s (%dx%d, %s, semilla %d) en %s. El usuario ya la ve en el chat; no la describas entera. "
                    "Para otra versión parecida usa la misma semilla con la descripción retocada." % (
                        "Reemplazada la" if existed else "Creada la", r["path"], r["width"], r["height"], r["model"], r["seed"],
                        ("%d s" % took) if took < 120 else ("%.1f min" % (took / 60))),
            "image": png, "ui": {"generated": r["path"]}}

@tool("list_voices", "read",
      "Lista las voces para generate_speech y create_video (las del modelo de voz y «Mis voces» del usuario) y si el modelo "
      "de voz está listo.", {"lang": S("Solo las de un idioma: es, en, pt, fr, de, it, ja o zh")}, parallel=True)
def list_voices(a, ctx):
    from . import voces as VS, voice as V, core
    cfg = core.SET.snapshot()
    lang = str(a.get("lang") or "").strip().lower()[:2]
    mid = cfg.get("tts_llama_model") or "zonos3"
    out = []
    for k, m in VS.VOICE_MODELS.items():
        out.append("Modelo de voz %s (%s, %s): %s. Clona voces: %s. Diseña voces desde una descripción: %s." % (
            k, m["name"], m["license"], "descargado" if VS.model_ready(k, cfg) else "sin descargar (%s)" % _human(VS.model_size(k)),
            "sí" if m["clone"] else "no", "sí" if m["design"] else "no"))
    out.append("Motor de Jayth (llama.cpp): %s. Modelo elegido en Ajustes: %s." % ("instalado" if VS.engine_exe(cfg) else "no instalado", mid))
    pv = VS.model_voices(mid, lang or None)
    out.append("Voces de %s%s (voice=<id>):" % (mid, " en " + lang if lang else ""))
    out += ["- %s (%s, %s%s)" % (v["id"], v["lang"], "mujer" if v["gender"] == "f" else "hombre", ", " + v["style"] if v["style"] else "")
            for v in pv] or ["- ninguna en ese idioma"]
    mine = VS.user_voices()
    out.append("Mis voces (voice=mia:<id>):" if mine else "Mis voces: todavía ninguna (create_voice las crea).")
    out += ["- mia:%s · %s (%s%s)" % (v["id"], v["name"], "diseñada: " + v.get("description", "")[:80] if v.get("source") == "diseño"
                                      else "clonada de un audio de %.0f s" % v.get("seconds", 0), ", " + v["lang"] if v.get("lang") else "")
            for v in mine]
    if V.kokoro_ready():
        out.append("También están las voces naturales Kokoro (Dora, Álex, Heart, Michael…), que se usan si no hay modelo de voz.")
    return "\n".join(out)


@tool("generate_speech", "write",
      "Convierte un texto, corto o tan largo como un audiolibro, en un archivo WAV con una voz natural, en este equipo. Sin "
      "voice usa la elegida por el usuario para ese idioma. Las cifras, fechas y siglas se leen bien tal cual.",
      {"text": S("Texto que se dirá"),
       "path": S("Archivo .wav donde guardarlo (opcional; por defecto en «audios»)"),
       "voice": S("Voz: un id de list_voices o mia:<id>"),
       "lang": S("Idioma: es, en, pt, fr, de, it, ja o zh (se detecta)"),
       "speed": {"type": "number", "description": "Velocidad: 1 normal, 0.8 más lenta, 1.2 más rápida"}}, ["text"])
def generate_speech(a, ctx):
    from . import core
    text = str(a.get("text") or "").strip()
    if not text:
        raise ToolError("Falta el texto (text).")
    out = _new_file(ctx, a.get("path"), "audios", text[:40], ".wav")
    t0 = time.time()
    secs, who = _speech_file(text, out, core.SET.snapshot(), a.get("voice"), a.get("lang"), a.get("speed"), ctx)
    return "Creado el audio %s (%.0f s, voz %s) en %.0f s. El usuario puede abrirlo desde el chat o el explorador." % (
        out, secs, who, time.time() - t0)


def _speech_file(text, out, cfg, voice=None, lang=None, speed=None, ctx=None, label=""):
    """Un texto → un WAV con la mejor voz natural de este equipo (o la pedida). Devuelve (segundos, qué voz)."""
    import wave, tempfile, shutil
    from . import voice as V
    lang = str(lang or "").strip().lower()[:2]
    lang = lang if lang in V.TTS_LANGS else V.detect_lang(text, V.prior_lang(cfg))
    c = dict(cfg, tts_voice="auto")                   # la mejor voz de este equipo, no la del sistema
    voice = str(voice or "").strip()
    if voice:
        c["tts_voices"] = dict(cfg.get("tts_voices") or {}, **{lang: voice})
    p = V.plan(c, lang, best=True)
    if p["kind"] not in ("llama", "kokoro"):
        raise ToolError("No hay ninguna voz natural instalada en este equipo para crear audios. El usuario puede descargar "
                        "un modelo de voz en Ajustes › Voz («Descargar el modelo de voz») o preparar las "
                        "voces naturales. Díselo y sigue con el resto de la tarea.")
    if p["kind"] == "llama" and voice and not voice.startswith("mia:") and voice != p.get("voice"):
        raise ToolError("La voz %s no existe en el modelo %s para el idioma %s. Mira las disponibles con list_voices." % (voice, p.get("model"), lang))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    speed = max(0.5, min(1.6, float(speed or 1.0)))
    tmp = tempfile.mkdtemp(prefix="jayth_audio_")
    trozos = V.speech_parts(V.spoken(V.speakable(text), lang), 300, 500)
    if not trozos:
        raise ToolError("Ese texto no tiene nada que se pueda leer en voz alta.")
    w = None
    try:
        whole, secs = os.path.join(tmp, "todo.wav"), 0.0
        with V.Cut(ctx.stop if ctx is not None else None) as cut:
            for n, (part, pause) in enumerate(trozos):
                f = os.path.join(tmp, "%03d.wav" % n)
                V.synth_takes(p, part, f, speed, cfg, cut=cut)     # cancelar corta también el trozo a medias
                V._tidy_wav(f, pause)
                with wave.open(f, "rb") as r:
                    if w is None:
                        w = wave.open(whole, "wb")
                        w.setparams(r.getparams())
                    w.writeframes(r.readframes(r.getnframes()))    # uno a uno: un audiolibro no cabría entero en la memoria
                    secs += r.getnframes() / float(r.getframerate())
                os.remove(f)
                if ctx is not None and ctx.call_id:
                    PROGRESS[ctx.call_id] = {"text": label + "%d / %d" % (n + 1, len(trozos))}
        w.close()
        shutil.move(whole, out)
    except RuntimeError as e:
        if ctx is not None and ctx.stop is not None and ctx.stop.is_set():
            raise ToolError("Cancelado por el usuario.")
        raise ToolError(str(e))
    finally:
        if ctx is not None:
            PROGRESS.pop(ctx.call_id, None)
        if w is not None:
            w.close()                                 # (si algo falló a medias: abierto, no se podría borrar)
        shutil.rmtree(tmp, ignore_errors=True)
    return secs, V.describe(p)


def _new_file(ctx, given, folder, name, ext, also=""):
    """Dónde guardar lo creado: la ruta pedida (con su extensión) o un nombre libre en `folder` de la carpeta de trabajo.
    `also`: extensión de otro archivo que irá a su lado y que tampoco se puede pisar. Solo se sustituye lo que se pidió con
    su nombre exacto: de eso sí queda copia para deshacer."""
    if given:
        out = ctx.path(given)
        base, had = os.path.splitext(out)
        if had.lower() == ext:
            return out
    else:
        base = os.path.join(ctx.workspace, folder, re.sub(r"[^\w-]+", "_", name)[:60].strip("_") or folder)
    out, n = base, 2
    while os.path.exists(out + ext) or also and os.path.exists(out + also):      # dos creaciones con el mismo comienzo no se pisan
        out, n = "%s_%d" % (base, n), n + 1
    return out + ext


@tool("transcribe_audio", "write",
      "Pasa a texto un audio o un vídeo (reunión, entrevista, clase, nota de voz) en este equipo, dure lo que dure. Guarda un "
      ".txt con la hora de cada párrafo y, con srt, también subtítulos .srt. Devuelve el texto; si no cabe entero, sigue en "
      "el .txt con read_file.",
      {"file": S("El audio o vídeo (MP3, M4A, WAV, OGG, MP4, MKV, MOV…)"),
       "lang": S("Idioma en que se habla: es, en, pt… (opcional; se detecta)"),
       "srt": B("Guardar también los subtítulos .srt"),
       "timestamps": B("Hora de cada párrafo en el texto (por defecto sí)"),
       "path": S("Archivo .txt donde guardarlo (opcional; por defecto en «transcripciones»)")}, ["file"])
def transcribe_audio(a, ctx):
    from . import voice as V
    src, given = a.get("file"), a.get("path")
    if not src and given and os.path.splitext(str(given))[1].lower() in V.MEDIA_EXT:
        src, given = given, None                      # el archivo venía en path
    if not src:
        raise ToolError("Falta el audio o el vídeo (file).")
    src = ctx.path(src)
    if not os.path.isfile(src):
        raise ToolError("No existe %s. Búscalo con list_dir o search_files, o pide la ruta al usuario." % src)
    t0 = time.time()

    def prog(pos, total, _last=""):
        if ctx.call_id:
            PROGRESS[ctx.call_id] = {"text": "%s / %s" % (V.clock(pos), V.clock(total)) if total else V.clock(pos)}
    try:
        r = V.transcribe_file(src, str(a.get("lang") or ""), a.get("timestamps") is not False, prog, ctx.stop)
    except RuntimeError as e:
        if ctx.stop is not None and ctx.stop.is_set():
            raise ToolError("Cancelado por el usuario.")
        raise ToolError(str(e))
    finally:
        PROGRESS.pop(ctx.call_id, None)
    if not r["segments"]:
        return "En %s (%s) no se entiende ninguna voz: no hay nada que transcribir." % (src, V.clock(r["seconds"]))
    out = _new_file(ctx, given, "transcripciones", os.path.splitext(os.path.basename(src))[0], ".txt", ".srt" if a.get("srt") else "")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(r["text"] + "\n")
    subs = os.path.splitext(out)[0] + ".srt" if a.get("srt") else ""
    if subs:
        with open(subs, "w", encoding="utf-8", newline="\n") as f:
            f.write(V.srt(r["segments"]))
    head = "Transcrito %s (%s, idioma %s, %d palabras) en %d s. Texto: %s%s" % (
        src, V.clock(r["seconds"]), r["lang"], len(r["text"].split()), time.time() - t0, out,
        ". Subtítulos: " + subs if subs else "")
    room = max(1000, (getattr(ctx, "max_out", 0) or MAX_OUT) - len(head) - 200)
    if len(r["text"]) > room:
        cut = r["text"].rfind("\n\n", 0, room)
        cut = cut if cut > room // 2 else room
        return "%s\nPrincipio (%d de %d caracteres; el resto, con read_file en ese .txt):\n\n%s" % (
            head, cut, len(r["text"]), r["text"][:cut])
    return head + "\n\n" + r["text"]


@tool("generate_music", "write",
      "Crea en este equipo una canción cantada o, sin lyrics, una música instrumental, y la guarda en WAV estéreo. Nunca "
      "imites a un artista real ni copies una letra: describe el estilo y escribe letras originales. Sin tarjeta gráfica "
      "tarda muchos minutos: avisa antes al usuario y pide poca duración.",
      {"style": S("Género, BPM, tonalidad, instrumentos, voz y ambiente, mejor en inglés (p. ej. 'Genre: acoustic pop. BPM: 96. "
                  "Vocals: soft female lead. Arrangement: guitar and piano. Mood: warm')"),
       "lyrics": S("Letra en el idioma en que se cantará, con [verse], [chorus], [bridge]"),
       "instrumental": B("Sin voz"),
       "seconds": I("Duración aproximada, desde 10 s (sin ella, la que convenga a este equipo)"),
       "path": S("Archivo .wav donde guardarla (opcional; por defecto en «musica»)")}, ["style"])
def generate_music(a, ctx):
    from . import musica as M, core
    cfg = core.SET.snapshot()
    style, lyrics = str(a.get("style") or "").strip(), str(a.get("lyrics") or "").strip()
    if not style:
        raise ToolError("Falta el estilo (style).")
    why = M.safe_request(style, lyrics)
    if why:
        raise ToolError(why)
    mid = M.choice(cfg)
    m = M.MUSIC_MODELS[mid]
    if not M.model_ready(mid, cfg):
        raise ToolError("Para crear música hace falta el modelo %s (%s, una sola vez). El usuario puede descargarlo en Ajustes "
                        "› Música. Díselo y sigue con el resto de la tarea." % (m["name"], _human(M.model_size(mid))))
    secs = int(a.get("seconds") or 0)
    asked, secs = secs, max(10, min(M.max_seconds(mid), secs)) if secs else M.default_seconds(mid, cfg)
    out = _new_file(ctx, a.get("path"), "musica", style[:40], ".wav")
    t0 = time.time()
    done = threading.Event()
    left = " / ~%d:%02d" % divmod(int(secs * M.pace(mid, cfg)), 60) if secs and M.pace(mid, cfg) else ""

    def tick():                                       # el servidor no dice cuánto lleva: se muestra el tiempo y lo previsto
        while not done.wait(1.0):
            if ctx.call_id:
                PROGRESS[ctx.call_id] = {"text": "%d:%02d" % divmod(int(time.time() - t0), 60) + left}
    threading.Thread(target=tick, daemon=True).start()
    try:
        M.SERVER.generate(mid, M.song_text(style, lyrics, bool(a.get("instrumental"))), out, secs, cfg, stop=ctx.stop)
    except RuntimeError as e:
        if ctx.stop is not None and ctx.stop.is_set():
            raise ToolError("Cancelado por el usuario.")
        raise ToolError(str(e))
    finally:
        done.set()
        PROGRESS.pop(ctx.call_id, None)
    lic = ("Licencia de %s: %s (solo uso no comercial; díselo al usuario si la quiere para un negocio)." % (m["name"], m["license"])
           if not m.get("commercial") else
           "Licencia de %s: %s (uso comercial permitido mostrando «MiniMax-Music3»; si se publica, avisar de que es "
           "música hecha con IA)." % (m["name"], m["license"]))
    took, got = time.time() - t0, M.duration(out)
    top = ", el máximo de este modelo" if asked > M.max_seconds(mid) else ""
    return ("Creada la música %s (%.0f s%s) con %s en %.0f s (en este equipo, %.1f s por segundo de música). %s El usuario "
            "puede escucharla desde el chat; para un vídeo, pásala en music de create_video." % (
                out, got, top, m["name"], took, took / max(1.0, got), lic))


@tool("create_video", "write",
      "Monta en este equipo un vídeo MP4 con escenas en orden: cada una, una imagen o un color de fondo, con título, texto "
      "abajo y locución, y música de fondo que baja mientras se habla. Une lo que creas aparte (generate_image, "
      "generate_music) o archivos del usuario. Una escena dura lo que su locución, o seconds; lo narrado sale como "
      "subtítulos, frase a frase.",
      {"scenes": {"type": "array", "description": "Escenas en orden",
                  "items": {"type": "object", "properties": {
                      "image": S("Imagen PNG o JPG"),
                      "color": S("Color de fondo si no hay imagen, p. ej. #1f6f5c"),
                      "title": S("Título grande y corto, en el centro"),
                      "caption": S("Texto fijo abajo, en lugar de los subtítulos"),
                      "narration": S("Lo que dice la voz"),
                      "audio": S("Un audio propio en lugar de narration"),
                      "seconds": {"type": "number", "description": "Duración si no hay locución (o para alargarla)"},
                      "motion": S("zoom_in (por defecto), zoom_out, pan o none"),
                      "fit": S("cover (llena el cuadro) o contain (la imagen entera); por defecto, según su proporción")}}},
       "music": S("Archivo de música de fondo"),
       "music_volume": {"type": "number", "description": "De 0 a 1 (por defecto 0.22)"},
       "aspect": S("16:9 (por defecto; YouTube, presentaciones), 9:16 (Reels, TikTok, Shorts) o 1:1"),
       "quality": S("720p, 1080p o 4k (por defecto 1080p, o la que este equipo monte sin tardar demasiado)"),
       "voice": S("Voz de la locución: un id de list_voices o mia:<id>"),
       "lang": S("Idioma de la locución (se detecta)"),
       "subtitles": B("Subtítulos con lo narrado (por defecto sí)"),
       "path": S("Archivo .mp4 donde guardarlo (opcional; por defecto en «videos»)")}, ["scenes"])
def create_video(a, ctx):
    from . import video as VID, core
    cfg = core.SET.snapshot()
    raw = a.get("scenes") or []
    if not isinstance(raw, list) or not raw:
        raise ToolError("Faltan las escenas (scenes): una lista con al menos una, p. ej. "
                        "[{\"title\": \"Hola\", \"narration\": \"…\"}].")
    aspect = str(a.get("aspect") or "16:9").strip()
    if aspect not in VID.ASPECTS:
        raise ToolError("aspect debe ser 16:9, 9:16 o 1:1.")
    quality = str(a.get("quality") or "").strip().lower()
    if quality and quality not in VID.QUALITY:
        raise ToolError("quality debe ser 720p, 1080p o 4k (o nada: se elige sola).")
    vol = 0.22 if a.get("music_volume") in (None, "") else max(0.0, min(1.0, float(a["music_volume"])))
    first = next((str(s.get("title") or s.get("narration") or "") for s in raw if isinstance(s, dict)), "") or "video"
    out = _new_file(ctx, a.get("path"), "videos", first[:40], ".mp4")
    music = ctx.path(a["music"]) if a.get("music") else None
    # todo lo que falta se dice de una vez y antes de crear ninguna voz (que es lo que más tarda)
    scenes, bad = [], []
    if music and not os.path.isfile(music):
        bad.append("no existe la música %s" % music)
    for n, s in enumerate(raw, 1):
        if not isinstance(s, dict):
            raise ToolError("La escena %d no es un objeto: cada escena lleva sus campos (image, title, narration…)." % n)
        sc = {k: s[k] for k in ("color", "title", "caption", "seconds", "motion", "fit") if s.get(k) not in (None, "")}
        for k, ok in (("motion", VID.MOTIONS), ("fit", ("cover", "contain"))):
            if sc.get(k) not in ok:
                sc.pop(k, None)
        for k, what in (("image", "la imagen"), ("audio", "el audio")):
            if s.get(k):
                sc[k] = ctx.path(s[k])
                if not os.path.isfile(sc[k]):
                    bad.append("no existe %s %s (escena %d)" % (what, sc[k], n))
                elif k == "image":
                    try:
                        VID.photo_ok(sc[k])
                    except RuntimeError:
                        bad.append("no se puede abrir la imagen %s (escena %d): conviértela a PNG o JPG" % (sc[k], n))
        scenes.append(sc)
    if bad:
        raise ToolError("No se ha montado nada: %s. Corrige las rutas (o crea lo que falte) y repite con las mismas "
                        "escenas." % "; ".join(bad))
    ok, why = VID.can_encode()
    if not ok:
        raise ToolError("Este equipo no puede montar vídeo con la parte multimedia de Jayth (%s). Díselo al usuario: "
                        "puede hacerse con ffmpeg si está instalado (run_command), o en otro equipo." % why)
    from . import voice as V
    t0, info, spoken = time.time(), {}, 0
    tmp = tempfile.mkdtemp(prefix="jayth_video_voz_")
    try:
        for n, (s, sc) in enumerate(zip(raw, scenes)):
            text = str(s.get("narration") or "").strip()
            if not text:
                continue
            lang = str(a.get("lang") or "").strip().lower()[:2] or V.detect_lang(text, V.prior_lang(cfg))
            if not sc.get("audio"):
                sc["audio"] = os.path.join(tmp, "voz%03d.wav" % n)
                _speech_file(text, sc["audio"], cfg, a.get("voice"), lang, None, ctx,
                             label=tr("Voz, escena %d de %d") % (n + 1, len(raw)) + " · ")
                spoken += 1
            if a.get("subtitles") is not False and not sc.get("caption"):
                sc.update(subtitle=text, lang=lang)

        def prog(done, total, _txt=""):
            if ctx.call_id:
                PROGRESS[ctx.call_id] = {"text": "%d %%" % int(100 * done / max(1, total))}
        secs = VID.assemble(scenes, out, music=music, music_volume=vol, aspect=aspect, progress=prog, stop=ctx.stop,
                            quality=quality, info=info)
    except RuntimeError as e:
        raise ToolError(str(e))
    finally:
        PROGRESS.pop(ctx.call_id, None)
        shutil.rmtree(tmp, ignore_errors=True)
    starts = ", ".join("%d:%02d" % divmod(int(x), 60) for x in info["starts"][:60])
    return ("Creado el vídeo %s (%.0f s, %d×%d, %d escenas%s%s) en %.0f s. Comienzo de cada escena: %s. El usuario puede verlo "
            "desde el chat." % ((out, secs) + info["size"] + (len(scenes), ", %d con locución" % spoken if spoken else "",
                                ", con música" if music else "", time.time() - t0, starts)))


@tool("create_voice", "write",
      "Crea una voz nueva en «Mis voces» del usuario: con description la diseña (modelo VoxCPM2); con audio clona la de una "
      "grabación de 10 s a 3 min, solo la del propio usuario o la de alguien que lo autorice (el usuario lo confirma). Después "
      "se usa como voice=mia:<id>.",
      {"name": S("Nombre para la voz"), "description": S("Cómo es, mejor en inglés (p. ej. 'A young woman, warm and calm')"),
       "audio": S("Grabación con la voz que se clonará"), "lang": S("Idioma principal de la voz (es, en, pt…)"),
       "gender": S("f (mujer) o m (hombre)"), "use_now": B("Usarla desde ya para leer en voz alta en ese idioma")}, ["name"])
def create_voice(a, ctx):
    from . import voces as VS, voice as V, core
    from .voces_ui import READ_TEXT
    name = str(a.get("name") or "").strip() or "Voz"
    lang = str(a.get("lang") or "").strip().lower()[:2] or V.prior_lang(core.SET.snapshot())
    gender = str(a.get("gender") or "").strip().lower()[:1]
    if bool(a.get("audio")) == bool(a.get("description")):
        raise ToolError("Indica una sola cosa: description (diseñar la voz) o audio (clonarla).")
    try:
        if a.get("audio"):
            src = ctx.path(a["audio"])
            if not os.path.isfile(src):
                raise ToolError("No existe el audio %s." % src)
            vid = VS.add_user_voice(name, src, source="audio", lang=lang, gender=gender)
        else:
            if not VS.model_ready("voxcpm2"):
                raise ToolError("Para diseñar voces hace falta el modelo VoxCPM2 (%s, una sola vez). El usuario puede "
                                "descargarlo en Ajustes › Voz («Diseñar una voz…»). Díselo." % _human(VS.model_size("voxcpm2")))
            vid = VS.design_voice(str(a["description"]), READ_TEXT.get(lang, READ_TEXT["en"])[:220], lang, name, gender)
    except RuntimeError as e:
        raise ToolError(str(e))
    if a.get("use_now"):
        cfg = core.SET.snapshot()
        core.SET.update({"tts_voices": dict(cfg.get("tts_voices") or {}, **{lang: "mia:" + vid})})
    return "Creada la voz «%s» (voice=mia:%s)%s. Úsala con generate_speech." % (
        name, vid, " y elegida para leer en " + lang if a.get("use_now") else "")


# ---------------------------------------------------------------- herramientas del propio agente (las gestiona el bucle)
@tool("update_plan", "agent", "Crea o actualiza tu lista de tareas para trabajos de varios pasos (el usuario la ve). "
      "Mantén una sola tarea in_progress y marca completed al terminar cada una.",
      {"items": {"type": "array", "description": "Lista completa de tareas",
                 "items": {"type": "object", "properties": {"content": S("Tarea breve"), "status": S("pending | in_progress | completed")},
                           "required": ["content", "status"]}}}, ["items"])
def update_plan(a, ctx):
    items = a.get("items") or []
    done = sum(1 for i in items if i.get("status") == "completed")
    return "Plan actualizado (%d de %d completadas)." % (done, len(items))


CANVAS_EXT = {"html": ".html", "markdown": ".md", "svg": ".svg", "code": ".txt"}
CODE_EXT = {"python": ".py", "javascript": ".js", "typescript": ".ts", "json": ".json", "css": ".css", "sql": ".sql", "bash": ".sh",
            "powershell": ".ps1", "c": ".c", "cpp": ".cpp", "java": ".java", "go": ".go", "rust": ".rs", "html": ".html"}
_KIND_OF_EXT = {".html": "html", ".htm": "html", ".md": "markdown", ".svg": "svg"}
# archivos que el lienzo muestra tal cual con su visor (no se copian como texto): documentos, imágenes y tablas
CANVAS_FILE_EXT = {".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".csv"}


def canvas_file_item(path):
    """Un archivo del disco para verlo en el lienzo (solo lectura para documentos; no se guarda en el índice)."""
    p = os.path.abspath(path)
    return {"title": os.path.basename(p), "kind": "file", "path": p, "version": 1, "slug": "", "language": "", "user": []}


# ---- contenidos del lienzo: cada conversación tiene su carpeta (data/canvas/<conversación>) con las versiones de cada
#      contenido (titulo_v1.html, titulo_v2.html…) y un índice con su título, su tipo y qué versiones hizo el usuario
def canvas_dir(sid):
    from . import paths
    return os.path.join(paths.DATA, "canvas", str(sid or "sin_sesion"))


def canvas_slug(title):
    return re.sub(r"[^\w-]+", "_", str(title or "").lower()).strip("_")[:40] or "lienzo"


def _canvas_index(d):
    try:
        with open(os.path.join(d, "indice.json"), encoding="utf-8") as f:
            j = json.load(f)
        return j if isinstance(j, dict) else {}
    except (OSError, ValueError):
        return {}


def _canvas_index_save(d, idx):
    try:
        tmp = os.path.join(d, "indice.json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(idx, f, ensure_ascii=False, indent=1)
        os.replace(tmp, os.path.join(d, "indice.json"))
    except OSError:
        pass


def canvas_items(sid=None, d=None):
    """Lo que hay en el lienzo de una conversación, de lo más reciente a lo más antiguo: [{title, kind, path (última
    versión), version, versions, slug, language, user (versiones hechas por el usuario)}]."""
    d = d or canvas_dir(sid)
    if not os.path.isdir(d):
        return []
    idx = _canvas_index(d)
    groups = {}
    for f in os.listdir(d):
        m = re.match(r"^(.+)_v(\d+)(\.\w+)$", f)
        if m:
            groups.setdefault(m.group(1), []).append((int(m.group(2)), os.path.join(d, f), m.group(3).lower()))
    out = []
    for slug, vs in groups.items():
        vs.sort()
        n, path, ext = vs[-1]
        meta = idx.get(slug) or {}
        kind = meta.get("kind") or _KIND_OF_EXT.get(ext, "code")
        out.append({"title": meta.get("title") or slug.replace("_", " ").capitalize(), "kind": kind, "path": path, "version": n,
                    "versions": len(vs), "slug": slug, "language": meta.get("language") or "", "user": list(meta.get("user") or []),
                    "t": os.path.getmtime(path)})
    out.sort(key=lambda x: -x["t"])
    return out


def canvas_find(sid, title=None, d=None):
    """El contenido del lienzo con ese título (o el más reciente si no se dice); None si no hay."""
    items = canvas_items(sid, d)
    if not items:
        return None
    if not str(title or "").strip():
        return items[0]
    want, slug = str(title).strip().lower(), canvas_slug(title)
    for it in items:
        if it["title"].lower() == want or it["slug"] == slug:
            return it
    near = [it for it in items if want in it["title"].lower() or it["title"].lower() in want]
    return near[0] if len(near) == 1 else None


def canvas_save(sid, title, kind, content, language="", by_user=False, d=None):
    """Guarda una versión nueva de un contenido del lienzo y devuelve su item."""
    d = d or canvas_dir(sid)
    os.makedirs(d, exist_ok=True)
    slug = canvas_slug(title)
    idx = _canvas_index(d)
    meta = idx.get(slug) or {}
    old = [m.group(1) for m in (re.match(r"^%s_v\d+(\.\w+)$" % re.escape(slug), f) for f in os.listdir(d)) if m]
    if meta.get("ext") or old:                   # las versiones de un contenido comparten extensión (también las antiguas)
        ext = meta.get("ext") or old[0]
    else:
        ext = CANVAS_EXT.get(kind, ".txt") if kind != "code" else CODE_EXT.get(str(language or "").lower(), ".txt")
    ver = 1
    while os.path.exists(os.path.join(d, "%s_v%d%s" % (slug, ver, ext))):
        ver += 1
    p = os.path.join(d, "%s_v%d%s" % (slug, ver, ext))
    _write_text(p, content)
    meta.update({"title": title, "kind": kind, "language": language or meta.get("language") or "", "ext": ext})
    if by_user:
        meta["user"] = sorted(set(meta.get("user") or []) | {ver})
    idx[slug] = meta
    _canvas_index_save(d, idx)
    return {"title": title, "kind": kind, "path": p, "version": ver, "slug": slug, "language": meta["language"],
            "user": list(meta.get("user") or [])}


def _canvas_read(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
            return f.read()
    except OSError:
        return ""


_CANVAS_WHAT = {"html": "página web", "markdown": "documento", "svg": "dibujo", "code": "código"}


def _canvas_result(item, ctx, text):
    """Resultado común de show_canvas y edit_canvas: el chat lo muestra y el modelo recibe una captura de cómo quedó."""
    res = {"text": text, "ui": {"canvas": item}}
    if CANVAS is not None and item["kind"] != "code":    # cómo se ve de verdad, para que el modelo lo compruebe
        try:
            cap = CANVAS.capture(item, ctx.stop) if hasattr(CANVAS, "capture") else {"image": CANVAS.shot(item, ctx.stop)}
        except Exception:
            cap = {}
        shot = cap.get("image")
        note = ""
        if cap.get("console"):                           # errores de su JavaScript: el modelo no los vería en la captura
            from .canvas import console_note
            note = console_note(cap["console"])
            res["text"] += note
        if item["kind"] == "html" and cap.get("image") and not note:
            res["text"] += " La consola de la página no dio errores."     # (si no, el modelo no sabe si lo comprobó)
        if shot:
            res["image"] = shot
            res["text"] += " Te llega una captura de cómo se ve: compruébala y, si algo no quedó bien, corrígelo con edit_canvas."
    return res


@tool("show_canvas", "agent",
      "Muestra algo en el lienzo, un panel grande junto al chat, en vez de pegarlo en la respuesta: páginas y aplicaciones web enteras (html, con su CSS y "
      "JavaScript dentro), documentos largos (markdown), dibujos (svg), programas (code) o un archivo. La página solo carga de internet bibliotecas de "
      "los CDN habituales y fuentes; para conectarse a otro sitio, el usuario lo permite. Para cambiar lo que ya está, edit_canvas.",
      {"title": S("Título corto"), "kind": S("html, markdown, svg o code"), "content": S("Contenido completo"),
       "language": S("Con code: python, javascript…"), "path": S("O un archivo ya hecho (también Word, Excel, PowerPoint, PDF o imágenes)")}, ["title"])
def show_canvas(a, ctx):
    content = str(a.get("content") or "")
    if a.get("path") and not content.strip() and os.path.splitext(str(a["path"]))[1].lower() in CANVAS_FILE_EXT:
        p = ctx.path(str(a["path"]))
        if not os.path.isfile(p):
            raise missing(p, ctx)
        item = canvas_file_item(p)
        return _canvas_result(item, ctx, "Mostrado en el lienzo: el archivo «%s», tal cual (solo lectura). El usuario ya lo ve; "
                                         "no repitas su contenido en tu respuesta." % item["title"])
    if a.get("path") and not content.strip():       # un archivo que ya existe: se lee aquí (el modelo no tiene que copiarlo)
        p = ctx.path(str(a["path"]))
        if not os.path.isfile(p):
            raise missing(p, ctx)
        content = _printable(_open_text(p, ctx)[0])
        ext = os.path.splitext(p)[1].lower()
        if not a.get("kind"):
            a = dict(a, kind={".html": "html", ".htm": "html", ".svg": "svg", ".md": "markdown", ".markdown": "markdown",
                              ".txt": "markdown"}.get(ext, "code"))
        if not a.get("language") and a["kind"] == "code":
            a = dict(a, language=ext.lstrip(".") or "text")
    if not content.strip():
        raise ToolError("Falta el contenido.")
    kind = str(a.get("kind") or "").lower().strip()
    head = content.lstrip()[:400].lower()
    if kind in ("md", "texto", "text", "documento"):
        kind = "markdown"
    if kind not in CANVAS_EXT:               # sin tipo (o desconocido): se deduce del contenido
        kind = "svg" if head.startswith("<svg") or (head.startswith("<?xml") and "<svg" in head) else \
            "html" if re.search(r"<!doctype html|<html|<body|<div|<script|<style", head) else "markdown"
    title = re.sub(r"\s+", " ", str(a.get("title") or "Sin título")).strip()[:80]
    m = re.match(r"^```[\w-]*\n(.*)\n```\s*$", content.strip(), re.S)      # los modelos a veces envuelven todo en ```
    if m:
        content = m.group(1)
    lang = str(a.get("language") or "").lower().strip()
    item = canvas_save((ctx.extras or {}).get("sid"), title, kind, content, lang)
    return _canvas_result(item, ctx, "Mostrado en el lienzo: «%s» (%s, versión %d). El usuario ya lo ve; no repitas el contenido "
                                     "en tu respuesta." % (title, _CANVAS_WHAT[kind], item["version"]))


def _canvas_missing(sid, title):
    items = canvas_items(sid)
    if not items:
        return ToolError("El lienzo de esta conversación está vacío: muestra algo primero con show_canvas.")
    return ToolError("No hay nada en el lienzo titulado «%s». Hay: %s." % (title, "; ".join("«%s»" % it["title"] for it in items[:12])))


@tool("edit_canvas", "agent",
      "Cambia una parte de lo que hay en el lienzo sin reenviarlo entero.",
      {"title": S("Título (por defecto, el último)"), "old": S("Texto exacto que hay ahora (read_canvas lo muestra)"),
       "new": S("Texto que lo sustituye"), "replace_all": B("Cambiar todas las apariciones")}, ["old", "new"])
def edit_canvas(a, ctx):
    sid = (ctx.extras or {}).get("sid")
    it = canvas_find(sid, a.get("title"))
    if it is None:
        raise _canvas_missing(sid, a.get("title"))
    old = _canvas_read(it["path"]).replace("\r\n", "\n")
    try:
        text, n, _at = _apply_edit(old, str(a["old"]), str(a["new"]), truthy(a.get("replace_all")))
    except ToolError as e:
        msg = str(e).replace("comprueba con read_file que es este archivo", "léelo con read_canvas").replace("read_file", "read_canvas")
        raise ToolError("%s (en el lienzo «%s», versión %d)" % (msg, it["title"], it["version"]))
    if text == old:
        raise ToolError(NO_CHANGE)
    item = canvas_save(sid, it["title"], it["kind"], text, it.get("language"))
    return _canvas_result(item, ctx, "Cambiado en el lienzo: «%s» (%d reemplazo%s, ahora versión %d). El usuario ya lo ve." % (
        it["title"], n, "s" if n > 1 else "", item["version"]))


@tool("read_canvas", "read",
      "Lee lo que hay en el lienzo, también si lo editó el usuario, con los errores de la página.",
      {"title": S("Título (por defecto, el último)"), "offset": I("Línea desde la que seguir (lo dice la lectura anterior)")}, parallel=True)
def read_canvas(a, ctx):
    sid = (ctx.extras or {}).get("sid")
    it = canvas_find(sid, a.get("title"))
    if it is None:
        raise _canvas_missing(sid, a.get("title"))
    who = " — la editó el usuario" if it["version"] in it.get("user", []) else ""
    others = [x for x in canvas_items(sid) if x["slug"] != it["slug"]]
    tail = ("\n\n[También en el lienzo: %s]" % "; ".join("«%s» (%s, v%d)" % (x["title"], _CANVAS_WHAT.get(x["kind"], x["kind"]),
                                                                              x["version"]) for x in others[:12])) if others else ""
    head = "«%s» (%s, versión %d de %d%s):\n" % (it["title"], _CANVAS_WHAT.get(it["kind"], it["kind"]), it["version"],
                                                  it.get("versions", it["version"]), who)
    if CANVAS is not None and hasattr(CANVAS, "console_for") and it["kind"] in ("html", "svg"):
        from .canvas import console_note
        note = console_note(CANVAS.console_for(it["path"]))
        if note:
            tail = "\n\n[Consola de la página, la última vez que se mostró:%s]" % note + tail
    lines, first = _canvas_read(it["path"]).split("\n"), max(1, whole(a.get("offset")) or 1)
    if first > len(lines):
        raise ToolError("«%s» tiene %d líneas: no hay línea %d." % (it["title"], len(lines), first))
    left, n = room(ctx, len(head) + len(tail) + 120), first - 1
    while n < len(lines) and left - len(lines[n]) > 0:        # líneas enteras: edit_canvas necesita el texto exacto
        left -= len(lines[n]) + 1
        n += 1
    if n == first - 1:                                        # una sola línea enorme (HTML minificado)
        return clip(head + lines[n] + tail, room(ctx))
    more = "\n...[sigue: read_canvas con offset=%d; tiene %d líneas]" % (n + 1, len(lines)) if n < len(lines) else ""
    return head + "\n".join(lines[first - 1:n]) + more + tail


@tool("schedule_task", "agent",
      "Programa una tarea para que Jayth la haga solo más adelante o cada cierto tiempo («cada mañana resúmeme las noticias»). El usuario la aprueba.",
      {"name": S("Nombre corto"), "prompt": S("Qué debe hacer, con todo el detalle: no verá esta conversación"),
       "frequency": S("once (una vez), daily, weekdays (lunes a viernes), weekly o interval (cada X minutos)"),
       "time": S("Hora HH:MM, de 24 h"), "date": S("Con once: AAAA-MM-DD"),
       "weekdays": {"type": "array", "items": {"type": "integer"}, "description": "Con weekly: 0=lunes … 6=domingo"},
       "every_minutes": I("Con interval: minutos (mínimo 5)")}, ["name", "prompt", "frequency"])
def schedule_task(a, ctx):
    from . import schedule as SC
    kind = str(a.get("frequency") or "daily").lower().strip()
    kind = {"una vez": "once", "diaria": "daily", "diario": "daily", "semanal": "weekly", "laborables": "weekdays", "intervalo": "interval"}.get(kind, kind)
    if kind not in [k for k, _ in SC.KINDS]:
        raise ToolError("frequency debe ser once, daily, weekdays, weekly o interval.")
    tm = str(a.get("time") or "09:00").strip()
    if kind != "interval" and not re.match(r"^\d{1,2}:\d{2}$", tm):
        raise ToolError("time debe tener el formato HH:MM (por ejemplo 08:30).")
    days = [int(d) for d in (a.get("weekdays") or []) if str(d).lstrip("-").isdigit() and 0 <= int(d) <= 6]
    if kind == "weekly" and not days:
        raise ToolError("Para weekly indica weekdays (0=lunes … 6=domingo).")
    date = str(a.get("date") or time.strftime("%Y-%m-%d"))
    t = SC.new_task(str(a["name"]), str(a["prompt"]), kind, tm, date, days, a.get("every_minutes") or 60)
    if not t["next"]:
        raise ToolError("Esa fecha y hora ya han pasado (hoy es %s, son las %s)." % (time.strftime("%Y-%m-%d"), time.strftime("%H:%M")))
    SC.add(t)
    return "Tarea «%s» programada: %s. Próxima vez: %s. (Se ejecuta mientras Jayth esté abierto.)" % (t["name"], SC.describe(t).lower(), SC.when_text(t["next"]))


@tool("list_tasks", "agent", "Lista las tareas programadas del usuario con su próxima ejecución.", {}, parallel=True)
def list_tasks(a, ctx):
    from . import schedule as SC
    ts = SC.all_tasks()
    if not ts:
        return "No hay tareas programadas."
    return "\n".join("- %s [id %s]: %s · %s" % (t["name"], t["id"], SC.describe(t),
                                                ("próxima " + SC.when_text(t.get("next"))) if t.get("enabled", True) and t.get("next") else "en pausa o ya hecha")
                     for t in ts)


@tool("cancel_task", "agent", "Quita una tarea programada (por su id o por su nombre; consulta list_tasks).", {"task": S("Id o nombre de la tarea")}, ["task"])
def cancel_task(a, ctx):
    from . import schedule as SC
    q = str(a.get("task") or "").strip().lower()
    hit = [t for t in SC.all_tasks() if q and (t["id"].lower() == q or q in t["name"].lower())]
    if len(hit) != 1:
        raise ToolError(("No hay ninguna tarea que coincida con «%s»." if not hit else "Varias tareas coinciden con «%s»: usa el id.") % a.get("task"))
    SC.remove(hit[0]["id"])
    return "Tarea «%s» quitada." % hit[0]["name"]


@tool("use_skill", "agent", "Carga las instrucciones completas de una habilidad de la lista «Habilidades» para seguirlas en la tarea actual.",
      {"name": S("Nombre de la habilidad")}, ["name"])
def use_skill(a, ctx):
    from . import assistants as AS
    s = AS.find_skill(a.get("name"))
    if not s:
        names = ", ".join(x["name"] for x in AS.enabled_skills()) or "(ninguna)"
        raise ToolError("No existe la habilidad «%s». Disponibles: %s" % (a.get("name"), names))
    extra = [f for f in sorted(os.listdir(s["folder"])) if f != "SKILL.md"]
    tail = ("\n\nArchivos de apoyo en %s (léelos con read_file si los necesitas): %s" % (s["folder"], ", ".join(extra))) if extra else ""
    return "Instrucciones de la habilidad «%s»:\n\n%s%s" % (s["name"], s["body"], tail)


@tool("ask_user", "agent", "Pregunta al usuario cuando falta información o hay que elegir entre opciones y sin eso no puedes seguir. La tarea se para hasta que responda: si puedes "
      "hacer el resto, hazlo y deja las dudas para la respuesta final. Si preguntas, junta todas las dudas en una sola pregunta.",
      {"question": S("Pregunta breve"), "options": {"type": "array", "items": {"type": "string"}, "description": "Opciones sugeridas (opcional)"}},
      ["question"])
def ask_user(a, ctx):
    return "(la respuesta la gestiona el agente)"


@tool("undo_changes", "write",
      "Deshace tus últimas acciones que cambiaron archivos en esta conversación (crear, editar, mover, borrar) y los deja como estaban. Para cuando es más "
      "seguro volver atrás que arreglarlo a mano. No deshace comandos.",
      {"count": I("Cuántas acciones, de la más reciente hacia atrás (por defecto 1)")})
def undo_changes(a, ctx):
    return "(lo gestiona el agente)"


@tool("delegate", "agent",
      "Encarga una subtarea a un ayudante, otra copia de ti con la memoria en blanco, que trabaja por su cuenta y te devuelve solo su informe. Para lo que "
      "obliga a leer o buscar mucho y solo te importa la conclusión (explorar un proyecto, investigar un tema), o para una parte bien delimitada del trabajo; "
      "no para lo que resuelves con una o dos acciones. No ve esta conversación ni puede preguntar: ponle en task todo el contexto. Respondes de lo que "
      "haga: dale solo el permiso que necesite y revisa los archivos que cambie (undo_changes los deshace). Lo que pida permiso del usuario se le niega y "
      "te lo dice en su informe.",
      {"task": S("Qué debe hacer, dónde, con qué contexto y qué quieres que te devuelva"), "title": S("Nombre corto (lo ve el usuario)"),
       "mode": S("read (por defecto: leer, buscar y consultar la web), edit (además, crear y cambiar archivos) o full (además, ejecutar comandos)"),
       "paths": {"type": "array", "items": {"type": "string"},
                 "description": "Con edit o full: lo único que puede cambiar con sus herramientas de archivos (por defecto, la carpeta de trabajo). "
                                "Los comandos de full no están limitados"}},
      ["task"])
def delegate(a, ctx):
    return "(lo gestiona el agente)"


@tool("connect_service", "agent",
      "Propone al usuario conectar un servicio con su cuenta, cuando lo pida o la tarea no se pueda hacer bien en el equipo. Le aparece un botón «Conectar» y "
      "entra él mismo: tú no ves su contraseña.",
      {"service": S("higgsfield (imágenes y vídeo con IA; gasta sus créditos), gmail, drive, calendar, notion, canva, linear, atlassian (Jira y Confluence) o "
                    "huggingface"),
       "reason": S("Para qué lo necesitas, en una frase (la ve el usuario)")}, ["service"])
def connect_service(a, ctx):
    from . import conectores as CN
    q = str(a.get("service") or "").strip().lower()
    c = CN.find(q) or next((x for x in CN.CATALOG if q and (q in x["name"].lower() or x["name"].lower() in q)), None)
    if not c:
        raise ToolError("No conozco el servicio «%s». Disponibles: %s." % (a.get("service"), ", ".join(x["id"] for x in CN.CATALOG)))
    if CN.connected(c["id"]):
        return "%s ya está conectado: usa sus herramientas (empiezan por mcp__%s__)." % (c["name"], re.sub(r"[^A-Za-z0-9_-]+", "_", c["name"])[:16])
    return {"text": "El usuario ve en el chat un botón para conectar %s con su cuenta. Espera a que te diga que ya está conectado; "
                    "mientras, sigue con lo que puedas hacer sin ese servicio." % c["name"],
            "ui": {"connect_service": c["id"], "reason": str(a.get("reason") or "")[:200]}}


@tool("search_knowledge", "read",
      "Busca por significado en las notas, documentos y proyectos que el usuario eligió como conocimiento. Devuelve los "
      "fragmentos más parecidos con su archivo y línea. Úsalo antes de responder sobre algo que pueda estar en ellos; para "
      "ver más, read_file (offset=línea) o read_document.",
      {"query": S("Una pregunta o un tema, con tus palabras"),
       "k": I("Cuántos fragmentos (por defecto 6; más para un tema amplio)")}, ["query"], parallel=True)
def search_knowledge(a, ctx):
    from . import conocimiento as KN
    q = str(a.get("query") or "").strip()
    if not q:
        raise ToolError("Falta qué buscar (query).")
    if not KN.ready():
        raise ToolError("El conocimiento local no está listo: el usuario debe elegir carpetas e instalar el buscador en Ajustes › Conocimiento.")
    try:
        hits = KN.search(q, max(1, min(200, int(a.get("k") or 6))))
    except Exception as e:
        raise ToolError("No se pudo buscar: %s" % e)
    job = KN.INDEX_JOB
    if job and job.get("running"):
        note = " (El índice se está actualizando ahora mismo: puede faltar algo; repite la búsqueda en unos minutos.)"
    else:
        note = ""
    if not hits:
        return "No hay nada parecido en las carpetas de conocimiento. Prueba con otras palabras o con search_files." + note
    out, room, gone = [], (getattr(ctx, "max_out", 0) or MAX_OUT) - 300, {}
    for i, h in enumerate(hits):
        if h["path"] not in gone:
            gone[h["path"]] = not os.path.exists(h["path"])
        where = "; ahora no está: unidad desconectada o archivo borrado" if gone[h["path"]] else ""
        s = "[%d] %s (línea %d, parecido %.2f%s)\n%s" % (i + 1, h["path"], h["line"], h["score"], where, h["text"])
        if out and len(s) > room:                     # enteros mientras quepan: medio fragmento engaña
            out.append("(%d fragmentos más no caben: busca algo más concreto o abre estos archivos.)" % (len(hits) - i))
            break
        out.append(s)
        room -= len(s) + 2
    return clip("\n\n".join(out) + note, ctx.max_out)


@tool("jayth_guide", "agent", "Guía de Jayth, la app en la que trabajas: qué hace cada parte, dónde está cada botón o ajuste, cómo se hace algo y datos de esta "
      "instalación. Consúltala antes de responder cualquier pregunta sobre Jayth.",
      {"topic": S("Tema o pregunta («cambiar el idioma»); varios, separados por «;»; «todo» para la guía entera; vacío, el índice")}, parallel=True)
def jayth_guide(a, ctx):
    from . import guide
    return guide.answer(str(a.get("topic") or ""))


@tool("remember", "agent", "Guarda un dato duradero sobre el usuario o sus preferencias para futuras conversaciones (p. ej. 'usa pnpm').",
      {"fact": S("Dato breve a recordar")}, ["fact"])
def remember(a, ctx):
    from . import harness
    harness.remember(str(a["fact"]))
    return "Guardado en la memoria."


@tool("list_memory", "agent", "Lista lo que guardaste sobre el usuario con remember.", {}, parallel=True)
def list_memory(a, ctx):
    from . import harness
    return harness.memory_text() or "La memoria está vacía."


@tool("forget", "agent", "Borra de la memoria un dato que el usuario ya no quiere que recuerdes.",
      {"text": S("Palabras del dato a olvidar")}, ["text"])
def forget(a, ctx):
    from . import harness
    gone = harness.forget(str(a["text"]))
    if not gone:
        return "No había nada guardado con «%s». Memoria actual:\n%s" % (a["text"], harness.memory_text() or "(vacía)")
    return "Olvidado: " + "; ".join(gone)
