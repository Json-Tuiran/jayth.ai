# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Modelos por API: lo que cambia de un servicio a otro. Cada servicio compatible con OpenAI admite parámetros distintos
(unos rechazan la temperatura, otros llaman distinto al límite de salida) y cada modelo tiene su propio contexto, que no
tiene nada que ver con el de los modelos locales. Aquí se averigua —preguntando al servicio y aprendiendo de sus
rechazos— en vez de suponerlo."""
import os, re, json, time, base64, threading, http.client, urllib.request, urllib.parse
from . import paths, APP_NAME

CTX_LOCAL = 16384          # servidor propio que no dice su contexto (si resulta ser menos, se aprende de su error)
CTX_REMOTE = 128000        # servicio en la nube del que no se sabe nada
OUT_REMOTE = 32000         # salida por respuesta que se pide a un servicio en la nube (el pensamiento también cuenta)
CTX_CAP = 200000           # tope por defecto de lo que se envía en cada paso (ajuste api_ctx_max; 0 = sin tope)
_FILE = os.path.join(paths.HOME, "cache", "api_modelos.json")
_INFO = {}                 # "dirección|modelo" → {"ctx", "out", "t"}
_LOADED = []
_LOCK = threading.Lock()
_GUESS = ((r"claude", 200000), (r"gemini", 1000000), (r"gpt-4o|gpt-4\.1|gpt-5|chatgpt|^o[134](-|$)", 128000),
          (r"grok", 128000), (r"deepseek", 64000), (r"mistral|codestral", 128000))
# (en orden: lo cargado de verdad antes que lo que el modelo admitiría; max_model_len es el nombre de vLLM y SGLang)
_CTX_KEYS = ("loaded_context_length", "max_model_len", "max_input_tokens", "context_length", "context_window", "max_context_length",
             "inputTokenLimit", "input_token_limit", "n_ctx")
_OUT_KEYS = ("max_output_tokens", "max_completion_tokens", "outputTokenLimit", "output_token_limit", "max_tokens")


def is_local(url):
    """¿Es un servidor de este equipo o de la red propia (Ollama, LM Studio, el de la oficina, el servidor de casa al que
    se entra por Tailscale)?"""
    h = (urllib.parse.urlparse(url or "").hostname or "").lower()
    if not h or "." not in h or h.endswith((".local", ".lan", ".internal", ".home.arpa", ".localdomain", ".ts.net")):
        return True
    # privadas, y 100.64.0.0/10 (red compartida que usan Tailscale y otras VPN para los equipos propios)
    return bool(re.match(r"^(127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.|"
                         r"169\.254\.|0\.0\.0\.0$|::1$|f[cd][0-9a-f]{2}:)", h))


# ---- conexión: directa o por el proxy de la empresa
_TLS = []
_TLS_LOCK = threading.Lock()


def tls_context():
    """Contexto TLS compartido: se crea una vez (leer el almacén de certificados de Windows en cada petición era lento)."""
    with _TLS_LOCK:
        if not _TLS:
            import ssl
            _TLS.append(ssl.create_default_context())
        return _TLS[0]


def proxy_for(url):
    """El proxy del sistema que toca para esa dirección (los ajustes de Windows o macOS, o HTTPS_PROXY), o None. Nunca para
    un servidor de este equipo o de la red propia: el proxy de la empresa no sabría llegar a él."""
    u = urllib.parse.urlparse(url or "")
    if is_local(url) or not u.hostname:
        return None
    try:
        if urllib.request.proxy_bypass(u.hostname):
            return None
        p = urllib.request.getproxies()
    except Exception:
        return None
    p = p.get(u.scheme) or p.get("all") or ""
    if p and "://" not in p:
        p = "http://" + p
    q = urllib.parse.urlparse(p)
    return q if q.hostname and q.scheme in ("http", "https") else None       # (los SOCKS no los entiende http.client)


def connection(url, timeout=10):
    """(conexión sin abrir, prefijo de la ruta, cabeceras) para llamar a `url`, por el proxy del sistema si lo hay. Las
    llamadas al modelo no pasan por urllib (hay que poder cortarlas), y antes se saltaban el proxy: en una red de empresa
    la lista de modelos se veía y el chat no conectaba."""
    u = urllib.parse.urlparse(url)
    tls = u.scheme == "https"
    port = u.port or (443 if tls else 80)
    p = proxy_for(url)
    if p is None:
        if tls:
            return http.client.HTTPSConnection(u.hostname, port, timeout=timeout, context=tls_context()), "", {}
        return http.client.HTTPConnection(u.hostname, port, timeout=timeout), "", {}
    auth = {}
    if p.username:
        who = "%s:%s" % (urllib.parse.unquote(p.username), urllib.parse.unquote(p.password or ""))
        auth = {"Proxy-Authorization": "Basic " + base64.b64encode(who.encode("utf-8")).decode("ascii")}
    pport = p.port or (443 if p.scheme == "https" else 80)
    if tls:                                    # túnel: el proxy no ve la clave ni la conversación
        c = http.client.HTTPSConnection(p.hostname, pport, timeout=timeout, context=tls_context())
        c.set_tunnel(u.hostname, port, headers=auth)
        return c, "", {}
    return http.client.HTTPConnection(p.hostname, pport, timeout=timeout), "http://%s:%d" % (u.hostname, port), auth


def _open(req, timeout):
    """urlopen, sin proxy para lo que está en este equipo o en la red propia."""
    if is_local(req.full_url):
        return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def _load():
    if _LOADED:
        return
    _LOADED.append(1)
    try:
        with open(_FILE, "r", encoding="utf-8") as f:
            j = json.load(f)
        if isinstance(j, dict):
            _INFO.update({k: v for k, v in j.items() if isinstance(v, dict)})
    except (OSError, ValueError):
        pass


def _store():
    try:
        os.makedirs(os.path.dirname(_FILE), exist_ok=True)
        tmp = "%s.%d.tmp" % (_FILE, os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_INFO, f, ensure_ascii=False, indent=1)
        os.replace(tmp, _FILE)
    except OSError:
        pass


def _pick(obj, keys):
    for src in (obj, obj.get("top_provider"), obj.get("limits"), obj.get("meta"), obj.get("capabilities")):
        if isinstance(src, dict):
            for k in keys:
                v = src.get(k)
                if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 1024:
                    return int(v)
    return 0


def read_limits(obj):
    """De la ficha de un modelo (cada servicio la escribe a su manera): contexto y salida máxima; 0 si no lo dice."""
    if not isinstance(obj, dict):
        return 0, 0
    return _pick(obj, _CTX_KEYS), _pick(obj, _OUT_KEYS)


LEVELS = ("none", "off", "minimal", "low", "medium", "high", "xhigh", "max")      # niveles que usan los modelos, de menos a más
_CARDS = {}                # (dirección, modelo) → {"eff": [niveles] o None, "vis": True/False/None}, si el servicio lo publica


def read_card(obj):
    """De la ficha de un modelo: los niveles de razonamiento que admite ([] = no razona; None = no lo dice) y si entiende
    imágenes (None = no lo dice). Así las publican Magnitude y OpenRouter; Claude, en «capabilities»."""
    if not isinstance(obj, dict):
        return {"eff": None, "vis": None}
    caps = obj.get("capabilities")
    if isinstance(caps, dict) and isinstance(caps.get("effort"), dict):
        yes = lambda x: isinstance(x, dict) and x.get("supported") is True
        img = caps.get("image_input")
        return {"eff": [k for k in LEVELS if yes(caps["effort"].get(k))], "vis": yes(img) if isinstance(img, dict) else None}
    r, arch = obj.get("reasoning"), obj.get("architecture")
    eff = r.get("supported_efforts") if isinstance(r, dict) else ([] if "supported_parameters" in obj else None)
    mods = arch.get("input_modalities") if isinstance(arch, dict) else None
    return {"eff": [str(x) for x in eff] if isinstance(eff, list) else None,
            "vis": ("image" in mods) if isinstance(mods, list) and mods else None}


def _note_card(url, model, obj):
    c = read_card(obj)
    if c["eff"] is not None or c["vis"] is not None:
        _CARDS[(url, model)] = c


def card(url, model):
    """Lo que se sabe de la ficha del modelo (sin preguntar al servicio): {"eff", "vis"}."""
    k = ((url or "").rstrip("/"), model or "")
    if k in _CARDS:
        return _CARDS[k]
    with _LOCK:
        _load()
        got = _INFO.get("%s|%s" % k) or {}
    return {"eff": got.get("eff"), "vis": got.get("vis")}


def _get(url, key, timeout):
    headers = {"Authorization": "Bearer " + (key or "local"), "User-Agent": APP_NAME, "Accept": "application/json"}
    if "anthropic.com" in url:
        headers.update({"x-api-key": key or "", "anthropic-version": "2023-06-01"})
    raw = _open(urllib.request.Request(url, headers=headers), timeout).read(8_000_000)
    return json.loads(raw.decode("utf-8", "replace"))


def _post(url, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": APP_NAME})
    with _open(req, timeout) as r:
        return json.loads(r.read(8_000_000).decode("utf-8", "replace"))


_SLOTS = {}                # (dirección, modelo) → peticiones que ese servidor propio atiende a la vez
_ENGINES = {}              # dirección → (cuándo se preguntó, {"split", "name"} o None)


def _note_engine(url, props):
    tpl = props.get("chat_template") if isinstance(props, dict) else None
    e = None
    if tpl and isinstance(tpl, str) and "default_generation_settings" in props:
        name = props.get("model_alias") or os.path.basename(str(props.get("model_path") or "").replace("\\", "/"))
        e = {"split": "<|tool_call>call:" in tpl, "name": str(name or "")}
    _ENGINES[(url or "").rstrip("/")] = (time.time(), e)
    return e


def engine(url, key=""):
    """Si un servidor propio es llama.cpp (el modelo que comparte otro Jayth, casi siempre): {"split": ¿su plantilla quiere el texto y
    la acción por separado?, "name": el modelo}; None si es otra cosa. Con él valen las mismas ayudas que con el motor de este
    equipo; sin ellas, quien usa el modelo de otro trabajaba peor que su dueño. Pregunta al servidor: fuera de la interfaz."""
    u = (url or "").rstrip("/")
    if not is_local(u) or provider(u) != "selfhosted":
        return None
    t, e = _ENGINES.get(u) or (0, None)
    if time.time() - t < 600:
        return e
    try:
        return _note_engine(u, _get(re.sub(r"/v1/?$", "", u) + "/props", key, 4))
    except Exception:
        return e


def health(url):
    """Qué contesta el motor (llama.cpp) de esa dirección: 200 (listo), 503 (cargando el modelo) o None (no hay nadie)."""
    try:
        conn, prefix, via = connection(re.sub(r"/v1/?$", "", (url or "").rstrip("/")) + "/health", 4)
        try:
            conn.request("GET", prefix + "/health", headers=dict(via))
            return conn.getresponse().status
        finally:
            conn.close()
    except Exception:
        return None


def first_model(url, key=""):
    """El modelo que tiene un servidor propio, para quien dejó el nombre en blanco ('' si no lo dice)."""
    try:
        d = _get((url or "").rstrip("/") + "/models", key, 4)
        return next((str(x["id"]) for x in d.get("data") or [] if isinstance(x, dict) and x.get("id")), "")
    except Exception:
        return ""


def slots(url, model=""):
    """Cuántas peticiones a la vez atiende un servidor propio (lo que se supo al preguntarle); 1 si no lo dijo."""
    u = (url or "").rstrip("/")
    return _SLOTS.get((u, model)) or _SLOTS.get((u, "")) or 1


def fetch_own(url, key, model, timeout=4):
    """Lo que dice un servidor propio con sus rutas particulares: {"ctx", "eff", "vis"} (falta lo que no diga). Ollama, LM
    Studio y llama.cpp no publican en /models el contexto con el que tienen cargado el modelo; si se supone de más, el
    servidor recorta la conversación por el principio (las instrucciones) sin avisar."""
    root = re.sub(r"/v1/?$", "", (url or "").rstrip("/"))
    p, out = provider(url), {}

    def ask(fn):
        try:
            return fn()
        except Exception:
            return None
    same = lambda a: str(a or "").split(":latest")[0].lower() == (model or "").split(":latest")[0].lower()
    if p == "ollama":
        ps = ask(lambda: _get(root + "/api/ps", key, timeout)) or {}
        it = next((x for x in ps.get("models") or [] if same(x.get("model")) or same(x.get("name"))), None) or {}
        n = it.get("context_length")
        show = ask(lambda: _post(root + "/api/show", {"model": model}, timeout)) or {}
        if not n:                                  # aún no está cargado: lo que fija su receta (si no, se sabrá al cargarlo)
            m = re.search(r"(?m)^num_ctx\s+(\d+)", str(show.get("parameters") or ""))
            n = int(m.group(1)) if m else 0
            out["later"] = True
        if n:
            out["ctx"] = int(n)
        caps = show.get("capabilities")
        if isinstance(caps, list) and caps:
            out["vis"] = "vision" in caps
    elif p == "lmstudio":
        j = ask(lambda: _get(root + "/api/v0/models/" + urllib.parse.quote(model or "", safe="/"), key, timeout)) or {}
        n = j.get("loaded_context_length")
        if n:
            out["ctx"] = int(n)
        else:
            out["later"] = True
        if j.get("type") in ("vlm", "llm"):
            out["vis"] = j["type"] == "vlm"
    elif p == "selfhosted":                        # llama.cpp (también el modelo que comparte otro Jayth)
        j = ask(lambda: _get(root + "/props", key, timeout)) or {}
        if j:
            _note_engine(url, j)
        n = (j.get("default_generation_settings") or {}).get("n_ctx") or j.get("n_ctx")
        if n:
            out["ctx"] = int(n)
        if j.get("total_slots"):
            _SLOTS[((url or "").rstrip("/"), "")] = int(j["total_slots"])
        if isinstance(j.get("modalities"), dict) and "vision" in j["modalities"]:
            out["vis"] = bool(j["modalities"]["vision"])
        eff = template_levels(j.get("chat_template"))
        if eff:
            out["eff"] = eff
    return out


# Los niveles que admite un modelo están escritos en su plantilla, cada uno a su manera: una lista («not in ('xhigh', 'high',
# 'low', 'off')»), un mapa ({'low': 8, …}) o comparaciones. Se leen las palabras de nivel de las instrucciones que hablan
# del esfuerzo, sin contar los textos de error.
_TPL_STMT = re.compile(r"\{[%{].*?[%}]\}", re.S)
_TPL_WORD = re.compile(r"""['"](none|off|minimal|low|medium|high|xhigh|max)['"]""")
_TPL_ALIAS = re.compile(r"""==\s*['"](\w+)['"]\s*-?%\}\s*\{%-?\s*set\s+\w*effort\w*\s*=\s*['"](\w+)['"]""")


def template_levels(tpl):
    """Niveles de razonamiento que admite un modelo según su plantilla, de menos a más ([] si no los tiene). Si solo dice
    el de fábrica (gpt-oss), los tres de siempre."""
    tpl = str(tpl or "")
    if "effort" not in tpl:
        return []
    found = {w for s in _TPL_STMT.findall(tpl) if "effort" in s and "raise_exception" not in s for w in _TPL_WORD.findall(s)}
    for a, b in _TPL_ALIAS.findall(tpl):           # «si pide high, usa xhigh»: son el mismo; se deja el que entiende todo el mundo
        if a in found and b in found:
            found.discard(b)
    if len(found) < 2:
        return ["low", "medium", "high"]
    return [w for w in LEVELS if w in found]


def fetch(url, key, model, timeout=8):
    """Pregunta al servicio por el modelo: primero su ficha y, si no la da, la lista entera. Devuelve (contexto, salida)."""
    url = (url or "").rstrip("/")
    ctx = out = 0
    try:
        obj = _get(url + "/models/" + urllib.parse.quote(model, safe=""), key, timeout)
        ctx, out = read_limits(obj)
        _note_price(url, model, obj)
        _note_card(url, model, obj)
    except Exception:
        pass
    if not ctx:
        try:
            j = _get(url + "/models", key, timeout)
            data = (j.get("data") or j.get("models") or []) if isinstance(j, dict) else j
            for it in data or []:
                if isinstance(it, dict) and (it.get("id") or it.get("name") or "") in (model, "models/" + model):
                    c, o = read_limits(it)
                    ctx, out = c or ctx, o or out
                    if it.get("owned_by") in ("vllm", "sglang") and is_local(url):     # atienden muchas peticiones a la vez
                        _SLOTS[(url, model)] = 4
                    _note_price(url, model, it)
                    _note_card(url, model, it)
                    break
        except Exception:
            pass
    if is_local(url) and provider(url) != "magnitude":      # lo que tiene cargado de verdad manda sobre lo que el modelo admitiría
        got = fetch_own(url, key, model)
        ctx = got.get("ctx") or (0 if got.get("later") else ctx)
        if got.get("eff") is not None or got.get("vis") is not None:
            old = _CARDS.get((url, model)) or {"eff": None, "vis": None}
            _CARDS[(url, model)] = {"eff": got["eff"] if got.get("eff") is not None else old["eff"],
                                    "vis": got["vis"] if got.get("vis") is not None else old["vis"]}
    return ctx, out


_PRICES = {}               # (dirección, modelo) → (entrada, salida) en US$ por millón de tokens, si el servicio lo publica


def read_prices(obj):
    """Precio que publica el servicio en la ficha del modelo, en US$ por millón de tokens (entrada, salida), o None.
    OpenRouter lo da por token («0.000003»); otros, ya por millón."""
    pr = obj.get("pricing") if isinstance(obj, dict) else None
    if not isinstance(pr, dict):
        return None
    try:
        a = float(pr.get("prompt") or pr.get("input") or 0)
        b = float(pr.get("completion") or pr.get("output") or 0)
    except (TypeError, ValueError):
        return None
    if a <= 0 and b <= 0:
        return None
    return (a * 1e6, b * 1e6) if max(a, b) < 0.01 else (a, b)


def _note_price(url, model, obj):
    pr = read_prices(obj)
    if pr:
        _PRICES[((url or "").rstrip("/"), model)] = pr


def prices(url, model):
    """Precio publicado por el servicio para ese modelo (lo que se supo al preguntarle por sus límites), o None."""
    k = ((url or "").rstrip("/"), model)
    if k in _PRICES:
        return _PRICES[k]
    with _LOCK:
        _load()
        got = _INFO.get("%s|%s" % k) or {}
    return (float(got["pin"]), float(got["pout"])) if got.get("pin") is not None and got.get("pout") is not None else None


def limits(url, key, model, ask=False):
    """Lo que se sabe del modelo: {"ctx", "out"} (0 = no se sabe). Con ask=True, si no se sabe (o el dato es de hace más
    de una semana), se pregunta al servicio; hacerlo fuera del hilo de la interfaz."""
    k = "%s|%s" % ((url or "").rstrip("/"), model or "")
    with _LOCK:
        _load()
        got = dict(_INFO.get(k) or {})
    # Un servidor propio carga cada vez el modelo con el contexto que toque (Magnitude lo recorta según la memoria libre,
    # Ollama según su ajuste): su dato se renueva a menudo, que preguntarle es instantáneo
    own = is_local(url)
    age = (300 if got.get("ctx") else 0) if own else 7 * 86400
    if ask and model and (not got or time.time() - float(got.get("t") or 0) > age):
        ctx, out = fetch(url, key, model)
        if ctx or out or not got:
            got = {"ctx": ctx or int(got.get("ctx") or 0), "out": out or int(got.get("out") or 0),
                   "t": time.time() if (ctx or out or own) else time.time() - 6 * 86400}    # sin respuesta: se reintenta mañana
            pr = _PRICES.get(((url or "").rstrip("/"), model))
            if pr:
                got["pin"], got["pout"] = pr
            got.update({k2: v for k2, v in card(url, model).items() if v is not None})
            with _LOCK:
                _INFO[k] = got
                _store()
    return {"ctx": int(got.get("ctx") or 0), "out": int(got.get("out") or 0)}


_CTX_ERR = (r"maximum context length (?:is|of) (\d[\d,.]*)", r"context (?:length|window|size)[^\d]{0,40}(\d[\d,.]*)", r"n_ctx[^\d]{0,20}(\d[\d,.]*)",
            r"\blimit:?\s*(\d[\d,.]*)", r"(\d[\d,.]*)\s*(?:tokens? )?(?:maximum|max|limit)", r">\s*(\d[\d,.]*)\s*maximum")


def learn_context(url, model, error, used=0):
    """El servicio rechazó la petición por larga: de su mensaje sale cuánto admite («maximum context length is 32768
    tokens», «Limit 8000, Requested 17342»). Se recuerda y se devuelve; 0 si no lo dice. used: lo que se le envió, para
    no creerse una cifra que no explica el rechazo."""
    text = str(error or "")
    for rx in _CTX_ERR:
        for m in re.finditer(rx, text, re.I):
            n = int(re.sub(r"\D", "", m.group(1)) or 0)
            if 1024 <= n and (not used or n < used * 1.5):
                k = "%s|%s" % ((url or "").rstrip("/"), model or "")
                with _LOCK:
                    _load()
                    got = dict(_INFO.get(k) or {})
                    got.update({"ctx": n, "t": time.time()})
                    _INFO[k] = got
                    _store()
                return n
    return 0


def recheck(url, key, model):
    """Vuelve a preguntar a un servidor propio, una vez por arranque de Jayth, cuánto contexto tiene ese modelo: Ollama y LM
    Studio solo lo dicen de verdad con el modelo ya cargado. Devuelve los tokens (0 si no lo dice)."""
    k = "%s|%s" % ((url or "").rstrip("/"), model or "")
    with _LOCK:
        if k in _CHECKED:
            return int((_INFO.get(k) or {}).get("ctx") or 0)
        _CHECKED.add(k)
        if k in _INFO:
            _INFO[k] = dict(_INFO[k], t=0)
    return limits(url, key, model, ask=True)["ctx"]


_CHECKED = set()
_ENDS = {}                 # (dirección, modelo) → [respuestas con su final, sin él]


def note_end(url, model, ended):
    """Apunta si la respuesta llegó con su final («finish_reason» o [DONE])."""
    e = _ENDS.setdefault(((url or "").rstrip("/"), model), [0, 0])
    e[0 if ended else 1] += 1


def never_ends(url, model):
    """¿Es un servidor que nunca dice que ha terminado? Entonces no se puede tomar cada respuesta suya por un corte."""
    good, bad = _ENDS.get(((url or "").rstrip("/"), model), (0, 0))
    return not good and bad >= 2


def guess_ctx(model):
    low = (model or "").lower().split("/")[-1]
    return next((n for pat, n in _GUESS if re.search(pat, low)), CTX_REMOTE)


def context(cfg):
    """Tokens de conversación que Jayth deja crecer con el modelo por API activo antes de recortar y resumir."""
    url, model = cfg.get("external_url") or "", cfg.get("external_model") or ""
    own = int(cfg.get("n_ctx") or 0)
    if is_local(url):                      # servidor propio: lo que dice él; si no lo dice, lo que fijó el usuario
        n = limits(url, "", model)["ctx"]
        return n or own or CTX_LOCAL
    n = limits(url, "", model)["ctx"] or guess_ctx(model)
    cap = int(cfg.get("api_ctx_max", CTX_CAP) or 0)
    return min(n, cap) if cap else n


def max_out(cfg, high=False):
    """Tokens de salida que se piden por respuesta al modelo activo (los decide capacidad.py)."""
    from . import capacidad
    return capacidad.salida(cfg, capacidad.contexto(cfg), high)


# ---- parámetros que un servicio no admite: se aprende de su rechazo y no se le vuelven a enviar
_RULES = {}                # (dirección, modelo) → {"drop": set, "rename": bool, "max_out": int}
_OPTIONAL = ("temperature", "top_p", "reasoning_effort", "stream_options", "parallel_tool_calls", "seed", "reasoning", "thinking",
             "enable_thinking", "thinking_budget", "chat_template_kwargs", "include_reasoning", "extra_body")
_OUT = ("max_tokens", "max_completion_tokens")


# ---- esfuerzo y razonamiento de cada servicio (según su documentación, consultada el 22-11-2026)
# Cada uno lo recibe con su parámetro propio. Claude va por su API nativa (jayth/claude.py), que lo toma de
# «reasoning_effort». Si un servicio rechaza el parámetro, learn() lo quita y, desde entonces, el esfuerzo se le pide al
# modelo en sus instrucciones (effort_hint): es una indicación, no un límite, pero es lo que queda.
_PROVIDERS = (("openrouter", ("openrouter.ai",)), ("openai", ("api.openai.com",)),
              ("gemini", ("generativelanguage.googleapis.com",)), ("deepseek", ("api.deepseek.com",)), ("xai", ("api.x.ai",)),
              ("groq", ("api.groq.com",)), ("kimi", ("api.moonshot.ai", "api.moonshot.cn", "api.kimi.com")),
              ("glm", ("api.z.ai", "open.bigmodel.cn")), ("dashscope", ("dashscope.aliyuncs.com", "dashscope-intl.aliyuncs.com",
                                                                         "dashscope-us.aliyuncs.com")),
              ("mistral", ("api.mistral.ai",)))
# servicios que exigen que se les devuelva su razonamiento en los pasos con herramientas (si no: HTTP 400)
_ECHO_REASONING = ("deepseek", "kimi")
DASHSCOPE_BUDGET = 4096


def _host(base):
    try:
        return (urllib.parse.urlparse(base).hostname or "").lower()
    except ValueError:
        return ""


def provider(base):
    """Qué servicio es: 'claude', 'openai', 'gemini', 'openrouter', 'deepseek', 'xai', 'groq', 'kimi', 'glm',
    'dashscope', 'mistral', 'ollama', 'lmstudio', 'magnitude', 'selfhosted' (llama.cpp, vLLM, SGLang… en la red propia) u
    'other'."""
    from . import claude as CL
    if CL.is_claude(base):
        return "claude"
    h = _host(base)
    for name, hosts in _PROVIDERS:
        if any(h == x or h.endswith("." + x) for x in hosts):
            return name
    if is_local(base):
        u = urllib.parse.urlparse(base)
        try:
            port = u.port
        except ValueError:
            port = None
        if port == 10100 or u.path.startswith("/inference/"):         # su puerto o, si se cambió, su ruta propia
            return "magnitude"
        return "ollama" if port == 11434 else "lmstudio" if port == 1234 else "selfhosted"
    return "other"


# el nivel que se pide a un modelo que publica los suyos: el primero de la fila que admita
_NEAREST = {"low": ("none", "off", "minimal", "low", "medium", "high", "xhigh", "max", "adaptive", "default"),
            "medium": ("medium", "high", "low", "adaptive", "default", "xhigh", "minimal", "max"),
            "high": ("high", "xhigh", "max", "medium", "adaptive", "default", "low", "minimal"),
            "max": ("max", "xhigh", "high", "medium", "adaptive", "default", "low", "minimal")}


def nearest_effort(effort, offered):
    """El nivel de `offered` más parecido al elegido en Jayth ('' si el modelo no razona)."""
    offered = offered or []
    if effort == "medium" and "medium" not in offered and "low" in offered and nearest_effort("low", offered) != "low":
        return "low"                               # sin «medium», y con otro por debajo: así cada nivel hace algo distinto
    return next((e for e in _NEAREST.get(effort, _NEAREST["medium"]) if e in offered), "")


def levels_for(offered):
    """Los niveles de Jayth que tienen sentido con los que admite un modelo: los tres de siempre y «max» si aporta algo."""
    return ["low", "medium", "high"] + (["max"] if nearest_effort("max", offered) != nearest_effort("high", offered) else [])


_CLAUDE_V = re.compile(r"claude-(?:[a-z]+-)?(\d+)(?:[-.](\d{1,2}))?(?!\d)")


def offered_efforts(base, model=""):
    """Los niveles propios que admite ese modelo, si se saben (por su ficha, por un rechazo suyo o por su documentación);
    None si no."""
    r = _RULES.get((base, model)) or {}
    if r.get("efforts"):
        return r["efforts"]
    eff = card(base, model)["eff"]
    if eff is not None:
        return eff
    p, m = provider(base), (model or "").lower()
    if p == "claude":                              # (platform.claude.com, «Effort»; consultado el 23-12-2026)
        v = _CLAUDE_V.search(m)
        v = (int(v.group(1)), int(v.group(2) or 0)) if v else (0, 0)
        return ["low", "medium", "high"] + (["xhigh"] if v >= (4, 7) else []) + (["max"] if v >= (4, 6) or "mythos" in m else [])
    return None


def effort_levels(base, model=""):
    """Niveles de esfuerzo que se ofrecen con este servicio (core.effort_levels)."""
    p = provider(base)
    if p in ("claude", "openrouter", "magnitude", "selfhosted", "openai", "xai", "groq", "other"):
        off = offered_efforts(base, model)
        return levels_for(off) if off else ["low", "medium", "high"]
    return ["low", "medium", "high"]               # DeepSeek y Kimi: su máximo ya es «Alto»


def effort_params(base, effort, model=""):
    """Campos de la petición que llevan el esfuerzo elegido (low, medium, high, max) a este servicio, con su parámetro
    propio. «Bajo» apaga el razonamiento donde se puede; donde no, es su nivel más bajo."""
    p, m = provider(base), (model or "").lower()
    low = effort == "low"
    known = offered_efforts(base, model)
    if effort == "max" and "max" not in effort_levels(base, model):     # se eligió con otro modelo que sí lo tenía
        effort = "high"
    if p == "openrouter":                                              # lo traduce a cada modelo; llega en «reasoning»
        return {"reasoning": {"effort": (nearest_effort(effort, known) if known and not low else "") or effort}}
    if p in ("claude", "openai", "xai"):
        return {"reasoning_effort": (nearest_effort(effort, known) if known else "") or effort}
    if p == "gemini":                                                  # su configuración propia; y que muestre lo que piensa
        tc = {"include_thoughts": True}
        if "2.5" in m:
            tc["thinking_budget"] = {"low": 1024, "medium": 8192, "high": 24576}[effort]
        else:
            tc["thinking_level"] = effort
        return {"extra_body": {"google": {"thinking_config": tc}}}
    if p == "deepseek":
        if low:
            return {"thinking": {"type": "disabled"}}
        return {"thinking": {"type": "enabled"}, "reasoning_effort": "high" if effort == "medium" else "max"}
    if p == "kimi":
        if re.search(r"k3", m):                                        # K3: niveles low / high / max, razona siempre
            return {"reasoning_effort": {"low": "low", "medium": "high", "high": "max"}[effort]}
        return {"thinking": {"type": "disabled" if low else "enabled"}}
    if p == "glm":
        if low:
            return {"thinking": {"type": "disabled"}}
        return {"thinking": {"type": "enabled"}, "reasoning_effort": effort}
    if p == "dashscope":
        if low:
            return {"enable_thinking": False}
        return {"enable_thinking": True, "thinking_budget": DASHSCOPE_BUDGET} if effort == "medium" else {"enable_thinking": True}
    if p == "groq":
        e = (nearest_effort(effort, known) if known else "") or ("none" if (low and "qwen" in m) else effort)
        return {"reasoning_effort": e, "include_reasoning": True}
    if p == "ollama":
        return {"reasoning_effort": "none" if low else effort}
    if p == "magnitude":                                               # rechaza (400) dos controles a la vez y los niveles ajenos
        e = ("none" if low else effort) if known is None else nearest_effort(effort, known)
        return {"reasoning_effort": e} if e else {}
    if p == "selfhosted":                                              # llama.cpp, vLLM, SGLang: lo de la plantilla y lo común
        if known:                                                      # la plantilla dice sus niveles: uno de los suyos y nada más
            e = nearest_effort(effort, known)
            return {"reasoning_effort": e, "chat_template_kwargs": {"enable_thinking": not low, "reasoning_effort": e}}
        return {"reasoning_effort": "none" if low else effort, "chat_template_kwargs": {"enable_thinking": not low}}
    if p == "lmstudio":
        return {}                                                      # no tiene ajuste: se pide en las instrucciones
    return {"reasoning_effort": (nearest_effort(effort, known) if known else "") or effort}


def effort_dropped(base, model, params):
    """¿Ya rechazó este servicio todo lo que lleva el esfuerzo? (entonces se pide en las instrucciones)"""
    if not params:
        return provider(base) in ("lmstudio", "magnitude")
    r = _RULES.get((base, model))
    return bool(r) and all(k in r["drop"] for k in params)


EFFORT_HINT = {
    "low": "[Esfuerzo que pide el usuario: bajo. Responde y actúa de forma directa, sin extenderte razonando antes; prima la rapidez.]",
    "max": "[Esfuerzo que pide el usuario: máximo. Razona a fondo, valora alternativas y comprueba tu trabajo antes de darlo por terminado.]",
    "high": "[Esfuerzo que pide el usuario: alto. Razona a fondo antes de actuar y comprueba tu trabajo; prima la calidad sobre la rapidez.]",
}


def effort_hint(base, model, effort):
    """Indicación para las instrucciones del modelo cuando el servicio no deja elegir el esfuerzo ('' si no hace falta)."""
    if effort_dropped(base, model, effort_params(base, effort, model)):
        return EFFORT_HINT.get(effort, "")
    return ""


def prepare(base, payload):
    """Lo propio de cada servicio en los mensajes: DeepSeek y Kimi reciben de vuelta su razonamiento (lo exigen en los
    pasos con herramientas), y cualquier servicio recibe de vuelta los campos propios que adjuntó a sus respuestas y
    llamadas (la «thought_signature» de Gemini, los «reasoning_details» de OpenRouter…), solo si son suyos: a otro
    servicio, o al mismo con otro modelo, no se le envían (podría rechazarlos)."""
    model = payload.get("model")
    r = _RULES.get((base, model)) or {}
    echo = provider(base) in _ECHO_REASONING or r.get("echo")
    norm = lambda u: (u or "").strip().rstrip("/").lower()
    msgs, changed = [], False
    for m in payload.get("messages") or []:
        if m.get("role") == "assistant":
            if echo and m.get("_reasoning"):
                m, changed = dict(m, reasoning_content=m["_reasoning"]), True
            mine = m.get("_xbase") and norm(m["_xbase"]) == norm(base) and m.get("_xmodel") in (None, model)
            if mine and isinstance(m.get("_x"), dict):
                m, changed = dict(m, **{k: v for k, v in m["_x"].items() if k not in m}), True
            if m.get("tool_calls") and any("_x" in c for c in m["tool_calls"]):
                calls = []
                for c in m["tool_calls"]:
                    x = c.get("_x")
                    c = {k: v for k, v in c.items() if k != "_x"}
                    if mine and isinstance(x, dict):
                        c.update({k: v for k, v in x.items() if k not in c})
                    calls.append(c)
                m, changed = dict(m, tool_calls=calls), True
            if r.get("sig") and m.get("tool_calls") and any("extra_content" not in c for c in m["tool_calls"]):
                # el servicio exige una firma en cada llamada y estas no la tienen (son de antes, o de otro modelo): el
                # valor que Gemini documenta para historiales así («salta la comprobación»), solo donde falta
                skip = {"google": {"thought_signature": "skip_thought_signature_validator"}}
                m = dict(m, tool_calls=[c if "extra_content" in c else dict(c, extra_content=skip) for c in m["tool_calls"]])
                changed = True
        msgs.append(m)
    return dict(payload, messages=msgs) if changed else payload


def effort_support(base, model=""):
    """(clase, explicación) de lo que hace el esfuerzo con este servicio: 'levels' (niveles de verdad), 'toggle'
    (apaga o enciende el razonamiento y su profundidad), 'hint' (se le pide en las instrucciones) o 'unknown'."""
    from .i18n import tr
    p = provider(base)
    if effort_dropped(base, model, effort_params(base, "medium", model)):
        return "hint", tr("Este servicio no tiene ajuste de esfuerzo para este modelo: Jayth se lo pide en sus instrucciones "
                          "(es una indicación, no un límite).")
    if p == "claude":
        return "levels", tr("Claude lo recibe con su propio ajuste de esfuerzo: cuanto más alto, más piensa (y más tokens gasta).")
    if p == "openai":
        return "levels", tr("OpenAI lo recibe con su propio ajuste de esfuerzo. Por esta vía no muestra su razonamiento: las "
                            "cifras de cada paso dicen cuánto pensó.")
    if p == "gemini":
        return "levels", tr("Gemini lo recibe con su propia configuración de razonamiento, y Jayth le pide que lo muestre.")
    if p == "openrouter":
        return "levels", tr("OpenRouter lo traduce al ajuste propio de cada modelo; los que no razonan lo ignoran.")
    if p in ("deepseek", "kimi", "glm", "dashscope", "magnitude"):
        return "toggle", tr("En este servicio «Bajo» apaga el razonamiento (si el modelo lo permite) y «Medio» y «Alto» lo "
                            "encienden con más o menos profundidad.")
    return "unknown", tr("Se envía con el ajuste de esfuerzo habitual. Si el servicio no lo admite, Jayth deja de enviarlo y se "
                         "lo pide al modelo en sus instrucciones.")


def adapt(base, payload):
    """El payload tal como lo admite ese servicio, según lo que ya rechazó."""
    r = _RULES.get((base, payload.get("model")))
    if not r:
        return payload
    p = {k: v for k, v in payload.items() if k not in r["drop"]}
    if r.get("efforts") and p.get("reasoning_effort") and p["reasoning_effort"] not in r["efforts"]:
        now = {"none": "low", "off": "low", "minimal": "low", "xhigh": "max"}.get(p["reasoning_effort"], p["reasoning_effort"])
        p["reasoning_effort"] = nearest_effort(now, r["efforts"])
        if (p.get("chat_template_kwargs") or {}).get("reasoning_effort"):
            p["chat_template_kwargs"] = dict(p["chat_template_kwargs"], reasoning_effort=p["reasoning_effort"])
    if r["rename"] and "max_tokens" in p:
        p["max_completion_tokens"] = p.pop("max_tokens")
    if r["max_out"]:
        for k in _OUT:
            if k in p:
                p[k] = min(int(p[k]), r["max_out"])
    return p


def learn(base, payload, error):
    """De un rechazo del servicio (texto «HTTP 400: …») saca qué parámetro sobra, cómo se llama aquí el límite de salida o
    cuánta salida admite. Devuelve True si aprendió algo nuevo: vale la pena repetir la petición ya adaptada."""
    m = re.match(r"HTTP (\d+): (.*)", error or "", re.S)
    if not m or int(m.group(1)) not in (400, 422, 500):
        return False
    if int(m.group(1)) == 500 and not re.search(r"effort|enable_thinking|thinking settings", m.group(2)):
        return False                                                  # (llama.cpp da un 500 si la plantilla no admite el nivel)
    text, param = m.group(2), ""
    try:
        j = json.loads(text)
        e = j.get("error") if isinstance(j, dict) else None
        if isinstance(e, dict):
            text, param = str(e.get("message") or text), str(e.get("param") or "")
        elif isinstance(e, str):
            text = e
        elif isinstance(j, dict) and j.get("detail"):
            text = json.dumps(j["detail"], ensure_ascii=False)
    except ValueError:
        pass
    low = text.lower()
    r = _RULES.setdefault((base, payload.get("model")), {"drop": set(), "rename": False, "max_out": 0})
    if "reasoning_content" in low and not r.get("echo"):              # quiere que se le devuelva su razonamiento
        r["echo"] = True
        return True
    if "thought_signature" in low and not r.get("sig"):              # Gemini: llamadas de antes sin su firma (ver prepare)
        r["sig"] = True
        return True
    if "effort" in low and not r.get("efforts"):                      # dice qué niveles admite: se usa el más parecido
        said = re.split(r"support|must be|one of|valid|expected|allowed|admit", low, maxsplit=1)
        words = {w for w in re.findall(r"[a-z]+", said[1])} if len(said) > 1 else set()
        eff = [w for w in LEVELS + ("default",) if w in words]
        if eff and str(payload.get("reasoning_effort") or "") not in eff:
            r["efforts"] = eff                                        # (adapt cambia el de esta petición)
            return True
    if "max_tokens" in payload and "max_completion_tokens" in low:        # aquí el límite de salida se llama de otra forma
        r["rename"] = True
        return True
    key = next((k for k in _OUT if k in payload), None)
    if key and (param in _OUT or re.search(r"max_(completion_)?tokens|output tokens|completion tokens", low)):
        cur = int(payload[key])
        nums = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", text) if x.replace(",", "").isdigit()]
        ok = [n for n in nums if 256 <= n < cur]
        if ok:                                                            # pide más salida de la que admite el modelo
            r["max_out"] = max(ok)
            return True
    hit = [k for k in _OPTIONAL if k in payload and (param == k or re.search(r"(?<![a-z_])%s(?![a-z_])" % k, low))]
    if hit:
        if set(hit) & {"temperature", "top_p"}:                          # si no quiere uno, usa sus propios valores para los dos
            hit += ["temperature", "top_p"]
        r["drop"].update(hit)
        return True
    return False
