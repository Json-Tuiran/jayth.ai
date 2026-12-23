"""Vídeo: montar un MP4 en este equipo con lo que ya hay (imágenes, voz, música, textos), sin instalar nada más.

Usa la parte multimedia de Qt que ya va dentro de Jayth (codifica H.264 + AAC con el sistema; si no hay H.264, MPEG-4):
cada escena es una imagen (o un fondo de color) con un movimiento suave, un título y un subtítulo, y su locución; la
música va de fondo y baja sola mientras alguien habla. Pensado para que el agente combine lo que crea por separado
(generate_image, generate_speech, generate_music) en un vídeo para redes, una presentación o un anuncio."""
import array, bisect, functools, math, os, re, shutil, tempfile, time, wave
from .i18n import tr

RATE = 48000                     # audio del vídeo: 48 kHz, estéreo
FPS = 30
FADE = 0.5                       # fundido entre escenas (s)
LEAD, TAIL = 0.3, 0.5            # aire antes y después de la locución de cada escena (s)
ASPECTS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080)}
QUALITY = {"720p": 2 / 3, "1080p": 1.0, "4k": 2.0}
MOTIONS = ("zoom_in", "zoom_out", "pan", "none")
MAX_SECONDS = 4 * 3600           # solo un seguro contra un error (una escena de un millón de segundos)
_SPEED = {"px": 0.0}             # píxeles por segundo que monta este equipo (se mide en cada vídeo)


# ---------------------------------------------------------------- sonido
@functools.lru_cache(8)
def _ones(n):
    return int.from_bytes(b"\1\0\0\0" * n, "little")


def _blend(*parts):
    """Suma de varias tiras de muestras, cada una por su volumen: _blend((voz, 1.0), (música, 0.2)). El resultado tiene que
    caber en 16 bits.

    Jayth no lleva numpy y hacerlo muestra a muestra en Python cuesta segundos por minuto de vídeo. Aquí cada tira entera es
    un solo número enorme con 32 bits por muestra, así que una multiplicación y una suma (que Python hace en C) valen para
    todas a la vez: cinco veces más rápido. Se suma 32768 para no tener negativos y se guardan los 16 bits altos."""
    n = len(parts[0][0])
    total, bias = 0, 1 << 31
    for x, g in parts:
        g = int(g * 65536)
        wide = array.array("H", bytes(4 * n))
        wide[0::2] = array.array("H", x.tobytes())
        total += (int.from_bytes(wide.tobytes(), "little") ^ (_ones(n) << 15)) * g
        bias -= g << 15
    high = array.array("H", (total + _ones(n) * bias).to_bytes(4 * n, "little"))[1::2]
    flip = int.from_bytes(b"\0\x80" * n, "little")
    return array.array("h", (int.from_bytes(high.tobytes(), "little") ^ flip).to_bytes(2 * n, "little"))


def _resample(a, rate):
    """Un canal a RATE, por interpolación lineal. La relación entre dos frecuencias se repite cada pocas muestras (147 de
    44.1 kHz son 160 de 48): todas las de la misma fase llevan el mismo peso y se calculan de una vez."""
    if rate == RATE or len(a) < 2:
        return a
    g = math.gcd(rate, RATE)
    up, down = RATE // g, rate // g
    n = len(a) * up // down
    out = array.array("h", bytes(2 * n))
    a = a + a[-1:] * (down + 2)
    for r in range(min(up, n)):
        j, f = divmod(r * down, up)
        f /= up
        cnt = len(range(r, n, up))
        x = a[j::down][:cnt]
        out[r::up] = _blend((x, 1 - f), (a[j + 1::down][:cnt], f)) if f else x
    return out


def _channels(a, ch, rate, stereo):
    """Muestras entrelazadas de `ch` canales → mono, o estéreo entrelazado, a RATE."""
    if ch > 1:
        a = a[:len(a) // ch * ch]
        left, right = a[0::ch], a[1::ch]
        if not stereo:
            return _resample(_blend((left, 0.5), (right, 0.5)), rate) if left else left
    else:
        left = right = a
        if not stereo:
            return _resample(a, rate)
    left = _resample(left, rate)
    right = left if ch == 1 else _resample(right, rate)
    out = array.array("h", bytes(4 * len(left)))
    out[0::2], out[1::2] = left, right
    return out


def _read_wav16(src, max_s, stereo=False):
    """Un WAV de 16 bits (el de las voces y la música de Jayth), sin depender del decodificador del sistema. None si no es
    un WAV así."""
    try:
        with wave.open(src, "rb") as w:
            ch, rate, sw, n = w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()
            if sw != 2 or ch < 1 or rate < 4000:
                return None
            a = array.array("h", w.readframes(min(n, int(max_s * rate) + rate)))
    except (OSError, wave.Error, EOFError):
        return None
    return _channels(a, ch, rate, stereo)


def _read_pcm(src, tmp, max_s, stereo=False):
    """Cualquier audio o vídeo → muestras de 16 bits a RATE: un WAV de 16 bits se lee directamente; lo demás, con el
    decodificador de Qt (que también remuestrea)."""
    from . import voces as VS
    if not os.path.isfile(src):
        raise RuntimeError(tr("No existe el archivo de audio: %s") % src)
    direct = _read_wav16(src, max_s, stereo) if src.lower().endswith(".wav") else None
    if direct is not None:
        return direct
    dest = os.path.join(tmp, "a%d.wav" % len(os.listdir(tmp)))
    VS._decode_qt(src, dest, rate=RATE, max_s=max_s, ch=2 if stereo else 1)
    return _read_wav16(dest, max_s, stereo) or array.array("h")


def _peak(a):
    return max(abs(min(a)), abs(max(a))) if a else 0


class _Mix:
    """El sonido del vídeo, por trozos de 0,1 s según se va grabando (guardarlo mezclado entero ocupaba cuatro veces más):
    la voz de cada escena en su sitio, al centro, y la música de fondo en estéreo, más baja mientras se habla y con
    entrada y salida suaves."""
    BLOCK = RATE // 100                                   # 10 ms: el volumen de la música cambia por bloques

    def __init__(self, voices, starts, total, music=None, music_volume=0.22):
        self.n = int(total * RATE)
        self.music, self.vol, self.env = music, music_volume, 0.0
        self.parts = [(int(st * RATE), v) for v, st in zip(voices, starts) if v]
        self.talk = bytearray(self.n // self.BLOCK + 32)
        for st, v in self.parts:
            for b in range(st // self.BLOCK, min(self.n, st + len(v)) // self.BLOCK + 1):
                self.talk[b] = 1
        top_v, top_m = max([_peak(v) for _, v in self.parts] or [0]), _peak(music) * music_volume if music else 0
        peak = max(top_v + 0.42 * top_m, top_m)
        self.k = 30000 / peak if peak > 30000 else 1.0     # sin saturar

    def piece(self, at, n):
        """`n` muestras (por canal) desde `at`, entrelazadas. Se pide en orden: el volumen de la música va siguiendo."""
        n = min(n, self.n - at)
        out = self._music(at, n) if self.music else array.array("h", bytes(4 * n))
        for st, v in self.parts:
            a, b = max(at, st), min(at + n, st + len(v))
            if a >= b:
                continue
            two = array.array("h", bytes(4 * (b - a)))
            two[0::2] = two[1::2] = v[a - st:b - st]
            i, j = 2 * (a - at), 2 * (b - at)
            out[i:j] = _blend((out[i:j], 1.0), (two, self.k))
        return out

    def _music(self, at, n):
        m, out, fade = self.music, array.array("h"), 1.5 * RATE
        while len(out) < 2 * n:
            i = at + len(out) // 2
            b = i // self.BLOCK
            # la música baja antes de que empiece la voz y sube despacio cuando acaba (se mira 0,3 s por delante)
            soon = 1 in self.talk[b:b + 30]
            self.env += (self.vol * (0.4 if soon else 1.0) - self.env) * (0.25 if soon else 0.06)
            g = self.env * min(1.0, i / fade, (self.n - i) / fade) * self.k
            cnt = 2 * min(self.BLOCK - i % self.BLOCK, at + n - i)
            j = 2 * i % len(m)
            x = m[j:j + cnt]
            while len(x) < cnt:                            # vuelve a empezar
                x += m[:cnt - len(x)]
            out += _blend((x, g))
        return out


def phrases(text, secs, pcm=None, lang="", top=70):
    """El texto narrado, en frases cortas con su momento: [(inicio, fin, frase)]. Se parte por la puntuación y cada una dura
    en proporción a lo que cuesta decirla («$35» se escribe corto y se dice largo); el cambio se lleva a la pausa de la voz
    más cercana."""
    from . import voice as V
    out = []
    wide = len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", text)) * 3 > len(text)
    top, glue = (top // 2, "") if wide else (top, " ")      # una letra japonesa o china ocupa el doble
    for para in str(text).split("\n"):
        for s in (x.strip() for sent in V._sentences(para) for x in re.split(r"(?<=[:;])\s+|(?<=[：；])", sent)):
            if out and s and (len(s) < top * 0.2 or len(out[-1]) < top * 0.2) and len(out[-1]) + len(s) < top * 0.7:
                out[-1] += glue + s                         # «Hola. Soy Ana.»: juntas
            elif len(s) > top and wide and re.search("[、，]", s[:-1]):
                fresh = True
                for x in re.findall("[^、，]+[、，]?", s):
                    if not fresh and len(out[-1]) + len(x) <= top:
                        out[-1] += x
                    else:
                        out += V._pieces(x, top)
                    fresh = False
            elif len(s) > top:                              # en partes parecidas, no una entera y una palabra suelta
                out += V._pieces(s, min(top, int(1.25 * len(s) / math.ceil(len(s) / top))))
            elif s:
                out.append(s)
    if not out:
        return []
    w = [max(3, len(V.plain(V.spoken(x, lang)) if lang else x)) for x in out]
    res, at, acc = [], 0.0, 0
    for i, x in enumerate(out):
        acc += w[i]
        end = secs if i == len(out) - 1 else _pause(pcm, secs * acc / sum(w))
        res.append((at, max(at + 0.2, end), x))
        at = res[-1][1]
    return res


def _pause(pcm, t, reach=0.6):
    """El centro del silencio más largo cerca de `t` (segundos), o `t` si por ahí no calla."""
    if not pcm:
        return t
    step = RATE // 50
    a = max(0, int((t - reach) * RATE))
    e = [_peak(pcm[i:i + step:8]) for i in range(a, min(len(pcm) - step, int((t + reach) * RATE)), step)]
    low, best, run = max(200, max(e, default=0) * 0.06), (0, 0), 0
    for i, x in enumerate(e + [1 << 30]):
        if x <= low:
            run += 1
        else:
            best = max(best, (run, i - run))
            run = 0
    return (a + (best[1] + best[0] / 2) * step) / RATE if best[0] >= 4 else t       # 80 ms o más: una pausa de verdad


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
            assemble([{"color": "#000000", "seconds": 1, "audio": tone}], os.path.join(d, "prueba.mp4"), quality="720p")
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


def pick_size(aspect, total, quality=""):
    """Tamaño del vídeo. Sin pedir otra cosa, 1080p; 720p solo si en este equipo (medido) 1080p haría esperar demasiado:
    más de cuatro minutos y de cuatro veces lo que dura el vídeo."""
    w, h = ASPECTS.get(aspect, ASPECTS["16:9"])
    k = QUALITY.get(str(quality or "").strip().lower())
    if k is None:
        wait = total * FPS * w * h / _SPEED["px"] if _SPEED["px"] else 0
        k = QUALITY["720p"] if wait > max(240, 4 * total) and w != h else 1.0
    return int(w * k) // 2 * 2, int(h * k) // 2 * 2


def _photo(path, w, h):
    """Una imagen derecha (una foto vertical guarda aparte cómo girarla) y no mayor de lo que hará falta."""
    from PySide6.QtCore import Qt, QSize
    from PySide6.QtGui import QImage, QImageReader
    r = QImageReader(path)
    r.setAutoTransform(True)
    r.setDecideFormatFromContent(True)
    z = r.size()
    if z.isValid() and z.width() * z.height() > 40e6:       # una foto enorme no cabe entera en lo que Qt permite
        r.setScaledSize(z.scaled(QSize(3 * max(w, h), 3 * max(w, h)), Qt.KeepAspectRatio))
    img = r.read()
    if img.isNull():
        raise RuntimeError(tr("No se pudo abrir la imagen: %s") % path)
    return img.convertToFormat(QImage.Format_RGB32 if not img.hasAlphaChannel() else QImage.Format_ARGB32_Premultiplied)


def photo_ok(path):
    from PySide6.QtGui import QImageReader
    r = QImageReader(path)
    r.setDecideFormatFromContent(True)
    if not r.canRead():
        raise RuntimeError(tr("No se pudo abrir la imagen: %s") % path)


class _Scene:
    """Lo que se ve en una escena. Lo que no cambia (el fondo, la foto a su tamaño, los textos) se prepara una vez; en cada
    fotograma solo se mueve la foto."""

    def __init__(self, sc, W, H, secs, family):
        from PySide6.QtCore import Qt, QRectF
        from PySide6.QtGui import QImage, QPainter, QColor, QFont, QLinearGradient
        self.W, self.H, self.secs, self.family = W, H, secs, family
        self.motion = sc.get("motion") or "zoom_in"
        self.back = QImage(W, H, QImage.Format_RGB32)
        self.img, self.lines, self.boxes = None, sc.get("_lines") or [], {}
        img = _photo(sc["image"], W, H) if sc.get("image") else None      # antes que el pincel: si falla, Qt cierra el programa
        p = QPainter(self.back)                                            # al soltar un lienzo a medio pintar
        p.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
        c = QColor(sc.get("color") or "#1f6f5c")
        c = c if c.isValid() else QColor("#1f6f5c")
        g = QLinearGradient(0, 0, W, H)
        g.setColorAt(0, c)
        g.setColorAt(1, c.darker(230))
        p.fillRect(0, 0, W, H, g)
        if img is not None:
            w, h = img.width(), img.height()
            cover, contain = max(W / w, H / h), min(W / w, H / h)
            fit = sc.get("fit") or ("contain" if cover / contain > 1.35 else "cover")   # muy distinta proporción: entera
            if fit == "contain":
                s = cover * 1.1
                small = img.scaled(max(1, w * 48 // max(w, h)), max(1, h * 48 // max(w, h)), Qt.IgnoreAspectRatio,
                                   Qt.SmoothTransformation)     # su propia copia, desenfocada y oscurecida, de fondo
                p.drawImage(QRectF((W - w * s) / 2, (H - h * s) / 2, w * s, h * s), small)
                p.fillRect(0, 0, W, H, QColor(0, 0, 0, 170))
            self.k = contain * 0.94 if fit == "contain" else cover
            big = self.k * 1.08
            if big < 1:                                    # a su tamaño máximo en pantalla: mover 12 megapíxeles es lento
                img = img.scaled(int(w * big), int(h * big), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self.img, self.w, self.h = img, w * self.k, h * self.k
        p.end()
        self.texts = []
        if sc.get("title"):
            self.texts.append(self._title(sc["title"]))
        if sc.get("caption"):
            self.texts.append(self._box(sc["caption"]))

    def _font(self, size, bold=False):
        from PySide6.QtGui import QFont
        f = QFont(self.family)
        f.setPixelSize(max(8, int(min(self.W, self.H) * size)))
        f.setBold(bold)
        return f

    def _label(self, rect, paint):
        from PySide6.QtGui import QImage, QPainter
        r = rect.toAlignedRect()
        img = QImage(r.width(), r.height(), QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.translate(-r.topLeft())
        paint(p)
        p.end()
        return r.topLeft(), img

    def _title(self, text):
        from PySide6.QtCore import Qt, QRectF
        from PySide6.QtGui import QColor, QFontMetricsF
        W, H = self.W, self.H
        r, size = QRectF(W * 0.08, H * 0.1, W * 0.84, H * 0.7), 0.075
        while size > 0.03 and QFontMetricsF(self._font(size, True)).boundingRect(r, Qt.AlignCenter | Qt.TextWordWrap,
                                                                                text).height() > r.height():
            size *= 0.88                                   # un título largo se hace más pequeño en vez de salirse

        def paint(p):
            p.setFont(self._font(size, True))
            p.setPen(QColor(0, 0, 0, 150))
            d = max(2, min(W, H) // 360)
            p.drawText(r.translated(d, d), Qt.AlignCenter | Qt.TextWordWrap, text)
            p.setPen(QColor("white"))
            p.drawText(r, Qt.AlignCenter | Qt.TextWordWrap, text)
        return self._label(r.adjusted(-4, -4, 8, 8), paint)

    def _box(self, text):
        """Un texto abajo sobre un recuadro oscuro. En vertical, más arriba: las redes tapan el final con sus botones."""
        from PySide6.QtCore import Qt, QRectF
        from PySide6.QtGui import QColor, QFontMetricsF
        W, H, tall = self.W, self.H, self.H > self.W
        f, flags = self._font(0.05 if tall else 0.045), Qt.AlignCenter | Qt.TextWordWrap
        br = QFontMetricsF(f).boundingRect(QRectF(0, 0, W * 0.8, H), flags, text)
        pad = min(W, H) * 0.025
        bottom = H * (0.8 if tall else 0.93)
        box = QRectF((W - br.width()) / 2 - pad, bottom - br.height() - 2 * pad, br.width() + 2 * pad, br.height() + 2 * pad)

        def paint(p):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 170))
            p.drawRoundedRect(box, pad * 0.6, pad * 0.6)
            p.setPen(QColor("white"))
            p.setFont(f)
            p.drawText(box, flags, text)
        return self._label(box.adjusted(-2, -2, 2, 2), paint)

    def line(self, t):
        return next((i for i, (a, b, _) in enumerate(self.lines) if a <= t < b), -1)

    def still(self):
        """¿Se ve igual todo el rato (salvo el subtítulo)?"""
        return self.img is None or self.motion == "none"

    def draw(self, p, t):
        from PySide6.QtCore import QRectF
        p.drawImage(0, 0, self.back)
        if self.img is not None:
            q = t / max(0.01, self.secs)
            z = {"zoom_in": 1.0 + 0.08 * q, "zoom_out": max(1.0, 1.08 - 0.08 * q), "none": 1.0}.get(self.motion, 1.06)
            dx = (-0.03 + 0.06 * q) * self.W if self.motion == "pan" else 0
            w, h = self.w * z, self.h * z
            p.drawImage(QRectF((self.W - w) / 2 + dx, (self.H - h) / 2, w, h), self.img)
        i = self.line(t)
        if i >= 0 and i not in self.boxes:
            self.boxes = {i: self._box(self.lines[i][2])}
        for at, img in self.texts + ([self.boxes[i]] if i >= 0 else []):
            p.drawImage(at, img)


def assemble(scenes, out, music=None, music_volume=0.22, aspect="16:9", progress=None, stop=None, quality="", info=None):
    """Monta el vídeo. scenes: [{image, color, title, caption, subtitle, lang, audio, seconds, motion, fit}]. Devuelve sus
    segundos. Cada escena dura lo que diga `seconds` o, si tiene audio, lo que dure su locución más medio segundo de aire.
    `caption` es un texto fijo; `subtitle`, lo que se narra, que aparece frase a frase con la voz. `quality`: 720p, 1080p,
    4k o «» (la mejor que este equipo monta sin esperar de más). `info` (dict) recibe el tamaño elegido."""
    if not scenes:
        raise RuntimeError(tr("El vídeo no tiene escenas."))
    for sc in scenes:                                    # lo que falta, antes de cargar nada
        if sc.get("image") and not os.path.isfile(sc["image"]):
            raise RuntimeError(tr("No se pudo abrir la imagen: %s") % sc["image"])
    from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer, QUrl, QSize
    from PySide6.QtGui import QImage, QPainter, QColor, QGuiApplication
    try:
        from PySide6.QtMultimedia import (QMediaCaptureSession, QVideoFrameInput, QAudioBufferInput, QMediaRecorder,
                                          QMediaFormat, QVideoFrame, QAudioBuffer, QAudioFormat)
    except ImportError as e:
        raise RuntimeError(tr("Falta la parte multimedia del sistema: %s") % e)
    if QCoreApplication.instance() is None:
        QGuiApplication([])
    tmp, out = tempfile.mkdtemp(prefix="jayth_video_"), os.path.abspath(out)
    part = out + ".parcial.mp4"
    try:
        voices, durs, plan = [], [], []
        for sc in scenes:
            v = _read_pcm(sc["audio"], tmp, MAX_SECONDS) if sc.get("audio") else array.array("h")
            voices.append(v)
            want = float(sc.get("seconds") or 0)
            durs.append(max(want, len(v) / RATE + LEAD + TAIL if v else (want or 4.0), 1.0))
        total = sum(durs)
        if total > MAX_SECONDS:
            raise RuntimeError(tr("El vídeo duraría %d s: como mucho %d s.") % (total, MAX_SECONDS))
        if total > 180 and not quality and not _SPEED["px"]:   # largo y sin medir: seis segundos de prueba lo dicen
            assemble([dict(next((x for x in scenes if x.get("image")), scenes[0]), audio=None, seconds=6)],
                     os.path.join(tmp, "prueba.mp4"), aspect=aspect, stop=stop, quality="1080p")
        W, H = pick_size(aspect, total, quality)
        if info is not None:
            info["size"] = (W, H)
        for sc, v, d in zip(scenes, voices, durs):
            sc = dict(sc)
            if sc.get("subtitle") and v:
                lines = phrases(sc["subtitle"], len(v) / RATE, v, sc.get("lang") or "", 42 if H > W else 70)
                sc["_lines"] = [(a + LEAD, b + LEAD, x) for a, b, x in lines]
            elif sc.get("subtitle") and not sc.get("caption"):
                sc["caption"] = sc["subtitle"]
            plan.append(sc)
        starts = [sum(durs[:i]) for i in range(len(durs))]
        if info is not None:
            info["starts"] = starts
        mix = _Mix(voices, [s + LEAD for s in starts], total, _read_pcm(music, tmp, total + 2, True) if music else None,
                   music_volume)
        if progress:
            progress(0, 1, tr("Audio listo"))

        family, ready = QGuiApplication.font().family(), {}
        for sc in plan:                                    # una imagen dañada se dice ahora, no a mitad del montaje
            if sc.get("image"):
                photo_ok(sc["image"])

        def scene(k):
            if k not in ready:                             # solo la escena en curso y la que se desvanece: caben cientos
                for old in [x for x in ready if x < k - 1]:
                    del ready[old]
                ready[k] = _Scene(plan[k], W, H, durs[k], family)
            return ready[k]

        nframes, last = int(total * FPS), {"key": None, "img": None}

        def frame(i):
            t = i / FPS
            k = max(0, bisect.bisect_right(starts, t + 1e-9) - 1)
            lt, now = t - starts[k], scene(k)
            edge = min(t, total - t)                          # entrada y salida desde negro
            mixing = k > 0 and lt < FADE
            key = (k, now.line(lt)) if now.still() and not mixing and edge >= FADE else None
            if key is None or key != last["key"]:
                img = QImage(W, H, QImage.Format_RGB32)
                p = QPainter(img)
                try:
                    p.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
                    now.draw(p, lt)
                    if mixing:                                # la escena anterior se desvanece encima
                        p.setOpacity(1 - lt / FADE)
                        scene(k - 1).draw(p, durs[k - 1] + lt)
                    if edge < FADE:
                        p.setOpacity(1 - edge / FADE)
                        p.fillRect(0, 0, W, H, QColor("black"))
                finally:
                    p.end()                                   # (soltar un lienzo a medio pintar cierra el programa)
                last.update(key=key, img=img)
            fr = QVideoFrame(last["img"])
            fr.setStartTime(int(t * 1e6))
            fr.setEndTime(int((i + 1) / FPS * 1e6))
            return fr

        fmt_a = QAudioFormat()
        fmt_a.setSampleRate(RATE)
        fmt_a.setChannelCount(2)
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
        # la calidad «alta» de Qt deja la música en 16 kb/s (se oye como por teléfono): se fijan los dos caudales, los que
        # recomienda YouTube (8 Mb/s a 1080p)
        rec.setQuality(QMediaRecorder.Quality.HighQuality)
        rec.setEncodingMode(QMediaRecorder.EncodingMode.AverageBitRateEncoding)
        rec.setVideoBitRate(int(W * H * FPS * 0.13))
        rec.setAudioBitRate(192000)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        if os.path.exists(part):
            os.remove(part)
        rec.setOutputLocation(QUrl.fromLocalFile(part))
        rec.setAutoStop(True)
        st = {"f": 0, "a": 0, "vdone": False, "adone": False, "cancel": False, "wait": None, "sound": None, "t": 0.0}
        chunk = RATE // 10
        loop, errs, failed = QEventLoop(), [], []

        def safe(fn):                                      # un error dentro de un aviso de Qt no llega a nadie: se guarda
            def run():
                try:
                    if not failed:
                        fn()
                except Exception as e:
                    failed.append(str(e))
                    loop.quit()
            return run

        def send_video():
            while not st["vdone"]:
                if stop is not None and stop.is_set() and not st["cancel"]:
                    st["cancel"] = True
                    rec.stop()
                    return
                if st["f"] >= nframes:
                    st["vdone"] = vin.sendVideoFrame(QVideoFrame())
                    return
                if st["wait"] is None:
                    st["wait"] = frame(st["f"])
                if not vin.sendVideoFrame(st["wait"]):    # la cola está llena: este mismo, cuando avise (dibujarlo otra
                    return                                 # vez era la mitad del trabajo del montaje)
                st["wait"] = None
                st["f"] += 1
                if st["f"] == FPS:                         # el primer segundo incluye el arranque: no cuenta para medir
                    st["t"] = time.time()
                if progress and st["f"] % FPS == 0:
                    progress(st["f"], nframes, "")

        def send_audio():
            while not st["adone"]:
                a = st["a"]
                if a >= mix.n:
                    st["adone"] = ain.sendAudioBuffer(QAudioBuffer())
                    return
                if st["sound"] is None:
                    st["sound"] = mix.piece(a, chunk)
                if not ain.sendAudioBuffer(QAudioBuffer(st["sound"].tobytes(), fmt_a, int(a / RATE * 1e6))):
                    return
                st["a"] += len(st["sound"]) // 2
                st["sound"] = None

        vin.readyToSendVideoFrame.connect(safe(send_video))
        ain.readyToSendAudioBuffer.connect(safe(send_audio))
        rec.errorOccurred.connect(lambda e, s: (errs.append(s), loop.quit()))
        rec.recorderStateChanged.connect(lambda s: loop.quit() if s == QMediaRecorder.RecorderState.StoppedState else None)
        seen = {"at": None, "t": time.time()}

        def alive():                                       # nunca se queda esperando para siempre: dos minutos sin avanzar
            if seen["at"] != (st["f"], st["a"]):
                seen.update(at=(st["f"], st["a"]), t=time.time())
            elif time.time() - seen["t"] > 120:
                loop.quit()
        guard = QTimer(interval=5000)
        guard.timeout.connect(alive)
        guard.start()
        rec.record()
        if rec.recorderState() != QMediaRecorder.RecorderState.StoppedState:
            loop.exec()
        guard.stop()
        if rec.recorderState() != QMediaRecorder.RecorderState.StoppedState:
            # soltarlo todo con el codificador aún en marcha cerraba el programa entero: se espera a que pare
            QTimer.singleShot(10000, loop.quit)
            rec.stop()
            if rec.recorderState() != QMediaRecorder.RecorderState.StoppedState:
                loop.exec()
        session.setRecorder(None)
        if st["cancel"]:
            raise RuntimeError(tr("Cancelado por el usuario."))
        if failed:
            raise RuntimeError(failed[0])                  # lo que falló fue preparar una escena (una imagen dañada)
        if errs or not os.path.isfile(part) or os.path.getsize(part) < 1000 or st["f"] < nframes:
            raise RuntimeError(tr("No se pudo crear el vídeo: %s") % (errs[0] if errs else tr("el codificador no terminó")))
        os.replace(part, out)
        if nframes >= 5 * FPS:
            _SPEED["px"] = (nframes - FPS) * W * H / max(0.05, time.time() - st["t"])
        return total
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            if os.path.exists(part):
                os.remove(part)
        except OSError:
            pass
