# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Nucleo compartido por la app de escritorio y la interfaz web: ajustes, conversaciones y el proceso del modelo."""
import os, re, sys, json, math, time, uuid, shutil, functools, threading, subprocess, http.client
from . import paths, osys
from . import agent as A
from . import plazas as SEAT
from . import i18n
from .i18n import tr

paths.ensure()

NO_WINDOW = osys.NO_WINDOW

DEFAULTS = {
    "setup_done": False,
    # proveedor del modelo: "local" (llama-server gestionado por la app) o "external" (cualquier API compatible con OpenAI)
    "llm_mode": "local",
    "external_url": "http://127.0.0.1:11434/v1",
    "external_key": "",
    "external_model": "",
    "providers": [],             # servicios por API guardados: {id, name, url, key, models}
    "external_provider": "",     # id del proveedor al que pertenece el modelo externo activo
    "api_ctx_max": 200000,       # tope de conversación que se envía en cada paso a un modelo por API en la nube (0 = el del modelo)
    "subagents": "auto",         # ayudantes para subtareas de lectura (delegate): "auto" (solo con modelos por API), "on" u "off"
    # modelos locales (GGUF). Cada uno: {id, name, path, mmproj, repo, file, size, sha256, mmproj_file, mmproj_size, mmproj_sha256}
    "models": [],
    "active_model": "",
    "models_dir": paths.MODELS_DEFAULT,
    "models_ignored": [],        # archivos que el usuario quitó de la lista: no se vuelven a añadir solos
    "models_scan_init": False,   # ya se hizo la primera revisión de la carpeta de modelos
    "llama_exe": "",
    "llama_tag": "",
    "backend": "cpu",            # cpu | cuda | vulkan | metal
    "backend_auto": True,        # Jayth ofrece el motor acelerado si el equipo tiene una gráfica que no se aprovecha
    "cuda_major": "",            # con CUDA: la versión instalada del motor («13» o «12»)
    "engine_offer_seen": "",     # la última recomendación de motor que ya se ofreció (no se repite cada vez)
    "threads": max(1, (os.cpu_count() or 2) // 2),
    "threads_batch": 0,          # hilos al leer (procesar el prompt); 0 = automático (con solo procesador, todos los lógicos)
    "llm_port": 8080,
    "n_ctx": 0,                  # 0 = automatico: el maximo que admite el modelo, ajustado a la memoria (ver effective_ctx)
    "ctx_auto_migrated": False,  # el antiguo valor fijo por defecto (16384) ya se paso a automatico
    "kv_auto_migrated": False,   # el antiguo «Contexto comprimido» de fábrica (f16) ya se pasó a automático
    "gpu_layers": -1,            # -1 = automatico (--fit); 0 = solo CPU; N = capas en la GPU
    "batch_size": 0,             # cuánto texto se calcula de una vez al leer; 0 = automático, según la memoria de la gráfica (ver batch)
    "flash_attn": "auto",        # auto | on | off
    "cache_type": "auto",        # auto | f16 | q8_0 | q4_0 (contexto comprimido: menos memoria; auto = 8 bits solo si no cabe)
    "mmap": True,
    "mlock": False,
    "rpc_servers": [],           # otros equipos que prestan su gráfica o su RAM al motor (ggml-rpc-server), «IP:puerto»
    "rpc_port": 50052,           # puerto en el que este equipo se presta a otro Jayth
    "llama_extra_args": "",      # argumentos extra para llama-server (equipos grandes: -sm, -ts, -ot, --numa…)
    "spec_type": "auto",         # decodificación especulativa: auto (lo que eligió el ajuste medido) | none | draft-mtp | ngram-mod | …
    "share_model": False,        # otros equipos y programas de tu red pueden usar el modelo local (siempre con clave)
    "share_key": "",             # esa clave: se crea sola y va a la bóveda
    "memory_warned": [],         # modelos con los que ya se avisó de que la memoria va justa (no se repite)
    "rpc_mem": {},               # memoria libre que presta cada uno (lo dice el motor al cargar un modelo)
    "tuning": {},                # último ajuste medido (ajuste.py): hilos, flash attention, velocidades y aceleración elegida
    "engine_caps": {},           # qué admite el llama-server instalado (se lee de su ayuda una vez por versión)
    "warmup": True,              # precalentar instrucciones y herramientas al encender el modelo
    "slot_cache_mb": 6144,       # disco para recordar lo ya leído de las conversaciones entre sesiones (0 = no guardar)
    "autostart_llm": False,
    "idle_unload": 0,            # minutos sin uso para apagar el modelo (0 = nunca)
    # generacion
    "min_p": 0.0,
    "repeat_penalty": 1.0,
    "seed": -1,
    "sampling": "auto",          # auto = valores recomendados para la familia del modelo | custom = los de abajo
    # conectores MCP: [{name, command, args:[...], env:{}, enabled}]
    "mcp_servers": [],
    # proyectos del modo Code
    "projects": [],
    "projects_removed": [],      # ids quitados de la lista a propósito: recover_projects() no los devuelve
    "active_project": "",
    "app_mode": "chat",          # chat | code (ultimo modo usado)
    "layout": {},                # distribucion de paneles: anchos, plegados, lados (la guarda la ventana sola)
    "editor_wrap": False,        # editor de Jayth Code: ajustar las lineas largas al ancho (Alt+Z)
    "editor_autosave": "delay",  # guardado automatico: delay (tras 1 s sin escribir) | focus (al cambiar de pestaña o ventana) | off
    "preview_modes": {},         # por extension: "preview" o "code" (Markdown y CSV se abren formateados)
    # interfaz
    "ui_language": "auto",       # auto (el del sistema) | es | en | pt  (ver i18n.py; se aplica al reiniciar)
    "theme": "system",           # system | dark | light
    "font_scale": 100,
    "user_name": "",
    "start_with_windows": False,
    "close_to_tray": False,
    "notifications": True,
    "quick_hotkey": "Ctrl+Alt+J",       # atajo global de la ventana rápida (vacío = desactivado). Ctrl+Alt+Espacio lo usa
                                        # la app de Claude y Alt+Espacio la de ChatGPT: se evita chocar con ellas
    "custom_titlebar": True,     # barra de titulo integrada en la ventana (como las apps de escritorio modernas)
    "animations": True,
    # novedades
    "auto_update_check": True,   # avisar cuando haya una version nueva de Jayth
    "auto_install_updates": True,   # bajarla en segundo plano e instalarla al cerrar Jayth (o al pulsar «Reiniciar para actualizar»)
    "model_news": True,          # avisar cuando se publiquen versiones nuevas de tus modelos
    "model_news_seen": [],
    "comp_mode": "avisar",        # componentes (motores, modelos de imagen/voz/memoria, entornos): avisar, auto o manual
    "comp_modes": {},             # el modo de cada componente que no siga el general
    "comp_keep": "anterior",      # versiones anteriores: anterior (una), ultima (ninguna) o todas
    "comp_checked": 0,            # última búsqueda de versiones nuevas
    "comp_seen": [],              # avisos ya mostrados («componente@versión»)
    "comp_last": {},              # última actualización de cada componente (para volver atrás si falla)
    "comp_bad": {},               # versiones de motores con las que el modelo no arrancó: no se ofrecen otra vez
    "comp_pending": [],           # carpetas por borrar que estaban en uso
    "knowledge_model": "",        # modelo de la memoria (vacío: el primero)
    "tts_rates": {},              # velocidad medida de cada voz en este equipo (segundos por segundo de audio)
    "clone_cost": {},             # lo que tarda cada modelo de voz en analizar 1 s de una voz propia en este equipo
    "music_model": "",            # modelo de música (vacío: el descargado, o YuE2)
    # personalizacion
    "assistants": [],            # asistentes propios: {id, name, instructions, files}
    "skills_disabled": [],       # habilidades apagadas (por su id de carpeta)
    "voice_model": "auto",       # modelo de dictado: auto (según el equipo), tiny, base, small, medium, large-v3-turbo o large-v3
    "voice_lang": "",            # idioma del dictado ("" = el de la interfaz, "auto" = detectarlo, o un código)
    "voice_rate": 0.0,           # velocidad de lectura en voz alta (-1 a 1)
    "tts_voice": "auto",         # voz para leer: auto (natural si está preparada) | kokoro | azure | system
    "tts_gender": "f",           # tipo de voz: f (mujer) | m (hombre). El formato antiguo «kokoro:f» también se entiende
    "tts_llama_model": "zonos3", # modelo de voz de llama.cpp (voces.VOICE_MODELS)
    "tts_voices": {},            # voz elegida por idioma: {"es": "Ximena_es_F_1"} o una propia {"es": "mia:<id>"}
    "tts_api_url": "",           # servidor de voz compatible con OpenAI (/v1/audio/speech)
    "tts_api_key": "",           # su clave (va a la bóveda)
    "tts_api_model": "",
    "tts_api_voice": "",
    "azure_speech_key": "",      # clave de Azure Speech (va a la bóveda, como las de API)
    "azure_speech_region": "eastus",
    "download_connections": 6,   # conexiones simultáneas al descargar modelos (1 = una sola, como antes)
    "tasks": [],             # tareas programadas (ver schedule.py)
    "memory_enabled": True,      # usar y guardar la memoria entre conversaciones
    "about_me": "",
    "response_style": "",
    "response_language": "auto",
    # agente
    "workspace": paths.WORKSPACE_DEFAULT,
    "mode": "auto",              # readonly | plan | ask | edits | auto (por defecto el agente decide solo)
    "thinking": False,           # se deriva del esfuerzo (se conserva por compatibilidad)
    "effort": "",                # low | medium | high: cuanto razona el modelo antes de responder ("" = segun 'thinking')
    # estos cuatro: 0 = automático, según lo que admite el modelo en uso (capacidad.py); un valor puesto a mano manda siempre
    "max_tokens": 0,
    "max_steps": 0,
    "spend_alert_conv": 0.0,     # modelos por API: avisar al superar estos US$ en una conversación (0 = nunca)
    "spend_alert_day": 0.0,      # …o en el día, sumando todas
    "spend_alert_pause": False,  # al avisar, la tarea espera a que digas si sigue
    "temperature": 0.7,
    "top_p": 0.9,
    "top_k": 20,
    "vision": True,
    "keep_images": 0,
    "max_tool_output": 0,
    "limits_auto_migrated": False,   # los topes fijos de fábrica de antes ya pasaron a automáticos
    "command_timeout": 60,
    "auto_allow_commands": [],   # prefijos de comandos que se permiten sin preguntar (p. ej. "git status")
    "always_allow": [],          # permisos que el usuario dijo «Permitir siempre»: cat:exec, peligro:instalar… (agent._perm_info)
    "approval_timeout": 10,      # minutos sin respuesta a un permiso: se da por denegado y el agente sigue (0 = esperar siempre)
    "tools_disabled": [],
    "tools_mode": "auto",        # auto: herramientas básicas + grupos a demanda (agent.GROUPS) | all: todas siempre
    "web_access": True,
    "computer_control": True,
    "search_provider": "auto",   # auto (DuckDuckGo + Wikipedia) | brave | searxng
    "brave_key": "",
    "searxng_url": "",
    "custom_instructions": "",
    # imágenes (imagegen.py: stable-diffusion.cpp en el propio equipo)
    "image_gen": True,           # ofrecer al agente la herramienta generate_image
    "image_model": "auto",        # auto: rápido (Segmind Vega RT) sin tarjeta gráfica y FLUX.2 [klein] con ella
    "image_size": "auto",        # auto (512 sin tarjeta gráfica, 1024 con ella) | 512 | 768 | 1024
    "image_dir": "",             # carpeta donde se guardan ("" = «imagenes» dentro de la carpeta de trabajo)
    # conocimiento local (conocimiento.py): carpetas donde el agente busca por significado
    "knowledge_folders": [],
    "knowledge_auto": True,      # actualizar el índice al abrir Jayth (solo lee lo que cambió)
    "knowledge_indexed": "",
}

# Ajustes que solo se aplican al reiniciar el motor
RESTART_KEYS = {"threads", "threads_batch", "n_ctx", "gpu_layers", "batch_size", "flash_attn", "cache_type", "mmap", "mlock", "llm_port", "vision", "backend", "llama_exe",
                "rpc_servers", "llama_extra_args", "share_model",
                "spec_type", "tuning"}
LAST_USE = [time.time()]   # ultima actividad del agente (para apagar el modelo por inactividad)
SLOT_DIR = os.path.join(paths.HOME, "cache", "slots")   # lo que el motor ya leyó de cada conversación
SLOT_MIN_TOKENS = 1200     # por debajo, releer cuesta menos que un archivo
SLOT_SAVE_EVERY = 1000     # tokens nuevos desde el último guardado para volver a guardar al acabar un turno
SLOT_MAX_FILES = 8
SLOT_MAX_BASES = 3         # precalentamientos guardados (uno por combinación de instrucciones y herramientas)
SLOT_FREE_MIN = 3 << 30    # no se guarda si quedan menos de 3 GB libres en el disco


# ---------------------------------------------------------------- ajustes
def _plain(x):
    """Copia independiente y comparable (como queda en el JSON): tuplas -> listas, sin referencias compartidas."""
    return json.loads(json.dumps(x, ensure_ascii=False))


def _id_list(x):
    return isinstance(x, list) and all(isinstance(i, dict) and "id" in i for i in x)


def _merge_ids(base, mine, disk):
    """Mezcla una lista de elementos con «id» (proyectos, modelos…): lo que este proceso añadió, cambió o quitó desde
    la última vez que leyó el archivo, aplicado encima de lo que hay ahora en el disco (lo que añadió otro se respeta)."""
    b = {i["id"]: i for i in base}
    m = {i["id"]: i for i in mine}
    out = [i for i in disk if not (i["id"] in b and i["id"] not in m)]      # lo que se quitó aquí
    pos = {i["id"]: n for n, i in enumerate(out)}
    for i in mine:
        k = i["id"]
        if k not in b:                         # añadido aquí
            if k in pos:
                out[pos[k]] = i
            else:
                pos[k] = len(out)
                out.append(i)
        elif i != b[k] and k in pos:           # cambiado aquí (si otro lo quitó mientras tanto, se respeta)
            out[pos[k]] = i
    return out


class _FileLock:
    """Cerrojo entre procesos (otro Jayth, la ventana rápida, una tarea programada) para leer-mezclar-escribir los
    ajustes de una vez. Si no se consigue en unos segundos se sigue sin él: mejor guardar que perder el cambio."""

    def __init__(self, path, timeout=3.0):
        self.path, self.timeout, self.f, self.held = path, timeout, None, False

    def __enter__(self):
        try:
            self.f = open(self.path, "a+")
        except OSError:
            return self
        end = time.time() + self.timeout
        while True:
            try:
                if osys.WIN:
                    import msvcrt
                    self.f.seek(0)
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.held = True
                return self
            except OSError:
                if time.time() > end:
                    return self
                time.sleep(0.05)

    def __exit__(self, *a):
        if self.f:
            try:
                if self.held:
                    if osys.WIN:
                        import msvcrt
                        self.f.seek(0)
                        msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(self.f.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            self.f.close()
        return False


BACKUPS_KEPT = 10        # copias diarias de los ajustes en data/respaldos

# Claves de API: en settings.json (y en sus respaldos) solo queda esta marca; la clave va cifrada en la bóveda
# (boveda.py: DPAPI en Windows, atada a la cuenta del usuario). Antes iban en claro y una herramienta del agente que
# leyera los ajustes las veía (y las mandaba al modelo). En memoria los ajustes siguen teniendo la clave.
SECRET_KEYS = ("external_key", "brave_key", "azure_speech_key", "tts_api_key", "share_key")
VAULT_REF = "@boveda"
_VAULT_SEEN = {}         # nombre en la bóveda -> último valor leído o escrito (para no reescribirla en cada guardado)


def _vault_name(k, pid=None):
    return "ajustes:" + k if pid is None else ("ajustes:conector:" if k == "mcp" else "ajustes:proveedor:") + str(pid)


def _vault_get(name):
    """La clave guardada, o la marca si no se puede leer (otra cuenta u otro equipo): así nunca se pierde por un fallo
    al leerla (al guardar, la marca se queda como está) y el servicio contesta «clave no válida», que se entiende."""
    from . import boveda as B
    d = B.get(name)
    if isinstance(d, dict) and isinstance(d.get("v"), str):
        _VAULT_SEEN[name] = d["v"]
        return d["v"]
    return VAULT_REF


def _vault_put(name, value):
    from . import boveda as B
    if _VAULT_SEEN.get(name) == value:
        return
    if value:
        B.put(name, {"v": value})
    else:
        B.delete(name)
    _VAULT_SEEN[name] = value


# Los conectores propios llevan sus claves en las cabeceras (Authorization…) o en las variables de su programa (…_TOKEN):
# todos esos valores van juntos a la bóveda, y en el archivo queda la marca en cada uno.
MCP_SECRETS = ("headers", "env")


def _mcp_reveal(m):
    if not isinstance(m, dict) or not any(VAULT_REF in (m.get(part) or {}).values() for part in MCP_SECRETS if isinstance(m.get(part), dict)):
        return m
    try:
        kept = json.loads(_vault_get(_vault_name("mcp", m.get("name"))))
    except ValueError:                           # (no se pudo leer: se queda la marca y no se pierde nada al guardar)
        return m
    m = dict(m)
    for part in MCP_SECRETS:
        if isinstance(m.get(part), dict):
            m[part] = {k: (kept.get(part) or {}).get(k, x) if x == VAULT_REF else x for k, x in m[part].items()}
    return m


def _mcp_hide(m):
    if not isinstance(m, dict):
        return m
    vals = {part: {k: x for k, x in m[part].items() if x not in ("", None)} for part in MCP_SECRETS if isinstance(m.get(part), dict)}
    if not any(vals.values()):
        return m
    if not any(x == VAULT_REF for d in vals.values() for x in d.values()):        # con alguna marca suelta: no se pudo leer; no se pisa
        _vault_put(_vault_name("mcp", m.get("name")), json.dumps(vals, ensure_ascii=False, sort_keys=True))
    elif not all(x == VAULT_REF for d in vals.values() for x in d.values()):
        try:
            kept = json.loads(_vault_get(_vault_name("mcp", m.get("name"))))
        except ValueError:
            return m                             # sin poder leer lo guardado no se puede mezclar: lo nuevo se queda donde está
        for part, d in vals.items():
            for k, x in d.items():
                if x == VAULT_REF:
                    d[k] = (kept.get(part) or {}).get(k, "")
        _vault_put(_vault_name("mcp", m.get("name")), json.dumps(vals, ensure_ascii=False, sort_keys=True))
    return dict(m, **{part: {k: (VAULT_REF if x not in ("", None) else x) for k, x in m[part].items()} for part in vals})


def _reveal(d):
    """Lo leído del disco, con las claves sacadas de la bóveda."""
    if not isinstance(d, dict):
        return d
    d = dict(d)
    for k in SECRET_KEYS:
        if d.get(k) == VAULT_REF:
            d[k] = _vault_get(_vault_name(k))
    if isinstance(d.get("providers"), list):
        d["providers"] = [dict(p, key=_vault_get(_vault_name("key", p.get("id"))))
                          if isinstance(p, dict) and p.get("key") == VAULT_REF else p for p in d["providers"]]
    if isinstance(d.get("mcp_servers"), list):
        d["mcp_servers"] = [_mcp_reveal(m) for m in d["mcp_servers"]]
    return d


def _hide(d, before=None):
    """Lo que se escribe en el disco: cada clave a la bóveda y en el archivo solo la marca. Las de los proveedores que
    ya no están se borran de la bóveda."""
    d = dict(d)
    for k in SECRET_KEYS:
        x = d.get(k)
        if isinstance(x, str) and x != VAULT_REF:
            _vault_put(_vault_name(k), x)
            d[k] = VAULT_REF if x else ""
    if isinstance(d.get("providers"), list):
        out = []
        for p in d["providers"]:
            if isinstance(p, dict) and isinstance(p.get("key"), str) and p["key"] != VAULT_REF:
                _vault_put(_vault_name("key", p.get("id")), p["key"])
                p = dict(p, key=VAULT_REF if p["key"] else "")
            out.append(p)
        d["providers"] = out
        now = {p.get("id") for p in out if isinstance(p, dict)}
        for p in (before or {}).get("providers") or []:
            if isinstance(p, dict) and p.get("id") not in now:
                _vault_put(_vault_name("key", p.get("id")), "")
    if isinstance(d.get("mcp_servers"), list):
        d["mcp_servers"] = [_mcp_hide(m) for m in d["mcp_servers"]]
        now = {m.get("name") for m in d["mcp_servers"] if isinstance(m, dict)}
        for m in (before or {}).get("mcp_servers") or []:
            if isinstance(m, dict) and m.get("name") not in now and any(m.get(part) for part in MCP_SECRETS):
                _vault_put(_vault_name("mcp", m.get("name")), "")
    return d


def _plain_secrets(d):
    """True si d (tal como está en un archivo) tiene alguna clave en claro."""
    if not isinstance(d, dict):
        return False
    return (any(isinstance(d.get(k), str) and d[k] not in ("", VAULT_REF) for k in SECRET_KEYS)
            or any(isinstance(p, dict) and isinstance(p.get("key"), str) and p["key"] not in ("", VAULT_REF)
                   for p in d.get("providers") or [] if isinstance(d.get("providers"), list))
            or any(x not in ("", None, VAULT_REF) for m in (d.get("mcp_servers") if isinstance(d.get("mcp_servers"), list) else [])
                   if isinstance(m, dict) for part in MCP_SECRETS if isinstance(m.get(part), dict) for x in m[part].values()))


def _scrub_copies():
    """Quita las claves en claro de los respaldos de los ajustes y de las copias de un archivo dañado (versiones
    anteriores las guardaban así). Pone la marca: si alguien restaura una copia, usa la clave de la bóveda."""
    cands = []
    d = os.path.join(paths.DATA, "respaldos")
    if os.path.isdir(d):
        cands += [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".json")]
    cands += [os.path.join(paths.DATA, f) for f in os.listdir(paths.DATA) if f.startswith("settings.json.danado-")]
    for f in cands:
        try:
            with open(f, "r", encoding="utf-8-sig") as h:
                data = json.load(h)
            if not _plain_secrets(data):
                continue
            for k in SECRET_KEYS:
                if isinstance(data.get(k), str) and data[k]:
                    data[k] = VAULT_REF
            if isinstance(data.get("providers"), list):
                data["providers"] = [dict(p, key=VAULT_REF) if isinstance(p, dict) and p.get("key") else p for p in data["providers"]]
            if isinstance(data.get("mcp_servers"), list):
                data["mcp_servers"] = [dict(m, **{part: {k: VAULT_REF if x else x for k, x in m[part].items()}
                                                  for part in MCP_SECRETS if isinstance(m.get(part), dict)})
                                       if isinstance(m, dict) else m for m in data["mcp_servers"]]
            tmp = f + ".tmp"
            with open(tmp, "w", encoding="utf-8") as h:
                h.write(json.dumps(data, indent=2, ensure_ascii=False))
            os.replace(tmp, f)
        except (OSError, ValueError):
            pass


LOAD_PROBLEMS = []           # lo que no se pudo leer bien (textos para el usuario): al arrancar o al abrir una conversación


def _load_problem(text):
    if text not in LOAD_PROBLEMS:
        LOAD_PROBLEMS.append(text)


class Settings:
    """Ajustes en data/settings.json.

    Varios procesos pueden tenerlos abiertos a la vez (dos ventanas de Jayth, la ventana rápida, una tarea programada).
    Antes cada uno escribía su copia entera en memoria y el último en guardar borraba lo que hubieran cambiado los demás
    (proyectos y modelos incluidos). Ahora cada guardado relee el archivo y aplica encima solo lo que cambió este proceso,
    y si otro proceso lo cambió, snapshot() lo recoge. Además se guarda una copia por día en data/respaldos."""

    def __init__(self):
        self.path = os.path.join(paths.DATA, "settings.json")
        self.lock = threading.Lock()
        self._ws_bad = ("", 0.0)               # carpeta de trabajo que no está (disco desconectado) y cuándo se comprobó
        self.v = dict(DEFAULTS)
        self.load_error = ""
        self.save_error = ""                   # último guardado fallido (la ventana lo avisa y se reintenta)
        self._extra = {}                       # claves de una versión más nueva de Jayth: se conservan al guardar
        self._base = _plain(self.v)            # lo que había en el disco la última vez que se leyó o se escribió
        self._sig = None
        self._checked = 0.0
        disk = {}
        if os.path.isfile(self.path):
            for attempt in range(3):          # otro proceso podria estar escribiendolo en ese instante
                try:
                    with open(self.path, "r", encoding="utf-8-sig") as f:
                        raw = json.load(f)
                    disk = _reveal(raw)
                    self.v.update({k: x for k, x in disk.items() if k in DEFAULTS})
                    self._extra = {k: x for k, x in disk.items() if k not in DEFAULTS}
                    self._base = _plain(self.v)
                    self._sig = self._stat()
                    break
                except Exception as e:
                    if attempt == 2:
                        # no empezar de cero en silencio: conservar una copia del archivo danado
                        bak = self.path + ".danado-%d.json" % int(time.time())
                        try:
                            os.replace(self.path, bak)
                        except OSError:
                            pass
                        self.load_error = tr("No se pudieron leer tus ajustes (%s). Se guardó una copia en %s.") % (e, bak)
                    time.sleep(0.3)
        if not self.v.get("kv_auto_migrated"):
            if self.v.get("cache_type") == "f16":    # el valor de fábrica anterior: pasa a automático
                self.v["cache_type"] = "auto"
            self.v["kv_auto_migrated"] = True
        if not self.v.get("ctx_auto_migrated"):
            # antes el contexto era 16 000 fijo por defecto: pasa a automático (el máximo del modelo que quepa en memoria)
            if int(self.v.get("n_ctx") or 0) == 16384:
                self.v["n_ctx"] = 0
            self.v["ctx_auto_migrated"] = True
        if not self.v.get("limits_auto_migrated"):
            # topes de fábrica de antes, iguales para un modelo de 1 000 millones de parámetros y para el mejor por API
            for k, old in (("max_tokens", 4096), ("max_steps", 30), ("keep_images", 1), ("max_tool_output", 8000), ("batch_size", 512)):
                if self.v.get(k) == old:
                    self.v[k] = 0
                elif k == "keep_images" and disk.get(k) == 0:
                    self.v[k] = 1                # («ninguna» era un 0, que ahora es automático: lo más parecido)
            self.v["limits_auto_migrated"] = True
        old_ws = os.path.join(os.path.dirname(paths.WORKSPACE_DEFAULT), "AgenteLocal")
        if os.path.normcase(os.path.normpath(self.v["workspace"])) == os.path.normcase(old_ws):
            self.v["workspace"] = paths.WORKSPACE_DEFAULT   # carpeta del nombre provisional anterior (Documentos\AgenteLocal)
        try:                                    # claves en claro de una versión anterior: a la bóveda, y fuera de las copias
            if os.path.isfile(self.path) and _plain_secrets(self._read_disk(raw=True)):
                with self.lock:
                    self._save()
                if not self.save_error:
                    _scrub_copies()
        except Exception:
            pass

    def update(self, new):
        with self.lock:
            for k, x in new.items():
                if k not in DEFAULTS:
                    continue
                dv = DEFAULTS[k]
                try:
                    if isinstance(dv, list):
                        x = list(x)
                    elif isinstance(dv, dict):
                        x = dict(x)
                    elif isinstance(dv, bool):
                        x = x if isinstance(x, bool) else str(x).lower() in ("1", "true", "on", "yes", "si", "sí")
                    elif isinstance(dv, int):
                        x = int(float(x))
                    elif isinstance(dv, float):
                        x = float(x)
                    else:
                        x = str(x)
                except (TypeError, ValueError):
                    continue
                if k == "mode" and x not in A.MODES:
                    continue
                self.v[k] = x
            self._save()

    # --- disco
    def _stat(self):
        try:
            st = os.stat(self.path)
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def _read_disk(self, raw=False):
        """El archivo de ajustes con las claves ya sacadas de la bóveda (raw: tal cual está en el disco)."""
        try:
            with open(self.path, "r", encoding="utf-8-sig") as f:
                d = json.load(f)
            return (d if raw else _reveal(d)) if isinstance(d, dict) else None
        except (OSError, ValueError):
            return None

    def _mine(self):
        """Claves que este proceso cambió desde la última lectura/escritura del archivo."""
        return {k for k, x in self.v.items() if _plain(x) != self._base.get(k, object())}

    def _refresh(self):
        """Si otro proceso guardó los ajustes, recoger lo suyo (sin perder lo que este aún no guardó). Bajo self.lock."""
        now = time.monotonic()
        if now - self._checked < 1.0:
            return
        self._checked = now
        sig = self._stat()
        if sig is None or sig == self._sig:
            return
        disk = self._read_disk()
        if disk is None:
            return
        mine = self._mine()
        for k, x in disk.items():
            if k in DEFAULTS:
                if k not in mine:
                    self.v[k] = x
                    self._base[k] = _plain(x)
            else:
                self._extra[k] = x
        self._sig = sig

    def _backup(self):
        """Una copia por día del archivo tal como estaba antes de cambiarlo (data/respaldos/settings-AAAAMMDD.json)."""
        try:
            d = os.path.join(paths.DATA, "respaldos")
            dst = os.path.join(d, "settings-%s.json" % time.strftime("%Y%m%d"))
            if os.path.exists(dst) or not os.path.isfile(self.path):
                return
            os.makedirs(d, exist_ok=True)
            import shutil
            shutil.copy2(self.path, dst)
            old = sorted(f for f in os.listdir(d) if f.startswith("settings-") and f.endswith(".json"))
            for f in old[:-BACKUPS_KEPT]:
                os.remove(os.path.join(d, f))
        except OSError:
            pass

    def _write(self, data):
        text = json.dumps(data, indent=2, ensure_ascii=False)
        tmp = "%s.%d.tmp" % (self.path, os.getpid())      # uno por proceso: dos Jayth no escriben el mismo temporal
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        wait = 0.02
        for attempt in range(15):              # algo más de 2 s en total (se guarda desde la ventana: que no se congele)
            try:
                os.replace(tmp, self.path)
                return
            except PermissionError:
                # Windows: el antivirus, el indexador u otro programa pueden tener el archivo abierto un momento
                time.sleep(wait)
                wait = min(wait * 1.5, 0.2)
        try:                                   # último recurso: escribir encima (no es atómico, pero no se pierde el cambio)
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(text)
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass

    def _save(self):
        """Guarda bajo self.lock: relee el archivo, aplica encima lo que cambió este proceso y escribe el resultado.
        Nunca lanza la excepción a quien llamó (antes, en Windows, un archivo bloqueado hacía que el cambio se quedara
        solo en memoria sin avisar): si falla, queda en save_error, la ventana lo muestra y se reintenta solo."""
        try:
            with _FileLock(self.path + ".lock"):
                disk = self._read_disk() if os.path.isfile(self.path) else None
                cur = _plain(self.v)
                if disk is None:
                    merged = dict(self._extra, **cur)
                else:
                    merged = dict(disk)
                    for k, x in cur.items():
                        b = self._base.get(k, object())
                        if x == b and k in merged:
                            continue                       # no lo tocó este proceso: vale lo que haya en el disco
                        if _id_list(x) and _id_list(b) and _id_list(merged.get(k)):
                            merged[k] = _merge_ids(b, x, merged[k])
                        else:
                            merged[k] = x
                self._backup()
                self._write(_hide(merged, disk))
                self.v.update({k: x for k, x in merged.items() if k in DEFAULTS})
                self._extra = {k: x for k, x in merged.items() if k not in DEFAULTS}
                self._base = _plain(self.v)
                self._sig = self._stat()
                self.save_error = ""
        except Exception as e:
            self.save_error = "%s: %s" % (type(e).__name__, e)
            try:
                with open(os.path.join(paths.DATA, "ajustes_errores.log"), "a", encoding="utf-8") as f:
                    f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), self.save_error))
            except OSError:
                pass

    def retry_save(self):
        """Vuelve a intentar un guardado que falló. Devuelve True si ya no queda nada pendiente."""
        with self.lock:
            if self.save_error:
                self._save()
            return not self.save_error

    def snapshot(self):
        with self.lock:
            self._refresh()
            v = dict(self.v)
        v["workspace"] = self._workspace(v["workspace"])
        return v

    def _workspace(self, want):
        """La carpeta de trabajo, o la de fábrica mientras la elegida no esté (un disco externo o de red desconectado: antes
        Jayth no arrancaba). El ajuste no se toca: en cuanto vuelva el disco, se usa otra vez."""
        bad, t = self._ws_bad
        if want != bad or time.monotonic() - t > 20:         # (mirar un disco de red que no responde tarda: no en cada consulta)
            try:
                os.makedirs(want, exist_ok=True)
                self._ws_bad = ("", 0.0)
                return want
            except OSError:
                self._ws_bad = (want, time.monotonic())
                _load_problem(tr("La carpeta de trabajo «%s» no está disponible (¿un disco desconectado?). Mientras tanto se "
                                 "usa «%s».") % (want, paths.WORKSPACE_DEFAULT))
        os.makedirs(paths.WORKSPACE_DEFAULT, exist_ok=True)
        return paths.WORKSPACE_DEFAULT

    def ready(self):
        """True si hay un proveedor de modelo utilizable."""
        return not_ready(self.snapshot()) == ""

    def update_model(self, mid, **kw):
        """Cambia unos campos de un modelo de la lista (sin pisar lo que otro hilo haya cambiado en los demás)."""
        with self.lock:
            self.v["models"] = [dict(x, **kw) if x.get("id") == mid else x for x in self.v["models"]]
            self._save()

    # --- registro de modelos
    def add_model(self, m, activate=True):
        with self.lock:
            ms = [x for x in self.v["models"] if x.get("id") != m["id"]]
            ms.append(m)
            self.v["models"] = ms
            if activate or not self.v["active_model"]:
                self.v["active_model"] = m["id"]
            self._save()

    # --- proyectos (modo Code): {id, name, path, instructions, created}
    def add_project(self, name, path, instructions=""):
        p = {"id": uuid.uuid4().hex[:10], "name": name.strip() or os.path.basename(path), "path": os.path.normpath(path),
             "instructions": instructions, "created": time.time()}
        os.makedirs(p["path"], exist_ok=True)
        with self.lock:
            self.v["projects"] = self.v["projects"] + [p]
            self.v["active_project"] = p["id"]
            self._save()
        return p

    def update_project(self, pid, **kw):
        with self.lock:
            self.v["projects"] = [dict(p, **kw) if p["id"] == pid else p for p in self.v["projects"]]
            self._save()

    def remove_project(self, pid):
        """Quita el proyecto de la lista (no borra su carpeta)."""
        with self.lock:
            self.v["projects"] = [p for p in self.v["projects"] if p["id"] != pid]
            self.v["projects_removed"] = (self.v.get("projects_removed") or [])[-200:] + [pid]
            if self.v["active_project"] == pid:
                self.v["active_project"] = self.v["projects"][0]["id"] if self.v["projects"] else ""
            self._save()

    def remove_model(self, mid):
        with self.lock:
            self.v["models"] = [x for x in self.v["models"] if x.get("id") != mid]
            if self.v["active_model"] == mid:
                self.v["active_model"] = self.v["models"][0]["id"] if self.v["models"] else ""
            self._save()


def active_model(cfg):
    for m in cfg.get("models", []):
        if m.get("id") == cfg.get("active_model"):
            return m
    return None


def not_ready(cfg):
    """Por qué no se puede usar todavía el modelo: "" (todo bien), "setup" (sin configurar), "no_model" (no hay
    ninguno elegido), "model_file" (su archivo no está donde se guardó) o "engine" (falta llama-server)."""
    if not cfg["setup_done"]:
        return "setup"
    if cfg["llm_mode"] == "external":
        return "" if cfg["external_url"] else "setup"
    m = active_model(cfg)
    if not m:
        return "no_model"
    from .relocate import files_ok
    if not files_ok(m):
        return "model_file"
    return "" if os.path.isfile(cfg["llama_exe"]) else "engine"


def models_dir(cfg=None):
    """Carpeta para las descargas nuevas: la elegida o, si su disco no está conectado, la predeterminada."""
    d = (cfg or SET.snapshot()).get("models_dir") or paths.MODELS_DEFAULT
    anchor = os.path.splitdrive(os.path.abspath(d))[0] or ""
    if osys.WIN and anchor and not os.path.isdir(anchor + "\\"):
        return paths.MODELS_DEFAULT
    from .relocate import _drive_of
    drv = "" if osys.WIN else _drive_of(d)
    return paths.MODELS_DEFAULT if drv and not os.path.isdir(drv) else d


def threads_batch(cfg):
    """Hilos para leer (procesar lo que le llega al modelo). Automático: con solo procesador, todos los hilos lógicos.
    Medido en un i5-8250U (4 núcleos, 8 hilos) con llama-bench: leer fue un 37-46 % más rápido con 8 hilos que con 4 en
    Gemma 4 E4B, gpt-oss-20b y Qwen 27B, mientras que escribir (que depende de la memoria) iba mejor con los 4 núcleos."""
    tb = int(cfg.get("threads_batch") or 0)
    if tb > 0:
        return tb
    t = int(cfg["threads"])
    if cfg.get("backend", "cpu") != "cpu":
        return t                                # con gráfica, leer lo hace ella
    return max(t, os.cpu_count() or t)


def model_title(m):
    """Nombre limpio para mostrar (familia, versión, tamaño y variante; sin cuantización)."""
    from .provision import pretty_name
    return pretty_name(m.get("repo") or m.get("file") or m.get("name") or "") if m else ""


def model_quant(m):
    """Variante del modelo (Q4_K_M…): la guardada al instalarlo; si no consta, la que indique el nombre del archivo."""
    from .provision import quant_label
    if m and m.get("quant"):
        return str(m["quant"])
    f = os.path.basename(m.get("file") or m.get("path") or "") if m else ""
    q = quant_label(f) if f else ""
    return "" if q == f else q


# ---------------------------------------------------------------- qué sabe hacer un modelo instalado
def _file_sig(path):
    try:
        st = os.stat(path)
        return "%d-%d" % (st.st_size, int(st.st_mtime))
    except OSError:
        return ""


def model_files(path):
    """Todos los archivos de un modelo: los muy grandes vienen partidos («…-00001-of-00004.gguf») y se abre el primero."""
    m = re.search(r"^(.*-)(\d{5})(-of-)(\d{5})(\.gguf)$", path or "", re.I)
    if not m:
        return [path] if path else []
    return ["%s%05d%s%s%s" % (m.group(1), i, m.group(3), m.group(4), m.group(5)) for i in range(1, int(m.group(4)) + 1)]


def _weight(path):
    """Lo que pesa un modelo, con todas sus partes (contando solo la primera, uno de 135 GB parecía de 5 MB)."""
    n = 0
    for p in model_files(path):
        try:
            n += os.path.getsize(p)
        except OSError:
            pass
    return n


def read_caps(m):
    """Lee del propio GGUF (sin internet) si el modelo usa herramientas y si razona; la visión depende de que tenga
    instalado su proyector (mmproj). Tarda ~1-2 s por el vocabulario: el resultado se guarda en el modelo."""
    from . import gguf, provision as P
    path = m.get("path", "")
    caps = {"lazy": 0, "sig": _file_sig(path), "v": CAPS_V, "vision": bool(m.get("mmproj") and os.path.isfile(m["mmproj"]))}
    try:
        tensors = {}
        meta = gguf.read_meta(path, tensors=tensors)      # completo: los datos de capas compartidas o por ventana pueden ir tras la plantilla
        tpl = str(meta.get("tokenizer.chat_template") or "")
        think = bool(P._THINK_TPL.search(tpl)) if tpl else False
        caps["params_b"], caps["active_b"] = model_size(meta, path)
        caps["lazy"] = lazy_bytes(path, tensors)
        caps.update(tools=bool(P._TOOLS_TPL.search(tpl)) if tpl else bool(P._TOOLS_NAME.search(m.get("repo") or path)),
                    think=think, think_style=think_style(tpl, think), efforts=A.API.template_levels(tpl) if think else [], arch=str(meta.get("general.architecture") or ""),
                    ctx=next((int(v) for k, v in meta.items() if k.endswith(".context_length") and isinstance(v, int)), 0),
                    kv=_kv_elems(meta), win=_win_elems(meta), source="gguf")
    except (OSError, ValueError):
        name = m.get("repo") or path                      # archivo ilegible o ausente: se deduce del nombre
        caps.update(tools=bool(P._TOOLS_NAME.search(name)), think=False, think_style="none", arch="", ctx=0, kv=0, source="nombre")
    return caps


def lazy_sum(tensors):
    return sum(size for name, size in tensors.items() if name.startswith("per_layer_token_embd.") and size > 4 << 30)


def lazy_bytes(path, first):
    """Lo que ocupa la tabla de vectores por capa (Qwen4, Gemma 3n/4…) si pasa de 4 GB: a partir de ahí el motor no la carga en
    memoria, lee del disco las filas que necesita. En Qwen4 35B son 11,5 de sus 23 GB. first: los tensores del primer archivo, ya leídos; aquí se miran los de las demás partes."""
    from . import gguf
    found = [first]
    for p in model_files(path)[1:]:
        t = {}
        try:
            gguf.read_meta(p, {"general.alignment"}, tensors=t)
        except (OSError, ValueError):
            continue
        found.append(t)
    return sum(map(lazy_sum, found))


def model_size(meta, path=""):
    """(miles de millones de parámetros en total, activos por token; 0 si no se sabe). Del nombre del modelo («27B»,
    «23B-A3B», «26B-A4B») o, si no lo dice, estimado por el tamaño del archivo (unos 4,8 bits por parámetro)."""
    names = " ".join(str(meta.get(k) or "") for k in ("general.basename", "general.name", "general.size_label")) + " " + os.path.basename(path or "")
    total = [float(x) for x in re.findall(r"(?<![A-Za-z0-9.xX])(\d+(?:\.\d+)?)\s?B(?![A-Za-z])", names)]
    active = [float(x) for x in re.findall(r"(?<![A-Za-z0-9])A(\d+(?:\.\d+)?)B(?![A-Za-z])", names)]
    t = max(total) if total else 0.0
    if not t:
        t = round(_weight(path) * 8 / 4.8 / 1e9, 1)
    a = min(active) if active else t
    return t, a


def think_budgets(params_b, n_ctx=0):
    """Tope de razonamiento (tokens) de cada nivel para los modelos que solo encienden o apagan el razonamiento o que
    razonan siempre. Crece con el tamaño del modelo: un modelo pequeño que piensa mucho se suele quedar dando vueltas,
    uno grande aprovecha pensar más. «Alto» no tiene tope a partir de unos 100 000 millones de parámetros. Nunca más de
    un tercio de la memoria de la conversación. 0 = sin razonar; None = sin tope."""
    p = max(0.5, float(params_b or 8))
    med = int(min(16384, max(512, 512 * p ** 0.5))) // 256 * 256
    high = None if p >= 100 else int(min(32768, max(2048, med * 4))) // 512 * 512
    if n_ctx:
        cap = max(512, int(n_ctx) // 3)
        med, high = min(med, cap), min(high or cap, cap)
    return {"low": 0, "medium": med, "high": high}


def think_style(tpl, think=True):
    """Qué control de razonamiento trae el modelo de fábrica, según su plantilla: 'levels' (niveles propios, como
    gpt-oss), 'toggle' (se enciende o se apaga, como Qwen, Gemma o GLM), 'always' (razona siempre) o 'none'."""
    if not think:
        return "none"
    if "reasoning_effort" in tpl:
        return "levels"
    if "enable_thinking" in tpl:
        return "toggle"
    return "always"


# capas con atención por ventana cuando el GGUF no trae el patrón: 1 de cada N tiene atención completa
_SWA_EVERY = {"gemma2": 2, "gemma3": 6, "gpt-oss": 2, "cohere2": 4}


def _swa_layers(meta, layers):
    """[True si la capa usa atención por ventana] (esas capas guardan solo la ventana: no crecen con el contexto)."""
    def g(suffix):
        return next((v for k, v in meta.items() if k.endswith(suffix)), None)
    win, pat = g(".attention.sliding_window"), g(".attention.sliding_window_pattern")
    if not isinstance(win, int) or win <= 0:
        return None
    if isinstance(pat, list) and pat:
        return [bool(x) for x in pat]
    every = pat if isinstance(pat, int) and pat > 1 else _SWA_EVERY.get(str(meta.get("general.architecture") or ""))
    return [(i + 1) % every != 0 for i in range(layers)] if every else None


def _kv_elems(meta):
    """Valores de la caché de atención por cada token de contexto: capas × cabezas KV × (dim. de clave + de valor).
    Solo cuentan las capas cuya caché crece con el contexto: las que reutilizan la caché de otras (Gemma 3n/4) no
    guardan nada propio, y las de atención por ventana (Gemma, gpt-oss…) guardan solo su ventana. Medido con Gemma 4
    E4B: 42 capas, pero solo 4 crecen con el contexto (~1 GB a 64k, no 11). Lo que no se sabe se calcula por lo alto."""
    def g(suffix):
        return next((v for k, v in meta.items() if k.endswith(suffix)), None)
    layers, heads, embd = g(".block_count"), g(".attention.head_count"), g(".embedding_length")
    kvh = g(".attention.head_count_kv")
    if not isinstance(layers, int) or not layers:
        return 0
    extra = g(".nextn_predict_layers")              # capas de predicción múltiple (MTP): el motor no les reserva caché
    if isinstance(extra, int) and 0 < extra < layers:
        layers -= extra
    shared = g(".attention.shared_kv_layers")       # las últimas capas reutilizan la caché de las anteriores
    own = layers - shared if isinstance(shared, int) and 0 < shared < layers else layers
    if isinstance(heads, list):
        heads = max(heads) if heads else 0
    head_dim = (embd // heads) if isinstance(embd, int) and isinstance(heads, int) and heads else 128
    k, v = g(".attention.key_length") or head_dim, g(".attention.value_length") or head_dim
    if isinstance(kvh, list):                         # cabezas por capa (las capas sin atención llevan 0)
        per_layer = [int(x) for x in kvh[:own]]
    else:
        # modelos híbridos (p. ej. Qwen3.5/Qwen3-Next): solo 1 de cada N capas tiene atención; las demás guardan un
        # estado fijo que no crece con el contexto
        every = g(".full_attention_interval")
        if isinstance(every, int) and every > 1:
            return int(-(-own // every) * int(kvh or heads or 8) * (int(k) + int(v)))
        per_layer = [int(kvh or heads or 8)] * own
    swa = _swa_layers(meta, layers)
    if swa and not all(swa[:own]):                    # con al menos una capa completa, las de ventana no cuentan
        per_layer = [h for i, h in enumerate(per_layer) if not (i < len(swa) and swa[i])]
    return int(sum(per_layer) * (int(k) + int(v)))


def _win_elems(meta):
    """Valores que guarda cada conversación en las capas de atención por ventana (Gemma, gpt-oss…), que no crecen con el contexto pero se repiten por cada
    una que se atiende a la vez. Medido con Gemma 4 26B: 106 MB por conversación, y otro tanto en cada punto de vuelta que guarda el motor."""
    def g(suffix):
        return next((v for k, v in meta.items() if k.endswith(suffix)), None)
    layers, heads, embd, win = g(".block_count"), g(".attention.head_count"), g(".embedding_length"), g(".attention.sliding_window")
    swa = _swa_layers(meta, layers) if isinstance(layers, int) and layers else None
    if not swa or not any(swa):
        return 0
    shared, kvh = g(".attention.shared_kv_layers"), g(".attention.head_count_kv")
    own = layers - shared if isinstance(shared, int) and 0 < shared < layers else layers
    heads = max(heads) if isinstance(heads, list) and heads else heads
    dim = (embd // heads) if isinstance(embd, int) and isinstance(heads, int) and heads else 128
    k = g(".attention.key_length_swa") or g(".attention.key_length") or dim
    v = g(".attention.value_length_swa") or g(".attention.value_length") or dim
    per = [int(x) for x in kvh] if isinstance(kvh, list) else [int(kvh or heads or 8)] * layers
    return int(sum(h for h, s in zip(per[:own], swa) if s) * (int(k) + int(v)) * win)


CAPS_V = 8                      # sube al cambiar lo que se lee del modelo: las capacidades guardadas se vuelven a leer


CTX_FLOOR = 16384               # lo que se usaba antes por defecto: el automático nunca baja de aquí (si el modelo llega)
CTX_GPU = 24576                 # conversación con la que ya se trabaja bien: si cabe en la gráfica junto al modelo, no se saca de ella
_KV_BYTES = {"f16": 2.0, "q8_0": 34 / 32, "q4_0": 18 / 32}
_HW, _HW_LOCK = [], threading.Lock()


def _hardware():
    """Lo que tiene este equipo. Se mira una vez y tarda cerca de un segundo (preguntar por las gráficas y, la primera vez, medir la memoria)."""
    if not _HW:
        with _HW_LOCK:                                      # quien llega mientras se mira espera a que acabe, no lo mira otra vez
            if not _HW:
                from . import hardware as HW
                try:
                    _HW.append(HW.detect())
                except Exception:
                    _HW.append({"ram": 8 << 30, "vram": 0})
    return _HW[0]


def look_at_hardware():
    """Lo mira ya y en segundo plano: lo pedía la ventana al pintarse, y se quedaba congelada más de un segundo."""
    threading.Thread(target=_hardware, daemon=True).start()


def kv_type(cfg, m=None):
    """Cómo se guarda la memoria de la conversación (caché KV). «auto»: en 16 bits si cabe todo el contexto del modelo;
    si no, en 8 bits (la mitad de memoria, casi sin pérdida), que en un portátil sin gráfica da casi el doble de
    conversación con la misma RAM."""
    t = str(cfg.get("cache_type") or "auto")
    if t != "auto":
        return t
    if cfg.get("llm_mode") == "external" or int(cfg.get("n_ctx") or 0) > 0:
        return "f16"
    m = m or active_model(cfg)
    c = model_caps(m) if m else None
    native = int((c or {}).get("ctx") or 0) or 32768
    if not (c or {}).get("kv"):
        return "f16"
    full = effective_ctx(dict(cfg, cache_type="f16"), m, 1)      # (sin contar a cuántos atiende: encendido o apagado, la respuesta es la misma)
    return "f16" if full >= native else "q8_0"


def lane_extra(cfg, m, lanes):
    """Memoria que piden de más las conversaciones que se atienden a la vez: la ventana de cada una y su último punto de vuelta."""
    if lanes < 2:
        return 0
    return int(int((model_caps(m) or {}).get("win") or 0) * _KV_BYTES.get(kv_type(cfg, m), 2.0) * 2 * (lanes - 1))


def effective_ctx(cfg, m=None, lanes=None):
    """Contexto con el que se enciende el modelo. Con n_ctx > 0 es ese número; con 0 (automático) es el máximo que admite
    el modelo de fábrica, reducido si su caché no cabe en la memoria del equipo (nunca por debajo de CTX_FLOOR).
    lanes: a cuántos atiende a la vez (por defecto, los que atiende ahora)."""
    if cfg.get("llm_mode") == "external":                # un modelo por API tiene su propio contexto (no el de los locales)
        return A.API.context(cfg)
    n = int(cfg.get("n_ctx") or 0)
    if n > 0:
        return n
    m = m or active_model(cfg)
    c = model_caps(m) if m else None
    native = int((c or {}).get("ctx") or 0) or 32768
    kv = int((c or {}).get("kv") or 0) * _KV_BYTES.get(kv_type(cfg, m), 2.0)
    if not kv:
        return min(native, CTX_FLOOR * 2)
    lanes = (LLM_MGR.lanes if LLM_MGR.mine() else 1) if lanes is None else lanes
    # medido con llama.cpp (Qwen3.5 27B en CPU): la caché crece exactamente kv bytes por token, el búfer de cálculo unos
    # 2 KB más por token y hay ~0,5 GB fijos (cálculo y estado de las capas recurrentes)
    per_token = kv + 2048
    hw = _hardware()
    GB = 1 << 30
    used = GB // 2 + _model_weight(cfg, m) + lane_extra(cfg, m, lanes)
    ram = hw.get("ram", 0)
    reserve = max(4 * GB, ram * 0.2)                 # para el sistema y los demás programas abiertos
    gpu = gpu_engine(cfg)
    vram = hw.get("vram", 0) if gpu else 0           # la memoria de vídeo solo cuenta si el motor la usa
    free = ram + max(0, vram - GB) - used - reserve
    if gpu and cfg.get("backend") == "metal":        # un Mac solo deja a la gráfica unos dos tercios (tres cuartos si tiene mucha)
        free = min(free, ram * (0.67 if ram <= 36 * GB else 0.75) - used)
    free += sum(rpc_memory(cfg).values())            # lo que prestan otros equipos (se sabe tras encenderlo una vez)
    fits = int(free / per_token) if free > 0 else 0
    if vram:
        # Con el modelo entero en la gráfica va de 5 a 20 veces más rápido que repartido con la RAM, así que la
        # conversación crece hasta llenar la gráfica y no más: 24 000 tokens bastan para trabajar con holgura
        inside = int((vram + hw.get("gpu_shared", 0) - GB - used) / per_token)
        if inside >= CTX_GPU // 2:
            fits = min(max(fits, CTX_FLOOR), max(inside, CTX_GPU))
    ctx = min(native, max(min(native, CTX_FLOOR), fits))
    return max(2048, ctx // 1024 * 1024)


TURN_SECS = 1.5         # al atender a varios, lo que puede ocupar al motor de una vez la lectura de uno


def _turn_lot(cfg, m):
    """Cuánto se lee de una vez cuando se atiende a varios. Mientras el motor calcula un lote de lectura, los demás no escriben: de 512 en 512, en un equipo sin
    gráfica, cada uno avanzaba una ficha por minuto en cuanto otro tenía algo que leer. Medido con Gemma 4 26B a 11 fichas/s: de 16 en 16 quien lee pierde un
    cuarto y los demás van diez veces más deprisa (0,06 → 0,65 fichas/s). Va según lo que lea el equipo: uno rápido usa lotes grandes."""
    t, speed = cfg.get("tuning") or {}, 0.0
    try:
        from . import ajuste
        if t.get("pp") and t.get("gpu") == gpu_engine(cfg) and t.get("model_sig") == ajuste._sig((m or {}).get("path") or ""):      # (lo que lee con la gráfica no vale si ahora va sin ella)
            speed = float(t["pp"])
    except Exception:
        pass
    if not speed and not gpu_engine(cfg) and not LLM_MGR.cpu_only:
        speed = 2.6 * float((m or {}).get("tps") or 0)          # sin medir: en el procesador, leer va unas 2,6 veces más deprisa que escribir
    if not speed:
        return 512 if gpu_engine(cfg) else 32
    return max(16, min(2048, 2 ** int(math.log2(max(16, speed * TURN_SECS)))))


# proyectores que leen la imagen de seguido, como un texto: se puede partir en lotes. Gemma 3 y los Gemma 4 grandes la miran entera de una vez
_CAUSAL_VISION = re.compile(r"qwen|pixtral|internvl|idefics|smolvlm|llama4|kimi|glm|lfm2|minicpm|cogvlm|janus|voxtral|paddleocr|hunyuan|^(?:mlp|mlp_norm|ldp|ldpv2|resampler|adapter)$")


@functools.lru_cache(maxsize=16)
def _splits_image(path, sig):
    from . import gguf
    try:
        meta = gguf.read_meta(path)
        kind = str(meta.get("clip.vision.projector_type") or meta.get("clip.projector_type") or "").lower()
        return bool(_CAUSAL_VISION.search(kind)) or kind == "gemma4v" and meta.get("clip.vision.projection_dim") in (1536, 2560)      # (así lo decide llama.cpp: E2B y E4B)
    except Exception:
        return False                                            # ante la duda, entera


def _whole_image(cfg, m):
    """¿Hay que darle cada imagen en un solo lote? Partida, el modelo no ve el resto al leer cada trozo y lee peor las fotos."""
    p = (m or {}).get("mmproj") or ""
    return bool(cfg.get("vision", True) and p and os.path.isfile(p) and not _splits_image(p, _file_sig(p)))


def batch(cfg, m=None, lanes=1):
    """(lote que se envía, lote que se calcula de una vez) al leer. Con una gráfica a la que le sobra memoria después del modelo y
    su contexto, calcular más de golpe lee antes los textos largos; si va justa, esa memoria hace más falta para el modelo. Lo
    elegido a mano vale para los dos (el motor sigue calculando de 512 en 512 si solo se le sube el primero)."""
    n = int(cfg.get("batch_size") or 0)
    if n > 0:
        return n, n
    if lanes > 1:
        lot = max(_turn_lot(cfg, m), 512 if _whole_image(cfg, m) else 0)
        return tuple(min(x, lot) for x in batch(cfg, m))
    if not gpu_engine(cfg):
        return 512, 512
    GB = 1 << 30
    kv = (int((model_caps(m, compute=False) or {}).get("kv") or 0) * _KV_BYTES.get(kv_type(cfg, m), 2.0) + 2048) * effective_ctx(cfg, m)
    free = int(_hardware().get("vram") or 0) - _model_weight(cfg, m) - kv
    return 2048, 2048 if free >= 4 * GB else 1024 if free >= 2.5 * GB else 512


def _on_disk(cfg, m):
    """De lo que pesa el modelo, lo que este motor lee del disco según lo necesita, sin cargarlo en memoria."""
    n = int((model_caps(m, compute=False) or {}).get("lazy") or 0)
    args = str(cfg.get("llama_extra_args") or "")
    if not n or not cfg.get("mmap", True) or re.search(r"no-mmap|(-lzm|--lazy-mode)[ =]+off|(-lm|--load-mode)[ =]+(none|dio|mlock)\b", args):
        return 0
    from . import ajuste
    return n if ajuste.engine_caps(cfg.get("llama_exe") or "").get("lazy") else 0


def _model_weight(cfg, m):
    """Lo que ocupan en memoria el modelo y su proyector de visión (si se usa)."""
    m = m or {}
    return max(0, _weight(m.get("path")) - _on_disk(cfg, m)) + (_weight(m.get("mmproj")) if cfg.get("vision", True) else 0)


def rpc_memory(cfg):
    """{equipo: memoria libre que presta} de los equipos con los que se reparte el modelo. La dice el motor al cargar."""
    if LLM_MGR.cpu_only:
        return {}
    known = cfg.get("rpc_mem") or {}
    return {s: int(known.get(s) or 0) for s in rpc_list(cfg)}


def gpu_engine(cfg):
    """¿El motor usa la gráfica? (y no se ha vuelto al procesador porque la gráfica falló)"""
    return cfg.get("backend") in ("cuda", "vulkan", "metal") and not LLM_MGR.cpu_only


ENGINE_NAMES = {"cpu": tr("procesador (CPU)"), "cuda": tr("gráfica NVIDIA (CUDA)"), "vulkan": tr("gráfica (Vulkan)"),
                "metal": tr("gráfica de Apple (Metal)")}


def engine_offer(cfg=None, hw=None):
    """Si este equipo tiene una gráfica que el motor instalado no aprovecha (se añadió después, se actualizó el
    controlador…), la recomendación para ofrecerla: {'backend', 'cuda', 'gpu', 'why', 'key'}; si no, None. No se ofrece
    con el motor elegido a mano, uno propio o un modelo por API, ni dos veces la misma."""
    cfg = cfg or SET.snapshot()
    if cfg.get("llm_mode") != "local" or not cfg.get("setup_done") or cfg.get("llama_tag") == "propio" or cfg.get("backend_auto") is False:
        return None
    rec = (hw or _hardware()).get("engine") or {}
    b, cu = rec.get("backend"), rec.get("cuda") or ""
    if not b or (b == cfg.get("backend") and (b != "cuda" or cu == (cfg.get("cuda_major") or "12"))):
        return None
    if b == "cpu":                                   # nunca se ofrece «quitar» la gráfica: si falla, ya se vuelve al procesador
        return None
    key = "%s%s|%s" % (b, cu, rec.get("gpu", ""))
    if cfg.get("engine_offer_seen") == key:
        return None
    return dict(rec, key=key)


def engine_installed(exe, tag, backend, cuda=""):
    """El motor recién instalado pasa a ser el de Jayth (se usa al encender el modelo)."""
    LLM_MGR.cpu_only = False
    LLM_MGR.gpu_note = ""
    SET.update({"llama_exe": exe, "llama_tag": tag, "backend": backend, "cuda_major": cuda if backend == "cuda" else "",
                "engine_caps": {}})


def accel_text(cfg=None):
    """Qué acelera el modelo, en una frase para el usuario."""
    cfg = cfg or SET.snapshot()
    if cfg.get("llm_mode") != "local":
        return ""
    if LLM_MGR.cpu_only and cfg.get("backend") != "cpu":
        return tr("La gráfica no pudo cargar el modelo (%s): va en el procesador. Se vuelve a intentar con la gráfica al "
                  "cambiar de modelo o de motor.") % (LLM_MGR.gpu_note or tr("motivo desconocido"))
    if cfg.get("backend") == "cpu":
        return tr("Aceleración: ninguna, el modelo va en el procesador.")
    info = LLM_MGR.gpu_info
    if info.get("devices") or info.get("layers"):
        dev = ", ".join(info.get("devices") or []) or ENGINE_NAMES.get(cfg["backend"], cfg["backend"])
        if info.get("layers"):
            done, total = info["layers"]
            return tr("Aceleración: %s · %d de %d capas en la gráfica%s.") % (
                dev, done, total, "" if done >= total else tr(" (el resto, en la RAM)"))
        return tr("Aceleración: %s.") % dev
    return tr("Aceleración: %s (se confirma al encender el modelo).") % ENGINE_NAMES.get(cfg["backend"], cfg["backend"])


def memory_plan(cfg, m=None, lanes=None):
    """Memoria del modelo activo en este equipo: {'need', 'room', 'level', 'cache_mib'}.
    need: pesos (+ proyector de visión) + caché del contexto + ~0,5 GB. level: 'ok'; 'tight' (cabe cerrando otros
    programas) o 'no' (no cabe: lee del disco y escribe muy despacio). cache_mib: RAM que puede usar llama-server para
    recordar conversaciones anteriores (--cache-ram, 8 GB por defecto) sin quitársela al propio modelo."""
    m = m or active_model(cfg)
    if not m or cfg.get("llm_mode") == "external":
        return {"level": "ok", "cache_mib": None, "need": 0, "room": 0}
    GB = 1 << 30
    c = model_caps(m, compute=False) or {}
    kv = int(c.get("kv") or 0) * _KV_BYTES.get(kv_type(cfg, m), 2.0)
    lanes = (LLM_MGR.lanes if LLM_MGR.mine() else 1) if lanes is None else lanes
    need = (GB // 2 + (kv + 2048) * effective_ctx(cfg, m, lanes) + lane_extra(cfg, m, lanes) if kv else GB) + _model_weight(cfg, m)
    hw = _hardware()
    ram = hw.get("ram", 0)
    gpu = max(0, hw.get("vram", 0) - GB) if gpu_engine(cfg) and cfg.get("backend") != "metal" else 0
    others = rpc_memory(cfg)                        # otros equipos de la red que prestan su memoria
    room = ram + gpu + sum(others.values())
    reserve = max(4 * GB, ram * 0.2)
    level = "ok" if need <= room - reserve else "tight" if need <= room - 1.5 * GB else "no"
    if level == "no" and not all(others.values()):
        level = "tight"                             # no se sabe cuánta prestan: se sabrá al encenderlo
    try:                                            # memoria libre ahora mismo (con el modelo aún apagado)
        from . import hardware as HW
        free = HW.ram()[1] + gpu + sum(others.values())
    except Exception:
        free = 0
    if level == "ok" and free and not LLM_MGR.mine() and need > free + GB // 2:
        level = "busy"                              # cabe en el equipo, pero ahora otros programas ocupan la memoria
    spare = (room - reserve - need) / (1 << 20)
    return {"need": int(need), "room": int(room), "free": int(free), "level": level,
            # nunca 0: con modelos de atención por ventana (Gemma, gpt-oss) llama.cpp no reutiliza la caché entre pasos sin
            # ella y relee toda la conversación cada vez. Es un tope, no una reserva: solo se usa si hace falta.
            "cache_mib": int(min(8192, max(512, spare)))}


def model_caps(m, compute=True):
    """Capacidades guardadas del modelo; si faltan o el archivo cambió, se leen (compute=False: solo lo guardado)."""
    if not m:
        return None
    c = m.get("caps")
    if c and c.get("sig") == _file_sig(m.get("path", "")) and c.get("v") == CAPS_V and ("kv" in c or not compute):
        c = dict(c)
        c["vision"] = bool(m.get("mmproj") and os.path.isfile(m["mmproj"]))     # el proyector se puede añadir o quitar luego
        return c
    if not compute:
        return None
    c = read_caps(m)
    SET.update_model(m.get("id"), caps=c)
    m["caps"] = dict(c)          # también en la ficha que se está usando: si no, cada cuenta volvía a leer el archivo entero (1-2 s, y al encender se hacen muchas)
    return c


def caps_text(c, short=False):
    """«Agente · Visión · Razona» (o «Solo conversación» si no usa herramientas)."""
    if not c:
        return ""
    parts = ([tr("Agente")] if c.get("tools") else []) + ([tr("Visión")] if c.get("vision") else []) + ([tr("Razona")] if c.get("think") else [])
    if not c.get("tools"):
        parts.insert(0, tr("Solo conversación") if not short else tr("Sin herramientas"))
    return " · ".join(parts)


EFFORTS = [("low", tr("Bajo"), tr("Responde directo, sin razonar antes. Lo más rápido.")),
           ("medium", tr("Medio"), tr("Razona antes de responder. Mejor en tareas con varios pasos.")),
           ("high", tr("Alto"), tr("Razona a fondo y con más margen de respuesta. Para lo difícil; es lo más lento.")),
           ("max", tr("Máximo"), tr("Todo lo que da el modelo, tarde lo que tarde. Solo algunos lo ofrecen."))]


def effort_levels(cfg=None):
    """Los niveles de esfuerzo que tienen sentido con el modelo elegido: los tres de siempre y, si lo ofrece, «max»."""
    cfg = cfg or SET.snapshot()
    if cfg.get("llm_mode") == "external":
        return A.API.effort_levels(cfg.get("external_url") or "", cfg.get("external_model") or "")
    c = model_caps(active_model(cfg), compute=False) or {}
    if c.get("think_style") == "levels" and c.get("efforts"):
        return A.API.levels_for(c["efforts"])
    return ["low", "medium", "high"]


def effort_of(cfg):
    """Esfuerzo efectivo: el elegido (o el más alto que admita el modelo, si se eligió «Máximo» con otro) o, si no hay, el que
    corresponde al antiguo ajuste 'Pensar'."""
    e = cfg.get("effort") or ""
    if e == "max":
        return "max" if "max" in effort_levels(cfg) else "high"
    return e if e in ("low", "medium", "high") else ("medium" if cfg.get("thinking") else "low")


def think_cfg(cfg):
    """Añade a los ajustes lo que hace falta saber del modelo local para pedirle un esfuerzo (agent.local_think)."""
    c = model_caps(active_model(cfg), compute=False) or {}
    cfg["_think_style"] = c.get("think_style") or ""
    cfg["_think_levels"] = c.get("efforts") or []
    cfg["_think_budget"] = think_budgets(c.get("params_b"), cfg["n_ctx"])
    return cfg


def set_effort(e):
    SET.update({"effort": e, "thinking": e != "low"})


def note_speed(mid, tps):
    """Velocidad de escritura medida de un modelo local (tokens por segundo), para estimar cuánto tarda cada nivel de
    esfuerzo. Solo se guarda si cambia de forma apreciable (no se reescriben los ajustes en cada paso)."""
    try:
        tps = float(tps)
        m = next((x for x in SET.snapshot()["models"] if x.get("id") == mid), None)
        if m is None or tps <= 0:
            return
        old = float(m.get("tps") or 0)
        if not old or abs(tps - old) / old > 0.15:
            SET.update_model(mid, tps=round(0.5 * old + 0.5 * tps, 2) if old else round(tps, 2))
    except Exception:
        pass


def _tok_time(tokens, tps):
    """«≈ 3 min» para pensar tantos tokens a la velocidad medida ('' si no se sabe)."""
    if not tps or not tokens:
        return ""
    s = tokens / float(tps)
    return " (≈ %s)" % (tr("%d s") % s if s < 90 else tr("%d min") % round(s / 60.0) if s < 5400 else tr("%d h") % round(s / 3600.0))


def effort_support(cfg):
    """(clase, explicación) de lo que hace de verdad el esfuerzo con el modelo elegido. Clases: 'levels' (tres niveles
    reales), 'toggle' (encender/apagar el razonamiento y un tope para «Medio»), 'none' (no cambia nada) o 'unknown'."""
    if cfg.get("llm_mode") == "external":
        return A.API.effort_support(cfg.get("external_url") or "", cfg.get("external_model") or "")
    m = active_model(cfg)
    c = model_caps(m, compute=False) or {}
    st = c.get("think_style")
    if st == "levels":
        if not c.get("efforts") or {"low", "medium", "high"} <= set(c["efforts"]):
            return "levels", tr("Este modelo trae tres niveles de razonamiento de fábrica, y se usan tal cual.")
        return "levels", tr("Este modelo trae sus propios niveles de razonamiento: se usa el más parecido al que eliges.")
    if st in ("toggle", "always"):
        b = think_budgets(c.get("params_b"), effective_ctx(cfg, m))
        tps = float((m or {}).get("tps") or 0)
        med = tr("hasta unos %s tokens") % i18n.number(b["medium"], 0) + _tok_time(b["medium"], tps)
        high = (tr("hasta unos %s tokens") % i18n.number(b["high"], 0) + _tok_time(b["high"], tps)) if b["high"] else tr("sin tope")
        size = (tr("A su tamaño (unos %s mil millones de parámetros): ") % i18n.number(c["params_b"], 0 if c["params_b"] >= 10 else 1)) \
            if c.get("params_b") else ""
        if st == "toggle":
            msg = size + tr("«Bajo» no razona; «Medio» piensa %s; «Alto», %s.") % (med, high)
        else:
            msg = size + tr("este modelo razona siempre: «Bajo» lo corta enseguida; «Medio» piensa %s; «Alto», %s.") % (med, high)
        return "toggle", msg[:1].upper() + msg[1:]
    if st == "none":
        return "none", tr("Este modelo no razona antes de responder: el esfuerzo no cambia nada con él.")
    return "unknown", ""


SET = Settings()


# ---------------------------------------------------------------- conversaciones
DEFAULT_TITLE = tr("Nueva conversación")
# el título se guarda en disco: una conversación aún vacía pudo crearse con la interfaz en otro idioma
DEFAULT_TITLES = {DEFAULT_TITLE, "Nueva conversación", "New conversation", "Nova conversa"}


_UNSAVED = {}                # id de la conversación → (título, error) mientras no se pueda guardar
_RETRY = [0.0]
class NoFolder(Exception):
    """La carpeta del proyecto no está (un disco desconectado)."""


# avances en directo: no se guardan ni dicen nada al reabrir la conversación
LIVE_ONLY = ("reading", "quiet", "tool_prep")


def save_problem():
    """Por qué no se está guardando lo último ("" si todo está guardado). Mientras dure se reintenta solo cada poco."""
    if _UNSAVED:
        if time.time() - _RETRY[0] > 15:
            _RETRY[0] = time.time()
            threading.Thread(target=retry_saves, daemon=True).start()
        title, e = next(iter(_UNSAVED.values()), ("", None))
        if getattr(e, "errno", 0) == 28 or getattr(e, "winerror", 0) in (39, 112):
            return tr("El disco está lleno: lo último de «%s» aún no se ha guardado. Libera espacio y se guardará solo.") % title
        return tr("No se pudo guardar lo último de «%s» (%s). Se reintenta solo.") % (title, e)
    return tr("No se pudieron guardar los ajustes (%s). Se reintenta solo.") % SET.save_error if SET.save_error else ""


def retry_saves():
    for sid in list(_UNSAVED):
        s = SESSIONS.get(sid)
        if s is None:
            _UNSAVED.pop(sid, None)
        else:
            s.save()
    if SET.save_error:
        SET.retry_save()


def _join_deltas(events):
    """Los mismos eventos con los trozos seguidos de un mismo texto unidos en uno (la hora, la del primero: de ella sale
    cuánto pensó) y sin los avances en directo. Se ve igual y son una pequeña parte de los que llegaron."""
    out = []
    for e in events:
        if e["t"] in LIVE_ONLY:
            continue
        if e["t"] == "delta" and out and out[-1]["t"] == "delta" and out[-1].get("kind") == e.get("kind") \
                and not e.get("hidden") and not out[-1].get("hidden"):
            out[-1]["_p"].append(e.get("text") or "")
            continue
        e = dict(e)
        if e["t"] == "delta":
            e["_p"] = [e.get("text") or ""]
        out.append(e)
    for e in out:
        if "_p" in e:
            e["text"] = "".join(e.pop("_p"))
    return out


def _write_atomic(path, text):
    """Escribe un archivo entero o nada: un corte de luz a mitad deja el anterior, no uno a medias."""
    tmp = "%s.%d.%d.tmp" % (path, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        for k in range(8):
            try:
                return os.replace(tmp, path)
            except PermissionError:            # Windows: el antivirus o el indexador lo tienen abierto un momento
                if k == 7:
                    raise
                time.sleep(0.02 * (k + 1))
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


class Session:
    """Una conversación. Al arrancar solo se conoce su ficha (título, fechas, proyecto): los mensajes (`data`) y lo que se ve
    en el chat (`events`) se leen del disco la primera vez que se usan. Para quien los usa son un dict y una lista normales."""

    def __init__(self, sid, title=DEFAULT_TITLE, created=None, data=None, light=None):
        self.id, self.title, self.created = sid, title, created or time.time()
        self._light = light                      # ficha de una conversación guardada cuyos mensajes aún no se han leído
        self._data = None if light is not None else (data or {"messages": [], "allowed": []})
        self._events = None if light is not None else []
        self._out, self._out_t = [], 0.0         # eventos aún sin escribir (los trozos de texto se escriben unidos)
        self._search = None
        self._save_lock = threading.Lock()
        self.cond = threading.Condition()
        self.run = None
        self.updated = self.created
        self.temp = False            # chat temporal: no se guarda en disco, no usa ni escribe la memoria
        self.leftover = []           # mensajes en cola que el agente no llegó a ver
        self.jpath = os.path.join(paths.SESS_DIR, sid + ".json")
        self.epath = os.path.join(paths.SESS_DIR, sid + ".events.jsonl")

    # ---- lo que se lee del disco al usarse
    @property
    def data(self):
        if self._data is None:
            with self.cond:
                if self._data is None:
                    try:
                        with open(self.jpath, "r", encoding="utf-8") as f:
                            self._data = json.load(f)["data"]
                    except Exception as e:
                        self._data = self._rebuild(e)
        return self._data

    @data.setter
    def data(self, v):
        self._data = v

    @property
    def events(self):
        if self._events is None:
            with self.cond:
                if self._events is None:
                    self._events = self._read_events()
        return self._events

    @events.setter
    def events(self, v):
        self._events = v

    @property
    def project(self):
        """Id de su proyecto (sin leer la conversación entera)."""
        return (self._data if self._data is not None else self._light).get("project") or None

    @property
    def project_info(self):
        return (self._data if self._data is not None else self._light).get("project_info") or {}

    def _rebuild(self, why):
        """El archivo con los mensajes está dañado: se conserva una copia y se rehace con lo que se ve en el chat."""
        copy = "%s.danado-%d" % (self.jpath[:-5], int(time.time()))
        try:
            if os.path.isfile(self.jpath):
                shutil.copy2(self.jpath, copy)
        except OSError:
            pass
        msgs = []
        for e in self.events:
            role = {"user": "user", "assistant_end": "assistant"}.get(e["t"])
            if role and (e.get("text") or "").strip():
                if msgs and msgs[-1]["role"] == role:
                    msgs[-1]["content"] += "\n\n" + e["text"]
                else:
                    msgs.append({"role": role, "content": e["text"]})
        if msgs:
            _load_problem(tr("La conversación «%s» estaba dañada en el disco: se recuperó lo que se ve en el chat y se guardó una "
                             "copia del archivo original.") % self.title)
        else:
            _load_problem(tr("No se pudo leer una conversación guardada (%s). Queda una copia en %s.") % (why, copy))
        return {"messages": msgs, "allowed": [], "title_auto": None}

    def _read_events(self):
        """El registro del chat. Una línea a medias (corte de luz, disco lleno) se salta: antes, una sola ocultaba la
        conversación entera. Se guarda una copia del original y el registro queda limpio."""
        out, bad = [], 0
        try:
            with open(self.epath, "rb") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        e = json.loads(line)
                        out.append(e) if isinstance(e, dict) and "t" in e else None
                    except ValueError:
                        bad += 1
        except FileNotFoundError:
            return out
        except OSError as e:
            _load_problem(tr("No se pudo leer la conversación «%s»: %s") % (self.title, e))
            return out
        out = _join_deltas(out)
        # el número de cada evento es su posición: sin esto reintentar o volver a un mensaje cortaba la conversación por otro sitio
        for k, e in enumerate(out):
            e["i"] = k
        try:         # (recién escrito: puede ser otra copia de Jayth a mitad de una línea; no se toca)
            if bad and time.time() - os.path.getmtime(self.epath) > 10:
                shutil.copy2(self.epath, "%s.danado-%d" % (self.epath[:-6], int(time.time())))
                _write_atomic(self.epath, "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in out))
                _load_problem(tr("La conversación «%s» tenía una parte dañada: se recuperó el resto y se guardó una copia del "
                                 "archivo original.") % self.title)
        except OSError:
            pass
        return out

    def meta(self):
        return {"id": self.id, "title": self.title, "created": self.created, "updated": self.updated, "busy": self.run is not None}

    def add_event(self, ev):
        LAST_USE[0] = time.time()
        with self.cond:
            ev["i"] = len(self.events)
            ev["ts"] = round(time.time(), 2)
            self.events.append(ev)
            if not self.temp and ev["t"] not in LIVE_ONLY:       # el chat temporal vive solo en memoria
                if not self._out:
                    self._out_t = time.time()
                self._out.append(ev)
                # los trozos de texto se escriben juntos cada par de segundos; lo demás, al momento
                if ev["t"] != "delta" or time.time() - self._out_t > 2:
                    self._flush_events()
            self.updated = time.time()
            self.cond.notify_all()
        if ev["t"] in ("assistant_end", "tool_result", "turn_end", "user"):
            self.save()

    def _flush_events(self):
        """Escribe los eventos pendientes al final del registro. Si no se puede (disco lleno), siguen pendientes."""
        with self.cond:
            if not self._out or self.temp:
                return
            text = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in _join_deltas(self._out))
            try:
                with open(self.epath, "ab") as f:
                    size = f.tell()
                    try:
                        f.write(text.encode("utf-8", "replace"))
                        f.flush()
                    except OSError:
                        try:
                            f.truncate(size)             # sin media línea al final
                        except OSError:
                            pass
                        raise
                self._out = []
            except Exception as e:
                _UNSAVED[self.id] = (self.title, e)

    def save(self):
        if self.temp or (self._data is None and not self._out):
            return
        self._flush_events()
        failed = bool(self._out)
        for attempt in range(4):
            try:
                with self._save_lock:
                    _write_atomic(self.jpath, json.dumps({"id": self.id, "title": self.title, "created": self.created,
                                                          "updated": self.updated, "data": self.data}, ensure_ascii=False))
                    _index_put(self)
                if not failed:
                    _UNSAVED.pop(self.id, None)
                return
            except RuntimeError:                         # el agente añadía algo a la conversación justo en ese instante
                time.sleep(0.01)
            except Exception as e:
                _UNSAVED[self.id] = (self.title, e)
                return

    def send(self, text, images=(), files=(), mode=None, attach_text=None, marker=None):
        """Lanza el agente en un hilo. files: rutas de documentos adjuntos (su texto se incluye en el mensaje);
        attach_text: el texto de los adjuntos ya preparado (al reenviar un mensaje anterior). Devuelve None o un mensaje de error."""
        if self.run is not None:
            return tr("El agente sigue trabajando en esta conversación.")
        try:
            cfg = self._run_cfg(mode)
        except NoFolder as e:
            return str(e)
        attach = attach_text if attach_text is not None else attachments_text(files, attach_limit(cfg, len(files or [])))
        if cfg["mode"] == "plan":
            self.data["plan"] = []
        with self.cond:                          # si Jayth se cerró a mitad de un turno, el chat sabe cómo acabó cada acción
            evs = list(self.events)
        A.repair_history(self.data["messages"], evs)
        run = A.Run(self.data, cfg, self.add_event, paths.IMG_DIR)
        self.run = run
        if self.title in DEFAULT_TITLES:
            # titulo provisional; al terminar la primera respuesta el propio modelo propone uno breve
            t = re.sub(r"\s+", " ", text or tr("Archivo adjunto")).strip()
            if len(t) > 48:                      # cortado en una palabra entera y con «…» (no «…de la carpeta de trab»)
                cut = t[:48].rsplit(" ", 1)[0] if " " in t[:48] else t[:47]
                t = cut.rstrip(" ,.;:") + "…"
            self.title = t
            self.data["title_auto"] = 2          # intentos que quedan

        def go():
            try:
                with osys.awake("Jayth está trabajando"):
                    run.run(text or "(adjuntos)", list(images), attach, marker)
            finally:
                # lo que escribiste mientras trabajaba y no llegó a ver (lo detuviste, hubo un error): vuelve al cuadro de texto
                self.leftover = [i["text"] for i in run.queued()]
                self.run = None
                self.save()
            LLM_MGR.turn_ended(self.id)            # antes del título: ahora el motor tiene leída justo esta conversación
            self._auto_title(cfg)
        threading.Thread(target=go, daemon=True).start()
        return None

    def compact(self):
        """«Resumir ahora»: el modelo resume lo antiguo de la conversación para liberar memoria. None o un error."""
        if self.run is not None:
            return tr("El agente sigue trabajando en esta conversación.")
        try:
            cfg = self._run_cfg()
        except NoFolder as e:
            return str(e)
        run = A.Run(self.data, cfg, self.add_event, paths.IMG_DIR)
        self.run = run

        def go():
            try:
                run.compact_now()
            finally:
                self.run = None
                self.save()
        threading.Thread(target=go, daemon=True).start()
        return None

    def _run_cfg(self, mode=None):
        """Ajustes con los que trabaja el agente en esta conversación (proyecto, asistente, contexto real…)."""
        cfg = SET.snapshot()
        if mode:
            cfg["mode"] = mode
        proj = project(cfg, self.data.get("project"))
        if proj:   # en un proyecto el agente trabaja dentro de su carpeta y sigue sus instrucciones
            self.data["project_info"] = _project_info(proj)     # para recuperarlo si se pierde de la lista
            cfg["workspace"] = proj["path"]
            cfg["_project"] = True
            extra = "Trabajas en el proyecto «%s» (carpeta %s). Las rutas relativas son relativas a esa carpeta." % (proj["name"], proj["path"])
            if proj.get("instructions"):
                extra += "\nInstrucciones del proyecto:\n" + proj["instructions"]
            cfg["_project_note"] = extra             # (va con los datos de la conversación: ver agent.opening)
            try:
                os.makedirs(proj["path"], exist_ok=True)
            except OSError:              # (trabajar en otra carpeta sería peor: el agente cambiaría lo que no es)
                raise NoFolder(tr("La carpeta del proyecto «%s» no está disponible (%s). Si está en un disco externo o de red, "
                                  "conéctalo y vuelve a intentarlo.") % (proj["name"], proj["path"]))
        if self.data.get("assistant"):       # la conversación usa un asistente: sus instrucciones y archivos de referencia
            from . import assistants as AS
            a = AS.get(self.data["assistant"], cfg)
            if a:
                cfg["custom_instructions"] = (cfg["custom_instructions"] + "\n\n" + AS.instructions_for(a)).strip()
        cfg["_sid"] = self.id
        cfg["_temp"] = self.temp
        cfg["n_ctx"] = effective_ctx(cfg)        # el agente mide la conversación con el contexto real (también en automático)
        sid, keep = self.id, not self.temp
        cfg["_before_llm"] = lambda: LLM_MGR.before_request(sid, keep)     # cede el precalentamiento; recupera lo ya leído
        cfg["_after_llm"] = lambda n: LLM_MGR.after_step(sid, n)
        cfg["_engine_on"] = LLM_MGR.coming_back          # si se cae, ¿va a volver? (ver Run._engine_back)
        cfg["_engine_here"] = lambda: (LLM_MGR.turn, int(SET.snapshot()["llm_port"]))      # ¿es el mismo, o lo apagaron y hay otro?
        cfg["_slot_other"], cfg["_slot_lend"] = LLM_MGR.slot_other, LLM_MGR.slot_lend
        cfg["_model_title"] = model_title(active_model(cfg)) if cfg["llm_mode"] == "local" else (cfg.get("external_model") or "")
        if cfg["llm_mode"] == "local":                   # qué control de razonamiento trae el modelo (el esfuerzo lo usa)
            am = active_model(cfg)
            think_cfg(cfg)
            # (si se comparte con la red, el motor pide clave también a Jayth: el suyo o el que quedó de otra sesión)
            cfg["_local_key"] = LLM_MGR.key or (cfg.get("share_key") if cfg.get("share_model") else "") or ""
            cfg["_lanes"] = LLM_MGR.lanes
            if am:
                cfg["_note_speed"] = lambda tps, mid=am.get("id"): note_speed(mid, tps)
        return cfg

    def _auto_title(self, cfg):
        """El modelo elegido pone nombre a la conversacion (una vez; si falla, se reintenta en la siguiente respuesta)."""
        left = self.data.get("title_auto") or 0
        if not left or self.run is not None or self.temp:
            return
        self.data["title_auto"] = left - 1
        LLM_MGR.slot_other()
        t = A.make_title(cfg, self.data["messages"])
        if t and self.data.get("title_auto") is not None:   # None: el usuario la renombro mientras tanto
            self.title = t
            self.data["title_auto"] = 0
        self.save()

    def rename(self, title):
        self.title = title.strip()[:80]
        self.data["title_auto"] = None
        self.save()

    def steer(self, text):
        """Mensaje escrito mientras el agente trabaja: lo verá en su próximo paso. Devuelve su id (o None si ya terminó)."""
        run = self.run
        return run.queue(text) if run is not None else None

    def unsteer(self, qid):
        run = self.run
        return bool(run and run.unqueue(qid))

    def answer(self, cid, text):
        """Respuesta del usuario a una pregunta del agente (ask_user)."""
        return bool(self.run and self.run.resolve(cid, "answer:" + text))

    def typing(self, cid):
        """El usuario está escribiendo la respuesta: que no se acabe el tiempo de espera a media frase."""
        ev = self.run.pending.get(cid) if self.run else None
        if ev:
            ev["typing"] = time.time()

    def _note(self, text):
        """Deja constancia para el modelo (sin mostrarlo como mensaje del usuario)."""
        self.data["messages"].append({"role": "user", "_auto": True, "content": "(Nota del sistema: %s)" % text})
        self.data["messages"].append({"role": "assistant", "content": "Entendido."})

    def undo(self, cid):
        """Deshace los cambios de archivos de una accion del agente."""
        from . import harness
        if self.run is not None:
            return None
        files = harness.undo(self.id, cid)
        if files:
            self.add_event({"t": "undo", "ids": [cid], "files": files})
            self._note("el usuario deshizo tus cambios en: %s" % ", ".join(files))
            self.save()
        return files

    def undo_file(self, path, cids):
        """Devuelve un archivo a como estaba antes de las acciones cids (las de una respuesta). Devuelve las rutas restauradas."""
        from . import harness
        if self.run is not None:
            return None
        done, emptied = harness.undo_file(self.id, cids, path)
        if done:
            self.add_event({"t": "undo", "ids": emptied, "files": [done]})
            self._note("el usuario deshizo tus cambios en: %s" % done)
            self.save()
        return [done] if done else []

    def undo_turn(self):
        """Deshace todos los cambios de archivos de la ultima respuesta (desde el ultimo mensaje del usuario)."""
        from . import harness
        if self.run is not None:
            return None
        last = self.last_user()
        ids = [e["id"] for e in self.events[last["i"]:] if e["t"] == "tool_result" and e.get("undo") and harness.has_snapshot(self.id, e["id"])] if last else []
        files = []
        for cid in reversed(ids):
            files += harness.undo(self.id, cid)
        if files:
            self.add_event({"t": "undo", "ids": ids, "files": sorted(set(files))})
            self._note("el usuario deshizo todos tus cambios de la última respuesta en: %s" % ", ".join(sorted(set(files))))
            self.save()
        return files

    _NOTES = re.compile(r"\n\n\[(?:Herramientas activadas para esta tarea|Datos actualizados por Jayth|Responde en |Aviso de Jayth:)")

    def _attach_of(self, msg, text):
        """Los adjuntos que el usuario envió con ese mensaje, sin los avisos que Jayth le añadió (antes, al reintentar, se
        reenviaban como si fueran adjuntos y cada intento sumaba otro aviso)."""
        if "_attach" in msg:
            return msg["_attach"] or ""
        content = msg.get("content")                 # mensajes de versiones anteriores: se quitan los avisos conocidos
        body = content if isinstance(content, str) else next((c.get("text", "") for c in content or [] if c.get("type") == "text"), "")
        rest = body[len(text):] if body.startswith(text) else ""
        m = self._NOTES.search(rest)
        return (rest[:m.start()] if m else rest).lstrip("\n")

    def _forget_turn_state(self):
        """Al volver atrás: lo que hubiera que contarle al modelo de un turno que ya no existe se olvida."""
        for k in ("_cut_short", "_turn_open", "_cut_err"):
            self.data.pop(k, None)

    def _drop_from(self, idx):
        """Quita los mensajes desde idx. Si alguno llevaba el aviso de que cambió la carpeta, el proyecto o el día, el modelo deja de saberlo: hay que
        volver a contárselo con el mensaje que se envíe ahora (al reintentar trabajaba en la carpeta de antes)."""
        msgs = self.data["messages"]
        was = next((m["_was"] for m in msgs[idx:] if "_was" in m), None)
        del msgs[idx:]
        if was is not None:
            self.data["_sys_seen"] = was

    def last_user(self):
        """Ultimo mensaje escrito por el usuario (evento 'user'), o None."""
        for ev in reversed(self.events):
            if ev["t"] == "user":
                return ev
        return None

    def regenerate(self):
        """Descarta la ultima respuesta y vuelve a enviar el ultimo mensaje del usuario."""
        if self.run is not None:
            return tr("El agente sigue trabajando en esta conversación.")
        ev = self.last_user()
        if not ev:
            return tr("No hay ningún mensaje que regenerar.")
        msgs = self.data["messages"]
        idx = max((i for i, m in enumerate(msgs) if m["role"] == "user" and not m.get("_auto")), default=None)
        attach = ""
        if idx is not None:
            attach = self._attach_of(msgs[idx], ev.get("text") or "")
            self._drop_from(idx)
        self._forget_turn_state()
        with self.cond:
            del self.events[ev["i"]:]
            self._rewrite_events()
        return self.send(ev["text"], ev.get("images") or [], attach_text=attach, marker=ev.get("marker"))

    # ---- volver a un mensaje anterior (editar, reintentar, rebobinar, ramificar)
    def _rewrite_events(self):
        if self.temp:
            return
        try:
            _write_atomic(self.epath, "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in _join_deltas(self.events)))
            self._out = []
        except Exception as e:
            _UNSAVED[self.id] = (self.title, e)

    def _user_event(self, ev_i):
        if not (0 <= ev_i < len(self.events)) or self.events[ev_i]["t"] != "user":
            raise ValueError(tr("Ese mensaje ya no está en la conversación."))
        return self.events[ev_i]

    def _user_msg_index(self, ev_i):
        """Posición en data['messages'] del mensaje del usuario del evento ev_i, contando desde el final (los mensajes
        antiguos pueden estar resumidos). None si ese mensaje ya forma parte del resumen."""
        k = sum(1 for e in self.events[ev_i:] if e["t"] == "user")
        msgs, n = self.data["messages"], 0
        for idx in range(len(msgs) - 1, -1, -1):
            if msgs[idx]["role"] == "user" and not msgs[idx].get("_auto"):
                n += 1
                if n == k:
                    return idx
        return None

    def changes_since(self, ev_i):
        """Acciones del agente desde el evento ev_i cuyos cambios de archivos aún se pueden deshacer."""
        from . import harness
        return [e["id"] for e in self.events[ev_i:] if e["t"] == "tool_result" and e.get("undo") and harness.has_snapshot(self.id, e["id"])]

    def rewind(self, ev_i, undo_files=True):
        """Vuelve al momento justo antes del mensaje del usuario ev_i: lo quita junto con todo lo que vino después y, si
        undo_files, deshace los cambios de archivos que hizo el agente desde entonces.
        Devuelve (mensaje, archivos restaurados); mensaje = {text, images, files, attach}. Lanza ValueError si no se puede."""
        if self.run is not None:
            raise ValueError(tr("El agente sigue trabajando en esta conversación."))
        ev = self._user_event(ev_i)
        idx = self._user_msg_index(ev_i)
        if idx is None:
            raise ValueError(tr("Ese mensaje ya forma parte del resumen de la conversación: no puedo volver a ese punto."))
        files = []
        if undo_files:
            from . import harness
            for cid in reversed(self.changes_since(ev_i)):
                files += harness.undo(self.id, cid)
        text = ev.get("text") or ""
        attach = self._attach_of(self.data["messages"][idx], text)
        self._drop_from(idx)
        self._forget_turn_state()
        with self.cond:
            del self.events[ev_i:]
            self._rewrite_events()
        self.updated = time.time()
        self.save()
        return {"text": text, "images": list(ev.get("images") or []), "files": list(ev.get("files") or []), "attach": attach}, sorted(set(files))

    def resend(self, ev_i, text=None, undo_files=True):
        """Reintentar (text=None) o editar y reenviar un mensaje anterior: vuelve a ese punto y lo envía otra vez,
        con sus imágenes y adjuntos. Devuelve (error o None, archivos restaurados)."""
        old, files = self.rewind(ev_i, undo_files)
        new = old["text"] if text is None else text
        return self.send(new, old["images"], attach_text=old["attach"]), files

    def fork(self, ev_i):
        """Conversación nueva con todo lo anterior al mensaje ev_i (para probar otro camino sin perder este).
        Devuelve (sesión nueva, texto de ese mensaje)."""
        import copy
        ev = self._user_event(ev_i)
        idx = self._user_msg_index(ev_i)
        if idx is None:
            raise ValueError(tr("Ese mensaje ya forma parte del resumen de la conversación: no puedo volver a ese punto."))
        ns = new_session(self.data.get("project"), temp=self.temp)
        for k in ("assistant", "allowed"):
            if k in self.data:
                ns.data[k] = copy.deepcopy(self.data[k])
        ns.data["messages"] = copy.deepcopy(self.data["messages"][:idx])
        if ns.data["messages"] and self.data.get("_sys"):      # con sus datos del principio: los avisos de después se entienden a partir de ellos
            was = next((m["_was"] for m in self.data["messages"][idx:] if "_was" in m), None)
            ns.data.update(_sys=copy.deepcopy(self.data["_sys"]), _sys_seen=copy.deepcopy(self.data.get("_sys_seen") if was is None else was))
        ns.title = (tr("%s (rama)") % self.title)[:80]
        ns.data["title_auto"] = None
        with ns.cond:
            ns.events = [dict(e) for e in self.events[:ev_i]]
            ns._rewrite_events()
        ns.save()
        return ns, ev.get("text") or ""

    def hide_event(self, ev_i):
        """Quita de la vista un aviso (p. ej. un error ya resuelto); queda marcado como oculto en el historial."""
        with self.cond:
            if 0 <= ev_i < len(self.events):
                self.events[ev_i]["hidden"] = True
                self._rewrite_events()

    def search_text(self):
        """Texto de la conversacion para el buscador (titulo + mensajes). De una que no se ha abierto se lee solo eso, sin
        dejarla entera en memoria."""
        evs = self._events
        try:
            st = None if evs is not None else os.stat(self.epath)
            key = (self.title, len(evs)) if evs is not None else (self.title, st.st_mtime_ns, st.st_size)
        except OSError:
            return self.title.lower()
        if self._search is None or self._search[0] != key:
            parts = [self.title]
            if evs is not None:
                parts += [e.get("text") or "" for e in evs if e["t"] in ("user", "assistant_end")]
            else:
                try:
                    with open(self.epath, "rb") as f:
                        for line in f:
                            if line.startswith((b'{"t": "user"', b'{"t": "assistant_end"')):
                                try:
                                    parts.append(json.loads(line).get("text") or "")
                                except ValueError:
                                    pass
                except OSError:
                    pass
            self._search = (key, "\n".join(parts).lower())
        return self._search[1]

    def delete(self):
        if self.run:
            self.run.request_stop()
        SESSIONS.pop(self.id, None)
        _UNSAVED.pop(self.id, None)
        INDEX.pop(self.id, None)
        LLM_MGR.slot_forget(self.id)
        with self.cond:
            self._events, self._out = list(self._events or []), []
            self._data = self._data if self._data is not None else {"messages": [], "allowed": []}
        self.temp = True                         # lo que aún llegue del agente al detenerse no vuelve a crear los archivos
        try:                                     # con ella se van las copias de sus archivos dañados y las de «Deshacer»
            for fn in os.listdir(paths.SESS_DIR):
                if fn.startswith(self.id + "."):
                    try:
                        os.remove(os.path.join(paths.SESS_DIR, fn))
                    except OSError:
                        pass
        except OSError:
            pass
        from . import harness
        harness.drop_snapshots(self.id)


SESSIONS = {}
# Ficha de cada conversación (título, fechas, proyecto) con el tamaño y la fecha de su archivo: al arrancar no hace falta
# leerlas enteras. Si falta o no coincide se lee la conversación y se rehace: perder este archivo no pierde nada.
INDEX = {}
_INDEX_FILE = os.path.join(paths.SESS_DIR, "indice.lista")
_INDEX_T = [0.0]


def _index_put(s, light=None):
    st = os.stat(s.jpath)
    INDEX[s.id] = {"sig": [st.st_mtime_ns, st.st_size], "title": s.title, "created": s.created, "updated": s.updated,
                   "project": s.project, "project_info": s.project_info}
    if time.time() - _INDEX_T[0] > 60:
        save_index()


def save_index():
    _INDEX_T[0] = time.time()
    try:
        _write_atomic(_INDEX_FILE, json.dumps({"v": 1, "s": dict(INDEX)}, ensure_ascii=False))
    except Exception:
        pass


def load_sessions():
    try:
        with open(_INDEX_FILE, "r", encoding="utf-8") as f:
            idx = json.load(f)
        idx = idx["s"] if idx.get("v") == 1 else {}
    except Exception:
        idx = {}
    INDEX.clear()
    _INDEX_T[0] = time.time()
    fresh = 0
    for ent in list(os.scandir(paths.SESS_DIR)):
        if not ent.name.endswith(".json"):
            continue
        sid = ent.name[:-5]
        try:
            st = os.stat(ent.path)
        except OSError:
            continue
        c = idx.get(sid)
        if isinstance(c, dict) and c.get("sig") == [st.st_mtime_ns, st.st_size]:
            s = Session(sid, c["title"], c["created"], light=c)
            s.updated = c["updated"]
            INDEX[sid] = c
        else:
            fresh += 1
            try:
                with open(ent.path, "r", encoding="utf-8") as f:
                    j = json.load(f)
                d = j["data"]
                s = Session(j["id"], j["title"], j["created"], light={"project": d.get("project"), "project_info": d.get("project_info")})
                s.updated = j.get("updated", s.created)
                _index_put(s)
            except Exception as e:               # archivo dañado: antes la conversación desaparecía sin decir nada
                s = Session(sid, tr("Conversación recuperada"), st.st_mtime)
                s._events = None
                s._data = s._rebuild(e)
                if not s._data["messages"]:      # nada que enseñar: queda solo la copia (y no se avisa en cada arranque)
                    try:
                        os.remove(ent.path)
                    except OSError:
                        pass
                    continue
                first = next((m["content"] for m in s._data["messages"] if m["role"] == "user"), "")
                s.title = re.sub(r"\s+", " ", first).strip()[:48] or s.title
                s.save()
        SESSIONS[s.id] = s
    if fresh or len(idx) != len(INDEX):
        save_index()
    threading.Thread(target=_housekeeping, daemon=True).start()


def _housekeeping():
    """Limpieza de fondo al arrancar: copias para deshacer y consumo de hace mucho (nadie los limpiaba)."""
    time.sleep(20)
    try:
        from . import harness, consumo
        # (también las que están en el disco aunque no se hayan podido cargar: sus copias siguen haciendo falta)
        harness.prune_snapshots(set(SESSIONS) | {n.split(".")[0] for n in os.listdir(paths.SESS_DIR)})
        consumo.prune()
    except Exception:
        pass


def new_session(project_id=None, temp=False):
    s = Session(uuid.uuid4().hex[:10])
    s.temp = temp
    if project_id:
        s.data["project"] = project_id
        p = project(SET.snapshot(), project_id)
        if p:
            s.data["project_info"] = _project_info(p)
    SESSIONS[s.id] = s
    s.save()
    return s


def project(cfg, pid):
    for p in cfg.get("projects", []):
        if pid and p["id"] == pid:
            return p
    return None


def _project_info(p):
    return {"name": p.get("name", ""), "path": p.get("path", ""), "instructions": p.get("instructions", ""),
            "created": p.get("created") or 0}


def recover_projects():
    """Proyectos que tienen conversaciones pero ya no están en la lista (p. ej. ajustes pisados por otra copia de Jayth
    abierta a la vez): vuelven solos con su mismo id si su carpeta sigue existiendo. Los que el usuario quitó a propósito
    no. Devuelve los nombres recuperados."""
    cfg = SET.snapshot()
    projs = {p["id"]: p for p in cfg["projects"]}
    for s in list(SESSIONS.values()):        # conversaciones de antes de esto: se les anota su proyecto una vez
        p = projs.get(s.project)
        if p and not s.temp and s.project_info != _project_info(p):
            s.data["project_info"] = _project_info(p)
            s.save()
    have = set(projs) | set(cfg.get("projects_removed") or [])
    found = {}
    for s in sorted(SESSIONS.values(), key=lambda s: s.created):
        pid, info = s.project, s.project_info
        if not pid or pid in have or pid in found or s.temp:
            continue
        path = info.get("path") or ""
        if path and os.path.isdir(path):
            found[pid] = {"id": pid, "name": info.get("name") or os.path.basename(path), "path": os.path.normpath(path),
                          "instructions": info.get("instructions", ""), "created": info.get("created") or s.created}
    if found:
        with SET.lock:
            SET.v["projects"] = SET.v["projects"] + [p for k, p in found.items() if k not in {x["id"] for x in SET.v["projects"]}]
            SET._save()
        for s in list(SESSIONS.values()):    # las demás conversaciones de esos proyectos también quedan anotadas
            p = found.get(s.project)
            if p and not s.temp and s.project_info != _project_info(p):
                s.data["project_info"] = _project_info(p)
                s.save()
    return [p["name"] for p in found.values()]


def sessions_for(project_id=None):
    """Conversaciones del modo Chat (project_id=None) o de un proyecto."""
    return [s for s in sorted_sessions() if s.project == (project_id or None) and not s.temp]


def sorted_sessions():
    return sorted(SESSIONS.values(), key=lambda s: -s.updated)


# ---------------------------------------------------------------- proceso del modelo (llama-server)
GPU_FAIL = re.compile(r"cuda|cublas|cudnn|nvcuda|vulkan|vk::|ggml_vulkan|\bhip\b|rocm|hipblas|\bmetal\b|out of memory|"
                      r"failed to allocate|unable to allocate|cudaMalloc|OutOfDeviceMemory|device lost|no usable gpu", re.I)


def gpu_info_from_log(text):
    """Qué gráfica usó el motor y cuántas capas cargó en ella, leído de su registro: {'devices': [...], 'layers': (n, total)}."""
    devs = []
    for m in re.finditer(r"using device \w+ \(([^)]+)\)", text):
        if m.group(1) not in devs:
            devs.append(m.group(1))
    if not devs:
        for m in re.finditer(r"ggml_vulkan: \d+ = ([^(|\n]+)", text):
            n = m.group(1).strip()
            if n not in devs:
                devs.append(n)
    if not devs:
        m = re.search(r"(?:GPU name|found device):\s*(.+)", text)
        if m:
            devs.append(m.group(1).strip())
    info = {"devices": devs}
    rpc = {m.group(1).strip(): int(m.group(2)) << 20 for m in re.finditer(r"using device RPC\S* \(([^)]+)\).*?- (\d+) MiB free", text)}
    if rpc:
        info["rpc"] = rpc                       # lo que prestan los otros equipos de la red
    m = list(re.finditer(r"offloaded (\d+)/(\d+) layers to GPU", text))
    if m:
        info["layers"] = (int(m[-1].group(1)), int(m[-1].group(2)))
    return info


class LLM:
    def __init__(self):
        self.proc = None
        self.log = os.path.join(paths.DATA, "llama.log")
        self.cpu_only = False         # la gráfica falló al cargar el modelo: se usa el procesador (hasta cambiar de modelo o motor)
        self.gpu_note = ""            # por qué falló la gráfica (del registro del motor)
        self.gpu_info = {}            # qué gráfica y cuántas capas usa el modelo encendido
        self.gpu_events = []          # avisos para la ventana (se vuelve al procesador…)
        self._gpu_key = ""
        self.key = ""                 # clave que pide el motor en marcha (solo cuando se comparte con la red)
        self.share_note = ""          # por qué no se pudo compartir
        self._no_moe = ""             # motor y modelo con los que la caché de expertos no arrancó
        self._no_spec = ""            # …y con los que se cayó mientras adelantaba fichas (decodificación especulativa)
        self._crashes, self._stopping, self.reviving = [], None, False      # cuándo se ha caído solo; el proceso que se está cerrando a propósito; ¿se está volviendo a encender?
        self._lock, self.turn = threading.RLock(), 0       # encender y apagar, de uno en uno; cuántas veces se ha apagado a propósito
        self._ext = {}                # último estado del servicio por API: {"k", "t", "st"}

    OTHER = -1                        # en ese puerto contesta otro programa, no llama-server

    def _health(self, port):
        """200 (listo), 503 (cargando), OTHER (ahí hay otro programa) o None (no contesta nadie)."""
        try:
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=1.5)
            try:
                c.request("GET", "/health")
                r = c.getresponse()
                body = r.read(4000)
            finally:
                c.close()
        except (http.client.HTTPException, ValueError):
            return self.OTHER                    # contestó algo que ni siquiera es HTTP
        except Exception:
            return None
        try:                                     # llama-server contesta {"status": "ok"} o {"error": {"message": "Loading model"…}}
            d = json.loads(body)
            ok = isinstance(d, dict) and ("status" in d or "error" in d)
        except ValueError:
            ok = False
        return r.status if ok and r.status in (200, 503) else self.OTHER

    def status(self):
        st = self._status()
        return {"state": "loading"} if st["state"] == "off" and self.reviving else st      # (se está volviendo a encender solo: no hay que ofrecer «Encender»)

    def _status(self):
        cfg = SET.snapshot()
        if cfg["llm_mode"] == "external":
            return self._external_status(cfg)
        h = self._health(int(cfg["llm_port"]))
        mine = self.proc is not None and self.proc.poll() is None
        if h == 200:
            return {"state": "ready", "external": not mine, "warm": self.warm}
        if h == 503 or (mine and h != 200):
            return {"state": "loading"}
        if self.proc is not None and self.proc.poll() not in (None, 0):
            return {"state": "off", "error": tr("El modelo se cerró (código %s). Revisa el registro.") % self.proc.poll()}
        return {"state": "off"}

    # cada cuánto se vuelve a preguntar a un servicio por API si está (la ventana lo mira cada pocos segundos): uno en la nube,
    # rara vez; un servidor propio se puede encender o apagar en cualquier momento
    ASK_CLOUD, ASK_OWN, ASK_AGAIN = 180.0, 15.0, 5.0

    def _external_status(self, cfg):
        url = (cfg.get("external_url") or "").rstrip("/")
        k, now, last = (url, cfg.get("external_key") or ""), time.time(), self._ext
        if last.get("k") == k and now - last["t"] < last["for"]:
            return dict(last["st"])
        own = A.API.is_local(url)
        st = self._ask_external(url, k[1])
        wait = (self.ASK_OWN if own else self.ASK_CLOUD) if st["state"] == "ready" else self.ASK_AGAIN if own else self.ASK_OWN
        self._ext = {"k": k, "t": now, "for": wait, "st": st}
        return dict(st)

    def _ask_external(self, url, key):
        import urllib.request, urllib.error
        try:
            req = urllib.request.Request(url + "/models", headers={"Authorization": "Bearer " + (key or "local")})
            with A.API._open(req, 4) as r:
                r.read(200)
            return {"state": "ready", "external": True}
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                return {"state": "off", "external": True, "error": tr("El servicio rechazó la clave de API (HTTP %d).") % e.code}
            return {"state": "ready", "external": True}      # contesta, aunque no ofrezca la lista de modelos
        except Exception:
            return {"state": "off", "external": True, "error": tr("Servidor externo no disponible")}

    def _moe_cache(self, cfg, m):
        """Argumentos para que la gráfica guarde los expertos más usados de un modelo por expertos que no cabe entero en ella
        ([] si no toca). Solo si el motor instalado sabe hacerlo y el usuario no reparte el modelo a su manera."""
        if self.cpu_only or not gpu_engine(cfg) or cfg.get("backend") == "metal" or int(cfg["gpu_layers"]) >= 0 or rpc_list(cfg):
            return []
        if self._no_moe == "%s|%s" % (cfg["llama_exe"], m.get("path")) or \
                re.search(r"moe|-ot\b|override-tensor|--fit", str(cfg.get("llama_extra_args") or "")):
            return []
        from . import ajuste
        how = ajuste.engine_caps(cfg["llama_exe"]).get("moe")
        c = model_caps(m, compute=False) or {}
        if not how or not c.get("active_b") or c["active_b"] > 0.6 * float(c.get("params_b") or 0):
            return []
        GB = 1 << 30
        vram = int(_hardware().get("vram") or 0)
        kv = (int(c.get("kv") or 0) * _KV_BYTES.get(kv_type(cfg, m), 2.0) + 2048) * effective_ctx(cfg, m)
        if not vram or _model_weight(cfg, m) + kv <= vram - GB:
            return []                               # cabe entero: ya va todo en la gráfica
        if how == "fit":
            return ["--moe-cache-fit"]              # el motor calcula cuánto, según la memoria libre
        # sin ese cálculo: los expertos en la RAM, lo demás en la gráfica y, de lo que quede en ella, la mitad para guardarlos
        return ["--cpu-moe", "-ngl", "999", "--moe-cache-mib", str(int(max(512 << 20, (vram - GB - kv) / 2)) >> 20)]

    def command(self, cfg=None, share=False):
        """La orden para encender el modelo. share: abierto a la red (start() le pone clave; sin ella no se abre nunca)."""
        cfg = cfg or SET.snapshot()
        m = active_model(cfg) or {}
        lanes = share_lanes(cfg, m) if share else 1
        bt, ub = batch(cfg, m, lanes)
        cmd = [cfg["llama_exe"], "-m", m.get("path", ""), "--host", "0.0.0.0" if share else "127.0.0.1", "--port", str(cfg["llm_port"]),
               "-t", str(cfg["threads"]), "-c", str(effective_ctx(cfg, m, lanes)), "--jinja", "--no-warmup",
               "-b", str(bt), "-ub", str(ub)]
        # Una sola ranura: todo el contexto disponible y lo ya leído siempre se reutiliza. Al compartir el modelo, varias, para
        # que nadie espere a que acabe el de al lado; el contexto es común y cada uno toma de él lo que necesita.
        cmd += ["-np", str(lanes)] + (["--kv-unified"] if lanes > 1 else [])
        tb = threads_batch(cfg)
        if tb != int(cfg["threads"]):
            cmd += ["-tb", str(tb)]             # leer (cálculo) aprovecha todos los hilos; escribir (memoria), los núcleos físicos
        rpc = rpc_list(cfg)
        if rpc and not self.cpu_only:
            cmd += ["--rpc", ",".join(rpc)]     # otros equipos de la red prestan su gráfica o su RAM: el modelo se reparte
        if cfg["backend"] in ("cuda", "vulkan", "metal") or (rpc and not self.cpu_only):
            if self.cpu_only:
                cmd += ["-dev", "none"]         # la gráfica falló al cargar el modelo: el mismo motor, en el procesador
            elif int(cfg["gpu_layers"]) >= 0:
                cmd += ["-ngl", str(cfg["gpu_layers"])]
            else:
                try:
                    from . import ajuste
                    fit = ajuste.engine_caps(cfg["llama_exe"]).get("fit", True)
                    moe = self._moe_cache(cfg, m)
                except Exception:
                    fit, moe = True, []
                # reparte capas (y expertos) entre la gráfica y la RAM según la memoria libre; un motor antiguo sin
                # --fit: todas a la gráfica (si no caben, falla y se vuelve al procesador)
                cmd += moe or (["--fit", "on"] if fit else ["-ngl", "999"])
        fa = cfg["flash_attn"]
        kt = kv_type(cfg, m)
        if kt != "f16":
            cmd += ["-ctk", kt, "-ctv", kt]
            fa = "on"                           # la cache V comprimida requiere flash attention
        if fa in ("on", "off"):
            cmd += ["-fa", fa]
        if not cfg["mmap"]:
            cmd += ["--no-mmap"]
        if cfg["mlock"]:
            cmd += ["--mlock"]
        if cfg["vision"] and m.get("mmproj") and os.path.isfile(m["mmproj"]):
            cmd += ["--mmproj", m["mmproj"]]
        try:                                    # decodificación especulativa (MTP, n-gramas) si el ajuste medido la eligió
            from . import ajuste
            sp = ajuste.spec_for(cfg, m)
            # lo que se adelanta tiene que caber en un lote junto con lo de los demás; si no, el motor se cierra (GGML_ASSERT)
            ahead = 1 + (64 if "ngram" in sp else 0) + (8 if "draft" in sp else 0)
            if sp and lanes * ahead <= bt and self._no_spec != "%s|%s" % (cfg["llama_exe"], m.get("path")):
                cmd += ["--spec-type", sp]
            # la caché de conversaciones anteriores (8 GB por defecto) no debe quitarle memoria al propio modelo
            if ajuste.engine_caps(cfg["llama_exe"]).get("cram"):
                cram = memory_plan(cfg, m, lanes).get("cache_mib")
                if cram is not None:
                    cmd += ["--cache-ram", str(cram)]
            # con varias, el motor vaciaba las que esperaban en cuanto llegaba otra petición (con todo en una sola caché) y las pasaba a esa memoria, donde casi
            # nunca cabían: quien estaba en pausa volvía a leer su conversación entera, y las instrucciones ya repartidas se perdían
            if lanes > 1 and ajuste.engine_caps(cfg["llama_exe"]).get("idle"):
                cmd += ["--no-cache-idle-slots"]
            if ajuste.engine_caps(cfg["llama_exe"]).get("slots") and int(cfg.get("slot_cache_mb") or 0) > 0:
                os.makedirs(SLOT_DIR, exist_ok=True)
                cmd += ["--slot-save-path", SLOT_DIR]
        except Exception:
            pass
        return cmd + extra_args(cfg)

    # --- memoria de las conversaciones en disco
    # El motor guarda lo que ya leyó (su «KV») solo en memoria: al cerrar Jayth, apagar el modelo o cambiar de
    # conversación había que releerlo todo (20 minutos para una conversación larga en un equipo sin gráfica). Ahora
    # se guarda en un archivo por conversación y se recupera en segundos. Medido con llama.cpp: guardar 0,3 s,
    # recuperar 0,2 s, y continuar tras reiniciar el motor lee 20 tokens en vez de 1889.
    slot_sid = ""            # conversación cuyo historial está ahora mismo leído en el motor
    slot_keep = True         # ¿se guarda? (los chats temporales no)
    slot_fresh = False       # el motor tiene esa conversación (no un título, un resumen o el precalentamiento)
    slot_tokens = 0          # tokens que lleva leídos
    slot_saved = 0           # los que tenía la última vez que se guardó
    _slots_on = False        # el motor en marcha se lanzó con --slot-save-path
    lanes = 1                # conversaciones que atiende a la vez. Con más de una (modelo compartido) no se sabe en qué ranura está
    #                          cada cual, y guardar «la 0» podría guardar la de otra persona: de eso se ocupa la memoria del motor
    _slot_lock = threading.RLock()

    def _slot_sig(self, cfg=None):
        """Con qué modelo y contexto se hizo: lo guardado solo vale para ese mismo."""
        cfg = cfg or SET.snapshot()
        m = active_model(cfg) or {}
        try:
            st = os.stat(m.get("path") or "")
            return "%s|%d|%d|%d" % (m.get("path"), st.st_size, int(st.st_mtime), effective_ctx(cfg, m))
        except OSError:
            return ""

    def _slot_files(self, sid):
        sid = re.sub(r"[^\w-]", "", str(sid))
        return os.path.join(SLOT_DIR, sid + ".bin"), os.path.join(SLOT_DIR, sid + ".json")

    def headers(self):
        """Cabeceras de las peticiones de Jayth a su propio motor."""
        return dict({"Content-Type": "application/json"}, **({"Authorization": "Bearer " + self.key} if self.key else {}))

    def _slot_call(self, action, sid, timeout, lane=0):
        cfg = SET.snapshot()
        c = http.client.HTTPConnection("127.0.0.1", int(cfg["llm_port"]), timeout=timeout)
        try:
            c.request("POST", "/slots/%d?action=%s" % (lane, action), json.dumps({"filename": os.path.basename(self._slot_files(sid)[0])}).encode("utf-8"),
                      self.headers())
            r = c.getresponse()
            body = r.read()
            return json.loads(body) if r.status == 200 else None
        finally:
            c.close()

    def _base_save(self, name):
        """Guarda lo leído en el precalentamiento (instrucciones y herramientas) con el nombre `name`."""
        with self._slot_lock:
            if not (self._slots_on and self.mine()):
                return False
            try:
                import shutil
                os.makedirs(SLOT_DIR, exist_ok=True)
                if shutil.disk_usage(SLOT_DIR).free < SLOT_FREE_MIN:
                    return False
                binf, meta = self._slot_files(name)
                r = self._slot_call("save", name, 300)
                if not r or not os.path.isfile(binf) or int(r.get("n_saved") or 0) < SLOT_MIN_TOKENS:
                    self.slot_forget(name)             # tan corto que releerlo es igual de rápido
                    return False
                with open(meta, "w", encoding="utf-8") as f:
                    json.dump({"v": 1, "sig": self._slot_sig(), "tokens": int(r.get("n_saved") or 0), "saved": time.time()}, f)
                self.slot_prune()
                return True
            except Exception:
                return False

    def _base_spread(self, name):
        """Al compartir el modelo, las instrucciones y herramientas ya leídas se ponen en todas las ranuras: son las mismas para todos,
        y cada persona que llegaba las volvía a leer enteras (minutos sin gráfica, y a la vez que las de los demás). Solo en las que nadie ha usado: en
        las demás está la conversación de alguien. Sin el cerrojo cogido: esperar a una ranura ocupada paraba a todos."""
        most = max(share_people(SET.snapshot()), (self.lanes + 1) // 2) if self.lanes > 1 else 0         # las demás son para leer documentos (ver plazas.choose)
        for lane in range(1, most):
            if lane not in self._idle_lanes():                  # (se mira cada vez: mientras se llena una, alguien puede sentarse en la siguiente)
                continue
            try:
                if not self._slot_call("restore", name, 300, lane):
                    break
            except Exception:
                break

    def _idle_lanes(self):
        """Las ranuras, menos la primera, que no han atendido a nadie todavía. Si el motor no lo dice, ninguna."""
        try:
            c = http.client.HTTPConnection("127.0.0.1", int(SET.snapshot()["llm_port"]), timeout=20)
            try:
                c.request("GET", "/slots", headers=self.headers())
                r = c.getresponse()
                got = json.loads(r.read()) if r.status == 200 else []
            finally:
                c.close()
            return [int(s["id"]) for s in got if s.get("id") and not s.get("is_processing") and s.get("id_task") in (None, -1)]
        except Exception:
            return []

    def _base_restore(self, name):
        with self._slot_lock:
            if not (self._slots_on and self.mine()):
                return False
            binf, meta = self._slot_files(name)
            try:
                with open(meta, encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                return False
            if d.get("sig") != self._slot_sig() or not os.path.isfile(binf):
                self.slot_forget(name)
                return False
            try:
                r = self._slot_call("restore", name, 300)
            except Exception:                    # (no contestó a tiempo: lo guardado sigue sirviendo)
                return False
            if not r:
                self.slot_forget(name)
                return False
            self.slot_sid, self.slot_fresh, self.slot_tokens, self.slot_saved, self._base_in = "", False, 0, 0, True
            try:
                os.utime(binf, None)
            except OSError:
                pass
            return True

    def slot_forget(self, sid):
        for f in self._slot_files(sid):
            try:
                os.remove(f)
            except OSError:
                pass
        if self.slot_sid == sid:
            self.slot_saved = 0

    def slot_prune(self):
        """Lo guardado no pasa del tope de disco: se borra lo más antiguo (y lo de conversaciones que ya no existen)."""
        try:
            cap = int(SET.snapshot().get("slot_cache_mb") or 0) << 20
            items, bases = [], []
            for f in os.listdir(SLOT_DIR):
                p = os.path.join(SLOT_DIR, f)
                if f.endswith(".bin"):
                    if not os.path.isfile(p[:-4] + ".json") or (f[:-4] not in SESSIONS and not f.startswith("base_")):
                        self.slot_forget(f[:-4])
                    elif f.startswith("base_"):
                        bases.append((os.path.getmtime(p), os.path.getsize(p), f[:-4]))
                    else:
                        items.append((os.path.getmtime(p), os.path.getsize(p), f[:-4]))
                elif f.endswith(".json") and not os.path.isfile(p[:-5] + ".bin"):
                    os.remove(p)
            bases.sort(reverse=True)
            for mt, size, name in bases[SLOT_MAX_BASES:]:           # de precalentamientos: solo los últimos
                self.slot_forget(name)
            cap = max(0, cap - sum(size for mt, size, name in bases[:SLOT_MAX_BASES]))
            items.sort(reverse=True)
            total = 0
            for n, (mt, size, sid) in enumerate(items):
                total += size
                if n > 0 and (total > cap or n >= SLOT_MAX_FILES):       # la más reciente se conserva siempre
                    self.slot_forget(sid)
        except OSError:
            pass

    def slot_save(self, sid, force=False):
        """Guarda en disco lo leído de la conversación `sid` si es la que el motor tiene y ha crecido lo bastante."""
        with self._slot_lock:
            if not (self._slots_on and self.lanes == 1 and self.mine() and sid and sid == self.slot_sid and self.slot_keep and self.slot_fresh):
                return False
            grew = self.slot_tokens - self.slot_saved
            if self.slot_tokens < SLOT_MIN_TOKENS or grew < (1 if force else SLOT_SAVE_EVERY):
                return False
            try:
                import shutil
                os.makedirs(SLOT_DIR, exist_ok=True)
                if shutil.disk_usage(SLOT_DIR).free < SLOT_FREE_MIN:
                    return False
                binf, meta = self._slot_files(sid)
                r = self._slot_call("save", sid, 300)
                if not r or not os.path.isfile(binf):
                    return False
                tmp = meta + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"v": 1, "sig": self._slot_sig(), "tokens": int(r.get("n_saved") or self.slot_tokens),
                               "bytes": int(r.get("n_written") or 0), "saved": time.time()}, f)
                os.replace(tmp, meta)
                self.slot_saved = self.slot_tokens
                self.slot_prune()
                return True
            except Exception:
                return False

    def slot_restore(self, sid):
        """Recupera del disco lo que el motor ya había leído de `sid` (si se guardó con este mismo modelo y contexto)."""
        with self._slot_lock:
            if not (self._slots_on and self.lanes == 1 and self.mine() and sid):
                return False
            binf, meta = self._slot_files(sid)
            try:
                with open(meta, encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                return False
            if d.get("sig") != self._slot_sig() or not os.path.isfile(binf):
                self.slot_forget(sid)                  # de otro modelo o de otro tamaño de contexto: ya no sirve
                return False
            try:
                r = self._slot_call("restore", sid, 300)
            except Exception:
                r = None
            if not r:
                self.slot_forget(sid)                  # archivo dañado o incompleto: se relee con normalidad
                return False
            self.slot_sid, self.slot_keep, self.slot_fresh = sid, True, True
            self.slot_tokens = self.slot_saved = int(r.get("n_restored") or d.get("tokens") or 0)
            try:
                os.utime(binf, None)                   # recién usada: la última en borrarse si falta sitio
            except OSError:
                pass
            return True

    def before_request(self, sid, keep=True):
        """Antes de cada petición del agente: cede el precalentamiento y, si el motor tenía leída otra conversación,
        guarda aquella y recupera esta."""
        self.yield_warm()
        if not self._slots_on or self.lanes > 1 or sid == self.slot_sid:
            self.slot_fresh = bool(sid) and sid == self.slot_sid and self.slot_fresh
            return
        with self._slot_lock:
            if self.slot_sid:
                self.slot_save(self.slot_sid, force=True)      # volver a ella después costará segundos, no minutos
            had = self._base_in                                    # recién encendido: ya tiene leídas las instrucciones
            if not (keep and self.slot_restore(sid)) and not had:
                self._base_back(sid)
            if self.slot_sid != sid or not self.slot_fresh:
                self.slot_sid, self.slot_keep, self.slot_fresh, self.slot_tokens, self.slot_saved = sid, keep, False, 0, 0
            self._base_in = False

    _base_in = False   # ¿lo que tiene leído el motor es solo la base (instrucciones y herramientas)?

    def _base_back(self, sid):
        """Conversación nueva: se empieza por las instrucciones y herramientas ya leídas, si están guardadas. Con lo de otra conversación en la
        ranura, muchos modelos (los de ventana deslizante, como Gemma, y los recurrentes) no pueden volver atrás y las releían enteras."""
        try:
            s = SESSIONS.get(sid)
            self._base_restore(self._base_of(s)[1])
        except Exception:
            pass

    def _base_of(self, session=None, groups=()):
        """(petición que lee las instrucciones y herramientas, nombre con el que se guarda lo leído)."""
        cfg = session._run_cfg() if session is not None else SET.snapshot()
        if session is None:
            cfg = think_cfg(dict(cfg, n_ctx=effective_ctx(cfg)))
        payload = {"model": "local", "stream": False, "max_tokens": 1, "cache_prompt": True, "temperature": 0,
                   "messages": [{"role": "system", "content": A.system_prompt(cfg, session.data.get("_sys") if session is not None else None)},
                                {"role": "user", "content": "hola"}],
                   "tools": A.tool_schemas(cfg, list(groups)),      # (los mismos argumentos de la plantilla que usará el agente)
                   "chat_template_kwargs": A.local_think(effort_of(cfg), cfg["_think_style"], None, cfg["_think_levels"])[0]}
        import hashlib
        return payload, "base_" + hashlib.sha1(json.dumps([payload["messages"], payload["tools"], payload["chat_template_kwargs"]],
                                                          sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]

    def after_step(self, sid, tokens):
        """El motor acaba de contestar un paso de `sid`: tiene leída esa conversación hasta `tokens`."""
        if sid == self.slot_sid:
            self.slot_tokens, self.slot_fresh = int(tokens or 0), True

    def slot_other(self):
        """Va a pedirse otra cosa al motor (título, resumen): lo que tenga leído deja de ser la conversación."""
        self.slot_fresh = self._base_in = False

    def slot_lend(self):
        """El motor va a leer mucho de otra cosa (cien documentos, un ayudante): lo leído de la conversación se guarda antes en el disco
        y se recupera en su siguiente petición. Sin esto, tras revisar los documentos había que releerla entera: diez minutos en un portátil."""
        with self._slot_lock:
            if self.slot_sid and self.slot_fresh and self.slot_save(self.slot_sid, force=True) or self.slot_saved and self.slot_saved == self.slot_tokens:
                self.slot_sid = ""                        # (así la siguiente petición de la conversación la recupera)
            self.slot_fresh = self._base_in = False

    def turn_ended(self, sid):
        """Al acabar un turno: se guarda si ha crecido lo bastante (por si Jayth se cierra de golpe o se va la luz)."""
        try:
            self.slot_save(sid)
        except Exception:
            pass

    # --- precalentamiento: procesa una vez las instrucciones y herramientas fijas para que el primer mensaje sea rapido
    warm = ""          # "" | "warming" | "warm"

    _warm_sock = None

    def warmup(self, session=None, saved=False):
        """Lee por adelantado las instrucciones y herramientas, que son las mismas en todas las conversaciones. Con `session` (la
        conversación abierta), las suyas: puede tener más herramientas activas. Con `saved`, solo si ya están guardadas en el disco."""
        if self.warm:
            return
        self._warm_yielded, self.warm = False, "warming"       # (cedido una vez, ya no volvía a precalentar en toda la sesión)
        try:
            if session is not None and not session.temp and self.slot_restore(session.id):
                self.warm = "warm"                 # ya tiene leídas instrucciones, herramientas y toda la conversación
                return
            self.slot_other()
            groups = [g for g in session.data.get("tool_groups") or [] if g not in (session.data.get("tool_far") or [])] if session is not None else []
            payload, base = self._base_of(session, groups)
            if self.lanes > 1:
                payload.update(SEAT.tag("base", SEAT.BASE), id_slot=0)          # (la que se guarda y se recupera)
            # las mismas instrucciones y herramientas ya se leyeron otra vez con este modelo: se recuperan del disco
            if self._base_restore(base):
                self.warm = "warm"
                self._base_spread(base)
                return
            if saved:
                self.warm = ""
                return
            c = http.client.HTTPConnection("127.0.0.1", int(SET.snapshot()["llm_port"]), timeout=10)
            c.connect()
            c.sock.settimeout(None)
            self._warm_sock = c.sock
            c.request("POST", "/v1/chat/completions", json.dumps(payload).encode("utf-8"), self.headers())
            # la respuesta llega cuando el motor termina de leer. Se espera a trozos cortos para poder ceder el paso:
            # cerrar el enchufe desde otro hilo no despierta en Windows una lectura bloqueada
            import socket
            c.sock.settimeout(0.5)
            while not self._warm_yielded:
                try:
                    c.sock.recv(65536)           # cualquier dato (o el cierre) = el motor ya contestó
                    break
                except socket.timeout:
                    continue
            c.close()                            # si se cedió el paso, al cerrar el motor abandona la lectura
            if not self._warm_yielded:
                saved = self._base_save(base)    # la próxima vez que se encienda el modelo no hará falta releerlo
                self._base_in = not self.slot_sid
                if saved:
                    self.warm = "warm"
                    self._base_spread(base)
            self.warm = "warm"
        except Exception:
            # falló o se le cedió el paso a un mensaje real (yield_warm): ese mensaje ya deja leído lo suyo
            self.warm = "warm" if self._warm_yielded else ""
        finally:
            self._warm_sock = None

    _warm_yielded = False

    def yield_warm(self):
        """Llega un mensaje de verdad mientras se precalienta: se corta el precalentamiento para que el mensaje no espere
        detrás (el motor atiende una petición cada vez) y el chat muestre su avance desde el primer momento. Lo que el
        motor ya había leído sigue en su memoria y se reutiliza si coincide."""
        if self.warm == "warming" and self._warm_sock is not None:
            self._warm_yielded = True            # el hilo del precalentamiento lo ve enseguida y cierra su conexión
            for _ in range(40):                  # se le da un momento (hasta 2 s) para que el motor quede libre
                if self.warm != "warming":
                    break
                time.sleep(0.05)
            return True
        return False

    def start(self, turn=None):
        """Enciende el modelo elegido. Con `turn` (cuando se vuelve a encender solo), únicamente si nadie lo ha apagado desde entonces."""
        with self._lock:
            return self._start(self.turn if turn is None else turn)

    def _start(self, turn):
        cfg = SET.snapshot()
        if cfg["llm_mode"] == "external":
            return tr("Estás usando un servidor externo; enciéndelo desde ese programa.")
        if turn != self.turn or self._status()["state"] != "off":
            return None
        m = active_model(cfg)
        if not m:
            return tr("No hay ningún modelo elegido. Añade uno en «Modelos».")
        from . import relocate
        if not relocate.files_ok(m) or (m.get("mmproj") and not os.path.isfile(m["mmproj"])):
            relocate.run("guess")                   # ¿se movió? primero los sitios evidentes (es instantáneo)
            cfg = SET.snapshot()
            m = active_model(cfg)
        if not relocate.files_ok(m):
            return (tr("No encuentro el archivo del modelo «%s» (%s). Si lo moviste de carpeta o de disco, Jayth lo busca solo; "
                    "también puedes indicarle dónde está en Modelos → Localizar…") % (model_title(m) or m.get("name"), m.get("path") or tr("sin ruta")))
        if not cfg["llama_exe"] or not os.path.isfile(cfg["llama_exe"]):
            return tr("No encuentro llama-server (%s). Abre el asistente de configuración.") % (cfg["llama_exe"] or tr("sin configurar"))
        have = os.path.getsize(m["path"])
        if m.get("size") and have < int(m["size"]) and not re.search(r"-\d{5}-of-\d{5}\.gguf$", m["path"]):
            return tr("El archivo del modelo aún está incompleto (%s de %s). Espera a que termine la descarga.") % (i18n.size(have), i18n.size(int(m["size"])))
        lf = open(self.log, "wb")
        bindir = os.path.dirname(cfg["llama_exe"])
        env = dict(os.environ)
        if osys.LINUX:      # las bibliotecas (.so) de llama.cpp vienen junto al ejecutable
            env["LD_LIBRARY_PATH"] = bindir + os.pathsep + env.get("LD_LIBRARY_PATH", "")
        elif osys.MAC:
            env["DYLD_LIBRARY_PATH"] = bindir + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
        key = "%s|%s|%s" % (cfg["backend"], cfg["llama_exe"], m.get("path"))
        if key != self._gpu_key:                     # otro modelo u otro motor: se vuelve a intentar con la gráfica
            self.cpu_only, self.gpu_note, self._gpu_key = False, "", key
        self.gpu_info = {}
        port = self._free_port(int(cfg["llm_port"]))
        if port != int(cfg["llm_port"]):             # ese puerto lo usa otro programa: se toma el siguiente libre
            SET.update({"llm_port": port})
            cfg = SET.snapshot()
        self.key = share_key() if cfg.get("share_model") else ""
        if self.key:                                 # por el entorno y no en la orden: así no la ven los demás programas
            env["LLAMA_API_KEY"] = self.key
        cmd = self.command(cfg, share=bool(self.key))
        if turn != self.turn:                        # lo apagaron, o se cerró Jayth, mientras se preparaba
            return None
        self.proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     cwd=bindir, env=env, **osys.popen_kwargs())
        self._slots_on, self.slot_sid, self.slot_fresh, self.slot_tokens, self.slot_saved = "--slot-save-path" in cmd, "", False, 0, 0
        self.lanes, self._base_in = lanes_of(cmd), False
        threading.Thread(target=self._watch_load, args=(self.proc, cfg, turn), daemon=True).start()
        return None

    @staticmethod
    def _free_port(port):
        """`port`, o el siguiente en el que no escuche nadie."""
        import socket
        for p in range(port, min(port + 40, 65536)):
            try:
                socket.create_connection(("127.0.0.1", p), 0.4).close()
            except OSError:
                return p
        return port

    def _asks_key(self, port):
        """¿El motor abierto a la red rechaza de verdad a quien no trae la clave?"""
        try:
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                c.request("GET", "/props")
                return c.getresponse().status in (401, 403)
            finally:
                c.close()
        except Exception:
            return False

    def _relight(self, proc, turn, *events):
        """Vuelve a encenderlo, salvo que entretanto lo hayan apagado, hayan elegido otro modelo o ya haya otro encendido."""
        self.reviving = True
        try:
            with self._lock:
                if turn != self.turn or self.proc is not proc:
                    return False
                self.proc, self.warm = None, ""
                self._slots_on, self.slot_sid, self.slot_fresh, self.slot_tokens, self.slot_saved, self._base_in = False, "", False, 0, 0, False
                self.gpu_events.extend(events)
                self.start(turn)
                return True
        finally:
            self.reviving = False

    def coming_back(self):
        """¿Sigue ahí el motor de Jayth? "reviving" si se está volviendo a encender."""
        return "reviving" if self.reviving else self.mine()

    def _watch_load(self, proc, cfg, turn):
        """Mientras se carga el modelo: si la gráfica falla (sin memoria, controlador…), se vuelve a encender en el
        procesador con el mismo motor y se avisa; cuando está listo, se lee qué gráfica y cuántas capas usa."""
        port = int(cfg["llm_port"])
        end = time.time() + 3600
        while time.time() < end and self.proc is proc:
            code = proc.poll()
            if code is not None:
                if turn != self.turn:              # no falló: lo apagaron mientras cargaba
                    return
                if code != 0:                      # con un motor recién actualizado: se vuelve al anterior y se reintenta
                    try:
                        from . import componentes
                        back = componentes.engine_failed()
                    except Exception:
                        back = None
                    if back:
                        self._relight(proc, turn, ("motor", back))
                        return
                k = "%s|%s" % (cfg["llama_exe"], (active_model(cfg) or {}).get("path"))
                if code != 0 and any(str(a).startswith("--moe-cache") for a in proc.args or []) and self._no_moe != k:
                    self._no_moe = k               # sin la caché de expertos, antes de dar por perdida la gráfica
                    self._relight(proc, turn)
                    return
                if code != 0 and cfg["backend"] in ("cuda", "vulkan", "metal") and not self.cpu_only:
                    text = self.tail(200) if hasattr(self, "tail") else ""
                    if GPU_FAIL.search(text or ""):
                        line = next((l.strip() for l in reversed((text or "").splitlines()) if GPU_FAIL.search(l)), "")
                        self.cpu_only, self.gpu_note = True, line[:160]
                        self._relight(proc, turn, ("cpu", self.gpu_note))
                return
            if self._health(port) == 200:
                if self.key and not self._asks_key(port):          # abierto a la red y sin clave: se cierra ahora mismo
                    self.stop()
                    self.share_note = tr("El motor instalado no admite clave: actualízalo para compartir el modelo.")
                    SET.update({"share_model": False})
                    self.start()
                    return
                try:
                    with open(self.log, "r", encoding="utf-8", errors="replace") as f:
                        self.gpu_info = gpu_info_from_log(f.read(2_000_000))
                    if self.gpu_info.get("rpc"):
                        SET.update({"rpc_mem": dict(SET.snapshot().get("rpc_mem") or {}, **self.gpu_info["rpc"])})
                except OSError:
                    pass
                if self._crashes and self.lanes > 1 and cfg.get("warmup"):      # se cayó con gente trabajando: las instrucciones comunes, del disco y antes de que vuelvan
                    self.reviving = True
                    try:
                        self.warmup(saved=True)
                    finally:
                        self.reviving = False
                return self._guard(proc, cfg, turn)
            time.sleep(1.0)

    CRASHES, CRASH_SPAN = 3, 1800.0         # cuántas veces se vuelve a encender solo, y en cuánto tiempo

    def _guard(self, proc, cfg, turn):
        """El modelo ya está encendido: si se cierra solo, se vuelve a encender. Quien lo estuviera usando (también desde otro equipo) espera y sigue donde iba."""
        while self.proc is proc and self._stopping is not proc and proc.poll() is None:
            time.sleep(1.0)
        code = proc.poll()
        if turn != self.turn or self.proc is not proc or self._stopping is proc or code in (None, 0, 1, -2, -9, -15):      # lo apagó Jayth, o alguien desde el administrador de tareas
            return
        now = time.time()
        self._crashes = [t for t in self._crashes if now - t < self.CRASH_SPAN] + [now]
        try:                                    # por qué se cayó: el registro se vacía al encenderlo otra vez
            with open(self.log + ".caida", "w", encoding="utf-8") as f:
                f.write("%s · código %s\n%s\n\n%s" % (time.strftime("%Y-%m-%d %H:%M:%S"), code, " ".join(map(str, proc.args or [])), self.tail(60)))
        except OSError:
            pass
        if len(self._crashes) > self.CRASHES or SET.snapshot()["llm_mode"] == "external":
            return                              # algo no va bien en este equipo: lo dice la ventana, con «Encender modelo»
        end = self.tail(12) or ""
        if "--spec-type" in (proc.args or []) and (len(self._crashes) > 1 or re.search(r"draft|specul", end, re.I)):      # por adelantar fichas, o ya van dos: sin eso
            self._no_spec = "%s|%s" % (cfg["llama_exe"], (active_model(cfg) or {}).get("path"))
        line, events = next((l.strip() for l in reversed(end.splitlines()) if GPU_FAIL.search(l)), ""), [("caida", "")]
        if len(self._crashes) > 1 and gpu_engine(cfg) and line:          # otra vez, y por la gráfica: sigue en el procesador
            self.cpu_only, self.gpu_note = True, line[:160]
            events.insert(0, ("cpu", self.gpu_note))
        self._relight(proc, turn, *events)

    def stop(self):
        self.turn += 1                             # (antes de esperar turno: si se está volviendo a encender solo, que no llegue a hacerlo)
        with self._lock:
            self._stop()

    def _stop(self):
        self._stopping = self.proc
        if self.proc is not None and self.proc.poll() is None:
            try:                                   # lo leído de la conversación en curso queda en disco para la próxima vez
                if self.slot_sid and not any(s.run for s in SESSIONS.values()):
                    self.slot_save(self.slot_sid, force=True)
            except Exception:
                pass
            osys.kill_tree(self.proc.pid)
            try:
                self.proc.wait(5)
            except Exception:
                pass
        self.proc = None
        self.key = ""
        self.warm = ""
        self._slots_on, self.slot_sid, self.slot_fresh, self.slot_tokens, self.slot_saved = False, "", False, 0, 0
        self._base_in = False                      # (al encenderlo otra vez, el motor no tiene leído nada)

    def mine(self):
        return self.proc is not None and self.proc.poll() is None

    def tail(self, n=60):
        try:
            with open(self.log, "rb") as f:
                return b"\n".join(f.read()[-12000:].splitlines()[-n:]).decode("utf-8", "replace")
        except Exception:
            return ""


LLM_MGR = LLM()


# ---------------------------------------------------------------- equipos grandes y varios ordenadores
# Los modelos enormes (Kimi K3: 2,8 billones de parámetros, 466 GB en 1 bit) no caben en un solo equipo normal. llama.cpp
# puede repartir uno entre varios ordenadores de la red: en cada uno corre ggml-rpc-server, que presta su gráfica o su
# RAM, y el equipo que lleva Jayth lo usa con --rpc. Ojo: el servidor RPC no tiene contraseña; solo en una red de confianza.
_BLOCKED_ARGS = {"-m", "--model", "-mu", "--model-url", "-hf", "-hfr", "--hf-repo", "--host", "--port", "--api-key",
                 "--api-key-file", "--rpc"}


def rpc_list(cfg=None):
    """Equipos que prestan su gráfica o su RAM («IP:puerto»; sin puerto se usa el de ggml-rpc-server, 50052)."""
    out = []
    for s in (cfg or SET.snapshot()).get("rpc_servers") or []:
        s = str(s).strip().replace("http://", "").replace("https://", "").rstrip("/")
        if not s:
            continue
        if not re.search(r":\d+$", s) or s.startswith("[") and not re.search(r"\]:\d+$", s):
            s += ":50052"
        out.append(s)
    return out


def extra_args(cfg=None):
    """Argumentos extra que el usuario quiere para llama-server (p. ej. «-sm row -ts 3,1» o «--numa distribute»), sin los
    que Jayth necesita controlar (modelo, dirección, puerto, clave y equipos RPC, que tienen su propio ajuste)."""
    import shlex
    text = str((cfg or SET.snapshot()).get("llama_extra_args") or "").strip()
    if not text:
        return []
    try:   # sin modo POSIX: las barras invertidas de rutas y patrones (-ot "blk\.\d+\.ffn_.*=CPU") se quedan como están
        parts = [p[1:-1] if len(p) > 1 and p[0] == p[-1] and p[0] in "\"'" else p for p in shlex.split(text, posix=False)]
    except ValueError:
        parts = text.split()
    out, skip = [], False
    for p in parts:
        if skip:
            skip = False
            if not p.startswith("-"):
                continue
        name = p.split("=", 1)[0]
        if name in _BLOCKED_ARGS:
            skip = "=" not in p
            continue
        out.append(p)
    return out


class RpcHost:
    """Presta este equipo a otro Jayth de la red: arranca ggml-rpc-server (viene con llama.cpp) para que el otro reparta
    un modelo usando la gráfica o la RAM de este. Se apaga al cerrar Jayth."""
    def __init__(self):
        self.proc = None
        self.log = os.path.join(paths.HOME, "rpc-server.log")

    def exe(self, cfg=None):
        d = os.path.dirname((cfg or SET.snapshot()).get("llama_exe") or "")
        for n in ("ggml-rpc-server", "rpc-server"):
            p = os.path.join(d, osys.exe(n))
            if d and os.path.isfile(p):
                return p
        return ""

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self):
        """Arranca el servidor. Devuelve None o el texto del error."""
        if self.running():
            return None
        cfg = SET.snapshot()
        exe = self.exe(cfg)
        if not exe:
            return tr("El motor instalado no trae ggml-rpc-server. Actualízalo con «Cambiar o actualizar el motor…».")
        port = int(cfg.get("rpc_port") or 50052)
        cmd = [exe, "-H", "0.0.0.0", "-p", str(port), "-c", "-t", str(cfg["threads"])]
        bindir = os.path.dirname(exe)
        env = dict(os.environ)
        if osys.LINUX:
            env["LD_LIBRARY_PATH"] = bindir + os.pathsep + env.get("LD_LIBRARY_PATH", "")
        elif osys.MAC:
            env["DYLD_LIBRARY_PATH"] = bindir + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
        lf = open(self.log, "wb")
        self.proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=bindir, env=env,
                                     **osys.popen_kwargs())
        for _ in range(20):
            time.sleep(0.25)
            if self.proc.poll() is not None:
                tail = self.tail(8)
                self.proc = None
                return tr("El servidor RPC se cerró al arrancar: %s") % (tail.strip().splitlines()[-1] if tail.strip() else "?")
        return None

    def stop(self):
        if self.running():
            osys.kill_tree(self.proc.pid)
            try:
                self.proc.wait(5)
            except Exception:
                pass
        self.proc = None

    def tail(self, n=20):
        try:
            with open(self.log, "rb") as f:
                return b"\n".join(f.read()[-6000:].splitlines()[-n:]).decode("utf-8", "replace")
        except Exception:
            return ""

    @staticmethod
    def addresses():
        """Direcciones de este equipo en la red (las que hay que escribir en el otro Jayth)."""
        import socket
        ips = []
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ip = info[4][0]
                if not ip.startswith("127.") and ip not in ips:
                    ips.append(ip)
        except OSError:
            pass
        try:                                    # la de la ruta por defecto (no envía nada: UDP sin datos)
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("192.0.2.1", 9))
            ip = s.getsockname()[0]
            s.close()
            if ip not in ips and not ip.startswith("127."):
                ips.insert(0, ip)
        except OSError:
            pass
        return ips


RPC_HOST = RpcHost()


# ---------------------------------------------------------------- compartir el modelo con otros Jayth de la red
LANE_CTX, LANES_MAX = 16384, 8       # lo que necesita cada persona para trabajar con herramientas, y a cuántas como mucho


def share_lanes(cfg, m=None):
    """Las plazas con las que se enciende el modelo al compartirlo: una por persona y, si caben, otra más para los documentos que Jayth lee por ella."""
    n, own = share_people(cfg, m), extra_args(cfg)
    if n < 2 or "-np" in own or "--parallel" in own:
        return n
    m = m or active_model(cfg)
    return next((s for s in range(2 * n, n, -1) if effective_ctx(cfg, m, s) // LANE_CTX >= n), n)


def share_people(cfg, m=None):
    """A cuántas personas a la vez atiende el modelo al compartirlo: las que caben en su contexto en este equipo."""
    try:
        from . import ajuste
        if not ajuste.engine_caps(cfg["llama_exe"]).get("kvu"):
            return 1                                      # un motor antiguo partiría el contexto en trozos fijos
        m = m or active_model(cfg)
        own = extra_args(cfg)
        if "-np" in own or "--parallel" in own:
            return max(1, min(lanes_of(own), LANES_MAX))        # lo que puso el usuario a mano: así la memoria se cuenta para esos
        return next((n for n in range(LANES_MAX, 1, -1) if effective_ctx(cfg, m, n) // LANE_CTX >= n), 1)
    except Exception:
        return 1


def lanes_of(cmd):
    """Las ranuras con las que se lanzó el motor (vale la última: los argumentos extra del usuario mandan)."""
    n = 1
    for a, b in zip(cmd, cmd[1:]):
        if a in ("-np", "--parallel") and re.fullmatch(r"-?\d+", str(b)):
            n = int(b) if int(b) > 0 else 4               # «-1»: lo decide el motor (4)
    return n


def share_key():
    """La clave para usar el modelo de este equipo desde otro (en la bóveda; se crea la primera vez)."""
    k = SET.snapshot().get("share_key") or ""
    if not k:
        import secrets
        k = "jayth-" + secrets.token_urlsafe(24)
        SET.update({"share_key": k})
    return k


def share_info(cfg=None):
    """Para la fila de Ajustes: {'on': ¿se está compartiendo ahora?, 'urls': direcciones que poner en el otro equipo, 'key':
    su clave, 'lanes': a cuántos atiende a la vez, 'why': por qué no, si se pidió y no se está compartiendo}."""
    cfg = cfg or SET.snapshot()
    want, on = bool(cfg.get("share_model")), bool(LLM_MGR.mine() and LLM_MGR.key)
    why = ""
    if want and not on:
        why = tr("Estás usando un modelo por API: solo se comparten los de este equipo.") if cfg.get("llm_mode") == "external" else \
            tr("Se compartirá cuando enciendas el modelo.") if not LLM_MGR.mine() else tr("Se compartirá al volver a encender el modelo.")
    elif not want:
        why = LLM_MGR.share_note
    urls = ["http://%s:%d/v1" % (ip, int(cfg["llm_port"])) for ip in RpcHost.addresses()] if want else []
    if want and not urls:
        why = why or tr("Este equipo no está conectado a ninguna red.")
    return {"on": on and bool(urls), "urls": urls, "key": share_key() if want else "", "why": why,
            "lanes": min(LLM_MGR.lanes, share_people(cfg)) if on else share_people(cfg) if want else 1}


def shutdown():
    from . import harness
    for s in SESSIONS.values():
        if s.run:
            s.run.request_stop()
    LLM_MGR.stop()
    RPC_HOST.stop()
    # los programas auxiliares que haya abierto este Jayth (voces, dictado, música, buscador): cada uno, por su propio
    # proceso. Antes el buscador (~1 GB) y el de música (5-16 GB) seguían ocupando memoria después de cerrar
    for mod, obj, fn in (("voice", "KOKORO", "close"), ("voice", "DICTATION", "close"), ("voces", "LLAMA", "close"),
                         ("musica", "SERVER", "close"), ("conocimiento", "ENGINE", "stop")):
        m = sys.modules.get(__package__ + "." + mod)
        try:
            if m is not None:                   # si no se cargó, no abrió nada
                getattr(getattr(m, obj), fn)()
        except Exception:
            pass
    harness.bg_stop_all()
    harness.mcp_stop_all()
    for s in list(SESSIONS.values()):           # lo último que quedara por escribir
        if s._out:
            s.save()
    save_index()


TEXT_LIMIT = 40000


def attach_limit(cfg, n):
    """Caracteres que se incluyen de cada adjunto: entre todos, hasta un tercio de lo que cabe en la conversación."""
    from . import capacidad
    return int(max(4000, min(400000, capacidad.contexto(cfg) * capacidad.CHARS_PER_TOKEN / 3 / max(1, n))))


def attachments_text(files, limit=TEXT_LIMIT):
    """Texto de los documentos adjuntos para incluirlo en el mensaje (con su nombre como encabezado). De cada uno, `limit`
    caracteres como mucho; si no cabe entero se dice y se explica cómo leer el resto (antes se cortaba sin avisar, y el
    agente contestaba como si lo hubiera leído todo)."""
    from . import lectura
    out = []
    for p in files or []:
        name, more = os.path.basename(p), ""
        try:
            if os.path.splitext(p)[1].lower() in A.T.DOC_EXTS:
                txt, more = lectura.excerpt(p, limit)
            else:
                with open(p, "rb") as f:
                    raw = f.read(limit * 4 + 4)
                txt = A.T.decode_file(raw, cut=len(raw) > limit * 4)
                if txt is None:
                    txt = "(archivo binario: no se puede leer como texto; ruta %s)" % p
                else:
                    if len(txt) > limit:
                        txt = txt[:limit].rsplit("\n", 1)[0] if "\n" in txt[:limit] else txt[:limit]
                        more = "solo se ve hasta la línea %d: lee el resto con read_file desde ahí" % (txt.count("\n") + 1)
        except Exception as e:
            txt = "(no se pudo leer: %s)" % e
        out.append("### %s\nRuta: %s\n```\n%s\n```%s" % (name, p, txt[:limit], "\n(Aviso de Jayth: %s.)" % more if more else ""))
    return "\n\n".join(out)
