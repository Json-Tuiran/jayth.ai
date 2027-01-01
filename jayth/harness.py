# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Infraestructura del arnés del agente: contexto del proyecto, memoria, reparación de JSON, ajustes de muestreo por
familia de modelo, puntos de restauración (deshacer), procesos en segundo plano, lectura de documentos y cliente MCP."""
import os, re, json, time, uuid, shlex, shutil, zipfile, threading, subprocess, html, difflib
from . import paths, osys
from .i18n import tr

NO_WINDOW = osys.NO_WINDOW
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", ".idea", ".vscode", "target", ".mypy_cache"}

# ---------------------------------------------------------------- contexto del proyecto
CONTEXT_FILES = ("AGENTS.md", "JAYTH.md", "CLAUDE.md", ".github/copilot-instructions.md", ".cursorrules")


def _cut_lines(t, n):
    """Los primeros n caracteres, acabando en una línea entera si se puede."""
    if len(t) <= n:
        return t
    i = t.rfind("\n", n * 3 // 4, n)
    return t[:i if i > 0 else n]


def context_files(root, limit=6000):
    """Instrucciones que el proyecto deja para agentes (convenciones AGENTS.md / CLAUDE.md…). Lo que no cabe se dice, con
    dónde leer el resto: si no, el modelo daba por completas unas normas cortadas a la mitad."""
    out, used, seen = [], 0, set()
    for name in CONTEXT_FILES:
        p = os.path.join(root, name)
        if not os.path.isfile(p):
            continue
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                t = f.read().strip()
        except OSError:
            continue
        if not t or t in seen:                         # (hay proyectos con el mismo texto en dos archivos)
            continue
        seen.add(t)
        room = max(0, limit - used)
        if len(t) <= room:
            out.append("### %s\n%s" % (name, t))
            used += len(t)
            continue
        part = _cut_lines(t, room) if room >= 400 else ""
        used += len(part)
        out.append("### %s\n%s" % (name, (part + "\n" if part else "") + "[Jayth: %s. Antes de cambiar nada en este proyecto, léelo %s"
                   "con read_file.]" % (("aquí solo va el principio; el archivo sigue desde la línea %d" % (part.count("\n") + 2)) if part
                                        else "no cabe aquí", "desde ahí " if part else "")))
    return "\n\n".join(out)


def repo_map(root, max_entries=160, depth=3):
    """Árbol compacto de la carpeta (para que el modelo conozca la estructura sin gastar pasos). Se reparte por niveles:
    primero todo lo de la raíz y luego lo de cada carpeta a partes iguales. Antes una carpeta grande (assets, datos…)
    gastaba el cupo entero y las que iban detrás, incluidos los archivos de la raíz, no aparecían."""
    kids, more, left = {}, {}, max_entries

    def scan(d):
        try:
            ents = [e for e in os.scandir(d) if e.name not in SKIP_DIRS and (not e.name.startswith(".") or e.name == ".github")]
        except OSError:
            return []
        out = []
        for e in ents:
            try:
                out.append((e.name, e.path, e.is_dir()))
            except OSError:
                pass
        return sorted(out, key=lambda x: (not x[2], x[0].lower()))
    level = [root]
    for lvl in range(depth):
        found = [(d, scan(d)) for d in level[:400]]
        need = {d: min(len(e), 60 if d == root else 25) for d, e in found if e}      # una carpeta enorme no se lleva lo de más abajo
        quota = {d: 0 for d in need}
        while left > 0 and need:                       # una ronda tras otra: a cada carpeta, lo mismo mientras quede
            share = max(1, left // len(need))
            for d in list(need):
                n = min(share, need[d], left)
                quota[d] += n
                left -= n
                need[d] -= n
                if not need[d]:
                    del need[d]
                if left <= 0:
                    break
        level = []
        for d, ents in found:
            n = quota.get(d, 0)
            files = [e for e in ents if not e[2]]
            if n < len(ents) and files:                # si no cabe todo, que se vean carpetas y archivos
                keep = max(1, n // 2) if len(files) >= n // 2 else len(files)
                ents_in = [e for e in ents if e[2]][:n - keep]
                shown = ents_in + files[:n - len(ents_in)] if n else []
            else:
                shown = ents[:n]
            kids[d], more[d] = shown, len(ents) - len(shown)
            level += [e[1] for e in shown if e[2]]
        if left <= 0:
            for d in level:
                kids.setdefault(d, [])
            break
    lines = []

    def draw(d, lvl):
        for name, path, isdir in kids.get(d) or []:
            lines.append("  " * lvl + name + ("/" if isdir else ""))
            if isdir:
                draw(path, lvl + 1)
        if more.get(d) and (kids.get(d) or lvl == 0):
            lines.append("  " * lvl + "… (%d más)" % more[d])
    draw(root, 0)
    if left <= 0:
        lines.append("… (hay más archivos; usa list_dir o search_files)")
    return "\n".join(lines)


# ---------------------------------------------------------------- memoria persistente
MEMORY = os.path.join(paths.DATA, "memory.md")


def memory_text(limit=4000):
    """Lo último que se guardó, en líneas enteras."""
    try:
        with open(MEMORY, encoding="utf-8") as f:
            t = f.read().strip()
    except OSError:
        return ""
    if len(t) <= limit:
        return t
    t = t[-limit:]
    return t[t.find("\n") + 1:]


def remember(fact):
    os.makedirs(os.path.dirname(MEMORY), exist_ok=True)
    with open(MEMORY, "a", encoding="utf-8") as f:
        f.write("- %s (%s)\n" % (fact.strip().replace("\n", " "), time.strftime("%Y-%m-%d")))


def memory_items():
    """Recuerdos guardados, uno por línea: [(texto, fecha)]."""
    out = []
    for line in memory_text(200000).splitlines():
        t = line.strip().lstrip("-*• ").strip()
        if not t:
            continue
        m = re.match(r"^(.*?)\s*\((\d{4}-\d{2}-\d{2})\)$", t)
        out.append((m.group(1), m.group(2)) if m else (t, ""))
    return out


def memory_save(items):
    os.makedirs(os.path.dirname(MEMORY), exist_ok=True)
    with open(MEMORY, "w", encoding="utf-8") as f:
        for text, date in items:
            if text.strip():
                f.write("- %s%s\n" % (text.strip().replace("\n", " "), " (%s)" % date if date else ""))


def forget(query):
    """Borra los recuerdos que contengan el texto dado. Devuelve los borrados."""
    q = query.strip().lower()
    items = memory_items()
    gone = [t for t, _ in items if q and q in t.lower()]
    if gone:
        memory_save([(t, d) for t, d in items if not (q in t.lower())])
    return gone


# ---------------------------------------------------------------- JSON tolerante (modelos locales a veces se equivocan)
def repair_json(raw):
    """Intenta convertir argumentos casi-JSON en un dict: bloques ```json```, comas finales, saltos de linea sin escapar,
    comillas simples y llaves sin cerrar. Si acaba a mitad de un texto no se cierra por él: lo que falta se perdería sin
    que nadie lo supiera (medio archivo guardado como si estuviera entero)."""
    if isinstance(raw, dict):
        return raw
    s = str(raw or "").strip() or "{}"
    try:
        v = json.loads(s)
        if isinstance(v, dict):
            return v
    except ValueError:
        pass
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    s = re.sub(r",\s*([}\]])", r"\1", s)                       # comas finales
    out, in_str, esc, q, opened = [], False, False, None, []    # escapar saltos de linea dentro de cadenas
    for ch in s:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == q:
                in_str = False
            elif ch == "\n":
                out.append("\\n")
                continue
            elif ch == "\t":
                out.append("\\t")
                continue
        elif ch in "\"'":
            in_str, q = True, ch
        elif ch in "{[":
            opened.append("}" if ch == "{" else "]")
        elif ch in "}]" and opened:
            opened.pop()
        out.append(ch)
    s = "".join(out)
    if in_str and q == '"':
        raise ValueError("llegaron cortados, a mitad de un texto")
    for cand in (s, s + "".join(reversed(opened)), s + "}"):    # solo faltan llaves
        try:
            v = json.loads(cand)
            if isinstance(v, dict):
                return v
        except ValueError:
            pass
    try:                                                       # comillas simples estilo Python
        import ast
        v = ast.literal_eval(s)
        if isinstance(v, dict):
            return v
    except Exception:
        pass
    raise ValueError("no es un objeto JSON válido")


# ---------------------------------------------------------------- muestreo recomendado por familia de modelo
PRESETS = [   # (patron, sin pensar, pensando) — valores publicados por cada laboratorio
    (r"qwen", dict(temperature=0.7, top_p=0.8, top_k=20, min_p=0.0), dict(temperature=0.6, top_p=0.95, top_k=20, min_p=0.0)),
    (r"deepseek", dict(temperature=0.6, top_p=0.95, top_k=40, min_p=0.0), dict(temperature=0.6, top_p=0.95, top_k=40, min_p=0.0)),
    # gemma: lo de Google (1.0, 0.95, 64) más min-p 0.05, por lo mismo que gpt-oss: al rellenar los datos de una acción, un
    # token improbable en vez del cierre de comillas basta para que se pierda y repita cierres sin fin (horas, en CPU)
    (r"gemma", dict(temperature=1.0, top_p=0.95, top_k=64, min_p=0.05), dict(temperature=1.0, top_p=0.95, top_k=64, min_p=0.05)),
    (r"llama", dict(temperature=0.6, top_p=0.9, top_k=40, min_p=0.0), dict(temperature=0.6, top_p=0.9, top_k=40, min_p=0.0)),
    (r"mistral|devstral|magistral|ministral", dict(temperature=0.15, top_p=0.95, top_k=40, min_p=0.0), dict(temperature=0.7, top_p=0.95, top_k=40, min_p=0.0)),
    # gpt-oss: lo de OpenAI (1.0, 1.0, sin top-k) más min-p 0.05 (lo de llama.cpp por defecto). Sin ningún recorte, al
    # rehacer un token que no encaja con el JSON de una llamada elegía entre todos los permitidos y se desbocaba («?……»)
    (r"gpt.?oss", dict(temperature=1.0, top_p=1.0, top_k=0, min_p=0.05), dict(temperature=1.0, top_p=1.0, top_k=0, min_p=0.05)),
    (r"phi", dict(temperature=0.7, top_p=0.95, top_k=40, min_p=0.0), dict(temperature=0.8, top_p=0.95, top_k=50, min_p=0.0)),
    (r"glm", dict(temperature=0.7, top_p=0.95, top_k=40, min_p=0.0), dict(temperature=0.6, top_p=0.95, top_k=40, min_p=0.0)),
]


def sampling_for(title, thinking):
    t = (title or "").lower()
    for pat, normal, think in PRESETS:
        if re.search(pat, t):
            return dict(think if thinking else normal)
    return None


# ---------------------------------------------------------------- bucles: el modelo escribe y escribe lo mismo
_CLOSERS = " \n\r\t\\{}[]()<>\"'`,;"
_WORD = re.compile(r"[^\W_]")


def loop_start(t):
    """Dónde empieza lo que se repite sin fin al final de un texto; None si el texto avanza. Solo da por bucle lo que ningún
    texto normal tiene: decenas de cierres sin su apertura, una página de espacios o de signos sin una sola letra, o lo
    mismo al pie de la letra durante miles de caracteres (sesenta filas iguales, cuatro páginas iguales)."""
    core = len(t.rstrip(_CLOSERS))
    end = t[core:]
    if sum(end.count(c) for c in "}])") - sum(end.count(c) for c in "{[(") >= 60:
        return core
    blank = len(t.rstrip())
    if len(t) - blank >= 1200:
        return blank
    if len(t) < 3000:
        return None
    m = _WORD.search(t[:-3001:-1])                       # (al revés: la última letra)
    if m is None:
        m = _WORD.search(t[::-1])
        return len(t) - m.start() if m else 0
    w, long = t[-8000:], False
    if "\n" in w[-400:] and not _WORD.search(re.sub(r"\d", "", w[-400:])):      # filas de solo cifras: puede ser una tabla de ceros escrita a mano, que se acaba
        w, long = t[-16000:], True
    i = w.rfind(w[-200:], 0, len(w) - 1)
    p = len(w) - 200 - i if i >= 0 else 0
    if not 0 < p <= 2000:
        return None
    need = max(3000, min(8000, 60 * p)) if not long else 14000
    if len(w) < need or w[-need:-p] != w[p - need:]:
        return None
    k = len(t) - p
    while k and t[k - 1] == t[k - 1 + p]:
        k -= 1
    return k + p                                        # una vez se queda


_TASK = re.compile(r'"content"\s*:\s*"((?:[^"\\]|\\.)*)"(?:\s*,\s*"status"\s*:\s*"(\w*)")?')


def _alike(a, b):
    """La misma tarea con alguna letra cambiada («Inventaio.xlsx»). «Capítulo 1» y «Capítulo 2» son dos."""
    return re.findall(r"\d+", a) == re.findall(r"\d+", b) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.93


def _plain(s):
    return " ".join(re.findall(r"[^\W_]+[+#]*", str(s or "").lower()))         # («en C», «en C++» y «en C#» son tres)


def plan_loop(t):
    """¿La lista de tareas que está escribiendo repite la misma una y otra vez? (Cambiando una letra de vez en cuando: loop_start no lo ve.)"""
    got = _TASK.findall(t)[-5:]                              # (con su estado: otros datos también se llaman content)
    last = [_plain(c) for c, _ in got]
    top = max(set(last), key=last.count) if len(got) == 5 and all(s for _, s in got[:-1]) else ""
    return bool(top) and last.count(top) >= 3 and all(x == top or _alike(x, top) for x in last)


def tidy_plan(items):
    """La lista de tareas sin las repetidas: cada una, una vez, y en curso si alguna de las iguales lo estaba."""
    out, seen = [], {}
    keys = [_plain(i.get("content")) for i in items]
    many = {k for k in keys if k and keys.count(k) > 2}          # (dos veces «ejecutar las pruebas» puede ser a propósito)
    for i, k in zip(items, keys):
        k = next((m for m in many if k != m and _alike(k, m)), k)
        if k in many and k in seen:
            if str(i.get("status")) == "in_progress" and seen[k].get("status") != "completed":
                seen[k]["status"] = "in_progress"
            continue
        out.append(dict(i, content=next((x["content"] for x, y in zip(items, keys) if y == k), i.get("content"))) if k in many else i)      # (la bien escrita)
        seen[k] = out[-1]
    return out


def tidy_plan_args(args):
    """Los datos de update_plan ya limpios, o None si no hay nada que limpiar. Vale también si se cortó a mitad."""
    try:
        items, whole = (json.loads(args) or {}).get("items") or [], True
    except (ValueError, AttributeError):
        items, whole = [{"content": c.replace('\\"', '"').replace("\\n", " "), "status": s or "pending"} for c, s in _TASK.findall(args)], False
    if not isinstance(items, list) or not items or not all(isinstance(i, dict) and i.get("content") for i in items):
        return None                                         # (le falta algo: que lo diga la propia herramienta)
    good = tidy_plan(items)
    return None if whole and len(good) == len(items) else json.dumps({"items": good}, ensure_ascii=False)


class LoopGuard:
    """Mira lo que va llegando del modelo (texto, razonamiento y datos de cada acción, cada cosa por su lado) y avisa cuando
    entra en bucle. Sin esto, una acción con unas comillas mal cerradas siguió escribiendo «}» hasta agotar el límite de
    salida: casi cuatro horas en un equipo sin gráfica."""
    EVERY = 160                 # caracteres nuevos entre miradas

    def __init__(self):
        self._t, self._n = {}, {}

    def feed(self, key, text, escaped=False, plan=False):
        t = self._t[key] = (self._t.get(key, "") + text)[-8200:]
        self._n[key] = self._n.get(key, 0) + len(text)
        if self._n[key] < self.EVERY:
            return False
        self._n[key] = 0
        if escaped:                                      # los datos de una acción vienen en JSON: un salto de línea es «\\n»
            t = t.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"')
        return loop_start(t) is not None or plan and plan_loop(t)


# ---------------------------------------------------------------- puntos de restauracion (deshacer cambios del agente)
CK_DIR = os.path.join(paths.DATA, "checkpoints")
ASIDE = "_quitados"           # dentro de la carpeta de la conversación: lo que se quitó al deshacer, por si hacía falta


def _copy_limit():
    """Hasta qué tamaño se copia un archivo antes de cambiarlo: según el disco libre, no una cifra fija para todos."""
    try:
        os.makedirs(CK_DIR, exist_ok=True)
        return max(50_000_000, min(2_000_000_000, shutil.disk_usage(CK_DIR).free // 20))
    except OSError:
        return 50_000_000


def _ck_meta(sid, cid):
    try:
        with open(os.path.join(CK_DIR, sid, cid, "meta.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _ck_write(d, meta):
    tmp = os.path.join(d, "meta.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f)
    os.replace(tmp, os.path.join(d, "meta.json"))


def snapshot(sid, cid, files, move=False):
    """Guarda el estado previo de los archivos que una accion va a cambiar. move: la acción mueve files[0] a files[1]
    (deshacerla es llevarlo de vuelta, no borrar el destino). Devuelve True si con esto la acción se podrá deshacer: de una
    carpeta o de un archivo enorme no hay copia, y entonces no se ofrece un «Deshacer» que no haría nada."""
    d = os.path.join(CK_DIR, sid, cid)
    os.makedirs(d, exist_ok=True)
    meta, limit, whole = [], _copy_limit(), bool(files)
    for i, p in enumerate(files):
        p = os.path.normpath(p)
        entry = {"path": p, "existed": os.path.lexists(p), "dir": os.path.isdir(p)}
        if entry["existed"]:
            try:
                if not entry["dir"] and os.path.getsize(p) <= (50_000_000 if move else limit):
                    shutil.copy2(p, os.path.join(d, "%d.bak" % i))
                    entry["copy"] = "%d.bak" % i
            except OSError:                    # en uso, sin permiso o sin sitio: las demás copias siguen valiendo
                pass
        if entry["existed"] and not entry.get("copy") and not move:
            whole = False
        meta.append(entry)
    _ck_write(d, dict({"files": meta, "ts": time.time()}, **({"move": True} if move and len(meta) == 2 else {})))
    return whole


def _move_of(meta):
    """(entrada de origen, entrada de destino) si la acción movió algo, o None. Las copias de versiones anteriores no lo
    apuntaban, pero solo un movimiento deja dos archivos con el primero existente y el segundo no."""
    f = meta.get("files") or []
    if len(f) == 2 and (meta.get("move") or (f[0].get("existed") and not f[1].get("existed"))):
        return f[0], f[1]
    return None


def _aside_path(sid, cid, p):
    d = os.path.join(CK_DIR, sid, ASIDE, "%s_%s" % (time.strftime("%Y%m%d_%H%M%S"), re.sub(r"[^\w-]", "_", str(cid))[:40]))
    os.makedirs(d, exist_ok=True)
    out, n = os.path.join(d, os.path.basename(p) or "archivo"), 1
    while os.path.lexists(out):
        n += 1
        out = os.path.join(d, "%d_%s" % (n, os.path.basename(p)))
    return out


def _tree_size(p, limit):
    """Bytes de un archivo o carpeta; deja de contar al pasar de limit."""
    if not os.path.isdir(p):
        return os.path.getsize(p)
    n = 0
    for r, _d, fs in os.walk(p):
        for f in fs:
            try:
                n += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
        if n > limit:
            break
    return n


def _take_away(sid, cid, p):
    """Quita algo que creó el agente sin que se pierda (el usuario pudo cambiarlo después): queda guardado con las copias de
    la conversación o, si es enorme, en la papelera. True si ya no está en su sitio; si no se pudo guardar, no se toca."""
    limit = _copy_limit()
    try:
        if os.path.islink(p):
            os.remove(p)
            return True
        if _tree_size(p, limit) <= limit:
            shutil.move(p, _aside_path(sid, cid, p))
            return True
    except OSError:
        if not os.path.lexists(p):
            return True
    return osys.trash(p)


def _restore(sid, cid, meta, only=None):
    """Aplica una copia. only: solo esas rutas (normalizadas). Devuelve (rutas restauradas, entradas que no se pudieron)."""
    d = os.path.join(CK_DIR, sid, cid)
    key = lambda e: os.path.normcase(os.path.normpath(e["path"]))
    done, left = [], []
    mv = _move_of(meta)
    if mv:
        src, dst = mv[0]["path"], mv[1]["path"]
        if only is not None and not {key(mv[0]), key(mv[1])} & only:
            return [], list(meta["files"])
        if os.path.lexists(dst) and not os.path.lexists(src):
            try:
                os.makedirs(os.path.dirname(src), exist_ok=True)
                shutil.move(dst, src)
                return [src, dst], []
            except OSError:
                return [], list(meta["files"])
        if mv[0].get("copy") and not os.path.lexists(src):       # copia antigua de un archivo movido que ya no está en el destino
            meta = dict(meta, files=[mv[0]])
        else:
            return [], list(meta["files"])
    for e in meta["files"]:
        p = e["path"]
        if only is not None and key(e) not in only:
            left.append(e)
            continue
        try:
            if e.get("copy"):
                bak = os.path.join(d, e["copy"])
                os.makedirs(os.path.dirname(p), exist_ok=True)
                if os.path.isfile(p) and not _same_file(p, bak):
                    try:                                         # lo que hay ahora puede llevar cambios del usuario
                        shutil.copy2(p, _aside_path(sid, cid, p))
                    except OSError:
                        pass
                shutil.copy2(bak, p)
                done.append(p)
            elif not e["existed"] and os.path.lexists(p):        # lo creó el agente: se quita (queda guardado)
                if _take_away(sid, cid, p):
                    done.append(p)
                else:
                    left.append(e)
        except OSError:
            left.append(e)
    return done, left


def _same_file(a, b):
    try:
        import filecmp
        return filecmp.cmp(a, b, shallow=False)
    except OSError:
        return False


def undo(sid, cid):
    """Restaura los archivos al estado anterior a la accion. Devuelve la lista de rutas restauradas. Nunca borra nada de lo
    que no quede copia: lo movido vuelve a su sitio y lo que creó el agente se aparta (ver _take_away)."""
    meta = _ck_meta(sid, cid)
    if meta is None:
        return []
    done, left = _restore(sid, cid, meta)
    d = os.path.join(CK_DIR, sid, cid)
    if left and any(e.get("copy") for e in left):                # algún archivo estaba en uso: su copia se queda para reintentarlo
        _ck_write(d, dict(meta, files=left))
    else:
        shutil.rmtree(d, ignore_errors=True)
    return done


def undo_file(sid, cids, path):
    """Devuelve un solo archivo a su estado de antes de la primera de esas acciones (en orden); las demás dejan de poder
    deshacerlo. Devuelve (ruta restaurada o None, ids de las acciones que ya no tienen nada que deshacer)."""
    norm = lambda p: os.path.normcase(os.path.normpath(p))
    keys, metas = {norm(path)}, [(c, _ck_meta(sid, c)) for c in cids]
    metas = [(c, m) for c, m in metas if m]
    for _ in metas:                                # si el archivo se movió, cuentan sus dos nombres (y los de antes)
        for _c, m in metas:
            mv = _move_of(m)
            if mv and {norm(mv[0]["path"]), norm(mv[1]["path"])} & keys:
                keys |= {norm(mv[0]["path"]), norm(mv[1]["path"])}
    mine = [(c, m) for c, m in metas if any(norm(e["path"]) in keys for e in m["files"])]
    if not mine:
        return None, []
    first, emptied = None, []
    if len(keys) > 1:                              # con movimientos: se desanda paso a paso, del último al primero
        todo = list(reversed(mine))
    else:                                          # sin ellos basta el estado más antiguo: el de antes de la respuesta
        todo = mine[:1]
    for c, m in todo:
        done, _left = _restore(sid, c, m, keys)
        first = (done[0] if done else first)
    if first is None:                              # ya estaba como antes (el agente lo creó y el usuario lo borró)
        e = next(e for e in mine[0][1]["files"] if norm(e["path"]) in keys)
        first = e["path"] if not e.get("existed") and not os.path.lexists(e["path"]) else None
        if first is None:
            return None, []
    for c, m in mine:
        rest = [] if _move_of(m) else [e for e in m["files"] if norm(e["path"]) not in keys]
        d = os.path.join(CK_DIR, sid, c)
        if rest:
            _ck_write(d, dict(m, files=rest))
        else:
            shutil.rmtree(d, ignore_errors=True)
            emptied.append(c)
    return first, emptied


def snapshot_files(sid, cid):
    """Archivos que guarda la copia de una acción ({path, existed, copy…}); [] si ya no hay copia."""
    return (_ck_meta(sid, cid) or {}).get("files") or []


def has_snapshot(sid, cid):
    return os.path.isfile(os.path.join(CK_DIR, sid, cid, "meta.json"))


def drop_snapshots(sid):
    """Las copias de una conversación que se borra se van con ella."""
    if sid and re.fullmatch(r"[\w-]+", str(sid)):
        shutil.rmtree(os.path.join(CK_DIR, str(sid)), ignore_errors=True)


def prune_snapshots(alive, days=60, keep_bytes=None):
    """Limpieza de las copias para deshacer (antes no se borraban nunca y llenaban el disco): fuera las de conversaciones
    que ya no existen, las de hace más de `days` días y, si entre todas pasan de keep_bytes, las más antiguas."""
    now, items = time.time(), []
    if keep_bytes is None:
        try:
            keep_bytes = max(2_000_000_000, shutil.disk_usage(CK_DIR).total // 50)
        except OSError:
            return 0
    gone = 0
    try:
        sids = [e for e in os.scandir(CK_DIR) if e.is_dir()]
    except OSError:
        return 0
    for s in sids:
        try:
            if s.name not in alive and now - s.stat().st_mtime > 2 * 86400:      # (dos días: pudo crearla otra copia de Jayth)
                shutil.rmtree(s.path, ignore_errors=True)
                gone += 1
                continue
            groups = [e for e in os.scandir(s.path) if e.is_dir()]
            groups = [e for g in groups for e in (os.scandir(g.path) if g.name == ASIDE else [g]) if e.is_dir()]
            for e in groups:
                items.append((e.stat().st_mtime, _tree_size(e.path, 1 << 62), e.path))
        except OSError:
            continue
    total = 0
    for t, size, p in sorted(items, reverse=True):               # de la más nueva a la más antigua
        total += size
        if now - t > days * 86400 or total > keep_bytes:
            shutil.rmtree(p, ignore_errors=True)
            gone += 1
    return gone


# ---------------------------------------------------------------- procesos en segundo plano (servidores de desarrollo, etc.)
BG = {}


def bg_start(command, cwd):
    from .tools import cmd_env
    pid = "bg_" + uuid.uuid4().hex[:6]
    if osys.WIN:               # «ignorar Ctrl+C» se hereda de quien lanzó Jayth: sin esto el proceso no podría cerrarse con orden
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
        except Exception:
            pass
    # sin el envoltorio de run_command (osys._ps_wrapped): con él, Ctrl+C cerraba la tubería de PowerShell antes de que el
    # programa terminara con orden (un servidor no hacía su limpieza al pedírselo con stop_command)
    p = subprocess.Popen(osys.shell_argv(command), cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env=cmd_env(), **osys.popen_kwargs())
    rec = {"proc": p, "cmd": command, "lines": [], "started": time.time()}

    def reader():
        from .tools import decode_output
        for b in iter(p.stdout.readline, b""):
            line = decode_output(b).rstrip()
            if line.startswith(osys.EXIT_MARK):       # la marca interna de un error de sintaxis (osys._ps_wrapped)
                continue
            rec["lines"].append(line)
            del rec["lines"][:-2000]
        p.stdout.close()
    threading.Thread(target=reader, daemon=True).start()
    BG[pid] = rec
    return pid


def bg_output(pid, last=80):
    r = BG.get(pid)
    if not r:
        return None
    code = r["proc"].poll()
    state = "en ejecución" if code is None else ("detenido" if r.get("stopped") else "terminado (código %s)" % code)
    return "[%s · %s · %ds]\n%s" % (pid, state, time.time() - r["started"], "\n".join(r["lines"][-last:]) or "(sin salida todavía)")


def bg_stop(pid, gentle=True, wait=5.0):
    """Detiene un proceso en segundo plano. Primero se lo pide con orden (Ctrl+C: un servidor cierra sus archivos y
    conexiones) y espera unos segundos; si no termina, lo cierra a la fuerza con los procesos que abrió. Devuelve False
    si no existe, o cómo acabó: "ended" (ya había terminado), "clean" (cerró él) o "forced"."""
    r = BG.get(pid)
    if not r:
        return False
    p = r["proc"]
    if p.poll() is not None:
        return "ended"
    r["stopped"] = True
    how = "forced"
    if gentle and osys.interrupt_tree(p.pid):
        try:
            p.wait(timeout=wait)
            how = "clean"
        except Exception:
            pass
    osys.kill_tree(p.pid)          # también tras un cierre limpio: por si quedó algún proceso hijo
    try:                           # que al consultarlo justo después ya conste como detenido (antes seguía «en ejecución»)
        p.wait(timeout=4)
    except Exception:
        pass
    r["how"] = how
    return how


def bg_stop_all():
    for pid in list(BG):
        bg_stop(pid, gentle=False)         # al cerrar Jayth no se espera a nadie


# ---------------------------------------------------------------- documentos (Word, Excel, PowerPoint, PDF…)
def read_document(path, limit=60000, start=0):
    """Texto de un documento, desde `start` y hasta `limit` caracteres; si queda más, lo dice al final. Ver lectura.py."""
    from . import lectura
    return lectura.read_document(path, limit, start)


# ---------------------------------------------------------------- conectores MCP (Model Context Protocol, transporte stdio)
MCP_PROTOCOL = "2025-06-18"


class MCPError(RuntimeError):
    pass


class MCPAuthNeeded(MCPError):
    """El conector pide iniciar sesión con la cuenta del usuario (OAuth)."""

    def __init__(self, msg, www_auth=""):
        super().__init__(msg)
        self.www_auth = www_auth


class MCPServer:
    """Cliente de MCP por stdio: arranca el programa del conector, lista sus herramientas y las llama (JSON-RPC por lineas).
    Si el conector se cae, se vuelve a arrancar una vez al llamarlo; sus mensajes de error (stderr) se guardan para
    explicar por que fallo."""

    def __init__(self, name, command, args=(), env=None):
        self.name, self.command, self.args, self.env = name, command, list(args or []), dict(env or {})
        self.proc, self.tools, self.error = None, [], ""
        self._id, self._waiting, self._lock = 0, {}, threading.Lock()
        self._stderr = []

    def key(self):
        return ("stdio", self.command, tuple(self.args), tuple(sorted(self.env.items())))

    def account(self):
        return False                                # programa de este equipo: no actúa con una cuenta en internet

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, timeout=40):
        env = dict(os.environ, **self.env)
        cmd = [self.command] + self.args
        if osys.WIN and not os.path.splitext(self.command)[1]:
            cmd = ["cmd", "/c"] + cmd               # npx, uvx… son .cmd en Windows
        elif not osys.WIN and not shutil.which(self.command) and not os.path.isabs(self.command):
            cmd = osys.shell_argv(" ".join(shlex.quote(c) for c in cmd))   # npx/uvx instalados con nvm/brew: PATH de la shell de login
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, **osys.popen_kwargs())
        except OSError as e:
            raise MCPError(tr("No se pudo ejecutar «%s»: %s. ¿Está instalado?") % (self.command, e.strerror or e))
        self._stderr = []
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._err_reader, daemon=True).start()
        self.request("initialize", {"protocolVersion": MCP_PROTOCOL, "capabilities": {}, "clientInfo": {"name": "Jayth", "version": "0.3"}}, timeout)
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.tools = list_all_tools(self)
        return self.tools

    def _send(self, obj):
        try:
            self.proc.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except (OSError, ValueError):
            raise MCPError(self._died())

    def _died(self):
        tail = " | ".join(l for l in self._stderr[-4:] if l)[:400]
        return tr("El conector %s se cerró%s%s") % (self.name, (tr(" (código %s)") % self.proc.returncode) if self.proc and self.proc.poll() is not None else "",
                                                 (": " + tail) if tail else ".")

    def _reader(self):
        proc = self.proc
        for line in iter(proc.stdout.readline, b""):
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            w = self._waiting.get(msg.get("id"))
            if w is not None:
                w["msg"] = msg
                w["ev"].set()
        for w in list(self._waiting.values()):     # el proceso termino: despierta a quien esperaba
            w["ev"].set()

    def _err_reader(self):
        proc = self.proc
        for line in iter(proc.stderr.readline, b""):
            self._stderr.append(line.decode("utf-8", "replace").strip())
            del self._stderr[:-30]

    def request(self, method, params, timeout=120, stop=None):
        with self._lock:
            self._id += 1
            rid = self._id
        w = {"ev": threading.Event(), "msg": None}
        self._waiting[rid] = w
        try:
            self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
            end = time.time() + timeout
            while not w["ev"].wait(0.25):
                if not self.alive():
                    raise MCPError(self._died())
                if stop is not None and stop.is_set():       # «Parar»: se le dice al conector y no se espera más
                    self._send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": rid, "reason": "stop"}})
                    raise MCPError("Cancelado por el usuario.")
                if time.time() > end:
                    raise MCPError(tr("El conector %s no respondió a %s en %d s.") % (self.name, method, timeout))
        finally:
            self._waiting.pop(rid, None)
        if w["msg"] is None:
            raise MCPError(self._died())
        if "error" in w["msg"]:
            raise MCPError(w["msg"]["error"].get("message", "error"))
        return w["msg"].get("result", {})

    def call(self, tool, arguments, stop=None):
        if not self.alive():                       # se cayo: un reintento arrancandolo de nuevo
            self.stop()
            self.start()
        return tool_result(self.request("tools/call", {"name": tool, "arguments": arguments}, timeout=300, stop=stop))

    def stop(self):
        if self.proc and self.proc.poll() is None:
            osys.kill_tree(self.proc.pid)


class MCPHttpServer:
    """Cliente de MCP remoto por HTTP («streamable HTTP»): POST con JSON-RPC; la respuesta llega como JSON o como
    flujo SSE. Admite cabeceras propias (p. ej. Authorization: Bearer …) y la sesion Mcp-Session-Id."""

    def __init__(self, name, url, headers=None, auth=None):
        self.name, self.url, self.headers, self.auth = name, url, dict(headers or {}), auth
        self.tools, self.error, self.session = [], "", None
        self._id, self._lock = 0, threading.Lock()

    def key(self):
        return ("http", self.url, tuple(sorted(self.headers.items())), self.auth)

    def alive(self):
        return True

    def account(self):
        """¿Actúa con la cuenta del usuario en ese servicio (sesión iniciada o clave propia)?"""
        return self.auth == "oauth" or any(k.lower() == "authorization" for k in self.headers)

    def _post(self, obj, timeout, retried=False):
        import urllib.request, urllib.error
        from . import oauth
        h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": MCP_PROTOCOL}
        h.update(self.headers)
        if self.auth == "oauth":
            tok = oauth.token(self.url, force_refresh=retried)
            if not tok:
                raise MCPAuthNeeded(tr("Hay que iniciar sesión en %s con tu cuenta (Ajustes › Herramientas › Conectores).") % self.name)
            h["Authorization"] = "Bearer " + tok
        if self.session:
            h["Mcp-Session-Id"] = self.session
        req = urllib.request.Request(self.url, data=json.dumps(obj).encode("utf-8"), headers=h, method="POST")
        try:
            r = urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            body = e.read(500).decode("utf-8", "replace")
            if e.code == 401 and self.auth == "oauth" and not retried:      # caducó: se renueva y se reintenta una vez
                return self._post(obj, timeout, True)
            if e.code == 401 and (self.auth == "oauth" or not self.account()):
                raise MCPAuthNeeded(tr("%s pide iniciar sesión con tu cuenta.") % self.name, e.headers.get("WWW-Authenticate") or "")
            if e.code in (401, 403):
                raise MCPError(tr("El conector %s rechazó la conexión (HTTP %d): revisa la clave o el token en sus cabeceras.") % (self.name, e.code))
            raise MCPError(tr("El conector %s respondió HTTP %d: %s") % (self.name, e.code, body[:200]))
        except Exception as e:
            raise MCPError(tr("No se pudo conectar con %s (%s): %s") % (self.name, self.url, getattr(e, "reason", e)))
        self.session = r.headers.get("Mcp-Session-Id") or self.session
        if obj.get("id") is None:
            return None
        ctype = r.headers.get("Content-Type", "")
        if "text/event-stream" in ctype:           # flujo SSE: se lee hasta el mensaje con nuestro id
            for line in r:
                line = line.decode("utf-8", "replace").strip()
                if line.startswith("data:"):
                    try:
                        msg = json.loads(line[5:].strip())
                    except ValueError:
                        continue
                    if msg.get("id") == obj["id"]:
                        return msg
            raise MCPError(tr("El conector %s cerró la respuesta sin contestar.") % self.name)
        raw = r.read()
        return json.loads(raw.decode("utf-8")) if raw.strip() else {}

    def request(self, method, params, timeout=120):
        with self._lock:
            self._id += 1
            rid = self._id
        msg = self._post({"jsonrpc": "2.0", "id": rid, "method": method, "params": params}, timeout)
        if "error" in (msg or {}):
            raise MCPError(msg["error"].get("message", "error"))
        return (msg or {}).get("result", {})

    def start(self, timeout=40):
        self.session = None
        self.request("initialize", {"protocolVersion": MCP_PROTOCOL, "capabilities": {}, "clientInfo": {"name": "Jayth", "version": "0.3"}}, timeout)
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, timeout)
        self.tools = list_all_tools(self)
        return self.tools

    def call(self, tool, arguments, stop=None):
        try:
            return tool_result(self.request("tools/call", {"name": tool, "arguments": arguments}, timeout=300))
        except MCPError as e:
            if "404" in str(e) and self.session:   # la sesion caduco en el servidor: se abre otra y se reintenta
                self.start()
                return tool_result(self.request("tools/call", {"name": tool, "arguments": arguments}, timeout=300))
            raise

    def stop(self):
        if self.session:
            try:
                import urllib.request
                h = dict(self.headers, **{"Mcp-Session-Id": self.session})
                if self.auth == "oauth":
                    from . import oauth
                    tok = oauth.token(self.url)
                    if tok:
                        h["Authorization"] = "Bearer " + tok
                urllib.request.urlopen(urllib.request.Request(self.url, headers=h, method="DELETE"), timeout=3)
            except Exception:
                pass
        self.session = None


def list_all_tools(srv, limit=500):
    """tools/list con paginacion (nextCursor)."""
    tools, cursor = [], None
    for _ in range(20):
        res = srv.request("tools/list", {"cursor": cursor} if cursor else {}, 40)
        tools += res.get("tools", [])
        cursor = res.get("nextCursor")
        if not cursor or len(tools) >= limit:
            break
    return tools


def tool_result(res):
    """Resultado de tools/call para el modelo: texto, y la primera imagen como imagen (si el modelo tiene vision la ve)."""
    import base64
    parts, image = [], None
    for c in res.get("content", []):
        t = c.get("type")
        if t == "text":
            parts.append(c.get("text", ""))
        elif t == "image" and c.get("data"):
            if image is None:
                try:
                    image = base64.b64decode(c["data"])
                except ValueError:
                    pass
            parts.append("[imagen %s]" % c.get("mimeType", ""))
        elif t == "resource":
            r = c.get("resource") or {}
            parts.append(r.get("text") or "[recurso %s]" % r.get("uri", ""))
        elif t == "resource_link":
            parts.append("[enlace a recurso: %s %s]" % (c.get("name", ""), c.get("uri", "")))
        else:
            parts.append("[%s]" % t)
    text = "\n".join(p for p in parts if p)
    if not text and res.get("structuredContent") is not None:
        text = json.dumps(res["structuredContent"], ensure_ascii=False)
    if res.get("isError"):
        raise MCPError(text or "El conector devolvió un error sin detalles.")
    if text.lstrip()[:1] in ("{", "["):
        try:
            j = json.loads(text)
        except ValueError:
            j = None
        # algunos conectores (p. ej. el de Blender) informan del fallo dentro de un JSON {"status": "error", "message": …}
        if isinstance(j, dict) and str(j.get("status", "")).lower() == "error":
            raise MCPError(str(j.get("message") or j.get("error") or text))
        if j is not None and len(text) > 300:
            # JSON compacto: mismo contenido sin sangrias ni saltos (ahorra mucho contexto a los modelos locales)
            text = json.dumps(j, ensure_ascii=False, separators=(",", ":"))
    if image is not None:
        return {"text": text or "(imagen)", "image": image}
    return text or "(sin contenido)"


def make_server(s):
    """Conector a partir de sus ajustes: local (command/args/env) o remoto (url/headers)."""
    if s.get("url"):
        return MCPHttpServer(s["name"], s["url"].strip(), s.get("headers"), s.get("auth"))
    return MCPServer(s["name"], s["command"], s.get("args"), s.get("env"))


MCP = {}            # nombre -> MCPServer en marcha
_MCP_LOCK = threading.Lock()


def _safe(s):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s)[:28]


def mcp_sync(servers):
    """Arranca/para los conectores segun los ajustes. Devuelve {nombre: error o ''}."""
    want = {s["name"]: s for s in servers if s.get("enabled", True) and (s.get("command") or s.get("url"))}
    status = {}
    with _MCP_LOCK:
        for n in list(MCP):
            if n not in want:
                MCP.pop(n).stop()
        for n, s in want.items():
            cur = MCP.get(n)
            srv = make_server(s)
            if cur and cur.alive() and cur.key() == srv.key():
                status[n] = ""
                continue
            if cur:
                cur.stop()
                MCP.pop(n, None)
            try:
                srv.start()
                MCP[n] = srv
                status[n] = ""
            except Exception as e:
                srv.stop()
                status[n] = str(e) or type(e).__name__
    MCP_STATUS.clear()
    MCP_STATUS.update(status)
    return status


MCP_STATUS = {}     # nombre -> '' (conectado) o el error del ultimo intento


_NAMES = {}         # nombre para el modelo -> (nombre del conector, nombre real de la herramienta)


def _fn_names():
    """Nombres unicos 'mcp__conector__herramienta' de hasta 64 caracteres (limite de la API). Si al recortar dos
    herramientas quedaran iguales (p. ej. x_summary y x_summary_for_cli), se distinguen con un sufijo estable."""
    import hashlib
    out, used = {}, set()
    for n, srv in MCP.items():
        sv = re.sub(r"[^A-Za-z0-9_-]+", "_", n)[:16]
        room = 64 - len("mcp____") - len(sv)
        for t in srv.tools:
            tn = re.sub(r"[^A-Za-z0-9_-]+", "_", t["name"])
            fn = "mcp__%s__%s" % (sv, tn[:room])
            if fn in used:
                h = hashlib.sha1(t["name"].encode("utf-8")).hexdigest()[:6]
                fn = "mcp__%s__%s_%s" % (sv, tn[:room - 7], h)
            used.add(fn)
            out[fn] = (n, t)
    return out


def mcp_schemas():
    out = []
    _NAMES.clear()
    for fn, (n, t) in _fn_names().items():
        _NAMES[fn] = (n, t["name"])
        out.append({"type": "function", "function": {"name": fn, "description": ("[%s] " % n) + (t.get("description") or "")[:600],
                                                     "parameters": t.get("inputSchema") or {"type": "object", "properties": {}}}})
    return out


def mcp_resolve(fn_name):
    """'mcp__conector__herramienta' -> (servidor, nombre real de la herramienta)."""
    hit = _NAMES.get(fn_name)
    if hit is None:
        hit = next(((n, t["name"]) for fn, (n, t) in _fn_names().items() if fn == fn_name), None)
    if hit is None or hit[0] not in MCP:
        return None, None
    return MCP[hit[0]], hit[1]


def mcp_stop_all():
    with _MCP_LOCK:
        for n in list(MCP):
            MCP.pop(n).stop()
