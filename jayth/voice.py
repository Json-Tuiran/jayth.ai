# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Voz: dictar el mensaje con el micrófono y escuchar las respuestas en voz alta. Todo en este equipo.

- Escuchar: voces del sistema (Qt TextToSpeech: SAPI/WinRT en Windows, AVSpeech en macOS, speech-dispatcher en Linux).
- Dictar: se graba con el micrófono (Qt Multimedia) y se transcribe con Whisper (faster-whisper) en un Python aislado
  que Jayth prepara una sola vez con uv, igual que el entorno de análisis. El modelo de voz se descarga la primera vez.
"""
import os, re, sys, json, time, wave, html, struct, subprocess, tempfile
from . import paths, osys, habla
from .i18n import tr

HOME = os.path.join(paths.RUNTIME_DIR, "voice")
# modelos del dictado (Whisper con faster-whisper): de menos a más preciso. «auto» elige según el equipo (auto_model).
# El catálogo de componentes puede sumar modelos nuevos (y decir a cuál sustituyen) sin publicar otra versión de Jayth.
DICT_MODELS = {
    "tiny": {"name": "Tiny", "repo": "Systran/faster-whisper-tiny", "mb": 75, "desc": tr("Muy rápido, menos preciso")},
    "base": {"name": "Base", "repo": "Systran/faster-whisper-base", "mb": 145, "desc": tr("Equilibrado")},
    "small": {"name": "Small", "repo": "Systran/faster-whisper-small", "mb": 480, "desc": tr("Preciso")},
    "medium": {"name": "Medium", "repo": "Systran/faster-whisper-medium", "mb": 1530, "desc": tr("Más preciso; algo más lento")},
    "large-v3-turbo": {"name": "Turbo", "repo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo", "mb": 1620,
                       "desc": tr("Casi la máxima precisión; para equipos potentes")},
    "large-v3": {"name": "Large-v3", "repo": "Systran/faster-whisper-large-v3", "mb": 3090,
                 "desc": tr("La máxima precisión; lento sin un procesador potente")},
}
def _models_text():
    from . import i18n
    return {k: "%s (%s)" % (m["desc"], i18n.size(m["mb"] * 1000 * 1000)) for k, m in DICT_MODELS.items()}


MODELS = _models_text()


def auto_model(hw=None):
    """El modelo del dictado que mejor va en este equipo: más núcleos y memoria, más precisión sin que la espera tras
    hablar se alargue. Con una gráfica que lo pueda llevar, Turbo; pero si el del procesador ya está descargado se sigue
    con él (cambiar solo sería otra descarga grande sin haberla pedido)."""
    best = _auto_cpu(hw)
    if best == "medium" and hw is None and _gpu_dirs() is not None and \
            (model_ready("large-v3-turbo") or not model_ready("medium")):
        return "large-v3-turbo"                    # (si la gráfica está llena, en el procesador va como Medium)
    return best


def _auto_cpu(hw=None):
    if hw is None:
        try:
            from . import core
            hw = core._hardware()
        except Exception:
            hw = {}
    cores, ram = int(hw.get("cores") or 2), (hw.get("ram") or 8 << 30) / float(1 << 30)
    if ram < 6 or cores < 2:
        return "base"
    if cores < 4:
        return "small"
    if cores < 8 or ram < 16:
        return "medium"
    return "large-v3-turbo"


def resolve_model(model):
    """«auto» → el que toque en este equipo; uno desconocido → base."""
    if model == "auto" or not model:
        return auto_model()
    return model if model in DICT_MODELS else "base"
# frase de contexto para Whisper en cada idioma: le dice el idioma, que escriba con tildes y puntuación, y el nombre Jayth
PROMPTS = {"es": "Hola, Jayth. Transcripción en español, con tildes y signos de puntuación.",
           "en": "Hi, Jayth. A transcription in English, with punctuation.",
           "pt": "Olá, Jayth. Transcrição em português, com acentos e pontuação.",
           "fr": "Bonjour, Jayth. Transcription en français, avec accents et ponctuation.",
           "de": "Hallo, Jayth. Eine Transkription auf Deutsch, mit Satzzeichen.",
           "it": "Ciao, Jayth. Trascrizione in italiano, con accenti e punteggiatura.",
           "ja": "こんにちは、Jayth。日本語の文字起こしです。",
           "zh": "你好，Jayth。这是中文转写，带标点符号。"}


def dictation_lang(setting):
    """Idioma que se le pide a Whisper: '' (ajuste por defecto) = el de la interfaz; 'auto' = que lo detecte él."""
    from . import i18n
    if setting == "auto":
        return ""
    if setting in PROMPTS:
        return setting
    return i18n.LANG if i18n.LANG in PROMPTS else ""


# El reconocimiento encendido: recibe por la entrada una línea JSON por petición y responde con el texto. El modelo se
# carga una vez (o cuando se elige otro) y se queda en memoria mientras se use. Un audio largo se lee y se transcribe por
# tramos, cortando donde hay silencio, así que una reunión de horas ocupa lo mismo que una de cinco minutos.
#   JAYTH_READY · JAYTH_SEG {start, end, text} por frase · JAYTH_POS {pos, total} · JAYTH_JSON {…} al acabar · JAYTH_ERR
WHISPER = r'''
import sys, json, wave
import numpy as np
from faster_whisper import WhisperModel
from faster_whisper.utils import download_model
root, device, threads, index = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
RATE, PIECE = 16000, 300
loaded, model = None, None

def say(kind, data):
    print("JAYTH_%s %s" % (kind, json.dumps(data, ensure_ascii=False)), flush=True)

def load(repo):
    global loaded, model
    if repo == loaded:
        return
    loaded = model = None                             # suelta el anterior antes de cargar otro
    path = download_model(repo, cache_dir=root, local_files_only=True)
    if device == "cuda":
        model = WhisperModel(path, device="cuda", device_index=index, compute_type="auto")
        list(model.transcribe(np.zeros(RATE, np.float32), language="en")[0])      # si falta algo de CUDA, se nota aqui
    else:
        model = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=threads)
    loaded = repo

def wav_blocks(path, info):
    with wave.open(path, "rb") as w:
        ch, rate, n = w.getnchannels(), w.getframerate(), w.getnframes()
        if w.getsampwidth() != 2:
            raise wave.Error("bits")
        info["total"] = n / float(rate or 1)
        while True:
            a = np.frombuffer(w.readframes(rate * 30), dtype=np.int16).astype(np.float32) / 32768.0
            if not len(a):
                return
            if ch > 1:
                a = a[:len(a) // ch * ch].reshape(-1, ch).mean(axis=1)
            if rate != RATE:
                a = np.interp(np.linspace(0, len(a) - 1, max(1, int(len(a) * RATE / rate))), np.arange(len(a)), a)
            yield a.astype(np.float32)

def av_blocks(path, info):
    import av
    try:
        box = av.open(path, mode="r", metadata_errors="ignore")
    except TypeError:                                     # las versiones nuevas ya no tienen esa opcion
        box = av.open(path, mode="r")
    with box:
        if not box.streams.audio:
            raise ValueError("JAYTH_NO_AUDIO")
        st = box.streams.audio[0]
        info["total"] = float(st.duration * st.time_base) if st.duration else (box.duration or 0) / 1e6
        rs = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=RATE)
        frames, bad = box.decode(st), 0
        while True:
            try:
                f = next(frames)
            except StopIteration:
                f = None
            except av.error.InvalidDataError:             # un trozo estropeado no impide leer el resto
                bad += 1
                if bad > 5000:
                    raise
                continue
            if f is not None:
                f.pts = None
            for r in rs.resample(f):
                yield r.to_ndarray().reshape(-1).astype(np.float32) / 32768.0
            if f is None:
                return

def quiet(x):
    # donde cortar: el medio segundo mas callado del ultimo tercio, para no partir una palabra
    w, lo = RATE // 10, len(x) * 2 // 3
    e = np.square(x[lo:lo + (len(x) - lo) // w * w]).reshape(-1, w).mean(axis=1)
    if len(e) < 5:
        return len(x)
    m = np.convolve(e, np.ones(5), "valid")[::-1]         # (si hay varios iguales, el ultimo)
    return lo + (len(m) - 1 - int(np.argmin(m)) + 2) * w + w // 2

def pieces(blocks):
    buf, n, at = [], 0, 0
    for b in blocks:
        buf.append(b)
        n += len(b)
        if n >= PIECE * RATE:
            x = np.concatenate(buf)
            k = quiet(x)
            yield at / RATE, x[:k]
            at, buf, n = at + k, [x[k:]], len(x) - k
    if n:
        yield at / RATE, np.concatenate(buf)

def blocks(q, info):
    if q["path"].lower().endswith(".wav"):
        try:                                              # un WAV normal no necesita el decodificador
            with wave.open(q["path"], "rb") as w:
                plain = w.getsampwidth() == 2
        except Exception:
            plain = False
            if q.get("own"):
                raise
        if plain:
            return wav_blocks(q["path"], info)
    return av_blocks(q["path"], info)

def answer(q):
    load(q["repo"])
    info, lang, sure, end, tail = {"total": 0}, q.get("lang") or "", 1.0, 0.0, ""
    if q.get("path"):
        for at, x in pieces(blocks(q, info)):
            segs, about = model.transcribe(x, language=(lang if sure > 0.7 else "") or None, vad_filter=True, beam_size=5,
                                           initial_prompt=tail or q.get("prompt") or None, condition_on_previous_text=False)
            if not lang:
                lang, sure = about.language, about.language_probability
            for g in segs:
                t = g.text.strip()
                if t:
                    say("SEG", {"start": round(at + g.start, 2), "end": round(at + g.end, 2), "text": t})
                    tail = (tail + " " + t)[-200:].split(" ", 1)[-1] if q.get("follow") else ""
                say("POS", {"pos": at + g.end, "total": info["total"]})
            end = at + len(x) / RATE
            say("POS", {"pos": end, "total": max(end, info["total"])})
    say("JSON", {"language": lang, "seconds": round(end, 2)})

print("JAYTH_READY", flush=True)
for line in sys.stdin:
    try:
        answer(json.loads(line))
    except Exception as e:
        print("JAYTH_ERR " + (type(e).__name__ + ": " + str(e)).replace("\n", " ")[:400], flush=True)
'''

DOWNLOAD = r'''
import sys
from faster_whisper.utils import download_model
print("JAYTH_PATH " + download_model(sys.argv[1], cache_dir=sys.argv[2]))
'''


def _env():
    """Entorno del Python de voz: sin la configuración de certificados de Jayth (usa la suya), con la caché de
    Hugging Face dentro de la carpeta de voz y sin el componente Xet (descargas normales: falló en un equipo con
    «entity not found (os error 2)»)."""
    env = {k: v for k, v in os.environ.items() if k not in ("SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
                                                             "PYTHONHOME", "PYTHONPATH")}
    env.update(PYTHONIOENCODING="utf-8", PYTHONUTF8="1", HF_HOME=os.path.join(HOME, "hf"), HF_HUB_DISABLE_XET="1",
               HF_HUB_DISABLE_SYMLINKS_WARNING="1", HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_PROGRESS_BARS="1",
               HF_HUB_ETAG_TIMEOUT="30", HF_HUB_DOWNLOAD_TIMEOUT="60")
    return env


def _explain(stderr, what):
    """Mensaje entendible a partir del error; el detalle completo queda en runtime/voice/ultimo_error.txt."""
    text = stderr.decode("utf-8", "replace") if isinstance(stderr, bytes) else str(stderr)
    try:
        with open(os.path.join(HOME, "ultimo_error.txt"), "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass
    lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith(("warnings.warn", "File ", "^"))]
    key = next((l for l in reversed(lines) if re.search(r"(?i)error|exception|refused|timed? ?out|not found|denied", l)), lines[-1] if lines else "")
    if re.search(r"(?i)connection|resolve|timed? ?out|getaddrinfo|ssl|certificate|offline|LocalEntryNotFound|internet", text):
        return tr("%s: no se pudo descargar el modelo de voz (¿sin internet?). Inténtalo de nuevo con conexión.") % what
    if "JAYTH_NO_AUDIO" in text:
        return tr("%s: este archivo no tiene sonido.") % what
    if re.search(r"InvalidDataError|av\.error|FFmpegError|UnicodeDecodeError: .*av", text):
        return tr("%s: no se pudo leer el sonido (formato no admitido o archivo dañado).") % what
    if re.search(r"RIFF|wave\.Error|EOFError|unpack requires", text):
        return tr("%s: la grabación está vacía o dañada. Vuelve a intentarlo.") % what
    if re.search(r"(?i)MemoryError|bad allocation|out of memory", text):
        return tr("%s: no hay memoria suficiente; prueba la precisión «Tiny» en Ajustes › Voz.") % what
    return "%s: %s" % (what, key[:240] or tr("error desconocido"))


def model_dir(model):
    repo = DICT_MODELS.get(model, {}).get("repo") or "Systran/faster-whisper-%s" % model
    return os.path.join(HOME, "models", "models--" + repo.replace("/", "--"))


def model_ready(model="base"):
    root = model_dir(resolve_model(model))
    return os.path.isdir(os.path.join(root, "snapshots")) and any(
        os.path.isfile(os.path.join(root, "snapshots", d, "model.bin")) for d in os.listdir(os.path.join(root, "snapshots")))


def _folder_size(d):
    n = 0
    for r, _, fs in os.walk(d):
        for f in fs:
            try:
                n += os.lstat(os.path.join(r, f)).st_size
            except OSError:
                pass
    return n


def ensure_model(model="base", tries=3, progress=None, stop=None):
    """Descarga (una vez) el modelo de voz elegido, con reintentos. No tiene plazo: en una conexión lenta, uno de 3 GB
    tarda horas; se reintenta si pasan cinco minutos sin que llegue nada (sigue por donde iba)."""
    from .provision import Cancelled
    model = resolve_model(model)
    if model_ready(model):
        return
    script, log = os.path.join(HOME, "descargar_modelo.py"), os.path.join(HOME, "descarga_modelo.txt")
    with open(script, "w", encoding="utf-8") as f:
        f.write(DOWNLOAD)
    total, d, err = DICT_MODELS[model]["mb"] * 1000 * 1000, model_dir(model), ""
    for _ in range(tries):
        with open(log, "w", encoding="utf-8") as out:
            p = subprocess.Popen([env_python(), script, DICT_MODELS[model]["repo"], os.path.join(HOME, "models")], stdout=out,
                                 stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=_env(), **osys.popen_kwargs())
        got, moved = -1, time.time()
        while p.poll() is None:
            if stop is not None and stop.is_set():
                osys.kill_tree(p.pid)
                raise Cancelled()
            n = _folder_size(d)
            if n != got:
                got, moved = n, time.time()
                if progress:
                    progress(min(n, total), total, "")
            elif time.time() - moved > 300:
                osys.kill_tree(p.pid)
                p.wait(10)
                break
            time.sleep(0.4)
        if p.returncode == 0 and model_ready(model):
            return
        with open(log, encoding="utf-8", errors="replace") as f:
            err = f.read() or "timed out"
    raise RuntimeError(_explain(err, tr("No se pudo preparar el dictado")))


# ---------------------------------------------------------------- dictado (voz a texto)
def env_python():
    return os.path.join(HOME, "env", "Scripts", "python.exe") if osys.WIN else os.path.join(HOME, "env", "bin", "python")


def stt_ready():
    return os.path.isfile(env_python()) and os.path.isfile(os.path.join(HOME, "ready.json"))


ENV_MB = 130 if osys.WIN else 140          # el Python aislado y sus paquetes (tamaños de PyPI, sin contar el modelo)


def dictation_size(cfg=None):
    """Megas (de un millón de bytes) que bajará de verdad preparar el dictado con los ajustes de `cfg`: solo lo que falte.
    0 si ya está todo."""
    if cfg is None:
        from . import core
        cfg = core.SET.snapshot()
    model = resolve_model(cfg.get("voice_model") or "auto")
    return (0 if stt_ready() else ENV_MB) + (0 if model_ready(model) else DICT_MODELS[model]["mb"])


def ensure_stt(progress=None, stop=None, model="base"):
    """Prepara (una vez) el Python aislado con faster-whisper y descarga el modelo de voz."""
    from . import analysis
    if not os.path.isfile(env_python()) or not os.path.isfile(os.path.join(HOME, "ready.json")):
        analysis.make_env(HOME, ["faster-whisper"], progress, stop)
        with open(os.path.join(HOME, "ready.json"), "w") as f:
            json.dump({"ok": True}, f)
    ensure_model(model, progress=progress, stop=stop)
    return env_python()


# --- con qué se reconoce: la gráfica si es NVIDIA, tiene sitio y están sus bibliotecas; si no, el procesador entero
_GPU = {"bad": False}                      # falló con la gráfica: en esta sesión, con el procesador


def _gpu_dirs():
    """Carpetas con las bibliotecas de CUDA 12 que pide faster-whisper (las trae el motor de Jayth para NVIDIA), una lista
    vacía si están en el sistema, o None si aquí no se puede usar la gráfica."""
    import glob
    from . import core, hardware
    if osys.MAC or _GPU["bad"] or not hardware._nvidia_smi():
        return None
    cfg = core.SET.snapshot()
    if cfg.get("backend") != "cuda" and cfg.get("llm_mode") != "external":
        return None                        # el usuario (o la medición) prefirió no usarla
    lib = "cublas64_12.dll" if osys.WIN else "libcublas.so.12"
    dirs = [os.path.dirname(cfg["llama_exe"])] if cfg.get("llama_exe") else []
    dirs += glob.glob(os.path.join(paths.RUNTIME_DIR, "llama-*cuda*")) + glob.glob(os.path.join(paths.RUNTIME_DIR, "imagen", "cuda*"))
    dirs = [d for d in dirs if os.path.isfile(os.path.join(d, lib)) or os.path.isfile(os.path.join(d, "bin", lib))]
    if dirs:
        return [x for d in dirs[:1] for x in (d, os.path.join(d, "bin")) if os.path.isdir(x)]
    var = os.environ.get("PATH" if osys.WIN else "LD_LIBRARY_PATH") or ""
    seen = var.split(os.pathsep) + ([] if osys.WIN else ["/usr/lib/x86_64-linux-gnu", "/usr/lib64", "/usr/local/cuda/lib64"])
    return [] if any(d and os.path.isfile(os.path.join(d, lib)) for d in seen) else None


def _gpu_free():
    """(memoria libre en bytes, número) de la gráfica NVIDIA con más sitio ahora mismo."""
    from . import hardware
    out = hardware._run([hardware._nvidia_smi(), "--query-gpu=memory.free", "--format=csv,noheader,nounits"], 8)
    free = [int(x) for x in re.findall(r"^\s*(\d+)\s*$", out, re.M)]
    return max(((n << 20, i) for i, n in enumerate(free)), default=(0, 0))


def device_for(mb):
    """Dónde reconocer con un modelo de `mb` megas: {device, threads, index, dirs}."""
    from . import core
    cfg = core.SET.snapshot()
    d = {"device": "cpu", "index": 0, "dirs": [],
         "threads": int(cfg.get("threads") or core._hardware().get("cores") or os.cpu_count() or 4)}
    dirs = _gpu_dirs()
    if dirs is not None:
        free, i = _gpu_free()
        if free > (mb * 1.3 + 700) * 1e6:   # si el modelo de texto ya la llena, apretarlo lo haría más lento a él
            d.update(device="cuda", index=i, dirs=dirs)
    return d


class _Failed(RuntimeError):
    """Un fallo del reconocimiento. `content`: la culpa es del archivo (sin sonido, dañado…), no del motor."""
    def __init__(self, raw, what):
        super().__init__(_explain(raw, what))
        self.content = bool(re.search(r"JAYTH_NO_AUDIO|InvalidDataError|wave\.Error|EOFError|valid language|^Error: ", raw))


class DictationWorker:
    """El reconocimiento encendido con el modelo cargado: la primera petición lo arranca (unos segundos) y las siguientes
    van directas. Se apaga solo tras `idle` segundos sin usarse, para devolver la memoria (Medium ocupa ~1 GB)."""

    def __init__(self, idle=300, helper=None):
        import threading
        self.idle, self.helper = idle, helper
        self.proc, self.last, self.gpu = None, 0.0, False
        self.lock = threading.Lock()

    def _start(self, dev):
        import threading
        script = os.path.join(HOME, "dictar.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(WHISPER)
        self.errlog = os.path.join(HOME, "error_%s.txt" % ("dictado" if self.helper else "transcribir"))
        env = _env()
        if dev["dirs"]:
            var = "PATH" if osys.WIN else "LD_LIBRARY_PATH"
            env[var] = os.pathsep.join(dev["dirs"] + [env.get(var) or ""])
        err = open(self.errlog, "w", encoding="utf-8")
        try:
            self.proc = subprocess.Popen([env_python(), script, os.path.join(HOME, "models"), dev["device"], str(dev["threads"]),
                                          str(dev["index"])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=env,
                                         cwd=HOME, text=True, encoding="utf-8", bufsize=1, **osys.popen_kwargs(interactive=True))
        finally:
            err.close()
        self.gpu = dev["device"] == "cuda"
        guard = threading.Timer(120, self._close)         # si se queda colgado al arrancar, se cierra (readline termina)
        guard.daemon = True
        guard.start()
        try:
            line = self.proc.stdout.readline() if self.proc is not None else ""
        finally:
            guard.cancel()
        if not line.startswith("JAYTH_READY"):
            self._close()
            raise RuntimeError(_explain(self._errors(), tr("No se pudo preparar el dictado")))
        self.last = time.time()
        threading.Thread(target=self._idle, args=(self.proc,), daemon=True).start()

    def _errors(self):
        try:
            with open(self.errlog, encoding="utf-8", errors="replace") as f:
                return f.read()[-8000:]
        except OSError:
            return ""

    def _idle(self, proc):
        while self.proc is proc and proc.poll() is None:
            time.sleep(min(15, self.idle))
            if time.time() - self.last > self.idle and self.lock.acquire(blocking=False):
                try:
                    if self.proc is proc:
                        self._close()
                finally:
                    self.lock.release()

    def ask(self, q, timeout=600, on=None, cut=None):
        """Manda una petición y espera su respuesta: {'text', 'segments', 'language', 'seconds'}. `on(pos, total, frase)`
        recibe el avance; `timeout`: segundos sin ninguna noticia; `cut` (Cut) la corta. Con la gráfica, si falla se repite
        con el procesador."""
        mb = next((m["mb"] for m in DICT_MODELS.values() if m["repo"] == q.get("repo")), 1000)
        while not self.lock.acquire(timeout=0.2):          # hay otra en marcha: se espera, salvo que se cancele
            if cut is not None and cut.off:
                raise RuntimeError(tr("Cancelado."))
        try:
            try:
                return self._ask(q, mb, timeout, on, cut)
            except RuntimeError as e:
                if not self.gpu or getattr(e, "content", False) or cut is not None and cut.off:
                    raise
                _GPU["bad"] = True
                self._close()
                return self._ask(q, mb, timeout, on, cut)
        finally:
            self.lock.release()

    def _ask(self, q, mb, timeout, on, cut):
        import threading
        if self.proc is None or self.proc.poll() is not None:
            self._start(device_for(mb))
        proc, over, segs = self.proc, threading.Event(), []
        if cut is not None:
            cut.bind(self._close)

        def watch():                                       # colgado: ni una frase ni un avance en todo el plazo
            while not over.wait(1):
                if time.time() - self.last > timeout:
                    return self._close()
        self.last = time.time()
        threading.Thread(target=watch, daemon=True).start()
        line = ""
        try:
            proc.stdin.write(json.dumps(q, ensure_ascii=False) + "\n")
            proc.stdin.flush()
            for line in iter(proc.stdout.readline, ""):
                self.last = time.time()
                if line.startswith("JAYTH_SEG "):
                    segs.append(json.loads(line[10:]))
                elif line.startswith("JAYTH_POS "):
                    d = json.loads(line[10:])
                    if on is not None:
                        on(d["pos"], d["total"], segs[-1]["text"] if segs else "")
                elif line.startswith("JAYTH_JSON "):
                    return dict(json.loads(line[11:]), segments=segs, text=" ".join(x["text"] for x in segs))
                elif line.startswith("JAYTH_ERR"):
                    break
        except (OSError, ValueError):
            line = ""
        finally:
            over.set()
            if cut is not None:
                cut.undo = None
        if cut is not None and cut.off:
            raise RuntimeError(tr("Cancelado."))
        e = _Failed(line[10:] if line.startswith("JAYTH_ERR") else self._errors(), tr("No se pudo transcribir"))
        if not e.content:                                  # (con un archivo malo, el modelo sigue cargado y sano)
            self._close()
        raise e

    def _close(self):
        proc, self.proc = self.proc, None
        if proc is not None and proc.poll() is None:
            try:
                osys.kill_tree(proc.pid)
            except Exception:
                pass

    def close(self):
        """Cierra este proceso (y el de los archivos, si lo lleva)."""
        self._close()
        if self.helper is not None:
            self.helper.close()


FILES = DictationWorker(idle=60)                  # los archivos van aparte: una reunión de una hora no bloquea el micrófono
DICTATION = DictationWorker(helper=FILES)


def warm_dictation(model="auto"):
    """Enciende el dictado y carga el modelo (al empezar a grabar), para que al terminar de hablar responda antes."""
    import threading
    if not stt_ready():
        return
    model = resolve_model(model)
    if not model_ready(model):
        return

    def go():
        try:
            DICTATION.ask({"repo": DICT_MODELS[model]["repo"]})
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()


def transcribe(wav_path, model="base", lang="", timeout=600):
    """Texto de una grabación (si falta el modelo elegido, lo descarga antes). `lang`: el ajuste «Idioma del dictado»
    ('' = el de la interfaz, 'auto' = detectarlo, o un código). Una grabación hecha por Recorder se borra al terminar."""
    try:
        if not stt_ready():
            raise RuntimeError(tr("El dictado aún no está preparado."))
        model = resolve_model(model)
        ensure_model(model)
        lang = dictation_lang(lang)
        q = {"repo": DICT_MODELS[model]["repo"], "path": os.path.abspath(wav_path), "own": True, "lang": lang,
             "prompt": PROMPTS.get(lang, "Jayth.")}
        try:
            return DICTATION.ask(q, timeout)["text"]
        except RuntimeError as e:
            if getattr(e, "content", False):
                raise
            return DICTATION.ask(q, timeout)["text"]       # un tropiezo del proceso encendido: otra vez, con uno nuevo
    finally:
        if wav_path in _OWN:                               # es la voz del usuario: no se queda en la carpeta temporal
            _OWN.discard(wav_path)
            try:
                os.remove(wav_path)
            except OSError:
                pass


MEDIA_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma", ".amr", ".aiff", ".aif", ".mka",
             ".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".wmv", ".mpg", ".mpeg", ".3gp", ".ts"}


def transcribe_file(path, lang="", stamps=True, progress=None, stop=None):
    """El texto de un audio o un vídeo, dure lo que dure: {"text", "segments": [{"start", "end", "text"}], "lang",
    "seconds"}. Con `stamps`, cada párrafo del texto empieza por su momento ([12:05]). `lang`: código del idioma ('' = lo
    detecta). `progress(segundos, total, última frase)`; `stop` (Event) lo cancela. No descarga nada: si falta el modelo
    del dictado, lo dice."""
    from . import core, i18n
    if not os.path.isfile(path):
        raise RuntimeError(tr("No existe el archivo %s.") % path)
    model = resolve_model(core.SET.snapshot().get("voice_model") or "auto")
    have = sorted((k for k in DICT_MODELS if model_ready(k)), key=lambda k: DICT_MODELS[k]["mb"])
    if not stt_ready() or not have:
        raise RuntimeError(tr("Para transcribir hace falta el dictado, que aún no está preparado: pulsa el micrófono del chat "
                              "y se descarga una sola vez (%s).") % i18n.size(dictation_size() * 1000 * 1000))
    model = model if model in have else have[-1]
    lang = "" if str(lang or "").lower() == "auto" else str(lang or "").strip().lower()
    q = {"repo": DICT_MODELS[model]["repo"], "path": os.path.abspath(path), "lang": lang, "follow": True}
    if lang in PROMPTS:
        q["prompt"] = PROMPTS[lang].split("Jayth", 1)[1].lstrip(".。，, ")
    with Cut(stop) as cut:
        r = FILES.ask(q, 900, progress, cut)
    return {"text": transcript(r["segments"], stamps), "segments": r["segments"], "lang": r["language"], "seconds": r["seconds"]}


def clock(s):
    s = int(s)
    return "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60) if s >= 3600 else "%02d:%02d" % (s // 60, s % 60)


def transcript(segments, stamps=True):
    """Las frases, en párrafos: uno nuevo tras una pausa o cuando el anterior ya es largo."""
    out, cur, at, end = [], "", 0.0, 0.0
    for g in segments:
        if cur and (g["start"] - end >= 1.5 or len(cur) > 600) and (cur[-1] in _ENDS or len(cur) > 1200):
            out.append((at, cur))
            cur = ""
        if not cur:
            at = g["start"]
        cur = (cur + " " + g["text"]).strip()
        end = g["end"]
    if cur:
        out.append((at, cur))
    return "\n\n".join(("[%s] " % clock(a) if stamps else "") + t for a, t in out)


def srt(segments, width=84):
    """Subtítulos .srt: las frases largas se reparten en varios, cada uno el tiempo que le toca por su longitud."""
    def ms(s):
        n = max(0, int(round(s * 1000)))
        return "%02d:%02d:%02d,%03d" % (n // 3600000, n // 60000 % 60, n // 1000 % 60, n % 1000)
    out = []
    for g in segments:
        lines, cjk = [""], bool(re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", g["text"]))
        wide = width // 2 if cjk else width                # en japonés y chino cada letra ocupa el doble y no hay espacios
        for w in (list(g["text"]) if cjk else g["text"].split()):
            sep = "" if cjk or not lines[-1] else " "
            if lines[-1] and len(lines[-1]) + len(w) + 1 > wide:
                lines.append(w)
            else:
                lines[-1] += sep + w
        n, t = sum(len(x) for x in lines) or 1, g["start"]
        for x in lines:
            d = (g["end"] - g["start"]) * len(x) / n
            out.append("%d\n%s --> %s\n%s\n" % (len(out) + 1, ms(t), ms(t + d), x))
            t += d
    return "\n".join(out)


_OWN = set()                               # grabaciones del dictado hechas por Recorder: se borran al transcribirlas


class Recorder:
    """Graba del micrófono predeterminado a un WAV de 16 bits."""

    def __init__(self):
        self.src, self.buf, self.fmt = None, None, None

    @staticmethod
    def available():
        try:
            from PySide6.QtMultimedia import QMediaDevices
            return bool(QMediaDevices.audioInputs())
        except Exception:
            return False

    def start(self):
        from PySide6.QtMultimedia import QMediaDevices, QAudioSource, QAudioFormat
        from PySide6.QtCore import QBuffer, QIODevice
        dev = QMediaDevices.defaultAudioInput()
        if dev.isNull():
            raise RuntimeError(tr("No encuentro ningún micrófono."))
        fmt = QAudioFormat()
        fmt.setSampleRate(16000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.Int16)
        if not dev.isFormatSupported(fmt):
            fmt = dev.preferredFormat()
        self.fmt = fmt
        self.buf = QBuffer()
        self.buf.open(QIODevice.ReadWrite)
        self.src = QAudioSource(dev, fmt)
        self.src.start(self.buf)

    def recording(self):
        return self.src is not None

    MAX_BYTES = 115 * 1000 * 1000                  # en memoria: una hora a 16 kHz (menos si el micrófono solo da más calidad)

    def full(self):
        """¿Hay ya tanto grabado que toca pasarlo a texto? (Antes el dictado se cortaba siempre a los tres minutos.)"""
        return self.buf is not None and self.buf.size() >= self.MAX_BYTES

    def level(self):
        """Volumen de los últimos 60 ms (0 a 1), para dibujar la onda mientras se graba."""
        if self.src is None or self.buf is None:
            return 0.0
        from PySide6.QtMultimedia import QAudioFormat
        fmt = self.fmt
        sf = fmt.sampleFormat()
        width = {QAudioFormat.Float: 4, QAudioFormat.Int32: 4, QAudioFormat.UInt8: 1}.get(sf, 2)
        n = max(1, int(fmt.sampleRate() * fmt.channelCount() * 0.06)) * width
        raw = bytes(self.buf.buffer().right(n))
        cnt = len(raw) // width
        if not cnt:
            return 0.0
        raw = raw[:cnt * width]
        if sf == QAudioFormat.Float:
            vals = struct.unpack("<%df" % cnt, raw)
        elif sf == QAudioFormat.Int32:
            vals = [v / 2147483648.0 for v in struct.unpack("<%di" % cnt, raw)]
        elif sf == QAudioFormat.UInt8:
            vals = [(b - 128) / 128.0 for b in raw]
        else:
            vals = [v / 32768.0 for v in struct.unpack("<%dh" % cnt, raw)]
        rms = (sum(v * v for v in vals) / cnt) ** 0.5
        return min(1.0, (rms / 0.2) ** 0.6)            # la voz normal llena media barra; un grito, la barra entera

    def cancel(self):
        if self.src is not None:
            self.src.stop()
        self.src, self.buf = None, None

    def stop(self, path=None):
        """Detiene la grabación y devuelve la ruta del WAV (o None si no se grabó nada)."""
        from PySide6.QtMultimedia import QAudioFormat
        if self.src is None:
            return None
        self.src.stop()
        raw = bytes(self.buf.data())
        fmt, self.src, self.buf = self.fmt, None, None
        ch, rate, sf = fmt.channelCount(), fmt.sampleRate(), fmt.sampleFormat()
        if sf == QAudioFormat.Float:
            n = len(raw) // 4
            vals = struct.unpack("<%df" % n, raw[:n * 4])
            pcm = struct.pack("<%dh" % n, *(max(-32768, min(32767, int(v * 32767))) for v in vals))
        elif sf == QAudioFormat.Int32:
            n = len(raw) // 4
            pcm = struct.pack("<%dh" % n, *(v >> 16 for v in struct.unpack("<%di" % n, raw[:n * 4])))
        elif sf == QAudioFormat.UInt8:
            pcm = struct.pack("<%dh" % len(raw), *((b - 128) << 8 for b in raw))
        else:
            pcm = raw
        if len(pcm) < rate * ch * 2 * 0.3:           # menos de 0,3 s: nada que transcribir
            return None
        if not path:                                 # (una por dictado: dos ventanas no se pisan)
            fd, path = tempfile.mkstemp(prefix="jayth_dictado_", suffix=".wav")
            os.close(fd)
            _OWN.add(path)
            try:                                     # la que dejaban las versiones anteriores
                os.remove(os.path.join(tempfile.gettempdir(), "jayth_dictado.wav"))
            except OSError:
                pass
        with wave.open(path, "wb") as w:
            w.setnchannels(ch)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm)
        return path


# ---------------------------------------------------------------- lectura (texto a voz)
# Lo que se ve en el chat no es lo que hay que decir: una respuesta trae Markdown, código, rutas, comandos, tablas,
# enlaces, emojis, comillas y abreviaturas. speakable() lo convierte en prosa (estructura, igual en todos los idiomas)
# y spoken() lo ajusta al idioma de la voz (abreviaturas, símbolos, unidades y cómo se pronuncian algunas palabras).
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U00002B00-\U00002BFF\u23E9-\u23FA\u231A\u231B️‍⃣]")
_PATH = re.compile(r"(?<![\w/\\€$£%)])(?!\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}\b)(?:[A-Za-z]:[\\/]|\\\\|~[\\/]|\.{1,2}[\\/]|/(?=[\w.-]+/))[^\s`\"'«»“”<>|,;)]+"
                   r"|(?<![\w./\\-])(?!\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}\b)(?:[\w.-]+[\\/]){2,}[\w.-]+")
# «src/jayth/voice.py» es una ruta y «inglés/francés/alemán» una lista: de una ruta se dice solo el nombre, así que hay
# que estar seguro. Lo delatan la barra invertida, una extensión, un guion bajo o una carpeta de las de siempre
_PATH_SIGN = re.compile(r"(?i)\\|\.[a-z]\w{0,5}$|_|(?:^|/)(?:src|usr|etc|var|bin|lib|home|opt|tmp|mnt|dev|app|apps|docs?|tests?|dist|build|"
                        r"public|assets|static|packages|components|node_modules|scripts|config|data|models|images|users|downloads)/|/\.")
_HTML = re.compile(r"</?(?:a|abbr|article|aside|audio|b|big|blockquote|body|br|button|center|code|dd|del|details|div|dl|dt|em|embed|figcaption|"
                   r"figure|font|footer|form|h[1-6]|head|header|hr|html|i|iframe|img|input|ins|kbd|label|li|link|main|mark|meta|nav|object|ol|"
                   r"option|p|picture|pre|q|s|samp|script|section|select|small|source|span|strike|strong|style|sub|summary|sup|svg|table|"
                   r"tbody|td|textarea|tfoot|th|thead|title|tr|tt|u|ul|var|video)(?:\s+[\w:-]+(?:\s*=\s*(?:\"[^\"\n]*\"|'[^'\n]*'|[^\s\"'<>]+))?)*"
                   r"\s*/?>|<!--.*?-->|<!doctype[^>]*>", re.I | re.S)
_URL = re.compile(r"\b(?:https?://|www\.)([^\s/)>\]]+)[^\s)>\]]*")
_CODE_LANGS_SHELL = {"bash", "sh", "shell", "zsh", "powershell", "ps1", "pwsh", "cmd", "bat", "console", "terminal"}
_ENDS = ".!?…:;,。！？，；：、"


def _path_words(m):
    """Una ruta, por su último nombre; una lista de palabras con barras, entera."""
    p = m.group(0)
    if re.match(r"[A-Za-z]:|[\\/~.]", p) or _PATH_SIGN.search(p.rstrip(".,:;")):
        return _base(p)
    return p.replace("/", ", ")


def _base(path):
    """De una ruta, lo que se dice: el nombre del archivo o de la carpeta."""
    p = path.rstrip("\\/")
    return re.split(r"[\\/]", p)[-1] or p


def _inline_code(code):
    """Lo que se dice de un `código en línea`: un nombre se lee (sin guiones bajos); de un comando, el programa y su
    orden («npm install», no sus opciones ni rutas); una ruta, el nombre del archivo; algo ilegible, nada."""
    c = code.strip()
    if not c:
        return ""
    if re.fullmatch(r"[A-Za-z]:[\\/]?", c):                                    # una unidad: «E:» → «E»
        return c[0].upper()
    tag = re.match(r"</?([A-Za-z][\w-]*)[^>]*>", c)                           # «</script>», «<b>x</b>» → «script», «b»
    if tag:
        return tag.group(1)
    if _PATH.fullmatch(c) or (re.search(r"[\\/]", c) and " " not in c) or \
            re.match(r"^(?:[A-Za-z]:[\\/]|\\\\|~[\\/]|\.{1,2}[\\/])", c):          # una ruta (también con espacios)
        return re.sub(r"(?<=[A-Za-z0-9])_(?=[A-Za-z0-9])", " ", _base(c))
    call = re.match(r"^([A-Za-z_][\w.]*)\(.*\)$", c)                         # media(numeros) → «media»
    if call:
        return re.sub(r"(?<=[A-Za-z0-9])_(?=[A-Za-z0-9])", " ", call.group(1).split(".")[-1])
    if " " in c:
        words = []
        for w in c.split():                              # el programa y sus órdenes; las opciones y rutas, no
            if w.startswith("-") or re.search(r"[\\/:=]", w):
                continue
            if not re.fullmatch(r"[A-Za-z][\w.+-]*", w) or len(words) == 4:
                break
            words.append(w)
        first = c.split()[0]
        return " ".join(words) or (_base(first) if re.search(r"[\\/]", first) else "")
    if len(c) <= 48 and _FILE_RE.fullmatch(c):
        return c                                       # un nombre de archivo: spoken() lo dice con su extensión
    if len(c) <= 48 and re.fullmatch(r"[\w.+#@-]+", c):
        return re.sub(r"(?<=[A-Za-z0-9])_(?=[A-Za-z0-9])", " ", c)
    return ""


# un tramo que quizá está en otro idioma: \x02<tipo o idioma>\x1f<texto>\x03 (c: código, q: entre comillas). spoken()
# decide su idioma; al leer, cada tramo suena en el suyo con la misma voz
_MARK = re.compile("\x02([a-z]{1,2})\x1f(.*?)\x03", re.S)


def _mark(kind, text):
    text = (text or "").strip()
    return "\x02%s\x1f%s\x03" % (kind, text) if text else ""


def plain(txt):
    """El texto sin las marcas de idioma (para la voz del sistema, Azure, un servidor por API o para mostrarlo)."""
    return re.sub("[\x06\x07\x0e\x0f]", "", re.sub("\x04(\\w+)\x05", r"\1.", _MARK.sub(lambda m: m.group(2), txt or "")))


def runs(txt, lang):
    """[(texto, idioma)] seguidos: los tramos marcados en su idioma y el resto en `lang` (los iguales, juntos)."""
    out, pos = [], 0
    for m in _MARK.finditer(txt or ""):
        if m.start() > pos:
            out.append((txt[pos:m.start()], lang))
        out.append((m.group(2), m.group(1) if m.group(1) in TTS_LANGS else lang))
        pos = m.end()
    if pos < len(txt or ""):
        out.append((txt[pos:], lang))
    merged = []
    for t, l in out:
        if not re.search(r"\w", t):                       # solo espacios o puntuación («.», «。»): con el tramo anterior
            if merged:                                     # (un modelo de voz que recibe solo «.» se inventa sonidos)
                merged[-1] = (merged[-1][0] + t, merged[-1][1])
            continue
        if merged and merged[-1][1] == l:
            merged[-1] = (merged[-1][0] + t, l)
        else:
            merged.append((t, l))
    return [(t.strip(), l) for t, l in merged if t.strip()]


def _table(rows):
    """Una tabla Markdown leída por filas: «celda, celda, celda.»; las muy largas, las primeras y cuántas faltan."""
    flag = lambda c: "\x06" if re.fullmatch("[✅✔✓☑]\ufe0f?", c) else "\x07" if re.fullmatch("[❌✖✗✘]\ufe0f?", c) else c    # sí y no
    cells = [[flag(c.strip()) for c in r.strip().strip("|").split("|")] for r in rows]
    cells = [r for r in cells if not all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r)]
    out = [", ".join(c for c in r if c) + "." for r in cells[:7] if any(r)]
    if len(cells) > 7:
        out.append(tr("Y %d filas más.") % (len(cells) - 7))
    return "\n".join(out)


def speakable(md):
    """Texto de una respuesta convertido en prosa para leerla en voz alta: sin formato, sin código (se dice que lo hay),
    sin rutas ni enlaces largos, con las tablas por filas y cada título o punto de una lista como su propia frase.
    Los párrafos quedan separados por una línea en blanco (ahí la lectura hace una pausa algo mayor)."""
    t = (md or "").replace("\r\n", "\n").replace("\r", "\n")
    blocks = []

    def code_block(m):
        blocks.append(1)
        return "\n\n\x00%s\x00\n\n" % tr("bloque de código")
    t = re.sub(r"^[ \t]*(```|~~~)[^\n]*\n.*?(?:^[ \t]*\1[ \t]*$|\Z)", code_block, t, flags=re.S | re.M)
    t = re.sub(r"<think>.*?</think>", " ", t, flags=re.S)
    if "&" in t:
        t = html.unescape(t).replace("\xa0", " ")                                 # &amp; &nbsp; &lt;
    lines, out, tab = t.split("\n"), [], []
    for ln in lines + [""]:
        if re.match(r"^\s*\|.*\|\s*$", ln):
            tab.append(ln)
            continue
        if tab:
            out += ["", _table(tab), ""]
            tab = []
        out.append(ln)
    t = "\n".join(out)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)                                  # imágenes
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)                               # enlaces: su texto
    t = re.sub(r"\[\^[\w-]+\]:?", "", t)                                          # llamadas a notas al pie
    t = re.sub(r"(?m)^(\s*[-*+]\s+)\[([ xX])\]\s+", lambda m: m.group(1) + ("\x0f: " if m.group(2) == " " else "\x0e: "), t)
    t = re.sub(r"`([^`\n]+)`", lambda m: _mark("c", _inline_code(m.group(1))), t)
    t = _URL.sub(lambda m: re.sub(r"^www\.", "", m.group(1)).rstrip(".,:;!?") + (m.group(0)[-1] if m.group(0)[-1] in ".,:;!?" else ""),
               t)                                                                # direcciones: solo el sitio
    t = _HTML.sub(" ", t)                                                        # etiquetas HTML sueltas
    t = _PATH.sub(_path_words, t)
    t = re.sub(r"\s*(?:→|⟶|=>|->|⇒|➜|➔|➡️?|›)\s*", ", ", t)
    t = _EMOJI.sub("", t)
    t = re.sub(r"<([^\W\d][\w .-]{0,38})>", r"\1", t)                              # «<tu nombre>»: un hueco para rellenar, se lee
    t = re.sub(r"(?<!\w)[:;]-?[)(DPp](?!\w)", "", t)                              # :) ;-)
    t = re.sub(r"[\[\]]", "", t)                                                  # corchetes que no eran un enlace
    t = re.sub(r"\\+", " ", t)                                                     # barras invertidas de rutas a medias
    t = re.sub(r"(?m)^\s*[—–]\s*(?=\S)", "", t)                                   # raya de diálogo
    t = re.sub(r"\s+(?:[—–]|--)\s+|\s*—\s*|(?<=[^\s\d])[ \t]+-[ \t]+(?=\S)", ", ", t)
    t = re.sub(r"[ \t]+[·•|][ \t]+", ", ", t)
    t = re.sub(r"«([^«»\n]{1,200})»|“([^“”\n]{1,200})”|„([^„“\n]{1,200})“|\"([^\"\n]{1,200})\"|「([^「」\n]{1,200})」",
               lambda m: _mark("q", next(g for g in m.groups() if g is not None)), t)
    t = re.sub(r"[«»“”„\"「」『』]", "", t)
    t = re.sub(r"(?<![\w])'|'(?![\w])", "", t)                                    # comillas simples, no apóstrofos
    # «A. Pérez» al principio de una línea es un nombre; «A.» y debajo «B.», dos opciones
    letters = {m.group(1).upper() for m in re.finditer(r"(?m)^\s*(?:[-*+•]\s+)?(?:\*\*|__)?([A-Za-z])\.(?:\*\*|__)?\s", t)}
    paras, cur = [], []
    for ln in t.split("\n"):
        s = ln.strip()
        if not s or re.fullmatch(r"[-*_=]{3,}", s):
            if cur:
                paras.append(" ".join(cur))
                cur = []
            continue
        head = re.match(r"^#{1,6}\s+", s)
        s = re.sub(r"^((?:#{1,6}|[-*+•])\s+)?(\*\*|__)(?=\S)", r"\1", s)        # «**B) …**»: la negrita no tapa la opción
        lab = re.match(r"^(?:[-*+•]\s+)?(\d{1,3}|[A-Za-z])[.)](?:\*\*|__)?\s+(?=\S)", s)                  # 1. / 2) / a) / B.: una opción o un paso
        if lab and lab.group(1).isalpha() and "." in lab.group(0) and len(letters) < 2:
            lab = None
        if lab:                                  # su letra o número, con pausa: «Opción B. …», «2. …» (ver _label)
            s = "\x04%s\x05 %s" % (lab.group(1).upper(), s[lab.end():])
        s = re.sub(r"^(?:#{1,6}|>+|[-*+•])\s+", "", s)
        s = re.sub(r"(?<!\w)(?:[*_]{1,3}|~~)(?=\S)|(?<=\S)(?:[*_]{1,3}|~~)(?!\w)", "", s)      # negritas, cursivas y tachado
        s = re.sub(r"(?<=[A-Za-z0-9])_(?=[A-Za-z0-9])", " ", s)
        s = re.sub(r"[ \t]+", " ", s).strip()
        if not s:
            continue
        if s[-1] not in _ENDS:
            # cada línea es una frase (títulos, opciones, líneas sin punto final)
            s += "。" if re.search("[\u3040-\u30ff\u4e00-\u9fff][\"'」』)）\x03]*$", s) else "."
        if head:                                                                 # un título abre su propio párrafo
            if cur:
                paras.append(" ".join(cur))
            paras.append(s)
            cur = []
            continue
        cur.append(s)
    if cur:
        paras.append(" ".join(cur))
    res, last_code = [], False
    for p in paras:                                                              # varios bloques seguidos: se dice una vez
        code = p.startswith("\x00")
        if code and last_code:
            continue
        res.append("(%s)" % p.strip("\x00.") if code else p)
        last_code = code
    return "\n\n".join(res).strip()


# cómo suenan en español nombres y siglas que una voz española leería letra a letra o a la española
_SAY_ES = {"Jayth": "Yait", "jayth": "Yait", "JAYTH": "Yait", "README": "Ridmi", "ChatGPT": "Chat ye pe te", "GitHub": "Guit jab", "YouTube": "Yutub", "WhatsApp": "Guasap", "Google": "Gúgol",
           "Microsoft": "Máicrosoft", "Windows": "Uíndous", "Python": "Páiton", "JSON": "yéison", "PDF": "pe de efe",
           "USB": "u ese be", "CPU": "ce pe u", "GPU": "ge pe u", "API": "a pe i", "URL": "u erre ele", "PC": "pe ce",
           "IA": "i a", "llama.cpp": "llama ce pe pe", "Hugging Face": "Jáguin Feis", "software": "sóftuer",
           "hardware": "járduer", "online": "onláin", "email": "imeil", "e-mail": "imeil", "Chrome": "Crom",
           "iPhone": "áifon", "Wi-Fi": "uaifai", "macOS": "mac o ese", "OpenAI": "Open ei ai", "Claude": "Clod",
           "Gemini": "Yéminai", "Word": "Güord", "PowerPoint": "Páuer point", "Outlook": "Áutluk", "Gmail": "Ge meil",
           "Facebook": "Féisbuk", "Azure": "Ázur", "Qwen": "Chuen", "VoxCPM2": "Vox ce pe eme dos", "ZONOS3": "Zonos tres",
           "Kokoro": "Kokoro", "SSD": "ese ese de", "RAM": "ram", "HTML": "hache te eme ele", "CSS": "ce ese ese",
           "SQL": "ese cu ele", "FAQ": "preguntas frecuentes", "OK": "okey", "ok": "okey", "Ok": "okey"}
_SAY = {"es": _SAY_ES, "en": {"Jayth": "Jayth", "llama.cpp": "llama C P P", "GUI": "G U I"}}


_DOT = {l: s["dot"] for l, s in habla.SYM.items()}
_EXT = {"es": {"py": "pai", "js": "jota ese", "ts": "te ese", "md": "eme de", "json": "yéison", "txt": "te equis te",
               "pdf": "pe de efe", "docx": "doc equis", "doc": "doc", "xlsx": "excel", "xls": "excel", "csv": "ce ese uve",
               "html": "hache te eme ele", "css": "ce ese ese", "png": "pe ene ge", "jpg": "jota pe ge", "jpeg": "jota pe ge",
               "gif": "gif", "mp3": "eme pe tres", "mp4": "eme pe cuatro", "wav": "uav", "zip": "zip", "exe": "exe",
               "gguf": "ge ge u efe", "yml": "yámel", "yaml": "yámel", "sh": "ese hache", "ps1": "pe ese uno", "bat": "bat",
               "sql": "ese cu ele", "pptx": "pauer point", "svg": "ese uve ge", "xml": "equis eme ele", "log": "log",
               "cpp": "ce pe pe", "java": "yava", "rs": "erre ese", "kt": "ca te", "ini": "ini", "toml": "toml",
               "vue": "viu", "jsx": "jota ese equis", "tsx": "te ese equis", "php": "pe hache pe", "env": "env"},
        "en": {"py": "pie", "js": "J S", "ts": "T S", "md": "M D", "json": "jason", "txt": "text", "pdf": "P D F",
               "docx": "doc X", "xlsx": "X L S X", "csv": "C S V", "html": "H T M L", "css": "C S S", "png": "P N G",
               "jpg": "jay peg", "jpeg": "jay peg", "mp3": "M P 3", "mp4": "M P 4", "wav": "wave", "gguf": "G G U F",
               "yml": "yaml", "sh": "S H", "ps1": "P S 1", "sql": "sequel", "svg": "S V G", "xml": "X M L", "cpp": "C P P"}}
_EXTS = sorted(set(_EXT["es"]) | set(_EXT["en"]) | {"pdf", "docx", "xlsx", "pptx", "csv", "txt", "md", "png", "jpg", "mp3", "mp4", "wav"},
               key=len, reverse=True)
_FILE_RE = re.compile(r"(?<![\w.])([\w-]{1,60})\.(%s)\b" % "|".join(_EXTS))


def _filename(m, lang):
    """«voice.py» → «voice punto pai»; «informe_final.pdf» → «informe final punto pe de efe»."""
    stem, ext = m.group(1).replace("_", " ").replace("-", " "), m.group(2)
    return "%s %s %s" % (stem, _DOT.get(lang, "."), _EXT.get(lang, {}).get(ext, ext))


def _span_lang(span, lang, code=False):
    """Idioma de un tramo marcado. Un comando o un nombre en código es inglés (salvo que se lea en otro idioma); una
    frase entre comillas, el que delaten sus palabras (si no está claro, el del texto)."""
    t = span.lower()
    if code:
        if _FILE_RE.search(span) or not re.fullmatch(r"[a-z0-9 .+#@_-]+", t):
            return lang
        return "en"
    words = re.findall(r"[a-záéíóúüñàâäçèêëîïôöùûœãõß']+", t)
    if len(words) < 2:
        return lang
    score = {l: sum(1 for w in words if w in s) for l, s in _WSETS.items()}
    for l, chars in _CHARS.items():
        score[l] += 3 * sum(t.count(c) for c in chars)
    best = max(score, key=score.get)
    return best if best != lang and score[best] >= 1 and score[best] > score.get(lang, 0) else lang


def _tidy_punct(t):
    """Signos dobles que quedan al quitar código o rutas («,,», «. .»)."""
    t = re.sub(r"([,;:])(\s*[,;:])+", r"\1", t)
    t = re.sub(r"\.(\s*[.,;:])+(?!\.)", ".", t)
    return re.sub(r"\(\s*\)", "", t)


def spoken(txt, lang):
    """El texto ya en prosa (speakable) ajustado al idioma de la voz: abreviaturas, símbolos, unidades, fechas, nombres
    de archivo y la pronunciación de algunos nombres y siglas. Los tramos en otro idioma (un comando, una frase en
    inglés entre comillas) quedan marcados con el suyo y se ajustan a él."""
    out, pos = [], 0
    for m in _MARK.finditer(txt or ""):
        out.append(_spoken(txt[pos:m.start()], lang))
        span = m.group(2)
        l = _span_lang(span, lang, code=m.group(1) == "c")
        out.append(_spoken(span, lang) if l == lang else "\x02%s\x1f%s\x03" % (l, _spoken(span, l, say=False)))
        pos = m.end()
    out.append(_spoken((txt or "")[pos:], lang))
    t = _tidy_punct("".join(out))
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r" ([,.;:!?])(?!\d)", r"\1", t).strip(" ,")


_CODE_WORD = {"es": "un código", "en": "a code", "pt": "um código", "fr": "un code", "de": "ein Code", "it": "un codice", "ja": "コード",
              "zh": "一段代码"}
_OPTION = {"es": "Opción", "en": "Option", "pt": "Opção", "fr": "Option", "de": "Option", "it": "Opzione", "ja": "選択肢", "zh": "选项"}


def _label(m, lang):
    """La etiqueta de una opción o un paso, separada de lo que sigue: «Opción B.» o «2.» (antes, «B:» sonaba pegado a
    la palabra siguiente)."""
    x = m.group(1)
    if x.isdigit():
        return "%s." % x
    return "%s %s." % (_OPTION[lang], x) if lang in _OPTION else "%s." % x


def _spoken(txt, lang, say=True):
    t = re.sub("\x04(\\w+)\x05", lambda m: _label(m, lang), txt or "")
    code = _CODE_WORD.get(lang, "")
    t = re.sub(r"\b0x[0-9A-Fa-f]{2,}\b", code, t)                                 # 0x8001010d: leerlo no dice nada
    t = re.sub(r"\b(?=[a-f]*\d)(?=\d*[a-f])[0-9a-f]{7,40}\b", code, t)            # huellas y commits (b4eeddd017c9)
    t = habla.say(t, lang)
    for a, b in sorted(_SAY.get(lang, {}).items(), key=lambda kv: -len(kv[0])) if say else ():
        t = re.sub(r"(?<![\w.])%s%s(?![\w])" % (re.escape(a), "s?" if a.isupper() else ""), b, t)      # (APIs, PDFs)
    t = _FILE_RE.sub(lambda m: _filename(m, lang), t)
    t = re.sub(r"\b[A-ZÁÉÍÓÚÑ]{2,}(?:\s+[A-ZÁÉÍÓÚÑ]{2,})+\b",                # «CARRERA DE AUTOS»: una frase en mayúsculas
               lambda m: m.group(0).lower().capitalize() if re.search(r"[A-ZÁÉÍÓÚÑ]{4,}", m.group(0)) else m.group(0), t)
    t = re.sub(r"\b[A-ZÁÉÍÓÚÑ]{5,}\b", lambda m: m.group(0).capitalize() if re.search("[AEIOUÁÉÍÓÚ]", m.group(0)) else m.group(0),
               t)                                                                # «CARRERA» se dice, no se deletrea (HTTPS sí)
    t = re.sub(r"(?<![\w.])\.([a-z][a-z0-9]{1,15})\b", lambda m: "%s %s" % (_DOT.get(lang, "."), m.group(1)), t)   # .env
    t = re.sub(r"\b[A-Za-z][a-z0-9]+(?:[A-Z][a-z0-9]+)+\b",                     # ErrorNoEncontrado → Error No Encontrado
               lambda m: re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", m.group(0)), t)
    return t


# ---------------------------------------------------------------- idioma del texto
TTS_LANGS = ("es", "en", "pt", "fr", "de", "it", "ja", "zh")
_WORDS = {
    "es": "el la los las que de y en es para con un una por no se lo del al como más pero su este esta muy también hay está son "
          "tu te mi soy eres así cuando qué cómo hola gracias mis tus sus nuestro nuestra",
    "en": "the and is are you to of in that it for with this be on not have was your can will what an as at by from or i i'm "
          "how when hi thanks my our their",
    "pt": "o a os as que de e em é para com um uma por não se do da dos das no na como mais mas seu sua você está são também "
          "eu sou olá obrigado meu minha meus minhas",
    "fr": "le la les des de et en est pour avec un une par pas ne se du au aux que qui dans sur plus mais vous nous il elle ce "
          "cette je suis bonjour merci mon ma mes",
    "de": "der die das und ist nicht ein eine zu den mit von für auf sich dem des im ich sie es wir auch wie aber oder bin "
          "hallo danke mein meine",
    "it": "il lo la gli le di e che è per con un una non si del della nel al come più ma sono anche questo questa ciao "
          "grazie mio mia miei",
}
_WSETS = {l: set(w.split()) for l, w in _WORDS.items()}
_CHARS = {"es": "ñ¿¡", "pt": "ãõ", "de": "äöüß", "fr": "èêëœàùî"}       # letras que delatan el idioma


def detect_lang(txt, prior=""):
    """Idioma de un texto para leerlo con la voz que corresponde: uno de TTS_LANGS. `prior` (el idioma de la interfaz)
    decide si el texto es corto o dudoso; así «Hola, ¿qué tal?» no se lee con una voz inglesa."""
    t = (txt or "").lower()
    prior = prior if prior in TTS_LANGS else ""
    if re.search(r"[぀-ヿ]", t):                              # hiragana o katakana
        return "ja"
    if len(re.findall(r"[一-鿿]", t)) >= 2:
        return "ja" if prior == "ja" else "zh"
    words = re.findall(r"[a-záéíóúüñàâäçèêëîïôöùûœãõß']+", t)
    score = {l: sum(1 for w in words if w in s) for l, s in _WSETS.items()}
    for l, chars in _CHARS.items():
        score[l] += 3 * sum(t.count(c) for c in chars)
    best = max(score, key=score.get)
    if score[best] < 2:                                                # muy corto: manda el idioma de la interfaz
        return prior or (best if score[best] else "en")
    if prior and score.get(prior, 0) >= 0.8 * score[best]:
        return prior
    return best


def _limit(out, first, rest):
    """Largo máximo del siguiente trozo: el primero corto y cada uno, como mucho, el doble del anterior."""
    return first if not out else min(rest, max(first, 2 * len(out[-1][0])))


_SENT = re.compile(r"(?<=[.!?…])\s+(?=[^\sa-zà-ÿ])|(?<=[。！？])(?![」』）\s])")      # en japonés y chino no hay espacio tras el punto
# un punto que no cierra la frase: «am 15.» + «Dezember», «J.» + «K. Rowling»
_NOT_END = re.compile(r"(?<![\w.,])\d{1,2}\.$|(?<!\w)(?<!%s )[A-ZÁÉÍÓÚÑ]\.$" % " )(?<!".join(sorted(set(_OPTION.values()))))
_AFTER_NUM = tuple(habla.MONTHS["de"][0].split()) + ("Jahrhundert", "Platz", "Mal", "Stock", "Kapitel")


def _sentences(para):
    """Las frases de un párrafo. Un tramo en otro idioma no se parte."""
    out = []
    for x in _SENT.split(para):
        x = (x or "").strip()
        if not x:
            continue
        end = _NOT_END.search(out[-1]) if out else None
        if out and (out[-1].count("\x02") > out[-1].count("\x03") or
                    end and (not end.group(0)[0].isdigit() or x.startswith(_AFTER_NUM))):
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def _cut(x, maxlen):
    """Dónde partir una frase más larga que `maxlen`: tras una coma o, si no hay, en un espacio (ni a mitad de una palabra
    ni, si se puede, de un tramo en otro idioma)."""
    whole = lambda i: x.count("\x02", 0, i) == x.count("\x03", 0, i)
    for marks, low in ((", ; : 、 ， ；".split(), 60), (" ", maxlen // 4)):
        for i in sorted({x.rfind(m + ("" if m in " 、，；" else " "), 0, maxlen) for m in marks}, reverse=True):
            if i > low and whole(i + 1):
                return i + 1
    return maxlen if whole(maxlen) else 0


def _pieces(x, maxlen):
    """Una frase en trozos de `maxlen` como mucho (uno, si cabe)."""
    out = []
    while len(x) > maxlen:
        cut = _cut(x, maxlen)
        if not cut:
            break
        out.append(x[:cut].strip())
        x = x[cut:].strip(" ,")
    return out + ([x] if x else [])


def speech_parts(txt, first=160, rest=420):
    """Trozos para leer de corrido y la pausa (ms) que va tras cada uno. Cada trozo son frases completas; un párrafo
    largo no se mezcla con el siguiente (tras él, una pausa algo mayor) y los cortos (puntos de una lista) se juntan
    para no cortar la lectura a cada línea. El primero es corto: empieza a sonar enseguida."""
    out, cur = [], ""
    paras = [p.strip() for p in re.split(r"\n\s*\n", txt or "") if p.strip()]
    for pi, para in enumerate(paras):
        for sent in _sentences(para):
            ps = _pieces(sent, rest)
            for j, x in enumerate(ps):
                # trozos que crecen poco a poco: cada uno se genera mientras suena el anterior (uno mucho más largo
                # dejaría un silencio); los de una frase larguísima no se juntan con nada
                if cur and (len(ps) > 1 or len(cur) + len(x) + 1 > _limit(out, first, rest)):
                    out.append((cur, PAUSE_SENT))
                    cur = ""
                if j < len(ps) - 1:
                    out.append((x, PAUSE_SENT))
                else:
                    cur = (cur + " " + x).strip()
        last = pi == len(paras) - 1
        if cur and (last or len(cur) >= _limit(out, first, rest) // 2):
            out.append((cur, 0 if last else PAUSE_PARA))
            cur = ""
    if cur:
        out.append((cur, 0))
    return out


def speech_units(txt, maxlen=420):
    """Las frases del texto, en orden, con si cierran un párrafo: [(frase, fin_de_párrafo)]. Una frase larguísima se
    parte por comas o espacios; un tramo en otro idioma no se parte."""
    units = []
    paras = [x.strip() for x in re.split(r"\n\s*\n", txt or "") if x.strip()]
    for pi, para in enumerate(paras):
        pieces = [p for x in _sentences(para) for p in _pieces(x, maxlen)]
        for j, x in enumerate(pieces):
            units.append((x, j == len(pieces) - 1 and pi < len(paras) - 1))
    return units


class Chunker:
    """Da los trozos de una lectura uno a uno según la velocidad medida de la voz (r: segundos que tarda en generar
    cada segundo de audio). Cada trozo debe estar listo antes de que acabe de sonar el anterior: con r 0,5 puede ser el
    doble de largo; con r 1 o más, del mismo largo o menor (y el colchón inicial cubre la diferencia)."""

    def __init__(self, units, first=160, cap=420, fixed=False):
        self.units, self.i, self.first, self.cap, self.prev, self.r = units, 0, first, cap, 0, None
        self.fixed = fixed            # cada petición cuesta un tiempo fijo (voz clonada): trozos grandes, siempre el tope

    def done(self):
        return self.i >= len(self.units)

    def next(self):
        if not self.prev:
            budget = self.first
        elif self.fixed:
            budget = self.cap
        else:
            budget = int(self.prev * 0.85 / max(self.r or 0.5, 0.25))
            budget = max(int(self.first * 0.8), min(self.cap, budget))
        cur, para_end = "", False
        while self.i < len(self.units):
            x, end = self.units[self.i]
            if cur and len(cur) + len(x) + 1 > budget:
                break
            cur = (cur + " " + x).strip()
            self.i += 1
            para_end = end
            if end and len(cur) >= budget // 2:           # un párrafo cerrado: aquí, la pausa algo mayor
                break
        self.prev = len(plain(cur))
        pause = 0 if self.done() else (PAUSE_PARA if para_end else PAUSE_SENT)
        return cur, pause

    def measured(self, gen, dur):
        x = gen / max(dur, 0.1)
        self.r = x if self.r is None else max(x, 0.6 * self.r + 0.4 * x)    # prudente: mejor creerla algo lenta


PAUSE_SENT, PAUSE_PARA = 80, 320                          # (el reproductor añade ~0,3 s al pasar de un trozo a otro)
PAUSE_RUN = 70                                            # entre tramos de distinto idioma dentro de una frase


def wav_seconds(path):
    """Duración de un WAV en segundos (0 si no es un WAV legible)."""
    import wave
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:
        return 0.0


def join_wavs(files, out):
    """Une varios WAV del mismo formato (los tramos de una frase) recortando el silencio de sus bordes."""
    import wave, shutil
    if len(files) == 1:
        if files[0] != out:
            shutil.move(files[0], out)
        return out
    params, frames = None, []
    for i, f in enumerate(files):
        _tidy_wav(f, PAUSE_RUN if i < len(files) - 1 else 0, keep_ms=25)
        with wave.open(f, "rb") as w:
            if params is None:
                params = w.getparams()
            frames.append(w.readframes(w.getnframes()))
    with wave.open(out, "wb") as w:
        w.setnchannels(params.nchannels)
        w.setsampwidth(params.sampwidth)
        w.setframerate(params.framerate)
        for fr in frames:
            w.writeframes(fr)
    for f in files:
        try:
            os.remove(f)
        except OSError:
            pass
    return out


class Cut:
    """El interruptor de una lectura: `cut()` corta desde otro hilo la petición de voz en marcha (quien la hace deja en
    `bind` cómo cortarla). Sin él, al parar una lectura el motor seguía generando el trozo a medias y la siguiente
    esperaba a que acabara (varios segundos con un modelo de voz sin gráfica). `with Cut(stop)` corta solo cuando se
    activa `stop` (el «Detener» del chat)."""

    def __init__(self, stop=None):
        import threading
        self.lock, self.off, self.undo, self.stop, self.over = threading.Lock(), False, None, stop, threading.Event()

    def __enter__(self):
        import threading
        if self.stop is not None:
            def watch():
                while not self.over.wait(0.2):
                    if self.stop.is_set():
                        return self.cut()
            threading.Thread(target=watch, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.over.set()

    def bind(self, undo):
        """Cómo cortar lo que empieza ahora (None al terminar). Si ya se cortó, no deja empezar."""
        with self.lock:
            self.undo = undo
            off = self.off
        if off and undo is not None:
            undo()
            raise RuntimeError(tr("Cancelado."))

    def cut(self):
        with self.lock:
            self.off, undo, self.undo = True, self.undo, None
        if undo is not None:
            try:
                undo()
            except Exception:                              # (la petición acabó justo ahora: no hay nada que cortar)
                pass


TONE_MAX, TAKES = 1.8, 3      # semitonos: una persona varía su tono menos de uno de una frase a otra


def synth_takes(p, part, out, speed, cfg, cut=None):
    """Como synth_runs, para archivos de audio y vídeos. Con una voz propia, el modelo a veces dice una frase mucho más
    aguda o más grave que la persona: esa se repite y se queda la toma que menos se aparta de su grabación."""
    synth_runs(p, part, out, speed, cfg, cut=cut)
    if p.get("kind") != "llama" or not p.get("ref"):
        return out
    from . import voces as VS
    best, other = VS.tone_off(out, p["ref"]), out + ".toma.wav"
    try:
        for n in range(1, TAKES):
            if best is None or best <= TONE_MAX:
                break
            synth_runs(p, part, other, speed, cfg, cut=cut, seed=100 + n)
            off = VS.tone_off(other, p["ref"])
            if off is not None and off < best:
                os.replace(other, out)
                best = off
    finally:
        if os.path.exists(other):
            os.remove(other)
    return out


def synth_runs(p, part, out, speed, cfg, cut=None, seed=None):
    """Un trozo (quizá con tramos en otros idiomas) → WAV con la voz de `p` (kokoro o llama). Kokoro lo convierte a
    fonemas tramo a tramo y lo dice de un tirón; los modelos de voz dicen cada tramo en su idioma y se unen. Con `cut`
    (Cut) se puede cortar a medias."""
    rs = runs(part, p["lang"])
    if p["kind"] == "kokoro":
        codes = [(t, (KOKORO_V.get(l) or KOKORO_V[p["lang"]])[0]) for t, l in rs]
        return KOKORO.synth_runs(codes, p["voice"], speed, out, cut)
    from . import voces as VS
    if p["lang"] != "en" and len(rs) > 1:
        # los modelos de voz ya dicen bien el inglés dentro de otro idioma (medido con Whisper: 83-100 %), y partir la
        # frase en tramos le añade pausas: el inglés se queda en la frase; se parte solo si hay otros idiomas
        rs2 = []
        for t, l in rs:
            l = p["lang"] if l == "en" else l
            if rs2 and rs2[-1][1] == l:
                rs2[-1] = (rs2[-1][0] + " " + t, l)
            else:
                rs2.append((t, l))
        rs = rs2
    files = []
    for i, (t, l) in enumerate(rs):
        f = out if len(rs) == 1 else "%s.%d.wav" % (out[:-4], i)
        if p.get("url"):                                  # el propio modelo del chat sabe hablar
            VS.tts_request(p["url"], t, l, f, voice=p.get("voice", ""), ref=p.get("ref", ""), speed=speed, cut=cut,
                           seed=seed)
        else:
            VS.LLAMA.synth(t, l, f, voice=p.get("voice", ""), ref=p.get("ref", ""), speed=speed,
                           mid=p.get("model") or "zonos3", cfg=cfg, cut=cut, seed=seed)
        files.append(f)
    return join_wavs(files, out)                         # ms de silencio entre trozos (más el natural de la voz)


def _tidy_wav(path, pause_ms=0, keep_ms=60):
    """Quita el silencio sobrante al principio y al final de un trozo (cada motor deja el suyo) y añade la pausa
    medida: así la lectura tiene siempre el mismo ritmo. Solo WAV de 16 bits; con otro formato no lo toca."""
    import wave, array, sys
    try:
        with wave.open(path, "rb") as w:
            p = w.getparams()
            if p.sampwidth != 2 or p.nframes == 0:
                return
            data = array.array("h", w.readframes(p.nframes))
    except Exception:
        return
    if sys.byteorder == "big":
        data.byteswap()
    ch = max(1, p.nchannels)
    n = len(data) // ch
    peak = max((abs(v) for v in data[::11]), default=0)
    thr = max(300, int(peak * 0.03))
    a = 0
    while a < n and all(abs(data[a * ch + c]) <= thr for c in range(ch)):
        a += 1
    b = n - 1
    while b > a and all(abs(data[b * ch + c]) <= thr for c in range(ch)):
        b -= 1
    if a >= b:
        return
    keep = int(p.framerate * keep_ms / 1000)
    a, b = max(0, a - keep), min(n, b + 1 + keep)
    new = data[a * ch:b * ch]
    new.extend(array.array("h", bytes(2 * ch * int(p.framerate * pause_ms / 1000))))
    if sys.byteorder == "big":
        new.byteswap()
    try:
        with wave.open(path, "wb") as w:
            w.setnchannels(p.nchannels)
            w.setsampwidth(2)
            w.setframerate(p.framerate)
            w.writeframes(new.tobytes())
    except Exception:
        pass


# ---------------------------------------------------------------- voces naturales
# Kokoro-82M (Apache 2.0): voces neuronales que funcionan en este equipo, sin internet; se descargan una vez (~400 MB)
# en un Python aislado, como el dictado. Azure Speech (Microsoft): las mismas voces de Edge, por su servicio oficial con
# la clave del usuario (tiene un nivel gratuito); el texto se envía a Microsoft.
# idioma → (código que entiende el servicio, (voz de mujer, nombre), (voz de hombre, nombre)). Kokoro no tiene voz de
# hombre en francés ni voces en alemán; en japonés y chino necesita otro lector de fonemas (ahí se usa la del sistema).
KOKORO_V = {"es": ("es", ("ef_dora", "Dora"), ("em_alex", "Álex")), "en": ("en-us", ("af_heart", "Heart"), ("am_michael", "Michael")),
            "pt": ("pt-br", ("pf_dora", "Dora"), ("pm_alex", "Álex")), "fr": ("fr-fr", ("ff_siwis", "Siwis"), ("ff_siwis", "Siwis")),
            "it": ("it", ("if_sara", "Sara"), ("im_nicola", "Nicola"))}
AZURE_V = {"es": ("es-MX", ("es-MX-DaliaNeural", "Dalia"), ("es-MX-JorgeNeural", "Jorge")),
           "en": ("en-US", ("en-US-AvaNeural", "Ava"), ("en-US-AndrewNeural", "Andrew")),
           "pt": ("pt-BR", ("pt-BR-FranciscaNeural", "Francisca"), ("pt-BR-AntonioNeural", "Antonio")),
           "fr": ("fr-FR", ("fr-FR-DeniseNeural", "Denise"), ("fr-FR-HenriNeural", "Henri")),
           "de": ("de-DE", ("de-DE-KatjaNeural", "Katja"), ("de-DE-ConradNeural", "Conrad")),
           "it": ("it-IT", ("it-IT-ElsaNeural", "Elsa"), ("it-IT-DiegoNeural", "Diego")),
           "ja": ("ja-JP", ("ja-JP-NanamiNeural", "Nanami"), ("ja-JP-KeitaNeural", "Keita")),
           "zh": ("zh-CN", ("zh-CN-XiaoxiaoNeural", "Xiaoxiao"), ("zh-CN-YunxiNeural", "Yunxi"))}
ENGINES = ("auto", "llama", "kokoro", "azure", "api", "system")
# frase de «Probar la voz» en cada idioma (en ese idioma, no en el de la interfaz)
SAMPLES = {"es": "Hola, soy Jayth. Así sonará cuando te lea las respuestas.",
           "en": "Hi, I'm Jayth. This is how I'll sound when I read your answers.",
           "pt": "Olá, eu sou o Jayth. É assim que vou soar quando ler as respostas.",
           "fr": "Bonjour, je suis Jayth. Voici ma voix quand je lis les réponses.",
           "de": "Hallo, ich bin Jayth. So klinge ich, wenn ich dir die Antworten vorlese.",
           "it": "Ciao, sono Jayth. Ecco come suonerò quando leggo le risposte.",
           "ja": "こんにちは、Jayth です。回答を読み上げるときは、このような声になります。",
           "zh": "你好，我是 Jayth。我朗读回答时就是这个声音。"}


def lang_name(lang):
    return {"es": tr("Español"), "en": tr("Inglés"), "pt": tr("Portugués"), "fr": tr("Francés"), "de": tr("Alemán"),
            "it": tr("Italiano"), "ja": tr("Japonés"), "zh": tr("Chino")}.get(lang, lang)


def choice(cfg):
    """(motor, tipo de voz) elegidos en Ajustes. Acepta el formato antiguo «kokoro:f» de la versión 0.9.8."""
    v = str(cfg.get("tts_voice") or "auto")
    eng, _, g = v.partition(":")
    g = g or cfg.get("tts_gender") or "f"
    return (eng if eng in ENGINES else "auto"), ("m" if g == "m" else "f")


def prior_lang(cfg=None):
    """Idioma que manda cuando el texto es corto o dudoso: el de las respuestas si está fijado, si no el de la interfaz."""
    from . import i18n
    rl = str((cfg or {}).get("response_language") or "")
    return rl if rl in TTS_LANGS else (i18n.LANG if i18n.LANG in TTS_LANGS else "en")


def voice_for(cfg, lang, gender, best=False):
    """La voz elegida para ese idioma (Ajustes guarda una por idioma en tts_voices): una propia («mia:<id>») o una
    predefinida del modelo de voz; si no hay elección, la predefinida del tipo pedido (o cualquiera del idioma).
    `best`: para un archivo de audio o un vídeo, donde importa más el parecido que empezar a sonar pronto.
    Devuelve {voice, ref, name} o None si el modelo no tiene voz en ese idioma y no hay voces propias."""
    from . import voces as VS
    mid = cfg.get("tts_llama_model") or "zonos3"
    secs = VS.CLONE_MAX if best else VS.clone_seconds(cfg, mid)
    sel = str((cfg.get("tts_voices") or {}).get(lang) or "")
    if sel.startswith("mia:"):
        v = VS.user_voice(sel[4:])
        if v is not None and VS.VOICE_MODELS.get(mid, {}).get("clone"):
            return {"voice": "", "ref": VS.clone_ref(v, secs), "name": v["name"]}
    pre = VS.model_voices(mid, lang)
    pick = next((v for v in pre if v["id"] == sel), None) or next((v for v in pre if v["gender"] == gender), None) or \
        (pre[0] if pre else None)
    if pick is not None:
        return {"voice": pick["id"], "ref": "", "name": pick["name"]}
    mine = VS.user_voices() if VS.VOICE_MODELS.get(mid, {}).get("clone") else []
    mine = [v for v in mine if not v.get("lang") or v.get("lang") == lang] or mine    # mejor una del mismo idioma
    if mine:                                           # sin voz del modelo en ese idioma: una propia, si la hay
        return {"voice": "", "ref": VS.clone_ref(mine[0], secs), "name": mine[0]["name"]}
    return None


def plan(cfg, lang, best=False):
    """Qué voz sonará para un texto en `lang`: {kind: llama|kokoro|azure|api|system, voice, ref, name, code, lang, note}.
    Si la voz elegida no puede (sin descargar, sin clave o sin ese idioma), la del sistema, y `note` explica por qué.
    `best`: con una voz propia, la grabación entera que admite el modelo (para archivos, no para leer al momento)."""
    from . import voces as VS
    eng, g = choice(cfg)
    k = 1 if g == "f" else 2
    note = ""
    mid = cfg.get("tts_llama_model") or "zonos3"
    if eng in ("auto", "llama"):                       # el propio modelo del chat sabe hablar: lee él
        nat = VS.native(cfg)
        if nat:
            sel = str((cfg.get("tts_voices") or {}).get(lang) or "")
            pre = [VS.parse_voice(x) for x in nat["voices"]]
            pre = [x for x in pre if x["lang"] == lang] or ([] if any(x["lang"] for x in pre) else pre)
            pick = next((x for x in pre if x["id"] == sel), None) or next((x for x in pre if x["gender"] == g), None) or \
                (pre[0] if pre else None)
            if pick is not None:
                return {"kind": "llama", "voice": pick["id"], "ref": "", "name": pick["name"], "code": lang, "lang": lang,
                        "gender": g, "note": "", "model": "", "url": nat["url"], "native": True}
    if eng == "auto":                                  # la mejor que haya en este equipo para leer de corrido
        llama_ok = bool(VS.model_ready(mid, cfg) and VS.engine_exe(cfg) and voice_for(cfg, lang, g))
        kokoro_ok = lang in KOKORO_V and kokoro_ready()
        chosen = bool((cfg.get("tts_voices") or {}).get(lang))  # una voz elegida para este idioma: se respeta
        slow = (cfg.get("backend") or "cpu") == "cpu"   # sin gráfica, el modelo de voz va más lento que la lectura
        if llama_ok and (chosen or not (slow and kokoro_ok)):
            eng = "llama"
        else:
            eng = "kokoro" if kokoro_ok else ("llama" if llama_ok else "system")
    if eng == "llama":
        if not VS.model_ready(mid, cfg):
            eng, note = "system", tr("El modelo de voz aún no está descargado: se usa la voz del sistema. Descárgalo en "
                                     "Ajustes › Voz.")
        elif not VS.engine_exe(cfg):
            eng, note = "system", tr("Jayth aún no tiene su motor (llama.cpp): se usa la voz del sistema.")
        else:
            v = voice_for(cfg, lang, g, best)
            if v is None:
                eng, note = "system", tr("Este modelo de voz no tiene una voz en %s: crea la tuya en Mis voces o elige otra "
                                         "voz. Mientras tanto, la del sistema.") % lang_name(lang)
            else:
                return dict(v, kind="llama", code=lang, lang=lang, gender=g, note=note, model=mid)
    if eng == "api":
        if not (cfg.get("tts_api_url") or "").strip():
            eng, note = "system", tr("Falta la dirección del servidor de voz: se usa la del sistema.")
        else:
            sel = str((cfg.get("tts_voices") or {}).get(lang) or "")
            v = VS.user_voice(sel[4:]) if sel.startswith("mia:") else None
            return {"kind": "api", "voice": cfg.get("tts_api_voice") or "", "ref": VS.clone_ref(v, VS.CLONE_MAX) if v else "",
                    "name": v["name"] if v else (cfg.get("tts_api_voice") or ""), "code": lang, "lang": lang, "gender": g,
                    "note": note}
    if eng == "kokoro" and not kokoro_ready():
        eng, note = "system", tr("Las voces naturales aún no están preparadas: se usa la del sistema. Prepáralas en "
                                 "Ajustes › Voz.")
    elif eng == "kokoro" and lang not in KOKORO_V:
        eng, note = "system", tr("Las voces naturales no tienen voz en este idioma (%s): se usa la del sistema.") % lang_name(lang)
    elif eng == "azure" and not cfg.get("azure_speech_key"):
        eng, note = "system", tr("Falta la clave de Azure Speech: se usa la voz del sistema. Escríbela en Ajustes › "
                                 "Voz.")
    if eng in ("kokoro", "azure"):
        code, *vs = (KOKORO_V if eng == "kokoro" else AZURE_V)[lang]
        voice, name = vs[k - 1]
        return {"kind": eng, "voice": voice, "name": name, "code": code, "lang": lang, "gender": g, "note": note}
    return {"kind": "system", "voice": "", "name": "", "code": lang, "lang": lang, "gender": g, "note": note}


_WARM = {"done": False}


def warm(cfg):
    """Enciende en segundo plano (una vez) la voz con la que se leería, para que la primera lectura no espere a que
    arranque: Kokoro tarda unos segundos; el modelo de voz, un par. La del sistema y las de internet no lo necesitan."""
    import threading
    if _WARM["done"]:
        return
    _WARM["done"] = True
    try:
        p = plan(cfg, prior_lang(cfg))
    except Exception:
        return

    def go():
        try:
            if p["kind"] == "kokoro":
                KOKORO.ensure()
            elif p["kind"] == "llama" and not p.get("url"):
                from . import voces as VS
                VS.LLAMA.start(p.get("model") or "zonos3", cfg)
        except Exception:
            pass                                          # si falla, se verá (y se explicará) al leer
    threading.Thread(target=go, daemon=True).start()


def _rate_key(p):
    return p["kind"] if p["kind"] != "llama" else "llama:" + (p.get("model") or "zonos3")


def slow_note(cfg, p):
    """Si esa voz ya se midió en este equipo y genera casi al ritmo de la lectura (o más lento), el aviso para Ajustes."""
    r = (cfg.get("tts_rates") or {}).get(_rate_key(p))
    if p["kind"] == "llama" and p.get("ref") and (r or 0) > 0.9:
        return tr("Con una voz propia, el modelo analiza unos segundos de tu grabación antes de cada fragmento: en este "
                  "equipo la lectura empieza algo más tarde que con las voces del modelo y puede hacer alguna pausa.")
    if r and r > 0.9 and p["kind"] in ("llama", "api"):
        return tr("En este equipo esta voz se genera casi al ritmo de la lectura (×%.1f): en respuestas largas tarda unos "
                  "segundos en empezar y puede hacer alguna pausa. Las voces naturales (Kokoro) leen de corrido.") % r
    return ""


def describe(p):
    if p.get("native"):
        return "%s · %s · %s" % (p.get("name") or "?", tr("tu modelo de texto"), lang_name(p.get("lang", "")))
    return _describe(p)


def _describe(p):
    """«Dora · natural, en tu equipo · Español» para mostrar qué voz suena."""
    if p["kind"] == "llama":
        from . import voces as VS
        model = VS.VOICE_MODELS.get(p.get("model") or "zonos3", {}).get("name", "").split(" (")[0]
        where = (tr("tu voz") + " · " if p.get("ref") else "") + tr("%s, en tu equipo") % model
    else:
        where = {"kokoro": tr("natural, en tu equipo"), "azure": "Microsoft Azure", "api": tr("servidor de voz"),
                 "system": tr("del sistema")}[p["kind"]]
    return " · ".join(x for x in (p.get("name") or "", where, lang_name(p["lang"])) if x)


TTS_HOME = os.path.join(paths.RUNTIME_DIR, "tts")
KOKORO_FILES = (("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx", "kokoro-v1.0.onnx",
                 325532387, "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5"),
                ("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin", "voices-v1.0.bin",
                 28214398, "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"))
KOKORO_PKG = "kokoro-onnx==0.4.9"

# proceso que mantiene el modelo cargado y convierte cada trozo de texto en un WAV (una petición JSON por línea). La línea
# {"cut": n} corta la petición n aunque ya esté generando: onnxruntime deja parar una inferencia con RunOptions.terminate
KOKORO_SERVER = r'''
import sys, re, json, wave, threading, queue
import numpy as np
from kokoro_onnx import Kokoro
k = Kokoro(sys.argv[1], sys.argv[2])
now = {"id": 0, "cut": 0, "opts": None}

class Sess:
    def __init__(self, s):
        self.s = s
    def __getattr__(self, n):
        return getattr(self.s, n)
    def run(self, outs, feed, opts=None):
        now["opts"] = opts = opts or RunOptions()
        if now["id"] <= now["cut"]:
            raise RuntimeError("cut")
        return self.s.run(outs, feed, opts)

try:
    from onnxruntime import RunOptions
    k.sess = Sess(k.sess)
except Exception:
    pass                                      # otra version sin esto: se corta al acabar el trozo, como antes
todo = queue.Queue()

def whole(ph, top=480):
    # kokoro-onnx parte por la puntuacion y, si un tramo sin ella pasa de 510 fonemas (muchas cifras), se come el resto
    out = []
    for s in re.split(r"(?<=[.,!?;])", ph):
        while len(s) > top:
            i = s.rfind(" ", 0, top)
            i = i if i > 0 else top
            out.append(s[:i] + ",")
            s = s[i:]
        out.append(s)
    return "".join(out)

def read():
    for line in sys.stdin:
        try:
            q = json.loads(line)
        except ValueError:
            continue
        if "cut" in q:
            now["cut"] = max(now["cut"], q["cut"])
            if now["id"] <= now["cut"] and now["opts"] is not None:
                now["opts"].terminate = True
        else:
            todo.put(q)
    todo.put(None)

print("JAYTH_READY", flush=True)
threading.Thread(target=read, daemon=True).start()
for q in iter(todo.get, None):
    try:
        now["opts"], now["id"] = None, q.get("id", now["id"] + 1)
        if now["id"] <= now["cut"]:
            raise RuntimeError("cut")
        # varios idiomas en una frase: fonemas de cada tramo y un solo audio
        ph = " ".join(k.tokenizer.phonemize(t, l) for t, l in q.get("runs") or [[q["text"], q["lang"]]])
        audio, sr = k.create(whole(ph), voice=q["voice"], speed=float(q.get("speed", 1.0)), is_phonemes=True)
        with wave.open(q["out"], "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
        print("JAYTH_OK " + q["out"], flush=True)
    except Exception as e:
        print("JAYTH_ERR " + str(e).replace("\n", " ")[:300], flush=True)
'''


def tts_python():
    return os.path.join(TTS_HOME, "env", "Scripts", "python.exe") if osys.WIN else os.path.join(TTS_HOME, "env", "bin", "python")


def kokoro_ready():
    return (os.path.isfile(tts_python()) and os.path.isfile(os.path.join(TTS_HOME, "ready.json"))
            and all(os.path.isfile(os.path.join(TTS_HOME, "models", f[1])) and os.path.getsize(os.path.join(TTS_HOME, "models", f[1])) == f[2]
                    for f in KOKORO_FILES))


def ensure_kokoro(progress=None, stop=None):
    """Prepara (una vez) las voces naturales: Python aislado con kokoro-onnx y el modelo con sus voces (~400 MB)."""
    from . import analysis
    from .provision import download
    pr = progress or (lambda *a: None)
    if not os.path.isfile(tts_python()) or not os.path.isfile(os.path.join(TTS_HOME, "ready.json")):
        analysis.make_env(TTS_HOME, [KOKORO_PKG], progress, stop)
        with open(os.path.join(TTS_HOME, "ready.json"), "w") as f:
            json.dump({"ok": True, "pkg": KOKORO_PKG}, f)
    total = sum(f[2] for f in KOKORO_FILES)
    base = 0
    for url, name, size, sha in KOKORO_FILES:
        download(url, os.path.join(TTS_HOME, "models", name), size, sha,
                 lambda d, t, ph, b=base: pr(b + d, total, ph), stop)
        base += size
    if not kokoro_ready():
        raise RuntimeError(tr("No se pudieron preparar las voces naturales."))


class KokoroWorker:
    """El proceso de Kokoro, con el modelo cargado mientras Jayth está abierto (cargarlo cuesta unos segundos)."""

    def __init__(self):
        import threading
        self.proc = None
        self.lock, self.wlock, self.seq = threading.Lock(), threading.Lock(), 0

    def _start(self):
        """Arranca el proceso de Kokoro y espera a que tenga el modelo cargado (hasta 2 min). Lo que escriba en su salida de
        errores queda en runtime/tts/ultimo_error.txt: si no arranca, el aviso dice el motivo real (memoria, un
        componente que no carga, un paquete incompleto…) en lugar de un «no se pudo» sin más."""
        import threading
        if self.proc is not None and self.proc.poll() is None:
            return
        script = os.path.join(TTS_HOME, "leer.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(KOKORO_SERVER)
        m = os.path.join(TTS_HOME, "models")
        self.errlog = os.path.join(TTS_HOME, "ultimo_error.txt")
        err = open(self.errlog, "w", encoding="utf-8")
        try:
            self.proc = subprocess.Popen([tts_python(), script, os.path.join(m, KOKORO_FILES[0][1]), os.path.join(m, KOKORO_FILES[1][1])],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=_env(), cwd=TTS_HOME,
                                         text=True, encoding="utf-8", bufsize=1, **osys.popen_kwargs(interactive=True))
        except OSError as e:
            err.close()
            self.proc = None
            raise RuntimeError(tr("No se pudo iniciar la voz natural: %s") % e)
        err.close()
        guard = threading.Timer(120, self.close)          # si se queda colgado cargando, se cierra (readline termina)
        guard.daemon = True
        guard.start()
        other = []
        try:
            while True:
                line = self.proc.stdout.readline() if self.proc is not None else ""
                if not line or line.startswith("JAYTH_READY"):
                    break
                other.append(line.strip())                 # avisos de las bibliotecas antes de estar lista: se ignoran
        finally:
            guard.cancel()
        if not line.startswith("JAYTH_READY"):
            self.close()
            raise RuntimeError(explain_tts(self.errlog, other))
        self.last = time.time()
        threading.Thread(target=self._idle, args=(self.proc,), daemon=True).start()

    def ensure(self):
        """Enciende el proceso de la voz natural si no lo está (la primera lectura tarda unos segundos en ello) y lo
        calienta con una frase que no suena: la primera síntesis de un proceso nuevo es más lenta, y si fuera la de
        la lectura, Jayth creería que esta voz va justa y esperaría de más antes de empezar."""
        with self.lock:                                    # (las peticiones ya cortadas sueltan enseguida)
            fresh = self.proc is None or self.proc.poll() is not None
            self._start()
        if fresh or not getattr(self, "_warm", False):
            try:
                tmp = os.path.join(TTS_HOME, "cache", "calentar.wav")
                os.makedirs(os.path.dirname(tmp), exist_ok=True)
                self.synth("Hola.", KOKORO_V["es"][1][0], "es", 1.0, tmp)
                self._warm = True
            except Exception:
                pass

    def synth_runs(self, runs, voice, speed, out, cut=None):
        """Tramos [(texto, código de Kokoro)] con la misma voz, en un solo audio."""
        if len(runs) == 1:
            return self.synth(runs[0][0], voice, runs[0][1], speed, out, cut=cut)
        return self.synth(" ".join(t for t, _ in runs), voice, runs[0][1], speed, out, runs=runs, cut=cut)

    def _send(self, proc, q):
        with self.wlock:                                   # el corte llega desde otro hilo: que no se mezclen las líneas
            proc.stdin.write(json.dumps(q, ensure_ascii=False) + "\n")
            proc.stdin.flush()

    def synth(self, text, voice, code, speed, out, runs=None, cut=None):
        """`code`: el idioma tal como lo entiende Kokoro (es, en-us, pt-br, fr-fr, it), de KOKORO_V. `cut` (Cut): para
        poder cortarla desde otro hilo."""
        q = {"text": text, "voice": voice, "lang": code, "speed": speed, "out": out}
        if runs:
            q["runs"] = [list(r) for r in runs]
        with self.lock:
            self._start()
            self.seq += 1
            q["id"], proc = self.seq, self.proc
            if cut is not None:
                cut.bind(lambda n=self.seq: self._send(proc, {"cut": n}))
            self._send(proc, q)
            line = proc.stdout.readline().strip()
            self.last = time.time()
            if cut is not None:
                cut.bind(None)
        if line.startswith("JAYTH_OK"):
            return out
        if line.startswith("JAYTH_ERR"):
            raise RuntimeError(line[10:])
        self.close()                                       # el proceso se cerró: la próxima vez se vuelve a abrir
        raise RuntimeError(explain_tts(getattr(self, "errlog", "")) if getattr(self, "errlog", "") else tr("La voz natural se cerró."))

    IDLE = 900                    # sin leer nada en 15 min se apaga (volver a encenderla tarda un par de segundos)

    def _idle(self, proc):
        while self.proc is proc and proc.poll() is None:
            time.sleep(30)
            if time.time() - getattr(self, "last", time.time()) > self.IDLE and self.lock.acquire(blocking=False):
                try:
                    if self.proc is proc:
                        self.close()
                        self._warm = False
                finally:
                    self.lock.release()

    def close(self):
        if self.proc is not None and self.proc.poll() is None:
            osys.kill_tree(self.proc.pid)
        self.proc = None


KOKORO = KokoroWorker()


def explain_tts(errlog, other=()):
    """Por qué no arrancó la voz natural, en palabras, a partir de lo que dejó en su salida de errores."""
    try:
        with open(errlog, encoding="utf-8", errors="replace") as f:
            text = f.read()[-6000:]
    except OSError:
        text = ""
    text = text + "\n" + "\n".join(other or ())
    lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith(("File ", "^", "warnings.warn"))]
    last = next((l for l in reversed(lines) if re.search(r"(?i)error|exception|failed|not found|denied|alloc", l)), lines[-1] if lines else "")
    if re.search(r"(?i)MemoryError|bad.?alloc|out of memory|Failed to allocate|not enough memory|insufficient memory", text):
        return tr("La voz natural no tuvo memoria suficiente para arrancar (¿hay un modelo grande cargado?). Libera memoria "
                  "o usa un modelo más pequeño; mientras tanto se lee con la voz del sistema.")
    if re.search(r"(?i)DLL load failed|ImportError|ModuleNotFoundError|No module named|cannot import", text):
        return tr("A las voces naturales les falta un componente (%s). Reinstálalas en Ajustes › Voz.") % last[:160]
    if re.search(r"(?i)No such file|FileNotFoundError|cannot open|corrupt|invalid model|Protobuf parsing failed", text):
        return tr("Las voces naturales están incompletas o dañadas (%s). Reinstálalas en Ajustes › Voz.") % last[:160]
    if last:
        return tr("No se pudo iniciar la voz natural: %s") % last[:200]
    return tr("No se pudo iniciar la voz natural (el proceso se cerró sin decir por qué; quizá un antivirus lo bloqueó).")


def remove_kokoro():
    """Quita las voces naturales de este equipo (el Python aislado y el modelo, ~700 MB). Se pueden volver a preparar."""
    import shutil
    KOKORO.close()
    shutil.rmtree(TTS_HOME, ignore_errors=True)
    return not os.path.exists(TTS_HOME)


def reset_kokoro_env():
    """Para reinstalar: borra el Python aislado y su caché (el modelo, ya comprobado con su huella, se conserva)."""
    import shutil
    KOKORO.close()
    for d in ("env", "python", "cache"):
        shutil.rmtree(os.path.join(TTS_HOME, d), ignore_errors=True)
    for f in ("ready.json", "leer.py", "ultimo_error.txt"):
        try:
            os.remove(os.path.join(TTS_HOME, f))
        except OSError:
            pass


def azure_synth(text, voice, code, rate, key, region, out):
    """Un trozo de texto con una voz de Azure Speech (servicio oficial de Microsoft, con la clave del usuario) → MP3.
    `code`: el idioma de la voz (es-MX, en-US…), de AZURE_V."""
    import urllib.request, urllib.error
    from html import escape
    region = re.sub(r"[^a-z0-9]", "", (region or "eastus").lower()) or "eastus"
    ssml = ("<speak version='1.0' xml:lang='%s'><voice name='%s'><prosody rate='%+d%%'>%s</prosody></voice></speak>"
            % (code, voice, int(round(rate * 50)), escape(text)))
    req = urllib.request.Request("https://%s.tts.speech.microsoft.com/cognitiveservices/v1" % region, data=ssml.encode("utf-8"),
                                 headers={"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml",
                                          "X-Microsoft-OutputFormat": "audio-24khz-96kbitrate-mono-mp3", "User-Agent": "Jayth"})
    try:
        data = urllib.request.urlopen(req, timeout=30).read()
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise RuntimeError(tr("Azure rechazó la clave o la región (HTTP %d). Revísalas en Ajustes › Voz.") % e.code)
        if e.code == 429:
            raise RuntimeError(tr("Azure: se alcanzó el límite de uso de tu clave. Prueba más tarde o cambia a una voz natural de tu equipo."))
        raise RuntimeError(tr("Azure respondió con un error (HTTP %d).") % e.code)
    except Exception as e:
        raise RuntimeError(tr("No se pudo conectar con Azure: %s") % e)
    with open(out, "wb") as f:
        f.write(data)
    return out


def api_url(url):
    """Dirección de la API de voz compatible con OpenAI: «http://pc:8080/v1» → «http://pc:8080/v1/audio/speech»."""
    u = (url or "").strip().rstrip("/")
    if u.endswith("/audio/speech"):
        return u
    return u + ("/audio/speech" if u.endswith("/v1") else "/v1/audio/speech")


class NeuralSpeaker:
    """Lee con una voz natural (Kokoro o Azure): prepara el texto por frases en segundo plano y las reproduce seguidas
    con Qt Multimedia mientras prepara la siguiente."""

    def __init__(self):
        self.player = self.audio = self.timer = None
        self.queue, self.gen, self.busy, self.error = [], 0, False, ""
        self.durs, self.gate, self.started, self.timeline = {}, 0.0, False, []
        self._play_t, self._play_dur = 0.0, 0.0        # cuándo se mandó a sonar el trozo actual y cuánto dura
        self._cut = Cut()                # corta el trozo que se esté generando al parar
        self.on_fail = None              # si la voz natural no arranca: on_fail(texto, motivo) lee con otra voz
        self._fail = None

    def _ensure_player(self):
        if self.player is None:
            from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
            from PySide6.QtCore import QTimer
            self.player = QMediaPlayer()
            self.audio = QAudioOutput()
            self.player.setAudioOutput(self.audio)
            self.timer = QTimer(interval=40)
            self.timer.timeout.connect(self._tick)

    def speaking(self):
        if self.player is None:
            return False
        return self.busy or bool(self.queue) or self._fail is not None or self._playing()

    def _playing(self):
        """¿Está sonando un trozo? Justo después de play() el reproductor aún carga el archivo y no dice «sonando»: si
        en ese momento se mirara solo su estado, se mandaría el siguiente encima y se cortaría o saltaría una frase
        (pasaba con frases cortas). Durante el primer segundo, o mientras no haya llegado a su duración, cuenta como
        sonando aunque el reproductor aún no lo diga."""
        from PySide6.QtMultimedia import QMediaPlayer
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            return True
        if not self._play_t:
            return False
        since = time.time() - self._play_t
        st = self.player.mediaStatus()
        if st in (QMediaPlayer.MediaStatus.EndOfMedia, QMediaPlayer.MediaStatus.InvalidMedia):
            return since < 0.3 and self._play_dur > 1.0       # (fin inmediato: lo da por terminado enseguida)
        return since < max(1.0, min(self._play_dur + 1.5, 4.0)) and since < self._play_dur + 1.5

    def speak(self, txt, p, rate, cfg):
        """Lee `txt` con la voz natural de `p` (el resultado de plan(): kokoro o azure, voz y código de idioma)."""
        import threading, shutil
        self.stop()
        self._ensure_player()
        self.gen += 1
        gen, kind, voice, code = self.gen, p["kind"], p["voice"], p["code"]
        original = txt
        cut = self._cut = Cut()
        base = os.path.join(TTS_HOME, "cache", "lectura")
        shutil.rmtree(base, ignore_errors=True)
        tmp = os.path.join(base, str(gen))                 # una carpeta por lectura: un trozo rezagado de la anterior
                                                           # no puede pisar los de esta
        os.makedirs(tmp, exist_ok=True)
        self.busy, self.error, self._fail = True, "", None
        self.durs, self.gate, self.started, self.timeline = {}, 0.0, False, [("inicio", time.time(), 0.0)]
        key, region = cfg.get("azure_speech_key") or "", cfg.get("azure_speech_region") or ""
        units = speech_units(txt, 260 if kind in ("llama", "api") else 420)
        slow_kind = kind in ("llama", "api")             # modelos de voz: cuanto más larga la frase, más tardan por segundo
        from . import voces as _VS
        if kind == "llama" and p.get("ref") and _VS.clone_overhead(cfg, p.get("model") or "zonos3") > 3:
            # una voz propia en un equipo donde analizarla cuesta varios segundos en cada petición: trozos de unos
            # 300-450 caracteres, para que cada uno esté listo antes de que acabe de sonar el anterior (con gráfica,
            # donde casi no cuesta, se trocea como con las demás voces)
            chunker = Chunker(units, 300, 450, fixed=True)
        else:
            chunker = Chunker(units, 110, 260 if slow_kind else 420)    # primer trozo corto: suena antes
        total_chars = sum(len(plain(x)) for x, _ in units) or 1
        self._about = "%s · %s · %d frases · %d caracteres" % (kind, describe(p), len(units), total_chars)

        def work():
            done = 0
            try:
                # primero se enciende el motor de voz (la primera vez tarda unos segundos): así lo que se mide después
                # es solo lo que tarda en generar, para decidir si hace falta juntar audio antes de empezar
                if kind == "kokoro":
                    KOKORO.ensure()
                elif kind == "llama" and not p.get("url"):
                    from . import voces as VS
                    VS.LLAMA.start(p.get("model") or "zonos3", cfg)
                self.timeline.append(("motor", time.time(), 0.0))
                done_chars, i = 0, -1
                while not chunker.done():
                    part, pause = chunker.next()
                    i += 1
                    t_part = time.time()
                    if gen != self.gen:
                        return
                    out = os.path.join(tmp, "%03d.%s" % (i, "mp3" if kind == "azure" else "wav"))
                    speed = max(0.5, min(1.6, 1.0 + rate * 0.5))
                    if kind in ("kokoro", "llama"):
                        synth_runs(p, part, out, speed, cfg, cut)
                    elif kind == "api":
                        from . import voces as VS
                        VS.tts_request(api_url(cfg.get("tts_api_url")), plain(part), code, out, voice=voice, ref=p.get("ref", ""),
                                       speed=speed, key=cfg.get("tts_api_key") or "", model=cfg.get("tts_api_model") or "",
                                       openai=True, cut=cut)
                    else:
                        azure_synth(plain(part), voice, code, rate, key, region, out)
                    gen_s = time.time() - t_part
                    if out.endswith(".wav"):
                        _tidy_wav(out, pause)
                    dur = wav_seconds(out)
                    if dur > 0:
                        chunker.measured(gen_s, dur)
                    done_chars += len(plain(part))
                    if gen == self.gen:
                        self.durs[out] = dur
                        self.timeline.append(("listo", time.time(), dur))
                        self.timeline.append(("ritmo", time.time(), round(chunker.r or 0, 2)))
                        if not self.started and dur > 0 and not chunker.done() and (chunker.r or 0) > 0.95:
                            # genera más lento de lo que se oye (un modelo de voz sin gráfica, o el equipo ocupado):
                            # antes de empezar se junta el audio que falte para leer de corrido hasta el final
                            rest = dur * (total_chars - done_chars) / max(1, len(plain(part)))
                            margin = 1.15 if slow_kind else 1.1      # los modelos de voz se frenan algo al avanzar
                            # como mucho 15 s de espera: en una respuesta muy larga, mejor alguna pausa breve al
                            # final que un minuto en silencio al principio
                            self.gate = min(15.0, max(0.0, (chunker.r * margin - 1.0) * rest))
                        self.queue.append(out)
                        done += 1
                if gen == self.gen and chunker.r and done >= 3:   # la velocidad de esta voz en este equipo (Ajustes)
                    try:
                        from . import core
                        rates = dict(core.SET.snapshot().get("tts_rates") or {})
                        rates[_rate_key(p)] = round(chunker.r, 2)
                        core.SET.update({"tts_rates": rates})
                    except Exception:
                        pass
            except Exception as e:
                if gen == self.gen:
                    self.error = str(e)
                    if not done:                           # no llegó a sonar nada: se lee entero con la voz del sistema
                        self._fail = (original, str(e))
            finally:
                if gen == self.gen:
                    self.busy = False
        threading.Thread(target=work, daemon=True).start()
        self.timer.start()
        return True

    def _tick(self):
        from PySide6.QtMultimedia import QMediaPlayer
        from PySide6.QtCore import QUrl
        if self._playing():
            return
        if self.queue and not self.started and self.busy and sum(self.durs.get(q, 0) for q in self.queue) < self.gate:
            return                                        # juntando audio antes de empezar (ver work)
        if self.queue:
            f = self.queue.pop(0)
            self.started = True
            self.timeline.append(("suena", time.time(), self.durs.get(f, 0.0)))
            self.player.setSource(QUrl.fromLocalFile(f))
            self.player.play()
            self._play_t, self._play_dur = time.time(), self.durs.get(f, 0.0)
        elif self._fail is not None and not self.busy:
            fail, self._fail = self._fail, None
            self.timer.stop()
            self._write_log()
            if self.on_fail:
                self.on_fail(*fail)
        elif not self.busy:
            self.timer.stop()
            self._write_log()

    def _write_log(self):
        """runtime/voz_lectura.log: la última lectura, paso a paso (cuándo arrancó la voz, cuándo se generó y cuándo
        sonó cada trozo, y los silencios de más). Sirve para ver dónde se estanca en un equipo concreto."""
        tl = self.timeline
        if not tl:
            return
        t0 = tl[0][1]
        lines = [time.strftime("%Y-%m-%d %H:%M:%S") + " · " + getattr(self, "_about", ""), "error: " + (self.error or "ninguno")]
        end = None
        for k, t, d in tl:
            extra = ""
            if k == "suena":
                if end is not None and t - end > 0.25:
                    extra = "  ← silencio de más: %.1f s" % (t - end)
                end = t + d
            desc = ("tarda %.2f s por cada segundo de audio" % d) if k == "ritmo" else (("%.1f s de audio" % d) if d else "")
            lines.append("%7.2f s  %-6s %s%s" % (t - t0, k, desc, extra))
        try:
            from . import paths
            with open(os.path.join(paths.RUNTIME_DIR, "voz_lectura.log"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
        except OSError:
            pass

    def stop(self):
        self.gen += 1
        self._cut.cut()                                    # el motor queda libre ya para la siguiente lectura
        self.queue, self.busy, self._fail = [], False, None
        self._play_t = 0.0
        if self.player is not None:
            from PySide6.QtCore import QUrl
            self.timer.stop()
            self.player.stop()
            self.player.setSource(QUrl())                 # suelta el archivo (se borra en la próxima lectura)


class Speaker:
    """Lee texto en voz alta con la voz elegida en Ajustes: una natural (Kokoro en este equipo o Azure) o la del
    sistema (si la natural aún no está preparada, también la del sistema, y se avisa en `note`)."""

    def __init__(self):
        self.tts = None
        self.neural = NeuralSpeaker()
        self.note = ""
        self.now = ""                     # qué voz suena: «Dora · natural, en tu equipo · Español»
        self.neural.on_fail = self._fallback
        self._last = ("es", "f", 0.0)

    def _engine(self):
        if self.tts is None:
            from PySide6.QtTextToSpeech import QTextToSpeech
            from PySide6.QtCore import QCoreApplication
            import time
            self.tts = QTextToSpeech()
            end = time.time() + 3             # el motor del sistema se inicia en segundo plano: hasta que no está
            while self.tts.state() != QTextToSpeech.Ready and time.time() < end:    # listo, ignora lo que se le pida leer
                QCoreApplication.processEvents()
                time.sleep(0.02)
        return self.tts

    @staticmethod
    def available():
        """¿Se puede leer en voz alta? Con una voz del sistema o con las naturales ya preparadas."""
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech
            if any(e != "mock" for e in QTextToSpeech.availableEngines()):
                return True
        except Exception:
            pass
        return kokoro_ready()

    def _system_voice(self, t, lang, gender):
        """Pone en el lector del sistema una voz del idioma (y del tipo elegido si la hay). Devuelve su nombre, o ''
        si el sistema no tiene ninguna voz en ese idioma."""
        try:
            from PySide6.QtCore import QLocale
            from PySide6.QtTextToSpeech import QVoice
            locs = [l for l in t.availableLocales() if l.name().lower().replace("-", "_").split("_")[0] == lang]
            if not locs:
                return ""
            mine = QLocale.system().name()
            locs.sort(key=lambda l: l.name() != mine)       # la variante del sistema primero (es_CO antes que es_ES)
            want = QVoice.Gender.Female if gender == "f" else QVoice.Gender.Male
            best = None
            for loc in locs:
                t.setLocale(loc)
                vs = list(t.availableVoices())
                pick = next((v for v in vs if v.gender() == want), None)
                if pick is not None:
                    best = (loc, pick)
                    break
                if best is None and vs:
                    best = (loc, vs[0])
            if best is None:
                return ""
            t.setLocale(best[0])
            t.setVoice(best[1])
            return best[1].name()
        except Exception:
            return ""

    def speaking(self):
        if self.neural.speaking():
            return True
        from PySide6.QtTextToSpeech import QTextToSpeech
        return self.tts is not None and self.tts.state() in (QTextToSpeech.Speaking, QTextToSpeech.Synthesizing)

    def speak(self, text, rate=0.0, engine=None, cfg=None, lang=None):
        """Empieza a leer con la voz de Ajustes (motor y tipo de voz) en el idioma del texto. `engine` la cambia para
        esta lectura ('auto', 'kokoro', 'azure', 'system' o el formato antiguo 'kokoro:f'); `lang` fija el idioma."""
        self.stop()
        self.note = self.now = ""
        txt = speakable(text)
        if not txt:
            return False
        if cfg is None:
            from . import core
            cfg = core.SET.snapshot()
        if engine:
            cfg = dict(cfg, tts_voice=engine)
        rate = max(-1.0, min(1.0, float(rate)))
        lang = lang if lang in TTS_LANGS else detect_lang(txt, prior_lang(cfg))
        txt = spoken(txt, lang)
        p = plan(cfg, lang)
        self.note = p["note"]
        self._last = (lang, p["gender"], rate)
        if p["kind"] != "system":
            self.now = describe(p)
            return self.neural.speak(txt[:80000], p, rate, cfg)
        return self._say_system(plain(txt), lang, p["gender"], rate)

    def _say_system(self, txt, lang, gender, rate):
        t = self._engine()
        name = self._system_voice(t, lang, gender)
        if not name and not self.note:
            self.note = tr("Tu sistema no tiene una voz en este idioma (%s): se lee con la predeterminada. Las voces "
                           "naturales de Jayth sí hablan español, inglés, portugués, francés e italiano.") % lang_name(lang)
        self.now = describe({"kind": "system", "name": name, "lang": lang})
        t.setRate(rate)
        t.say(txt[:6000])
        return True

    def _fallback(self, txt, why):
        """La voz natural no arrancó: se lee con la del sistema y `note` dice por qué (el error se ve en Ajustes)."""
        lang, gender, rate = self._last
        self.note = why
        self._say_system(txt, lang, gender, rate)

    def stop(self):
        self.neural.stop()
        if self.tts is not None:
            self.tts.stop()

    def error(self):
        """Lo que falló en la última lectura con voz natural ('' si nada)."""
        return self.neural.error
