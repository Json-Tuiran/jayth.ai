"""Vídeo: montar un MP4 en este equipo con lo que ya hay (imágenes, voz, música, textos), sin instalar nada más.

Usa la parte multimedia de Qt que ya va dentro de Jayth (codifica H.264 + AAC con el sistema; si no hay H.264, MPEG-4):
cada escena es una imagen (o un fondo de color) con un movimiento suave, un título y un subtítulo, y su locución; la
música va de fondo y baja sola mientras alguien habla. Pensado para que el agente combine lo que crea por separado
(generate_image, generate_speech, generate_music) en un vídeo para redes, una presentación o un anuncio."""
import array, os, shutil, tempfile, time, wave
from .i18n import tr

RATE = 48000                     # audio del vídeo: 48 kHz mono
FPS = 30
FADE = 0.5                       # fundido entre escenas (s)
ASPECTS = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (1080, 1080)}
MOTIONS = ("zoom_in", "zoom_out", "pan", "none")
MAX_SECONDS = 600


def _read_wav16(src, max_s):
    """Un WAV de 16 bits (el de las voces y la música de Jayth) → mono a RATE, sin depender del decodificador del
    sistema. None si no es un WAV así."""
    try:
        with wave.open(src, "rb") as w:
            ch, rate, sw, n = w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()
            if sw != 2 or ch < 1 or rate < 4000:
                return None
            a = array.array("h", w.readframes(min(n, int(max_s * rate) + rate)))
    except (OSError, wave.Error, EOFError):
        return None
    if ch > 1:
        a = array.array("h", (sum(a[i:i + ch]) // ch for i in range(0, len(a) - ch + 1, ch)))
    if rate == RATE or not a:
        return a
    k = rate / float(RATE)                                # remuestreo lineal
    m, last = int(len(a) / k), len(a) - 1
    out = array.array("h", bytes(2 * m))
    for i in range(m):
        x = i * k
        j = int(x)
        f = x - j
        out[i] = int(a[j] * (1 - f) + a[min(j + 1, last)] * f)
    return out


def _read_pcm(src, tmp, max_s):
    """Cualquier audio o vídeo → muestras de 16 bits mono a RATE: un WAV de 16 bits se lee directamente; lo demás,
    con el decodificador de Qt (que también remuestrea)."""
    from . import voces as VS
    if not os.path.isfile(src):
        raise RuntimeError(tr("No existe el archivo de audio: %s") % src)
    direct = _read_wav16(src, max_s) if src.lower().endswith(".wav") else None
    if direct is not None:
        return direct
    dest = os.path.join(tmp, "a%d.wav" % len(os.listdir(tmp)))
    VS._decode_qt(src, dest, rate=RATE, max_s=max_s)
    with wave.open(dest, "rb") as w:
        ch, n = w.getnchannels(), w.getnframes()
        a = array.array("h", w.readframes(n))
    if ch > 1:
        a = array.array("h", (sum(a[i:i + ch]) // ch for i in range(0, len(a), ch)))
    return a


def _mix(voices, starts, total, music=None, music_volume=0.22):
    """La voz de cada escena en su sitio y la música de fondo: más baja mientras se habla, con entrada y salida suaves."""
    n = int(total * RATE)
    mix = array.array("i", bytes(4 * n))
    talk = bytearray(n // 480 + 1)                    # bloques de 10 ms con voz
    for v, st in zip(voices, starts):
        st = int(st * RATE)
        end = min(n, st + len(v))
        for i in range(st, end):
            mix[i] += v[i - st]
        for b in range(st // 480, end // 480 + 1):
            talk[b] = 1
    if music:
        fade, env, m, lm = int(1.5 * RATE), 0.0, music, len(music)
        for b in range(len(talk)):
            # la música baja antes de que empiece la voz y sube despacio cuando acaba (se mira 0,3 s por delante)
            soon = any(talk[b:b + 30])
            env += ((music_volume * (0.4 if soon else 1.0)) - env) * (0.25 if soon else 0.06)
            i0 = b * 480
            for i in range(i0, min(n, i0 + 480)):
                g = env * min(1.0, i / fade, (n - i) / fade)
                mix[i] += int(m[i % lm] * g)
    peak = max(1, max(abs(min(mix)), abs(max(mix)))) if n else 1
    k = 30000 / peak if peak > 30000 else 1.0           # sin saturar
    return array.array("h", (int(x * k) for x in mix))


_CAN = None


def can_encode():
    """¿Puede este equipo montar vídeo con Qt? Se prueba una vez con un vídeo de un segundo. Devuelve (sí/no, motivo).
    En algunos Linux sin los códecs del sistema la parte multimedia de Qt no codifica: así se dice claro."""
    global _CAN
    if _CAN is None:
        import tempfile
        d = tempfile.mkdtemp(prefix="jayth_video_prueba_")
        try:
            tone = os.path.join(d, "tono.wav")
            with wave.open(tone, "wb") as w:              # con sonido: se prueba también el audio del vídeo
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(array.array("h", (3000 if (i // 30) % 2 else -3000 for i in range(12000))).tobytes())
            assemble([{"color": "#000000", "seconds": 1, "audio": tone}], os.path.join(d, "prueba.mp4"))
            _CAN = (True, "")
        except Exception as e:
            try:
                from PySide6.QtMultimedia import QMediaFormat
                f = QMediaFormat(QMediaFormat.FileFormat.MPEG4)
                codecs = [QMediaFormat.videoCodecName(c) for c in f.supportedVideoCodecs(QMediaFormat.ConversionMode.Encode)]
                extra = " (códecs de vídeo: %s)" % (", ".join(codecs) or "ninguno")
            except Exception:
                extra = ""
            _CAN = (False, str(e) + extra)
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return _CAN


def _codec(fmt_cls):
    f = fmt_cls(fmt_cls.FileFormat.MPEG4)
    codecs = f.supportedVideoCodecs(fmt_cls.ConversionMode.Encode)
    return fmt_cls.VideoCodec.H264 if fmt_cls.VideoCodec.H264 in codecs else fmt_cls.VideoCodec.MPEG4


def assemble(scenes, out, music=None, music_volume=0.22, aspect="16:9", progress=None, stop=None):
    """Monta el vídeo. scenes: [{image, color, title, caption, audio, seconds, motion, fit}]. Devuelve sus segundos.
    Cada escena dura lo que diga `seconds` o, si tiene audio, lo que dure su locución más medio segundo de aire."""
    if not scenes:
        raise RuntimeError(tr("El vídeo no tiene escenas."))
    for sc in scenes:                                    # lo que falta, antes de cargar nada
        if sc.get("image") and not os.path.isfile(sc["image"]):
            raise RuntimeError(tr("No se pudo abrir la imagen: %s") % sc["image"])
    from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer, QUrl, QSize, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter, QColor, QFont, QFontMetricsF, QLinearGradient, QGuiApplication
    try:
        from PySide6.QtMultimedia import (QMediaCaptureSession, QVideoFrameInput, QAudioBufferInput, QMediaRecorder,
                                          QMediaFormat, QVideoFrame, QAudioBuffer, QAudioFormat)
    except ImportError as e:
        raise RuntimeError(tr("Falta la parte multimedia del sistema: %s") % e)
    if QCoreApplication.instance() is None:
        QGuiApplication([])
    W, H = ASPECTS.get(aspect, ASPECTS["16:9"])
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="jayth_video_")
    try:
        voices, durs = [], []
        for sc in scenes:
            v = _read_pcm(sc["audio"], tmp, MAX_SECONDS) if sc.get("audio") else array.array("h")
            voices.append(v)
            want = float(sc.get("seconds") or 0)
            durs.append(max(want, len(v) / RATE + 0.3 + 0.5 if v else (want or 4.0), 1.0))
        total = sum(durs)
        if total > MAX_SECONDS:
            raise RuntimeError(tr("El vídeo duraría %d s: como mucho %d s.") % (total, MAX_SECONDS))
        starts = [sum(durs[:i]) for i in range(len(durs))]
        mus = _read_pcm(music, tmp, total + 2) if music else None
        pcm = _mix(voices, [s + 0.3 for s in starts], total, mus, music_volume)
        if progress:
            progress(0, 1, tr("Audio listo"))

        imgs = []
        for sc in scenes:
            img = QImage(sc["image"]) if sc.get("image") else QImage()
            if sc.get("image") and img.isNull():
                raise RuntimeError(tr("No se pudo abrir la imagen: %s") % sc["image"])
            imgs.append(img.convertToFormat(QImage.Format_RGB32) if not img.isNull() else None)

        base = QFont(QGuiApplication.font().family())
        short = min(W, H)

        def draw_bg(p, k, t):
            """La imagen de la escena llenando el cuadro (o entera sobre su propia copia oscurecida) con un movimiento
            lento; sin imagen, un degradado de su color."""
            sc, img, d = scenes[k], imgs[k], durs[k]
            if img is None:
                c = QColor(sc.get("color") or "#1f6f5c")
                g = QLinearGradient(0, 0, W, H)
                g.setColorAt(0, c)
                g.setColorAt(1, c.darker(230))
                p.fillRect(0, 0, W, H, g)
                return
            q = t / max(0.01, d)
            motion = sc.get("motion") or "zoom_in"
            z = {"zoom_in": 1.0 + 0.08 * q, "zoom_out": 1.08 - 0.08 * q, "none": 1.0}.get(motion, 1.06)
            dx = (-0.03 + 0.06 * q) * W if motion == "pan" else 0
            cover = max(W / img.width(), H / img.height())
            contain = min(W / img.width(), H / img.height())
            fit = sc.get("fit") or ("contain" if cover / contain > 1.35 else "cover")   # muy distinta proporción: entera
            if fit == "contain":
                s = cover * 1.1
                p.drawImage(QRectF((W - img.width() * s) / 2, (H - img.height() * s) / 2, img.width() * s, img.height() * s), img)
                p.fillRect(0, 0, W, H, QColor(0, 0, 0, 170))
                s = contain * 0.94 * z
            else:
                s = cover * z
            w, h = img.width() * s, img.height() * s
            p.drawImage(QRectF((W - w) / 2 + dx, (H - h) / 2, w, h), img)

        def draw_text(p, k):
            sc = scenes[k]
            if sc.get("title"):
                f = QFont(base)
                f.setPixelSize(int(short * 0.075))
                f.setBold(True)
                p.setFont(f)
                r = QRectF(W * 0.08, H * 0.1, W * 0.84, H * 0.7)
                p.setPen(QColor(0, 0, 0, 150))
                p.drawText(r.translated(3, 3), Qt.AlignCenter | Qt.TextWordWrap, sc["title"])
                p.setPen(QColor("white"))
                p.drawText(r, Qt.AlignCenter | Qt.TextWordWrap, sc["title"])
            if sc.get("caption"):
                f = QFont(base)
                f.setPixelSize(int(short * 0.04))
                p.setFont(f)
                br = QFontMetricsF(f).boundingRect(QRectF(0, 0, W * 0.8, H), Qt.AlignCenter | Qt.TextWordWrap, sc["caption"])
                pad = short * 0.025
                box = QRectF((W - br.width()) / 2 - pad, H * 0.9 - br.height() - pad, br.width() + 2 * pad, br.height() + 2 * pad)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 170))
                p.drawRoundedRect(box, pad * 0.6, pad * 0.6)
                p.setPen(QColor("white"))
                p.drawText(box, Qt.AlignCenter | Qt.TextWordWrap, sc["caption"])

        nframes = int(total * FPS)

        def frame(i):
            t = i / FPS
            k = max(j for j in range(len(starts)) if starts[j] <= t + 1e-9)
            img = QImage(W, H, QImage.Format_RGB32)
            img.fill(QColor("black"))
            p = QPainter(img)
            p.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing | QPainter.TextAntialiasing)
            lt = t - starts[k]
            draw_bg(p, k, lt)
            draw_text(p, k)
            if k > 0 and lt < FADE:                           # la escena anterior se desvanece encima
                p.setOpacity(1 - lt / FADE)
                draw_bg(p, k - 1, durs[k - 1] + lt)
                draw_text(p, k - 1)
            edge = min(t, total - t)                          # entrada y salida desde negro
            if edge < FADE:
                p.setOpacity(1 - edge / FADE)
                p.fillRect(0, 0, W, H, QColor("black"))
            p.end()
            fr = QVideoFrame(img)
            fr.setStartTime(int(t * 1e6))
            fr.setEndTime(int((i + 1) / FPS * 1e6))
            return fr

        fmt_a = QAudioFormat()
        fmt_a.setSampleRate(RATE)
        fmt_a.setChannelCount(1)
        fmt_a.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        session = QMediaCaptureSession()
        vin, ain = QVideoFrameInput(), QAudioBufferInput(fmt_a)
        session.setVideoFrameInput(vin)
        session.setAudioBufferInput(ain)
        rec = QMediaRecorder()
        session.setRecorder(rec)
        mf = QMediaFormat(QMediaFormat.FileFormat.MPEG4)
        mf.setVideoCodec(_codec(QMediaFormat))
        mf.setAudioCodec(QMediaFormat.AudioCodec.AAC)
        rec.setMediaFormat(mf)
        rec.setVideoResolution(QSize(W, H))
        rec.setVideoFrameRate(FPS)
        rec.setQuality(QMediaRecorder.Quality.HighQuality)
        out = os.path.abspath(out)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        part = out + ".parcial.mp4"
        if os.path.exists(part):
            os.remove(part)
        rec.setOutputLocation(QUrl.fromLocalFile(part))
        rec.setAutoStop(True)
        st = {"f": 0, "a": 0, "vdone": False, "adone": False, "cancel": False}
        chunk = RATE // 10
        loop, errs = QEventLoop(), []

        def send_video():
            while not st["vdone"]:
                if stop is not None and stop.is_set() and not st["cancel"]:
                    st["cancel"] = True
                    rec.stop()
                    return
                if st["f"] >= nframes:
                    st["vdone"] = vin.sendVideoFrame(QVideoFrame())
                    return
                if not vin.sendVideoFrame(frame(st["f"])):
                    return
                st["f"] += 1
                if progress and st["f"] % FPS == 0:
                    progress(st["f"], nframes, "")

        def send_audio():
            while not st["adone"]:
                a = st["a"]
                if a >= len(pcm):
                    st["adone"] = ain.sendAudioBuffer(QAudioBuffer())
                    return
                piece = pcm[a:a + chunk]
                if not ain.sendAudioBuffer(QAudioBuffer(piece.tobytes(), fmt_a, int(a / RATE * 1e6))):
                    return
                st["a"] += len(piece)

        vin.readyToSendVideoFrame.connect(send_video)
        ain.readyToSendAudioBuffer.connect(send_audio)
        rec.errorOccurred.connect(lambda e, s: (errs.append(s), loop.quit()))
        rec.recorderStateChanged.connect(lambda s: loop.quit() if s == QMediaRecorder.RecorderState.StoppedState else None)
        guard = QTimer(singleShot=True, interval=max(120, int(total * 20)) * 1000)   # nunca se queda esperando para siempre
        guard.timeout.connect(loop.quit)
        guard.start()
        rec.record()
        if rec.recorderState() != QMediaRecorder.RecorderState.StoppedState:
            loop.exec()
        guard.stop()
        if rec.recorderState() != QMediaRecorder.RecorderState.StoppedState:
            rec.stop()
        session.setRecorder(None)
        if st["cancel"]:
            raise RuntimeError(tr("Cancelado por el usuario."))
        if errs or not os.path.isfile(part) or os.path.getsize(part) < 1000 or st["f"] < nframes:
            raise RuntimeError(tr("No se pudo crear el vídeo: %s") % (errs[0] if errs else tr("el codificador no terminó")))
        os.replace(part, out)
        return total
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            if os.path.exists(out + ".parcial.mp4"):
                os.remove(out + ".parcial.mp4")
        except OSError:
            pass
