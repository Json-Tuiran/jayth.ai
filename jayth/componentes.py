"""Componentes de Jayth y sus actualizaciones: lo que hace cada cosa por dentro (motores, modelos y entornos de Python).

Nada queda fijo. Si sale una versión mejor, Jayth la ofrece, o la instala sola si así lo eliges, y tú decides qué pasa
con la anterior.
- Motores: llama.cpp (texto, voz y memoria) y stable-diffusion.cpp (imágenes). Son las compilaciones oficiales de
  GitHub para este equipo, con su huella SHA-256.
  - Se ofrece la más nueva que lleve al menos un día publicada (alguna de pocas horas se corrige enseguida) y nunca una
    que el catálogo marque como mala.
  - La nueva se instala al lado de la que funciona y se comprueba que arranca antes de usarla.
  - Si el modelo no arranca con un motor recién actualizado, se vuelve solo al anterior.
  - Una compilación propia del usuario no se toca.
- Modelos (imágenes, voz y memoria): el catálogo de esta versión más el publicado en el repositorio
  (catalogo/componentes.json). El publicado puede añadir modelos nuevos y decir a cuáles sustituyen («reemplaza»).
- Entornos de Python (dictado, voces naturales y análisis de datos): se actualizan a las versiones que fija el catálogo
  (ya probadas), en una carpeta nueva. El que funciona sigue hasta que el nuevo está listo.
- Modelos de texto: las versiones nuevas de la misma familia (updater.check_models). Solo se avisan: cambiar de modelo
  cambia cómo responde Jayth.

Seguridad:
- El catálogo solo se lee de la dirección oficial, por HTTPS, y se valida entero.
- Los archivos solo se descargan de Hugging Face o de GitHub, con tamaño y SHA-256, y se comprueban antes de usarlos.
- El catálogo no trae órdenes ni argumentos para ejecutar: solo datos.
- No se ofrece un modelo que esta versión no sepa usar.

Cómo se actualiza (Ajustes › Actualizaciones):
- Modo, en general o por componente:
  - «auto»: se instala sola en segundo plano;
  - «avisar»: por defecto;
  - «manual».
- Versiones anteriores:
  - «anterior»: se conserva una para volver a ella (por defecto);
  - «ultima»: se borran al actualizar;
  - «todas»: se conservan todas.
"""
import os, re, json, time, shutil, calendar, contextlib, threading, subprocess, urllib.request
from . import paths, osys, __version__
from .i18n import tr

CATALOG_URL = "https://raw.githubusercontent.com/Json-Tuiran/jayth.ai/main/catalogo/componentes.json"
CACHE = os.path.join(paths.DATA, "catalogo.json")
FORMAT = 1
STABLE_H = 24                    # horas que debe llevar publicada una compilación de un motor para ofrecerla
CHECK_DAYS = 7                   # cada cuánto se busca solo (a mano, cuando quieras)
ROLLBACK_DAYS = 3                # un motor recién actualizado con el que el modelo no arranca: se vuelve al anterior
MODES = ("avisar", "auto", "manual")
KEEPS = ("anterior", "ultima", "todas")
AREAS = ("imagen", "voz", "memoria", "musica", "dictado")
CAT = {"motores": {}, "paquetes": {}}            # lo leído del catálogo publicado que no son modelos
LOCKS = {}                                       # un cerrojo por componente: actualizar uno no bloquea volver atrás en otro
_LLOCK, _SLOCK = threading.Lock(), threading.Lock()
LAST = {}                                        # última comprobación: id → resultado de latest()


def _cfg(cfg=None):
    from . import core
    return cfg or core.SET.snapshot()


def _save(d):
    from . import core
    core.SET.update(d)


def _edit(key, f):
    """Cambia un ajuste a partir de su valor actual (dos componentes pueden actualizarse y anotarlo a la vez)."""
    with _SLOCK:
        _save({key: f(_cfg().get(key))})


@contextlib.contextmanager
def _busy(cid, wait=True):
    """Un componente, una operación a la vez. Con wait=False (lo que se pide desde la ventana) no se espera a que acabe
    una descarga en marcha, que puede durar horas: se dice que está ocupado."""
    with _LLOCK:
        lock = LOCKS.setdefault(cid, threading.Lock())
    if not lock.acquire(blocking=wait):
        raise RuntimeError(tr("Este componente se está actualizando ahora: espera a que termine."))
    try:
        yield
    finally:
        lock.release()


def vtuple(v):
    """'0.11.0' → (0, 11, 0); 'b8123' → (8123,); para comparar versiones."""
    return tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:4]) or (0,)


def _ts(iso):
    try:
        return calendar.timegm(time.strptime((iso or "")[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return 0


def dir_size(p):
    if os.path.isfile(p):
        return os.path.getsize(p)
    n = 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try:
                n += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return n


def remove_path(p):
    """Borra una carpeta o un archivo. Si algo lo está usando (un motor encendido), se renombra si se puede y queda
    pendiente: se borra en la próxima comprobación. Devuelve los bytes liberados (0 si quedó pendiente)."""
    if not p or not os.path.exists(p):
        return 0
    size = dir_size(p)
    tmp = p + ".borrar"
    try:
        if os.path.exists(tmp):
            shutil.rmtree(tmp, ignore_errors=True)
        os.rename(p, tmp)
    except OSError:
        _pending(p)
        return 0
    if os.path.isdir(tmp):
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        try:
            os.remove(tmp)
        except OSError:
            pass
    if os.path.exists(tmp):
        _pending(tmp)
        return 0
    return size


def _pending(p):
    _edit("comp_pending", lambda pend: (list(pend or []) + ([] if p in (pend or []) else [p]))[-50:])


def _norm(p):
    return os.path.normcase(os.path.abspath(p)) if p else ""


def _unpend(*ps):
    """Estas carpetas vuelven a hacer falta (se volvió a esa versión): ya no están pendientes de borrar."""
    keep = {_norm(p) for p in ps if p}
    _edit("comp_pending", lambda pend: [p for p in pend or [] if _norm(p) not in keep])


def _needed(cfg=None):
    """Lo que Jayth usa ahora mismo y no se puede borrar aunque quedara apuntado como pendiente: al actualizar se apunta
    la versión anterior si estaba en marcha y, si después se vuelve a ella, seguiría en esa lista."""
    from . import imagegen, conocimiento, musica, voces
    cfg = _cfg(cfg)
    out = [cfg.get("llama_exe") or "", os.path.join(paths.RUNTIME_DIR, "imagen")]
    if cfg.get("llama_exe") and not _own_engine(cfg):
        out.append(_llama_current_dir(cfg))
    out += [imagegen.engine_dir(b) for b in imagegen.PATTERNS]
    for _, home, *_ in envs():
        out += [home, os.path.join(home, "env")]
    try:
        out += [imagegen.file_path(cfg, imagegen.model(cfg), f) for f in imagegen.model(cfg)["files"]]
        out += voces.model_files(active("voz", cfg), cfg) + musica.model_files(active("musica", cfg), cfg)
        out.append(conocimiento.entry_path(conocimiento.emb(cfg), cfg))
    except Exception:
        pass
    return {_norm(p) for p in out if p}


def cleanup():
    """Termina de borrar lo que estaba en uso (se llama al abrir Jayth y al buscar actualizaciones). Lo que se esté usando
    ahora no se borra y sale de la lista."""
    pend = list(_cfg().get("comp_pending") or [])
    if not pend:
        return
    need, gone = _needed(), []
    for p in pend:
        if _norm(p) in need or not os.path.exists(p) or remove_path(p) or not os.path.exists(p):
            gone.append(p)
    _edit("comp_pending", lambda now: [p for p in now or [] if p not in gone])


# ---------------------------------------------------------------- catálogo publicado
_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
_REPO = re.compile(r"^[A-Za-z0-9][\w.-]{0,95}/[\w.-]{1,96}$")
_FILE = re.compile(r"^(?![/\\])(?!.*\.\.)[\w./ -]{1,200}$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_NAME = re.compile(r"^[\w.-]{1,80}$")
_ROLES = {"diffusion", "model", "llm", "vae", "lora", "tae"}
_LANGS = ("es", "en", "pt", "fr", "de", "it", "ja", "zh")


def _text(x, n=400):
    """Un texto del catálogo: una cadena o {idioma: texto}; el del idioma de la interfaz."""
    from . import i18n
    if isinstance(x, dict):
        x = x.get(i18n.LANG) or x.get("en") or x.get("es") or ""
    return x[:n] if isinstance(x, str) else ""


def _files(fs, image=False):
    if not isinstance(fs, list) or not 1 <= len(fs) <= 6:
        raise ValueError("files")
    out = []
    for f in fs:
        if not (isinstance(f, dict) and _REPO.match(str(f.get("repo", ""))) and _FILE.match(str(f.get("file", "")))
                and _SHA.match(str(f.get("sha256", ""))) and isinstance(f.get("size"), int) and 0 < f["size"] < 80 * 1024 ** 3):
            raise ValueError("file")
        g = {"repo": f["repo"], "file": f["file"], "size": f["size"], "sha256": f["sha256"]}
        if image:
            if f.get("role") not in _ROLES:
                raise ValueError("role")
            g["role"] = f["role"]
            if f.get("save_as"):
                if not _NAME.match(str(f["save_as"])):
                    raise ValueError("save_as")
                g["save_as"] = f["save_as"]
            if f.get("shared"):
                g["shared"] = True
        out.append(g)
    return out


def _common(e):
    if not (isinstance(e, dict) and _ID.match(str(e.get("id", ""))) and isinstance(e.get("name"), str) and e["name"].strip()):
        raise ValueError("id")
    rep = e.get("reemplaza") or []
    if not isinstance(rep, list) or not all(isinstance(r, str) and _ID.match(r) for r in rep):
        raise ValueError("reemplaza")
    if vtuple(e.get("min_app") or "0") > vtuple(__version__):
        raise ValueError("min_app")                       # necesita una versión de Jayth más nueva
    return {"id": e["id"], "name": e["name"][:80], "license": str(e.get("license") or "")[:40], "reemplaza": rep,
            "lab": str(e.get("lab") or "")[:60], "remoto": True}


def _image_entry(e):
    m = _common(e)
    m.update(desc=_text(e.get("desc")), files=_files(e.get("files"), image=True),
             steps=int(e.get("steps", 20)), cfg=float(e.get("cfg", 1.0)), edit=bool(e.get("edit")), fast=bool(e.get("fast")))
    if not (1 <= m["steps"] <= 150 and 0 <= m["cfg"] <= 30):
        raise ValueError("steps")
    for k in ("sampler", "lora"):
        if e.get(k):
            if not re.fullmatch(r"[a-z0-9_+.-]{1,32}", str(e[k])):
                raise ValueError(k)
            m[k] = e[k]
    for k in ("min_side", "max_side"):
        if e.get(k):
            if not 256 <= int(e[k]) <= 4096:
                raise ValueError(k)
            m[k] = int(e[k])
    return m


def _voice_entry(e):
    from . import voces as VS
    m = _common(e)
    if not _REPO.match(str(e.get("repo", ""))):
        raise ValueError("repo")
    fs = _files([dict(f, repo=e["repo"]) for f in e.get("files") or []])
    if len(fs) > 2:
        raise ValueError("files")                         # el modelo y, si va aparte, su mmproj
    voices = e.get("voices") or []
    if not isinstance(voices, list) or len(voices) > 300 or not all(isinstance(v, str) and VS._VRE.match(v) for v in voices):
        raise ValueError("voices")
    m.update(repo=e["repo"], files=tuple((f["file"], f["size"], f["sha256"]) for f in fs), clone=bool(e.get("clone")),
             design=bool(e.get("design")), speed=bool(e.get("speed")), loudness=bool(e.get("loudness")), voices=tuple(voices),
             about=_text(e.get("about")))
    if isinstance(e.get("ctx"), int) and 1024 <= e["ctx"] <= 131072:
        m["ctx"] = e["ctx"]
    return m


def _music_entry(e):
    m = _common(e)
    if not _REPO.match(str(e.get("repo", ""))):
        raise ValueError("repo")
    fs = _files([dict(f, repo=e["repo"]) for f in e.get("files") or []])
    if len(fs) != 2:
        raise ValueError("files")                         # el modelo y su mmproj
    ctx, ram, score = int(e.get("ctx") or 0), int(e.get("ram") or 0), int(e.get("score") or 0)
    if not (4096 <= ctx <= 131072 and 1 <= ram <= 512 and 0 <= score <= 8192):
        raise ValueError("ctx")
    m.update(repo=e["repo"], files=tuple((f["file"], f["size"], f["sha256"]) for f in fs), ctx=ctx, ram=ram, score=score,
             commercial=bool(e.get("commercial")), about=_text(e.get("about")))
    if e.get("max_seconds"):
        m["max_seconds"] = max(10, min(7200, int(e["max_seconds"])))
    return m


def _dictation_entry(e):
    m = _common(e)
    if not _REPO.match(str(e.get("repo", ""))) or not 10 <= int(e.get("mb") or 0) <= 20000:
        raise ValueError("repo")
    m.update(repo=e["repo"], mb=int(e["mb"]), desc=_text(e.get("desc"), 120))
    return m


def _memory_entry(e):
    m = _common(e)
    f = _files([{k: e.get(k) for k in ("repo", "file", "size", "sha256")}])[0]
    if int(e.get("dims") or 0) < 384:
        raise ValueError("dims")                          # Jayth guarda 384 valores por fragmento
    m.update(f)
    return m


def validate(cat):
    """El catálogo publicado, ya comprobado: solo las entradas válidas y que esta versión sabe usar. Lanza ValueError
    si el archivo entero no tiene el formato esperado."""
    if not isinstance(cat, dict) or cat.get("formato") != FORMAT:
        raise ValueError(tr("El catálogo de componentes no tiene el formato que esta versión de Jayth entiende."))
    out = {"imagen": [], "voz": [], "memoria": [], "musica": [], "dictado": [], "motores": {}, "paquetes": {},
           "fecha": str(cat.get("fecha") or "")[:10]}
    for area, conv in (("imagen", _image_entry), ("voz", _voice_entry), ("memoria", _memory_entry), ("musica", _music_entry),
                       ("dictado", _dictation_entry)):
        for e in cat.get(area) or []:
            try:
                out[area].append(conv(e))
            except (ValueError, TypeError, KeyError):
                continue                                  # una entrada mala no invalida las demás
    for k, v in (cat.get("motores") or {}).items():
        if k in ("llama.cpp", "stable-diffusion.cpp") and isinstance(v, dict):
            out["motores"][k] = {"evitar": [str(t)[:40] for t in (v.get("evitar") or []) if isinstance(t, str)][:200]}
    for k, v in (cat.get("paquetes") or {}).items():
        if re.fullmatch(r"[A-Za-z0-9][\w.-]{0,60}", str(k)) and re.fullmatch(r"\d+(\.\d+){0,3}", str(v)):
            out["paquetes"][k] = v
    return out


def apply(cat):
    """Suma al catálogo de esta versión los modelos publicados (sin cambiar los que ya trae)."""
    from . import imagegen, voces, conocimiento, musica, voice
    for m in cat.get("dictado", []):
        if m["id"] not in voice.DICT_MODELS:
            voice.DICT_MODELS[m["id"]] = m
            voice.MODELS.update(voice._models_text())
    for m in cat.get("musica", []):
        if m["id"] not in musica.MUSIC_MODELS:
            musica.MUSIC_MODELS[m["id"]] = m
    have = {m["id"] for m in imagegen.MODELS}
    for m in cat.get("imagen", []):
        if m["id"] not in have:
            imagegen.MODELS.append(m)
    for m in cat.get("voz", []):
        if m["id"] not in voces.VOICE_MODELS:
            voces.VOICE_MODELS[m["id"]] = m
    have = {m["id"] for m in conocimiento.EMBS}
    for m in cat.get("memoria", []):
        if m["id"] not in have:
            conocimiento.EMBS.append(m)
    CAT["motores"], CAT["paquetes"] = cat.get("motores", {}), cat.get("paquetes", {})


def load_cached():
    """Al abrir Jayth: el último catálogo descargado (sin internet)."""
    try:
        with open(CACHE, encoding="utf-8") as f:
            apply(validate(json.load(f)))
    except Exception:
        pass
    cleanup()


def fetch(timeout=20):
    """Descarga el catálogo publicado, lo comprueba, lo guarda para usarlo sin internet y lo aplica."""
    req = urllib.request.Request(CATALOG_URL, headers={"User-Agent": "Jayth/%s" % __version__, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(512 * 1024 + 1)
    if len(raw) > 512 * 1024:
        raise ValueError(tr("El catálogo de componentes es demasiado grande."))
    data = json.loads(raw.decode("utf-8"))
    cat = validate(data)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, CACHE)
    apply(cat)
    return cat


# ---------------------------------------------------------------- modelos por familias («reemplaza»)
def entries(area):
    from . import imagegen, voces, conocimiento, musica
    if area == "imagen":
        return list(imagegen.MODELS)
    if area == "voz":
        return [dict(v, id=k) for k, v in voces.VOICE_MODELS.items()]
    if area == "musica":
        return [dict(v, id=k) for k, v in musica.MUSIC_MODELS.items()]
    if area == "dictado":
        from . import voice
        return [dict(v, id=k) for k, v in voice.DICT_MODELS.items()]
    return list(conocimiento.EMBS)


def _by_id(area):
    return {e["id"]: e for e in entries(area)}


def _successors(area, mid):
    return [e["id"] for e in entries(area) if mid in (e.get("reemplaza") or ())]


def lineage(area, mid):
    """La familia de un modelo, del más antiguo al más nuevo (siguiendo «reemplaza»)."""
    byid, root, seen = _by_id(area), mid, {mid}
    while True:
        prev = [p for p in (byid.get(root, {}).get("reemplaza") or ()) if p in byid and p not in seen]
        if not prev:
            break
        root = prev[0]
        seen.add(root)
    out, cur = [root], root
    while True:
        nx = [n for n in _successors(area, cur) if n not in out]
        if not nx:
            return out
        cur = nx[-1]
        out.append(cur)


def is_installed(area, mid, cfg=None):
    from . import imagegen, voces, conocimiento
    cfg = _cfg(cfg)
    e = _by_id(area).get(mid)
    if e is None:
        return False
    if area == "imagen":
        return not imagegen.missing(cfg, e)
    if area == "voz":
        return voces.model_ready(mid, cfg)
    if area == "musica":
        from . import musica
        return musica.model_ready(mid, cfg)
    if area == "dictado":
        from . import voice
        return voice.model_ready(mid)
    return conocimiento.entry_installed(e, cfg)


def newest_installed(area, mid, cfg=None):
    """El más nuevo de la familia de `mid` que está descargado (o el propio `mid`)."""
    fam = lineage(area, mid)
    for x in reversed(fam[fam.index(mid):] if mid in fam else [mid]):
        if is_installed(area, x, cfg):
            return x
    return mid


def _size(area, e):
    from . import imagegen, voces
    if area == "imagen":
        return imagegen.total_size(e)
    if area == "voz":
        return voces.model_size(e["id"])
    if area == "musica":
        from . import musica
        return musica.model_size(e["id"])
    if area == "dictado":
        return int(e.get("mb", 0)) * 1000 * 1000
    return e["size"]


def _missing_bytes(area, e, cfg):
    from . import imagegen
    if area == "imagen":
        return sum(f["size"] for f in imagegen.missing(cfg, e))
    return 0 if is_installed(area, e["id"], cfg) else _size(area, e)


def active(area, cfg=None):
    from . import imagegen, conocimiento
    cfg = _cfg(cfg)
    if area == "imagen":
        return imagegen.model(cfg)["id"]
    if area == "voz":
        return cfg.get("tts_llama_model") or "zonos3"
    if area == "musica":
        from . import musica
        return musica.choice(cfg)
    if area == "dictado":
        from . import voice
        return voice.resolve_model(cfg.get("voice_model") or "auto")
    return conocimiento.emb(cfg)["id"]


def _use(area, mid, old):
    """Pasa a usar `mid` en lugar de `old` donde estuviera elegido."""
    from . import voces, conocimiento
    cfg = _cfg()
    if area == "imagen":
        if cfg.get("image_model") == old:
            _save({"image_model": mid})                  # «auto» ya elige el más nuevo descargado de la familia
    elif area == "voz":
        if (cfg.get("tts_llama_model") or "zonos3") == old:
            _save({"tts_llama_model": mid})
            voces.LLAMA.release()                        # (si está leyendo, termina: el modelo nuevo entra en la siguiente)
    elif area == "musica":
        from . import musica
        if musica.choice(cfg) == old:
            _save({"music_model": mid})
    elif area == "dictado":
        from . import voice
        if voice.resolve_model(cfg.get("voice_model") or "auto") == old and (cfg.get("voice_model") or "auto") != "auto":
            _save({"voice_model": mid})                  # (con «auto», el más nuevo de la familia lo elige auto_model)
    else:
        if conocimiento.emb(cfg)["id"] == old:
            _save({"knowledge_model": mid})
            _reindex()                                   # el índice se rehace con el modelo nuevo


def _reindex():
    from . import conocimiento
    conocimiento.stop()
    try:
        conocimiento.start_index()
    except Exception:
        pass


def _download(area, e, progress, stop):
    from . import imagegen, voces, conocimiento, provision as P
    cfg = _cfg()
    if area == "imagen":
        miss = imagegen.missing(cfg, e)
        total, done = sum(f["size"] for f in miss) or 1, 0
        for f in miss:
            P.download(P.hf_url(f["repo"], f["file"]), imagegen.file_path(cfg, e, f), f["size"], f["sha256"],
                       lambda d, t, ph, b=done: progress(b + d, total, ph), stop)
            done += f["size"]
    elif area == "voz":
        voces.download_model(e["id"], progress, stop, cfg)
    elif area == "musica":
        from . import musica
        musica.download_model(e["id"], progress, stop, cfg)
    elif area == "dictado":
        from . import voice
        voice.ensure_model(e["id"], progress=progress, stop=stop)
    else:
        P.download(P.hf_url(e["repo"], e["file"]), conocimiento.entry_path(e, cfg), e["size"], e["sha256"], progress, stop)


def _remove_model(area, mid):
    from . import imagegen, voces, conocimiento
    cfg = _cfg()
    e = _by_id(area).get(mid)
    if e is None:
        return 0
    if area == "imagen":
        return imagegen.remove(cfg, mid)
    if area == "voz":
        if voces.LLAMA.running(mid):
            voces.LLAMA.release()
        return sum(remove_path(p) for p in voces.model_files(mid, cfg))
    if area == "musica":
        from . import musica
        return musica.remove_model(mid, cfg)
    if area == "dictado":
        from . import voice
        return remove_path(voice.model_dir(mid))
    return remove_path(conocimiento.entry_path(e, cfg))


# ---------------------------------------------------------------- motores
def _gh_releases(repo):
    from . import provision as P
    return P.get_json("https://api.github.com/repos/%s/releases?per_page=100" % repo, timeout=30)


def _assets(rel, pats):
    out = []
    for p in pats:
        a = next((a for a in rel.get("assets", []) if re.search(p, a["name"])), None)
        if not a:
            return None
        dig = a.get("digest") or ""
        out.append({"name": a["name"], "url": a["browser_download_url"], "size": a["size"],
                    "sha256": dig.split(":", 1)[1] if dig.startswith("sha256:") else ""})
    return out


def pick_release(rels, pats, current="", avoid=(), min_age_h=STABLE_H, now=None):
    """La compilación más nueva para este equipo que lleve publicada al menos `min_age_h` horas y no esté en `avoid`, si
    es más nueva que `current`; si no, None. (Las publicaciones vienen de la más nueva a la más antigua.)"""
    now = now or time.time()
    for rel in rels:
        if rel.get("draft"):                             # (llama.cpp marca todas como «prerelease»)
            continue
        tag = rel.get("tag_name") or ""
        if tag and tag == current:
            return None                                  # la instalada ya es la más nueva que se puede ofrecer
        if tag in avoid or now - _ts(rel.get("published_at")) < min_age_h * 3600:
            continue
        assets = _assets(rel, pats)
        if assets:
            return {"tag": tag, "assets": assets, "date": (rel.get("published_at") or "")[:10],
                    "size": sum(a["size"] for a in assets)}
    return None


# lo que dice el sistema cuando a un programa le falta algo para arrancar. En Linux el propio aviso lleva la palabra
# «version» («version `GLIBC_2.38' not found») y antes pasaba por un motor que sí arrancaba
_NO_START = re.compile(r"glibc|glibcxx|cxxabi|error while loading shared libraries|cannot open shared object|symbol lookup error|"
                       r"undefined symbol|library not loaded|dyld\[|bad cpu type|exec format error|illegal instruction|"
                       r"segmentation fault|not a valid win32|0xc000")


def _runs(exe, args):
    """¿Arranca este programa? (con --version o --help: sale enseguida)"""
    env = dict(os.environ)
    d = os.path.dirname(exe)
    if osys.LINUX:
        env["LD_LIBRARY_PATH"] = d + os.pathsep + env.get("LD_LIBRARY_PATH", "")
    elif osys.MAC:
        env["DYLD_LIBRARY_PATH"] = d + os.pathsep + env.get("DYLD_LIBRARY_PATH", "")
    try:
        r = subprocess.run([exe] + args, capture_output=True, timeout=60, cwd=d, env=env, stdin=subprocess.DEVNULL,
                           **osys.popen_kwargs())
    except Exception:
        return False
    if r.returncode == 0:
        return True
    out = (r.stdout + r.stderr).decode("utf-8", "replace").lower()
    # algunos programas enseñan su ayuda y salen con código 1 o 2: también vale
    return r.returncode in (1, 2) and not _NO_START.search(out) and bool(re.search(r"\busage\b|^version\b", out, re.M))


def _llama_suffix(cfg):
    b = cfg.get("backend") or "cpu"
    cu = (cfg.get("cuda_major") or "") if b == "cuda" else ""
    return b, cu, "-%s%s" % (b, cu)


def _own_engine(cfg):
    exe = cfg.get("llama_exe") or ""
    rt = os.path.abspath(paths.RUNTIME_DIR)
    return cfg.get("llama_tag") == "propio" or not os.path.abspath(exe).startswith(rt + os.sep)


def _llama_current_dir(cfg):
    exe = cfg.get("llama_exe") or ""
    rel = os.path.relpath(os.path.abspath(exe), os.path.abspath(paths.RUNTIME_DIR)).split(os.sep)[0]
    return os.path.join(paths.RUNTIME_DIR, rel)


def llama_versions(cfg=None):
    """Motores llama.cpp instalados para la gráfica de ahora: [{version, path, current}] (el en uso primero)."""
    cfg = _cfg(cfg)
    b, cu, suf = _llama_suffix(cfg)
    cur = _llama_current_dir(cfg) if cfg.get("llama_exe") and not _own_engine(cfg) else ""
    out = []
    try:
        names = os.listdir(paths.RUNTIME_DIR)
    except OSError:
        names = []
    for n in names:
        d = os.path.join(paths.RUNTIME_DIR, n)
        if n.startswith("llama-") and n.endswith(suf) and os.path.isdir(d) and not n.endswith(".borrar"):
            out.append({"version": n[len("llama-"):-len(suf)], "path": d, "current": os.path.normcase(d) == os.path.normcase(cur),
                        "t": os.path.getmtime(d)})
    out.sort(key=lambda x: (not x["current"], -x["t"]))
    return out


def sd_versions(cfg=None):
    from . import imagegen
    cfg = _cfg(cfg)
    b = imagegen.backend(cfg)
    if not b:
        return []
    out = []
    d = imagegen.engine_dir(b)
    if imagegen.find_cli(d) if os.path.isdir(d) else "":
        out.append({"version": imagegen.engine_tag(b), "path": d, "current": True, "t": 0})
    old = os.path.join(os.path.dirname(d), "_anteriores")
    if os.path.isdir(old):
        for n in sorted(os.listdir(old), key=lambda n: -os.path.getmtime(os.path.join(old, n))):
            if n.startswith(b + "-") and not n.endswith(".borrar"):
                out.append({"version": n[len(b) + 1:], "path": os.path.join(old, n), "current": False, "t": 0})
    return out


# ---------------------------------------------------------------- entornos de Python
def envs():
    from . import voice, analysis
    return [("dictado", voice.HOME, ["faster-whisper"], "faster-whisper", "faster_whisper", tr("Dictado (faster-whisper)")),
            ("voz_natural", voice.TTS_HOME, [voice.KOKORO_PKG], "kokoro-onnx", "kokoro_onnx", tr("Voces naturales (kokoro-onnx)")),
            ("analisis", analysis.HOME, list(analysis.PACKAGES), "pandas", "pandas", tr("Análisis de datos (pandas, matplotlib)"))]


def _env_py(d):
    return os.path.join(d, "Scripts", "python.exe") if osys.WIN else os.path.join(d, "bin", "python")


_VER_CACHE = {}


def env_version(home, pkg):
    py = _env_py(os.path.join(home, "env"))
    if not os.path.isfile(py):
        return ""
    key = (py, os.path.getmtime(py), pkg)
    if key not in _VER_CACHE:
        try:
            r = subprocess.run([py, "-I", "-c", "import importlib.metadata as m;print(m.version(%r))" % pkg], capture_output=True,
                               timeout=60, stdin=subprocess.DEVNULL, **osys.popen_kwargs())
            _VER_CACHE[key] = r.stdout.decode("utf-8", "replace").strip() if r.returncode == 0 else ""
        except Exception:
            _VER_CACHE[key] = ""
    return _VER_CACHE[key]


def env_previous(home):
    return sorted([{"version": n.split("-", 1)[1] if "-" in n else "", "path": os.path.join(home, n), "current": False,
                    "t": os.path.getmtime(os.path.join(home, n))}
                   for n in (os.listdir(home) if os.path.isdir(home) else []) if n.startswith("env.anterior")],
                  key=lambda x: -x["t"])


def _rebuild_env(home, packages, pkg, module, version, progress, stop):
    """Crea el entorno nuevo al lado (env.nuevo) con las versiones del catálogo, comprueba que se importa y lo cambia
    por el que había (que se guarda como env.anterior-<versión> o se borra, según lo elegido)."""
    from . import voice
    uv = os.path.join(home, osys.exe("uv"))
    if not os.path.isfile(uv):
        raise RuntimeError(tr("Este entorno no se creó con Jayth: reinstálalo desde su sección de Ajustes."))
    env = dict(os.environ, UV_PYTHON_INSTALL_DIR=os.path.join(home, "python"), UV_CACHE_DIR=os.path.join(home, "cache"), UV_NO_CONFIG="1")
    new = os.path.join(home, "env.nuevo")
    shutil.rmtree(new, ignore_errors=True)
    pins = CAT.get("paquetes", {})
    want = []
    for p in packages:
        name = re.split(r"[=<>!~ ]", p)[0]
        want.append("%s==%s" % (name, pins[name]) if name in pins else p)

    def run(cmd, label):
        if stop is not None and stop.is_set():
            raise RuntimeError(tr("Cancelado."))
        r = subprocess.run(cmd, capture_output=True, env=env, stdin=subprocess.DEVNULL, **osys.popen_kwargs())
        if r.returncode != 0:
            raise RuntimeError(tr("%s falló: %s") % (label, (r.stdout + r.stderr).decode("utf-8", "replace")[-500:]))
    progress(0, 0, "python")
    run([uv, "venv", "--python", "3.12", new], tr("Preparar Python"))
    progress(0, 0, ", ".join(want))
    run([uv, "pip", "install", "--python", _env_py(new)] + want, tr("Instalar %s") % ", ".join(want))
    run([_env_py(new), "-I", "-c", "import %s" % module], tr("Comprobar %s") % pkg)
    old_ver = env_version(home, pkg)
    if module == "kokoro_onnx":                          # suelta el entorno para poder cambiarlo
        voice.KOKORO.close()
    elif module == "faster_whisper":
        voice.DICTATION.close()
    cur = os.path.join(home, "env")
    keep = _cfg().get("comp_keep") or "anterior"
    dest = ""
    if os.path.isdir(cur):
        # el que funciona se aparta (no se borra) y, si algo falla, vuelve a su sitio. Con «conservar solo la última» se
        # borra después, ya con el nuevo puesto: antes se borraba primero y, si estaba en uso, quedaba apuntado para
        # borrarlo al abrir Jayth, aunque siguiera siendo el que se usa
        dest = os.path.join(home, "env.anterior-%s" % (old_ver or time.strftime("%Y%m%d")))
        shutil.rmtree(dest, ignore_errors=True)
    try:
        if dest:
            os.rename(cur, dest)
        os.rename(new, cur)
    except OSError:
        if dest and not os.path.isdir(cur) and os.path.isdir(dest):
            os.rename(dest, cur)
        shutil.rmtree(new, ignore_errors=True)
        raise RuntimeError(tr("El entorno está en uso: inténtalo de nuevo cuando Jayth no esté dictando ni leyendo."))
    _VER_CACHE.clear()
    if keep == "ultima" and dest:
        remove_path(dest)
    elif keep == "anterior":
        for p in env_previous(home)[1:]:
            remove_path(p["path"])
    try:
        run([uv, "cache", "clean"], "cache")
    except RuntimeError:
        pass
    return env_version(home, pkg) or version


# ---------------------------------------------------------------- la lista de componentes
def mode(cid, cfg=None):
    cfg = _cfg(cfg)
    m = (cfg.get("comp_modes") or {}).get(cid) or cfg.get("comp_mode") or "avisar"
    if cid == "texto" and m == "auto":
        m = "avisar"                                     # los modelos de texto nuevos solo se avisan
    return m if m in MODES else "avisar"


def components(cfg=None):
    """Lo instalado en este equipo: [{id, area, kind, name, version, size, prev: [...], note}]. No usa internet."""
    from . import imagegen, i18n
    cfg = _cfg(cfg)
    out = []
    exe = cfg.get("llama_exe") or ""
    if exe and os.path.isfile(exe):
        own = _own_engine(cfg)
        vs = [] if own else llama_versions(cfg)
        b, cu, _ = _llama_suffix(cfg)
        out.append({"id": "motor", "area": "motor", "kind": "engine", "name": tr("Motor de texto, voz y memoria (llama.cpp)"),
                    "version": cfg.get("llama_tag") if not own else tr("tu propia compilación"),
                    "size": dir_size(_llama_current_dir(cfg)) if not own else 0,
                    "prev": [v for v in vs if not v["current"]], "own": own,
                    "note": tr("Jayth no cambia un motor propio: actualízalo tú o elige el de Jayth en el asistente.") if own else
                    "%s%s" % (b.upper(), (" " + cu) if cu else "")})
    sv = sd_versions(cfg)
    if sv and sv[0]["current"]:
        out.append({"id": "motor_imagen", "area": "motor", "kind": "engine", "name": tr("Motor de imágenes (stable-diffusion.cpp)"),
                    "version": sv[0]["version"] or "?", "size": dir_size(sv[0]["path"]), "prev": sv[1:], "own": False,
                    "note": (imagegen.backend(cfg) or "").upper()})
    for area, label in (("imagen", tr("Modelo de imágenes")), ("voz", tr("Modelo de voz")), ("musica", tr("Modelo de música")),
                        ("memoria", tr("Modelo de la memoria"))):
        groups = {}
        for e in entries(area):
            if is_installed(area, e["id"], cfg):
                fam = lineage(area, e["id"])
                groups.setdefault(fam[0], fam)
        act = active(area, cfg)
        for root, fam in groups.items():
            inst = [x for x in fam if is_installed(area, x, cfg)]
            cur = act if act in inst else inst[-1]
            byid = _by_id(area)
            e = byid[cur]
            out.append({"id": "%s:%s" % (area, root), "area": area, "kind": "model", "name": "%s · %s" % (label, e["name"]),
                        "version": e["name"], "size": _size(area, e), "current_id": cur, "family": fam,
                        "prev": [{"version": byid[x]["name"], "path": x, "current": False, "id": x} for x in reversed(inst) if x != cur],
                        "note": e.get("license", "")})
    # dictado: una sola fila con el modelo en uso; los otros descargados cuentan como anteriores (se pueden borrar)
    from . import voice
    inst = [k for k in voice.DICT_MODELS if voice.model_ready(k)]
    if inst:
        cur = active("dictado", cfg)
        cur = cur if cur in inst else inst[-1]
        e = voice.DICT_MODELS[cur]
        out.append({"id": "dictado", "area": "dictado", "kind": "model", "name": "%s · %s" % (tr("Modelo del dictado"), e["name"]),
                    "version": e["name"], "size": _size("dictado", dict(e, id=cur)), "current_id": cur,
                    "family": lineage("dictado", cur),
                    "prev": [{"version": voice.DICT_MODELS[x]["name"], "path": x, "current": False, "id": x} for x in inst if x != cur],
                    "note": "Whisper"})
    for key, home, pkgs, pkg, module, label in envs():
        v = env_version(home, pkg)
        if v:
            out.append({"id": "py:" + key, "area": "python", "kind": "env", "name": label, "version": v,
                        "size": dir_size(os.path.join(home, "env")), "prev": env_previous(home), "home": home,
                        "packages": pkgs, "pkg": pkg, "module": module, "note": ""})
    models = cfg.get("models") or []
    if models:
        from . import core
        m = core.active_model(cfg) or models[0]
        out.append({"id": "texto", "area": "texto", "kind": "text", "name": tr("Modelos de texto"),
                    "version": core.model_title(m),
                    "size": 0, "prev": [], "note": tr("Se avisa cuando sale una versión nueva de la misma familia y tamaño.")})
    for c in out:
        c["mode"] = mode(c["id"], cfg)
    return out


def latest(c, cfg=None):
    """Lo más nuevo disponible para un componente (usa internet): {version, size, ...} o None si ya está al día."""
    from . import imagegen, provision as P, updater
    cfg = _cfg(cfg)
    if c["id"] == "motor":
        if c.get("own"):
            return None
        b, cu, _ = _llama_suffix(cfg)
        pats = P.llama_patterns(b, cu)
        avoid = set(CAT.get("motores", {}).get("llama.cpp", {}).get("evitar", [])) | set((cfg.get("comp_bad") or {}).get("motor", []))
        rel = pick_release(_gh_releases("ggml-org/llama.cpp"), pats or [], cfg.get("llama_tag") or "", avoid) if pats else None
        return rel and dict(rel, version=rel["tag"])
    if c["id"] == "motor_imagen":
        b = imagegen.backend(cfg)
        avoid = set(CAT.get("motores", {}).get("stable-diffusion.cpp", {}).get("evitar", [])) | \
            set((cfg.get("comp_bad") or {}).get("motor_imagen", []))
        rel = pick_release(_gh_releases(imagegen.REPO), imagegen.PATTERNS.get(b) or [], c["version"], avoid)
        return rel and dict(rel, version=rel["tag"])
    if c["kind"] == "model":
        area = c["area"]
        new = c["family"][-1]
        if new == c["current_id"]:
            return None
        e = _by_id(area)[new]
        return {"version": e["name"], "to": new, "size": _missing_bytes(area, e, cfg), "license": e.get("license", "")}
    if c["kind"] == "env":
        pin = CAT.get("paquetes", {}).get(c["pkg"])
        if pin and vtuple(pin) > vtuple(c["version"]):
            return {"version": pin, "size": 0}
        return None
    if c["kind"] == "text":
        news = updater.check_models(cfg.get("models") or [], set())
        return {"version": news[0]["title"], "repo": news[0]["repo"], "size": 0, "for": news[0]["for"]} if news else None
    return None


def check(cfg=None):
    """Busca versiones nuevas de todo (usa internet). Devuelve la lista de componentes con «update» (o None) y
    «error» si no se pudo comprobar alguno."""
    try:
        fetch()
    except Exception:
        pass                                             # sin catálogo nuevo: el guardado y lo que trae esta versión
    cleanup()
    out = components(cfg)
    for c in out:
        try:
            c["update"] = latest(c, cfg)
            c["error"] = ""
        except Exception as e:
            c["update"], c["error"] = None, str(e)[:200]
        LAST[c["id"]] = c["update"]
    _save({"comp_checked": time.time()})
    return out


def due(cfg=None):
    """¿Toca buscar solo? (cada CHECK_DAYS días, salvo que todo esté en «manual»)"""
    cfg = _cfg(cfg)
    if cfg.get("comp_mode") == "manual" and not any(m != "manual" for m in (cfg.get("comp_modes") or {}).values()):
        return False
    return time.time() - float(cfg.get("comp_checked") or 0) > CHECK_DAYS * 86400


# ---------------------------------------------------------------- actualizar, volver atrás y liberar espacio
def _note_last(cid, frm, to, path=""):
    _edit("comp_last", lambda last: dict(last or {}, **{cid: {"from": frm, "to": to, "path": path, "at": time.time()}}))


def _mark_bad(cid, tag):
    """Una versión que no arranca aquí: no se vuelve a ofrecer (con el modo automático se bajaría otra vez cada semana)."""
    if tag:
        _edit("comp_bad", lambda bad: dict(bad or {}, **{cid: ([t for t in (bad or {}).get(cid) or [] if t != tag] + [tag])[-20:]}))


def _apply_keep(c, keep_path=""):
    """Tras actualizar: borra las versiones anteriores según lo elegido. Devuelve los bytes liberados."""
    keep = _cfg().get("comp_keep") or "anterior"
    if keep == "todas":
        return 0
    c2 = next((x for x in components() if x["id"] == c["id"]), None)
    if c2 is None:
        return 0
    prev = c2["prev"]
    if keep == "anterior":
        prev = [p for p in prev if p.get("path") != keep_path and p.get("id") != keep_path]
    return purge(c2, prev)


def update(c, progress=None, stop=None):
    """Instala la versión nueva de un componente (la que dio latest) y pasa a usarla. Devuelve un texto para el usuario.
    Si algo falla, lo que funcionaba sigue igual."""
    from . import core, imagegen, provision as P
    pr = progress or (lambda d, t, ph: None)
    up = c.get("update") or latest(c)
    if not up:
        return tr("%s ya está al día.") % c["name"]
    with _busy(c["id"]):
        cfg = _cfg()
        if c["id"] == "motor":
            b, cu, _ = _llama_suffix(cfg)
            old_tag, old_exe = cfg.get("llama_tag") or "", cfg.get("llama_exe") or ""
            exe, tag = P.install_llama(b, cu, pr, stop, rel=up)
            if not _runs(exe, ["--version"]):
                remove_path(_llama_current_dir(dict(cfg, llama_exe=exe)))
                _mark_bad("motor", tag)
                raise RuntimeError(tr("La versión %s del motor no arranca en este equipo: sigues con la %s.") % (tag, old_tag))
            core.engine_installed(exe, tag, b, cu)
            _note_last("motor", old_tag, tag, old_exe)
            _apply_keep(c, _llama_current_dir(dict(cfg, llama_exe=old_exe)))
            return tr("Motor actualizado a %s. Se usará al volver a encender el modelo.") % tag
        if c["id"] == "motor_imagen":
            b = imagegen.backend(cfg)
            old = imagegen.stamp_engine(b)
            # el que funciona se guarda siempre hasta comprobar que el nuevo arranca; _apply_keep lo borra si toca
            imagegen.install_engine(b, pr, stop, rel=up, keep=True)
            if not _runs(imagegen.engine_exe(cfg), ["--help"]):
                _swap_image_engine(b, old)
                remove_path(os.path.join(os.path.dirname(imagegen.engine_dir(b)), "_anteriores", "%s-%s" % (b, up["tag"])))
                _mark_bad("motor_imagen", up["tag"])
                raise RuntimeError(tr("La versión %s del generador de imágenes no arranca en este equipo: sigues con la %s.") % (up["tag"], old))
            _note_last("motor_imagen", old, up["tag"])
            _apply_keep(c, os.path.join(os.path.dirname(imagegen.engine_dir(b)), "_anteriores", "%s-%s" % (b, old)))
            return tr("Generador de imágenes actualizado a %s.") % up["tag"]
        if c["kind"] == "model":
            area, new, old = c["area"], up["to"], c["current_id"]
            e = _by_id(area)[new]
            _download(area, e, pr, stop)
            _use(area, new, old)
            _note_last(c["id"], old, new)
            _apply_keep(c, old)
            return tr("%s: ahora se usa %s.") % (c["name"].split(" · ")[0], e["name"])
        if c["kind"] == "env":
            v = _rebuild_env(c["home"], c["packages"], c["pkg"], c["module"], up["version"], pr, stop)
            _note_last(c["id"], c["version"], v)
            return tr("%s actualizado a %s.") % (c["name"], v)
    raise RuntimeError(tr("Este componente se actualiza desde su propia sección."))


def _swap_image_engine(b, version):
    """Pone en uso una versión guardada del motor de imágenes y guarda la que había."""
    from . import imagegen
    cur, old_dir = imagegen.engine_dir(b), os.path.join(os.path.dirname(imagegen.engine_dir(b)), "_anteriores")
    src = os.path.join(old_dir, "%s-%s" % (b, version))
    if not version or not os.path.isdir(src):
        raise RuntimeError(tr("Esa versión ya no está en este equipo."))
    parked = os.path.join(old_dir, "%s-%s" % (b, imagegen.stamp_engine(b)))
    if os.path.isdir(parked) and _norm(parked) != _norm(src):
        remove_path(parked)
    if os.path.isdir(cur):
        os.rename(cur, parked)
    try:
        os.rename(src, cur)
    except OSError:
        if os.path.isdir(parked) and not os.path.isdir(cur):
            os.rename(parked, cur)                       # no se quedan sin motor: vuelve el que había
        raise
    _unpend(src, cur)


def rollback(c, version):
    """Vuelve a una versión anterior que se conservó. El componente queda en «manual» para que no se actualice solo
    otra vez (lo cambias cuando quieras)."""
    from . import core, imagegen, provision as P
    with _busy(c["id"], wait=False):
        cfg = _cfg()
        if c["id"] == "motor":
            v = next((x for x in llama_versions(cfg) if x["version"] == version), None)
            exe = P.find_server(v["path"]) if v else ""
            if not exe:
                raise RuntimeError(tr("Esa versión ya no está en este equipo."))
            b, cu, _ = _llama_suffix(cfg)
            core.engine_installed(exe, version, b, cu)
            _unpend(v["path"], exe)
        elif c["id"] == "motor_imagen":
            _swap_image_engine(imagegen.backend(cfg), version)
        elif c["kind"] == "model":
            mid = version
            if not is_installed(c["area"], mid, cfg):
                raise RuntimeError(tr("Esa versión ya no está en este equipo."))
            _use_explicit(c["area"], mid)
            _unpend(*_model_paths(c["area"], mid, cfg))
        elif c["kind"] == "env":
            home = c["home"]
            src = next((p["path"] for p in env_previous(home) if p["version"] == version), None)
            if not src:
                raise RuntimeError(tr("Esa versión ya no está en este equipo."))
            from . import voice
            voice.KOKORO.close()
            voice.DICTATION.close()
            cur = os.path.join(home, "env")
            parked = os.path.join(home, "env.anterior-%s" % (c["version"] or "x"))
            if os.path.isdir(parked) and _norm(parked) != _norm(src):
                remove_path(parked)
            try:
                os.rename(cur, parked)
                os.rename(src, cur)
            except OSError:
                if os.path.isdir(parked) and not os.path.isdir(cur):
                    os.rename(parked, cur)
                raise RuntimeError(tr("El entorno está en uso: inténtalo de nuevo cuando Jayth no esté dictando ni leyendo."))
            _unpend(src, cur)
            _VER_CACHE.clear()
        _edit("comp_modes", lambda m: dict(m or {}, **{c["id"]: "manual"}))
    return tr("%s: de nuevo en %s. No se actualizará solo hasta que lo cambies.") % (c["name"], version if c["kind"] != "model"
                                                                                       else _by_id(c["area"])[version]["name"])


def _model_paths(area, mid, cfg):
    from . import imagegen, voces, musica, conocimiento
    e = _by_id(area).get(mid) or {}
    if area == "imagen":
        return [imagegen.file_path(cfg, e, f) for f in e.get("files") or []]
    if area in ("voz", "musica"):
        return (voces if area == "voz" else musica).model_files(mid, cfg)
    if area == "dictado":
        from . import voice
        return [voice.model_dir(mid)]
    return [conocimiento.entry_path(e, cfg)] if e else []


def _use_explicit(area, mid):
    from . import voces
    if area == "imagen":
        _save({"image_model": mid})
    elif area == "voz":
        _save({"tts_llama_model": mid})
        voces.LLAMA.release()
    elif area == "musica":
        _save({"music_model": mid})
    elif area == "dictado":
        _save({"voice_model": mid})
    else:
        _save({"knowledge_model": mid})
        _reindex()


def purge(c, which=None):
    """Borra versiones anteriores de un componente (todas o las indicadas). Devuelve los bytes liberados."""
    freed = 0
    for p in (c.get("prev") if which is None else which) or []:
        if p.get("current"):
            continue
        if c["kind"] == "model":
            freed += _remove_model(c["area"], p["id"])
        else:
            freed += remove_path(p["path"])
    return freed


def engine_failed():
    """El modelo no arrancó. Si el motor se actualizó hace poco y se conserva el anterior, se vuelve a él, se marca la
    versión nueva para no ofrecerla otra vez y se devuelve la versión recuperada (o None)."""
    from . import core
    cfg = _cfg()
    last = (cfg.get("comp_last") or {}).get("motor")
    if not last or time.time() - last.get("at", 0) > ROLLBACK_DAYS * 86400 or cfg.get("llama_tag") != last.get("to"):
        return None
    exe = last.get("path") or ""
    if not os.path.isfile(exe):
        return None
    b, cu, _ = _llama_suffix(cfg)
    core.engine_installed(exe, last["from"], b, cu)
    _unpend(exe, _llama_current_dir(dict(cfg, llama_exe=exe)))
    _mark_bad("motor", last["to"])
    _edit("comp_last", lambda lst: {k: v for k, v in (lst or {}).items() if k != "motor"})
    return last["from"]


# ---------------------------------------------------------------- cola de actualizaciones en segundo plano
STATE = {"id": "", "d": 0, "t": 0, "ph": "", "queue": []}     # la que está en curso (Ajustes muestra su progreso)
LISTENERS = []                   # f(componente, mensaje, error) al terminar cada una (en el hilo de trabajo)
_QLOCK = threading.Lock()


def start_update(c):
    """Pone en cola la actualización de un componente (una a la vez, en segundo plano). False si ya estaba."""
    with _QLOCK:
        if STATE["id"] == c["id"] or any(q["id"] == c["id"] for q in STATE["queue"]):
            return False
        STATE["queue"].append(c)
        if STATE["id"]:
            return True
        STATE["id"] = c["id"]
    threading.Thread(target=_runner, daemon=True).start()
    return True


def _runner():
    while True:
        with _QLOCK:
            if not STATE["queue"]:
                STATE.update(id="", d=0, t=0, ph="")
                return
            c = STATE["queue"].pop(0)
            STATE.update(id=c["id"], d=0, t=0, ph="")
        msg, err = "", ""
        try:
            msg = update(c, lambda d, t, ph: STATE.update(d=d, t=t, ph=ph))
            LAST[c["id"]] = None
        except Exception as e:
            err = str(e) or e.__class__.__name__
        for f in list(LISTENERS):
            try:
                f(c, msg, err)
            except Exception:
                pass
