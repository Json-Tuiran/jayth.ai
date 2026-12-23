"""Música creada en el propio equipo con el motor de Jayth (llama.cpp): canciones con voz y acompañamiento a partir de
un estilo y una letra, o música sin letra para fondos de vídeos y presentaciones.

- Modelos (MUSIC_MODELS), descargados de Hugging Face (ggml-org) con su huella SHA-256:
  - YuE2 3B (M-A-P): 5,4 GB, estéreo a 48 kHz. Licencia CC BY-NC 4.0: solo para uso no comercial.
  - MiniMax Music 3 (MiniMax): 15,8 GB, más calidad, estéreo a 44,1 kHz. Licencia comunitaria: permite el uso
    comercial si se muestra «MiniMax-Music3» (y con autorización por encima de 20 M$ al año) y obliga a cumplir su
    política de uso (no imitar a otros artistas ni infringir derechos, avisar de que es música hecha con IA si se
    publica).
- Un llama-server aparte, en su propio puerto, con el modelo de música; se cierra al terminar cada canción (ocupa
  mucha memoria). La petición es la del /tts de llama-server: el texto «[Tags] estilo [Lyrics] letra».
- Salvaguardas (lo pide la licencia de MiniMax y es lo correcto con cualquiera): no se piden canciones «al estilo de»
  un artista real ni letras ajenas; el agente lo sabe y, además, safe_request() rechaza las peticiones que nombran a
  artistas o piden copiar canciones. Es una ayuda, no una garantía: un nombre poco conocido en minúsculas se le escapa.
"""
import os, re, json, time, wave, socket, threading, subprocess, unicodedata, urllib.request, urllib.error
from . import paths, osys
from .i18n import tr

MUSIC_MODELS = {
    "yue2": {"name": "YuE2 3B (M-A-P)", "repo": "ggml-org/YuE2-3B-GGUF", "license": "CC-BY-NC-4.0", "commercial": False,
             "files": (("YuE2-3B-Q8_0.gguf", 2308515712, "f5af08215f75c8c1d0209fa84f85e4918f99a62e974b73c6e44c22b53f7cda35"),
                       ("mmproj-YuE2-3B-BF16.gguf", 3104474688, "e94baa88cb6b925590f86ee2dfb1865fc0bf03c404b73645a1dc01e7f24f5017")),
             "ctx": 24576, "ram": 12, "score": 1200,
             "about": tr("Canciones con voz y música a partir de un estilo y una letra, hasta 6 minutos. Licencia CC BY-NC 4.0: "
                         "solo para uso no comercial.")},
    "minimax-music3": {"name": "MiniMax Music 3", "repo": "ggml-org/MiniMax-Music3-GGUF", "license": "MiniMax-Music3 Community",
                       "commercial": True,
                       "files": (("MiniMax-Music3-Q8_0.gguf", 9129107840, "f01413e96370f5cb3ee6dad43512b384828b0831d12b58beb868944bbe27825a"),
                                 ("mmproj-MiniMax-Music3-BF16.gguf", 6639652832, "a1bc68103b8f0a6f544e4e38417d173f755c40e22d825ef108e9ed9eac103256")),
                       "ctx": 20480, "ram": 24, "score": 0,
                       "about": tr("Más calidad, hasta 6 minutos. Pesado: va bien con una gráfica de 16 GB o más. Permite el uso "
                                   "comercial mostrando «MiniMax-Music3» y cumpliendo su política de uso.")},
}
LOG = os.path.join(paths.RUNTIME_DIR, "musica_llama.log")
FRAMES_PER_S = 25                                     # un código de audio cada 40 ms


def model_dir(mid, cfg=None):
    from . import core
    return os.path.join(core.models_dir(cfg), MUSIC_MODELS[mid]["repo"].replace("/", "__"))


def model_files(mid, cfg=None):
    d = model_dir(mid, cfg)
    return [os.path.join(d, f[0]) for f in MUSIC_MODELS[mid]["files"]]


def model_ready(mid, cfg=None):
    if mid not in MUSIC_MODELS:
        return False
    return all(os.path.isfile(p) and os.path.getsize(p) == f[1] for p, f in zip(model_files(mid, cfg), MUSIC_MODELS[mid]["files"]))


def model_size(mid):
    return sum(f[1] for f in MUSIC_MODELS[mid]["files"])


def installed(cfg=None):
    return [m for m in MUSIC_MODELS if model_ready(m, cfg)]


def choice(cfg=None):
    """El modelo de música elegido; si no hay elección, el que esté descargado (el más ligero primero)."""
    from . import core
    cfg = cfg or core.SET.snapshot()
    mid = cfg.get("music_model") or ""
    if mid in MUSIC_MODELS:
        return mid
    have = installed(cfg)
    return have[0] if have else "yue2"


def download_model(mid, progress=None, stop=None, cfg=None):
    from .provision import download
    m = MUSIC_MODELS[mid]
    total, base = model_size(mid), 0
    pr = progress or (lambda *a: None)
    for (name, size, sha), dest in zip(m["files"], model_files(mid, cfg)):
        url = "https://huggingface.co/%s/resolve/main/%s" % (m["repo"], name)
        download(url, dest, size, sha, lambda d, t, ph, b=base: pr(b + d, total, ph), stop)
        base += size
    if not model_ready(mid, cfg):
        raise RuntimeError(tr("La descarga del modelo de música no se completó."))


def remove_model(mid, cfg=None):
    from .componentes import remove_path
    SERVER.close()
    freed = sum(remove_path(p) for p in model_files(mid, cfg))
    d = model_dir(mid, cfg)
    if os.path.isdir(d) and not os.listdir(d):
        os.rmdir(d)
    return freed


# ---------------------------------------------------------------- salvaguardas
# Un artista o una obra concretos: «al estilo de <Nombre>», «sounds like <Name>», «cover de…», «la letra de "…"». Se mira sin
# acentos y sin contar con las mayúsculas de la expresión, pero sí con las del nombre: «estilo de Rosalía» es una persona;
# «estilo de los 80», «de Nueva Orleans» o «de Navidad», no.
_STYLE = re.compile(r"\b(?:estilo(?: musical| vocal)?(?: de| del| a)?|a la manera de|suen[ae] (?:como|a)|sonar (?:como|a)|parecid[oa]s? a|"
                    r"similar (?:a|to)|inspirad[oa]s? (?:en|por)|inspired by|in the (?:vein|manner|spirit) of|styles? of|sounds? like|"
                    r"reminiscent of|dans le style d[eu]|a la maniere d[eu]|im stil(?: von)?|nello stile di|stile di|ispirat[oa] a)\s+", re.I)
_PERSON = re.compile(r"\b(?:imita(?:ndo|r|cion)?(?: la voz)?(?: a| de)?|imitat(?:e|es|ing)|impersonating|(?:cant[ae]|cantara|cantad[oa]) "
                     r"(?:como|por)|sing(?:s|ing)? like|sung by|covers?(?: version)?(?: of| de| by)?|version de|remix (?:de|of)|"
                     r"tribut[eo] (?:a|to)|letra de|lyrics (?:of|from|to|by)|song by|cancion de|voz de|voice of)\s+", re.I)
_WEAK = re.compile(r"\b(?:like|como|wie|comme|come|tipo|a lo)\s+", re.I)
_SKIP = set("the a an el la los las un una de del al lo le les der die das il o os early late gran great".split())
# palabras con mayúscula que no son un artista: géneros, lugares, épocas, fiestas y compositores de hace siglos
_COMMON = set("""acoustic african alegre alternative ambient andalucia andes angeles anime arabic argentina atlanta autumn bach bachata
    ballad balkan barroco baroque beethoven berlin blues bogota bollywood bolero bossa brasil brazil british broadway bristol buenos
    california cali caribbean caribe carnaval celta celtic chicago chill china chinese chopin christmas cine classical colombia country
    cuba cuban cumbia dance debussy detroit disco disney drill drum dub eastern edm electronic electronica english epic espana espanol
    europa european fado film flamenco folk french funk gospel gregorian greek grunge habana halloween havana hawaii hip hollywood house ibiza
    india indian indie industrial instrumental ireland irish italian jamaica jamaican japan japanese jazz joropo klezmer korea korean
    latin latina latino lofi london londres louisiana manchester mardi mariachi medellin memphis merengue mexico miami middle motown mozart
    mpb navidad new nashville norteno nordic nova nueva nuevo opera orchestral orquesta paris pasillo pop punk ranchera rap reggae
    reggaeton renaissance rhythm rio rnb rock romantic rumba russian salsa samba satie scandinavian seattle sevilla ska son soul
    southern spain spanish spring summer sunday swing synth tango techno tejano texas tokio tokyo trance trap turkish vallenato venezuela
    viena vienna viking vivaldi waltz west western winter world york zouk""".split())
_GENRE = re.compile(r"(?i)[\w-]*(?:wave|core|pop|rock|step|house|hop|beat|ton|folk|jazz|metal|funk|soul|trap|gaze|ismo|[-&].*|\d.*)")
# los que más se piden, para reconocerlos aunque vayan en minúsculas o sin una expresión delante; con «*», los que además
# son una palabra corriente: solo cuentan detrás de una expresión
_ARTISTS = """AC/DC; Adele; Aitana; Alejandro Sanz; Anitta; Anuel; Ariana Grande; Arijit Singh; Bad Bunny; Beatles; Becky G; Bee Gees;
    Billie Eilish; Blackpink; Bob Dylan; Bob Marley; Bon Jovi; Britney Spears; Bruno Mars; BTS; Caetano Veloso; Camilo*; Carlos Vives;
    Celia Cruz; Chayanne; Coldplay; Daddy Yankee; Daft Punk; David Bowie; Drake*; Dua Lipa; Ed Sheeran; Elton John; Elvis; Eminem;
    Enrique Iglesias; Feid; Frank Sinatra; Freddie Mercury; Guns N' Roses; Harry Styles; Imagine Dragons; Iron Maiden; J Balvin;
    Joaquin Sabina; Juan Gabriel; Juan Luis Guerra; Juanes; Justin Bieber; Kanye West; Karol G; Katy Perry; Kendrick Lamar; Kiss*;
    Lady Gaga; Lana del Rey; Led Zeppelin; Linkin Park; Luis Fonsi; Luis Miguel; Madonna; Maluma; Mana*; Marc Anthony; Maroon 5;
    Metallica; Michael Jackson; Natalia Lafourcade; Nicki Minaj; Nirvana*; Olivia Rodrigo; Ozuna; Peso Pluma; Pink Floyd; Prince*;
    Queen*; Radiohead; Rammstein; Rauw Alejandro; Ricky Martin; Rihanna; Roberto Carlos; Rocio Durcal; Romeo Santos; Rosalia*;
    Sabrina Carpenter; Shakira; Silvio Rodriguez; Soda Stereo; Stevie Wonder; Stromae; Taylor Swift; The Weeknd; Tupac; U2;
    Vicente Fernandez; Whitney Houston; YOASOBI; 周杰伦; 邓丽君; 米津玄師; 宇多田ヒカル""".split(";")


def _bare(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if unicodedata.category(c) != "Mn")


def _any(names):
    return re.compile("(?<![a-z0-9])(?:%s)(?![a-z0-9])" % "|".join(re.escape(_bare(n.strip(" *\n")).lower()) for n in names))


_KNOWN, _FAMOUS = _any([n for n in _ARTISTS if "*" not in n]), _any(_ARTISTS)


def _someone(rest, person=False, weak=False):
    """¿Lo que sigue a «al estilo de», «cover de»… es un nombre propio?"""
    rest = re.split(r"[.,;:()\n]\s|$", rest, maxsplit=1)[0][:80]
    if not weak and re.match(r"[«\"“][^»\"”]{2,}", rest):
        return True                                       # una obra entre comillas
    if _FAMOUS.match(re.sub(r"^(?:(?:%s)\s+)*" % "|".join(_SKIP), "", rest.lower())):
        return True
    words = re.findall(r"[\w'’&$/-]+", rest)[:6]
    article = bool(words) and words[0].lower() in _SKIP
    while words and words[0].lower() in _SKIP:
        words.pop(0)
    if not words:
        return False
    name = [w[0].isupper() and w.lower() not in _COMMON and not _GENRE.fullmatch(w) for w in words] + [False]
    if weak or not name[0]:                                # más adelante, solo si parecen nombre y apellido
        return any(x and y for x, y in zip(name, name[1:])) or \
            person and not article and words[0].islower() and person == "imita"
    return True


def safe_request(style, lyrics=""):
    """'' si se puede pedir; si no, el motivo. No se imita a artistas reales ni se copian canciones (lo exige la
    licencia de MiniMax Music 3 y es lo justo con cualquier modelo)."""
    s, ly = re.sub(r"\s+", " ", _bare(style)), _bare(lyrics)[:300]
    if (_KNOWN.search(s.lower()) or any(_someone(s[m.end():]) for m in _STYLE.finditer(s)) or
            any(_someone(s[m.end():], "imita" if m.group(0).lower().startswith("imita") else "si") for m in _PERSON.finditer(s)) or
            any(_someone(s[m.end():], weak=True) for m in _WEAK.finditer(s)) or
            # en la letra se puede nombrar a quien sea; lo que no, es pedir la de otra canción
            any(_someone(ly[m.end():]) for m in re.finditer(r"(?i)\b(?:cover (?:of|de)|letra de|lyrics (?:of|from))\s+", ly))):
        return tr("No se crean canciones que imiten a un artista o una canción existente. Describe el estilo con géneros, "
                  "instrumentos, tempo y ambiente (p. ej. «pop acústico, 96 BPM, guitarra y piano, voz femenina suave»).")
    return ""


def song_text(style, lyrics="", instrumental=False):
    """El texto que entienden YuE2 y MiniMax Music 3: «[Tags] estilo» y «[Lyrics] letra» (con etiquetas de estructura)."""
    style = re.sub(r"\s+", " ", (style or "").strip())[:2000]
    lyrics = (lyrics or "").strip()
    if instrumental or not lyrics:
        lyrics = "[intro]\n\n[instrumental]\n\n[outro]"
        if "instrumental" not in style.lower():
            style = (style + ", instrumental, no vocals").strip(", ")
    elif not re.search(r"^\s*\[", lyrics, re.M):           # sin estructura: un verso y un estribillo
        parts = [p.strip() for p in re.split(r"\n\s*\n", lyrics) if p.strip()]
        tags = ["[verse]", "[chorus]", "[verse]", "[chorus]", "[bridge]", "[chorus]"]
        lyrics = "\n\n".join("%s\n%s" % (tags[i % len(tags)], p) for i, p in enumerate(parts))
    return "[Tags]\n%s\n[Lyrics]\n%s\n" % (style, lyrics[:20000])


# ---------------------------------------------------------------- servidor
def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class MusicServer:
    """El llama-server con el modelo de música: se arranca para cada encargo y se cierra al terminar."""

    def __init__(self):
        self.proc, self.port, self.mid = None, 0, ""
        self.lock = threading.Lock()
        self.halt = False                                 # stop(): la canción en marcha se da por cancelada

    def running(self, mid=None):
        return self.proc is not None and self.proc.poll() is None and (mid is None or mid == self.mid)

    def start(self, mid, cfg=None, timeout=600, stop=None):
        from . import core, voces
        cfg = cfg or core.SET.snapshot()
        if self.running(mid):
            return self.port
        self.close()
        exe = voces.engine_exe(cfg)
        if not exe:
            raise RuntimeError(tr("Jayth aún no tiene su motor (llama.cpp). Instálalo desde Ajustes › Modelos › "
                                  "Asistente de configuración…"))
        if not model_ready(mid, cfg):
            raise RuntimeError(tr("El modelo de música aún no está descargado. Descárgalo en Ajustes › Música."))
        fs = model_files(mid, cfg)
        self.port = _free_port()
        cmd = [exe, "-m", fs[0], "-mm", fs[1], "--host", "127.0.0.1", "--port", str(self.port), "-c", str(MUSIC_MODELS[mid]["ctx"]),
               "-t", str(int(cfg.get("threads") or os.cpu_count() or 4)), "-np", "1"]
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        log = open(LOG, "w", encoding="utf-8", errors="replace")
        try:
            self.proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                         cwd=os.path.dirname(exe), **osys.popen_kwargs())
        finally:
            log.close()
        self.mid = mid
        proc = self.proc
        end = time.time() + max(timeout, model_size(mid) / 10e6)      # un disco lento lee unos 10 MB/s
        while time.time() < end:
            if self.halt or (stop is not None and stop.is_set()):
                self.close()
                raise RuntimeError(tr("Cancelado."))
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen("http://127.0.0.1:%d/health" % self.port, timeout=3) as r:
                    if r.status == 200:
                        return self.port
            except Exception:
                pass
            time.sleep(0.5)
        self.close()
        raise RuntimeError(self.explain() or tr("El servidor de música no respondió a tiempo."))

    def explain(self):
        from . import voces
        try:
            with open(LOG, encoding="utf-8", errors="replace") as f:
                text = f.read()[-8000:]
        except OSError:
            return ""
        if re.search(r"(?i)unknown (model )?architecture|unknown projector|failed to load (model|mmproj|multimodal)|"
                     r"missing from the mmproj|failed to load the layers", text):
            return tr("El motor (llama.cpp) es anterior a este modelo de música. Actualízalo en Ajustes › Actualizaciones; "
                      "si usas una compilación propia de llama.cpp, actualízala tú o elige el motor de Jayth en el asistente.")
        if re.search(r"(?i)failed to allocate|out of memory|bad_alloc|not enough memory", text):
            return tr("No hay memoria suficiente para el modelo de música. Cierra otros programas (o apaga el modelo de "
                      "texto de Jayth) y vuelve a intentarlo.")
        return voces._explain_log(text)

    def generate(self, mid, text, out, seconds=0, cfg=None, seed=-1, stop=None, timeout=0):
        """Una canción → WAV en `out`. `seconds` limita la duración (0: la que decida el modelo, hasta 6 min)."""
        timeout = timeout or max(7200, (seconds or max_seconds(mid)) * 120)   # un equipo lento necesita su tiempo; se puede cancelar
        with self.lock:
            self.halt = False
            port = self.start(mid, cfg, stop=stop)
            body = {"input": text, "response_format": "wav", "seed": int(seed)}
            fast = fast_mode(cfg)
            if fast:                                     # sin gráfica: menos pasos de difusión y sin partitura previa
                body["flow_steps"] = 8                   # (medido: 20 s de música en ~6 min en lugar de más de 20)
                if mid == "yue2":
                    body["voice"] = "off"
            if seconds:
                body["n_predict"] = int(seconds * FRAMES_PER_S) + (0 if fast else MUSIC_MODELS[mid]["score"])
            req = urllib.request.Request("http://127.0.0.1:%d/tts" % port, data=json.dumps(body).encode("utf-8"),
                                         headers={"Content-Type": "application/json", "User-Agent": "Jayth"})
            result = {}

            def call():
                try:
                    with urllib.request.urlopen(req, timeout=timeout) as r:
                        result["data"] = r.read()
                except urllib.error.HTTPError as e:
                    result["err"] = tr("El servidor de música respondió con un error (HTTP %d): %s") % (e.code, e.read(400).decode("utf-8", "replace"))
                except Exception as e:
                    result["err"] = self.explain() or str(e)
            th, t0 = threading.Thread(target=call, daemon=True), time.time()
            th.start()
            while th.is_alive():
                th.join(0.5)
                if stop is not None and stop.is_set():
                    self.close()                            # cancelar: se corta el servidor
                    raise RuntimeError(tr("Cancelado."))
            self.close()                                    # libera la memoria (varios GB)
            if self.halt:
                raise RuntimeError(tr("Cancelado."))
            if "err" in result:
                raise RuntimeError(result["err"])
            data = result.get("data") or b""
            if len(data) < 1000:
                raise RuntimeError(tr("El servidor de música no devolvió audio."))
            os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
            with open(out, "wb") as f:
                f.write(data)
            _learn(mid, cfg, (time.time() - t0) / max(1.0, duration(out)))
            return out

    def close(self):
        """Cierra el servidor (solo el proceso que abrió), sin esperar a nada."""
        proc, self.proc = self.proc, None
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()                                 # llama-server no abre otros procesos
                proc.wait(3)
            except (OSError, subprocess.TimeoutExpired):
                pass


SERVER = MusicServer()


def stop():
    """Cancela la canción en marcha, si la hay, y libera su memoria. Es lo que se llama al cerrar Jayth."""
    SERVER.halt = True
    SERVER.close()


def fast_mode(cfg=None):
    """¿Equipo sin tarjeta gráfica para el motor? Entonces la música se crea en modo rápido (algo menos de calidad)."""
    from . import core
    cfg = cfg or core.SET.snapshot()
    return (cfg.get("backend") or "cpu") == "cpu"


def max_seconds(mid):
    return int(MUSIC_MODELS.get(mid, {}).get("max_seconds") or 360)


PACE = os.path.join(paths.RUNTIME_DIR, "musica_ritmo.json")       # segundos de trabajo por segundo de música, medidos aquí


def pace(mid, cfg=None):
    """Segundos que tarda este equipo en crear uno de música con ese modelo, o None si aún no se ha medido."""
    try:
        with open(PACE, encoding="utf-8") as f:
            return float(json.load(f)["%s|%s" % (mid, "rapido" if fast_mode(cfg) else "completo")])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _learn(mid, cfg, rate):
    try:
        with open(PACE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    try:
        d = dict(d if isinstance(d, dict) else {}, **{"%s|%s" % (mid, "rapido" if fast_mode(cfg) else "completo"): round(rate, 2)})
        with open(PACE, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass


def default_seconds(mid, cfg=None):
    """Cuánta música crear si no se pide una duración: 0 (la que decida el modelo) con gráfica; sin ella, lo que este equipo
    haga en unos diez minutos según lo medido, y medio minuto si todavía no se ha medido."""
    if not fast_mode(cfg):
        return 0
    r = pace(mid, cfg)
    return max(30, min(max_seconds(mid), int(600 / max(r, 0.1)))) if r else 30


def duration(path):
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return 0.0
