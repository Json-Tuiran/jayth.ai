# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Voz: dictar el mensaje con el micrófono y escuchar las respuestas en voz alta. Todo en este equipo.

- Escuchar: voces del sistema (Qt TextToSpeech: SAPI/WinRT en Windows, AVSpeech en macOS, speech-dispatcher en Linux).
- Dictar: se graba con el micrófono (Qt Multimedia) y se transcribe con Whisper (faster-whisper) en un Python aislado
  que Jayth prepara una sola vez con uv, igual que el entorno de análisis. El modelo de voz se descarga la primera vez.
"""
import os, re, sys, json, wave, struct, subprocess, tempfile
from . import paths, osys
from .i18n import tr

HOME = os.path.join(paths.RUNTIME_DIR, "voice")
MODELS = {"tiny": tr("Muy rápido, menos preciso (75 MB)"), "base": tr("Equilibrado (145 MB)"), "small": tr("Más preciso, más lento (480 MB)")}

TRANSCRIBE = r'''
import sys, json, wave
import numpy as np
from faster_whisper import WhisperModel
wav, size, root, lang = sys.argv[1], sys.argv[2], sys.argv[3], (sys.argv[4] if len(sys.argv) > 4 else "")
# el WAV (PCM de 16 bits) se lee aquí mismo y se pasa a 16 kHz mono: así no depende del decodificador de audio
with wave.open(wav, "rb") as w:
    ch, rate, n = w.getnchannels(), w.getframerate(), w.getnframes()
    audio = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
if ch > 1:
    audio = audio.reshape(-1, ch).mean(axis=1)
if rate != 16000 and len(audio):
    audio = np.interp(np.linspace(0, len(audio) - 1, int(len(audio) * 16000 / rate)), np.arange(len(audio)), audio).astype(np.float32)
from faster_whisper.utils import download_model
path = download_model(size, cache_dir=root, local_files_only=True)     # ya descargado al preparar el dictado
model = WhisperModel(path, device="cpu", compute_type="int8")
segments, info = model.transcribe(audio, language=lang or None, vad_filter=True, beam_size=3, initial_prompt="Jayth.")
text = " ".join(s.text.strip() for s in segments).strip()
print("JAYTH_JSON " + json.dumps({"text": text, "language": info.language}, ensure_ascii=False))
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
    if re.search(r"RIFF|wave\.Error|EOFError|unpack requires", text):
        return tr("%s: la grabación está vacía o dañada. Vuelve a intentarlo.") % what
    if re.search(r"(?i)MemoryError|bad allocation|out of memory", text):
        return tr("%s: no hay memoria suficiente; prueba la precisión «Tiny» en Ajustes › Personalización › Voz.") % what
    return "%s: %s" % (what, key[:240] or tr("error desconocido"))


def model_ready(model="base"):
    root = os.path.join(HOME, "models", "models--Systran--faster-whisper-%s" % model)
    return os.path.isdir(os.path.join(root, "snapshots")) and any(
        os.path.isfile(os.path.join(root, "snapshots", d, "model.bin")) for d in os.listdir(os.path.join(root, "snapshots")))


def ensure_model(model="base", tries=3):
    """Descarga (una vez) el modelo de voz elegido, con reintentos."""
    if model_ready(model):
        return
    script = os.path.join(HOME, "descargar_modelo.py")
    with open(script, "w", encoding="utf-8") as f:
        f.write(DOWNLOAD)
    err = b""
    for _ in range(tries):
        r = subprocess.run([env_python(), script, model, os.path.join(HOME, "models")], capture_output=True, timeout=1800,
                           env=_env(), **osys.popen_kwargs())
        if r.returncode == 0 and model_ready(model):
            return
        err = r.stderr or r.stdout
    raise RuntimeError(_explain(err, tr("No se pudo preparar el dictado")))


# ---------------------------------------------------------------- dictado (voz a texto)
def env_python():
    return os.path.join(HOME, "env", "Scripts", "python.exe") if osys.WIN else os.path.join(HOME, "env", "bin", "python")


def stt_ready():
    return os.path.isfile(env_python()) and os.path.isfile(os.path.join(HOME, "ready.json"))


def ensure_stt(progress=None, stop=None, model="base"):
    """Prepara (una vez) el Python aislado con faster-whisper y descarga el modelo de voz."""
    from . import analysis
    if not os.path.isfile(env_python()) or not os.path.isfile(os.path.join(HOME, "ready.json")):
        analysis.make_env(HOME, ["faster-whisper"], progress, stop)
        with open(os.path.join(HOME, "ready.json"), "w") as f:
            json.dump({"ok": True}, f)
    ensure_model(model if model in MODELS else "base")
    return env_python()


def transcribe(wav_path, model="base", lang="", timeout=600):
    """Texto de una grabación (si falta el modelo elegido, lo descarga antes)."""
    if not stt_ready():
        raise RuntimeError(tr("El dictado aún no está preparado."))
    model = model if model in MODELS else "base"
    ensure_model(model)
    script = os.path.join(HOME, "transcribir.py")
    with open(script, "w", encoding="utf-8") as f:
        f.write(TRANSCRIBE)
    r = subprocess.run([env_python(), script, wav_path, model, os.path.join(HOME, "models"), lang or ""],
                       capture_output=True, timeout=timeout, env=_env(), **osys.popen_kwargs())
    out = r.stdout.decode("utf-8", "replace")
    for line in out.splitlines():
        if line.startswith("JAYTH_JSON "):
            return json.loads(line[11:])["text"]
    raise RuntimeError(_explain(r.stderr or r.stdout, tr("No se pudo transcribir")))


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
        path = path or os.path.join(tempfile.gettempdir(), "jayth_dictado.wav")
        with wave.open(path, "wb") as w:
            w.setnchannels(ch)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm)
        return path


# ---------------------------------------------------------------- lectura (texto a voz)
def speakable(md):
    """Texto de una respuesta sin marcas de formato, código ni enlaces, para leerlo en voz alta."""
    t = re.sub(r"```.*?```", " (%s) " % tr("bloque de código"), md or "", flags=re.S)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"https?://\S+", " %s " % tr("enlace"), t)
    t = re.sub(r"^\s*\|?[\s:|-]{3,}\|?\s*$", " ", t, flags=re.M)        # separadores de tablas
    t = t.replace("|", ", ")
    t = re.sub(r"^\s{0,3}(#{1,6}|[-*+]|\d+[.)])\s+", "", t, flags=re.M)
    t = re.sub(r"[*_~>#]+", "", t)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n{2,}", ". ", t)).replace("\n", " ").strip()


def is_spanish(txt):
    return len(re.findall(r"\b(el|la|los|las|que|de|y|en|es|para|con|una?|por|no|se)\b", txt.lower())) >= max(2, len(txt.split()) // 14)


def chunks(txt, first=160, rest=420):
    """Trozos por frases para leer de corrido: el primero corto (empieza a sonar enseguida) y el resto más largos."""
    parts = [p.strip() for p in re.split(r"(?<=[.!?…;:])\s+", txt) if p.strip()]
    out, cur = [], ""
    for p in parts:
        while len(p) > rest:                              # una frase larguísima: se corta por comas o espacios
            cut = max(p.rfind(", ", 0, rest), p.rfind(" ", 0, rest))
            cut = cut if cut > 40 else rest
            out.append((cur + " " + p[:cut]).strip()) if cur else out.append(p[:cut].strip())
            cur, p = "", p[cut:].strip(" ,")
        limit = first if not out else rest
        if cur and len(cur) + len(p) + 1 > limit:
            out.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------- voces naturales
# Kokoro-82M (Apache 2.0): voces neuronales que funcionan en este equipo, sin internet; se descargan una vez (~400 MB)
# en un Python aislado, como el dictado. Azure Speech (Microsoft): las mismas voces de Edge, por su servicio oficial con
# la clave del usuario (tiene un nivel gratuito); el texto se envía a Microsoft.
VOICES = {"kokoro:f": {"es": "ef_dora", "en": "af_heart"}, "kokoro:m": {"es": "em_alex", "en": "am_michael"},
          "azure:f": {"es": "es-MX-DaliaNeural", "en": "en-US-AvaNeural"},
          "azure:m": {"es": "es-MX-JorgeNeural", "en": "en-US-AndrewNeural"}}
TTS_HOME = os.path.join(paths.RUNTIME_DIR, "tts")
KOKORO_FILES = (("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx", "kokoro-v1.0.onnx",
                 325532387, "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5"),
                ("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin", "voices-v1.0.bin",
                 28214398, "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"))
KOKORO_PKG = "kokoro-onnx==0.4.9"

# proceso que mantiene el modelo cargado y convierte cada trozo de texto en un WAV (una petición JSON por línea)
KOKORO_SERVER = r'''
import sys, json, wave
import numpy as np
from kokoro_onnx import Kokoro
k = Kokoro(sys.argv[1], sys.argv[2])
print("JAYTH_READY", flush=True)
for line in sys.stdin:
    try:
        q = json.loads(line)
        audio, sr = k.create(q["text"], voice=q["voice"], speed=float(q.get("speed", 1.0)), lang=q["lang"])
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
        self.lock = threading.Lock()

    def _start(self):
        if self.proc is not None and self.proc.poll() is None:
            return
        script = os.path.join(TTS_HOME, "leer.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(KOKORO_SERVER)
        m = os.path.join(TTS_HOME, "models")
        self.proc = subprocess.Popen([tts_python(), script, os.path.join(m, KOKORO_FILES[0][1]), os.path.join(m, KOKORO_FILES[1][1])],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=_env(),
                                     text=True, encoding="utf-8", bufsize=1, **osys.popen_kwargs())
        line = self.proc.stdout.readline()
        if not line.startswith("JAYTH_READY"):
            self.close()
            raise RuntimeError(tr("No se pudo iniciar la voz natural."))

    def synth(self, text, voice, lang, speed, out):
        with self.lock:
            self._start()
            self.proc.stdin.write(json.dumps({"text": text, "voice": voice, "lang": "es" if lang == "es" else "en-us",
                                              "speed": speed, "out": out}, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline().strip()
        if line.startswith("JAYTH_OK"):
            return out
        if line.startswith("JAYTH_ERR"):
            raise RuntimeError(line[10:])
        self.close()                                       # el proceso se cerró: la próxima vez se vuelve a abrir
        raise RuntimeError(tr("La voz natural se cerró."))

    def close(self):
        if self.proc is not None and self.proc.poll() is None:
            osys.kill_tree(self.proc.pid)
        self.proc = None


KOKORO = KokoroWorker()


def azure_synth(text, voice, lang, rate, key, region, out):
    """Un trozo de texto con una voz de Azure Speech (servicio oficial de Microsoft, con la clave del usuario) → MP3."""
    import urllib.request, urllib.error
    from html import escape
    region = re.sub(r"[^a-z0-9]", "", (region or "eastus").lower()) or "eastus"
    ssml = ("<speak version='1.0' xml:lang='%s'><voice name='%s'><prosody rate='%+d%%'>%s</prosody></voice></speak>"
            % ("es-MX" if lang == "es" else "en-US", voice, int(round(rate * 50)), escape(text)))
    req = urllib.request.Request("https://%s.tts.speech.microsoft.com/cognitiveservices/v1" % region, data=ssml.encode("utf-8"),
                                 headers={"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml",
                                          "X-Microsoft-OutputFormat": "audio-24khz-96kbitrate-mono-mp3", "User-Agent": "Jayth"})
    try:
        data = urllib.request.urlopen(req, timeout=30).read()
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise RuntimeError(tr("Azure rechazó la clave o la región (HTTP %d). Revísalas en Ajustes › Personalización › Voz.") % e.code)
        if e.code == 429:
            raise RuntimeError(tr("Azure: se alcanzó el límite de uso de tu clave. Prueba más tarde o cambia a una voz natural de tu equipo."))
        raise RuntimeError(tr("Azure respondió con un error (HTTP %d).") % e.code)
    except Exception as e:
        raise RuntimeError(tr("No se pudo conectar con Azure: %s") % e)
    with open(out, "wb") as f:
        f.write(data)
    return out


class NeuralSpeaker:
    """Lee con una voz natural (Kokoro o Azure): prepara el texto por frases en segundo plano y las reproduce seguidas
    con Qt Multimedia mientras prepara la siguiente."""

    def __init__(self):
        self.player = self.audio = self.timer = None
        self.queue, self.gen, self.busy, self.error = [], 0, False, ""

    def _ensure_player(self):
        if self.player is None:
            from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
            from PySide6.QtCore import QTimer
            self.player = QMediaPlayer()
            self.audio = QAudioOutput()
            self.player.setAudioOutput(self.audio)
            self.timer = QTimer(interval=120)
            self.timer.timeout.connect(self._tick)

    def speaking(self):
        if self.player is None:
            return False
        from PySide6.QtMultimedia import QMediaPlayer
        return self.busy or bool(self.queue) or self.player.playbackState() == QMediaPlayer.PlayingState

    def speak(self, txt, engine, rate, cfg):
        import threading, shutil
        self.stop()
        self._ensure_player()
        self.gen += 1
        gen, lang = self.gen, ("es" if is_spanish(txt) else "en")
        voice = VOICES[engine][lang]
        if lang == "es":                                   # en español el nombre se dice «Yait» (como en los vídeos)
            txt = re.sub(r"\bJayth\b", "Yait", txt)
        tmp = os.path.join(TTS_HOME, "cache", "lectura")
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, exist_ok=True)
        self.busy, self.error = True, ""
        kind = engine.split(":")[0]
        key, region = cfg.get("azure_speech_key") or "", cfg.get("azure_speech_region") or ""

        def work():
            try:
                for i, part in enumerate(chunks(txt)):
                    if gen != self.gen:
                        return
                    out = os.path.join(tmp, "%03d.%s" % (i, "wav" if kind == "kokoro" else "mp3"))
                    if kind == "kokoro":
                        KOKORO.synth(part, voice, lang, max(0.5, min(1.6, 1.0 + rate * 0.5)), out)
                    else:
                        azure_synth(part, voice, lang, rate, key, region, out)
                    if gen == self.gen:
                        self.queue.append(out)
            except Exception as e:
                if gen == self.gen:
                    self.error = str(e)
            finally:
                if gen == self.gen:
                    self.busy = False
        threading.Thread(target=work, daemon=True).start()
        self.timer.start()
        return True

    def _tick(self):
        from PySide6.QtMultimedia import QMediaPlayer
        from PySide6.QtCore import QUrl
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            return
        if self.queue:
            self.player.setSource(QUrl.fromLocalFile(self.queue.pop(0)))
            self.player.play()
        elif not self.busy:
            self.timer.stop()

    def stop(self):
        self.gen += 1
        self.queue, self.busy = [], False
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
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech
            return any(e != "mock" for e in QTextToSpeech.availableEngines())
        except Exception:
            return False

    def speaking(self):
        if self.neural.speaking():
            return True
        from PySide6.QtTextToSpeech import QTextToSpeech
        return self.tts is not None and self.tts.state() in (QTextToSpeech.Speaking, QTextToSpeech.Synthesizing)

    def speak(self, text, rate=0.0, engine=None, cfg=None):
        """Empieza a leer. `engine`: 'system', 'kokoro:f', 'kokoro:m', 'azure:f' o 'azure:m' (por defecto, el de Ajustes)."""
        self.stop()
        self.note = ""
        txt = speakable(text)
        if not txt:
            return False
        if cfg is None:
            from . import core
            cfg = core.SET.snapshot()
        engine = engine or cfg.get("tts_voice") or "system"
        rate = max(-1.0, min(1.0, float(rate)))
        if engine in VOICES:
            if engine.startswith("kokoro") and not kokoro_ready():
                self.note = tr("Las voces naturales aún no están preparadas: se usa la del sistema. Prepáralas en "
                               "Ajustes › Personalización › Voz.")
            elif engine.startswith("azure") and not cfg.get("azure_speech_key"):
                self.note = tr("Falta la clave de Azure Speech: se usa la voz del sistema. Escríbela en Ajustes › "
                               "Personalización › Voz.")
            else:
                return self.neural.speak(txt[:12000], engine, rate, cfg)
        t = self._engine()
        want = "es" if is_spanish(txt) else "en"
        voices = [v for v in t.availableVoices() if v.locale().name().lower().startswith(want)]
        if voices:
            t.setVoice(voices[0])
        t.setRate(rate)
        t.say(txt[:6000])
        return True

    def stop(self):
        self.neural.stop()
        if self.tts is not None:
            self.tts.stop()

    def error(self):
        """Lo que falló en la última lectura con voz natural ('' si nada)."""
        return self.neural.error
