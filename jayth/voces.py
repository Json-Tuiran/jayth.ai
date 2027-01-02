# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Modelos de voz de llama.cpp y voces propias.

El mismo motor que ejecuta los modelos de texto (llama-server) genera voz con modelos GGUF de voz: Jayth lo arranca
aparte, en su propio puerto, cuando hace falta leer, y lo deja cargado mientras está abierto.

- Modelos (VOICE_MODELS), de licencia libre y descargados de Hugging Face con su huella SHA-256:
  - ZONOS3 Mini (Zyphra, Apache-2.0): voces predefinidas (mujer y hombre en la mayoría de idiomas) y clonación desde un
    audio. Rápido también sin tarjeta gráfica (100 millones de parámetros activos).
  - Qwen3-TTS (Alibaba, Apache-2.0): solo clona, en 10 idiomas; mantiene bien el tono de una frase a otra, pero es lento.
  - VoxCPM2 (OpenBMB, Apache-2.0): además diseña una voz nueva a partir de una descripción («una mujer joven, cálida»).
- Mis voces: un audio de 10 s a 3 min (grabado en Jayth o de un archivo) que los modelos con clonación imitan; o una voz
  diseñada con VoxCPM2, guardada como su propio audio. Están en data/voces/<id>/ (voz.wav + voz.json).
- Servidor por API: cualquier servicio compatible con la API de voz de OpenAI (/v1/audio/speech), por ejemplo un
  llama-server en otro equipo de la oficina. Si admite clonación (llama-server la admite), también lee con Mis voces.
"""
import os, re, json, time, wave, base64, socket, shutil, contextlib, threading, subprocess
import http.client, selectors, urllib.request, urllib.error
from . import paths, osys
from .i18n import tr

# voces predefinidas de ZONOS3 (nombre del archivo de la voz en el modelo → nombre visible, idioma, tipo)
_ZV = ("Ximena_es_F_1", "Rodrigo_es_M_1", "Savannah_en-American_F_1", "Wyatt_en-American_M_1", "Imogen_en-British_F_1",
       "Rupert_en-British_M_1", "Cillian_en-Irish_M_1", "Thaddeus_en-announcervoice_M_1", "Leonor_pt_F_1", "Thiago_pt_M_1",
       "Gaspard_fr_M_1", "Liesel_de_F_1", "Wolfgang_de_M_1", "Ginevra_it_F_1", "Lorenzo_it_M_1",
       "Meilin_zh-energetic_F_1", "Haoran_zh-energetic_M_1", "Jett_en-energetic_M_1", "Willow_en-asrm_F_1",
       "Sakura_en-anime_F_1", "Morgana_en-witch_F_1")
VOICE_MODELS = {
    "zonos3": {"name": "ZONOS3 Mini (Zyphra)", "repo": "ggml-org/ZONOS3-Mini-GGUF", "license": "Apache-2.0",
               "files": (("ZONOS3-Mini-Q8_0.gguf", 854726208, "60568efc88e2f9231f4f5c061e246421f575986642d72ab9ae68f77d6cf76be4"),
                         ("mmproj-ZONOS3-Mini-F32.gguf", 1142502880, "aeeb92325b4b6927bef656390b78e1246148065f947d8b59c2663557a809414d")),
               "clone": True, "design": False, "speed": True, "loudness": True, "voices": _ZV,
               "about": tr("Voces naturales en 23 idiomas (mujer y hombre en la mayoría) y clonación desde un audio. Va "
                           "bien también sin tarjeta gráfica.")},
    "qwen3tts": {"name": "Qwen3-TTS (Alibaba)", "repo": "ggml-org/Qwen3-TTS-12Hz-1.7B-Base-GGUF", "license": "Apache-2.0",
                 "files": (("Qwen3-TTS-12Hz-1.7B-Base-Q8_0.gguf", 1847874400, "ac7931aeb2e7aad1a6ed6602d353a5679c9d096b18ce8204ac730a8408d572e1"),
                           ("mmproj-Qwen3-TTS-12Hz-1.7B-Base-bf16.gguf", 669081472, "b9503e95e44705739cf82c15ce909b040b96a31ad79d02cf4dc5e1484399265d")),
                 "clone": True, "design": False, "speed": False, "voices": (),
                 "ctx": 4096,                   # da para 5 min por petición; con el suyo (32768) reserva 3 GB de más
                 "about": tr("Solo clona: necesita una voz de Mis voces, y la lee en 10 idiomas. Sin tarjeta gráfica tarda "
                             "varias veces lo que dura el audio: mejor para crear audios y vídeos.")},
    "voxcpm2": {"name": "VoxCPM2 (OpenBMB)", "repo": "ggml-org/VoxCPM2-GGUF", "license": "Apache-2.0",
                "files": (("VoxCPM2-Q8_0.gguf", 1565764064, "b09cd3afab454f23922632fd474aa0d5d667e128e8bf36e81e77ec7e71fac64b"),
                          ("mmproj-VoxCPM2-BF16.gguf", 2007741504, "2d0be367461d11e12a8544487491936a8f1d61d70d5313bb25dd50a4693be2ee")),
                "clone": True, "design": True, "speed": False, "voices": (),
                "about": tr("Diseña voces nuevas a partir de una descripción y también clona; audio de 48 kHz. Más "
                            "pesado: va mejor con tarjeta gráfica.")},
}
VOICE_DIR = os.path.join(paths.DATA, "voces")
LOG = os.path.join(paths.RUNTIME_DIR, "voz_llama.log")
_VRE = re.compile(r"^([^_]+)_([a-z]{2})(?:-([^_]+))?_([MF])_\d+$")


def parse_voice(vid):
    """«Ximena_es_F_1» → {id, name: Ximena, lang: es, gender: f, style: ''}."""
    m = _VRE.match(vid or "")
    if not m:
        return {"id": vid, "name": vid, "lang": "", "gender": "", "style": ""}
    return {"id": vid, "name": m.group(1), "lang": m.group(2), "gender": m.group(4).lower(), "style": m.group(3) or ""}


def model_voices(mid, lang=None):
    """Voces predefinidas de un modelo (todas o las de un idioma)."""
    vs = [parse_voice(v) for v in VOICE_MODELS.get(mid, {}).get("voices", ())]
    return [v for v in vs if lang is None or v["lang"] == lang]


# ---------------------------------------------------------------- archivos de los modelos
def model_dir(mid, cfg=None):
    from . import core
    return os.path.join(core.models_dir(cfg), VOICE_MODELS[mid]["repo"].replace("/", "__"))


def model_files(mid, cfg=None):
    d = model_dir(mid, cfg)
    return [os.path.join(d, f[0]) for f in VOICE_MODELS[mid]["files"]]


def model_ready(mid, cfg=None):
    if mid not in VOICE_MODELS:
        return False
    return all(os.path.isfile(p) and os.path.getsize(p) == f[1] for p, f in zip(model_files(mid, cfg), VOICE_MODELS[mid]["files"]))


def model_size(mid):
    return sum(f[1] for f in VOICE_MODELS[mid]["files"])


def download_model(mid, progress=None, stop=None, cfg=None):
    """Descarga (o reanuda) los archivos del modelo, comprobando su huella SHA-256."""
    from .provision import download
    m = VOICE_MODELS[mid]
    total, base = model_size(mid), 0
    pr = progress or (lambda *a: None)
    for (name, size, sha), dest in zip(m["files"], model_files(mid, cfg)):
        url = "https://huggingface.co/%s/resolve/main/%s" % (m["repo"], name)
        download(url, dest, size, sha, lambda d, t, ph, b=base: pr(b + d, total, ph), stop)
        base += size
    if not model_ready(mid, cfg):
        raise RuntimeError(tr("La descarga del modelo de voz no se completó."))


def engine_exe(cfg=None):
    """llama-server con el que se ejecutan los modelos de voz ('' si Jayth aún no tiene motor)."""
    from . import core
    cfg = cfg or core.SET.snapshot()
    exe = cfg.get("llama_exe") or ""
    return exe if os.path.isfile(exe) else ""


# ---------------------------------------------------------------- mis voces
def _slug(name):
    import unicodedata
    plano = "".join(c for c in unicodedata.normalize("NFKD", (name or "").lower()) if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "-", plano).strip("-")[:40] or "voz"
    return s + "-" + time.strftime("%Y%m%d%H%M%S")


def user_voices():
    """Las voces propias: [{id, name, lang, gender, source (audio|diseño), description, path}], las más nuevas primero."""
    out = []
    if not os.path.isdir(VOICE_DIR):
        return out
    for d in os.listdir(VOICE_DIR):
        meta, wav = os.path.join(VOICE_DIR, d, "voz.json"), os.path.join(VOICE_DIR, d, "voz.wav")
        if not (os.path.isfile(meta) and os.path.isfile(wav)):
            continue
        try:
            with open(meta, encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        out.append(dict(m, id=d, path=wav))
    return sorted(out, key=lambda v: v.get("created", 0), reverse=True)


def _read_mono(path):
    """WAV de 16 bits → (muestras mono, frecuencia)."""
    import array as _array
    with wave.open(path, "rb") as w:
        ch, rate, sw, n = w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()
        if sw != 2:
            raise RuntimeError(tr("formato de audio no admitido"))
        a = _array.array("h", w.readframes(n))
    if ch > 1:
        a = _array.array("h", (sum(a[i:i + ch]) // ch for i in range(0, len(a), ch)))
    return a, rate


def _frames_db(a, rate, ms=20):
    import math
    win = max(1, int(rate * ms / 1000))
    out = []
    for i in range(0, len(a) - win + 1, win):
        seg = a[i:i + win]
        e = sum(x * x for x in seg[::2]) / max(1, len(seg[::2]))
        out.append(10 * math.log10(e / 32767.0 ** 2 + 1e-12))
    return out, win


def analyze_voice(path):
    """¿Sirve esta grabación para crear una voz? Mide la voz útil (sin silencios), su volumen, si se satura y el ruido
    de fondo, y da consejos concretos. Devuelve {seconds, voiced, level_db, snr_db, clipped, good, notes}."""
    a, rate = _read_mono(path)
    secs = len(a) / float(rate or 1)
    fr, win = _frames_db(a, rate)
    if not fr:
        return {"seconds": secs, "voiced": 0.0, "level_db": -90.0, "snr_db": 0.0, "clipped": 0.0, "good": False,
                "notes": [tr("No se oye nada en la grabación: revisa el micrófono.")]}
    srt = sorted(fr)
    noise, speech = srt[len(srt) // 10], srt[int(len(srt) * 0.9)]
    snr = speech - noise
    gap = max(3.0, min(10.0, snr / 2))                 # con mucho ruido, la voz apenas destaca: umbral más bajo
    voiced = sum(1 for x in fr if x > noise + gap and x > -60) * win / float(rate)
    clipped = sum(1 for x in a[::2] if abs(x) >= 32000) / max(1, len(a[::2]))
    notes = []
    if voiced < 8 and snr >= 12:
        notes.append(tr("Hay poca voz (%d s): para que se parezca más a ti, graba de 15 a 30 segundos hablando.") % round(voiced))
    if speech < -33:
        notes.append(tr("Se oye baja: acércate al micrófono o habla un poco más fuerte (Jayth la sube, pero con ella "
                        "sube también el ruido)."))
    if clipped > 0.002:
        notes.append(tr("Está saturada (se oye rota en los momentos fuertes): aléjate un poco del micrófono."))
    if snr < 18:
        notes.append(tr("Hay ruido de fondo: graba en un sitio más silencioso para que tu voz salga limpia."))
    good = not notes
    if good:
        notes.append(tr("Buena grabación: %d s de voz, volumen correcto y poco ruido.") % round(voiced))
    return {"seconds": round(secs, 1), "voiced": round(voiced, 1), "level_db": round(speech, 1),
            "snr_db": round(speech - noise, 1), "clipped": round(clipped, 4), "good": good, "notes": notes}


def _pitch(a, rate, hop=0.04):
    """El tono de la voz (Hz; 0 donde no hay) cada `hop` segundos, por autocorrelación: sin numpy, que Jayth no lleva."""
    from operator import mul
    from itertools import accumulate
    d = max(1, int(rate // 5000))                            # a unos 5 kHz sobra para medir entre 70 y 400 Hz
    s, fs = [sum(a[i:i + d]) / d for i in range(0, len(a) - d + 1, d)], rate / float(d)
    win, lo, hi, step = int(fs * 0.035), int(fs / 400), int(fs / 70), max(1, int(fs * hop))
    e = list(accumulate(map(mul, s, s), initial=0.0))        # energía acumulada: la de cada ventana es una resta
    out = []
    for i in range(0, max(1, len(s) - win - hi), step):
        w, e0 = s[i:i + win], e[min(len(s), i + win)] - e[i]
        if e0 < win * 120.0 ** 2:                            # casi en silencio
            out.append(0.0)
            continue
        r = [sum(map(mul, w, s[i + lag:i + lag + win])) / ((e0 * (e[i + lag + win] - e[i + lag] + 1.0)) ** 0.5)
             for lag in range(lo, hi + 1)]
        top = max(r)
        # el primer máximo casi tan alto como el mayor: así no se confunde con la octava de abajo
        out.append(0.0 if top < 0.6 else fs / (lo + next(
            j for j in range(len(r)) if r[j] > 0.9 * top and (j + 1 == len(r) or r[j] >= r[j + 1]))))
    return out


_TONE = {}                                 # {(audio, fecha, tamaño): tono medio en Hz}


def voice_tone(path):
    """El tono medio (Hz) de quien habla en un WAV de 16 bits; 0 si no se puede medir."""
    import array, sys, wave
    try:
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
        if key in _TONE:
            return _TONE[key]
        with wave.open(path, "rb") as w:
            if w.getsampwidth() != 2:
                return 0.0
            a, ch, rate = array.array("h", w.readframes(w.getnframes())), w.getnchannels(), w.getframerate()
        if sys.byteorder == "big":
            a.byteswap()
        a = a[::ch] if ch > 1 else a
        sel = sorted(x for x in _pitch(a, rate, 0.04 if len(a) < 12 * rate else 0.12) if x)
    except Exception:
        return 0.0
    if len(_TONE) > 200:
        _TONE.clear()
    _TONE[key] = sel[len(sel) // 2] if len(sel) >= 8 else 0.0
    return _TONE[key]


def tone_off(path, ref):
    """Cuántos semitonos se aparta el tono de una frase clonada del de la grabación (None si no se puede medir)."""
    import math
    a, b = voice_tone(path), voice_tone(ref)
    return abs(12 * math.log2(a / b)) if a and b else None


def _lively(a, rate, starts, seconds):
    """De los arranques `starts` (muestras), el del trozo de `seconds` con más entonación: el que más recorre el tono de
    la voz, sin huecos ni golpes de micrófono. Un modelo que clona imita el trozo que oye: si es plano, lee plano."""
    import math
    hop, n = (0.04 if len(a) < 60 * rate else 0.08), int(seconds * rate)
    f0 = _pitch(a, rate, hop)
    sel = sorted(x for x in f0 if x)
    if len(sel) < 25 or len(a) <= n * 1.15:
        return 0
    med = sel[len(sel) // 2]
    best = (-1.0, 0)
    for st in starts:
        if st + n * 0.95 > len(a):
            break
        v = f0[int(st / rate / hop):int((st + n) / rate / hop)]
        t = sorted(12 * math.log(x / med, 2) for x in v if x and abs(12 * math.log(x / med, 2)) < 14)
        if len(t) < 0.3 * len(v):
            continue
        rng = t[int(len(t) * 0.92)] - t[int(len(t) * 0.08)]
        hot = sum(1 for x in a[st:st + n:7] if abs(x) >= 32000) / (n / 7.0)
        sc = min(rng, 14.0) * (0.5 + len(t) / float(len(v))) - 400 * hot
        if sc > best[0]:
            best = (sc, st)
    return best[1]


REC_MAX = 180              # segundos de grabación que se guardan: de ahí sale el trozo con más entonación
REF_PAUSE = 0.3            # las pausas de la copia para clonar, como mucho: cortas (cada segundo cuesta), pero de hablar


def prepare_ref(src, dest, max_s=25.0):
    """Copia limpia de la grabación para los modelos que clonan: sin zumbido grave ni soplidos del micrófono (dos pasos
    altos, por debajo del tono de esa voz), con pausas de REF_PAUSE como mucho, a un volumen normal (unos -20 dBFS, sin
    pasar de -1 dBFS) y, si la grabación da para más de `max_s` segundos, el trozo con más entonación y no el primero."""
    import array as _array, math
    a, rate = _read_mono(src)
    sel = sorted(x for x in _pitch(a[:int(20 * rate)], rate) if x)
    cut = min(110.0, max(70.0, 0.75 * sel[len(sel) // 10])) if sel else 70.0
    k = math.exp(-2 * math.pi * cut / rate)
    y, px, py, qx, qy = [0.0] * len(a), 0.0, 0.0, 0.0, 0.0
    for i, x in enumerate(a):
        py = k * (py + x - px)
        px = x
        qy = k * (qy + py - qx)
        qx = py
        y[i] = qy
    fr, win = _frames_db(_array.array("h", (int(max(-32767, min(32767, v))) for v in y)), rate)
    if not fr:
        raise RuntimeError(tr("No se oye nada en la grabación: revisa el micrófono."))
    srt = sorted(fr)
    noise = srt[len(srt) // 10]
    thr = max(noise + 8, -60)
    keep, quiet, starts = [], 0, [0]
    for j, e in enumerate(fr):
        if e >= thr:
            if quiet * win >= 0.2 * rate:                    # empieza a hablar después de una pausa: buen sitio para cortar
                starts.append(max(0, len(keep) - 2) * win)
            quiet = 0
            keep.append(j)
        else:
            quiet += 1
            if quiet <= int(REF_PAUSE * rate / win):
                keep.append(j)
    out = []
    for j in keep:
        out.extend(y[j * win:(j + 1) * win])
    n = int(max_s * rate)
    if len(out) > n:
        st = _lively(out, rate, starts, max_s)
        out = out[st:st + n]
    voiced = [v for v in out[::3] if abs(v) > 300] or out[::3] or [1.0]
    rms = (sum(v * v for v in voiced) / len(voiced)) ** 0.5
    peak = max(abs(v) for v in out) if out else 1.0
    g = min(3277.0 / max(rms, 1.0), 29000.0 / max(peak, 1.0), 10.0)
    pcm = _array.array("h", (int(max(-32767, min(32767, v * g))) for v in out))
    with wave.open(dest, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return dest


# Una voz propia: el modelo analiza los segundos de grabación que se le mandan en CADA petición, y tarda según el
# equipo (medido en un i5 sin gráfica: ~0,9 s por cada segundo de voz; con gráfica, una fracción). Cuántos segundos
# mandar sale de medirlo en cada equipo: los que quepan en CLONE_BUDGET de análisis, entre CLONE_MIN y CLONE_MAX (más
# segundos, más parecido). Mientras no se ha medido: 8 s sin gráfica, 20 con ella.
CLONE_BUDGET, CLONE_MIN, CLONE_MAX = 7.0, 6, 25


def _cost_key(cfg, mid):
    return "%s|%s" % (mid, cfg.get("backend") or "cpu")


def clone_cost(cfg, mid="zonos3"):
    """Segundos que tarda este equipo en analizar 1 s de una voz propia con ese modelo (None si aún no se midió)."""
    return (cfg.get("clone_cost") or {}).get(_cost_key(cfg, mid))


def clone_seconds(cfg, mid="zonos3"):
    c = clone_cost(cfg, mid)
    if c is None:
        return 8 if (cfg.get("backend") or "cpu") == "cpu" else 20
    return int(max(CLONE_MIN, min(CLONE_MAX, CLONE_BUDGET / max(c, 0.01))))


def clone_overhead(cfg, mid="zonos3"):
    """Lo que tardará cada petición en analizar la voz propia (segundos; estimado si aún no se midió)."""
    c = clone_cost(cfg, mid)
    secs = clone_seconds(cfg, mid)
    return secs * (c if c is not None else (0.9 if (cfg.get("backend") or "cpu") == "cpu" else 0.1))


_REF_LOCK = threading.Lock()


def clone_ref(v, seconds=8):
    """El audio que se manda al modelo para clonar una voz propia: `seconds` de su copia limpia (se prepara la primera
    vez, también para las voces creadas antes) o, si no se puede, la grabación tal cual."""
    if not v:
        return ""
    seconds = int(seconds)
    ref = os.path.join(os.path.dirname(v["path"]), "voz_ref_%02d.wav" % seconds)     # (voz_clon_*: las de antes de la 0.16)
    with _REF_LOCK:                                  # (al crear la voz se prepara en otro hilo: quien la use espera a que esté)
        if not os.path.isfile(ref) or os.path.getmtime(ref) < os.path.getmtime(v["path"]):
            try:
                prepare_ref(v["path"], ref + ".tmp", seconds)
                os.replace(ref + ".tmp", ref)
            except Exception:
                return v["path"]
    return ref


def user_voice(vid):
    return next((v for v in user_voices() if v["id"] == vid), None)


def audio_seconds(path):
    import wave
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:
        return 0.0


def add_user_voice(name, audio, source="audio", lang="", gender="", description=""):
    """Guarda una voz propia a partir de un audio (de 10 s a 3 min; otros formatos se convierten con FFmpeg si está)."""
    vid = _slug(name)
    d = os.path.join(VOICE_DIR, vid)
    os.makedirs(d, exist_ok=True)
    dest = os.path.join(d, "voz.wav")
    if source == "diseño" and audio.lower().endswith(".wav"):
        shutil.copyfile(audio, dest)             # la muestra del modelo, tal cual (48 kHz)
    else:
        try:
            _to_wav(audio, dest)                 # a WAV de 16 bits mono (también un WAV de 24 bits o estéreo)
        except Exception:
            if not audio.lower().endswith(".wav"):
                raise
            shutil.copyfile(audio, dest)
    secs = audio_seconds(dest)
    try:
        q = analyze_voice(dest)
    except Exception:
        q = {"voiced": secs, "good": True, "notes": []}
    if secs < 3 or (q.get("voiced", secs) < 3 and q.get("snr_db", 99) >= 12):
        shutil.rmtree(d, ignore_errors=True)
        raise RuntimeError(tr("El audio tiene muy poca voz (%.0f s): hacen falta al menos 10 segundos hablando.") % q.get("voiced", secs))
    try:
        from . import core
        cfg = core.SET.snapshot()
        secs_ref = clone_seconds(cfg, cfg.get("tts_llama_model") or "zonos3")
        # elegir el trozo de una grabación larga cuesta unos segundos: aparte, para no congelar la ventana
        threading.Thread(target=clone_ref, args=({"path": dest}, secs_ref), daemon=True).start()
    except Exception:
        pass                                     # se preparará al usarla
    with open(os.path.join(d, "voz.json"), "w", encoding="utf-8") as f:
        json.dump({"name": name.strip() or tr("Mi voz"), "lang": lang, "gender": gender, "source": source,
                   "description": description, "seconds": round(secs, 1), "created": time.time(), "quality": q},
                  f, ensure_ascii=False)
    return vid


def remove_user_voice(vid):
    shutil.rmtree(os.path.join(VOICE_DIR, os.path.basename(vid)), ignore_errors=True)


AUDIO_EXT = ("wav", "mp3", "m4a", "aac", "ogg", "opus", "flac", "wma", "amr", "mp4", "mov", "m4v", "3gp", "webm", "mkv", "avi")


def _decode_qt(src, dest, rate=24000, max_s=60.0, ch=1):
    """Cualquier audio o vídeo (MP4, M4A, OGG…) → WAV de `rate` Hz y `ch` canales con el decodificador de Qt, que ya va
    dentro de Jayth: no hace falta instalar nada. Se queda con los primeros `max_s` segundos."""
    import wave
    from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer, QUrl
    from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat
    if QCoreApplication.instance() is None:
        QCoreApplication([])
    dec = QAudioDecoder()
    fmt = QAudioFormat()
    fmt.setSampleRate(rate)
    fmt.setChannelCount(ch)
    fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    dec.setAudioFormat(fmt)
    dec.setSource(QUrl.fromLocalFile(src))
    loop, out, info, err = QEventLoop(), [], {}, []
    limit, got = int(max_s * rate * 2), [0, 0]             # recibido: ahora, y la última vez que se miró

    def ready():
        while dec.bufferAvailable():
            b = dec.read()
            f = b.format()
            info.update(rate=f.sampleRate(), ch=f.channelCount(), sf=f.sampleFormat())
            out.append(bytes(b.constData()))
            got[0] += len(out[-1])
            if got[0] >= limit * max(1, info["ch"]):
                dec.stop()
                loop.quit()
    dec.bufferReady.connect(ready)
    dec.finished.connect(loop.quit)
    dec.error.connect(lambda e: (err.append(dec.errorString()), loop.quit()))
    if not os.path.isfile(src):
        raise RuntimeError(tr("no existe el archivo"))
    watch = QTimer(interval=15000)                       # 15 s sin recibir nada: el archivo no tiene audio (o no se lee)

    def alive():
        if got[0] == got[1]:
            loop.quit()
        got[1] = got[0]
    watch.timeout.connect(alive)
    watch.start()
    dec.start()
    loop.exec()
    watch.stop()
    dec.stop()
    if not out or info.get("sf") != QAudioFormat.SampleFormat.Int16:
        raise RuntimeError(err[0] if err else tr("no se encontró audio en el archivo"))
    with wave.open(dest, "wb") as w:
        w.setnchannels(info["ch"])
        w.setsampwidth(2)
        w.setframerate(info["rate"])
        w.writeframes(b"".join(out)[:limit * info["ch"]])


def _to_wav(src, dest):
    """MP3, M4A, el vídeo MP4 de un teléfono… → WAV mono de 24 kHz: con el decodificador de Qt (va dentro de Jayth) o,
    si ese no puede, con el FFmpeg del sistema."""
    try:
        return _decode_qt(src, dest, max_s=REC_MAX)
    except Exception as e:
        why = str(e)
    ff = shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError(tr("No se pudo sacar el audio de ese archivo (%s). Prueba con otro formato, por ejemplo WAV o MP3.") % why)
    r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "24000", "-t", str(REC_MAX), dest],
                       capture_output=True, timeout=120, **osys.popen_kwargs())
    if r.returncode != 0 or not os.path.isfile(dest):
        raise RuntimeError(tr("No se pudo convertir el audio: %s") % r.stderr.decode("utf-8", "replace")[-200:])


# ---------------------------------------------------------------- servidor de voz (llama-server)
def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _explain_log(text):
    t = text or ""
    if re.search(r"(?i)unknown (model )?architecture|unsupported (model|arch)|unknown projector|failed to load (model|mmproj)|"
                 r"missing from the mmproj|failed to load the layers", t):
        return tr("El motor de Jayth es anterior a este modelo de voz: actualízalo (Ajustes › Modelos › Asistente de "
                  "configuración… › Motor, «Actualizar a la última versión»).")
    if re.search(r"(?i)out of memory|failed to allocate|bad.?alloc|not enough memory", t):
        return tr("No hay memoria suficiente para el modelo de voz (¿hay un modelo grande cargado?).")
    last = [l.strip() for l in t.splitlines() if re.search(r"(?i)error|failed|exception", l)]
    return tr("El servidor de voz no arrancó: %s") % (last[-1][:200] if last else tr("sin detalles"))


class LlamaVoice:
    """El llama-server que genera voz: uno solo, con el modelo de voz elegido, arrancado la primera vez que se lee."""

    IDLE, STEP = 600, 30          # sin leer nada en 10 min se apaga (3 min si queda poca memoria libre)

    def __init__(self):
        self.proc, self.port, self.mid = None, 0, ""
        self.lock = threading.Lock()
        self.last, self.busy = 0.0, 0
        self.retire = False           # cerrarlo en cuanto termine lo que está haciendo

    def _idle(self, proc):
        """Apaga el modelo de voz cuando lleva un rato sin usarse: ocupa ~2,5 GB de memoria y volver a cargarlo
        tarda solo unos segundos."""
        from . import hardware as HW
        while self.proc is proc and proc.poll() is None:
            time.sleep(self.STEP)
            try:
                free = HW.ram()[1]
            except Exception:
                free = 0
            idle = self.IDLE if free >= 4 * 2 ** 30 else min(self.IDLE, 180)
            if self.busy == 0 and time.time() - self.last > idle and self.lock.acquire(blocking=False):
                try:
                    if self.proc is proc and self.busy == 0:
                        self.close()
                finally:
                    self.lock.release()

    def running(self, mid=None):
        return self.proc is not None and self.proc.poll() is None and (mid is None or mid == self.mid)

    def start(self, mid, cfg=None, timeout=240):
        """Arranca (si no está) el servidor con ese modelo y espera a que tenga el modelo cargado."""
        from . import core
        cfg = cfg or core.SET.snapshot()
        with self.lock:
            if self.running(mid):
                return self.port
            self.close()
            exe = engine_exe(cfg)
            if not exe:
                raise RuntimeError(tr("Jayth aún no tiene su motor (llama.cpp). Instálalo desde Ajustes › Modelos › "
                                      "Asistente de configuración…, o elige otra voz."))
            if not model_ready(mid, cfg):
                raise RuntimeError(tr("El modelo de voz aún no está descargado."))
            self.retire = False
            fs = model_files(mid, cfg)                   # el modelo y, si va aparte, su mmproj
            self.port = _free_port()
            cmd = [exe, "-m", fs[0]] + (["-mm", fs[1]] if len(fs) > 1 else []) + \
                  ["--host", "127.0.0.1", "--port", str(self.port),
                   "-t", str(int(cfg.get("threads") or os.cpu_count() or 4)), "-np", "1"] + \
                  (["-c", str(VOICE_MODELS[mid]["ctx"])] if VOICE_MODELS[mid].get("ctx") else [])
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            log = open(LOG, "w", encoding="utf-8", errors="replace")
            try:
                self.proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                             cwd=os.path.dirname(exe), **osys.popen_kwargs(interactive=True))
            finally:
                log.close()
            self.mid = mid
            # un modelo grande en un disco lento (unos 10 MB/s) tarda más que el plazo normal en leerse
            end = time.time() + max(timeout, sum(os.path.getsize(f) for f in fs) / 10e6)
            while time.time() < end:
                if self.proc is None or self.proc.poll() is not None:
                    break
                try:
                    with urllib.request.urlopen("http://127.0.0.1:%d/health" % self.port, timeout=3) as r:
                        if r.status == 200:
                            self._warmup(mid, cfg)
                            self.last = time.time()
                            threading.Thread(target=self._idle, args=(self.proc,), daemon=True).start()
                            return self.port
                except Exception:
                    pass
                time.sleep(0.5)
            self.close()
            try:
                with open(LOG, encoding="utf-8", errors="replace") as f:
                    text = f.read()[-8000:]
            except OSError:
                text = ""
            raise RuntimeError(_explain_log(text) if text else tr("El servidor de voz no respondió a tiempo."))

    def _warmup(self, mid, cfg=None):
        """Una frase que no suena nada más arrancar: la primera es más lenta (el modelo aún se está leyendo del disco) y
        no debe ser la que mide la velocidad de la lectura. Si hay voces propias y aún no se sabe lo que tarda este
        equipo en analizarlas, se mide también (una vez)."""
        vs = VOICE_MODELS.get(mid, {}).get("voices") or ()
        url = "http://127.0.0.1:%d/tts" % self.port
        tmp = os.path.join(paths.RUNTIME_DIR, "voz_calentar.wav")
        try:
            tts_request(url, "Hola.", parse_voice(vs[0])["lang"] if vs else "en", tmp, voice=vs[0] if vs else "", timeout=120)
        except Exception:
            pass
        try:
            from . import core
            cfg = cfg or core.SET.snapshot()
            mine = user_voices()
            if VOICE_MODELS.get(mid, {}).get("clone") and mine and vs and clone_cost(cfg, mid) is None:
                self.calibrate(mid, mine[0], cfg, url, parse_voice(vs[0])["lang"], vs[0])
        except Exception:
            pass

    def calibrate(self, mid, v, cfg, url, lang, voice):
        """Mide lo que tarda este equipo en analizar una voz propia: la misma frase con una voz del modelo y con 3 s de
        la voz propia; la diferencia, por segundo de grabación. Se guarda por modelo y tipo de motor."""
        from . import core
        ref = os.path.join(paths.RUNTIME_DIR, "voz_medir_clon.wav")
        prepare_ref(v["path"], ref, 3.0)
        secs = max(1.0, audio_seconds(ref))
        tmp = os.path.join(paths.RUNTIME_DIR, "voz_calentar.wav")
        t = time.time()
        tts_request(url, "Hola, buenos días.", lang, tmp, voice=voice, timeout=120)
        base = time.time() - t
        t = time.time()
        tts_request(url, "Hola, buenos días.", lang, tmp, ref=ref, timeout=300)
        cost = max(0.005, (time.time() - t - base) / secs)
        costs = dict(core.SET.snapshot().get("clone_cost") or {})
        costs[_cost_key(cfg, mid)] = round(cost, 3)
        core.SET.update({"clone_cost": costs})
        return cost

    def voices(self):
        """Voces predefinidas que anuncia el servidor (GET /props)."""
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/props" % self.port, timeout=10) as r:
                return list(json.loads(r.read().decode("utf-8")).get("voices") or [])
        except Exception:
            return []

    def synth(self, text, lang, out, voice="", ref="", speed=1.0, mid="zonos3", cfg=None, cut=None, seed=None):
        """Un trozo de texto → WAV en `out`, con una voz predefinida o clonando `ref` (un WAV). `cut`: voice.Cut."""
        with self.using():
            port = self.start(mid, cfg)
            return tts_request("http://127.0.0.1:%d/tts" % port, text, lang, out, voice=voice, ref=ref,
                               speed=speed if VOICE_MODELS[mid].get("speed") else 1.0,
                               loudness=CLONE_LOUDNESS if ref and VOICE_MODELS[mid].get("loudness") else 0.0, cut=cut,
                               seed=seed)

    @contextlib.contextmanager
    def using(self):
        """Mientras dura una petición no se apaga por inactividad (diseñar una voz puede tardar muchos minutos)."""
        self.busy += 1
        try:
            yield self
        finally:
            self.busy -= 1
            self.last = time.time()
            if self.retire and self.busy == 0:
                self.close()

    def release(self):
        """Lo cierra sin cortar una lectura en marcha: si está ocupado, al terminar."""
        self.retire = True
        if self.busy == 0:
            self.close()

    def close(self):
        proc, self.proc, self.retire = self.proc, None, False
        if proc is not None and proc.poll() is None:
            osys.kill_tree(proc.pid)


LLAMA = LlamaVoice()


_NATIVE = {"key": None, "val": None}


def native(cfg=None):
    """Si el modelo de texto encendido por Jayth también genera voz (llama-server anuncia voces en /props), dónde
    pedírsela: {url, voices}; si no, None. Se mira una vez por arranque del modelo."""
    from . import core
    cfg = cfg or core.SET.snapshot()
    if cfg.get("llm_mode") != "local" or not core.LLM_MGR.mine():
        return None
    port = int(cfg.get("llm_port") or 0)
    key = (core.LLM_MGR.proc.pid if core.LLM_MGR.proc is not None else 0, port)
    if _NATIVE["key"] != key:
        val = None
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/props" % port, timeout=5) as r:
                vs = list(json.loads(r.read().decode("utf-8")).get("voices") or [])
            if vs:
                val = {"url": "http://127.0.0.1:%d/tts" % port, "voices": vs}
        except Exception:
            val = None
        _NATIVE.update(key=key, val=val)
    return _NATIVE["val"]


CLONE_LOUDNESS = -16.0     # LUFS con una voz clonada: sin él, ZONOS3 la deja muy baja (medido: 3,7 veces más baja que
                           # una voz predefinida; con -16, algo más alta que ellas)


VOICE_LEVEL = 5200         # volumen medio al hablar de las voces del modelo (ZONOS3: ~4500-5000 de 32767, medido así)


def level_wav(path, target=VOICE_LEVEL, max_gain=8.0):
    """Lleva una voz al volumen de las del modelo: mide lo que suena al hablar (sin los silencios) y lo sube o baja
    hasta `target`, sin pasar del 92 % de pico. Con una voz clonada, el motor no siempre acierta el volumen: según la
    grabación salía de 2 a 7 veces más baja que las predefinidas."""
    import array as _array
    try:
        with wave.open(path, "rb") as w:
            params = w.getparams()
            if params.sampwidth != 2:
                return False
            a = _array.array("h", w.readframes(params.nframes))
    except (OSError, wave.Error, EOFError):
        return False
    voiced = [x for x in a[::3] if abs(x) > 300]
    if len(voiced) < 200:
        return False
    rms = (sum(x * x for x in voiced) / len(voiced)) ** 0.5
    peak = max(abs(min(a)), max(a)) or 1
    g = min(target / max(rms, 1.0), 30000 / peak, max_gain)
    if 0.85 < g < 1.18:                               # ya está bien: no se toca
        return False
    b = _array.array("h", (int(x * g) for x in a))
    with wave.open(path, "wb") as w:
        w.setparams(params)
        w.writeframes(b.tobytes())
    return True


def _open(req, timeout, cut):
    """urlopen que se puede cortar a medias: mientras el servidor genera se mira el interruptor y, si se activa, se cierra
    la conexión (el servidor lo nota y queda libre). Solo por http, el de los servidores del equipo o de la red; uno de
    internet atiende otra petición a la vez. (En Windows, cerrar el socket desde otro hilo no despierta al que lee.)"""
    if cut is None:
        return urllib.request.urlopen(req, timeout=timeout)

    class Conn(http.client.HTTPConnection):
        def getresponse(self):
            end = time.time() + timeout
            with selectors.DefaultSelector() as sel:
                sel.register(self.sock, selectors.EVENT_READ)
                while not sel.select(0.1):
                    if cut.off:
                        raise ConnectionAbortedError(tr("Cancelado."))
                    if time.time() > end:
                        raise TimeoutError(tr("El servidor de voz no respondió a tiempo."))
            return super().getresponse()

    class Handler(urllib.request.HTTPHandler):
        def http_open(self, req):
            return self.do_open(Conn, req)
    return urllib.request.build_opener(Handler).open(req, timeout=timeout)


def tts_request(url, text, lang, out, voice="", ref="", speed=1.0, key="", model="", openai=False, timeout=600, loudness=0.0,
                seed=None, cut=None):
    """Pide un audio a un servidor de voz: el /tts de llama-server o, con openai=True, /v1/audio/speech (OpenAI y
    compatibles). Con `ref` se clona esa voz (speaker_ref_b64, si el servidor lo admite). `cut`: voice.Cut."""
    body = {"input": text, "response_format": "wav"}
    if openai:
        body["model"] = model or "tts-1"
    if ref:                                   # clonar: una voz predefinida no se puede combinar con la referencia
        with open(ref, "rb") as f:
            body["speaker_ref_b64"] = base64.b64encode(f.read()).decode("ascii")
    elif voice or openai:
        body["voice"] = voice or "alloy"
    if lang and not openai:
        body["lang"] = lang
    if speed and abs(float(speed) - 1.0) > 0.01:
        body["speed"] = round(float(speed), 2)
    if loudness and not openai:
        body["loudness"] = float(loudness)
    if seed is not None:
        body["seed"] = int(seed)
    headers = {"Content-Type": "application/json", "User-Agent": "Jayth"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
    try:
        with _open(req, timeout, cut) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        detail = e.read(600).decode("utf-8", "replace")
        if e.code in (401, 403):
            raise RuntimeError(tr("El servidor de voz rechazó la clave (HTTP %d).") % e.code)
        raise RuntimeError(tr("El servidor de voz respondió con un error (HTTP %d): %s") % (e.code, detail[:200]))
    except Exception as e:
        if cut is not None and cut.off:
            raise RuntimeError(tr("Cancelado."))
        raise RuntimeError(tr("No se pudo conectar con el servidor de voz: %s") % e)
    if len(data) < 64:
        raise RuntimeError(tr("El servidor de voz no devolvió audio."))
    with open(out, "wb") as f:
        f.write(data)
    if ref:                                   # una voz clonada: al volumen de las demás
        level_wav(out)
    return out


def design_voice(description, sample, lang, name, gender="", cfg=None, seed=7):
    """Crea una voz nueva desde una descripción con VoxCPM2: genera una muestra con esa voz y la guarda en Mis voces.
    Devuelve el id de la voz."""
    import tempfile
    fd, out = tempfile.mkstemp(prefix="jayth_voz_", suffix=".wav")
    os.close(fd)
    try:
        with LLAMA.using():
            port = LLAMA.start("voxcpm2", cfg)
            tts_request("http://127.0.0.1:%d/tts" % port, "(%s)%s" % (description.strip().strip("()"), sample.strip()), "", out,
                        timeout=3600, seed=seed)
        return add_user_voice(name, out, source="diseño", lang=lang, gender=gender, description=description)
    finally:
        try:
            os.remove(out)
        except OSError:
            pass
