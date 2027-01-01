# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Cuentas exactas con tablas: sumar, agrupar y cruzar varios Excel o CSV (lo vendido por cliente, lo que falta en el inventario…).

El modelo solo dice qué cuenta quiere, en SQL; los datos salen de los archivos y la cuenta la hace SQLite, que viene con Jayth. Así
no hay que tener Python en el equipo ni copiar los números a mano, que es donde un modelo pequeño se salta una fila o cambia una cifra.

- Cada hoja es una tabla, con nombres sencillos (sin espacios ni acentos). Una tabla ancha (recetas con un ingrediente por
  columna) sale además «a lo largo», con una fila por ingrediente, que es como se puede cruzar con otra.
- Los textos se comparan sin mayúsculas ni acentos: «Pan Francés» y «pan frances» son lo mismo.
- El resultado de cada consulta es una hoja del Excel y también una tabla para las siguientes.
- «panes franceses» en un pedido y «Pan francés» en la lista de precios también: se escriben como en la lista, y se dice.
- Si algo de una tabla no está en la otra (un producto sin precio), se dice: al cruzarlas desaparecería sin avisar."""
import csv, datetime, functools, io, json, locale, math, os, re, sqlite3, time, unicodedata
from . import i18n
from .i18n import tr

EXTS = (".xlsx", ".xlsm", ".xltx", ".ods", ".csv", ".tsv")
MOST_ROWS = 200_000
_WORDS = set("abort action add all alter and as asc before begin between by case cast check collate column commit constraint create cross current default delete desc distinct drop each else end "
             "escape except exists explain fail filter following for foreign from full glob group groups having if ignore in index inner insert instead intersect into is isnull join key left like "
             "limit match natural no not nothing notnull null of offset on or order others outer over partition plan pragma preceding primary query range recursive references regexp release rename "
             "replace restrict returning right rollback row rows savepoint select set table temp then ties to transaction trigger unbounded union unique update using vacuum values view virtual when "
             "where window with without".split())
# la fila de totales de una tabla, tal cual («Total», «Sous-total», «総計»); con algo detrás («Total enero», «Suma») solo si su cifra es de verdad la suma
_TOTAL = re.compile(r"(?:(?:sub|gran|grand|sous) ?)?total(?:es|e|s|i|aux)?(?: (?:general|geral|generale?|complessivo|global))?|gesamt(?:summe|ergebnis|betrag)?|zwischensumme|[总總][计計额額]|[総總]?合[计計]|総額|[小総總][计計]|累[计計]")
_TOTALISH = re.compile(r"(?:(?:sub|gran|grand|sous) ?)?total(?:es|e|s|i|aux)?\b.*|(?:summe|suma|somme|soma|somma|sum|gesamt\w*|zwischensumme)\b.*")
_UNIT = re.compile(r"\s*[(\[]\s*([^()\[\]]{1,14})\s*[)\]]\s*$")


class Bad(ValueError):
    """Algo que el modelo puede corregir: una tabla que no se lee, una consulta mal escrita…"""


@functools.lru_cache(200_000)
def fold(s):
    """Sin mayúsculas ni acentos, para comparar. En japonés «パン» y «バン» no son la misma palabra: esas dos marcas no son acentos."""
    s = "".join(c for c in unicodedata.normalize("NFD", str(s).casefold()) if c in "\u3099\u309a" or unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


def ident(s, used=(), start="c"):
    """Un nombre que se puede escribir en SQL sin comillas: «Precio por unidad» → precio_por_unidad."""
    n = "_".join(re.findall(r"[^\W_]+", fold(s)))[:60].strip("_") or start
    if n[0].isdigit():
        n = "%s_%s" % (start, n)
    if n in _WORDS:
        n += "_"
    base, k = n, 2
    while n in used:
        n, k = "%s_%d" % (base, k), k + 1
    return n


_SMALL = set("de del la las el los con para por y e o a en of the and with in da do das dos com di du des le les der die das mit und il lo gli per al d l".split())      # («sin» no: el agua sin gas es otra)
_ENDS = (("z", "ces"), ("y", "ies"), ("m", "ns"), ("l", "is"), ("ao", "oes"), ("ao", "aes"), ("ao", "aos"), ("o", "i"), ("a", "e"), ("e", "i"), ("io", "i"), ("co", "chi"), ("ca", "che"), ("al", "aux"))


def plural(a, b):
    """¿Es la misma palabra, en singular y en plural (pan, panes; lápiz, lápices; dolce, dolci)? «Juan» y «Juana» no."""
    a, b = sorted((fold(a), fold(b)), key=len)
    if a == b:
        return True
    if len(a) < 3:
        return False
    if b.startswith(a) and b[len(a):] in ("s", "es", "n", "en", "e", "x", "nen") + ("er",) * (i18n.LANG == "de"):      # («stick» y «sticker» son dos cosas)
        return True
    return any(p.endswith(x) and q.endswith(y) and p[:-len(x)] == q[:-len(y)] and len(p) - len(x) >= (1 if x == "ao" else 2) for p, q in ((a, b), (b, a)) for x, y in _ENDS if (x, y) != ("a", "e") or i18n.LANG == "it")      # (la tinta y el tinte)


@functools.lru_cache(50_000)
def _words(s):
    """Las palabras que dicen qué es. Una letra suelta al final también: la vitamina E no es la D, ni el piso A el B."""
    ws = re.findall(r"[^\W_]+", unicodedata.normalize("NFC", str(s)))
    title = all(w[:1].isupper() or not w[:1].isalpha() for w in ws)      # «Huevos Y Tocino»: ahí la mayúscula no dice nada
    return tuple(fold(w) for i, w in enumerate(ws) if fold(w) not in _SMALL or len(w) == 1 and (i in (0, len(ws) - 1) or w.isupper() and not title) and len(ws) > 1)


_PLACE = re.compile(r"\s*(?:El|La|Los|Las|Le|Les|The|Il|Lo|Gli|O|A|Os|As|Der|Die|Das)\s+[^\W\d_a-zà-ÿ]")


def same(a, b):
    """¿Son el mismo nombre, salvo el plural y las palabras pequeñas («galletas de avena», «Galleta avena»)?"""
    x, y = _words(a), _words(b)
    if x != y and bool(_PLACE.match(str(a))) != bool(_PLACE.match(str(b))):       # «Palma» no es el singular de «Las Palmas»
        return False
    return bool(x) and len(x) == len(y) and all(plural(p, q) for p, q in zip(x, y))


# ---------------------------------------------------------------- leer
def _cell(s):
    """Lo que hay en una celda de un Excel, de texto a número si es un número. Un código (007, o uno de veinte cifras) sigue siendo texto."""
    s = (s or "").strip()
    m = re.match(r"(.*?) \[=.*\]$", s, re.S)                    # el valor y, detrás, la fórmula de la que sale
    s = m.group(1) if m else s
    if not s:
        return None
    if re.fullmatch(r"-?(?:0|[1-9]\d{0,14})(?:\.\d*[1-9])?(?:e[+-]\d+)?", s, re.I):
        v = float(s)
        return int(v) if v.is_integer() and abs(v) < 1e15 else v
    if re.fullmatch(r"-?\d+(?:\.\d+)?%", s):
        return float(s[:-1]) / 100
    return s


def _csv(path):
    with open(path, "rb") as f:
        raw = f.read()
    from . import i18n
    here = {"ja": ("cp932",), "zh": ("gb18030",)}.get(i18n.LANG, ())
    for enc in (("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ()) + ("utf-8-sig",) + here + ("cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeError:
            pass
    m = re.match(r"\s*sep=(.)\r?\n", text)                     # la línea con la que Excel dice qué separa las columnas
    text = text[m.end():] if m else text
    head = [l for l in text.splitlines()[:20] if l.strip()]
    sep = m.group(1) if m else max((";", "\t", ",", "|"), key=lambda c: (min((l.count(c) for l in head), default=0) > 0, sum(l.count(c) for l in head)))
    return [[c.strip() or None for c in r] for r in csv.reader(io.StringIO(text), delimiter=sep)], sep


class Rows(list):
    """Las filas de una hoja, con lo que ayuda a entender sus cifras: qué separa las columnas de un CSV y las fórmulas sin calcular."""
    sep, blind = "", 0


def grids(path, stop=None):
    """[(hoja, filas)] de un archivo; cada celda es un texto, un número o None."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in EXTS:
        raise Bad("%s no es una tabla: se admiten %s." % (os.path.basename(path), ", ".join(EXTS)))
    if ext in (".csv", ".tsv"):
        rows, sep = _csv(path)
        rows = Rows(rows)
        rows.sep = sep
        return [("", rows)]
    from . import lectura
    try:
        d = lectura.open_document(path)
        out = []
        for i in range(d.n):
            rows = Rows()
            for line in d.read_part(i, False, stop).split("\n")[1:]:
                a, _, rest = line.partition("\t")
                if not a.isdigit():                             # detrás de las filas van notas y comentarios
                    break
                cells = rest.split("\t")
                rows.blind += sum(c.startswith("=") for c in cells)              # (un Excel hecho por un programa puede no llevar el resultado)
                rows.append([None if c.startswith("=") else _cell(c) for c in cells])
            out.append((d.name(i), rows))
        return out
    except (RuntimeError, OSError, KeyError) as e:
        raise Bad("No se pudo leer %s: %s" % (os.path.basename(path), e))


def table_of(rows, notes=None):
    """(cabecera, filas, filas de totales quitadas) de una hoja: puede llevar encima un título o filas en blanco. En `notes` se apunta lo dudoso."""
    sep, blind = getattr(rows, "sep", ""), getattr(rows, "blind", 0)
    rows = [r for r in rows if any(c not in (None, "") for c in r)]
    if not rows:
        return [], [], 0
    wide = max(len(r) for r in rows)
    full = lambda r: sum(c not in (None, "") for c in r)
    figure = lambda c: isinstance(c, (int, float)) or isinstance(c, str) and _figure(c) is not None
    usual = sorted(full(r) for r in rows)[len(rows) // 2]

    def heads(i):
        """¿Puede ser esta la fila de los nombres? Sin cifras (salvo los años o los meses de «Producto | 2024 | 2025») y sin una fila de datos encima."""
        r = rows[i]
        nums = [c for c in r if figure(c)]
        if full(r) < max(1, usual * 0.6) or any(full(x) >= full(r) and any(map(figure, x)) for x in rows[:i]):
            return False
        whole = [_value(_figure(c), ".") if isinstance(c, str) else c for c in nums]
        return not nums or not figure(r[0]) and len(nums) >= 2 and len(set(whole)) == len(whole) and (all(1900 <= n <= 2100 for n in whole) or whole == list(range(1, len(whole) + 1)))
    top = next((i for i in range(min(15, len(rows))) if heads(i)), None)
    if top is None:                                             # sin cabecera: todo son datos
        head, body = [None] * wide, rows
    else:
        head, body = list(rows[top]) + [None] * (wide - len(rows[top])), rows[top + 1:]
    body = [list(r) + [None] * (wide - len(r)) for r in body]
    cols = [k for k in range(wide) if head[k] not in (None, "") or any(r[k] not in (None, "") for r in body)]
    names = [str(int(head[k]) if isinstance(head[k], float) and head[k].is_integer() else head[k]).strip() if head[k] not in (None, "") else "" for k in cols]
    out = [[r[k] for k in cols] for r in body]
    for k in range(len(cols)):
        _dates(out, k, names[k], notes)
        _numbers(out, k, names[k], sep, notes)
    keep = _untotal(out)
    odd = [r for r in keep if isinstance(r[0], str) and _TOTAL.fullmatch(fold(r[0]).strip(" :."))]
    if odd and notes is not None:
        notes.append("hay %d filas que empiezan por «%s» y no son la suma de las demás: cuentan como una más. Si son un total, quítalas con un WHERE." % (len(odd), odd[0][0]))
    if blind and notes is not None:
        notes.append("%d celdas son fórmulas que nadie ha calculado todavía y aquí están vacías: que el usuario abra ese Excel, lo guarde y lo repitas, o haz tú esa cuenta con una consulta." % blind)
    return names, keep, len(out) - len(keep)


def _untotal(rows):
    """Las filas sin las de totales, que se sumarían dos veces. «Total enero» o «Suma» puede ser un nombre: solo si su cifra es la suma de las de encima."""
    full, texts = lambda r: sum(c not in (None, "") for c in r), lambda r: sum(isinstance(c, str) and bool(c) for c in r)
    out, since, usual = [], [], sorted(map(full, rows))[len(rows) // 2] if rows else 0
    is_total = lambda r: bool(r) and isinstance(r[0], str) and bool(_TOTAL.fullmatch(fold(r[0]).strip(" :.")))
    many = sum(map(is_total, rows))

    def under(i):                                               # las filas que van debajo, hasta el siguiente total
        j = next((j for j in range(i + 1, len(rows)) if is_total(rows[j])), len(rows))
        return rows[i + 1:j]
    for i, r in enumerate(rows):
        first = next((c for c in r if c not in (None, "")), None)
        name = re.sub(r"[-‐–]", " ", fold(first)).strip(" :.") if isinstance(first, str) else ""
        nums = [(k, c) for k, c in enumerate(r) if isinstance(c, (int, float))]
        adds = lambda rs, off=1e-6: rs and any(c and abs(sum(x[k] for x in rs if isinstance(x[k], (int, float))) - c) < 0.01 + abs(c) * off for k, c in nums)
        if nums and _TOTAL.fullmatch(name) and not (i < len(rows) - 1 and full(r) >= usual and (many == 1 or texts(r) > 1) and not adds(since, 0.005) and not adds(out, 0.005)
                                                    and not adds(rows[i + 1:], 0.005) and not adds(under(i), 0.005)):      # (un proveedor que se llama «Total»; arriba o abajo, un total es la suma de los demás)
            since = []
            continue
        if nums and _TOTALISH.fullmatch(name):
            big = max(nums, key=lambda x: abs(x[1]))            # «Total Quartz | 1 | 48» no es el total de «Shell Helix | 1 | 45» porque cuadre el 1
            fits = lambda rs: bool(rs) and [k for k, c in nums if abs(sum(x[k] for x in rs if isinstance(x[k], (int, float))) - c) < 0.01 + abs(c) * 1e-6]
            if any(got and (len(got) == len(nums) or len(rs) > 1 and big[0] in got) for rs in (since, out) for got in [fits(rs)]):
                since = []
                continue
        out.append(r)
        since.append(r)
    return out


_CLOCK = re.compile(r"(\d{1,4}):([0-5]\d)(?::([0-5]\d))?(?:\s*([ap])\.?\s?m\.?)?", re.I)


@functools.lru_cache(100_000)
def clock(s):
    """«8:30», «07:15:00» o «2:30 pm», en horas con decimales. None si no es una hora ni una duración."""
    m = _CLOCK.fullmatch(s.strip()) if isinstance(s, str) else None
    if not m or m.group(4) and not 1 <= int(m.group(1)) <= 12:
        return None
    h = int(m.group(1)) % 12 + 12 * (m.group(4).lower() == "p") if m.group(4) else int(m.group(1))
    return h + int(m.group(2)) / 60 + int(m.group(3) or 0) / 3600


@functools.lru_cache(200_000)
def _order(s):
    """Con lo que se comparan dos textos: sin mayúsculas ni acentos, y las horas como horas (las 7:15 van antes que las 10:00)."""
    h = clock(s) if ":" in s else None
    return fold(s) if h is None else "%011.6f" % h


# «12,5 kg», «500 g», «12 uds»: la celda se queda como está (con ella se cruzan las tablas y se busca «500 g») y solo es una cifra al hacer cuentas con ella
_UNITS = {"kg": "kgs?|kilos?", "g": "g|grs?|gramos?", "mg": "mg", "t": "t|ton(?:eladas?|s)?", "lb": "lbs?", "oz": "oz", "l": "l|lts?|lit(?:ro|er|re)s?", "ml": "ml", "cl": "cl", "gal": "gal(?:on(?:es|s)?)?",
          "km": "km", "m": "m|mts?|metros?", "cm": "cm", "mm": "mm", "m2": "m[2²]", "m3": "m[3³]", "ha": "ha", "kwh": "kwh", "kw": "kw", "w": "w", "h": "h|hs|hrs?|horas?|hours?", "min": "min(?:utos?|s)?",
          "ud": "uds?|und?s?|unid(?:ad(?:es)?)?|unidades?|units?|u|pzas?|piezas?|pcs?|stk|stuck", "caja": "cajas?|box(?:es)?", "paquete": "paq(?:uetes?)?|packs?", "bolsa": "bolsas?", "botella": "botellas?", "docena": "docenas?", "rollo": "rollos?"}
_MEASURED = re.compile(r"([-−]?\d[\d.,'’ \u00a0\u202f]*?)\s*(?:%s)\.?" % "|".join("(?P<%s>%s)" % x for x in _UNITS.items()), re.I)
_PACKS = ("caja", "paquete", "bolsa", "botella", "docena", "rollo")      # «2 docenas» entre cantidades sueltas no son 2


_ONE_UNIT = re.compile(r"(?:(?:por|la|una?|per|each|par|pro|a|al|cada)\s+)*(?:unidad(?:es)?|units?|unites?|unidades?|stuck|einzeln?|unita|piezas?|pieces?|pecas?|pezzo|pz|pcs?|uds?|und|un|ea|each|suelt[oa]s?|individual|par|pair|単品|1個|个|件)\.?")
_PIECES = re.compile(r"(?:unidad\w*|units?|unites?|stuck|unita|piezas?|pieces?|pecas?|pezz[oi]|pz|pzs|pcs?|uds?|und|unds|un|pares|pairs?|par|x|de|por|per|en|cada|c|個|入|个|件|本|枚|"
                     r"latas?|botell\w+|frascos?|sobres?|hojas?|rollos?|tabletas?|capsulas?|bolsas?|barras?|tubos?|cans?|bottles?|sheets?|rolls?|tablets?|bags?|garrafas?|folhas?|boites?|bouteilles?|feuilles?|"
                     r"dosen?|flaschen?|blatt|rollen?|bottiglie?|fogli|rotoli?|lattine?)")
_DOZEN = r"(?:docenas?|dozens?|duzias?|douzaines?|dutzend|dozzin[ae])"


@functools.lru_cache(100_000)
def pack_size(s):
    """Cuántas unidades trae un empaque tal como lo escribe el proveedor: «caja x 1000» → 1000, «paquete de 12 uds de 330 ml» → 12, «unidad» → 1. None si no
    lo dice (un «bulto de 50 kg» es otra cosa)."""
    if isinstance(s, (int, float)):
        return s if s > 0 else None
    t = fold(s or "").replace("×", " x ").replace("*", " x ").strip(" .")
    if _ONE_UNIT.fullmatch(t):
        return 1
    if re.search(r"(?<![^\W_])%s(?![^\W_])" % _DOZEN, t):         # («docena x 3»: ¿36, o 3? No se adivina)
        return 12 if re.fullmatch(r"(?:(?:por|una?|la|per|a|cada|1|caja|de|x)\s+)*" + _DOZEN, t) else None
    if re.search(r"(?<![^\W_])(?:ref|talla|size|lote|modelo|norma|iva|n\.?º|no)(?![^\W_])", t):
        return None
    got = []
    for m in re.finditer(r"(?<![\w/.,])(?:x\s*)?(\d[\d.,]*)(\s*)([^\W\d_]*)(/?)", re.sub(r"(?<![^\W_])x(?=\d)", "x ", re.sub(r"(?<=\d)x(?=\s?\d)", " x ", t))):
        n, word = m.group(1).strip(".,"), m.group(3)
        if m.group(4) and not word:                             # «1/2» es una medida
            return None
        if word and not _PIECES.fullmatch(word):                # 330 ml, 50 kg, 3 m
            if _MEASURED.fullmatch("1 " + word):
                continue
            if _LAPSE.fullmatch("1 " + word) or not re.search(r"[^\W\d_]{4,}", word):      # «2 días»; pero «caja de 100 guantes» son 100
                return None
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", n):
            n = re.sub(r"[.,]", "", n)
        if not n.isdigit():
            return None
        got.append(int(n))
    return got[0] if len(got) == 1 and got[0] > 0 else None


@functools.lru_cache(100_000)
def measure(s):
    """(la cifra tal como está escrita, de qué unidad es) de «12,5 kg», o None."""
    m = _MEASURED.fullmatch(unicodedata.normalize("NFC", s).strip()) if s[:1].isdigit() or s[:1] in "-− " else None
    got = _figure(m.group(1)) if m else None
    return (got, m.lastgroup) if got else None


_SCALE = {"mg": ("g", 0.001), "g": ("g", 1), "kg": ("g", 1000), "t": ("g", 1e6), "lb": ("g", 453.59237), "oz": ("g", 28.349523125), "ml": ("ml", 1), "cl": ("ml", 10), "l": ("ml", 1000), "gal": ("ml", 3785.411784),
          "mm": ("m", 0.001), "cm": ("m", 0.01), "m": ("m", 1), "km": ("m", 1000), "min": ("h", 1 / 60), "h": ("h", 1), "ud": ("ud", 1), "docena": ("ud", 12)}


def unit_of(s):
    """La unidad de «Kilos», «gr» o «uds.», con un solo nombre para cada una; tal cual si no se conoce."""
    m = measure("1 " + str(s))
    return m[1] if m else fold(s)


def in_unit(v, a, b):
    """v, que está en la unidad a, puesta en la b: 4000 g son 4 kg. None si no son de lo mismo (g y ml)."""
    if not isinstance(v, (int, float)) or a in (None, "") or b in (None, ""):
        return v
    a, b = unit_of(a), unit_of(b)
    if a == b or plural(a, b):                                  # («sacos» y «saco»)
        return v
    x, y = _SCALE.get(a), _SCALE.get(b)
    return round(v * x[1] / y[1], 9) if x and y and x[0] == y[0] else None


def sizes(vals):
    """(unidad, {celda: su cifra}) de las celdas de una columna que llevan la unidad escrita, si es la misma en todas. Entre cifras sueltas, «12 uds» son 12."""
    texts = {v for v in vals if isinstance(v, str) and v.strip()}
    got = {t: m for t in texts for m in [measure(t)] if m}
    alone = not any(isinstance(v, (int, float)) for v in vals)
    kinds = {m[1] for m in got.values()}
    if len(got) < len(texts) or len(kinds) > 1 or not alone and kinds & set(_PACKS):
        got = {} if alone else {t: m for t, m in got.items() if m[1] == "ud"}
    mark = _mark([m[0][0] for m in got.values()])[0]
    out = {t: v for t, m in got.items() for v in [_value(m[0], mark)] if v is not None}
    return next(iter(kinds)) if len(kinds) == 1 and len(out) == len(texts) else "", out


# «12 meses», «30 días»: pueden ser también el nombre de un plan, así que se quedan como están y solo son cifras al hacer cuentas con ellas
_LAPSE = re.compile(r"(\d{1,4}(?:[.,]\d{1,2})?) ?(dias?|days?|jours?|tage?n?|giorn[oi]|semanas?|weeks?|mes(?:es)?|months?|mois|monate?n?|mes[ei]|anos?|years?|ans?|jahre?n?|ann[oi]|日|か月|ヶ月|个月|天|年)")


@functools.lru_cache(50_000)
def lapse(s):
    """(cifra, unidad) de «12 meses», o None."""
    m = _LAPSE.fullmatch(fold(s)) if isinstance(s, str) and s[:1].isdigit() else None
    return (float(m.group(1).replace(",", ".")), m.group(2)[:2]) if m else None


def _kind(vals):
    """Qué es una columna que no es solo de cifras: 'horas' (8:30), 'fechas', 'plazos' (12 meses, todos con la misma unidad), 'medidas' (12,5 kg, lo mismo),
    'algo' (textos con alguna cifra) o 'textos'. Para SQL, «8:30» más «7:45» son 15, y una fecha menos otra, 0."""
    texts = [v for v in vals if isinstance(v, str) and v.strip()]
    if not texts:
        return ""
    if any(":" in v for v in texts[:50]) and all(":" in v and clock(v) is not None or (measure(v) or "h")[1:] == ("h",) for v in texts):      # (y «7,5 h» entre ellas)
        return "horas"
    if all(re.match(r"\d{4}-\d\d-\d\d(?:[ T]\d|$)", v) for v in texts):
        return "fechas"
    if len({(lapse(v) or (0, v))[1] for v in texts}) == 1 and lapse(texts[0]):
        return "plazos"
    if measure(texts[0]) and sizes(vals)[0]:
        return "medidas"
    return "algo" if len(texts) < sum(v not in (None, "") for v in vals) else "textos"


_DAY = re.compile(r"\s*(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d\d)(?:[ T]+(\d{1,2}:\d\d(?::\d\d)?))?\s*")


_WHEN = re.compile(r"fecha|\bdat[aeu]|dia\b|day|tag\b|jour|giorno|venc|due|emis|日|時|时")


def _dates(rows, k, name="", notes=None):
    """Una columna de fechas escritas «31/12/2026», como 2026-12-31: así se ordenan y se comparan. Si el día va delante o detrás lo dice la columna
    entera; si no hay forma de saberlo, va delante, como en casi todo el mundo menos en Estados Unidos."""
    got = [(r, _DAY.fullmatch(r[k])) for r in rows if isinstance(r[k], str) and not re.match(r"\d{4}-\d\d-\d\d(?!\d)", r[k])]      # (las que ya están bien no cuentan)
    ds = [(r, m) for r, m in got if m]
    if not ds or len(ds) < 0.8 * len(got) or any(isinstance(r[k], (int, float)) for r in rows):
        return
    first, second = max(int(m.group(1)) for _, m in ds), max(int(m.group(3)) for _, m in ds)
    short = any(len(m.group(4)) == 2 for _, m in ds)            # «31/12/26» en una columna de fechas; «10-20-30» en una de códigos, no
    if short and not (_WHEN.search(fold(name)) or all(m.group(2) == "/" for _, m in ds)) or max(first, second) > 31:
        return
    if first > 12 and second > 12:                              # unas de una manera y otras de otra: mejor no adivinar
        return
    unsure = first <= 12 and second <= 12
    month_first = second > 12 or unsure and all(m.group(2) == "/" for _, m in ds) and american()
    if unsure and notes is not None and any(m.group(1) != m.group(3) for _, m in ds):
        d, mo = (ds[0][1].group(3), ds[0][1].group(1)) if month_first else (ds[0][1].group(1), ds[0][1].group(3))
        notes.append("en «%s» no se sabe si va delante el día o el mes: %s se ha leído como día %s del mes %s. Díselo al usuario." % (name, ds[0][1].group(0).strip(), int(d), int(mo)))
    for r, m in ds:
        d, mo = (m.group(3), m.group(1)) if month_first else (m.group(1), m.group(3))
        try:
            y = int(m.group(4))
            r[k] = datetime.date(y if y > 99 else y + (2000 if y < 70 else 1900), int(mo), int(d)).isoformat() + (" " + m.group(5).zfill(5) if m.group(5) else "")
        except ValueError:
            pass


def american():
    """¿Se escribe aquí el mes delante? Solo en inglés de Estados Unidos: un Windows en español puesto en ese país sigue escribiendo el día delante."""
    from . import i18n
    here = str(locale.getlocale()[0] or "").lower().replace("-", "_")
    return i18n.LANG == "en" and ("united states" in here or here.startswith("en_us"))


def group_sign():
    """Con qué se separan los miles aquí: 4.466.520 en Colombia o en España, 4,466,520 en México."""
    if i18n.LANG == "es":
        here = " %s " % re.sub(r"[\W_]+", " ", fold(locale.getlocale()[0] or ""))
        return "," if re.search(r" (?:mexico|guatemala|honduras|el salvador|nicaragua|panama|dominican republic|puerto rico|peru|united states|es (?:mx|gt|hn|sv|ni|pa|do|pr|pe|us)) ", here) else "."
    return {"en": ",", "ja": ",", "zh": ",", "fr": "\u00a0"}.get(i18n.LANG, ".")


_AMOUNT_COL = re.compile(r"\b(?:(?:sub)?tota(?:l(?:es|e|i)?|ux|is)|importes?|precios?|montos?|valor|saldos?|deudas?|ventas|ingresos?|gastos?|cost[eo]s?|ahorros?|iva|impuestos?|a pagar|a cobrar|(?:se )?debe(?:mos|n)?|"
                         r"amounts?|prices?|costs?|sales|revenue|balance|due|savings?|preco|custo|vendas|prix|montant|cout|ventes|preis|betrag|summe|umsatz|kosten|prezzo|importo|costo|vendite)\b|金額|合計|価格|売上|金额|合计|价格")


def amounts(sheets):
    """Los importes de unas hojas [(nombre, cabeceras, filas)], desde diez mil: los que en una carta se leen mal sin separar los miles."""
    return {abs(r[k]) for _, heads, rows in sheets for k, h in enumerate(heads) if _AMOUNT_COL.search(fold(str(h)).replace("_", " ")) and not _HOW_MANY.search(fold(str(h)).replace("_", " "))
            for r in rows if k < len(r) and isinstance(r[k], (int, float)) and not isinstance(r[k], bool) and 10000 <= abs(r[k]) < 1e15}


def undash(sql, names):
    """«FROM pendientes_hasta_2027_01-10»: la tabla es pendientes_hasta_2027_01_10, y con ese guion la consulta no valía."""
    return re.sub(r"(?i)(?<![\w'])((?:from|join)\s+)([^\W\d]\w*(?:-\w+)+)", lambda m: m.group(1) + (fold(m.group(2)).replace("-", "_") if fold(m.group(2)).replace("-", "_") in names else m.group(2)), sql)


def marks_used(rows):
    """El signo con el que separan los miles los documentos revisados ([(nombre, {"data": …})]), o None si no está claro: solo cuentan las cifras que ya se
    sabe cuánto son (en la cita, «2.500 tornillos»; en el dato, 2500). Una ferretería de Colombia con el Windows en inglés escribe «2.233.260»."""
    seen = set()
    for _, x in rows:
        s = json.dumps(x.get("data") or {}, ensure_ascii=False)
        seen |= {m.group(1) for m in re.finditer(r"(?<![\d.,])\d{1,3}([.,])\d{3}(?:\1\d{3})*(?![\d.,]*\d)", s)
                 if re.search(r"(?<![\d.,])%s(?:\.0)?(?![\d.,]*\d)" % re.sub(r"\D", "", m.group(0)), s)}
    return seen.pop() if len(seen) == 1 else None


def written(text, known, like=None):
    """Un texto para personas, con los miles separados en los importes que ya se conocen: «su total es de 4466520» se lee mal. Lo demás no se toca: el número de
    una factura, un teléfono, un enlace, el nombre de un archivo o lo que va como código."""
    if not known:
        return text
    m = re.search(r"(?<![\d.,])\d{1,3}([.,])\d{3}\1\d{3}(?![\d.,]*\d)", text)        # si ya ha separado alguno, igual que él
    sign = m.group(1) if m else like or group_sign()
    point = "." if sign == "," else ","

    def one(m):
        if m.group("n") is None:
            return m.group(0)
        n, cents = m.group("n"), m.group("c") or ""
        if not any(abs(float(n + "." + (cents or "0")) - v) < 0.005 for v in known):
            return m.group(0)
        return "{:,}".format(int(n)).replace(",", sign) + (point + cents if cents else "")
    skip = r"```.*?```|`[^`\n]*`|\]\([^)\n]*\)|https?://\S+"
    return re.sub(r"(?s)%s|(?<![\w.,:/\\#=&?%%+-])(?<!n\.º )(?<!n° )(?P<n>\d{5,15})(?:[.,](?P<c>\d{1,2}))?(?![\w/\\:%%]|[.,-]\w)" % skip, one, text)


# las monedas, por su nombre: con «dos o tres mayúsculas» valía, y la factura «AN-1042» se leía como −1042 y no casaba con su pago
_CODES = "USD|EUR|COP|MXN|ARS|CLP|PEN|BRL|GBP|CHF|JPY|CNY|CAD|AUD|NZD|UYU|PYG|BOB|VES|CRC|GTQ|HNL|NIO|PAB|DOP|CUP|SEK|NOK|DKK|PLN|CZK|HUF|RON|TRY|INR|KRW|HKD|SGD|ILS|ZAR|MAD|AED|SAR"
_SIGN = r"(?:(?:US|MX|AR|CO|CL|CA|AU|NZ|HK|R|A|C|S)?[$€£¥₡₲₩₹]|S/\.?|(?:%s)(?![A-Za-z-])\$?)" % _CODES
_AMOUNT = re.compile(r"(?P<neg>[-−–(]\s*)?(?P<cur>%s\s*)?(?P<neg2>[-−–]\s*)?(?P<n>\d[\d.,'’ \u00a0\u202f]*)(?P<tail>\s*(?:%%|[$€£¥₡₲₩₹円元]|%s))?(?P<close>\s*\)|\s*[-−])?" % (_SIGN, _CODES))


def _figure(t):
    """(cifra tal como está escrita, signo, ¿porcentaje?, ¿con moneda?) de «-$ 10.000», «(1.234,50)», «15,5 %» o «1 250 €». None si no es una cifra."""
    m = _AMOUNT.fullmatch(t.strip())
    if not m:
        return None
    n = re.sub(r"[ \u00a0\u202f'’]+$", "", m.group("n"))
    close, tail = (m.group("close") or "").strip(), (m.group("tail") or "").strip()
    if ((m.group("neg") or "").strip() == "(") != (close == ")") or re.search(r"[ \u00a0\u202f'’]", n) and not re.fullmatch(r"\d{1,3}(?:[ \u00a0\u202f'’]\d{3})+(?:[.,]\d+)?", n):
        return None
    n = re.sub(r"[ \u00a0\u202f'’]", "", n)
    if not re.fullmatch(r"\d+(?:[.,]\d+)*", n):
        return None
    neg = bool(m.group("neg") or m.group("neg2") or close in ("-", "−"))
    coin = bool(m.group("cur") or tail and tail != "%" or close == ")")
    if not coin and tail != "%" and (len(re.sub(r"\D", "", n)) > 15 or re.fullmatch(r"0\d+", n)):        # un código o un número de cuenta, no una cantidad
        return None
    return n, -1 if neg else 1, tail == "%", coin


def _mark(ns, sep="", coin=False):
    """Qué separa los decimales en unas cifras escritas: («,» o «.», ¿seguro?). Lo dicen entre todas: «45.000» sola puede ser 45 o cuarenta y cinco mil."""
    comma = dot = maybe = 0
    for n in ns:
        a, b = n.rfind(","), n.rfind(".")
        if a >= 0 and b >= 0:
            comma, dot = comma + (a > b), dot + (b > a)
        elif a >= 0 or b >= 0:
            c, i = (",", a) if a >= 0 else (".", b)
            if n.count(c) > 1:                                  # 1.250.500: separa miles, así que los decimales van con la otra
                comma, dot = comma + (c == "."), dot + (c == ",")
            elif len(n) - i - 1 != 3 or n[:i] == "0" or i > 3:
                comma, dot = comma + (c == ","), dot + (c == ".")
            else:
                maybe |= 1 if c == "." else 2
    if comma or dot:
        return ("," if comma >= dot else "."), not (comma and dot)
    if not maybe or maybe == 3:
        return ".", not maybe
    from . import i18n
    if maybe == 1:                                              # solo «45.000»: miles si es dinero, si el CSV va con «;» o donde se escribe así
        return ("," if coin or sep == ";" or i18n.LANG not in ("en", "ja", "zh") else "."), coin or sep == ";"
    return (("." if coin or i18n.LANG in ("en", "ja", "zh") else ",") if sep != ";" else ","), coin or sep == ";"


def _value(got, mark):
    n, sign, pct, _ = got
    a, _, b = n.partition(mark)
    other = "." if mark == "," else ","
    if mark in b or other in b or other in a and not re.fullmatch(r"\d{1,3}(?:\%s\d{3})+" % other, a):      # «1.2.3», una IP: no es una cantidad
        return None
    v = sign * float(a.replace(other, "") + ("." + b if b else "")) / (100 if pct else 1)
    return int(v) if not pct and v.is_integer() and abs(v) < 1e15 else round(v, 12)


def _amount(t):
    """El número de un importe escrito como texto («$ 45.000», «1.234,50 €», «USD 12»), o None si no lo es (un código, un teléfono)."""
    got = _figure(t)
    return _value(got, _mark([got[0]], coin=got[3])[0]) if got and (got[3] or got[2] or re.search(r"[.,]", got[0])) else None


_PHONE = re.compile(r"\b(?:tel|telefon|telephon|phone|movil|celular|cel\b|mobil|fax|whatsapp|handy|cellulare)|電話|携帯|手机|电话")


_CODE_NAME = re.compile(r"\b(?:partida|codigo|cod|item|capitulo|apartado|epigrafe|seccion|clausula|subpartida|ref|referencia|version|code|section|chapter|clause|version|artikel|kapitel|position|pos|posizione|voce|capitolo|"
                        r"chapitre|poste|rubrique|secao)\b|項番|編号|编号|序号")
_NO_CODE = re.compile(r"import|total|valor|monto|cost|saldo|\biva\b|nota|hora|cambio|tasa|amount|value|valeur|betrag|wert|balance|rate|grade|score|medida|peso|largo|ancho|alto|diametr|%|\b(?:mm|cm|km|m)[23²³]?\b")


def _dotted(texts, numbers, name):
    """¿Es una numeración por niveles («1.1», «1.2», «1.10») y no una cifra con decimales?"""
    if not all(re.fullmatch(r"\d{1,3}(?:\.\d{1,3})*\.?", t) for t in texts) or not any("." in t for t in texts):
        return False
    n = fold(name)
    if _NO_CODE.search(n) or _PER_UNIT.search(n) or _HOW_MANY.search(n):      # «Precio de referencia», «Valor item»: 12.50 es una cifra
        return False
    if all(_CODE_NAME.fullmatch(w) or w in ("numero", "num", "n", "nº", "no", "nr", "id") for w in re.findall(r"[^\W_]+", n)) and _CODE_NAME.search(n):
        return "version" in n or not any(re.fullmatch(r"\d+\.0", t) for t in texts)      # (una sección de 10.0 mm: las numeraciones empiezan por el 1)
    level, tens = [t for t in texts if re.fullmatch(r"\d+\.\d+", t)], {}
    for t in dict.fromkeys(level):
        tens.setdefault(float(t), set()).add(t)
    return len(set(texts)) == len(texts) and (any(len(x) > 1 for x in tens.values()) or any(t.endswith("0") and float(t) in numbers for t in level)) or bool(
        _CODE_NAME.search(n)) and (any(len(x) > 1 for x in tens.values()) or any(t.strip(".").count(".") > 1 for t in texts))


def _numbers(rows, k, name, sep="", notes=None):
    """Una columna escrita con cifras de texto, en números. Se decide con la columna entera: una celda sola no dice si «45.000» lleva miles o decimales."""
    texts = [r[k] for r in rows if isinstance(r[k], str)]
    if not texts:
        return
    spaced = {len(re.sub(r"\D", "", t)) for t in texts} if all(re.fullmatch(r"\d{2,3}(?: \d{2,3}){2,}", t) for t in texts) else ()
    # con un 007 o un número de cuenta, son códigos todos; y «612 345 678» en todas las filas son teléfonos
    codes = _PHONE.search(fold(name)) or any(re.fullmatch(r"0\d+|\d{16,}", t) for t in texts) or len(spaced) == 1 and min(spaced) >= 9
    if not codes and _dotted(texts, [r[k] for r in rows if isinstance(r[k], (int, float))], name):      # las partidas 1.1 y 1.10 no son la misma
        for r in rows:
            r[k] = str(r[k]) if isinstance(r[k], (int, float)) else r[k]
        return
    got = {} if codes else {t: g for t in dict.fromkeys(texts) for g in [_figure(t)] if g}
    good = sum(t in got for t in texts)
    have = sum(isinstance(r[k], (int, float)) for r in rows)
    plain = lambda g: not g[3] and not g[2]
    if not got or good + have < 0.5 * (len(texts) + have):      # una columna de textos con algún número suelto (tallas: S, M, 38): el número, número
        for r in rows if not codes else ():
            if isinstance(r[k], str) and r[k] in got and plain(got[r[k]]) and re.fullmatch(r"\d+", got[r[k]][0]):
                r[k] = _value(got[r[k]], ".")
        return
    coin = any(g[3] for g in got.values())
    mark, sure = _mark([g[0] for g in got.values()], sep, coin)
    if not sure and notes is not None:
        t = next((t for t, g in got.items() if re.search(r"[.,]\d{3}$", g[0])), next(iter(got)))
        notes.append("en «%s» no está claro si el punto y la coma separan miles o decimales: «%s» se ha leído como %s. Díselo al usuario." % (name, t, _value(got[t], mark)))
    left = {}
    for r in rows:
        if isinstance(r[k], str):
            v = _value(got[r[k]], mark) if r[k] in got else None
            if v is None:
                left[r[k]] = left.get(r[k], 0) + 1
            else:
                r[k] = v
    count = sizes([r[k] for r in rows])[1]                      # («12 uds» sí entra)
    left = {t: n for t, n in left.items() if t not in count}
    if left and notes is not None:
        notes.append("en «%s» hay %d celdas que no son cifras y no entran en las sumas: %s." % (name, sum(left.values()), ", ".join("«%s»" % t[:30] for t in list(left)[:6])))


# ---------------------------------------------------------------- la base
def _day(x):
    try:
        return datetime.date.fromisoformat(str(x)[:10])
    except ValueError:
        return None


def _later(a, n):
    """Un día, más unos cuantos o más un plazo escrito («30 días», «2 meses»)."""
    d, got = _day(a), lapse(n) if isinstance(n, str) else (n, "di")
    if d is None or not got or got[0] is None:
        return None
    n, unit = got
    if unit in ("me", "mo", "an", "ye", "ja", "か月", "ヶ月", "个月", "年"):
        at = d.year * 12 + d.month - 1 + int(n * (1 if unit in ("me", "mo", "か月", "ヶ月", "个月") else 12))
        last = (datetime.date(at // 12 + at % 12 // 11, (at % 12 + 1) % 12 + 1, 1) - datetime.timedelta(days=1)).day
        d = datetime.date(at // 12, at % 12 + 1, min(d.day, last))
    else:
        d += datetime.timedelta(days=n * (7 if unit in ("se", "we") else 1))
    return d.isoformat() + str(a)[10:]


class _Distinct:
    """GROUP_CONCAT(DISTINCT x, ', '), que SQLite no admite con separador."""
    def __init__(self):
        self.got, self.sep = {}, ","

    def step(self, x, sep=","):
        self.sep = sep
        if x is not None:
            self.got.setdefault(fold(x), str(x))

    def finalize(self):
        return str(self.sep).join(self.got.values()) if self.got else None


# una columna que dice si algo ya no vale: «cancelado o corregido», «repetido», «annulé», «storniert»…
# «cuántos hay» y «lo que vale o lleva uno», en los nombres de las columnas
_UNITS_NAME = re.compile(r"(?:total (?:de )?)?(?:unidades|units|piezas|pieces|unites|stuck|pezzi|unita|pecas|cantidad|quantity|qty|quantidade|quantite|menge|quantita)"
                         r"(?: (?:total(?:es)?|a (?:hacer|producir|preparar|fabricar|fazer|produzir)|to (?:make|produce)|vendid[oa]s?|pedid[oa]s?|sold|ordered))?|数量|個数")
_HOW_MANY = re.compile(r"\b(?:cantidad(?:es)?|unidades|cuant[oa]s|piezas|quantity|qty|units|pieces|quantidades?|unidades|pecas|quantites?|menge|anzahl|stuck|quantita|pezzi)\b|数量|個数")
_PER_UNIT = re.compile(r"\b(?:precios?|tarifas?|peso|prices?|rates?|weight|precos?|prix|poids|preise?|gewicht|prezz[oi]|unitari[oa]s?|unit)\b|\b(?:por|per|par|pro) (?:unidad|unit|unidade|unite|stuck|unita|pieza|piece)\b|単価|单价|価格|价格")
_WHOLE_SUM = re.compile(r"\b(?:total(?:es|e|i)?|mensual(?:es|idad)?|mes|anual(?:es|idad)?|ano|semanal|semana|diari[oa]|dia|month(?:ly)?|year(?:ly)?|annual|week(?:ly)?|daily|day|mensal|mois|mensuel\w*|annuel\w*|monat\w*|jahr\w*|jahrlich\w*|mensile|mese|annuale|anno)\b|合計|合计|总价|月|年")
_MEASURE = re.compile(r"unidad(?:es)?(?: de medida)?|medida|units?|measure|unit of measure|unidade|unite|einheit|unita(?: di misura)?|単位|单位")
_RECIPE = re.compile(r"receta|recipe|ingredient|formula|escandallo|rezept|zutat|ricett|recette|receita|composic|レシピ|配方|食谱")
_STOCK = re.compile(r"inventari|existenci|stock|almacen|bodega|deposito|warehouse|lager|magazz|estoque|在庫|库存")
_TIMES = re.compile(r"(?:q[1-4]|[1-4]\W?t(?:rim\w*)?|t(?:rim\w*)?\W?[1-4]|(?:sem\w*|weeks?|woche|dia|day|tag|jour|giorno|settimana)\W?\d+|(?:19|20)\d\d|\d{1,2}\s?月)(?![^\W_])")
_VOID = re.compile(r"(?<![^\W_])(?:cancel|anul|annul|storn|disdet|corrig|corrij|correc[tc]i|corrected|corregg|korrig|rectific|modific|geandert|repet|repit|ripet|duplic|doublon|en double|doppelt|dupli|void|invalid)|取消|キャンセル|修正|訂正|更正|重复|重複")

_STATE = re.compile(r"\b(?:estado|situaci|status|state|tipo|type|clase|kind|motivo|observ|nota|coment|mensaje|asunto|stato|etat|statut|zustand|situac|estatus)|状態|状态")
_DIALECTS = [(re.compile(a, re.I | re.S), b) for a, b in (
    (r"\bilike\b", "LIKE"), (r"\bisnull\s*\(", "nulo_o("), (r"\bleft\s*\(", "izquierda("), (r"\bright\s*\(", "derecha("), (r"([^\W\d][\w.]*)\s*::\s*(?:big|small)?int(?:eger|\d)?\b", r"CAST(\1 AS INTEGER)"), (r"::\s*\w+(?:\s*\([\d,\s]*\))?", ""), (r"\bdate\s+(?=\x01)", ""), (r"\s+separator\s+(?=\x01)", ", "),
    (r"\b(?:group_concat|string_agg)\s*\(\s*distinct\b", "distintos("), (r"\bextract\s*\(\s*(year|month|day)\s+from\s+", r"\1("),
    (r"\bfetch\s+(?:first|next)\s+(\d+)\s+rows?\s+only\b", r"LIMIT \1"), (r"^(\s*select)\s+top\s*\(?\s*(\d+)\s*\)?\s(.*)$", r"\1 \3 LIMIT \2"),
    (r"^((?:(?!\blimit\b).)*)\boffset\s+(\d+)(?:\s+rows?)?(\s*;?\s*)$", r"\1LIMIT -1 OFFSET \2\3"))]


def _back(s, i, tight=True):
    """Dónde empieza lo que hay a la izquierda de un operador en s[:i]: «nombre || ' ' || apellido», «LOWER(TRIM(x))», «CASE … END», «(a, b)». None si no hay."""
    start = None
    while True:
        while i and s[i - 1].isspace():
            i -= 1
        if not i:
            return start
        if s[i - 1] == ")":
            deep, j = 0, i
            while j:
                j -= 1
                deep += (s[j] == ")") - (s[j] == "(")
                if not deep:
                    break
            if deep:
                return start
            m = re.search(r"([^\W\d]\w*)\s*$", s[:j])
            i = m.start(1) if m and m.group(1).lower() not in _NOT_FN else j
        elif s[i - 1] in "\x02\x04":
            i = max(s.rfind("\x01", 0, i), s.rfind("\x03", 0, i))
        else:
            m = re.search(r"[\w.]+$", s[:i])
            if not m or m.group(0).lower() in _NOT_FN and m.group(0).lower() != "end":
                return start
            i = m.start()
            if m.group(0).lower() == "end":                     # CASE … END, que puede llevar otro dentro
                deep = 1
                for x in reversed(list(re.finditer(r"\b(case|end)\b", s[:i], re.I))):
                    deep += 1 if x.group(1).lower() == "end" else -1
                    if not deep:
                        i = x.start()
                        break
                else:
                    return start
        while re.search(r"[\w\x04]\s*\.\s*$", s[:i]):          # tabla.columna
            i = re.search(r"(?:\w+|\x03\d+\x04)\s*\.\s*$", s[:i]).start()
        start = i
        m = re.search(r"(?:\|\||[-+*/%])\s*$" if not tight else r"[*/%]\s*$", s[:i])
        if not m:
            return start
        i = m.start()


_NOT_FN = set("select from where and or not then else when like in is by on between distinct having union all join as with limit offset using over partition values end null except intersect exists".split())
_ONE = r"(?:[^\W\d][\w.]*(?:\s*\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))?|\x01\d+\x02|\x03\d+\x04|\d[\d.]*|\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))"


def _rewrite(s, empty):
    """Las celdas en blanco y las divisiones (ver Base._ready). Los textos van tapados con \\x01n\\x02; empty(trozo): ¿hay un '' ahí?"""
    # NOT delante: «NOT (estado = 'Cancelado')», «NOT estado IN (…)»
    s = re.sub(r"\bnot\s+(%s)\s+(in|like)\b" % _ONE, lambda m: m.group(0) if re.match(r"(?i)exists\b", m.group(1)) else "%s NOT %s" % (m.group(1), m.group(2)), s, flags=re.I)
    s = re.sub("\\bnot\\s+([^\\W\\d][\\w.]*)\\s*=\\s*(\x01\\d+\x02)", r"\1 <> \2", s, flags=re.I)
    at = 0
    while True:                                                 # NOT ( … ) entero
        m = re.compile(r"\bnot\s*(?=\()", re.I).search(s, at)
        if not m:
            break
        end = _close(s, m.end())
        s = "%sNOT COALESCE(%s, 0)%s" % (s[:m.start()], s[m.end():end], s[end:])
        at = m.start() + 13
    # distinto de un texto: lo que está en blanco también es distinto. Con '' no: ahí se piden los que tienen algo
    s = re.sub("(?:!=|<>)(?=\\s*(\x01\\d+\x02))", lambda m: m.group(0) if empty(m.group(1)) else " IS NOT ", s)
    s = re.sub("(\x01\\d+\x02\\s*)(?:!=|<>)", lambda m: m.group(0) if empty(m.group(1)) else m.group(1) + " IS NOT ", s)
    for pat in ("(?<![<>!=])==?\\s*(\x01\\d+\x02)", r"\bnot\s+like\b", r"\bnot\s+in\s*(?=\()"):
        at = len(s)
        while True:                                             # de derecha a izquierda: lo que se añade no mueve lo que falta por mirar
            ms = [m for m in re.finditer(pat, s[:at], re.I)]
            if not ms:
                break
            m = ms[-1]
            at, a = m.start(), _back(s, m.start(), tight=False)
            if a is None or pat[1] == "?" and not empty(m.group(1)):
                continue
            left = s[a:m.start()].strip()
            if pat[1] == "?":
                s = "%s(%s IS NULL OR %s)%s" % (s[:a], left, s[a:m.end()], s[m.end():])
                continue
            if "like" in pat:
                e = re.compile(r"\s*%s(?:\s*(?:\|\||[-+*/%%])\s*%s)*(?:\s+escape\s+\x01\d+\x02)?" % (_ONE, _ONE), re.I).match(s, m.end())
                end = e.end() if e else None
            else:
                end = _close(s, m.end())
            if end:
                s = "%sCOALESCE(%s, %s)%s" % (s[:a], s[a:end], "%s IS NOT NULL" % left if empty(s[m.end():end]) and "like" not in pat else "1", s[end:])
    at = len(s)
    while True:                                                 # 38500 / 1000 son 38,5. Si parten un año o un mes, sí quieren el entero
        at = s.rfind("/", 0, at)
        if at < 0:
            return s
        a = _back(s, at)
        if a is None or not re.search(r"(?i)\bas\s+int|strftime|\b(?:month|year|day)\s*\(|\b(?:anio|ano|year|mes|month)\b", s[a:at]):
            s = s[:at] + "*1.0/" + s[at + 1:]


def _close(s, i, deep=0):
    """Dónde acaba el paréntesis que se abre en s[i], o el que ya estaba abierto si deep es 1 (o al final, si no se cierra)."""
    for j in range(i, len(s)):
        deep += (s[j] == "(") - (s[j] == ")")
        if not deep:
            return j + 1
    return len(s)


def _narrows(sql, ours):
    """¿Pone a propósito un filtro que la otra no tiene («WHERE cliente = 'Ana'», «archivo NOT IN ('1.txt')»)? Entonces es normal que salgan otras filas."""
    fixed = lambda q: set(re.findall(r"'(?:[^']|'')+'", q)) | set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?", re.sub(r"'(?:[^']|'')*'", "", q))) - {"0", "1"}
    rules = lambda q: len(re.findall(r"(?i)\b(?:where|having|limit)\b", re.sub(r"'(?:[^']|'')*'", "", q)))
    return bool(fixed(sql) - fixed(ours)) and rules(sql) > 0 or rules(sql) > rules(ours)


def _inside(s, at):
    """En qué SELECT cae s[at]: (dónde se abre su paréntesis, o -1 si es el de fuera; cuál de los que une UNION)."""
    s, opens = re.sub(r"'(?:[^']|'')*'", lambda m: "_" * len(m.group(0)), s), []
    for i in range(min(at, len(s))):
        if s[i] == "(":
            opens.append(i)
        elif s[i] == ")" and opens:
            opens.pop()
    i = next((i for i in reversed(opens) if re.match(r"(?i)\(\s*(?:select|with)\b", s[i:])), -1)
    deep, part = 0, 0
    for m in re.finditer(r"(?i)[()]|\b(?:union|intersect|except)\b", s[i + 1:at]):
        deep += (m.group(0) == "(") - (m.group(0) == ")")
        part += not deep and m.group(0) not in "()"
    return i, part


_REF = r'(?:"?[^\W\d]\w*"?\s*\.\s*)?"?[^\W\d]\w*"?'
_FACTOR = r"(?:%s|\d+(?:\.\d+)?)" % _REF
_ATOM = r"(?:%s|\(\s*%s(?:\s*[*/]\s*%s)*\s*\))" % (_FACTOR, _FACTOR, _FACTOR)
_TERM = r"%s(?:\s*[*/]\s*%s)*" % (_ATOM, _ATOM)                # lo que gasta un renglón: «rf.valor * p.unidades / 1000»
_HAVE = r"(?:(?:coalesce|ifnull)\s*\(\s*%s\s*,\s*0\s*\)|%s)" % (_REF, _REF)
_ADDS = re.compile(r"(?i)\b(?:sum|count|avg|total|group_concat|min|max)\s*\(")


class _Parts:
    """Las partes de un SELECT, sin mover nada de sitio: s, con los textos tapados; top, con lo de dentro de los paréntesis tapado también."""

    def __init__(self, sql):
        self.sql = sql = re.sub(r"[;\s]+\Z", "", sql)
        self.s = s = re.sub(r"'(?:[^']|'')*'", lambda m: "\x01" * len(m.group(0)), sql)
        top, deep = "", 0
        for c in s:
            deep -= c == ")"
            top += c if not deep else "\x02"
            deep += c == "("
        self.top = top
        sel = re.match(r"(?i)\s*select\b(?:\s+distinct\b)?", top)
        keys = list(re.finditer(r"(?i)\b(from|where|group\s+by|having|window|order\s+by|limit)\b", top))
        names = [m.group(1).lower().split()[0] for m in keys]
        self.ok = bool(sel) and names[:1] == ["from"] and len(set(names)) == len(names) and not re.search(r"(?i)\b(?:union|intersect|except)\b|;", top)
        if not self.ok:
            return
        self.seg = {n: (m.end(), k.start() if k else len(sql)) for n, m, k in zip(names, keys, keys[1:] + [None])}
        self.at = {n: m.start() for n, m in zip(names, keys)}
        self.seg["select"], self.distinct = (sel.end(), keys[0].start()), "distinct" in sel.group(0).lower()
        cuts = [sel.end()] + [m.end() for m in re.finditer(",", top[:keys[0].start()]) if m.start() > sel.end()] + [keys[0].start() + 1]
        self.items = []                                         # [(cuenta, el nombre que le da)]
        for a, b in zip(cuts, cuts[1:]):
            x = sql[a:b - 1].strip()
            m = re.fullmatch(r'(?is)(.+?)\s+as\s+"?(\w+)"?', x) or re.fullmatch(r'(?is)(.*[\w)"])\s+"?(?!(?:end|null)\b)([^\W\d]\w*)"?', x)
            self.items.append((m.group(1).strip(), fold(m.group(2))) if m else (x, ""))
        self.named = {n: x for x, n in self.items if n}

    def by(self):
        """Por qué agrupa, con lo que hay detrás de cada nombre o número: «GROUP BY mes», «GROUP BY 1»."""
        out = []
        for g in self._list("group"):
            out.append(self.items[int(g) - 1][0] if g.isdigit() and 0 < int(g) <= len(self.items) else self.named.get(fold(g).strip('"'), g))
        return out

    def _list(self, name):
        if name not in self.seg:
            return []
        a, b = self.seg[name]
        cuts = [a] + [a + m.end() for m in re.finditer(",", self.top[a:b])] + [b + 1]
        return [self.sql[x:y - 1].strip() for x, y in zip(cuts, cuts[1:])]

    def text(self, name):
        return self.sql[slice(*self.seg[name])] if name in self.seg else ""

    def ands(self, name):
        """Las condiciones de WHERE o de HAVING, una por una: [(principio, fin)]. Con un OR suelto, es todo una sola."""
        if name not in self.seg:
            return []
        a, b = self.seg[name]
        if re.search(r"(?i)\b(?:or|case)\b", self.top[a:b]):
            return [(a, b)]
        out, start = [], a
        for m in re.finditer(r"(?i)\band\b", self.top[a:b]):
            if len(re.findall(r"(?i)\bbetween\b", self.top[start:a + m.start()])) == 0 or re.search(r"(?i)\bbetween\b.*\band\b", self.top[start:a + m.start()], re.S):
                out.append((start, a + m.start()))
                start = a + m.end()
        return out + [(start, b)]

    def bare(self, i):
        """¿Está fuera de una suma, un recuento… y de otra consulta metida dentro?"""
        if not hasattr(self, "_in"):
            self._in = [(m.start(), _close(self.s, m.end() - 1)) for m in _ADDS.finditer(self.s)]
            self._in = [(a, b) for a, b in self._in if not (re.match(r"(?i)m(?:in|ax)", self.s[a:]) and _commas(self.s[self.s.index("(", a) + 1:b - 1]))]       # MAX(0, x) no agrupa nada
            self._in += [(m.start(), _close(self.s, m.start())) for m in re.finditer(r"(?i)\(\s*select\b", self.s)]
        return not any(a <= i < b for a, b in self._in)

    def versus(self, a, b):
        """«x > y», también «(y IS NULL OR x > y)»: (x, qué signo, y, ¿admite que y falte?), o None."""
        while self.top[a:b].strip()[:1] == "(" or self.s[a:b].strip()[:1] == "(":
            i = a + len(self.s[a:b]) - len(self.s[a:b].lstrip())
            if _close(self.s, i) < a + len(self.s[a:b].rstrip()):
                break
            a, b = i + 1, _close(self.s, i) - 1
        ors, deep, start = [], 0, a
        for k in range(a, b):
            deep += (self.s[k] == "(") - (self.s[k] == ")")
            if not deep and re.match(r"(?i)or\b", self.s[k:b]) and not re.match(r"\w", self.s[k - 1:k]):
                ors.append((start, k))
                start = k + 2
        ors.append((start, b))
        rest = [x for x in ors if not re.fullmatch(r"(?is)\s*\(?\s*%s\s+is\s+null\s*\)?\s*" % _REF, self.s[slice(*x)])]
        m = re.fullmatch(r"([^<>=!]+)(>=?|<=?)([^<>=!]+)", self.s[slice(*rest[0])]) if len(rest) == 1 else None
        if not m or re.search(r"(?i)\b(?:and|not|case|between|select)\b", m.group(0)):
            return None
        i = rest[0][0]
        return self.sql[i + m.start(1):i + m.end(1)].strip(), m.group(2), self.sql[i + m.start(3):i + m.end(3)].strip(), len(ors) > 1


def _flat(s):
    """Lo mismo, con lo de dentro de los paréntesis tapado."""
    out, deep = "", 0
    for c in s:
        deep -= c == ")"
        out += c if deep <= 0 else "\x02"
        deep += c == "("
    return out


def _commas(s):
    """¿Tiene alguna coma que no esté dentro de otro paréntesis?"""
    deep = 0
    for c in s:
        deep += (c == "(") - (c == ")")
        if c == "," and not deep:
            return True
    return False


_PEOPLE = re.compile(r"\b(?:client|customer|kund|person|emplead|employee|mitarbeiter|dipendent|funcionari|vendedor|seller|proveedor|supplier|fornecedor|fornitor|fourniss|lieferant|pacient|patient|alumn|student|contact|responsab|"
                     r"apellid|surname|last name|sobrenome|cognome|nachname|usuari|user|socio|member|titular|autor)\w*|顧客|得意先|取引先|氏名|担当|客户|姓名|供应商|员工")


def _as_written(h):
    """La cabecera de una columna sin nombre es su cuenta: tal como la escribió el modelo, sin lo que Jayth le ha puesto dentro."""
    h = h.replace(" COLLATE igual", "")
    for _ in range(3):
        h = re.sub(r"\b(?:solo_cifras|en_horas|del_plazo|solo_dia)\(((?:[^()]|\([^()]*\))*)\)", r"\1", h)
    h = re.sub(r"\bdias_entre\(((?:[^(),]|\([^()]*\))*), ((?:[^(),]|\([^()]*\))*)\)", r"\1 - \2", h)
    return re.sub(r"\bmas_dias\(((?:[^(),]|\([^()]*\))*), (-?)([\w.]+)\)", lambda m: "%s %s %s" % (m.group(1), m.group(2) or "+", m.group(3)), h)


def _outside(rx, new, sql):
    """re.sub, pero lo que va entre comillas simples no se toca: '%precio especial%' es lo que busca, no el nombre de una columna."""
    texts, i = [], 0
    s = re.sub(r"'(?:[^']|'')*'", lambda m: texts.append(m.group(0)) or "'\x05'", sql)
    return re.sub(r"'\x05'", lambda m: texts.pop(0), re.sub(rx, new, s))


def _carried(s, start, at):
    """¿Lo que hay en `at` llega como valor a la suma que empieza en `start`? En SUM(CASE WHEN strftime('%m', fecha) = '01' THEN importe END) o en
    AVG(datediff(entrega, fecha)), la fecha entra en otra función o en una condición: no es lo que se suma."""
    k, depth = at - 1, 0
    while k > start:
        if s[k] == ")":
            depth += 1
        elif s[k] == "(" and depth:
            depth -= 1
        elif s[k] == "(":
            name = re.search(r"(\w*)\s*$", s[:k]).group(1).lower()
            if name not in ("", "sum", "avg", "total", "coalesce", "ifnull", "nvl", "abs", "round", "max", "min", "then", "else"):
                return False
            end, d = k, 0
            while end < len(s):
                d += {"(": 1, ")": -1}.get(s[end], 0)
                if not d:
                    break
                end += 1
            if name != "sum" and re.match(r"(?i)\s*(?:[=<>!]|(?:not|like|in|is|between|then|and|or|glob)\b)", s[end + 1:]):
                return False
        k -= 1
    return True


class Base:
    """Las tablas, en memoria. `tables`: {nombre: {cols, heads, rows, from, long}}."""

    def __init__(self, stop=None, seconds=60):
        self.stop, self.seconds, self.limit = stop, seconds, 0
        self.tables, self.titles, self.notes, self.why, self.failed, self.wrong, self.fixes, self.extra = {}, {}, [], "", [], set(), [], {}
        self.due, self.flags, self.stale, self.why_wrong, self.today = set(), set(), {}, {}, datetime.date.today()
        self.db = db = sqlite3.connect(":memory:", check_same_thread=False)     # (quien la cierra puede ser otro hilo)
        db.create_collation("igual", lambda a, b: (_order(a) > _order(b)) - (_order(a) < _order(b)))
        fn = lambda name, n, f: db.create_function(name, n, f, deterministic=True)
        def like(p, s, e=None):
            if p is None or s is None:
                return None
            bits = re.findall(r"%s(.)|(.)" % re.escape(e), fold(p), re.S) if e else [("", c) for c in fold(p)]      # «10\\%» con ESCAPE: el signo, tal cual
            return bool(re.fullmatch("".join(re.escape(x) if x else ".*" if c == "%" else "." if c == "_" else re.escape(c) for x, c in bits), fold(s), re.S))
        fn("like", 2, like)
        fn("like", 3, like)
        fn("ceil", 1, lambda x: None if x is None else math.ceil(round(x, 9)))
        fn("ceiling", 1, lambda x: None if x is None else math.ceil(round(x, 9)))
        fn("floor", 1, lambda x: None if x is None else math.floor(round(x, 9)))
        fn("concat", -1, lambda *a: "".join("" if x is None else str(x) for x in a))
        fn("greatest", -1, lambda *a: max((x for x in a if x is not None), default=None))
        fn("least", -1, lambda *a: min((x for x in a if x is not None), default=None))
        for name, i in (("year", 0), ("month", 1), ("day", 2)):
            fn(name, 1, lambda x, i=i: int(str(x)[:10].split("-")[i]) if x is not None and re.match(r"\d{4}-\d\d-\d\d", str(x)) else None)
        fn("nvl", 2, lambda x, y: y if x is None else x)            # lo que se escribe en otras bases de datos: rechazarlo cuesta otra vuelta entera del modelo
        # («left(» y «right(» no valen como funciones en los SQLite de antes de 2023, el de muchos Linux: se cambian de nombre)
        fn("izquierda", 2, lambda x, n: None if x is None else str(x)[:int(n)])
        fn("derecha", 2, lambda x, n: None if x is None else str(x)[-int(n):] if n else "")
        fn("datediff", 2, lambda a, b: None if _day(a) is None or _day(b) is None else (_day(a) - _day(b)).days)
        fn("nulo_o", -1, lambda x, *y: (x if x is not None else y[0]) if y else x is None)
        fn("date_format", 2, lambda x, f: self._stamp(x, re.split(r"(%.)", f), {"%Y": "%Y", "%y": "%y", "%m": "%m", "%d": "%d", "%c": "%m", "%e": "%d"}))
        fn("to_char", 2, lambda x, f: self._stamp(x, re.split(r"(YYYY|YY|MM|DD|Mon(?:th)?|Day|Dy|HH24|HH|MI|SS|Q|WW)", f, flags=re.I), {"YYYY": "%Y", "YY": "%y", "MM": "%m", "DD": "%d"}))
        fn("lower", 1, lambda x: None if x is None else str(x).lower())      # (los de SQLite no conocen la Á ni la Ñ)
        fn("upper", 1, lambda x: None if x is None else str(x).upper())
        number = lambda x: x if isinstance(x, (int, float)) else None
        self.sizes = {}
        fn("solo_cifras", 1, lambda x: self.sizes.get(x) if isinstance(x, str) else number(x))
        fn("unidades_de", 1, pack_size)
        fn("en_unidad", 3, in_unit)
        fn("solo_dia", 1, lambda x: x[:10] if isinstance(x, str) else x)
        fn("dias_entre", 2, lambda a, b: self._between(a, b))
        fn("mas_dias", 2, _later)
        fn("en_horas", 1, lambda x: number(x) if not isinstance(x, str) else self.sizes.get(x) if clock(x) is None else clock(x))
        fn("del_plazo", 1, lambda x: (lapse(x) or (number(x),))[0])
        db.create_aggregate("distintos", -1, _Distinct)
        db.set_progress_handler(self._slow, 20_000)

    @staticmethod
    def _between(a, b):
        """Los días entre dos fechas; con hora, en decimales."""
        try:
            a, b = (datetime.datetime.fromisoformat(str(x)) for x in (a, b))
        except ValueError:
            return None
        n = (a - b).total_seconds() / 86400
        return int(n) if n.is_integer() else n

    def close(self):
        self.db.close()

    def _slow(self):
        return bool(self.stop is not None and self.stop.is_set() or self.limit and time.time() > self.limit)

    def _stamp(self, x, bits, know):
        """Una fecha con el formato de otra base de datos. El que no se conoce (nombres de meses…) se dice: en blanco, todos los meses se sumarían juntos."""
        d = _day(x)
        bad = next((b for i, b in enumerate(bits) if i % 2 and b.upper() not in know and b not in know), "")
        if bad:
            self.why = "el formato «%s» no se admite aquí: usa strftime('%%Y-%%m', fecha) o month(fecha)" % bad
            raise ValueError(self.why)
        return None if d is None else "".join(d.strftime(know.get(b) or know[b.upper()]) if i % 2 else b for i, b in enumerate(bits))

    def add(self, name, heads, rows, origin="", long=False):
        """Una tabla más. Devuelve su nombre."""
        name = name if name in self.tables and not origin else ident(name, self.tables, "t")
        cols, units = [], []
        short = [ident(_UNIT.sub("", h or "") or h or "") for h in heads]
        for h in heads:
            m = _UNIT.search(h or "")                           # «harina (g)»: la unidad no forma parte del nombre
            m = m if m and short.count(ident(h[:m.start()] or h)) < 2 else None      # (en «Precio (con IVA)» y «Precio (sin IVA)», sí: es lo que las distingue)
            base = h[:m.start()] if m and m.start() else h
            cols.append(ident(base or "columna_%d" % (len(cols) + 1), cols))
            units.append(m.group(1) if m and m.start() else "")
            self.titles.setdefault(cols[-1], (h or cols[-1]))
        self.db.execute('DROP TABLE IF EXISTS "%s"' % name)
        kinds = [{type(r[k]) in (int, float) for r in rows if r[k] is not None} for k in range(len(cols))]         # así «referencia = 12000» y «total > '100'» comparan bien
        kinds = ["NUMERIC" if x == {True} else "TEXT" if x == {False} else "" for x in kinds]
        self.db.execute('CREATE TABLE "%s" (%s)' % (name, ", ".join('"%s" %s COLLATE igual' % x for x in zip(cols, kinds))))
        self.db.executemany('INSERT INTO "%s" VALUES (%s)' % (name, ",".join("?" * len(cols))), rows)
        kind = {c: x for k, c in enumerate(cols) for x in [_kind([r[k] for r in rows])] if x}
        for k, c in enumerate(cols):
            if kind.get(c) in ("medidas", "algo", "horas"):
                self.sizes.update(sizes([r[k] for r in rows])[1])
        self.tables[name] = {"cols": cols, "heads": heads, "units": units, "rows": rows, "from": origin, "long": long, "kind": kind,
                             "timed": {c for k, c in enumerate(cols) if kind.get(c) == "fechas" and any(isinstance(r[k], str) and len(r[k]) > 10 for r in rows)}}
        return name

    def load(self, path):
        """Las hojas de un archivo, cada una como una tabla (y a lo largo, si es ancha)."""
        base, made = os.path.splitext(os.path.basename(path))[0], []
        parts = []
        for sheet, rows in grids(path, self.stop):
            notes = []
            t = table_of(rows, notes)
            if t[0] and t[1]:
                parts.append((sheet, t))
                self.notes += ["En %s%s, %s" % (os.path.basename(path), " › " + sheet if sheet else "", n) for n in notes]
        if not parts:
            raise Bad("%s no tiene ninguna tabla con datos." % os.path.basename(path))
        before = set(self.tables)
        for sheet, (heads, rows, totals) in parts:
            where = "%s%s" % (os.path.basename(path), " › " + sheet if len(parts) > 1 else "")
            plain = re.fullmatch(r"(hoja|sheet|folha|feuille|tabelle|foglio|シート|工作表)? ?\d*", fold(sheet))
            free = ident(sheet, (), "t") not in self.tables
            name = self.add(base if len(parts) == 1 else sheet if not plain and free else "%s %s" % (base, sheet), heads, rows, where)
            made.append(name)
            if totals:
                self.notes.append("En %s se dejaron fuera las filas de totales (%d), para no sumarlas dos veces." % (where, totals))
            t = self.tables[name]
            nums = [k for k in range(len(heads)) if sum(isinstance(r[k], (int, float)) for r in rows) >= 0.7 * sum(r[k] is not None for r in rows) and any(r[k] is not None for r in rows)]
            keys = [k for k in range(len(heads)) if k not in nums][:3]
            if len(nums) >= 4 and keys and len(rows) * len(nums) <= MOST_ROWS:
                unit = any(t["units"][k] for k in nums)
                body = [[r[k] for k in keys] + [_UNIT.sub("", heads[k]) or heads[k]] + ([t["units"][k]] if unit else []) + [r[k]] for r in rows for k in nums if r[k] is not None]
                if len({fold(_UNIT.sub("", heads[k])) for k in nums}) < len(nums):        # «Ventas (2025)» y «Ventas (2026)»
                    body = [[r[k] for k in keys] + [heads[k]] + ([t["units"][k]] if unit else []) + [r[k]] for r in rows for k in nums if r[k] is not None]
                self.add(name + "_filas", [heads[k] for k in keys] + ["columna"] + (["unidad"] if unit else []) + ["valor"], body, where, True)
        for n in set(self.tables) - before:
            self.tables[n]["path"] = path
        return made

    def rename(self, old, new):
        """Otro nombre para una tabla (y para la suya a lo largo)."""
        for a, b in ((old, new), (old + "_filas", new + "_filas")):
            if a in self.tables and b not in self.tables:
                self.db.execute('ALTER TABLE "%s" RENAME TO "%s"' % (a, b))
                self.tables[b] = self.tables.pop(a)

    def _lengthwise(self, error, sql):
        """(tabla, patrón, cambio) para usar la tabla puesta a lo largo en vez de la original, si la columna que falta solo está en ella."""
        m = re.fullmatch(r"no such column: (?:(\w+)\.)?(\w+)", error)
        if not m:
            return None
        names, x = self._names(sql), fold(m.group(2))
        some = {names[m.group(1)]} if m.group(1) in names else set(names.values())
        got = [n for n in some if x in (self.tables.get(n + "_filas") or {"cols": ()})["cols"] and n + "_filas" not in names.values()]
        if len(got) != 1 or not m.group(1) and any(x in self.tables[n]["cols"] for n in names.values()):
            return None
        rx = re.compile(r'(?i)(\b(?:from|join)\s+|,\s*)"?%s"?(?![\w.])(\s+(?:as\s+)?(?!(?:on|where|join|left|right|inner|cross|natural|group|order|using|limit|having|union)\b)\w+)?' % got[0])
        return got[0], rx, lambda k: "%s%s_filas%s" % (k.group(1), got[0], k.group(2) or " AS " + got[0])

    def _book(self, error, sql):
        """«no such table: Pedidos_revisados»: es el nombre del archivo, y dentro hay varias tablas. «no such column: r.ingrediente», y en recetas cada
        ingrediente es una columna: están uno por fila en recetas_filas."""
        m = re.fullmatch(r"no such column: (?:\w+\.)?(\w+)", error)
        n = next((n for n in self.used(sql) if fold(m.group(1)) in (self.tables.get(n + "_filas") or {"cols": ()})["cols"]), "") if m else ""
        if n:
            t = self.tables[n + "_filas"]["cols"]
            return " En %s cada uno es una columna; puestos uno por fila están en %s_filas (%s): únela a ella y multiplica su «valor»." % (n, n, ", ".join(t))
        m = re.fullmatch(r"no such table: (\w+)", error)
        name = ident(m.group(1), (), "t") if m else ""
        mine = [n for n, t in self.tables.items() if name and t["from"] and ident(os.path.splitext(t["from"].split(" › ")[0])[0], (), "t") == name]
        return " «%s» es el archivo; sus tablas son %s, y ya traen todas sus columnas: usa la que necesites, sin cruzarla con otra del mismo archivo." % (m.group(1), ", ".join(mine)) if mine else ""

    def _table(self, error, sql):
        """(patrón, cambio, aviso) si la tabla que no existe es el archivo o la hoja con su archivo: «FROM Pedidos.Detalle», «FROM Recetas.Producto» (que es una
        columna), o «FROM Pedidos» cuando dentro hay varias y solo una tiene lo que pide. Cada vuelta por un nombre costaba diez minutos sin gráfica."""
        m = re.fullmatch(r"no such table: (.+)", error)
        if not m:
            return None
        raw = m.group(1).split(".")
        bits = [ident(x, (), "t") for x in raw]
        book = lambda n: ident(os.path.splitext(self.tables[n]["from"].split(" › ")[0])[0], (), "t") if self.tables[n]["from"] else ""
        mine = [n for n in self.tables if book(n) == bits[0] and not self.tables[n]["long"]]
        if len(bits) == 2:
            a, b = bits
            t = b if b in self.tables and (not mine or b in mine or b == a or b.removesuffix("_filas") in mine) else a if a in self.tables and ident(raw[1]) in self.tables[a]["cols"] else mine[0] if len(mine) == 1 else ""
            rx = r'(?i)(\b(?:from|join)\s+|,\s*)"?%s"?\s*\.\s*"?%s"?(?![\w.])' % tuple(map(re.escape, raw))
            return (rx, lambda k: k.group(1) + t, "") if t else None
        if len(bits) > 2 or len(mine) < 2:
            return None
        words = {fold(w) for w in re.findall(r"[^\W\d]\w*", re.sub(r"'[^']*'", " ", sql))}
        score = {n: sum(c in words or any(w.startswith(c + "_") for w in words) for c in self.tables[n]["cols"]) for n in mine}
        best = [n for n in mine if score[n] == max(score.values())]
        if len(best) != 1 or not score[best[0]] or best[0] in self.used(sql):      # (cruzada con ella misma, se sumaría varias veces)
            return None
        rx = r'(?i)(\b(?:from|join)\s+|,\s*)"?%s"?(?![\w.])(\s+(?:as\s+)?(?!(?:%s)\b)\w+)?' % (re.escape(raw[0]), _AFTER)
        return rx, lambda k: "%s%s%s" % (k.group(1), best[0], k.group(2) or " AS " + bits[0]), "«%s» es el archivo: se ha usado su tabla «%s», que es la que tiene lo que pides." % (raw[0], best[0])

    def _near(self, error, sql):
        """(la columna que no existe, la única que puede ser) o nada."""
        m = re.fullmatch(r"no such column: (?:(\w+)\.)?(\w+)", error)
        if not m or len(m.group(2)) < 4:
            return None
        x = fold(m.group(2))
        if re.search(r'(?i)\bas\s+"?%s"?(?!\w)' % re.escape(m.group(2)), sql):         # la bautiza la propia consulta: ver _again
            return None
        was = next((self.tables[n]["was"] for n in self.used(sql) if self.tables[n].get("was")), "") if x == "columna" else ""
        if was:
            return m.group(2), was
        if m.group(1):                                          # la tiene otra de las tablas de la consulta, y solo una
            own, mine = {}, self._names(sql).get(m.group(1))
            if mine and self.tables[mine]["long"] and _HOW_MANY.search(x.replace("_", " ")):     # en una puesta a lo largo, la cantidad es «valor»
                return "%s.%s" % m.groups(), "%s.valor" % m.group(1)
            for alias, n in self._names(sql).items():
                if x in self.tables[n]["cols"]:
                    own[n] = alias
            if own:                                             # (si ya la usa aparte, quería otra cosa: «r.cantidad * p.cantidad» no es p.cantidad al cuadrado)
                it = "%s.%s" % (next(iter(own.values())), x)
                return ("%s.%s" % m.groups(), it) if len(own) == 1 and not re.search(r"(?i)(?<![\w.])%s(?!\w)" % re.escape(it), sql) else None
        if _COST.search(x.replace("_", " ")):                   # «precio_unitario», y el único precio de la tabla se llama «precio_por_unidad»
            where = [self._names(sql).get(m.group(1))] if m.group(1) else self.used(sql)
            costs = [c for n in where if n for c in self.tables[n]["cols"] if _COST.search(c.replace("_", " "))]
            if len(costs) == 1 and set(costs[0].split("_")) - _PRICE_WORDS == set(x.split("_")) - _PRICE_WORDS:      # («precio_caja» es otra cosa)
                return tuple("%s.%s" % (m.group(1), c) if m.group(1) else c for c in (m.group(2), costs[0]))
        cols = {c for n in self.used(sql) for c in self.tables[n]["cols"]}
        got = [c for c in cols if c.startswith(x + "_")] if x not in cols else []
        if not got and x not in cols:                           # «hora_entrega», y en la tabla de una revisión se llama «hora». Con cifras no: «total_iva» no es «total»
            A = ident(tr("Archivo"))
            got = [c for c in cols if x.startswith(c + "_") and all(A in t["cols"] and not any(isinstance(r[t["cols"].index(c)], (int, float)) for r in t["rows"])
                                                                    for n in self.used(sql) for t in [self.tables[n]] if c in t["cols"])]
        return (m.group(2), got[0]) if len(got) == 1 else None

    def _likewise(self, error, sql):
        """(patrón, cambio) para «numero_factura» cuando la columna se llama «numero_de_factura», si solo puede ser esa. Entre dos palabras, esas partículas sobran
        o faltan sin cambiar nada; al final o una por otra, no: «pedido_para» no es «Pedido por», y se daba por quien lo recibe quien lo pidió."""
        m = re.fullmatch(r"no such column: (?:(\w+)\.)?(\w+)", error)
        if not m:
            return None
        x = re.escape(m.group(2))
        named = {_inside(sql, k.start()) for k in re.finditer(r'(?i)\s+as\s+"?%s"?(?!\w)' % x, sql) if not re.search(r'(?i)(?<!\w)%s"?$|\'$|(?<![\w.])[\d.]+$' % x, sql[:k.start()])}
        if named and any(not k.group(1) and _inside(sql, k.start()) in named for k in re.finditer(r'(?i)(\bas\s+"?)?(?<![\w\'])%s(?![\w\'(])' % x, sql)):
            return None                                         # (la bautiza la propia consulta: ver _again)

        def bare(c):
            ws = fold(c).split("_")
            return ws if {ws[0], ws[-1]} & _LITTLE else [w for w in ws if w not in _LITTLE]
        little = lambda c: {w for w in fold(c).split("_") if w in _LITTLE}
        names = self._names(sql)
        got = {c for n in ([names[m.group(1)]] if m.group(1) in names else [] if m.group(1) else set(names.values())) for c in self.tables[n]["cols"]
               if bare(c) == bare(m.group(2)) and (little(c) <= little(m.group(2)) or little(m.group(2)) <= little(c))}
        if len(got) != 1:
            return None
        return r'(?i)(\bas\s+"?)?(?<![\w.\'])(%s)%s(?![\w\'(])' % (re.escape(m.group(1) + ".") if m.group(1) else "", re.escape(m.group(2))), lambda k: k.group(0) if k.group(1) else k.group(2) + next(iter(got))

    @staticmethod
    def _again(error, sql):
        """(patrón, cambio) para poner su cuenta donde la consulta usa el nombre que ella misma acaba de dar: «cantidad*precio AS total, total*0.19 AS iva».
        SQL no lo admite, y es lo primero que escribe cualquiera."""
        m = re.fullmatch(r"no such column: (\w+)", error)
        s = re.sub(r"'(?:[^']|'')*'", lambda k: "'" + "_" * (len(k.group(0)) - 2) + "'", sql)
        got = list(re.finditer(r'(?i)\s+as\s+"?%s"?(?!\w)' % re.escape(m.group(1)), s)) if m else []
        if len(got) != 1 or re.search(r"(?i)\bunion\b", s):     # (el nombre que le da en una parte no vale en la otra: así se perdían ocho facturas de nueve)
            return None
        end, i, deep = got[0].start(), got[0].start() - 1, 0
        while i >= 0:
            deep += (s[i] in ")") - (s[i] in "(")
            if deep < 0 or not deep and (s[i] == "," or re.match(r"(?i)select\b(?:\s+distinct\b)?", s[i:]) and not re.match(r"\w", s[i - 1:i])):
                break
            i -= 1
        i += len(re.match(r"(?i)select\b(?:\s+distinct\b)?|.", s[i:]).group(0)) if i >= 0 else 1
        made = sql[i:end].strip()
        if not made or re.fullmatch(r"'(?:[^']|'')*'|-?[\d.]+", made) or re.search(r"(?i)(?<!\w)%s(?!\w)" % re.escape(m.group(1)), made):      # («'L14' AS numero»: no es esa columna)
            return None
        rx, named = r'(?i)(\bas\s+"?)?(?<![\w.\'])%s(?![\w\'(])' % re.escape(m.group(1)), re.compile(r'(?i)\bas\s+"?%s"?(?!\w)' % re.escape(m.group(1)))

        def here(s, at):                                        # solo en el mismo SELECT: el total de otra consulta no es el de esta (ponía el importe de un renglón)
            return any(_inside(s, k.start()) == _inside(s, at) for k in named.finditer(s))
        if not any(not k.group(1) and here(s, k.start()) for k in re.finditer(rx, s)):
            return None
        return rx, lambda k: k.group(0) if k.group(1) or not here(k.string, k.start()) else "(%s)" % made

    def _either(self, error, sql):
        """(patrón, cambio) para «SELECT producto … ON p.producto = r.producto»: está en las dos tablas y es el mismo, da igual de cuál se tome."""
        m = re.fullmatch(r"ambiguous column name: (\w+)", error)
        x = fold(m.group(1)) if m else ""
        names = self._names(sql) if m else {}
        own = [a for a in dict.fromkeys(k.group(2) or k.group(1) for k in tables_in(sql)) if a in names and x in self.tables[names[a]]["cols"]]
        same = [{a, b} for a, y, b, z in re.findall(r'(?i)"?(\w+)"?\."?(\w+)"?\s*=\s*"?(\w+)"?\."?(\w+)"?', sql) if fold(y) == fold(z) == x]
        near = {own[0]} if own else set()
        for _ in own:
            near |= {a for s in same if s & near for a in s}
        return (r'(?i)(\bas\s+"?)?(?<![\w.\'])%s(?![\w\'(])' % re.escape(x), lambda k: k.group(0) if k.group(1) else "%s.%s" % (own[0], x)) if len(own) > 1 and set(own) <= near else None

    def _names(self, s):
        """{nombre o alias: tabla} de una consulta."""
        names = {}
        for m in tables_in(s):
            t = m.group(1) if m.group(1) in self.tables else fold(m.group(1))       # «JOIN Precios»
            if t in self.tables:
                names.setdefault(m.group(1), t)
                names[m.group(2) or m.group(1)] = t
        alias = lambda i: (re.match(r'(?i)\s*(?:as\s+)?"?(?!(?:%s)\b)([^\W\d]\w*)' % _AFTER, s[i:]) or [None, ""])[1]
        for m in reversed(list(re.finditer(r"(?i)\(\s*select\s+\*\s+from\s*(?=[\s(])", s))):       # «FROM (SELECT * FROM productos WHERE vigente = 'sí') AS p»: p es productos
            i = m.end() + len(re.match(r"\s*", s[m.end():]).group(0))
            t = names.get(alias(_close(s, i)) if s[i:i + 1] == "(" else (re.match(r'"?(\w+)', s[i:]) or [None, ""])[1])
            if t and alias(_close(s, m.start())):
                a = alias(_close(s, m.start()))
                names.pop(a, None)
                names[a] = t
        return names

    def ask(self, sql, exact=False, again=0):
        """(cabeceras, filas) de un SELECT. Solo se puede leer: ni abrir otros archivos ni cambiar nada. exact: las cifras sin redondear, para seguir
        haciendo cuentas con ellas."""
        sql, shown = (sql, {}) if again else self._ready(undash(sql, self.tables))
        if not re.match(r"\(*\s*(?:select|with|values)\b", sql, re.I):
            raise Bad("Cada consulta tiene que ser un SELECT.")
        ok = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, getattr(sqlite3, "SQLITE_RECURSIVE", 33)}
        self.db.set_authorizer(lambda what, *a: sqlite3.SQLITE_OK if what in ok else sqlite3.SQLITE_DENY)
        self.limit, self.why = time.time() + self.seconds, ""
        try:
            cur = self.db.execute(sql)
            rows = cur.fetchmany(MOST_ROWS + 1)
            heads = [shown.get(h, h) for d in cur.description for h in [_as_written(d[0])]]
        except (sqlite3.Error, sqlite3.Warning) as e:           # (Warning: más de una consulta en la misma)
            if self.stop is not None and self.stop.is_set():
                raise Bad("Cancelado por el usuario.")
            if "interrupt" in str(e):
                raise Bad("La consulta tarda demasiado: seguramente falta la condición que une dos tablas (JOIN … ON …).")
            long = self._lengthwise(str(e), sql) if again < 4 else None
            if long:                                            # «r.ingrediente», y en recetas cada ingrediente es una columna: es la puesta a lo largo
                self.fixes.append(long[1:])
                got = self.ask(_outside(*long[1:], sql), exact, again + 1)
                self.notes += [x for x in ["En %s cada uno es una columna: se ha usado %s_filas, que los tiene uno por fila, con su «valor»." % (long[0], long[0])] if x not in self.notes]
                return [shown.get(h, h) for h in got[0]], got[1]
            other = self._table(str(e), sql) if again < 4 else None
            if other:
                self.fixes.append(other[:2])
                got = self.ask(_outside(*other[:2], sql), exact, again + 1)
                self.notes += [x for x in [other[2]] if x and x not in self.notes]
                return [shown.get(h, h) for h in got[0]], got[1]
            made = self._likewise(str(e), sql) or self._again(str(e), sql) or self._either(str(e), sql) if again < 4 else None
            if made:
                self.fixes.append(made)
                got = self.ask(_outside(*made, sql), exact, again + 1)
                return [shown.get(h, h) for h in got[0]], got[1]
            near = self._near(str(e), sql)
            if near and again < 4:                              # «precio», y solo hay «precio_por_unidad»: es esa. «pr.cantidad», y la tiene p: también
                fix = (r"(?<![\w'.])%s(?![\w'(])" % re.escape(near[0]) if "." in near[0] else r"(?<![\w'])%s(?![\w'])" % near[0], near[1])
                self.fixes.append(fix)
                got = self.ask(_outside(*fix, sql), exact, again + 1)
                self.notes += [x for x in ["No hay ninguna columna «%s»: se ha usado «%s»." % near] if x not in self.notes and near[0] != "columna"]
                return [shown.get(h, h) for h in got[0]], got[1]
            raise Bad("La consulta no vale: %s.%s" % ((self.why or str(e)).rstrip("."), self._book(str(e), sql)))
        finally:
            self.limit = 0
            self.db.set_authorizer(None)
        if len(rows) > MOST_ROWS:
            raise Bad("Salen más de %d filas: seguramente falta la condición que une dos tablas (JOIN … ON …)." % MOST_ROWS)
        return heads, [[_exact(v) if exact else _round(v) for v in r] for r in rows]

    def _ready(self, sql, bare=False):
        """La consulta tal como se va a hacer, y {columna: como la escribió el modelo}. Se quitan los comentarios (un apóstrofo dentro de uno se llevaba el
        WHERE), los nombres se escriben como se llaman aquí («"Precio por unidad"», «FROM producción») y se salvan las trampas en las que cae cualquiera:
        una división de enteros pierde los decimales, y para SQL una celda en blanco ni es «Cancelado» ni deja de serlo: «estado <> 'Cancelado'» quita
        también las que no dicen nada, y de una tabla de pedidos casi todos sin estado no quedaba ninguno. bare: sin convertir horas ni fechas."""
        sql = re.sub(r"^\s*```\w*|```\s*$", "", str(sql or "")).strip()
        known, texts, shown = set(self.tables) | {c for t in self.tables.values() for c in t["cols"]}, [], {}
        named = {fold(h): c for t in self.tables.values() for h, c in zip(t["heads"], t["cols"]) if h}
        bits = re.compile(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|\[[^\]\n]*\]|/\*.*?\*/|--[^\n]*", re.S)
        words = "select from where and or not then else when case like in is by on between distinct having union all join as with limit offset using over partition values except intersect".split()

        def alias(m):
            """¿Bautiza una columna o una tabla? «SUM(x) AS "Total general"», o sin el AS."""
            before = re.search(r"([\w)\"'`\]]+)\s*$", m.string[:m.start()])
            w = before.group(1).lower() if before else ""
            return m.group(0)[0] in "\"`[" and (w == "as" or bool(w) and w not in words and not m.string[:m.start()].rstrip().endswith("."))
        flat = bits.sub(lambda m: " " if m.group(0)[:2] in ("/*", "--") else m.group(0), sql)
        aliases = {m.group(0)[1:-1] for m in bits.finditer(flat) if alias(m)}

        def keep(m):
            t = m.group(0)
            if t[0] != "'":
                name = t[1:-1].replace('""', '"')
                own = name in aliases
                here = named.get(fold(name)) or next((x for x in (fold(name), ident(name)) if x in known), None)
                if own and (alias(m) or not here):
                    return "\x03%d\x04" % (texts.append('"%s"' % name.replace('"', '""')) or len(texts) - 1)
                if here:
                    return here + "_" if here in _WORDS else here
                if t[0] != '"' or m.string[m.end():].lstrip()[:1] == "." or m.string[:m.start()].rstrip()[-1:] == ".":
                    return "\x03%d\x04" % (texts.append('"%s"' % name.replace('"', '""')) or len(texts) - 1)
                before = m.string[:m.start()].rstrip()          # «estado = "Cancelado"», «THEN "Alto"», «COALESCE(x, "nada")»: no es el nombre de nada, es un texto
                if not re.search(r"(?i)(?:[=<>|]|\b(?:like|then|else|and|between|escape)|\bin\s*\([^()]*|\w\s*\((?:[^()]|\([^()]*\))*,)$", before):
                    raise Bad("La consulta no vale: no hay ninguna columna «%s». Si es un texto, va entre comillas simples." % name)
                t = "'%s'" % name.replace("'", "''")
            texts.append(t)
            return "\x01%d\x02" % (len(texts) - 1)
        s = bits.sub(keep, flat).strip().rstrip(";").strip()

        def plain(m):
            w = m.group(0)
            if not w.isascii():
                n = fold(w) + "_" * (fold(w) in _WORDS)
                shown.setdefault(n, w)
                return n
            return w
        s = re.sub(r"\w*[^\W\d_a-zA-Z]\w*", plain, s)
        for pat, new in _DIALECTS:
            s = pat.sub(new, s)
        if not bare:
            s = self._figures(self._days(self._now(s, texts), texts), texts)
        s = _rewrite(s, lambda t: any(texts[int(i)] == "''" for i in re.findall("\x01(\\d+)\x02", t)))
        for m in [] if bare else reversed(list(re.finditer(r"(?i)(?<![\w.])(?:lower|upper|[lr]?trim|coalesce|ifnull|nvl|nulo_o|substr(?:ing)?|replace|concat|left|right|izquierda|derecha)\s*(?=\()", s))):
            end = _close(s, m.end())                            # «LOWER(cliente) = 'maria'»: lo que sale de una función también se compara sin mirar acentos
            if not re.match(r"(?i)\s*collate\b", s[end:]):
                s = "%s COLLATE igual%s" % (s[:end], s[end:])
        return re.sub("[\x01\x03](\\d+)[\x02\x04]", lambda m: texts[int(m.group(1))], s), shown

    def _now(self, s, texts):
        """«date('now')» es la fecha de Londres: en América, por la noche ya es mañana. Vale el día que dice el usuario («hoy es lunes 28») o el del equipo."""
        here, clock_ = "'%s'" % self.today.isoformat(), self.today == datetime.date.today()
        text = lambda x: texts[int(x.strip()[1:-1])].lower() if re.fullmatch("\\s*\x01\\d+\x02\\s*", x) else ""

        def one(m):
            args = [x for x in m.group(2).split(",") if x.strip()]
            if not (any(text(x) == "'now'" for x in args) or not args):
                return m.group(0)
            if clock_ and m.group(1).lower() == "datetime":     # la hora de verdad, si el día es el de verdad
                args = ["\x01%d\x02" % (texts.append("'%s'" % datetime.datetime.now().isoformat(" ", "seconds")) or len(texts) - 1) if text(x) == "'now'" else x for x in args or ["\x01%d\x02" % (texts.append("'now'") or len(texts) - 1)]]
                return "datetime(%s)" % ",".join(x for x in args if text(x) != "'localtime'")
            args = [x for x in args if text(x) != "'localtime'"] or ["\x01%d\x02" % (texts.append("'now'") or len(texts) - 1)]
            return "%s(%s)" % (m.group(1), ",".join("\x01%d\x02" % (texts.append(here) or len(texts) - 1) if text(x) == "'now'" else x for x in args))
        s = re.sub(r"(?i)\b(date|datetime|julianday|strftime)\s*\(([^()]*)\)", one, s)
        return re.sub(r"(?i)(?<![\w.])(?:current_date|current_timestamp|(?:now|curdate|getdate|today)\s*\(\s*\))(?![\w(])", lambda m: "\x01%d\x02" % (texts.append(here) or len(texts) - 1), s)

    def _days(self, s, texts):
        """«vence < '5/1/2027'» y «vence < '5 de enero de 2027'», con las fechas de la tabla como 2027-01-05: se comparaban letra a letra, y una factura del
        15 de enero salía como vencida. Solo lo que se compara con una columna de fechas."""
        from .revision import one_date
        iso = r"\d{4}-\d\d-\d\d(?!\d).*"
        dated = {c for t in self.tables.values() for k, c in enumerate(t["cols"]) if any(r[k] for r in t["rows"][:50]) and all(isinstance(r[k], str) and re.match(iso, r[k]) for r in t["rows"] if r[k] not in (None, ""))}
        col = r"(?:\w+\s*\(\s*)?(?:\w+\.)?(?:%s)(?!\w)(?:\s*\))?" % "|".join(map(re.escape, sorted(dated)))
        text, sign = "\x01\\d+\x02", r"\s*(?:=+|<>|!=|<=?|>=?)\s*"
        for m in re.finditer(r"(?i)(?<![\w.])%s(?:%s%s|\s+(?:not\s+)?between\s+%s\s+and\s+%s|\s+(?:not\s+)?in\s*\((?:\s*%s\s*,?)+\))|%s%s%s" % (col, sign, text, text, text, text, text, sign, col), s) if dated else ():
            for i in map(int, re.findall("\x01(\\d+)\x02", m.group(0))):
                t = texts[i][1:-1]
                d = one_date(t, american()) if ":" not in t and not re.fullmatch(iso, t) else None
                texts[i] = "'%s'" % d if d else texts[i]
        return s

    def _figures(self, s, texts):
        """Las cuentas con columnas que no son cifras: las horas («8:30») se suman como horas, «12,5 kg» como 12,5, una fecha menos otra son días, y las
        celdas de texto que hay entre las cifras no entran (SQL suma 12 por «12 cajas»). De una columna de nombres no se puede sumar nada, y se dice."""
        names = {fold(a): t for a, t in self._names(s).items()}
        if not names:
            return s
        alone = len(re.findall(r"(?i)\bselect\b", s)) < 2        # (con una consulta dentro de otra, «producto» puede ser una cuenta de la de dentro)

        def of(alias, col, what="kind"):
            c = fold(col)
            own = [names[fold(alias)]] if alias and fold(alias) in names else [] if alias else sorted(set(names.values()))
            got = [(self.tables[n]["kind"].get(c, ""), c in self.tables[n]["timed"]) for n in own if c in self.tables[n]["cols"]]
            return got[0][what == "timed"] if got and len(set(got)) == 1 else False if what == "timed" else ""
        ref, day = r"(?<![\w.\x01\x03])(?:(\w+)\.)?([^\W\d]\w*)(?![\w.(\x02\x04])", re.compile(r"'\d{4}-\d\d-\d\d'")
        numeric = lambda x: bool(x) and not of(*x.groups()) and any(isinstance(v, (int, float)) for v in self._some(names, x))

        def split(x):                                           # los argumentos de una función
            out, deep = [""], 0
            for c in x:
                deep += (c == "(") - (c == ")")
                if c == "," and not deep:
                    out.append("")
                else:
                    out[-1] += c
            return [a.strip() for a in out]

        def dated(x):
            """Si una expresión es una fecha: 2 si sale de una columna, 1 si es un día escrito, 0 si no lo es."""
            x = x.strip()
            r = re.fullmatch(ref, x)
            if r:
                return 2 if of(*r.groups()) == "fechas" else 0
            if re.fullmatch("\x01\\d+\x02", x):
                return int(bool(re.match(r"'\d{4}-\d\d-\d\d", texts[int(x[1:-1])])))
            f = re.fullmatch(r"(?is)(\w+)\s*\((.*?)\)(?:\s*over\s*\([^()]*\))?", x)
            if not f:
                return 0
            got = [dated(a) for a in split(f.group(2))]
            return 1 if f.group(1).lower() == "date" else got[0] if f.group(1).lower() in ("max", "min", "lag", "lead", "first_value", "last_value") else \
                max(got) * all(got) if f.group(1).lower() in ("coalesce", "ifnull", "nvl", "nulo_o") else 0
        one = r"(?:(?<![\w.\x01\x03])(?:\w+\.)?[^\W\d]\w*(?![\w.(\x02\x04])|\b(?:date|max|min|lag|lead|first_value|last_value|coalesce|ifnull|nvl|nulo_o)\s*\((?:[^()]|\([^()]*\))*\)(?:\s*over\s*\([^()]*\))?|\x01\d+\x02)"

        def dates(m):                                           # vence - fecha, date('now') - vence, MAX(fecha) - MIN(fecha)
            kinds = [dated(m.group(k)) for k in (1, 2)]
            return "dias_entre(%s, %s)" % (m.group(1), m.group(2)) if all(kinds) and max(kinds) > 1 else m.group(0)
        s = re.sub(r"(?i)(%s)\s*-\s*(%s)" % (one, one), dates, s)

        def later(m):                                           # fecha + 30, fecha + dias, fecha + plazo («30 días», «2 meses»)
            n = re.fullmatch(ref, m.group(4))
            if of(m.group(1), m.group(2)) != "fechas" or n and not (numeric(n) or of(*n.groups()) == "plazos"):
                return m.group(0)
            return "mas_dias(%s, %s%s)" % (m.group(0)[:m.start(3) - m.start()].strip(), m.group(3).strip("+"), m.group(4))
        s = re.sub(r"%s\s*([-+])\s*(\d{1,4}(?![\w.])|(?:\w+\.)?[^\W\d]\w*(?![\w.(\x02\x04]))(?!\s*[*/])" % ref, later, s)
        sums = [(m.end() - 1, _close(s, m.end() - 1)) for m in re.finditer(r"(?i)\b(?:sum|avg|total)\s*\(", s)]
        orders = [(m.end(), _close(s, m.end(), 1)) for m in re.finditer(r"(?i)\border\s+by\b", s)] if not re.search(r"(?i)\b(?:union|intersect|except)\b", s) else []
        figure = r"(?i)-?\s*\d|(?:sum|avg|count|total|round|abs)\s*\(|\((?!\s*(?:select\b|\x01))"

        def against(before, after, equal=True):
            """¿Se compara con una cifra? «horas > 8», «plazo IN (30, 60)», «100 < peso», «pide > hay»."""
            x = re.match(r"(?:==?|<=|>=|<>|!=|<|>)\s*", after)
            if x and (equal or x.group(0).strip() not in ("<>", "!=")):
                rest = after[x.end():]
                return bool(re.match(figure, rest)) or numeric(re.match(ref, rest))
            if re.match(r"(?i)%sbetween\s+-?\d|%sin\s*\(\s*-?\d" % (("(?:not\\s+)?",) * 2 if equal else ("", "")), after):
                return True
            y = re.search(r"(?:==?|<=|>=|<>|!=|<|>)$", before)
            if not y or not equal and y.group(0) in ("<>", "!="):
                return False
            rest = before[:y.start()].rstrip()
            if rest.endswith(")"):
                i, deep = len(rest) - 1, 0
                while i >= 0:
                    deep += (rest[i] == ")") - (rest[i] == "(")
                    if not deep:
                        break
                    i -= 1
                return bool(re.search(r"(?i)(?:\b(?:sum|avg|count|total|round|abs)|(?:^|[^\w\s])|\b(?:where|having|and|or|on|when|not))\s*$", rest[:max(i, 0)])) and not re.match(r"(?i)\(\s*(?:select\b|\x01)", rest[max(i, 0):])
            return bool(re.search(r"(?<![\w.])\d[\d.]*$", rest)) or numeric(re.search(ref + "$", rest))
        for m in reversed(list(re.finditer(ref, s))):
            kind, before, after = of(*m.groups()), s[:m.start()].rstrip(), s[m.end():].lstrip()
            if of(*m.groups(), "timed"):                        # «fecha <= '2026-01-31'» se dejaba lo del día 31, que lleva la hora detrás
                x = re.match(r"(?i)(?:==?|<=|>=|<>|!=|<|>|(?:not\s+)?between\b|(?:not\s+)?in\s*\()\s*(?:\x01(\d+)\x02|(date\s*\()|(?:(\w+)\.)?([^\W\d]\w*)(?![\w.(]))", after)
                if x and (day.fullmatch(texts[int(x.group(1))]) if x.group(1) else x.group(2) or of(x.group(3), x.group(4)) == "fechas" and not of(x.group(3), x.group(4), "timed")):
                    s = "%ssolo_dia(%s)%s" % (s[:m.start()], m.group(0), s[m.end():])
                    continue
            if not kind:
                continue
            word, opens = (re.search(r"\w+$", before) or [""])[0].lower(), before.endswith("(") and (re.search(r"(\w*)\s*\($", before) or ["", ""])[1].lower()
            if opens in ("dias_entre", "mas_dias") or re.search(r"(?i)\b(?:dias_entre|mas_dias)\s*\((?:[^()]|\([^()]*\))*,\s*-?$", before):
                continue
            math_ = before[-1:] in tuple("+-*/%") and not re.search(r"(?i)select\s*\*$", before) or after[:1] in tuple("+-*/%")
            summed = any(a < m.start() < b for a, b in sums) and (word in ("then", "else", "distinct") or before[-1:] == "," or opens is not False and opens in ("", "sum", "avg", "total", "coalesce", "ifnull", "nvl", "abs", "round")) \
                and re.match(r"(?i)[),]|$|(?:end|when|else)\b", after) and _carried(s, max(a for a, b in sums if a < m.start() < b), m.start())
            born = re.search(r"(?i)\bas\s+%s\b" % re.escape(m.group(2)), s)      # (el nombre se lo da la propia consulta a una cuenta suya)
            if not math_ and not summed and kind not in ("textos", "fechas") and not born:
                math_ = against(before, after, kind != "algo")
                if not math_ and kind != "horas":               # el más pesado y por orden de peso: «12 kg» va detrás de «7 kg»
                    math_ = alone and opens in ("max", "min") and after[:1] == ")" or kind != "algo" and any(a <= m.start() < b for a, b in orders) and (
                        word == "by" or before[-1:] == ",") and bool(re.match(r"(?i),|\)|$|(?:asc|desc|limit|nulls)\b", after))
            if not math_ and not summed:
                continue
            if kind in ("textos", "fechas"):
                some = self._some(names, m)
                units = all(isinstance(v, str) and (lapse(v) or measure(v)) for v in some)
                if units and re.search(r"(?i)\bcase\b", s):    # «CASE WHEN duracion LIKE '%año%' THEN duracion * 12 ELSE duracion END»: ya cuenta con ello
                    got = {v: measure(v) for v in some}
                    mark = _mark([x[0][0] for x in got.values() if x])[0]
                    self.sizes.update({v: _value(x[0], mark) if x else lapse(v)[0] for v, x in got.items()})
                    s = "%ssolo_cifras(%s)%s" % (s[:m.start()], m.group(0), s[m.end():])
                    continue
                if born or not (alone or m.group(1) and fold(m.group(1)) in names) or all(re.fullmatch(r"\d+", str(v)) for v in some):      # (la factura «0009» + 1 es la 10)
                    continue
                raise Bad("«%s» %s: con eso no se puede hacer esa cuenta. %s" % (
                    m.group(2), "son fechas" if kind == "fechas" else "lleva unidades distintas (%s)" % ", ".join("«%s»" % v for v in some[:3]) if units
                    else "son textos, no cifras (%s)" % ", ".join("«%s»" % str(v)[:30] for v in some[:3]),
                    "Para sumar días usa date(fecha, '+30 days'), y para los que hay entre dos, julianday(a) - julianday(b)." if kind == "fechas" else "Pásalas a la misma con CASE WHEN %s LIKE '%%…%%' THEN %s * … END." % (m.group(2), m.group(2)) if units else "Usa otra columna, o COUNT si quieres contarlos."))
            note, some = "", [v for v in self._some(names, m) if isinstance(v, str)]
            if kind == "horas":
                note = "Las horas («8:30») cuentan en horas con decimales: 8:30 son 8,5. Si una resta sale negativa, es que pasó de medianoche: súmale 24."
            elif kind == "medidas":
                sure = _mark([x[0][0] for v in some for x in [measure(v)] if x])[1]
                note = "«%s» lleva la unidad escrita («%s»): en las cuentas entra solo la cifra%s." % (m.group(2), some[0], "" if sure else ", y no está claro si el punto o la coma separan miles o decimales: díselo al usuario")
            elif kind == "algo":
                left = [v for v in some if v not in self.sizes]
                if left and not any(all("«%s»" % v[:30] in n for v in left[:6]) for n in self.notes):
                    note = "En «%s» hay celdas que no son cifras y esas filas no entran en la cuenta: %s%s. Díselo al usuario; si ahí es que no hay nada, repítela con COALESCE(%s, 0)." % (
                        m.group(2), ", ".join("«%s»" % v[:30] for v in left[:6]), "…" if len(left) > 6 else "", m.group(2))
            self.notes += [note] if note and note not in self.notes else []
            s = "%s%s(%s)%s" % (s[:m.start()], {"horas": "en_horas", "plazos": "del_plazo"}.get(kind, "solo_cifras"), m.group(0), s[m.end():])
        return s

    def _some(self, names, m):
        """Los valores distintos de una columna."""
        c = fold(m.group(2))
        for n in [names[fold(m.group(1))]] if m.group(1) and fold(m.group(1)) in names else names.values():
            t = self.tables[n]
            if c in t["cols"]:
                if c not in t.setdefault("some", {}):
                    k = t["cols"].index(c)
                    t["some"][c] = list(dict.fromkeys(r[k] for r in t["rows"] if r[k] not in (None, "")))
                return t["some"][c]
        return []

    def values(self, sql):
        """Qué hay en las columnas que una consulta compara con un texto: ["estado: (en blanco) 28, Corrección 3"]."""
        out, names = [], self.used(sql)
        for c in dict.fromkeys(fold(m) for m in re.findall(r"(\w+)\s*\)?\s*(?:=|!=|<>|(?:NOT\s+)?(?:IN\s*\(|LIKE)|IS(?:\s+NOT)?)\s*'", sql, re.I)):
            for n in names:
                t = self.tables[n]
                if c in t["cols"] and not t["long"]:
                    count, k = {}, t["cols"].index(c)
                    for r in t["rows"]:
                        v = "(en blanco)" if r[k] in (None, "") else str(r[k])[:40]
                        count[v] = count.get(v, 0) + 1
                    top = sorted(count.items(), key=lambda x: -x[1])
                    out.append("%s.%s: %s%s" % (n, c, ", ".join("%s (%d)" % x for x in top[:8]), " y %d más" % (len(top) - 8) if len(top) > 8 else ""))
                    break
        return out[:6]

    def used(self, sql):
        """Las tablas que nombra una consulta (de una puesta a lo largo, también la original: es la que tiene cada nombre una vez)."""
        words = set(re.findall(r"\w+", fold(re.sub(r"'[^']*'", " ", sql))))
        return [n for n in self.tables if n in words or n + "_filas" in words]

    def _texts(self):
        """{(tabla, columna): ({nombre doblado: nombre}, cuántos hay)} de las columnas de textos."""
        out = {}
        for n, t in self.tables.items():
            for k, c in enumerate(t["cols"]):
                vals = [r[k] for r in t["rows"] if isinstance(r[k], str) and r[k].strip()]
                if vals and len(vals) >= 0.8 * sum(r[k] is not None for r in t["rows"]):
                    out[n, c] = ({fold(v): v for v in vals}, len(vals))
        return out

    def level(self):
        """Escribe los nombres de una tabla como en la que tiene la lista («panes franceses» → «Pan francés»): si no, al cruzarlas no casan. Los
        archivos no se tocan. Solo cuando no hay duda: el mismo nombre en singular o plural, y uno solo en la lista."""
        sets = self._texts()
        for (a, ca), (va, _) in list(sets.items()):
            for (b, cb), (vb, nb) in list(sets.items()):
                if a.removesuffix("_filas") == b.removesuffix("_filas") or len(vb) < nb or not 2 <= len(vb) <= 5000 or len(va) > 5000 or self.tables[b]["long"]:
                    continue
                left = [x for x in va if x not in vb]
                if not left or len(va) - len(left) == len(vb) or _PEOPLE.search(ca.replace("_", " ")) or _PEOPLE.search(cb.replace("_", " ")):      # todos casan, o son
                    continue                                    # personas: «Ángeles Ruiz» no es el plural de «Ángel Ruiz»
                if self.stop is not None and self.stop.is_set():
                    return
                start = lambda x: tuple(w[0] for w in _words(x))        # singular y plural empiezan igual: así no se compara cada uno con todos
                by = {}
                for y in vb:
                    by.setdefault(start(y), []).append(y)
                new = {}
                for x in left:
                    got = [y for y in by.get(start(x), ()) if same(x, y)]
                    if len(got) == 1:
                        new[x] = vb[got[0]]
                both = len(va) - len(left) + len(new)
                if not new or both < 0.5 * min(len(va), len(vb)) or both < 2 and not plural(ca, cb):
                    continue
                k, t = self.tables[a]["cols"].index(ca), self.tables[a]
                was = [va[x] for x in new]
                t["rows"][:] = [[new.get(fold(v), v) if i == k and isinstance(v, str) else v for i, v in enumerate(r)] for r in t["rows"]]
                self.db.executemany('UPDATE "%s" SET "%s" = ? WHERE "%s" = ?' % (a, ca, ca), [(y, va[x]) for x, y in new.items()])
                vals = [r[k] for r in t["rows"] if isinstance(r[k], str) and r[k].strip()]
                va = {fold(v): v for v in vals}
                sets[a, ca] = (va, len(vals))
                if not t["long"]:
                    self.notes.append("Para poder cruzarlas, en %s los nombres de «%s» van como en %s (los archivos no se tocan): %s%s." % (
                        a, ca, b, "; ".join("%s → %s" % (w, new[fold(w)]) for w in was[:8]), "; …" if len(was) > 8 else ""))

    def christen(self):
        """Una tabla puesta a lo largo tiene las cabeceras en «columna». Si son los ingredientes del inventario, se llama «ingrediente», que es como la busca
        cualquiera."""
        sets = self._texts()
        for n, t in self.tables.items():
            mine = sets.get((n, "columna"), ({}, 0))[0] if t["long"] else {}
            near = [(len(mine.keys() & v.keys()), c, b) for (b, c), (v, _) in sets.items() if mine and not self.tables[b]["long"] and self.tables[b]["from"].split(" › ")[0] != t["from"].split(" › ")[0]
                    and len(mine.keys() & v.keys()) >= max(2, 0.6 * min(len(mine), len(v)))]
            name = max(near)[1] if near else ""
            if name and name not in t["cols"]:
                k = t["cols"].index("columna")
                self.db.execute('ALTER TABLE "%s" RENAME COLUMN "columna" TO "%s"' % (n, name))
                t["cols"][k], t["was"], t["kin"] = name, name, [b for _, _, b in near]
                t["heads"] = t["heads"][:k] + [self.titles.get(name, name)] + t["heads"][k + 1:]

    def lost(self, sql):
        """Las tablas a las que les falta casi todo lo de otra y que un JOIN usa como si lo tuvieran: con ellas desaparecen las demás filas. Solo cuentan
        las columnas que las unen: la «cantidad» del inventario y la de los pedidos se llaman igual y no tienen que ver, y con un «usa LEFT JOIN» por
        ellas un modelo pequeño estuvo dos horas dando vueltas a una consulta a la que le faltaba otra cosa."""
        flat = fold(re.sub(r"'[^']*'", " ", sql))
        joins = [(m.group(2), m.group(3) or "") for m in re.finditer(r"(\bleft\s+|\bouter\s+)?\bjoin\s+(\w+)(?:\s+(?:as\s+)?(?!on\b|using\b)\w+)?(?:\s+using\s*\(\s*(\w+)\s*\))?", flat) if not m.group(1)]
        names, inner, out = self._names(flat), {b for b, _ in joins if b in self.tables}, []
        pairs = [(names.get(a), ca, names.get(b), cb) for a, ca, b, cb in re.findall(r"(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)", flat)]
        pairs += [(a, c, b, c) for b, c in joins if c for a in self.used(sql)]
        for a, ca, b, cb in pairs + [x[2:] + x[:2] for x in pairs]:
            if b in inner and a in self.tables and a != b and ca in self.tables[a]["cols"] and cb in self.tables[b]["cols"]:
                va, vb = ({fold(r[t["cols"].index(c)]) for r in t["rows"] if r[t["cols"].index(c)] not in (None, "")} for t, c in ((self.tables[a], ca), (self.tables[b], cb)))
                if len(va) > 2 and len(va & vb) < 0.5 * len(va) and len(vb) < len(va):
                    out.append("%s solo tiene %d de los %d «%s» de %s: con JOIN se pierden los demás. Usa LEFT JOIN." % (b, len(va & vb), len(va), ca, a))
        return list(dict.fromkeys(out))

    def misjudged(self, sql, again=False):
        """En una tabla sacada de documentos (revision.py), los que otro corrige, repite o cancela y esta consulta cuenta, y los buenos que se deja: con
        «cancelado = 'no'» no entra ninguno de los que no dicen nada, que son casi todos. Se ve quitando cada uno y repitiendo la consulta.
        Devuelve [(¿está mal?, qué pasa, la consulta corregida si se sabe cómo)]."""
        from .revision import yes_no
        A, V, D = (ident(x) for x in (tr("Archivo"), tr("Vigente"), tr("Por comprobar")))
        flat = fold(re.sub(r"'[^']*'", " ", sql))
        said = lambda c: re.search(r"\b%s\b" % c, flat)
        adds = re.search(r"\b(?:sum|count|avg|total|group_concat)\s*\(", re.sub(r"\bcount\s*\(\s*(?:distinct\s+)?(?:\w+\.)?%s\s*\)" % A, " ", flat))      # (contar los archivos que han llegado no es sumar pedidos)
        out, soft, day, aside, until = [], [], None, None, time.time() + 4
        kept = re.sub(r"(?i)\bnot\s*(?:\((?:[^()']|'(?:[^']|'')*'|\((?:[^()']|'(?:[^']|'')*')*\))*\)|(?:\w+\.)?\w+\s*=+\s*'(?:[^']|'')*')", " ", sql)      # («NOT (archivo = 'a.eml' AND …)» quita uno: no pide justo ese)
        for n in self.used(sql):
            t = self.tables[n]
            cols = t["cols"]
            if not t["from"] or A not in cols or D not in cols or len(t["rows"]) < 2:
                continue
            many = len(t["rows"]) > 3000                        # uno a uno tardaría demasiado: se mira de una vez
            both = [x for x in (n, n + "_filas") if x in self.tables and A in self.tables[x]["cols"]]
            info = {}
            for r in t["rows"]:
                info.setdefault(str(r[cols.index(A)]), r)
            why = {f: str(r[cols.index(V)]).split(":", 1)[-1].strip() for f, r in info.items() if yes_no(str(r[cols.index(V)]).split(":")[0]) == "no"} if V in cols else {}
            asked = re.findall(r"(?i)\b%s\s*(==?|like\b|in\s*\()\s*('(?:[^']|'')*'(?:\s*,\s*'(?:[^']|'')*')*)" % A, kept)      # «WHERE archivo = 'a.eml'»: quiere justo ese (con <> o NOT, no)
            asked = [re.escape(fold(x)).replace("%", ".*").replace("_", ".") if op.lower() == "like" else r"(?:.*[/\\])?" + re.escape(fold(x)) for op, xs in asked for x in re.findall(r"'((?:[^']|'')*)'", xs)]
            named = {f for f in info if any(re.fullmatch(x, fold(y), re.S) for x in asked for y in (f, os.path.basename(f)))}
            why = {f: w for f, w in why.items() if f not in named}
            # las condiciones sobre columnas de sí o no: «cancelado = 'no'», «p.cancelado IS NULL», «COALESCE(cancelado, '') <> 'sí'»
            asks = {}
            for m in re.finditer(r"(?i)(?:\b(?:coalesce|ifnull|lower|trim)\s*\(\s*)*(\w+\.)?\b(\w+)\b(?:\s*,\s*'[^']*')?\s*\)*\s*(?:=+|<>|!=|\bis(?:\s+not)?\b|\b(?:not\s+)?like\b)\s*(?:null\b|'[^']*')", sql):
                c = fold(m.group(2))
                if c in cols and c not in (A, V, D):
                    asks.setdefault(c, []).append((m.group(0), m.group(1) or ""))
            plain = {c: {yes_no(r[cols.index(c)]) for r in t["rows"] if r[cols.index(c)] not in (None, "")} for c in asks}
            void = {c for c, xs in asks.items() if _VOID.search(c.replace("_", " ")) or _STATE.search(c.replace("_", " ")) and any(_VOID.search(fold(x)) for x, _ in xs)}      # (o «estado <> 'Corrección'»)
            asks = {c: xs for c, xs in asks.items() if c in void or plain[c] and None not in plain[c]}
            try:
                base = self._bag(sql)

                def moves(change, *with_):
                    """¿Cambia el resultado si se cambia esto en la tabla?"""
                    self.db.execute("SAVEPOINT prueba")
                    try:
                        for x in both:
                            self.db.execute(change % x, with_)
                        return self._bag(sql) != base
                    finally:
                        self.db.execute("ROLLBACK TO prueba")
                        self.db.execute("RELEASE prueba")
                # (si pide justo los cancelados, o los nombra, sabe lo que hace)
                meant = said(V) and not again or any(c in void and re.search(r"(?i)(?:[^<>!]=+|(?<!not )like)\s*'[^']*'$", x) and (yes_no(x.rsplit("'", 2)[1]) == "sí" or _VOID.search(fold(x.rsplit("'", 2)[1]))) for c, xs in asks.items() for x, _ in xs)
                extra = [] if meant or not adds and (said(A) or said(D)) else [f for f in why if not many and time.time() < until and moves('DELETE FROM "%%s" WHERE "%s" = ?' % A, f)]
                if why and not extra and not meant and (adds or not (said(A) or said(D))) and (many or time.time() >= until):
                    new = self._only(sql, n, A, "%s = '%s'" % (V, tr("sí")))
                    extra = list(why) if new != sql and self._bag(new) != base else []
                good, short, vague = {f for f in info if f not in why and any(os.path.basename(f) in w for w in why.values())}, {}, {}
                gone = 'DELETE FROM "%%s" WHERE "%s" = ?' % A
                late = self._other_day(cols, info, why) if not named else None                 # los de otro día, si la consulta no mira el día
                seen = re.search(r"\b(?:%s|%s)\b|(?:\bselect\s+(?:distinct\s+)?|,\s*)(?:\w+\s*\.\s*)?\*" % (A, D), re.split(r"\bfrom\b", flat)[0])
                if late and not adds and (late[0] not in self.due or seen or said(late[0])):       # (en una lista, solo si el encargo es de un día y no se vería cuáles son de otro)
                    late = None
                mark = self._marked(cols, info, why) if not late and not named and (adds or not seen) else None      # lo mismo, contestado con un sí o un no
                if mark and not said(mark[0]) and not any(said(c) for c in self.due if c in cols):
                    if many:
                        new = self._only(sql, n, A, mark[1])
                        mark[2][:] = mark[2] if new != sql and self._bag(new) != base else []
                    else:
                        mark[2][:] = [f for f in mark[2] if time.time() < until + 1 and moves(gone, f)]
                    aside = mark if mark[2] else None
                until = max(until, time.time() + 1) if not many else 0
                for k, c in enumerate(cols):                            # «es_para_manana = 'sí'» deja fuera, sin decirlo, el pedido que no contesta
                    if c in self.flags and said(c) and not many:
                        top = [str(r[k]) for f, r in info.items() if f not in why and r[k] not in (None, "")]
                        put = 'UPDATE "%%s" SET "%s" = ? WHERE "%s" = ?' % (c, A)
                        mute = [f for f, r in info.items() if f not in why and r[k] in (None, "") and time.time() < until and moves(put, max(set(top), key=top.count), f)] if top else []
                        if mute:
                            soft.append((False, "no entran %s, que no contestan a «%s»: díselo al usuario y pregúntale si son de este encargo." % (", ".join(mute[:12]), self.title(c)), ""))
                if late and late[0] in self.due and said(late[0]):       # y los que no dicen para cuándo son, si por eso no entran
                    put = 'UPDATE "%%s" SET "%s" = ? WHERE "%s" = ?' % (late[0], A)
                    mute = [f for f, r in info.items() if f not in why and not is_date(r[cols.index(late[0])]) and time.time() < until and moves(put, late[1], f)]
                    if mute:
                        soft.append((False, "no entran %s, que no dicen para qué día son: pregúntaselo al usuario." % ", ".join(mute[:12]), ""))
                if late and not said(late[0]):
                    if many:
                        new = self._only(sql, n, A, "%s = '%s'" % (late[0], late[1]))
                        late[2][:] = late[2] if new != sql and self._bag(new) != base else []
                    else:
                        late[2][:] = [f for f in late[2] if time.time() < until and moves(gone, f)]
                    if late[2] and late[0] in self.due:                 # (el encargo es de un día y esa columna es la de la entrega)
                        blank = [f for f, r in info.items() if f not in why and not is_date(r[cols.index(late[0])])]
                        day = late + [blank if many else [f for f in blank if time.time() < until + 1 and moves(gone, f)]]
                    elif late[2]:
                        soft.append((False, "cuenta también los que son para otro día (%s), y casi todos son para el %s. Si el usuario solo quiere ese día, añade %s = '%s'." % (", ".join(late[2][:12]), late[1], late[0], late[1]), ""))
                for c, conds in asks.items():
                    k, about, flag = cols.index(c), bool(why) and c in void, None not in plain[c]        # («para mañana = 'no'» no habla de si vale)
                    put = 'UPDATE "%%s" SET "%s" = ? WHERE "%s" = ?' % (c, A)
                    for f, r in info.items():
                        if f in why or time.time() > until or not (flag and r[k] in (None, "") or about and f in good):
                            continue
                        if (flag and moves(put, tr("no"), f) or r[k] not in (None, "") and moves(put, None, f)) and not moves(gone, f):     # diciendo que no, entraría
                            (short if about else vague).setdefault(c, []).append(f)
            except Bad:
                continue
            says = lambda c: "» y «".join(dict.fromkeys(text for text, _ in asks[c]))
            some = lambda fs: ", ".join(fs[:12]) + (" y %d más" % (len(fs) - 12) if len(fs) > 12 else "")
            fix, told, bits = sql, [], []
            if extra or short:
                bits = ["cuenta documentos que no valen (%s)" % "; ".join("%s: %s" % (f, why[f]) for f in extra[:12])] if extra else []
                bits += ["con «%s» se quedan fuera los que sí valen (%s): los documentos no lo dicen (casilla en blanco), o dicen que sí porque son los que corrigen a otro" % (says(c), some(fs)) for c, fs in short.items()]
                new = self._only(sql, n, A, "%s = '%s'" % (V, tr("sí"))) if extra else sql
                for text, alias in (x for c in short for x in asks[c]):                     # «cancelado = 'no'» quería decir esto
                    if text.count("(") == text.count(")"):
                        new = new.replace(text, "%s%s = '%s'" % (alias, V, tr("sí")))
                if new != sql:
                    fix = new
                    told += ((["he cambiado «%s» por «%s = '%s'»: con lo otro se quedaban fuera estos, que sí valen (%s)" % (
                        "» y «".join(map(says, short)), V, tr("sí"), some(list(dict.fromkeys(f for fs in short.values() for f in fs))))] if short else []) + (
                        ["he quitado los que no valen (%s)" % "; ".join("%s: %s" % (f, why[f]) for f in extra[:12])] if extra else []))
            if day:
                mute = day[3]                                   # (los que no dicen su día no se van en silencio)
                fix = self._only(fix, n, A, "COALESCE(date(%s || ' 00:00'), '%s') = '%s'" % (day[0], day[1], day[1]) if mute else "%s = '%s'" % (day[0], day[1]))
                told.append("he dejado solo los del %s, que es para cuando son casi todos y el encargo es de un día (fuera quedan %s%s)" % (
                    day[1], ", ".join(day[2][:12]), "; entran %s, que no dicen para qué día son: pregúntaselo al usuario" % ", ".join(mute[:12]) if mute else ""))
            if aside:
                fix = self._only(fix, n, A, aside[1])
                told.append("he dejado solo los del encargo, que son los que tienen «%s» = '%s', como casi todos (fuera quedan %s)" % (aside[0], aside[3], ", ".join(aside[2][:12])))
            if fix != sql and not again and (told or not bits):         # se arregla y se dice: pedírselo al modelo era otra vuelta entera, y a veces no lo hacía
                rest = self.misjudged(fix, True)
                if not any(x[0] for x in rest):
                    return [(False, "; y ".join(told) + ".", fix)] + list(dict.fromkeys(soft + rest))
            if day:
                soft.append((True, "ojo: cuenta también los que son para otro día (%s), y casi todos son para el %s. El encargo es de un día: añade %s = '%s'." % (", ".join(day[2][:12]), day[1], day[0], day[1]), ""))
            if aside:
                soft.append((True, "ojo: cuenta también los que no son de este encargo (%s), que no tienen «%s» = '%s' como casi todos. Añade %s." % (", ".join(aside[2][:12]), aside[0], aside[3], aside[1]), ""))
            if bits:
                out.append((True, "ojo: %s. %s %s = '%s', y repite la consulta." % ("; y ".join(bits), "Cambia esa condición por" if short else "Añade", V, tr("sí")), ""))
            if not out:
                out += [(False, "con «%s» no entran %s, que tienen «%s» en blanco porque no lo dicen. Si también cuentan, pon %s <> '%s'." % (says(c), some(fs), c, c, tr("sí")), "") for c, fs in vague.items()]
            break
        return out + soft

    @staticmethod
    def _other_day(cols, info, why):
        """[columna, el día de casi todos los documentos, [los que son para otro]] si hay una columna de fecha, y solo una, en la que casi todos coinciden."""
        from .revision import _DELIVERY, _NOT_THE_DAY
        found = []
        for k, c in enumerate(cols):
            if _NOT_THE_DAY.search(c.replace("_", " ")) and not _DELIVERY.search(c.replace("_", " ")):      # el vencimiento o la fecha de la factura no dicen para qué día es
                continue
            every = {f: r[k] for f, r in info.items() if f not in why and r[k] not in (None, "")}
            got = {f: v for f, v in every.items() if is_date(v)}
            if len(got) > 2 and len(got) >= 0.8 * len(every):   # (alguno puede decir «cuanto antes»)
                days = list(got.values())
                top = max(set(days), key=days.count)
                found.append([c, top, [f for f, v in got.items() if v != top]] if days.count(top) >= 0.6 * len(days) else None)
        due = [x for x in found if x and x[0] == ident(tr("Para cuándo"))]      # (si además está cuándo se hizo el pedido, manda esta)
        return due[0] if due else found[0] if len(found) == 1 else None

    def _marked(self, cols, info, why):
        """[columna, la condición, los documentos que quedan fuera, lo que contestan casi todos] con la columna de sí o no que dice si es del día del encargo.
        Vale lo que contestan casi todos: «¿es para mañana?» y «¿es para otro día?» se contestan al revés."""
        from .revision import yes_no
        found = []
        for k, c in enumerate(cols):
            got = {f: r[k] for f, r in info.items() if f not in why and r[k] not in (None, "")} if c in self.flags else {}
            says = {f: yes_no(v) for f, v in got.items()}
            if len(got) > 2 and None not in says.values():
                top = max(("sí", "no"), key=list(says.values()).count)
                rest = [f for f, v in says.items() if v != top]
                shown = {v: str(got[f]) for f, v in says.items()}
                if len(rest) <= 0.4 * len(got):
                    found.append([c, "COALESCE(%s, '') <> '%s'" % (c, shown["no" if top == "sí" else "sí"].replace("'", "''")) if rest else "", rest, shown[top]])
        return found[0] if len(found) == 1 else None

    @staticmethod
    def _only(sql, n, A, cond):
        """La consulta, con solo los documentos de la tabla n que cumplen algo: «FROM productos p» pasa a «FROM (SELECT * FROM productos WHERE vigente = 'sí') AS p»."""
        def one(m):
            t = fold(m.group(2))
            if t not in (n, n + "_filas"):
                return m.group(0)
            only = cond if t == n else "%s IN (SELECT %s FROM %s WHERE %s)" % (A, A, n, cond)
            return "%s (SELECT * FROM %s WHERE %s) AS %s" % (m.group(1), t, only, m.group(3) or t)
        bits = re.split(r"('(?:[^']|'')*')", sql)               # (lo que va entre comillas no se toca)
        bits[::2] = [re.sub(r"(?i)\b(from|join)\s+[\"`\[]?(\w+)[\"`\]]?(?:\s+(?:as\s+)?(?!(?:on|where|join|left|right|full|inner|outer|cross|natural|group|order|using|limit|having|union|intersect|except)\b)(\w+))?", one, x) for x in bits[::2]]
        return "".join(bits)

    def unmultiplied(self, sql):
        """[(lo que suma, por qué hay que multiplicarlo, aviso, ¿seguro?)] si suma lo que lleva una unidad (el precio, los gramos de una receta) y cruza la
        tabla que dice cuántas hay sin usarla. Seguro, solo con una receta o una lista de precios: el alquiler de un piso no se multiplica por sus habitaciones."""
        s = re.sub(r"'(?:[^']|'')*'", " ", self._ready(sql, True)[0])
        names, out = self._names(s), []
        for m in re.finditer(r'(?i)\bsum\s*\(\s*(?:(\w+)\.)?"?(\w+)"?\s*\)', s):
            one, col = "%s%s" % (m.group(1) + "." if m.group(1) else "", m.group(2)), fold(m.group(2))
            mine = names.get(m.group(1)) or next((n for n in names.values() if col in self.tables[n]["cols"]), "")
            t = self.tables.get(mine)
            if not t or not (t.get("long") and not self._by_time(t) or _PER_UNIT.search(col.replace("_", " "))) or any(_HOW_MANY.search(c.replace("_", " ")) for c in t["cols"]):
                continue                                        # (con su propia cantidad al lado, lo que lleva cada uno ya se sabe)
            about = " ".join([mine] + t["heads"][:1]).replace("_", " ")
            recipe = bool(t.get("long")) and bool(_RECIPE.search(fold(about)) or any(_STOCK.search(x.replace("_", " ")) or _RECIPE.search(x) for x in t.get("kin") or ()))
            if t.get("long") and not recipe:                    # un presupuesto por departamentos, las horas de cada proyecto
                continue
            whole = bool(_WHOLE_SUM.search(col.replace("_", " ")))        # «Precio total», «Precio mensual»: ya es el importe entero, o el de un mes
            sure = recipe or not whole and bool(_PER_UNIT.search(mine.replace("_", " ")) or re.search(r"unidad|unit|kilo|\bkg\b|stuck|pieza", col.replace("_", " ")))
            for n in dict.fromkeys(names.values()):
                t = self.tables[n]
                if _STOCK.search(n.replace("_", " ")):
                    continue
                nums = [c for k, c in enumerate(t["cols"]) if _HOW_MANY.search(c.replace("_", " ")) and any(isinstance(r[k], (int, float)) for r in t["rows"])
                        and all(r[k] is None or isinstance(r[k], (int, float)) for r in t["rows"])] if n != mine else []
                alias = [a for a, x in names.items() if x == n]
                if len(nums) == 1 and not re.search(r'(?i)(?:(?<![\w."])|\b(?:%s)\.)"?%s\b' % ("|".join(map(re.escape, alias)), nums[0]), s):
                    fine = recipe or not whole and (sure and not re.search(r"\b(?:de|of|di|du|do|da|von)\b", nums[0].replace("_", " ")) or self._lines(s, names, mine, n))      # («Cantidad de visitas» no es cuántas se cobran)
                    out.append((one, "%s.%s" % (alias[-1], nums[0]), ("«%s» es lo de una sola unidad, y no has usado «%s» de %s, que dice cuántas son. Repítela multiplicando: SUM(%s * %s.%s)." if fine else
                                "si «%s» es lo de una sola unidad, falta multiplicarlo por «%s» de %s: SUM(%s * %s.%s). Si ya es el importe entero, está bien así.") % (one, nums[0], n, one, alias[-1], nums[0]), fine))
                    break
        return list(dict.fromkeys(out))

    def only_counted(self, sql):
        """[aviso] si llama «unidades» a contar renglones (COUNT(*), SUM(1)) y la tabla dice cuántas hay: «120 panes franceses» es un renglón."""
        s, out = re.sub(r"'(?:[^']|'')*'", " ", self._ready(sql, True)[0]), []
        names = self._names(s)
        for m in re.finditer(r'(?i)\b(?:count\s*\(\s*(?:\*|(?:\w+\.)?"?\w+"?)\s*\)|sum\s*\(\s*1\s*\))\s+(?:as\s+)?"?(\w+)"?', s):
            name, by = fold(m.group(1)).replace("_", " "), re.search(r"(?i)\bgroup\s+by\s+(.+)", s)
            by = re.search(r"(?i)\bselect\s+(?:distinct\s+)?([^,]+)", s) if by and re.match(r"1\b", by.group(1)) else by
            if not _UNITS_NAME.fullmatch(name) or not re.search(r"unidad|units|piezas|pieces|unites|stuck|pezzi|unita|pecas", name) and not (by and re.search(
                    r"(?<![^\W_])(?:producto?s?|articul|item|artigo|produit|artikel|produkt|prodott|商品|产品)", fold(by.group(1)))):
                continue                                        # («cantidad» de pedidos por estado sí es contar renglones)
            nums = [(a, n, c) for a, n in names.items() if n in self.tables and not _STOCK.search(n.replace("_", " ")) for k, c in enumerate(self.tables[n]["cols"])
                    if _UNITS_NAME.fullmatch(c.replace("_", " ")) and any(isinstance(r[k], (int, float)) for r in self.tables[n]["rows"])]
            if len({x[1:] for x in nums}) == 1:
                out.append("«%s» cuenta renglones, no unidades: cuántas son lo dice «%s» de %s. Repítela con SUM(%s)." % (self.title(m.group(1)), nums[0][2], nums[0][1], nums[0][2]))
        return list(dict.fromkeys(out))

    def _lines(self, s, names, price, many):
        """¿Es una tabla de renglones cruzada con una lista de precios? En la lista cada cosa sale una vez, y en los renglones se repite."""
        for a, ca, b, cb in re.findall(r"(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)", s):
            for x, cx, y, cy in ((a, ca, b, cb), (b, cb, a, ca)):
                if names.get(x) == price and names.get(y) == many and fold(cx) in self.tables[price]["cols"] and fold(cy) in self.tables[many]["cols"]:
                    vals = [[fold(r[t["cols"].index(fold(c))]) for r in t["rows"] if r[t["cols"].index(fold(c))] not in (None, "")] for t, c in ((self.tables[price], cx), (self.tables[many], cy))]
                    return len(set(vals[0])) == len(vals[0]) and len(set(vals[1])) < len(vals[1])
        return False

    def multiplied(self, sql):
        """(la consulta con lo que le faltaba multiplicar, qué se ha cambiado), o None. Avisarle no bastaba: contestó «no hace falta comprar nada»."""
        new, said = sql, []
        for one, by, _, sure in self.unmultiplied(sql):
            if not sure:
                continue
            more = re.sub(r'(?i)\bsum\s*\(\s*%s\s*\)' % re.escape(one).replace(r"\.", r"\s*\.\s*"), lambda m: "SUM(%s * %s)" % (one, by), new)
            if more != new:
                new = more
                said.append("«%s» es lo de una sola unidad: he multiplicado por «%s», que dice cuántas son" % (one, by))
        return (new, said) if said else None

    def lacking(self, sql):
        """«… HAVING SUM(r.valor * p.cantidad) > i.cantidad» dice qué no alcanza, pero no cuánto falta, y el modelo lo restaba a ojo. (La misma consulta con esa
        resta, el nombre de la columna nueva), o None."""
        p = _Parts(sql)
        if not p.ok or p.distinct or "-" in p.s[slice(*p.seg["select"])]:
            return None
        sql, a, b = p.sql, *p.seg["select"]
        adds, names = bool(_ADDS.search(p.s[a:b])), self._names(fold(p.s))
        for got in (p.versus(*x) for seg in ("where", "having") for x in p.ands(seg)):
            if not got:
                continue
            left, sign, right, null = got
            need, have = (left, right) if sign[0] == ">" else (right, left)
            t, col = self._stocked(have, names)
            if t and re.search(r"[^\W\d]", need) and (self._each(p.text("group"), p.s, names, t, p.named) if "group" in p.seg else not adds):
                need, new = p.named.get(fold(need), need), ident(tr("Falta"))
                k = next((k for k, c in enumerate(self.tables[t]["cols"]) if _MEASURE.fullmatch(c.replace("_", " ")) and any(isinstance(r[k], str) for r in self.tables[t]["rows"])), -1)
                who = next((x for x, n in names.items() if n == t and x != t), t)
                more = ', %s.%s' % (who, self.tables[t]["cols"][k]) if k >= 0 and not re.search(r"(?i)\b%s\b" % self.tables[t]["cols"][k], p.s[a:b]) else ""
                self.titles.setdefault(new, tr("Falta"))
                return "%s, (%s) - %s AS %s%s %s" % (sql[:b].rstrip(), need, "COALESCE(%s, 0)" % have if null else "(%s)" % have, new, more, sql[b:]), tr("Falta")
        return None

    def _stocked(self, ref, names, other=False):
        """(tabla, columna) si eso es lo que hay de cada cosa en el inventario (o, con other, cualquier cifra de otra tabla: un presupuesto); si no, ("", "")."""
        h = re.fullmatch(r'(?i)\s*(?:(?:coalesce|ifnull|max|min)\s*\(\s*)?(?:"?(\w+)"?\s*\.\s*)?"?(\w+)"?\s*(?:,\s*0\s*)?\)?\s*', ref)
        col = fold(h.group(2)) if h else ""
        t = names.get(fold(h.group(1) or "")) or next((n for n in dict.fromkeys(names.values()) if col in self.tables[n]["cols"]), "") if h else ""
        return (t, col) if t and col in self.tables[t]["cols"] and (other or _STOCK.search(t.replace("_", " "))) and self._figure_col(t, col) else ("", "")

    @staticmethod
    def after(sql, real=()):
        """La consulta con lo que mira una suma puesto en HAVING, que es donde SQL lo admite: «WHERE necesario > i.cantidad», con SUM(…) AS necesario.
        real: las columnas que hay; «MIN(precio) AS precio … WHERE precio > 0» ya habla de la columna, y está bien."""
        p = _Parts(sql)
        if not p.ok or "group" not in p.seg or "where" not in p.seg:
            return sql
        added = [n for n, x in p.named.items() if n not in real and any(not _Parts("SELECT %s FROM x" % x).bare(7 + m.start()) for m in _ADDS.finditer(x))]
        late, stay = [], []
        for a, b in p.ands("where"):
            x = p.s[a:b]
            sums = [m for m in _ADDS.finditer(x) if not p.bare(a + m.start()) and not re.search(r"(?i)\(\s*select\b", x[:m.start()])] or any(re.search(r"(?<![\w.])%s(?![\w.(])" % re.escape(n), fold(x)) for n in added)
            (late if sums else stay).append(p.sql[a:b].strip())
        if not late:
            return sql
        late = ["(%s)" % x if re.search(r"(?i)\bor\b", x) and len(late) + len(stay) == 1 else x for x in late]
        a, b, (_, g) = p.at["where"], p.seg["where"][1], p.seg["group"]
        head = p.sql[:a] + ("WHERE %s " % " AND ".join(stay) if stay else "") + p.sql[b:g].rstrip()
        if "having" in p.seg:
            h = p.seg["having"]
            return "%s HAVING %s AND (%s) %s" % (head, " AND ".join(late), p.sql[h[0]:h[1]].strip(), p.sql[h[1]:])
        return "%s HAVING %s %s" % (head, " AND ".join(late), p.sql[g:])

    def _one_by_one(self, sql, other=False):
        """Lo que se compara con lo que hay en el inventario renglón a renglón: (partes, nombres, tabla, columna, lo que gasta cada renglón, la clave), o None.
        Con «r.valor * p.unidades > i.cantidad», cada receta por separado siempre alcanza; lo que falta es la suma de todas."""
        p = _Parts(sql)
        names = self._names(fold(p.s)) if p.ok else {}
        if not names or not other and not any(_STOCK.search(n.replace("_", " ")) for n in names.values()):
            return None
        for rx in (r"(?i)(?<![\w.])(?P<x>%s)\s*(?:<=?|>=?|-)\s*(?P<h>%s)" % (_TERM, _HAVE), r"(?i)(?<![\w.])(?P<h>%s)\s*(?:<=?|>=?|-)\s*(?P<x>%s)" % (_HAVE, _TERM)):
            for m in re.finditer(rx, p.s):
                if p.at["from"] < m.start() < p.seg["from"][1] or not p.bare(m.start("x")) or re.search(r"[-+*/]\s*$", p.s[:m.start()]) or re.match(r"\s*[*/(.]", p.s[m.end():]):
                    continue
                t, col = self._stocked(m.group("h"), names, other)
                x = p.sql[m.start("x"):m.end("x")].strip()
                x = p.named.get(fold(x), x)                     # el nombre que le ha dado en el SELECT
                while re.fullmatch(r"\(.*\)", x, re.S) and _close(x, 0) == len(x):
                    x = x[1:-1].strip()
                refs = [self._column(r, names) for r in re.findall(_REF, x)] if re.fullmatch(r"(?i)" + _TERM, x) else []
                if not t or not refs or any(not r[0] or r[0] == t for r in refs):
                    continue
                on = p.s[slice(*p.seg["from"])] + " " + p.s[slice(*p.seg.get("where", (0, 0)))]
                here = next((k for k, n in names.items() if n == t and (k != t or list(names.values()).count(t) == 1)), t)
                for a, ca, b, cb in re.findall(r"(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)", on) + [(here, c, "", c) for c in re.findall(r"(?i)\busing\s*\(\s*(\w+)\s*\)", on)]:
                    for (k, ck), other in (((a, ca), (b, cb)), ((b, cb), (a, ca))):
                        if names.get(fold(k)) == t and self._each("%s.%s" % (k, ck), p.s, names, t, {}):
                            return p, names, t, m.group("h"), x, "%s.%s" % (k, ck), ("%s.%s" % other).lstrip(".")
        return None

    def _column(self, ref, names):
        """(tabla, columna) de «p.cantidad», o de «cantidad» si solo la tiene una."""
        a, c = (re.split(r"\s*\.\s*", ref.replace('"', "")) + [""])[:2] if "." in ref else ("", ref.replace('"', "").strip())
        has = [names[fold(a)]] if fold(a) in names else [] if a else list(dict.fromkeys(names.values()))
        has = [n for n in has if fold(c) in self.tables[n]["cols"]]
        return (has[0], fold(c)) if len(has) == 1 else ("", "")

    def totalled(self, sql):
        """(la consulta comparando la suma con lo que hay, qué se ha cambiado), o None. Sin esto no salía ninguna fila y el modelo decía «no falta nada»."""
        got = self._one_by_one(sql)
        if not got:
            return None
        p, names, t, have, x, key, twin = got
        mine = lambda ref: self._column(ref, names)[0] == t or re.sub(r"\s|\"", "", fold(ref)) in (fold(key), fold(twin))
        if "group" in p.seg:
            if not all(re.fullmatch(_REF, g.strip()) and mine(p.named.get(fold(g.strip()), g)) for g in p.text("group").split(",")) or not self._each(p.text("group"), p.s, names, t, p.named):
                return None
        else:
            left = [r for i, _ in p.items for r in re.findall(_REF, re.sub(self._same_text(x), " ", re.sub(r"'(?:[^']|'')*'", " ", i))) if not re.fullmatch(r"(?i)case|when|then|else|end|and|or|is|not|null|coalesce|ifnull|round|max|min|abs", r)]
            single = len(re.findall(_REF, x)) == 1 and not self.tables[self._column(re.findall(_REF, x)[0], names)[0]].get("long")
            if _ADDS.search(p.s[slice(*p.seg["select"])]) and any(not p.bare(m.start()) for m in _ADDS.finditer(p.s)) or single or not all(mine(r) for r in left):
                return None
        if not self._varies(p, x, key, have):
            return None
        parts, last = [], 0
        for m in re.finditer(self._same_text(x), p.s):          # se suma en todas partes, menos donde ya se sumaba
            if p.bare(m.start()) and not p.at["from"] <= m.start() < p.seg["from"][1] and not re.search(r"[*/]\s*$", p.s[:m.start()]):
                parts += [p.sql[last:m.start()], "SUM(%s)" % x]
                last = m.end()
        new = "".join(parts) + p.sql[last:]
        if "group" not in p.seg:
            q = _Parts(new)
            i = min([q.at[k] for k in ("having", "window", "order", "limit") if k in q.at] or [len(q.sql)])
            new = re.sub(r"(?i)\A(\s*select)\s+distinct\b", r"\1", "%s GROUP BY %s %s" % (q.sql[:i].rstrip(), key, q.sql[i:]))
        return self.after(new), ["comparabas cada renglón por separado con lo que hay («%s»), y así parece que siempre alcanza: he comparado la suma de todos" % re.sub(r"(?i)^(?:coalesce|ifnull)\s*\(\s*|\s*,\s*0\s*\)$", "", have)]

    @staticmethod
    def _same_text(x):
        """Un patrón para encontrar la misma cuenta, aunque cambien los espacios."""
        return r'(?i)(?<![\w."])%s(?![\w"(]|\s*[.*/])' % r"\s*".join(re.escape(k) for k in re.findall(r'"?\w+"?(?:\.\d+)?|[^\w\s]', x))

    def _varies(self, p, x, key, have):
        """¿Hay varios renglones distintos para la misma cosa? Si cada una sale una vez, comparar el renglón ya es comparar el total."""
        rest = [p.sql[a:b].strip() for a, b in p.ands("where") if not re.search(self._same_text(x), p.s[a:b]) and not _ADDS.search(p.s[a:b])
                and not any(re.search(r"(?<![\w.])%s(?![\w.(])" % re.escape(n), fold(p.s[a:b])) and re.search(self._same_text(x), v) for n, v in p.named.items())]
        self._base = "FROM %s%s" % (p.text("from").strip(), " WHERE " + " AND ".join("(%s)" % r for r in rest) if rest else "")
        # (las que no están en la tabla de lo que hay salen todas sin nombre: no son varios renglones de la misma)
        got = self.tried("SELECT MAX(c) FROM (SELECT COUNT(DISTINCT %s) AS c %s GROUP BY %s HAVING %s IS NOT NULL)" % (x, self._base, key, key))
        return bool(got and got[1] and (got[1][0][0] or 0) > 1)

    def unseen(self, sql, rows):
        """Lo que no alcanza sumando todos los renglones y esta consulta, que mira cada uno (o cada receta) por separado, no enseña."""
        got = self._one_by_one(sql)
        if not got:                                             # «GROUP BY producto, ingrediente HAVING SUM(…) > i.cantidad»: también es por separado
            p = _Parts(sql)
            m = re.search(r"(?i)\bsum\s*\(\s*(%s)\s*\)\s*(>=?|-)\s*(%s)" % (_TERM, _HAVE), p.s) if p.ok and "group" in p.seg else None
            got = self._one_by_one(p.sql[:p.seg["select"][0]] + " " + p.sql[m.start(1):m.end(1)] + " - " + m.group(3) + " " + p.sql[p.at["from"]:(p.seg["where"] if "where" in p.seg else p.seg["from"])[1]]) if m else None
        budget = not got
        if budget:                                              # «SUM(g.importe) … WHERE g.importe > d.presupuesto»: ningún gasto suelto pasa, y todos juntos sí
            got = self._one_by_one(sql, True)
            got = got if got and re.search(r"(?i)\bsum\s*\(\s*%s\s*\)" % self._same_text(got[4])[4:], got[0].text("select")) else None
        if not got:
            return ""
        p, names, t, have, x, key, _ = got
        if not self._varies(p, x, key, have):
            return ""
        all_ = self.tried("SELECT %s, SUM(%s), %s %s GROUP BY %s HAVING %s IS NOT NULL AND SUM(%s) > COALESCE(%s, 0)" % (key, x, have, self._base, key, key, x, have))
        said = {fold(c) for r in rows for c in r if isinstance(c, str)}
        short = [r for r in (all_[1] if all_ else []) if fold(r[0]) not in said]
        if budget and short:
            return "compara cada renglón por separado con «%s», no la suma. Sumando los de cada uno, sí pasan: %s. Si es lo que buscas, repítela con HAVING SUM(%s) > %s en vez de esa condición." % (
                have, "; ".join("%s (%s, y el tope es %s)" % (r[0], _round(r[1]), _round(r[2] or 0)) for r in short[:12]), x, have)
        return "compara cada renglón por separado con lo que hay, y así parece que alcanza. Sumando todos los renglones, NO alcanza: %s. Para decir lo que falta, repítela con GROUP BY %s HAVING SUM(%s) > %s." % (
            "; ".join("%s (hacen falta %s y hay %s)" % (r[0], _round(r[1]), _round(r[2] or 0)) for r in short[:12]), key, x, have) if short else ""

    def _within(self, p, x):
        """(el grupo, cuántos, el menor, el mayor) donde esto tiene más valores distintos, o None si en cada grupo es siempre el mismo."""
        by = p.by()
        if not by:
            return None
        got = self.tried("SELECT %s, COUNT(DISTINCT %s) AS c, MIN(%s), MAX(%s) %s GROUP BY %s ORDER BY c DESC LIMIT 1" % (by[0], x, x, x, p.sql[p.at["from"]:p.at["group"]], ", ".join(by)))
        return got[1][0] if got and got[1] and (got[1][0][1] or 0) > 1 else None

    def loose(self, sql):
        """[(qué, (el grupo, cuántos, dos de ellos), ¿son cifras?)]: lo que sale en cada grupo sin sumarlo ni agrupar por ello, si dentro del grupo hay
        varios distintos. SQL enseña uno cualquiera, y parece bueno."""
        p, out = _Parts(sql), []
        if not p.ok or "group" not in p.seg or len(re.findall(r"(?i)\b(?:min|max)\s*\(", p.s[slice(*p.seg["select"])] + p.s[slice(*p.seg.get("having", (0, 0)))])) == 1:
            return out                                          # (con un solo MAX, lo demás es del renglón que lo tiene)
        by, names, until = [fold(x) for x in p.by()], self._names(fold(p.s)), time.time() + 8
        for x, name in p.items:
            q = _Parts("SELECT %s FROM x" % x)
            if not q.ok or fold(x) in by or x.endswith("*") or re.search(r"(?i)\bover\s*\(|\bselect\b", x) or not re.search(r"[^\W\d]", re.sub(r"'(?:[^']|'')*'", " ", x)):
                continue
            some = [x]
            if any(not q.bare(m.start()) for m in _ADDS.finditer(q.s)):      # «SUM(cantidad) * precio»: el precio queda fuera de la suma
                some = [m.group(0) for m in re.finditer(r"(?<![\w.\"])%s(?!\s*[.(\w])" % _REF, q.s[:q.at["from"]]) if q.bare(m.start()) and self._column(m.group(0), names)[0]]
            for ref in dict.fromkeys(some):
                r = self._within(p, ref) if fold(ref) not in by and time.time() < until else None      # (con cientos de miles de filas, mejor sin esta comprobación que esperando)
                if r:
                    out.append((name if ref is x and name else fold(ref.split(".")[-1]).strip('"'), r, all(isinstance(v, (int, float)) for v in r[2:])))
        return out

    def spread(self, sql):
        """(la consulta multiplicando antes de sumar, qué se ha cambiado), o None: «SUM(p.cantidad) * r.precio» por cliente son todas sus unidades por el
        precio de una cosa cualquiera de las que lleva, y sale un total que parece bueno."""
        p = _Parts(sql)
        if not p.ok or "group" not in p.seg:
            return None
        names, new, said = self._names(fold(p.s)), p.sql, []
        one, many = r"(?P<y>%s)(?!\w|\s*[.(])" % _REF, r"(?<![\w.])sum\s*\(\s*(?P<x>%s)\s*\)" % _TERM
        mean = r"(?P<f>sum|avg|min|max)\s*\(\s*(?P<y>%s)\s*\)" % _REF
        found = [m for rx in (many + r"\s*\*\s*" + one, r"(?<![\w.])(?P<y>%s)\s*\*\s*" % _REF + many, many + r"\s*\*\s*" + mean, r"(?<![\w.])" + mean + r"\s*\*\s*" + many) for m in re.finditer("(?i)" + rx, p.s)]
        for m in sorted(found, key=lambda m: -m.start()):
            x, y, f = m.group("x"), m.group("y"), m.groupdict().get("f")
            price, units = self._column(y, names)[1], [self._column(r, names)[1] for r in re.findall(_REF, x)]
            if p.at["from"] <= m.start() < p.at["group"] or re.search(r"/\s*$", p.s[:m.start()]) or not price or not all(units) or p.sql[m.start():m.end()] != new[m.start():m.end()]:
                continue
            if f and not (_PER_UNIT.search(price.replace("_", " ")) and any(_HOW_MANY.search(u.replace("_", " ")) for u in units)) or not self._within(p, y):
                continue
            new = "%sSUM(%s * %s)%s" % (new[:m.start()], x, y, new[m.end():])
            said.append("multiplicabas la suma de «%s» por «%s», que no es el mismo en todos los renglones: he multiplicado cada renglón y luego he sumado" % (x, y))
        return (new, list(dict.fromkeys(said))) if said else None

    def unpacked(self, sql):
        """(la consulta con el precio de cada uno, qué se ha cambiado), o None: «precio / 1.0 AS precio_por_unidad» es el de la caja de mil, no el del tornillo."""
        p = _Parts(sql)
        if not p.ok:
            return None
        names, new, said = self._names(fold(p.s)), p.sql, []
        for x, name in reversed(p.items):
            m = re.fullmatch(r"(?i)(?:round\s*\(\s*)?((?:(\w+)\s*\.\s*)?\"?(\w+)\"?)(?:\s*[/*]\s*1(?:\.0*)?)?(?:\s*,\s*\d\s*\))?", x)
            if not m or not _BY_UNIT.search(name.replace("_", " ")):
                continue
            t, c = self._column(m.group(1), names)
            if not t or not _COST.search(c.replace("_", " ")) or _BY_UNIT.search(c.replace("_", " ")):
                continue
            T, k = self.tables[t], self.tables[t]["cols"].index(c)
            size = {}
            for j, h in enumerate(T["cols"]):                   # (de «Broca 12» no se saca que vengan doce)
                boxed = j != k and (_BOXED.search(h.replace("_", " ")) or _PACK.search(h.replace("_", " ")))
                got = [pack_size(r[j]) for r in T["rows"] if isinstance(r[k], (int, float))] if boxed else []
                if got and all(got) and any(n > 1 for n in got):
                    size[h] = got
            if len(size) != 1 or re.search(r"(?i)\bunidades_de\b|\b%s\b" % re.escape(next(iter(size))), p.s) or any(_HOW_MANY.search(h.replace("_", " ")) for h in T["cols"]):
                continue
            here = re.search(r'(?i)(?<![\w.])%s(?=\s+(?:as\s+)?"?%s"?(?!\w))' % (re.escape(x), re.escape(name)), new[p.seg["select"][0]:])
            if not here:
                continue
            a, b = (p.seg["select"][0] + z for z in here.span())
            new = "%s%s / unidades_de(%s%s)%s" % (new[:a], m.group(1), m.group(2) + "." if m.group(2) else "", next(iter(size)), new[b:])
            said.append("«%s» era el precio del paquete entero: lo he dividido por las unidades que trae («%s»)" % (c, next(iter(size))))
        return (new, said) if said else None

    def proven(self, sql, heads, rows, ours):
        """(la cuenta que ya estaba escrita y probada, con lo que da), o None. El modelo la tiene delante y la vuelve a escribir a su manera: si no usa nada más que
        ella (ni otra columna, ni un 1,19, ni un filtro) y salen las mismas filas con otras cifras, la buena es la probada."""
        a, b = _Parts(sql), _Parts(ours)
        if not a.ok or not b.ok or re.sub(r"\s+", " ", fold(sql)).strip(" ;") == re.sub(r"\s+", " ", fold(ours)).strip():
            return None
        cols = {c for t in self.tables.values() for c in t["cols"]}
        used = lambda p: {w for w in re.findall(r"[^\W\d]\w*", fold(p.s)) if w in cols}
        fixed = lambda p: set(re.findall(r"'(?:[^']|'')*'", p.sql)) | {float(n) for n in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", re.sub(r"(?i),\s*\d\s*\)", ")", p.s))} - {0.0, 1.0}
        mine = {fold(n) for _, n in a.items if n}
        if not used(a) - mine <= used(b) or not fixed(a) <= fixed(b) or "limit" in a.seg:
            return None
        got = self.tried(ours)
        if not got or len(got[1]) != len(rows) or not rows:
            return None
        at = [got[0].index(h) for h in heads] if set(heads) <= set(got[0]) else list(range(len(heads))) if len(heads) == len(got[0]) else None
        if at is None:
            return None
        there = [[r[k] for k in at] for r in got[1]]
        text = lambda r: tuple(fold(c) for c in r if isinstance(c, str))
        x, y = {text(r): r for r in rows}, {text(r): r for r in there}
        if len(x) != len(rows) or set(x) != set(y) or any(isinstance(p, (int, float)) != isinstance(q, (int, float)) for t in x for p, q in zip(x[t], y[t]) if p is not None and q is not None):
            return None
        if all(p == q or isinstance(p, (int, float)) and isinstance(q, (int, float)) and abs(p - q) <= max(0.01, 1e-6 * abs(q)) for t in x for p, q in zip(x[t], y[t])):
            return None
        return ours, (heads, there)

    def tiered(self, sql):
        """(la consulta con un solo tramo para cada uno, qué se ha cambiado), o None. «LEFT JOIN descuentos d ON d.desde <= subtotal» casa con todos los tramos que
        alcanza, no solo con el suyo: quien llega al tercero sale tres veces, y lo que se suma, triplicado. El 26B lo hizo teniendo delante la cuenta buena."""
        hid, new, i, said = re.sub(r"'(?:[^']|'')*'", lambda m: "\x01" * len(m.group(0)), sql), "", 0, []
        main = re.search(r"(?i)\bselect\b", _flat(hid)) if re.match(r"(?i)\s*with\b", hid) else None
        if main:                                                # «WITH s AS (…) SELECT …»: cada parte por su lado
            got = [self.tiered(x) or (x, []) for x in (sql[:main.start()], sql[main.start():])]
            return ("".join(x[0] for x in got), got[0][1] + got[1][1]) if got[0][1] or got[1][1] else None
        for m in re.finditer(r"(?i)\(\s*(?=select\b)", hid):         # primero, las consultas que lleva dentro
            if m.start() < i:
                continue
            end = _close(hid, m.start())
            got = self.tiered(sql[m.end():end - 1])
            if got:
                new, i, said = new + sql[i:m.end()] + got[0] + ")", end, said + got[1]
        sql = new + sql[i:]
        p = _Parts(sql)
        if not p.ok or "from" not in p.seg:
            return (sql, said) if said else None
        a, b = p.seg["from"]
        named = r'"?(\w+)"?(?:\s+(?:as\s+)?"?(?!(?:%s|on|using)\b)([^\W\d]\w*)"?)?' % _AFTER
        joins, ons = list(re.finditer(r"(?i)(?:\b(?:left\s+(?:outer\s+)?|inner\s+|cross\s+)?join\b|,)", p.top[a:b])), []
        for m, k in zip(joins, joins[1:] + [None]):
            on = re.search(r"(?i)\bon\b", p.top[a + m.end():a + k.start() if k else b])
            if on:
                ons.append((a + m.end() + on.end(), a + k.start() if k else b))
        used = {}
        for start in [a] + [a + m.end() for m in joins]:
            m = re.match(r"\s*" + named, p.top[start:b], re.I)
            if m:
                t = m.group(1) if m.group(1) in self.tables else fold(m.group(1))
                used[fold(m.group(2) or m.group(1))] = t if t in self.tables else ""
        parts = []
        for x, y in ons + ([p.seg["where"]] if "where" in p.seg else []):
            while re.fullmatch(r"(?s)\s*\(.*\)\s*", p.s[x:y]) and _close(p.s, p.s.index("(", x)) == x + len(p.s[x:y].rstrip()):      # «ON (d.desde <= s.subtotal)»
                x, y = p.s.index("(", x) + 1, x + len(p.s[x:y].rstrip()) - 1
            here = " " * x + _flat(p.s[x:y])
            if re.search(r"(?i)\b(?:or|case|between)\b", here):
                return (sql, said) if said else None
            cuts = [x] + [z for m in re.finditer(r"(?i)\band\b", here[x:]) for z in (x + m.start(), x + m.end())] + [y]
            parts += list(zip(cuts[::2], cuts[1::2]))
        for d, t in used.items() if joins else ():
            its = r'(?i)(?<![\w."])"?%s"?\s*\.\s*' % re.escape(d)
            mine = [(x, y) for x, y in parts if re.search(its, p.s[x:y])] if t else []
            sides = []
            for x, y in mine:
                m = re.fullmatch(r"([^<>=!]+)(<=?|>=?)([^<>=!]+)", _flat(p.s[x:y]))
                if not m:
                    if re.search(r"[<>]|(?i:\bin\b|\blike\b)", _flat(p.s[x:y])) or re.search(r"(?i)\(\s*select\b", p.s[x:y]):      # (o ya se queda con uno: «= (SELECT MAX(…))»)
                        sides.append(None)
                    continue
                left, right = p.s[x + m.start(1):x + m.end(1)], p.s[x + m.start(3):x + m.end(3)]
                own = [re.fullmatch(its + r'"?(\w+)"?\s*', z.strip().strip("()").strip() + " ") for z in (left, right)]
                if bool(own[0]) == bool(own[1]) or re.search(its, right if own[0] else left):
                    sides.append(None)
                    continue
                sides.append(((x, y), fold((own[0] or own[1]).group(1)), (m.group(2)[0] == "<") == bool(own[0]), right if own[0] else left))
            if len(sides) != 1 or not sides[0] or sides[0][1] not in self.tables[t]["cols"]:
                continue                                        # (ni por un tramo, o ya con su «hasta»)
            (_, end), col, low, other = sides[0]
            words = lambda c: c.replace("_", " ")
            vals = [r[self.tables[t]["cols"].index(col)] for r in self.tables[t]["rows"]]
            vals = [v for v in vals if v not in (None, "")]
            if not 2 <= len(vals) <= 200 or len(mine) == 1 and len(set(vals)) < len(vals) or {fold(w) for w in re.findall(r'(?<![\w."])([^\W\d]\w*)(?!\s*[.(\w])', other)} & set(self.tables[t]["cols"]):
                continue
            if not all(isinstance(v, (int, float)) for v in vals) or not (_STEP.search(words(col)) or any(_OFF.search(words(c)) for c in self.tables[t]["cols"])):
                continue                                        # (quienes trabajan desde cada fecha, el puesto de cada uno en una clasificación: ahí sí cuentan todos)
            sums = [p.s[m.end():_close(p.s, m.end() - 1) - 1] for m in re.finditer(r"(?i)\b(?:sum|avg|total|count|group_concat)\s*\(", p.s) if not p.at["from"] <= m.start() < p.seg["from"][1]]
            alone = lambda x: not [w for w in re.findall(r"(?<!\w)([^\W\d]\w*)(?!\s*\()", re.sub(its + r'"?\w+"?', "", x)) if not re.fullmatch(r"(?i)distinct|as|case|when|then|else|end|null|and|or|not|is", w)]
            if any(re.search(its, x) and (alone(x) or re.search(its + r'"?%s\b' % col, x)) for x in sums):
                continue                                        # suma los propios tramos, o lo que pasa de cada uno (un impuesto progresivo): los necesita todos
            shown = p.s[slice(*p.seg["select"])] + "".join(p.s[slice(*p.seg[k])] for k in ("having", "order") if k in p.seg)
            if not any(fold(c) != col for c in re.findall(its + r'"?(\w+)', shown)) and not re.search(r"\*\s*(?:,|\Z)", shown):
                continue                                        # solo cuenta cuántos hay por debajo
            by = p.by()
            if by and all(re.search(its, g) for g in by):       # cuántos llegan a cada tramo
                continue
            cond = " AND ".join(_outside(its, "tramo.", p.sql[x:y]).strip() for x, y in mine)
            said.append("cruzabas «%s» con todos los tramos a los que llega cada uno, y salía repetido: lo he dejado solo con el que le toca" % t)
            return p.sql[:end].rstrip() + " AND %s.%s = (SELECT %s(tramo.%s) FROM %s tramo WHERE %s) " % (d, col, "MAX" if low else "MIN", col, t, cond) + p.sql[end:], said
        return (sql, said) if said else None

    def crossed(self, sql):
        """(la consulta con la condición que une dos tablas, qué se ha cambiado, aviso), o None: «FROM pedidos p, precios r» sin decir cómo se cruzan
        junta cada pedido con todos los precios, y las sumas salen multiplicadas."""
        p = _Parts(sql)
        if not p.ok:
            return None
        frm, whole = p.s[slice(*p.seg["from"])], p.s[p.seg["from"][0]:p.seg["where"][1] if "where" in p.seg else p.seg["from"][1]]
        if re.search(r"(?i)\(\s*select\b|\b(?:cross|natural)\b|\busing\b|\bon\s*\(?\s*(?:1\s*=\s*1|true|1)(?![\w.=])", whole):
            return None                                         # (con «ON 1 = 1» las quiere todas con todas)
        names, used = self._names(fold(p.s)), []
        for m in tables_in("from " + frm):
            t = names.get(fold(m.group(2) or m.group(1)))
            if not t:
                return None
            used.append((fold(m.group(2) or m.group(1)), t))
        group = {a: k for k, (a, _) in enumerate(used)}
        if len(group) != len(used) or len(used) < 2 or any(len(self.tables[t]["rows"]) < 2 for _, t in used):       # (una tabla de una sola fila, el IVA, se junta con todas a propósito)
            return None
        own = lambda c: [a for a, t in used if fold(c) in self.tables[t]["cols"]]
        for cond in re.split(r"(?i)\b(?:and|on|where)\b", whole):       # lo que nombra dos tablas en la misma condición las une, sea = o sea <
            if re.search(r"[=<>]|(?i:\b(?:like|between|in)\b)", cond):
                here = {fold(a) for a, _ in re.findall(r"(\w+)\s*\.\s*\"?(\w+)", cond)} & set(group)
                for c in re.findall(r"(?<![\w.\"])([^\W\d]\w*)(?![\w.(\"])", cond):
                    here |= set(own(c)) if re.search(r"[=<>]", cond) else set()
                low = min((group[a] for a in here), default=0)
                old = {group[a] for a in here}
                group = {a: low if g in old else g for a, g in group.items()}
        if len(set(group.values())) < 2:
            return None
        rest, extra = sorted(set(group.values())), []
        ways = [[x.split(".") for x in w.split(" = ")] for w in self.links()]
        for g in rest[1:]:
            pairs = [(a, ca, b, cb) for w in ways for a, ta in used for b, tb in used if group[a] < g and group[b] == g for ta2, ca in w for tb2, cb in w if ta2 == ta and tb2 == tb]
            if len(pairs) != 1:
                return None, "", "no dice cómo se cruzan %s: sale cada fila de una con todas las de la otra, y las sumas se multiplican. Añade la condición que las une (JOIN … ON …)." % " y ".join(dict.fromkeys(t for _, t in used))
            extra.append("%s.%s = %s.%s" % pairs[0])
            group = {a: rest[0] if x == g else x for a, x in group.items()}
        if "where" in p.seg:
            a, b = p.seg["where"]
            new = "%s %s AND (%s) %s" % (p.sql[:a], " AND ".join(extra), p.sql[a:b].strip(), p.sql[b:])
        else:
            b = p.seg["from"][1]
            new = "%s WHERE %s %s" % (p.sql[:b].rstrip(), " AND ".join(extra), p.sql[b:])
        return new, ["no decía cómo se cruzan las tablas, y salía cada fila con todas las de la otra: he añadido %s" % " y ".join(extra)], ""

    def left_blank(self, sql):
        """Las filas que se quedan fuera de «pagada = 'no'» porque esa casilla está en blanco: a menudo es que tampoco."""
        from .revision import yes_no
        s, out, V = self._ready(sql, True)[0], [], ident(tr("Vigente"))
        for t in self.used(sql):
            cols, rows = self.tables[t]["cols"], self.tables[t]["rows"]
            for c, v in re.findall(r"(?i)(?:\b\w+\.)?\b(\w+)\s*={1,2}\s*'((?:[^']|'')*)'", s) if V not in cols else ():
                if c in cols and yes_no(v) == "no" and not re.search(r"(?i)\b%s\s+is\s+null|(?:coalesce|ifnull)\s*\(\s*(?:\w+\.)?%s\b" % (c, c), s):
                    none = [r for r in rows if r[cols.index(c)] in (None, "")]
                    if none and len(none) < len(rows):
                        out.append("no entran %d de %s que tienen «%s» en blanco (%s). Si para ti eso es que no, añade OR %s IS NULL; si no lo sabes, díselo al usuario." % (
                            len(none), t, c, ", ".join(str(next((x for x in r if x not in (None, "")), "?"))[:40] for r in none[:6]) + ("…" if len(none) > 6 else ""), c))
        return list(dict.fromkeys(out))

    def _figure_col(self, t, col):
        vals = [r[self.tables[t]["cols"].index(col)] for r in self.tables[t]["rows"]]
        return any(isinstance(v, (int, float)) for v in vals) and self.tables[t]["kind"].get(col) in (None, "algo") or self.tables[t]["kind"].get(col) == "medidas"

    def _each(self, by, s, names, t, named):
        """¿Agrupa por cada cosa del inventario? Con «GROUP BY unidad», lo que falta sería lo de una cualquiera."""
        def one(alias, col):
            n = names.get(fold(alias)) if alias else next((n for n in dict.fromkeys(names.values()) if fold(col) in self.tables[n]["cols"]), "")
            if n != t or fold(col) not in self.tables[t]["cols"]:
                return False
            vals = [fold(r[self.tables[t]["cols"].index(fold(col))]) for r in self.tables[t]["rows"]]
            return len(set(vals)) == len(vals)
        pairs = [((a, ca), (b, cb)) for a, ca, b, cb in re.findall(r"(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)", s)] + [
            (("", c), (a, c)) for c in re.findall(r"(?i)\busing\s*\(\s*(\w+)\s*\)", s) for a, n in names.items() if n == t]
        for x in by.split(","):
            m = re.fullmatch(r'\s*(?:(\w+)\.)?"?(\w+)"?\s*', named.get(fold(x), x))
            for ref in [m.groups()] if m and not m.group(2).isdigit() else []:
                same = [ref] + [q for p in pairs for a, q in (p, p[::-1]) if fold(a[1]) == fold(ref[1]) and (not ref[0] or fold(a[0]) == fold(ref[0]))]
                if any(one(*y) for y in same):
                    return True
        return bool(re.search(r"(?<![\w.])\d+(?![\w.])", by))    # GROUP BY 1

    def tried(self, sql):
        """Lo que da una consulta, o None si no vale."""
        try:
            return self.ask(sql, exact=True)
        except Bad:
            return None

    @staticmethod
    def _by_time(t):
        """¿Las columnas puestas a lo largo son meses, años o semanas? Ahí cada cifra es un total, no lo de una unidad."""
        k = next((i for i, c in enumerate(t["cols"]) if c in ("columna", t.get("was"))), None)
        vals = {fold(r[k]) for r in t["rows"]} if k is not None else set()
        from .revision import MONTHS
        return bool(vals) and sum(bool(_TIMES.match(v)) or next(iter(re.findall(r"[a-z]+", v)), "") in MONTHS for v in vals) >= 0.6 * len(vals)

    def doubtful(self, sql):
        """Los nombres que salen en renglones que una revisión dejó por comprobar."""
        D = ident(tr("Por comprobar"))
        return {str(v)[:40] for n in self.used(sql) if D in self.tables[n]["cols"] for r in self.tables[n]["rows"] if r[self.tables[n]["cols"].index(D)] for v in r if isinstance(v, str)}

    def _bag(self, sql):
        return sorted(map(repr, self.ask(sql, exact=True)[1]))

    def doubled(self, sql):
        """Un JOIN en el que cada fila casa con varias de la otra tabla, y se suma algo de la primera: la suma lo cuenta varias veces."""
        s = re.sub(r"'(?:[^']|'')*'", " ", self._ready(sql, True)[0])
        names = self._names(s)
        pairs, out = {}, []
        for a, ca, b, cb in re.findall(r"(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)", s):
            if a in names and b in names and names[a] != names[b]:
                pairs.setdefault(tuple(sorted((names[a], names[b]))), []).append((names[a], ca, names[b], cb))
        summed = set()                                          # de qué tablas es lo que se suma
        for m in re.finditer(r"(?i)\b(?:sum|total|avg)\s*\(", s):
            for t, c in re.findall(r"(?:(\w+)\.)?(\w+)\b(?!\s*[(.])", s[m.end():_close(s, m.end() - 1)]):
                own = [names[t]] if t in names else [n for n in set(names.values()) if c in self.tables[n]["cols"]]
                summed |= set(own) if len(own) == 1 else set()
        for x in pairs.values():
            for t, c, o, co in ((x[0], x[0][2:] + x[0][:2]) if len(x) == 1 else ()):      # (con dos condiciones, lo normal es que ya sea única)
                if summed == {t} and co in self.tables[o]["cols"]:
                    vals = [fold(r[self.tables[o]["cols"].index(co)]) for r in self.tables[o]["rows"] if r[self.tables[o]["cols"].index(co)] not in (None, "")]
                    mine = {fold(r[self.tables[t]["cols"].index(c)]) for r in self.tables[t]["rows"]} if c in self.tables[t]["cols"] else set()
                    seen = set()
                    twice = next((v for v in vals if v in seen or seen.add(v) if v in mine), None)
                    if twice:
                        out.append("«%s» está varias veces en %s.%s: al cruzarla, lo que sumas de %s se cuenta una vez por cada una. Si no es lo que quieres, quita antes las repetidas (SELECT DISTINCT) o agrupa %s." % (twice, o, co, t, o))
        return out

    def orphans(self, names):
        """Lo que una de estas tablas nombra y no está en la que tiene la lista: [(tabla, columna, tabla de la lista, columna, [valores])]."""
        sets = {k: v for k, v in self._texts().items() if k[0] in names}
        out, V = [], ident(tr("Vigente"))
        for (a, ca), (va, _) in sets.items():
            for (b, cb), (vb, nb) in sets.items():
                if a.removesuffix("_filas") == b.removesuffix("_filas") or len(vb) < nb or len(vb) < 2:      # la lista buena no repite ninguno
                    continue
                both = va.keys() & vb.keys()
                gone = [va[x] for x in va if x not in vb]
                if gone and V in self.tables[a]["cols"]:        # «cancelen el pedido de galletas»: esas galletas no hay que buscarlas en la lista de precios
                    k, v = self.tables[a]["cols"].index(ca), self.tables[a]["cols"].index(V)
                    alive = {fold(r[k]) for r in self.tables[a]["rows"] if r[k] is not None and not fold(r[v] or "").startswith(fold(tr("no")) + ":")}
                    gone = [x for x in gone if fold(x) in alive]
                if gone and len(both) >= max(2, 0.5 * min(len(va), len(vb))) and len(gone) <= len(both):
                    out.append((a, ca, b, cb, gone))
        return out

    def links(self):
        """Por qué columnas se cruzan las tablas de distintos archivos: ["productos.producto = precios.producto", …]. Un modelo pequeño no cae en que
        los ingredientes de las recetas, puestos a lo largo, son los del inventario."""
        sets, out = self._texts(), []
        for i, ((a, ca), (va, na)) in enumerate(sets.items()):
            same_as = []
            for (b, cb), (vb, nb) in list(sets.items())[i + 1:]:
                if self.tables[a]["from"].split(" › ")[0] == self.tables[b]["from"].split(" › ")[0] or not 2 <= min(len(va), len(vb)) or max(len(va), len(vb)) > 5000:
                    continue
                if len(va.keys() & vb.keys()) >= max(2, 0.6 * min(len(va), len(vb))) and (len(va) == na or len(vb) == nb):
                    same_as.append("%s.%s" % (b, cb))
            if same_as:
                out.append(" = ".join(["%s.%s" % (a, ca)] + same_as))
        return [x for k, x in enumerate(out) if not any(set(x.split(" = ")) < set(y.split(" = ")) for y in out)][:8]

    def describe(self, names=None, most=6000):
        """Qué tablas hay, con sus columnas y una fila de muestra."""
        out = []
        for n in names or self.tables:
            t = self.tables[n]
            twin = any(x.get("path") and t.get("path") and x["path"] != t["path"] and os.path.basename(x["path"]).lower() == os.path.basename(t["path"]).lower() for x in self.tables.values())
            where = (os.path.basename(os.path.dirname(t["path"])) + "/" if twin else "") + t["from"]      # (enero/ventas.xlsx y febrero/ventas.xlsx)
            line = "- %s(%s): %d filas%s." % (n, ", ".join(t["cols"][:40]), len(t["rows"]), (" · " + where if t["from"] else "") + (", puesta a lo largo: una fila por cada columna de números" if t["long"] else ""))
            if t["rows"]:
                line += " Ej.: " + " | ".join("" if v is None else str(v)[:40] for v in t["rows"][0][:12])
            out.append(line)
        links = self.links() if names is None else []
        tail = "\nSe cruzan por: " + "; ".join(links) + "." if links else ""
        return "\n".join(out)[:max(0, most - len(tail))] + tail

    def title(self, name):
        """La cabecera de una columna del resultado: la que tenía en su archivo, o el alias con espacios."""
        own = (tr("Precio por unidad"), tr("Todo a un solo proveedor"), tr("Cada cosa al mejor precio"), tr("Pendiente"), tr("Pagado"), tr("Importe"), tr("Hace falta"), tr("Hay"), tr("Falta"), tr("Subtotal"), tr("Ahorro"))
        got = re.sub(r"_+", " ", next((x for x in own if ident(x) == name and self.titles.get(name) in (None, name)), "") or self.titles.get(name) or name).strip() or name      # (los alias que pone Jayth, con sus acentos)
        return got[:1].upper() + got[1:] if got[1:2].islower() else got


_LITTLE = set("de del la el los las en por para of the for do da dos das di du des le les der die das von".split())
_AFTER = "on|where|join|left|right|full|inner|cross|natural|group|order|using|having|limit|union|intersect|except"
_TABLES = re.compile(r'(?i)(?:\b(?:from|join)|,)\s*"?(\w+)"?(?:\s+(?:as\s+)?(?!(?:on|from|where|join|left|right|full|inner|cross|natural|group|order|using|having|limit|union)\b)"?(\w+)"?)?')


def tables_in(s):
    """Las tablas que nombra una consulta. En «SELECT cliente, total FROM detalle», la coma no va delante de una tabla."""
    for m in _TABLES.finditer(s):
        if s[m.start()] == ",":
            last = re.findall(r"(?i)\b(select|from|join|where|group|order|having|on|using|limit|over)\b", s[:m.start()])
            if not last or last[-1].lower() not in ("from", "join", "on", "using"):
                continue
        yield m


_FROM = re.compile(r"\b(?:from|join)\s+[\"\[`]?(\w+)")


def _exact(v):
    """Para seguir calculando: quince cifras buenas, que quitan el polvo de 0.30000000000000004 sin redondear nada."""
    return float("%.14g" % v) if isinstance(v, float) and math.isfinite(v) else v


def _round(v):
    """0.1 + 0.2 no es 0.30000000000000004 en un Excel de cuentas."""
    if isinstance(v, float):
        v = round(v, 6)
        return int(v) if v.is_integer() and abs(v) < 1e15 else v
    return v


def cell(v):
    """Una celda para office.write_sheets: los textos, tal cual (nunca son una fórmula)."""
    if v is None:
        return ("t", "")
    if isinstance(v, (int, float)):
        return v
    return ("d", v) if is_date(v) else ("t", v)


def is_date(v):
    """¿Es una fecha que un Excel puede guardar como fecha? El 31 de junio y el 0000-00-00 de un programa viejo, no: van como texto."""
    try:
        return bool(re.fullmatch(r"\d{4}-\d\d-\d\d", str(v))) and datetime.date.fromisoformat(str(v)).year >= 1900
    except ValueError:
        return False


def sheet_name(s, used):
    n = re.sub(r"[\[\]:*?/\\]", " ", str(s or "")).strip(" '")[:31] or tr("Hoja") + " %d" % (len(used) + 1)
    base, k = n, 2
    while n.lower() in used:
        n, k = "%s %d" % (base[:28], k), k + 1
    return n


def run(files, queries, before=(), stop=None, due=(), read=None, book=(), wrong=None, today=None, flags=(), good=()):
    """Hace las consultas. files: rutas; queries: [(hoja, sql)]; before: hojas ya hechas [(nombre, cabeceras, filas)], que también se pueden
    consultar. due: columnas que dicen para cuándo es cada cosa, si el encargo es de un solo día. read: {tabla: archivo} de otras llamadas. book: las
    hojas que ya tiene el Excel que se está haciendo. wrong: {hoja: por qué} las que en otra llamada quedaron por repetir. today: el día de hoy, si lo dice el usuario.
    flags: columnas de sí o no que dicen si cada cosa es de ese día. good: [(hoja, sql)] las que ya se le dieron escritas y probadas. Devuelve (base, [(hoja, cabeceras, filas)], avisos)."""
    db = Base(stop)
    db.today = today or db.today
    db.flags = {ident(x) for x in flags}
    db.due, db.stale = {ident(x) for x in due}, {k: v for k, v in (wrong or {}).items() if ident(k, (), "t") not in {ident(s, (), "t") for s, _ in queries}}
    try:
        return _run(db, files, queries, before, read or {}, book, {ident(s, (), "t"): q for s, q in good})
    except BaseException:
        db.close()
        raise


_COST = re.compile(r"precio|tarifa|\bprices?\b|\brates?\b|preco|\bprix\b|\btarifs?\b|preis|prezz|単価|单价|価格|价格")


_BOXED = re.compile(r"\b(?:presentaci\w+|empaques?|embalaje|paquete|packag\w*|packing|box|embalagem|conditionnement|emballage|verpackung\w*|packung\w*|gebinde|confezion\w*)\b|包装|梱包|荷姿|规格")
_PRICE_WORDS = set("precio precios price prices preco precos prix preis preise prezzo prezzi einzelpreis stuckpreis tarifa de del por per par pro cada a la al "
                   "unidad unidades unitario unitaria unit units unite unidade unitaire unita stuck".split())
_OFF = re.compile(r"\b(?:descuentos?|rebajas?|discounts?|descontos?|remises?|rabatte?|scont[oi])\b|割引|折扣")
_STEP = re.compile(r"\b(?:desde|a partir|minim[oa]?|from|over|above|at least|minimum|acima|ab)\b|以上|起")
_QUOTE = re.compile(r"(?<![^\W_])(?:cotiza|presupuest|proforma|quot(?!a)|estimate|orcament|devis|angebot|preventiv)|見積|报价|報價")
_COMPARE = re.compile(r"(?<![^\W_])(?:compar|conviene|(?:mas|mais|piu) barat|mas economic|mejor precio|best (?:price|deal)|cheap|ahorr|sav(?:e|ing)|econom|moins cher|gunstig|vergleich|confront|risparmi|convien)|比較|比较|最安|便宜")
_PACK = re.compile(r"\b(?:unidad(?:es)?|cantidad|piezas?|units?|pieces?|quantity|qty|quantite|unites?|menge|stuck|pezzi|unita|quantidade)\s+(?:por|per|en|in|par|pro|cada|x|a)\b|\b(?:contenido|contiene|presentacion|empaque|pack(?: size)?|conteudo|contenu|inhalt|contenuto)\b|入数|每包|每箱")
_BY_UNIT = re.compile(r"\b(?:unitari[oa]s?|unitaire|einzel\w*|unit)\b|\b(?:por|per|par|pro) (?:unidad|unit|unidade|unite|stuck|unita|pieza|piece)\b"
                      r"|\b(?:precio|valor|costo?|price|cost|prix|cout|preis|prezzo|preco|custo) (?:(?:de|of|da|do|di|par|per|a) )?(?:(?:la|the|una?|a|l') ?)?(?:unidad|unit|unidade|unite|stuck|unita|pieza|piece)\b|単価|单价")      # («precio_unidad»)
_PAID = re.compile(r"(?<![^\W_])(?:pag(?:o|ad|am|ar|t)|abon|banc|transferenc|cobr|recibos?(?![^\W_])|paid|pay(?:ment|ed)|bank|receipt|paiement|regl|zahlung|bezahlt|kontoausz|versament|bonific)|支払|入金|付款|银行")
_NOT_PAID = re.compile(r"(?<![^\W_])(?:rechaz|devuelt|devoluci|devolucao|reembols|refund|revers|chargeback|rejet|rucklast|rucklauf|ruckbuch|remboours|rembours|rimbors|estorn|anulad|cancel|pendient|fallid|sin fondos|reject|return|declin|fail|void|pending|unpaid|bounced|recusad|estornad|devolvid|refus|annul|en attente|impaye|abgelehnt|zuruck|storn|offen|"
                       r"rifiut|respint|in attesa|insolut)|不承認|未払|保留|取消|拒绝|退回|未付|失败")
_NUMBER_OF = re.compile(r"\b(?:facturas?|invoices?|faturas?|factures?|rechnung\w*|fattur[ae]|numeros?|number|nummer|n|no|nr|num|ref(?:erencia|erence|erenz)?|folio|codigo|code|recibo)\b|番号|号码|编号")
_DUE = re.compile(r"venc|\bdue\b|fallig|echeance|scaden|\bprazo\b|pagar antes|支払期限|到期")
_WHOLE_BILL = re.compile(r"\b(?:total(?:es|e|i)?|a pagar|importe|importo|monto|amount|montant|\w*betrag|gesamt\w*|endsumme|valor)\b|合計|合计|总计")


def _tried(db, out, empty=()):
    """Las consultas que salen, en orden: cada una puede usar la hoja de las anteriores. empty: las que valen aunque no den ninguna fila."""
    good = []
    for sheet, sql in out:
        name = ident(sheet, (), "t")
        try:
            if name in db.tables:
                continue
            heads, rows = db.ask(sql)[:2]
        except Bad:
            continue
        if rows or sheet in empty:
            good.append((sheet, sql))
            if rows:
                db.add(name, heads, rows)
    return good


def _used(db, files, good):
    src = lambda n: db.tables[n]["from"].split(" › ")[0]
    used = {src(m.group(1)) for _, q in good for m in tables_in(q) if m.group(1) in db.tables and db.tables[m.group(1)]["from"]}
    return [p for p in files if os.path.basename(p) in used]


def best_buy(files, t, what, who, keep=(), size="", say=None):
    """Lo mismo con lo que cotizan varios proveedores (la tabla t: quién, qué, a cuánto y cuántas trae el paquete): el precio por unidad, el más barato de
    cada cosa, lo que cuesta el pedido entero con cada uno y lo que se ahorra comprando cada cosa donde es más barata."""
    db = Base(seconds=8)
    try:
        for p in files:
            db.load(p)
        db.level()
        db.christen()
        T, sets = db.tables, db._texts()
        if t not in T or not {what, who} <= set(T[t]["cols"]) or (t, what) not in sets:
            return [], []
        words = lambda c: c.replace("_", " ")
        figs = [c for c in T[t]["cols"] if db._figure_col(t, c)]
        costs = [c for c in figs if _COST.search(words(c)) and not _WHOLE_SUM.search(words(c))]
        each, whole = [c for c in costs if _BY_UNIT.search(words(c))], [c for c in costs if not _BY_UNIT.search(words(c))]
        boxed = lambda c: _PACK.search(words(c)) or _BOXED.search(words(c)) or c == size
        packs = [c for c in figs if c not in costs and boxed(c)]
        if not costs:                                           # «Valor», «Precio total»: lo que cuesta el paquete
            whole = [c for c in figs if c not in packs and (_WHOLE_BILL.search(words(c)) or _COST.search(words(c)))]
        cells = lambda c: [r[T[t]["cols"].index(c)] for r in T[t]["rows"]]
        for c in T[t]["cols"] if not packs else ():             # «caja x 1000», «unidad»: cuántas trae, escrito
            if c in (who, what) or c in figs or not boxed(c):   # (un número en otra columna, «Cotización 1.docx» o «2 días», no es un empaque)
                continue
            vals = [v for v in cells(c) if v not in (None, "")]
            odd_ = [str(v) for v in dict.fromkeys(vals) if pack_size(v) is None]
            if odd_:                                            # un empaque que no se entiende: comparar sin él sería comparar cajas con unidades
                if say is not None:
                    say.append("No se han comparado los precios por unidad: en «%s» hay empaques que no dicen cuántas unidades traen (%s). Díselo al usuario." % (db.title(c), "; ".join(odd_[:6])))
                return [], []
            if vals:
                packs.append("unidades_de(%s)" % c)
        if packs == [size] and not _PACK.search(words(size)):   # «Cantidad»: ¿las que trae el paquete, o las que se le pidieron?
            many = {}
            for x, n in zip(cells(what), cells(size)):
                many.setdefault(fold(x or ""), []).append(n)
            if all(len(set(v)) == 1 for v in many.values() if len(v) > 1):
                return [], []
        if not whole and len(each) == 1 and len(packs) == 1:    # «Precio total» y «Precio unitario» con la misma cifra: el del paquete, copiado en los dos
            tot = [c for c in figs if c not in packs and c not in costs and _COST.search(words(c))]
            if len(tot) == 1:
                same = db.ask("SELECT %s, %s, %s FROM %s" % (each[0], tot[0], packs[0], t))[1]
                if any(all(isinstance(v, (int, float)) and v > 0 for v in r) and r[2] != 1 and abs(r[0] - r[1]) <= 0.01 * r[1] for r in same):
                    whole = tot
        if len(whole) == 1 and len(packs) == 1:
            price = "%s / %s" % (whole[0], packs[0])
            if len(each) == 1:
                num = lambda v: isinstance(v, (int, float)) and v > 0
                rows = [(fold(r[0] or ""),) + tuple(r[1:]) for r in db.ask("SELECT %s, %s, %s, %s FROM %s" % (what, each[0], whole[0], packs[0], t))[1]]
                got = [r for r in rows if all(map(num, r[1:]))]

                def spread(of):                                 # lo mismo cuesta parecido en todas partes: la lectura buena es la que menos separa a los proveedores
                    by = {}
                    for r in got:
                        by.setdefault(r[0], []).append(of(r))
                    gaps = [math.log(max(v) / min(v)) for v in by.values() if len(v) > 1]
                    return sum(gaps) / len(gaps) if gaps else 0
                if any(n != 1 and abs(a - b) <= 0.01 * b for _, a, b, n in got):      # el mismo precio en las dos columnas: ¿es el del empaque, o el de una?
                    one, box = spread(lambda r: r[1]), spread(lambda r: r[2] / r[3])
                    if one < 0.5 * box:
                        price = each[0]
                    elif not box < 0.5 * one:                   # todos venden la misma caja: no hay forma de saberlo
                        if say is not None:
                            say.append("No se han comparado los precios por unidad: «%s» y «%s» traen la misma cifra y no se sabe si es lo que cuesta una unidad o el empaque entero. Mira en un documento cuál es antes de calcular nada." % (db.title(each[0]), db.title(whole[0])))
                        return [], []
                lone = [r for r in rows if num(r[1]) and not num(r[2])]
                if lone and price != each[0]:                   # quien solo dice lo que cuesta una también compite
                    ref, title = {}, db.title(each[0])
                    for x, _, b, n in got:
                        ref.setdefault(x, []).append(b / n)
                    far = [x for x, a, _, _ in lone if x in ref and a > 3 * max(ref[x])]
                    if far:                                     # el precio de la caja, puesto en la columna de la unidad
                        if say is not None:
                            say.append("No se han comparado los precios por unidad: en «%s» hay un precio de «%s» mucho más alto que el de los demás, y puede ser el del empaque entero. Míralo en su documento antes de calcular nada." % (title, far[0]))
                        return [], []
                    alone = {x for x, _, _, n in lone if x not in ref and num(n) and n != 1}      # nadie más lo vende por empaque: no hay con qué saber de qué es ese precio
                    raw = [str(v) for v in dict.fromkeys(cells(what)) if fold(v or "") in alone]
                    if raw and say is not None:
                        say.append("No se ha usado el precio de %s: solo está en «%s», se vende por empaque y no se sabe si es lo que cuesta una unidad o el empaque. Díselo al usuario." % (", ".join("«%s»" % v for v in raw[:5]), title))
                    price = "COALESCE(%s, %s)" % (price, "CASE WHEN %s IN (%s) THEN NULL ELSE %s END" % (what, ", ".join("'%s'" % v.replace("'", "''") for v in raw), each[0]) if raw else each[0])
        elif len(each) == 1 or len(whole) == 1 and not packs and not boxed(whole[0]):      # (lo que cuesta un empaque, sin saber cuántas trae, no se compara)
            price = (each or whole)[0]
        else:
            return [], []
        k, j = T[t]["cols"].index(what), T[t]["cols"].index(who)
        sold, only = {}, " WHERE " + " AND ".join(keep) if keep else ""
        if len(packs) == 1:                                     # unos renglones con el precio de la caja y otros con el de cada uno: la cuenta dividía dos veces
            seen = {}
            for x, v, n in db.ask("SELECT %s, %s, %s FROM %s%s" % (what, price, packs[0], t, only))[1]:
                if all(isinstance(z, (int, float)) and z > 0 for z in (v, n)):
                    seen.setdefault(fold(x or ""), []).append((v, n, x))
            odd_ = [got[0][2] for got in seen.values() for lo, hi in [(min(got), max(got))] if hi[0] >= 5 * lo[0] and any(m > 1 and 0.5 <= hi[0] / lo[0] / m <= 2 for m in (lo[1], hi[1]))]
            if odd_:
                if say is not None:
                    say.append("No se han comparado los precios por unidad: %s %s con un proveedor muchas veces más que con otro, y seguramente en un renglón está el precio del empaque y en otro el de una unidad. Míralo en sus documentos antes de calcular nada." % (
                        ", ".join("«%s»" % x for x in odd_[:5]), "cuesta" if len(odd_) == 1 else "cuestan"))
                return [], []
        for x, y, v in db.ask("SELECT %s, %s, %s AS precio FROM %s%s" % (what, who, price, t, only))[1]:
            if x not in (None, "") and y not in (None, "") and isinstance(v, (int, float)) and v > 0:      # (sin precio, o sin saber cuántas trae, no lo ofrece)
                sold.setdefault(fold(x), set()).add(fold(y))
        all_of = set().union(*sold.values()) if sold else set()
        if len(all_of) < 2 or sum(len(v) > 1 for v in sold.values()) < 0.5 * len(sold):
            return [], []
        unit, best, per = tr("Precio por unidad"), tr("Más barato"), _total_of(db.title(who))
        u, b, p, a = ident(unit, (), "t"), ident(best, (), "t"), ident(per, (), "t"), ident(tr("Precio por unidad"))
        out = [(unit, "SELECT %s, %s, %s AS %s FROM %s%s" % (who, what, price, a, t, only)),
               (best, "SELECT %s, %s, MIN(%s) AS %s FROM %s WHERE %s > 0 GROUP BY %s" % (what, who, a, a, u, a, what))]      # (un 0 es «no lo tengo»)
        src = lambda n: T[n]["from"].split(" › ")[0]
        need = [(n, c, got[0]) for n, c in sets if src(n) != src(t) and not T[n]["long"] and len(sets[n, c][0]) == sets[n, c][1] and len(sets[n, c][0].keys() & sold.keys()) >= max(2, 0.5 * len(sets[n, c][0]))
                for got in [[x for x in T[n]["cols"] if db._figure_col(n, x) and _HOW_MANY.search(words(x)) and not _PACK.search(words(x))]] if len(got) == 1]
        if len(need) == 1:
            n, c, q = need[0]
            asked = sets[n, c][0].keys()
            full = all(sold.get(x) == all_of for x in asked)
            both = [(fold(x or ""), fold(y or "")) for x, y in zip(cells(what), cells(who))]
            each_ = "(SELECT %s, %s, MIN(%s) AS %s FROM %s WHERE %s > 0 GROUP BY %s, %s)" % (who, what, a, a, u, a, who, what) if len(set(both)) < len(both) or not full else u
            out.append((per, "SELECT u.%s, %sSUM(u.%s * o.%s) AS total FROM %s u JOIN %s o ON o.%s = u.%s GROUP BY u.%s" % (      # (con dos presentaciones de lo mismo, la mejor)
                who, "" if full else "COUNT(*) AS %s, " % ident(db.title(what) + "s"), a, q, each_, n, c, what, who)))
            if full:                                            # (con uno que no vende todo, su total no se puede comparar)
                one = "(SELECT MIN(total) FROM %s)" % p
                out.append((tr("Ahorro"), "SELECT %s AS %s, SUM(m.%s * o.%s) AS %s, %s - SUM(m.%s * o.%s) AS %s FROM %s m JOIN %s o ON o.%s = m.%s" % (
                    one, ident(tr("Todo a un solo proveedor")), a, q, ident(tr("Cada cosa al mejor precio")), one, a, q, ident(tr("Ahorro")), b, n, c, what)))
        good = _tried(db, out)
        return (good, _used(db, files, good)) if len(good) == len(out) else ([], [])
    except (Bad, OSError, ValueError):
        return [], []
    finally:
        db.close()


def plain_name(v):
    """Un nombre de empresa, para comparar: «Aceros S.A.» y «ACEROS SA» son el mismo."""
    from .revision import initials
    return re.sub(r"[\s.,;:'’\-_/&]+", " ", initials(fold(v or ""))).strip()


def unpaid(files, t, lists=()):
    """Lo mismo con unas facturas (la tabla t: de quién, su número, cuándo vence y el total) y los pagos del usuario: lo pendiente, cuánto se le debe a cada
    uno y lo que vence en las fechas que pide. lists: [(nombre, columna, desde, hasta)]."""
    db = Base(seconds=8)
    try:
        for p in files:
            db.load(p)
        T, sets = db.tables, db._texts()
        if t not in T:
            return [], []
        cols, src, words = T[t]["cols"], lambda n: T[n]["from"].split(" › ")[0], lambda c: c.replace("_", " ")
        # (una fecha no dice de qué factura es un pago: «Fecha factura» y la fecha del banco coincidían algún día, y salía una cuenta mal hecha dada por buena)
        code = lambda k: set() if T[k[0]]["kind"].get(k[1]) == "fechas" else {x for x in sets[k][0] if len(x) > 2 and re.search(r"\d", x) and not is_date(x)}
        meets = [(c, n, r) for x, c in sets if x == t and _NUMBER_OF.search(words(c)) for n, r in sets if src(n) != src(t) and not T[n]["long"] and code((t, c)) & code((n, r))
                 and _PAID.search(fold(" ".join([words(n), src(n)] + [words(y) for y in T[n]["cols"]])))]
        bills = [c for c in cols if db._figure_col(t, c) and _WHOLE_BILL.search(words(c))]
        bills = [c for c in bills if re.search(r"\btotal|\bgesamt|\bendsumme|合計|合计|总计", words(c))] or bills
        who = next((c for c in cols if (t, c) in sets and _PEOPLE.search(words(c))), "")
        if len(meets) != 1 or len(bills) != 1 or not who:
            return [], []
        (num, n, ref), money = meets[0], bills[0]
        due = next((c for c in cols if T[t]["kind"].get(c) == "fechas" and _DUE.search(words(c))), "")
        show = [who, num] + [due] * bool(due)
        of = lambda table, c: [r[T[table]["cols"].index(c)] for r in T[table]["rows"]]
        cash = [c for c in T[n]["cols"] if db._figure_col(n, c) and not _NO_ADD.search(words(c))]
        ours = {fold(v) for v in of(t, num) if v is not None}
        filled = {c: [v for x, v in zip(of(n, ref), of(n, c)) if x is not None and fold(x) in ours and isinstance(v, (int, float)) and v] for c in cash}
        cash = [c for c in cash if filled[c]] or cash           # («Cargo», «Abono»: en las filas de las facturas solo una lleva la cifra)
        cash = cash if len(cash) < 2 else [c for c in cash if _PAID.search(words(c))]      # «Valor factura» y «Valor pagado»
        if len(cash) == 1 and any(v > 0 for v in filled[cash[0]]) and any(v < 0 for v in filled[cash[0]]):
            return [], []                                       # un cargo y su devolución
        if len(cash) != 1 and any(db._figure_col(n, c) for c in T[n]["cols"]) or any(_NOT_PAID.search(fold(v)) for c in T[n]["cols"] for v in of(n, c) if isinstance(v, str)):
            return [], []                                       # un pago rechazado, o dos importes que no se sabe cuál es: no se adivina qué está pagado
        nums, whom, sums, met = of(t, num), of(t, who), of(t, money), {fold(v) for v in of(n, ref) if v is not None}
        if len({fold(y or "") for y in whom}) > len({plain_name(y) for y in whom}):
            return [], []                                       # «Aceros SA» y «ACEROS S.A.»: saldría dos veces (al revisar documentos ya se igualan: ver together)
        same = {}
        for x, y, v in zip(nums, whom, sums):
            if x is not None:
                same.setdefault(fold(x), []).append((fold(y or ""), v))
        for x, vs in same.items():                              # el mismo número en dos proveedores (¿cuál se pagó?), o con dos importes
            if x in met and len({y for y, _ in vs}) > 1 or len(set(vs)) > len({y for y, _ in vs}):
                return [], []
        plain = lambda x: re.sub(r"[^a-z0-9]", "", x)
        if {plain(x) for x in same if x not in met} & {plain(x) for x in met if x not in same}:      # «F1001» en el banco y «F-1001» en la factura
            return [], []
        twice, bare = any(len(vs) > len(set(vs)) for vs in same.values()), any(x is None for x in nums)
        blank = " WHERE %s IS NOT NULL" % ref if any(v is None for v in of(n, ref)) else ""
        part = False
        if len(cash) == 1:                                      # ¿hay alguna pagada solo en parte?
            paid = {}
            for r in T[n]["rows"]:
                k, v = fold(r[T[n]["cols"].index(ref)] or ""), r[T[n]["cols"].index(cash[0])]
                paid[k] = paid.get(k, 0) + (abs(v) if isinstance(v, (int, float)) else 0)
            for r in T[t]["rows"]:
                k, v = fold(r[cols.index(num)] or ""), r[cols.index(money)]
                part = part or k in paid and isinstance(v, (int, float)) and paid[k] < v - max(1, abs(v) * 0.001)
        first, order, f = tr("Pendientes"), " ORDER BY %s" % due if due else "", ident(tr("Pendientes"), (), "t")
        # una fila por factura, aunque haya dos papeles de la misma; las que no traen número, cada una la suya
        by = "%s, %s%s" % (who, num, ", CASE WHEN %s IS NULL THEN rowid END" % num if bare else "")
        one = [("MAX(%s) AS %s" % (c, c) if twice and c == due else c) for c in show] + [money]
        if part:
            left, got = ident(tr("Pendiente")), "COALESCE(p.%s, 0)" % ident(tr("Pagado"))
            out = [(first, "SELECT %s, f.%s, %s AS %s, f.%s - %s AS %s FROM (SELECT %s FROM %s GROUP BY %s) f LEFT JOIN (SELECT %s, SUM(ABS(%s)) AS %s FROM %s GROUP BY %s) p ON p.%s = f.%s "
                    "WHERE ROUND(f.%s - %s, 2) > 0%s" % (", ".join("f." + c for c in show), money, got, ident(tr("Pagado")), money, got, left, ", ".join(one), t, by, ref, cash[0], ident(tr("Pagado")), n, ref, ref, num,
                                                         money, got, order.replace("BY ", "BY f.")))]
        else:
            left = money
            gone = "%s NOT IN (SELECT %s FROM %s%s)" % (num, ref, n, blank)
            out = [(first, "SELECT %s FROM %s WHERE %s GROUP BY %s%s" % (", ".join(one), t, "(%s OR %s IS NULL)" % (gone, num) if bare else gone, by, order))]
        out.append((_total_of(db.title(who)), "SELECT %s, SUM(%s) AS total FROM %s GROUP BY %s" % (who, left, f, who)))
        for name, col, since, until in lists:
            if col in show and T[t]["kind"].get(col) == "fechas" and (since or until):
                out.append((name, "SELECT * FROM %s WHERE %s" % (f, " AND ".join(["%s >= '%s'" % (col, since)] * bool(since) + ["%s <= '%s'" % (col, until)] * bool(until)))))
        good = _tried(db, out, [x[0] for x in out[2:]])
        return (good, _used(db, files, good)) if len(good) >= 2 else ([], [])
    except (Bad, OSError, ValueError):
        return [], []
    finally:
        db.close()


# lo que una receta trae y no se compra, y los descuentos que van por unidades y no por dinero
_NOT_STUFF = re.compile(r"\b(?:tiempo|duracion|temperatura|rendimiento|raciones|porciones|coccion|horneado|mano de obra|time|duration|temperature|yield|servings|portions|labou?r|tempo|temps|duree|rendement|zeit|dauer|temperatur|portionen|porzioni|resa)\b|時間|温度|时间")
_BY_PIECES = re.compile(r"\b(?:volum\w*|cantidad(?:es)?|unidades|uds?|docenas?|piezas|quantit\w*|quantidade\w*|units?|pieces?|menge\w*|mengen\w*|stuck\w*|pezzi)\b|数量|個数")


def _total_of(title):
    """«Total por cliente», aunque la columna se llame «Nombre Cliente»."""
    short = re.sub(r"(?i)^(?:nombre|nome|nom)(?:[ _]+(?:del?|de la|do|da|du|de l'))?[ _]+(?=\w)", "", title)
    short = short if _PEOPLE.match(fold(short)) or re.match(r"product|produit|articul|artigo|articol|item|empresa|compan|negocio|tienda|azienda|entreprise", fold(short)) else title      # («Nombre y apellidos», entero)
    return tr("Total por %s") % (short if i18n.LANG == "de" else short.lower())


def ready_made(files, t, what, qty, who="", also=(), keep=(), said="", say=None):
    """Las cuentas de costumbre con los renglones de una revisión (la tabla t: qué, cuántos y de quién), ya escritas y probadas con las tablas del usuario:
    cuánto hay de cada cosa, el detalle, el total de cada cliente con la lista de precios y lo que no alcanza en el inventario. Un modelo pequeño las copia
    bien; escribiéndolas él, cada intento era otra sorpresa y diez minutos más. keep: las condiciones de los que cuentan. Devuelve ([(hoja, consulta)], [archivos que usan]);
    en `say` deja lo que no se ha atrevido a calcular."""
    db, say = Base(seconds=8), [] if say is None else say
    try:
        for p in files:
            db.load(p)
        db.level()
        db.christen()
        T, sets = db.tables, db._texts()
        if t not in T or not {what, qty} <= set(T[t]["cols"]) or (t, what) not in sets:
            return [], []
        src, words = lambda n: T[n]["from"].split(" › ")[0], lambda c: c.replace("_", " ")
        meet = lambda x, y: len(x[0].keys() & y[0].keys()) >= max(2, 0.5 * min(len(x[0]), len(y[0])))
        once = lambda k: len(sets[k][0]) == sets[k][1]
        figs = lambda n: [c for c in T[n]["cols"] if db._figure_col(n, c)]

        def amount(n):
            got = ["valor"] if T[n]["long"] else [c for c in figs(n) if _HOW_MANY.search(c.replace("_", " "))] or figs(n)
            return got[0] if len(got) == 1 else ""

        def seen(c):                                            # la hora de entrega, sí; el día, que es el mismo en todos, o unas dudas casi siempre en blanco, no
            k = T[t]["cols"].index(c) if c in T[t]["cols"] else -1
            return k >= 0 and c not in (who, what, qty) and not any(re.match(r"(?:COALESCE\((?:date\()?)?%s\b" % re.escape(c), x) for x in " AND ".join(keep).split(" AND ")) and sum(r[k] not in (None, "") for r in T[t]["rows"]) > 0.5 * len(T[t]["rows"])
        near = [k for k in sets if src(k[0]) != src(t) and meet(sets[t, what], sets[k])]
        costs = [(n, c, got[0]) for n, c in near if once((n, c)) and not T[n]["long"] for got in [[x for x in figs(n) if _COST.search(x.replace("_", " "))]] if len(got) == 1]
        n, c, each = costs[0] if len(costs) == 1 else ("", "", "")
        stock = [k for k in sets if src(k[0]) != src(t) and _STOCK.search(k[0].replace("_", " ")) and once(k) and not T[k[0]]["long"] and amount(k[0])]
        have = {k[0]: amount(k[0]) for k in stock}
        if not stock:                                           # las existencias, en una columna de la lista de precios
            for k in near:
                left = [x for x in figs(k[0]) if _STOCK.search(x.replace("_", " "))]
                if len(left) == 1 and once(k) and not T[k[0]]["long"]:
                    stock.append(k)
                    have[k[0]] = left[0]
        made = [(b, cb, x, amount(b), i, ci) for b, cb in near for i, ci in stock if src(b) != src(i) and amount(b)      # lo que lleva cada cosa, y cuánto queda de eso
                for (bb, x) in sets if bb == b and x != cb and meet(sets[b, x], sets[i, ci])]
        if not n and not made and not any(k in near for k in stock):      # nada que cruzar: con el ejemplo de siempre basta
            return [], []
        where = lambda *xs: " WHERE " + " AND ".join(x for x in xs if x) if any(xs) else ""
        mine, theirs = " AND ".join(keep), " AND ".join(re.sub(r"\A(COALESCE\((?:date\()?)?(?=\w)", r"\1p.", k) for k in " AND ".join(keep).split(" AND ") if k)
        extra = any(a == t and ca == what and b == n for a, ca, b, _, _ in db.orphans([t, n])) if n else False
        out = [(_total_of(db.title(what)), "SELECT %s, SUM(%s) AS total FROM %s%s GROUP BY %s" % (what, qty, t, where(mine, "%s IN (SELECT %s FROM %s)" % (what, c, n) if extra else ""), what)),
               (tr("Detalle"), "SELECT %s FROM %s%s" % (", ".join([who] * bool(who) + [x for x in also if seen(x)] + [what, qty]), t, where(mine)))]
        if n and _QUOTE.search(fold(said)):                     # en una cotización, el precio y el importe van en cada renglón
            out[1] = (tr("Detalle"), "SELECT %s, r.%s, p.%s * r.%s AS %s FROM %s p JOIN %s r ON r.%s = p.%s%s" % (
                ", ".join("p." + x for x in [who] * bool(who) + [x for x in also if seen(x)] + [what, qty]), each, qty, each, ident(tr("Importe")), t, n, c, what, where(theirs)))
        steps, unsure = [], ""
        for d in T if n and who else ():                        # descuentos por tramos: «desde 1.000.000, el 5 %»
            f = figs(d)
            low, cut = [x for x in f if _STEP.search(x.replace("_", " "))], [x for x in f if _OFF.search(x.replace("_", " "))]
            if src(d) == src(t) or len(low) != 1 or len(cut) != 1 or low == cut or not 2 <= len(T[d]["rows"]) <= 30:
                continue
            heads = fold(" ".join(map(str, T[d]["heads"])))
            if _HOW_MANY.search(heads) or _BY_PIECES.search(fold(" ".join([heads, words(d), T[d]["from"]]))):      # «desde 12 unidades»: no es por dinero
                unsure = d
                continue
            at = sorted((r[T[d]["cols"].index(low[0])], r[T[d]["cols"].index(cut[0])]) for r in T[d]["rows"] if all(isinstance(r[T[d]["cols"].index(x)], (int, float)) for x in (low[0], cut[0])))
            units = {}
            for r in T[t]["rows"]:
                v = r[T[t]["cols"].index(qty)]
                units[r[T[t]["cols"].index(who)]] = units.get(r[T[t]["cols"].index(who)], 0) + (v if isinstance(v, (int, float)) else 0)
            prices = [v for v in (r[T[n]["cols"].index(each)] for r in T[n]["rows"]) if isinstance(v, (int, float))]
            first, top = next((x for x, y in at if x > 0 and y > 0), 0), at[-1][1] if at else 0
            if len(at) == len(T[d]["rows"]) and all(x[1] <= y[1] for x, y in zip(at, at[1:])) and 0 <= at[0][1] and top <= 100 and first > max([*units.values(), *prices], default=0) and not 0.4 <= top <= 1:
                steps.append((d, low[0], cut[0], "" if top <= 1 else " / 100"))      # (0,05 es el 5 %; de un 0,5 o un 1 no se sabe si es medio punto o la mitad)
            else:
                unsure = d
        if n and len(steps) == 1:
            d, low, cut, by = steps[0]
            sub, off = ident(tr("Subtotal")), "COALESCE(MAX(d.%s), 0)" % cut
            out.append((_total_of(db.title(who)), "SELECT s.%s, s.%s, %s AS %s, s.%s * (1 - %s%s) AS total FROM (SELECT p.%s, SUM(p.%s * r.%s) AS %s FROM %s p JOIN %s r ON r.%s = p.%s%s GROUP BY p.%s) s "
                        "LEFT JOIN %s d ON d.%s <= s.%s GROUP BY s.%s" % (who, sub, off, cut, sub, off, by, who, qty, each, sub, t, n, c, what, where(theirs), who, d, low, sub, who)))
        elif unsure and n and who:
            out.append((tr("Subtotal por %s") % db.title(who).lower(), "SELECT p.%s, SUM(p.%s) AS %s, SUM(p.%s * r.%s) AS subtotal FROM %s p JOIN %s r ON r.%s = p.%s%s GROUP BY p.%s" % (
                who, qty, qty, qty, each, t, n, c, what, where(theirs), who)))
            say.append("Ese subtotal va SIN descuento: en %s hay descuentos y no queda claro cómo se aplican (por unidades o por dinero, qué porcentaje). Mira esa tabla y añade tú la consulta del total con su descuento; si no lo ves claro, pregúntaselo al usuario." % T[unsure]["from"])
        elif n and who:
            out.append((_total_of(db.title(who)), "SELECT p.%s, SUM(p.%s * r.%s) AS total FROM %s p JOIN %s r ON r.%s = p.%s%s GROUP BY p.%s" % (who, qty, each, t, n, c, what, where(theirs), who)))
        need, there, lack = ident(tr("Hace falta")), ident(tr("Hay")), ident(tr("Falta"))
        if made:
            b, cb, x, v, i, ci = max(made, key=lambda m: T[m[0]]["long"])
            use, item, join = "SUM(p.%s * r.%s)" % (qty, v), "r." + x, "JOIN %s r ON r.%s = p.%s LEFT JOIN %s i ON i.%s = r.%s" % (b, cb, what, i, ci, x)
        else:                                                   # sin recetas: del almacén salen las mismas cosas que se piden
            i, ci = next((k for k in stock if k in near), ("", ""))
            use, item, join = "SUM(p.%s)" % qty, "p." + what, "LEFT JOIN %s i ON i.%s = p.%s" % (i, ci, what)
        if i:
            left, ui = "COALESCE(i.%s, 0)" % have[i], next((k for k in T[i]["cols"] if k != have[i] and _MEASURE.fullmatch(words(k))), "")
            unit = ", i." + ui if ui else ""
            # ¿en la misma unidad? 4000 g frente a 10 kg no son 3990 de menos
            a, ca, alias, num = (b, x, "r", v) if made else (t, what, "p", qty)
            ua = next((k for k in T[a]["cols"] if k not in (ca, num) and _MEASURE.fullmatch(words(k))), "")
            got = lambda table, *cs: [[r[T[table]["cols"].index(c)] for c in cs] for r in T[table]["rows"]]
            there_ = {fold(k): u for k, u in got(i, ci, ui)} if ui else {fold(k[0]): None for k in got(i, ci)}
            lines = [(k, u) for k, u in (got(a, ca, ua) if ua else [k + [None] for k in got(a, ca)]) if k not in (None, "")]
            idle = sorted({k for k, u in lines if fold(k) not in there_ and (_NOT_STUFF.search(fold(k)) or u and unit_of(u) in ("h", "min", "w", "kw", "kwh"))})
            pairs = {(u, there_[fold(k)]) for k, u in lines if u and there_.get(fold(k))}
            if any(in_unit(1, *p) is None for p in pairs):
                say.append("Lo que falta no está aquí: las cantidades y %s van en unidades que no se pueden comparar (%s). Díselo al usuario." % (T[i]["from"], "; ".join("%s y %s" % p for p in sorted(pairs) if in_unit(1, *p) is None)))
                i = ""
            elif any(unit_of(p) != unit_of(q) for p, q in pairs):
                use, unit = use.replace("%s.%s" % (alias, num), "en_unidad(%s.%s, %s.%s, i.%s)" % (alias, num, alias, ua, ui)), ", COALESCE(i.%s, %s.%s) AS %s" % (ui, alias, ua, ui)
            elif made and not ua and any(there_.values()):
                say.append("%s no dice en qué unidad están sus cantidades, y %s sí (%s): lo que falta solo vale si es la misma. Díselo al usuario." % (T[b]["from"], T[i]["from"], ", ".join(sorted({str(u) for u in there_.values() if u})[:5])))
            if idle:
                theirs = " AND ".join(k for k in [theirs, "%s NOT IN (%s)" % (item, ", ".join("'%s'" % str(k).replace("'", "''") for k in idle))] if k)
        if i:
            out.append((tr("Falta"), "SELECT %s, %s AS %s, %s AS %s, %s - %s AS %s%s FROM %s p %s%s GROUP BY %s HAVING %s > %s" % (
                item, use, need, left, there, use, left, lack, unit, t, join, where(theirs), item, use, left)))
        good = _tried(db, out, (tr("Falta"),))
        return good, _used(db, files, good)
    except (Bad, OSError, ValueError):
        return [], []
    finally:
        db.close()


# un «total» que no se suma: el saldo de cada día, lo acumulado, un porcentaje
_NO_ADD = re.compile(r"\b(?:acumul|cumul|saldos?\b|balance|running|corrid[oa]s?\b|kumul|progressiv|medi[ao]s?\b|promedio|averages?\b|mean\b|moyenn|durchschnitt|porcent|percent|notas?$)|%|累計|累计|残高|余额")


def _by_group(db, out, book, notes, sqls):
    """El total de cada cliente cuando la hoja trae uno por renglón («Total cliente» con el importe de cada producto): los sumaba el modelo a ojo, y
    de diez acertaba dos. Va en una hoja más; db.extra dice de cuál sale cada una, y con qué consulta se rehace."""
    more = []
    for sheet, titles, rows in out:
        money = [k for k, h in enumerate(titles) if re.search(r"\btotal(?:es|e|i)?\b|a pagar|a cobrar|合計|合计|总计", fold(h)) and rows and all(isinstance(r[k], (int, float)) or r[k] is None for r in rows)]
        if len(money) != 1 or len(rows) < 4 or sheet in db.wrong or _NO_ADD.search(fold(" ".join([sheet, titles[money[0]]]))) or re.search(r"(?i)\bover\s*\(", sqls.get(sheet, "")) \
                or any(isinstance(c, str) and _TOTAL.fullmatch(fold(c).strip(" :.")) for r in rows for c in r):      # (o ya trae sus filas de totales)
            continue
        k, by = money[0], []
        for g, h in enumerate(titles):
            vals = [r[g] for r in rows]
            if all(isinstance(v, str) and v for v in vals) and 2 <= len({fold(v) for v in vals}) < len(vals) and not any(map(is_date, vals)):
                by.append((not re.search(r"\b%s\b" % re.escape(fold(h)), fold(titles[k])), not _PEOPLE.search(fold(h)), g))
        if not by or by and min(by)[0] and min(by)[1]:          # (de cada cliente sí; de cada hora o de cada producto, nadie lo ha pedido)
            continue
        g, sums, each = min(by)[2], {}, {}
        # el total de la factura, repetido en cada una de sus líneas: sumarlo lo contaría varias veces
        for c in range(len(titles)):
            if c in (g, k):
                continue
            own = {}
            for r in rows:
                if r[c] not in (None, ""):
                    own.setdefault((r[g], r[c]), []).append(r[k])
            twice = [v for v in own.values() if len(v) > 1]
            if twice and all(len(set(v)) == 1 for v in twice):
                g = None
                break
        if g is None:
            continue
        for r in rows:
            sums[r[g]] = sums.get(r[g], 0) + (r[k] or 0)
            each.setdefault(r[g], []).append(r[k])
        if not any(len(set(v)) > 1 for v in each.values()):     # el mismo en todos sus renglones: ya es el del grupo entero
            continue
        sums = {x: _round(v) for x, v in sums.items()}

        def there(rs):                                          # ¿ya lo dice otra hoja?
            at = {}
            for r in rs:
                for c in r:
                    if isinstance(c, str):
                        at.setdefault(c, []).append(r)
            return all(any(isinstance(c, (int, float)) and abs(c - v) < 0.01 for r in at.get(x, ()) for c in r) for x, v in sums.items())
        name = _total_of(titles[g])      # (en alemán, los nombres van siempre en mayúscula)
        if any(s != sheet and len(rs) <= len(sums) + 2 and there(rs) for s, _, rs in out + [x for x in book if x[0] not in [s for s, _, _ in out]] + more) or any(fold(s) == fold(name) for s, _, _ in out + more):
            continue
        more.append((name, [titles[g], titles[k]], [[x, v] for x, v in sums.items()]))
        a, b = ident(titles[g]), ident(titles[k])
        db.extra[name] = (sheet, 'SELECT %s, SUM(%s) AS %s FROM %s GROUP BY %s' % (a, b, b, ident(sheet, (), "t"), a))
        notes = notes + ["Fíjate: en «%s», «%s» es el importe de cada renglón. Lo que suma cada uno está en la hoja «%s», que he añadido: para decir un total copia ese, no sumes tú." % (sheet, titles[k], name)]
    return out + more, notes


def _run(db, files, queries, before, read, book, good={}):
    for p in files:
        db.load(p)
    for name, heads, rows in before:
        if ident(name, (), "t") not in db.tables:
            db.add(name, heads, rows)
    mine = {ident(s, (), "t") for s, _ in queries}
    for t in dict.fromkeys(x for _, sql in queries for x in _FROM.findall(fold(re.sub(r"'[^']*'", " ", sql)))):
        if t in read and t not in db.tables and t not in mine:      # la tabla de una llamada anterior, sin decir de qué archivo sale
            got = db.load(read[t])
            if t not in db.tables and len(got) == 1:            # «ventas_2» era la de febrero, y sola se llamaría «ventas»
                db.rename(got[0], t)
            db.notes.append("«%s» está en %s: se ha leído también." % (t, os.path.basename(read[t])))
    db.level()
    db.christen()
    out, notes, gone, judged = [], [], set(), {}
    stopped = lambda db: db.stop is not None and db.stop.is_set()
    for n, (sheet, sql) in enumerate(queries):
        waits = next((x for x in gone if re.search(r"\b%s\b" % re.escape(x), fold(re.sub(r"'[^']*'", " ", sql)))), "")
        if waits and not (db.tables.get(waits) or {}).get("from"):      # (ni con la de antes, que es la que se está corrigiendo)
            db.failed.append((sheet, "usa «%s», que no ha salido: repítela también." % waits))
            gone.add(ident(sheet, (), "t"))
            continue
        try:
            if not _FROM.search(fold(re.sub(r"'[^']*'", " ", sql))) and not re.search(r"\b(?:from|join)\b", fold(sql)):      # SELECT 'ERROR' AS ingrediente
                raise Bad("no sale de ninguna tabla: esa hoja solo diría lo que has escrito tú. Pon FROM con una de las tablas que hay, o no la hagas.")
            db.fixes, sql = [], db.after(sql, {c for t in db.used(sql) for c in db.tables[t]["cols"]})
            done, unsure = [], ""
            more = db.crossed(sql)                              # (antes de hacerla: con tablas grandes, cada fila con todas agotaba el tiempo)
            got = db.tried(more[0]) if more and more[0] else None
            if got:
                sql, done = more[0], more[1]
            else:
                db.fixes, unsure = [], more[2] if more else ""
            heads, fine = got or db.ask(sql, exact=True)
            for rx, new in db.fixes:                            # lo que se mira después, sobre la consulta que de verdad se hizo
                sql = _outside(rx, new, sql)
            more = db.unpacked(sql)
            got = db.tried(more[0]) if more else None
            if got:
                sql, (heads, fine) = more[0], got
                done = done + more[1]
            more = db.tiered(sql)
            got = db.tried(more[0]) if more else None
            if got and sorted(map(repr, got[1])) != sorted(map(repr, fine)):      # (con MAX y sin sumar nada más, da igual que salga repetido)
                sql, (heads, fine) = more[0], got
                done = done + more[1]
            for better in (db.spread, db.totalled, db.multiplied):         # (antes que nada: sin sumar o sin multiplicar no salía ninguna fila, y no se veía qué documentos sobraban)
                more = better(sql)
                got = db.tried(more[0]) if more else None
                if got:
                    sql, (heads, fine) = more[0], got
                    done = done + more[1]
            more = db.proven(sql, heads, fine, good[ident(sheet, (), "t")]) if ident(sheet, (), "t") in good else None
            if more:
                sql, (heads, fine) = more
                done = ["la cuenta que has escrito no daba lo mismo que la que ya estaba hecha y comprobada: he dejado la comprobada"]
            elif ident(sheet, (), "t") in good:
                more = db.tried(good[ident(sheet, (), "t")])
                if more and len(more[1]) != len(fine) and not _narrows(sql, good[ident(sheet, (), "t")]):          # (si lo ha cambiado a propósito, vale lo suyo)
                    notes.append("Fíjate: en «%s» te salen %d filas, y en la que ya estaba hecha y comprobada, %d. Si no lo has cambiado a propósito, repite esa hoja con SELECT * FROM %s." % (
                        sheet, len(fine), len(more[1]), ident(sheet, (), "t")))
            seen = db.misjudged(sql)
            better = next((x[2] for x in seen if x[2]), "")
            if better:
                sql, (heads, fine) = better, db.ask(better, exact=True)
            more = db.lacking(sql)
            got = db.tried(more[0]) if more else None
            k = got[0].index(ident(more[1])) if got and ident(more[1]) in got[0] else -1
            if got and all(isinstance(r[k], (int, float)) and r[k] >= 0 for r in got[1]):       # (entre dos fechas, lo que falta no es una resta)
                sql, (heads, fine) = more[0], got
                done.append("he añadido «%s»: lo que hace falta menos lo que hay" % more[1])
            notes += ["Fíjate: en «%s», %s." % (sheet, "; ".join(done))] if done else []
            rows = [[_round(v) for v in r] for r in fine]
            titles, lost = [db.title(h) for h in heads], db.lost(sql)
            if lost and not rows:
                raise Bad("no da ninguna fila. %s" % " ".join(lost))
        except Bad as e:
            if stopped(db):
                raise
            db.failed.append((sheet, str(e)))                   # las demás salen igual, menos las que la usaban
            gone.add(ident(sheet, (), "t"))
            continue
        notes += ["En «%s», ojo: %s" % (sheet, x) for x in [unsure, db.unseen(sql, rows)] if x] + ["Fíjate: en «%s», %s" % (sheet, x) for x in db.left_blank(sql)]
        for name, r, sums in db.loose(sql):
            notes.append(("En «%s», ojo: «%s» no está sumado, y en %s hay varios valores (de %s a %s): sale uno cualquiera. Usa SUM(…), o agrupa también por eso." if sums else
                          "Fíjate: en «%s», «%s» tiene varios valores en %s (%s, %s…) y solo sale uno. Usa GROUP_CONCAT(DISTINCT …), o agrupa también por eso.") % (
                sheet, db.title(name), "«%s»" % r[0] if r[0] not in ("", None) else "un mismo grupo", _round(r[2]), _round(r[3])))
        notes += ["Fíjate: en «%s», %s" % (sheet, x[2]) for x in db.unmultiplied(sql) if not x[3]]
        notes += ["En «%s», ojo: %s" % (sheet, x) for x in lost + db.only_counted(sql) + [x[2] for x in db.unmultiplied(sql) if x[3]] + (db.doubled(sql) if re.search(r"(?i)\b(?:sum|count|avg|total)\s*\(", sql) else [])]
        for x in seen:
            judged.setdefault(x[:2], []).append(sheet)
            if x[0]:
                db.why_wrong[sheet] = x[1]
        for w, why in db.stale.items():                         # avisado en la llamada anterior, y en esta la daba por buena
            if re.search(r"\b%s\b" % re.escape(ident(w, (), "t")), fold(sql)):
                db.wrong.add(sheet)
                db.why_wrong[sheet] = why
                notes.append("En «%s», ojo: sale de «%s», que quedó por repetir (%s). Corrige antes «%s»." % (sheet, w, why.rstrip("."), w))
        if any(x[0] for x in seen) or any(re.search(r"\b%s\b" % re.escape(ident(w, (), "t")), fold(sql)) for w in db.wrong):     # (o sale de una que está mal)
            db.wrong.add(sheet)
        if not rows:
            have = db.values(sql)
            notes.append("«%s» no da ninguna fila: ninguna cumple esas condiciones. Si no es lo que esperabas, revisa el WHERE.%s" % (sheet, " Lo que hay: " + "; ".join(have) + "." if have else ""))
        for k, h in enumerate(titles):                          # el total de un cliente en blanco: algo no casó
            blank = [r for r in rows if r[k] is None]
            if blank and any(isinstance(r[k], (int, float)) for r in rows):
                who = [str(next((c for c in r if c is not None), "?"))[:40] for r in blank]
                if all(w in db.doubtful(sql) for w in who):     # no es que no case: su documento no lo dice, y ya estaba señalado
                    notes.append("Fíjate: en «%s», %s sale sin «%s» porque su documento no lo dice: no lo cuentes y pregúntaselo al usuario." % (sheet, ", ".join(who[:6]), h))
                    continue
                notes.append("En «%s», %d de %d filas salen con «%s» vacío (%s): a esas les falta algo en las tablas que cruzas. Arréglalo antes de usarlas." % (
                    sheet, len(blank), len(rows), h, ", ".join(who[:6])))
        figures = [k for k in range(len(titles)) if any(isinstance(r[k], (int, float)) for r in rows)]
        shown = {fold(c) for r in rows if all(r[k] is not None for k in figures) for c in r if isinstance(c, str)}
        for a, ca, b, cb, alone in db.orphans(db.used(sql)):
            # (las facturas que no están en los pagos son las que se piden, y ahí salen; una «Harina» que en el inventario es «Harina de trigo», no)
            seeks = re.search(r"(?i)\bnot\s+in\s*\(\s*select\b|\bnot\s+exists\b|\bis\s+null\b", sql) or re.search(r"(?i)\bleft\s+join\b", sql) and _PAID.search(fold(" ".join([b.replace("_", " ")] + [y.replace("_", " ") for y in db.tables[b]["cols"]])))
            alone = [x for x in alone if not (seeks and fold(x) in shown) and "'%s'" % str(x).replace("'", "''") not in sql]
            if not alone:
                continue
            note = "En %s hay valores de «%s» que no están en %s: %s. En esa cuenta no entran o salen vacíos: díselo al usuario y no lo des por confirmado sin preguntarle." % (a, ca, b, ", ".join(str(x) for x in alone[:12]))
            if not any(", ".join(str(x) for x in alone[:12]) in n and " %s: " % b in n for n in notes):
                notes.append(note)
        out.append((sheet, titles, rows))
        name = ident(sheet, (), "t")
        if name in db.tables and db.tables[name]["from"]:       # una hoja que se llama como un archivo: el archivo manda
            if any(re.search(r"\b%s\b" % re.escape(name), fold(q)) for _, q in queries[n + 1:]):
                notes.append("La hoja «%s» se llama como el archivo %s: en las consultas de después, %s es el archivo entero y no lo que sale en esa hoja. Si querías la hoja, ponle otro nombre y repítelas." % (
                    sheet, db.tables[name]["from"], name))
            continue
        db.add(name, heads, fine)
    out, notes = _by_group(db, out, book, notes, dict(queries))
    if db.failed and not out:                                   # no ha salido nada: es un fallo
        e = Bad("%s\nTablas que hay:\n%s" % ("\n".join("«%s»: %s" % x for x in db.failed), db.describe()))
        e.failed = list(db.failed)
        raise e
    return db, out, db.notes + ["%s %s, %s" % ("En" if bad else "Fíjate: en", ", ".join("«%s»" % s for s in ss), text) for (bad, text), ss in judged.items()] + notes
