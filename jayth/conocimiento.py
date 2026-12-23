# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Conocimiento local: el agente busca por significado dentro de las carpetas que elige el usuario (notas, documentos,
proyectos) sin tener que leerlas enteras, algo clave con los contextos pequeños de los modelos locales.

- Un modelo de embeddings pequeño (Qwen3-Embedding 0.6B, Apache-2.0, multilingüe) servido por el mismo llama.cpp
  (llama-server --embedding) en un puerto aparte, solo mientras hace falta (se apaga solo al rato).
- Índice en SQLite (biblioteca estándar) dentro de la carpeta de datos: fragmentos de ~1200 caracteres con su archivo y
  línea, y su vector (los primeros 384 valores, renormalizados: el modelo los admite, MRL) para buscar rápido sin numpy.
- Al actualizar solo se vuelven a leer los archivos que cambiaron."""
import os, json, time, math, array, heapq, locale, socket, sqlite3, threading, subprocess, urllib.request
from . import osys, paths, core, lectura, provision as P
from .i18n import tr

EMB = {"repo": "Qwen/Qwen3-Embedding-0.6B-GGUF", "file": "Qwen3-Embedding-0.6B-Q8_0.gguf", "size": 639150592,
       "sha256": "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439"}
EMBS = [dict(EMB, id="qwen3-embedding-0.6b", name="Qwen3-Embedding 0.6B", lab="Alibaba (Qwen)", license="Apache-2.0")]
DIMS = 384
DB = os.path.join(paths.DATA, "conocimiento.sqlite3")
TASK = "Given a question or topic, retrieve passages from the user's files that help answer it"
CHUNK, OVERLAP = 1200, 150
MAX_TEXT = 3_000_000              # archivos de texto más grandes no se indexan (registros, volcados)
TEXT_EXT = {".txt", ".md", ".markdown", ".rst", ".tex", ".org", ".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".csv", ".tsv", ".html",
            ".htm", ".css", ".scss", ".java", ".kt", ".c", ".h", ".cpp", ".hpp", ".cs", ".go", ".rs", ".rb", ".php", ".swift", ".sql",
            ".yaml", ".yml", ".toml", ".ini", ".cfg", ".xml", ".sh", ".ps1", ".bat", ".lua", ".r", ".m", ".vue", ".svelte", ".dart"}
DOC_EXT = set(lectura.EXTS)
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", "target", ".idea", ".vscode", "env"}


def emb(cfg=None):
    """El modelo de la memoria elegido (Ajustes › Actualizaciones puede pasar a uno más nuevo); el primero si no."""
    kid = (cfg or core.SET.snapshot()).get("knowledge_model") or ""
    return next((e for e in EMBS if e["id"] == kid), EMBS[0])


def entry_path(e, cfg=None):
    return os.path.join((cfg or core.SET.snapshot()).get("models_dir") or paths.MODELS_DEFAULT, "conocimiento", os.path.basename(e["file"]))


def entry_installed(e, cfg=None):
    p = entry_path(e, cfg)
    return os.path.isfile(p) and os.path.getsize(p) == e["size"]


def model_path(cfg=None):
    return entry_path(emb(cfg), cfg)


def installed(cfg=None):
    return entry_installed(emb(cfg), cfg)


def folders(cfg=None):
    return [f for f in (cfg or core.SET.snapshot()).get("knowledge_folders") or [] if f]


def ready(cfg=None):
    """¿Puede buscar ya? (modelo instalado, carpetas elegidas e índice con algo dentro)"""
    cfg = cfg or core.SET.snapshot()
    return installed(cfg) and bool(folders(cfg)) and stats()["chunks"] > 0


JOB = None


def install(cfg=None):
    """Descarga el modelo de búsqueda (provision.Job)."""
    global JOB
    cfg = cfg or core.SET.snapshot()
    if JOB is not None and not JOB.finished:
        return JOB
    job = P.Job()
    e = emb(cfg)
    job.add(tr("Buscador por significado (%s)") % e["name"],
            lambda progress, stop, result: P.download(P.hf_url(e["repo"], e["file"]), model_path(cfg), e["size"], e["sha256"], progress, stop),
            e["size"])
    job.start()
    JOB = job
    return job


# ---------------------------------------------------------------- motor de embeddings (llama-server aparte)
class Engine:
    IDLE, STEP = 180, 10          # se apaga solo tras 3 minutos sin usarse (libera ~1 GB); cada cuánto lo mira

    def __init__(self):
        self.proc, self.port, self.last = None, 0, 0.0
        self.busy = 0             # peticiones en marcha: mientras haya alguna no se apaga, tarde lo que tarde
        self.lock = threading.Lock()

    def alive(self):
        proc = self.proc
        return proc is not None and proc.poll() is None

    def start(self, cfg):
        if self.alive():
            return
        exe = cfg.get("llama_exe") or ""
        if not os.path.isfile(exe):
            raise RuntimeError(tr("No encuentro llama-server: configúralo en Ajustes › Rendimiento."))
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.port = s.getsockname()[1]
        s.close()
        n = int(cfg.get("threads") or 2)
        # que no le quite todo el procesador al modelo principal; con un modelo por API no hay a quién quitárselo
        threads = str(max(1, n if cfg.get("llm_mode") == "external" else n // 2))
        cmd = [exe, "-m", model_path(cfg), "--embedding", "--pooling", "last", "--host", "127.0.0.1", "--port", str(self.port),
               "-c", "8192", "-b", "8192", "-ub", "8192", "-t", threads, "--no-warmup", "-np", "1"]
        env = dict(os.environ)
        if osys.LINUX:
            env["LD_LIBRARY_PATH"] = os.path.dirname(exe) + os.pathsep + env.get("LD_LIBRARY_PATH", "")
        elif osys.MAC:
            env["DYLD_LIBRARY_PATH"] = os.path.dirname(exe) + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
        proc = self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                            cwd=os.path.dirname(exe), env=env, **osys.popen_kwargs())
        end = time.time() + max(120, emb(cfg)["size"] / 10e6)          # un disco lento lee unos 10 MB/s
        while True:
            if proc.poll() is not None or self.proc is not proc:
                raise RuntimeError(tr("El buscador por significado no arrancó (código %s).") % proc.returncode)
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d/health" % self.port, timeout=2) as r:
                    if json.loads(r.read().decode()).get("status") == "ok":
                        break
            except Exception:
                time.sleep(0.4)
            if time.time() > end:
                self.stop()
                raise RuntimeError(tr("El buscador por significado no respondió a tiempo."))
        self.last = time.time()
        threading.Thread(target=self._idle, args=(proc,), daemon=True).start()

    def _idle(self, proc):
        while self.proc is proc and proc.poll() is None:
            time.sleep(self.STEP)
            if self.busy == 0 and time.time() - self.last > self.IDLE and self.lock.acquire(blocking=False):
                try:
                    if self.proc is proc and self.busy == 0:
                        self.stop()
                finally:
                    self.lock.release()

    def stop(self):
        """Cierra el buscador (solo el proceso que abrió). No espera a la petición en marcha: esa termina con error."""
        proc, self.proc = self.proc, None
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()                       # llama-server no abre otros procesos: no hace falta taskkill, que tarda más
                proc.wait(3)
            except (OSError, subprocess.TimeoutExpired):
                pass

    def embed(self, cfg, texts):
        """Vectores (DIMS valores, longitud 1) de cada texto."""
        self.busy += 1
        try:
            with self.lock:
                self.start(cfg)
                body = json.dumps({"input": texts, "model": "emb"}).encode()
                req = urllib.request.Request("http://127.0.0.1:%d/v1/embeddings" % self.port, data=body,
                                             headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=1800) as r:
                    data = json.loads(r.read().decode())["data"]
        finally:
            self.busy -= 1
            self.last = time.time()
        out = []
        for d in sorted(data, key=lambda x: x.get("index", 0)):
            v = d["embedding"][:DIMS]
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append(array.array("f", (x / n for x in v)))
        return out


ENGINE = Engine()


def stop():
    """Para la actualización del índice (lo ya leído queda guardado y sigue la próxima vez) y cierra el buscador. Rápido y
    sin efectos si no estaba en marcha: es lo que se llama al cerrar Jayth."""
    job = INDEX_JOB
    if job is not None and job.get("running"):
        job["stop"].set()
    ENGINE.stop()


# ---------------------------------------------------------------- índice
def _db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, mtime REAL, size INTEGER, chunks INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS chunks (id INTEGER PRIMARY KEY, path TEXT, line INTEGER, text TEXT, vec BLOB)")
    c.execute("CREATE INDEX IF NOT EXISTS chunks_path ON chunks(path)")
    c.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
    return c


def _same_model(c, cfg=None):
    """Los vectores de un modelo no sirven con otro: si cambió el modelo de la memoria, el índice se vacía y se rehace."""
    cur = emb(cfg)["id"]
    row = c.execute("SELECT v FROM meta WHERE k='modelo'").fetchone()
    if row is None and cur == EMBS[0]["id"]:          # índices de antes de guardar el modelo: eran del primero
        c.execute("INSERT OR REPLACE INTO meta VALUES ('modelo', ?)", (cur,))
        c.commit()
    elif row is None or row[0] != cur:
        _CACHE.clear()
        c.execute("DELETE FROM chunks")
        c.execute("DELETE FROM files")
        c.execute("INSERT OR REPLACE INTO meta VALUES ('modelo', ?)", (cur,))
        c.commit()


def stats():
    try:
        c = _db()
        n_files = c.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        n_chunks = c.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        c.close()
        return {"files": n_files, "chunks": n_chunks}
    except Exception:
        return {"files": 0, "chunks": 0}


def read_text(path, stop=None):
    ext = os.path.splitext(path)[1].lower()
    if ext in DOC_EXT:                            # (también las páginas escaneadas: se lee su texto una sola vez)
        return lectura.open_document(path).read(MAX_TEXT, stop=stop)["text"]
    with open(path, "rb") as f:
        raw = f.read(MAX_TEXT + 1)
    if len(raw) > MAX_TEXT:
        return ""
    return decode(raw)


def decode(raw):
    """El texto de un archivo en la codificación en que esté: UTF-8, UTF-16 (lo escriben PowerShell y el Bloc de notas) o
    la antigua de Windows (Excel aún guarda así sus CSV). Vacío si no es texto."""
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", "replace")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    head = raw[:4096]
    if b"\0" in head:                             # ¿UTF-16 sin marca, o un binario con extensión de texto?
        half = max(1, len(head) // 2)
        low, high = head[1::2].count(0) / half, head[0::2].count(0) / half
        if max(low, high) > 0.4 and min(low, high) < 0.05:
            return raw.decode("utf-16-le" if low > high else "utf-16-be", "replace")
        return ""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    enc = locale.getpreferredencoding(False)      # la del equipo: en uno japonés o chino no es la occidental
    if osys.WIN and enc.lower().replace("-", "") not in ("utf8", "cp1252"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            pass
    # un archivo UTF-8 con algún byte suelto se lee como UTF-8: solo se pierde ese byte, no todos los acentos
    kept = raw.decode("utf-8", "ignore")
    broken, accents = len(raw) - len(kept.encode("utf-8")), sum(1 for ch in kept if ord(ch) > 127)
    return raw.decode("utf-8", "replace") if accents > broken else raw.decode("cp1252", "replace")


def chunks_of(text):
    """[(línea, texto)] en trozos de ~CHUNK caracteres, cortando por párrafos o líneas cuando se puede."""
    out, i, n = [], 0, len(text)
    while i < n:
        end = min(n, i + CHUNK)
        if end < n:
            cut = max(text.rfind("\n\n", i + CHUNK // 2, end), text.rfind("\n", i + CHUNK // 2, end))
            end = cut + 1 if cut > i else end
        piece = text[i:end].strip()
        if piece:
            out.append((text.count("\n", 0, i) + 1, piece))
        if end >= n:
            break
        i = max(i + 1, end - OVERLAP)
    return out


def walk(cfg=None, unread=None):
    """Archivos que entran en el índice. `unread` recibe las carpetas que no se pudieron leer."""
    fail = (lambda e: unread.append(e.filename)) if unread is not None else None
    for root_dir in folders(cfg):
        for root, dirs, files in os.walk(root_dir, onerror=fail):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if (ext in TEXT_EXT or ext in DOC_EXT) and not f.startswith("~$"):
                    yield os.path.join(root, f)


class Cancelled(Exception):
    pass


def _under(path, dirs):
    p = os.path.normcase(os.path.abspath(path))
    return any(p == d or p.startswith(d.rstrip(os.sep) + os.sep) for d in (os.path.normcase(os.path.abspath(x)) for x in dirs))


def _unmounted(c, root):
    """En Linux y Mac el punto de montaje de una unidad desconectada puede seguir ahí, vacío: se nota porque ya no es el
    mismo dispositivo que la última vez."""
    try:
        dev = str(os.stat(root).st_dev)
        with os.scandir(root) as it:
            empty = next(it, None) is None
    except OSError:
        return True
    row = c.execute("SELECT v FROM meta WHERE k=?", ("unidad:" + root,)).fetchone()
    if empty and row is not None and row[0] != dev:
        return True
    if not empty and (row is None or row[0] != dev):
        c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", ("unidad:" + root, dev))
    return False


def index(cfg=None, progress=None, stop=None):
    """Actualiza el índice: lee solo lo nuevo o cambiado y olvida lo que ya no existe. Lo que está en una unidad
    desconectada se conserva («offline» en el resumen): volver a leerlo todo puede costar horas."""
    cfg = cfg or core.SET.snapshot()
    if not installed(cfg):
        raise RuntimeError(tr("Primero instala el buscador por significado."))
    c = _db()
    try:
        return _index(c, cfg, progress, stop)
    finally:
        c.close()


def _index(c, cfg, progress, stop):
    _same_model(c, cfg)
    known = {p: (m, s) for p, m, s in c.execute("SELECT path, mtime, size FROM files")}
    unread = []
    files = list(walk(cfg, unread))
    offline = [r for r in folders(cfg) if _unmounted(c, r)]
    unread += offline
    seen, todo = set(files), []
    for p in files:
        try:
            st = os.stat(p)
        except OSError:
            continue
        if known.get(p) != (st.st_mtime, st.st_size):
            todo.append((p, st.st_mtime, st.st_size))
    gone = [p for p in known if p not in seen and not _under(p, unread)]
    for p in gone:
        c.execute("DELETE FROM chunks WHERE path=?", (p,))
        c.execute("DELETE FROM files WHERE path=?", (p,))
    c.commit()
    added, failed = 0, []
    halted = lambda: stop is not None and stop.is_set()
    for k, (p, mt, sz) in enumerate(todo):
        if halted():
            raise Cancelled()
        if progress:
            progress(k, len(todo), os.path.basename(p))
        try:
            parts = chunks_of(read_text(p, stop))
        except OSError:                           # abierto por otro programa o la unidad se fue: se conserva lo que había
            failed.append(p)                      # y se vuelve a intentar la próxima vez
            continue
        except Exception:                         # dañado: no se reintenta hasta que cambie
            parts = []
        if halted():                              # cortado a media lectura: este archivo se lee entero la próxima vez
            raise Cancelled()
        vecs = []
        for b in range(0, len(parts), 16):
            if halted():
                raise Cancelled()
            try:
                vecs += ENGINE.embed(cfg, [t for _, t in parts[b:b + 16]])
            except Exception:
                if halted():                      # stop() cerró el buscador con la petición a medias
                    raise Cancelled()
                raise
        c.execute("DELETE FROM chunks WHERE path=?", (p,))
        c.executemany("INSERT INTO chunks (path, line, text, vec) VALUES (?,?,?,?)",
                      [(p, ln, t, v.tobytes()) for (ln, t), v in zip(parts, vecs)])
        c.execute("INSERT OR REPLACE INTO files (path, mtime, size, chunks) VALUES (?,?,?,?)", (p, mt, sz, len(parts)))
        c.commit()
        added += len(parts)
    _CACHE.clear()
    s = stats()
    core.SET.update({"knowledge_indexed": time.strftime("%Y-%m-%d %H:%M")})
    return dict(s, updated=len(todo) - len(failed), removed=len(gone), added=added, offline=offline, failed=len(failed))


_CACHE = {}


def _vectors():
    if "rows" not in _CACHE:
        c = _db()
        rows = []
        for i, path, line, vec in c.execute("SELECT id, path, line, vec FROM chunks"):
            a = array.array("f")
            a.frombytes(vec)
            rows.append((i, path, line, a))
        c.close()
        _CACHE["rows"] = rows
    return _CACHE["rows"]


# producto de dos vectores: en Python 3.12 y posteriores hay uno en C, unas diez veces más rápido
_dot = getattr(math, "sumprod", None) or (lambda a, b: sum(x * y for x, y in zip(a, b)))


def search(query, k=6, cfg=None):
    """Los k fragmentos más parecidos: [{'path', 'line', 'text', 'score'}]."""
    cfg = cfg or core.SET.snapshot()
    c0 = _db()
    _same_model(c0, cfg)
    c0.close()
    q = ENGINE.embed(cfg, ["Instruct: %s\nQuery:%s" % (TASK, query)])[0]
    k = max(1, int(k))
    # alguno de más: si el índice se está actualizando, un fragmento puede haber desaparecido desde que se leyó
    best = heapq.nlargest(k * 2 + 8, ((_dot(q, v), i, path, line) for i, path, line, v in _vectors()))
    c = _db()
    out = []
    for sc, i, path, line in best:
        t = c.execute("SELECT text FROM chunks WHERE id=?", (i,)).fetchone()
        if t:
            out.append({"path": path, "line": line, "text": t[0], "score": round(sc, 3)})
        if len(out) >= k:
            break
    c.close()
    return out


INDEX_JOB = None


def start_index(cfg=None, done=None):
    """Actualiza el índice en segundo plano (INDEX_JOB guarda el avance para la interfaz)."""
    global INDEX_JOB
    before = INDEX_JOB
    if before is not None and before.get("running") and not before["stop"].is_set():
        return before
    job = {"running": True, "text": tr("Buscando archivos…"), "error": "", "result": None, "stop": threading.Event()}
    INDEX_JOB = job

    def prog(i, n, name):
        job["text"] = tr("Leyendo %d de %d: %s") % (i + 1, n, name)

    def run():
        try:
            while before is not None and before.get("running"):       # la anterior se está parando: después, esta
                time.sleep(0.05)
            job["result"] = index(cfg, prog, job["stop"])
        except Cancelled:
            job["error"] = tr("Cancelado.")
        except Exception as e:
            job["error"] = str(e) or type(e).__name__
        job["running"] = False
        if done:
            done(job)
    threading.Thread(target=run, daemon=True).start()
    return job
