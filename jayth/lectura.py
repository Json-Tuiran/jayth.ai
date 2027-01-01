# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Leer documentos enteros, sin dependencias pesadas: Word, Excel, PowerPoint, PDF (también escaneados), OpenDocument, EPUB, RTF y
correos guardados (.eml, con sus adjuntos).

Un documento se abre una vez y se lee por partes (páginas, hojas, diapositivas) según se piden, así que da igual que tenga mil
páginas: quien lee pide un trozo (`start`, `limit`) o unas partes concretas (`pages`) y siempre se sabe cuánto queda.

Las páginas escaneadas no tienen texto dentro: se convierten en imagen y se leen con el reconocimiento de texto que ya trae cada
sistema (Windows.Media.Ocr, Vision en macOS, tesseract en Linux si está instalado). Todo ocurre en el equipo."""
import os, re, json, time, shutil, hashlib, datetime, tempfile, threading, zipfile, subprocess
import xml.etree.ElementTree as ET
from collections import OrderedDict
from . import osys

WORD = (".docx", ".docm", ".dotx")
SHEETS = (".xlsx", ".xlsm", ".xltx")
SLIDES = (".pptx", ".pptm", ".ppsx")
OPEN = (".odt", ".ods", ".odp")
EXTS = WORD + SHEETS + SLIDES + OPEN + (".pdf", ".epub", ".rtf", ".eml")
OLD = {".doc": "docx", ".xls": "xlsx", ".ppt": "pptx"}
PART_MAX = 400_000_000            # un trozo de un .docx/.xlsx que ocupe más que esto descomprimido es un archivo malicioso


def _tag(e):
    return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def _att(e, name, default=None):
    """Un atributo por su nombre corto, lleve el espacio de nombres que lleve."""
    for k, v in e.attrib.items():
        if k.rsplit("}", 1)[-1] == name:
            return v
    return default


def _zip_part(z, name):
    i = z.getinfo(name)
    if i.file_size > PART_MAX:
        raise RuntimeError("El documento es demasiado grande por dentro (%d MB en %s)." % (i.file_size // 1_000_000, name))
    return z.read(name)


def _xml(z, name):
    """Un XML del documento ya leído, o None si no está o está roto."""
    try:
        return ET.fromstring(_zip_part(z, name))
    except (KeyError, ET.ParseError):
        return None


def _rels(z, part):
    """{Id: destino} de las relaciones de una parte (con la ruta ya resuelta dentro del zip; los enlaces, tal cual)."""
    d, n = os.path.split(part)
    root = _xml(z, "%s/_rels/%s.rels" % (d, n))
    out = {}
    for r in root if root is not None else ():
        t = r.get("Target") or ""
        if r.get("TargetMode") != "External":
            t = t.lstrip("/") if t.startswith("/") else os.path.normpath(os.path.join(d, t)).replace("\\", "/")
        out[r.get("Id")] = t
    return out


def _md_table(rows):
    """Filas → tabla Markdown (con su línea de cabecera), todas con las mismas columnas."""
    rows = [[" ".join(c.replace("\n", " / ").split()).replace("|", "\\|") for c in r] for r in rows]
    n = max((len(r) for r in rows), default=0)
    if not n:
        return ""
    lines = ["| " + " | ".join(r + [""] * (n - len(r))) + " |" for r in rows]
    return "\n".join([lines[0], "|" + " --- |" * n] + lines[1:])


# ---------------------------------------------------------------- un documento
class Document:
    """Un documento abierto. Las partes se leen al pedirlas y se guardan para la próxima vez."""
    unit, units, title = "", "", ""          # «página», «páginas» y el nombre con el que empieza cada una

    def __init__(self, path):
        self.path, self.n, self.parts, self.lock = path, 1, {}, threading.RLock()
        self.notes = []                      # avisos para quien lee (páginas escaneadas que no se pudieron leer…)

    def read_part(self, i, ocr, stop):
        raise NotImplementedError

    def head(self, i):
        return "--- %s %d ---\n" % (self.title, i + 1) if self.title else ""

    def name(self, i):
        return ""

    def part(self, i, ocr=True, stop=None):
        with self.lock:
            if i not in self.parts:
                self.parts[i] = self.read_part(i, ocr, stop)
            return self.head(i) + self.parts[i]

    def pick(self, spec):
        """«1-5,8», «3», «7-» o el nombre de una hoja → índices de las partes."""
        if spec in (None, "", []):
            return list(range(self.n))
        if isinstance(spec, (list, tuple)):
            spec = ",".join(str(s) for s in spec)
        out = []
        for s in [x.strip() for x in str(spec).split(",") if x.strip()]:
            named = [i for i in range(self.n) if self.name(i) and self.name(i).lower() == s.lower().strip("«»\"'")]
            m = re.fullmatch(r"(\d+)?\s*(-|–|a)?\s*(\d+)?", s)
            if named:
                out += named
            elif m and (m.group(1) or m.group(3)):
                a = int(m.group(1) or 1)
                b = int(m.group(3)) if m.group(3) else (self.n if m.group(2) else a)
                out += range(max(1, a) - 1, min(self.n, b))
            else:
                raise RuntimeError("No entiendo pages=«%s». Usa números («1-5,8»)%s." % (
                    s, " o el nombre de una hoja: " + ", ".join(self.name(i) for i in range(min(self.n, 30))) if self.name(0) else ""))
        if not out:
            raise RuntimeError("El documento tiene %d %s: no hay «%s»." % (self.n, self.units or "partes", spec))
        return list(dict.fromkeys(out))

    def read(self, limit, start=0, pages=None, ocr=True, stop=None):
        """Un trozo de como mucho `limit` caracteres desde `start`: {text, next (None si no queda nada), first, last (partes leídas)}."""
        idx, pos, got, size, first, last = self.pick(pages), 0, [], 0, None, None
        for k, i in enumerate(idx):
            t = self.part(i, ocr, stop) + ("\n\n" if k < len(idx) - 1 else "")
            if pos + len(t) > start and size < limit:
                piece = t[max(0, start - pos):][:limit - size]
                got.append(piece)
                size += len(piece)
                first, last = i if first is None else first, i
            pos += len(t)
            if size >= limit:
                break
        end = start + size
        more = end < pos or (idx and i != idx[-1])
        text = "".join(got)
        if more and size > 200:                          # el corte, entre líneas o al menos entre palabras
            cut = text.rfind("\n", size * 3 // 4)
            cut = cut if cut > 0 else text.rfind(" ", size * 9 // 10)
            if cut > 0:
                text, end = text[:cut + 1], start + cut + 1
        return {"text": text, "next": end if more else None, "first": first, "last": last}

    def full(self, ocr=False, stop=None):
        return "\n\n".join(self.part(i, ocr, stop) for i in range(self.n))

    def size(self):
        return sum(len(t) for t in self.parts.values())


# ---------------------------------------------------------------- Word
class Word(Document):
    def read_part(self, i, ocr, stop):
        with zipfile.ZipFile(self.path) as z:
            return _Docx(z).text()


class _Docx:
    def __init__(self, z):
        self.z, self.links, self.styles, self.lists, self.nums, self.count = z, _rels(z, "word/document.xml"), {}, {}, {}, {}
        self.refs = []
        st = _xml(z, "word/styles.xml")
        for s in st if st is not None else ():
            if _tag(s) == "style":
                name = next((_att(x, "val") or "" for x in s if _tag(x) == "name"), "").lower()
                m = re.match(r"(?:heading|título|titulo|encabezado) ?(\d)", name)
                self.styles[_att(s, "styleId")] = int(m.group(1)) if m else 1 if name == "title" else 0
                num = next((x for x in s.iter() if _tag(x) == "numPr"), None)
                if num is not None:                           # «Lista con viñetas»: la viñeta la pone el estilo, no el párrafo
                    self.lists[_att(s, "styleId")] = self._num(num)
        nu = _xml(z, "word/numbering.xml")
        abstract = {}
        for a in nu if nu is not None else ():
            if _tag(a) == "abstractNum":
                abstract[_att(a, "abstractNumId")] = {
                    _att(l, "ilvl"): next((_att(x, "val") for x in l if _tag(x) == "numFmt"), "bullet") for l in a if _tag(l) == "lvl"}
            elif _tag(a) == "num":
                ref = next((_att(x, "val") for x in a if _tag(x) == "abstractNumId"), "")
                self.nums[_att(a, "numId")] = abstract.get(ref, {})

    @staticmethod
    def _num(e):
        d = {_tag(y): _att(y, "val") for y in e}
        return d.get("numId") or "0", d.get("ilvl") or "0"

    def text(self):
        root = _xml(self.z, "word/document.xml")
        if root is None:
            raise RuntimeError("El documento de Word está dañado: no se encuentra su texto.")
        out = self.blocks(next((b for b in root if _tag(b) == "body"), root))
        names = self.z.namelist()
        for part, label in (("word/footnotes.xml", "Notas al pie"), ("word/endnotes.xml", "Notas al final"), ("word/comments.xml", "Comentarios")):
            r = _xml(self.z, part) if part in names else None
            items = []
            for n in r if r is not None else ():
                t = " ".join("\n".join(self.blocks(n)).split())
                if t and _att(n, "type") not in ("separator", "continuationSeparator"):
                    items.append("[%s] %s%s" % (_att(n, "id"), (_att(n, "author") + ": ") if _att(n, "author") else "", t))
            if items:
                out += ["", "%s:" % label] + items
        for kind, label in (("header", "Encabezado"), ("footer", "Pie de página")):
            seen = []
            for n in sorted(x for x in names if re.match(r"word/%s\d*\.xml$" % kind, x)):
                r = _xml(self.z, n)
                t = " · ".join(x for x in self.blocks(r) if x.strip()) if r is not None else ""
                if t and t not in seen:
                    seen.append(t)
            if seen:
                out += ["", "%s: %s" % (label, " | ".join(seen))]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()

    def blocks(self, parent):
        out = []
        for e in parent:
            t = _tag(e)
            if t == "p":
                out.append(self.para(e))
            elif t == "tbl":
                rows = []
                for r in e:
                    if _tag(r) == "tr":
                        rows.append(["\n".join(x for x in self.blocks(c) if x.strip()) for c in self.cells(r)])
                out += ["", _md_table(rows), ""]
            elif t not in ("sectPr", "del", "Fallback", "pPr", "tcPr"):
                out += self.blocks(e)
        return out

    def cells(self, row):
        for c in row:
            if _tag(c) == "tc":
                yield c
            elif _tag(c) in ("sdt", "sdtContent", "customXml", "ins"):
                yield from self.cells(c)

    def para(self, p):
        level, item = 0, None
        for pr in p:
            if _tag(pr) == "pPr":
                for x in pr:
                    if _tag(x) == "pStyle":
                        level, item = self.styles.get(_att(x, "val"), 0), self.lists.get(_att(x, "val"))
                    elif _tag(x) == "outlineLvl":
                        level = min(9, int(_att(x, "val") or 8) + 1) % 10
                    elif _tag(x) == "numPr":
                        item = self._num(x)
        buf = []
        self.runs(p, buf)
        t = "".join(buf).strip()
        if not t:
            return ""
        if level:
            return "%s %s" % ("#" * min(level, 6), " ".join(t.split()))
        if item and item[0] != "0":
            deep = int(item[1]) if item[1].isdigit() else 0
            if self.nums.get(item[0], {}).get(item[1], "bullet") in ("bullet", "none"):
                return "  " * deep + "- " + t
            c = self.count.setdefault(item[0], {})
            c[deep] = c.get(deep, 0) + 1
            for k in [k for k in c if k > deep]:
                del c[k]
            return "  " * deep + "%d. %s" % (c[deep], t)
        return t

    def runs(self, e, buf):
        for x in e:
            t = _tag(x)
            if t == "t":
                buf.append(x.text or "")
            elif t == "tab":
                buf.append("\t")
            elif t in ("br", "cr"):
                buf.append("\n")
            elif t == "noBreakHyphen":
                buf.append("-")
            elif t in ("footnoteReference", "endnoteReference", "commentReference"):
                buf.append("[%s]" % _att(x, "id"))
            elif t == "docPr" and _att(x, "descr"):
                buf.append("[imagen: %s]" % " ".join(_att(x, "descr").split())[:300])
            elif t == "hyperlink":
                at = len(buf)
                self.runs(x, buf)
                url = self.links.get(_att(x, "id") or "", "")
                if re.match(r"(?i)(https?|mailto):", url) and url not in "".join(buf[at:]):
                    buf.append(" (%s)" % url)
            elif t == "p":                                # un cuadro de texto dentro del párrafo
                buf.append("\n" + self.para(x))
            elif t == "tbl":
                buf.append("\n" + "\n".join(self.blocks([x])))
            elif t not in ("pPr", "rPr", "del", "delText", "instrText", "Fallback", "fldData"):
                self.runs(x, buf)


# ---------------------------------------------------------------- Excel
_DATE_IDS = set(range(14, 23)) | set(range(27, 37)) | set(range(45, 48)) | set(range(50, 59))
_REF = re.compile(r"(\$?[A-Z]{1,3})(\$?)(\d+)(?![\d(])")


def column(n):
    """0 → A, 26 → AA."""
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _col_of(ref):
    n = 0
    for ch in ref:
        if not ch.isalpha():
            break
        n = n * 26 + ord(ch.upper()) - 64
    return n - 1


def _date_kind(num_id, code):
    """'' si el formato no es de fecha; si lo es: «f» (fecha), «h» (hora), «fh» o «d» (duración, como [h]:mm)."""
    if code is None:
        return "" if num_id not in _DATE_IDS else "h" if num_id in (18, 19, 20, 21, 45, 47) else "fh" if num_id == 22 else "d" if num_id == 46 else "f"
    if re.search(r"\[h+\]|\[m+\]", code, re.I):
        return "d"
    c = re.sub(r'"[^"]*"|\\.|_.|\*.|\[[^\]]*\]', "", code.split(";")[0]).lower()
    if "general" in c or "#" in c or "0" in re.sub(r"s\.0+", "s", c):
        return ""
    return ("f" if re.search(r"[dy]|mmm", c) or re.fullmatch(r"\W*m+\W*", c) else "") + ("h" if re.search(r"[hs]", c) else "")


def _date(v, kind, d1904):
    if kind == "d":
        m = round(v * 1440)
        return "%d:%02d" % (m // 60, m % 60)
    base = datetime.datetime(1904, 1, 1) if d1904 else datetime.datetime(1899, 12, 31 if v < 60 else 30)
    t = base + datetime.timedelta(seconds=round(v * 86400))
    clock = t.strftime("%H:%M:%S" if t.second else "%H:%M")
    if kind == "h" or (kind == "fh" and v < 1):
        return clock
    return t.strftime("%Y-%m-%d") + ((" " + clock) if kind == "fh" or t.hour or t.minute else "")


class Excel(Document):
    unit, units, title = "hoja", "hojas", "Hoja"

    def __init__(self, path):
        super().__init__(path)
        with zipfile.ZipFile(path) as z:
            wb, rels = _xml(z, "xl/workbook.xml"), _rels(z, "xl/workbook.xml")
            self.sheets, self.d1904, self.strings = [], False, None
            for e in wb.iter() if wb is not None else ():
                if _tag(e) == "sheet":
                    target = rels.get(_att(e, "id"), "")
                    if "worksheets/" in target:                  # (una hoja que es solo un gráfico no tiene celdas)
                        self.sheets.append((e.get("name") or "", target, e.get("state") in ("hidden", "veryHidden")))
                elif _tag(e) == "workbookPr":
                    self.d1904 = _att(e, "date1904") in ("1", "true")
            if not self.sheets:                                  # libro sin índice legible: las hojas que haya
                names = [n for n in z.namelist() if re.match(r"xl/worksheets/[^/]+\.xml$", n)]
                self.sheets = [("Hoja %d" % k, n, False) for k, n in enumerate(sorted(names, key=lambda n: [int(x) for x in re.findall(r"\d+", n)]), 1)]
            self.formats = self._formats(_xml(z, "xl/styles.xml"))
        self.n = len(self.sheets)

    def _formats(self, st):
        """Por cada estilo de celda: («» | f | h | fh | d, es porcentaje)."""
        codes, out = {}, []
        for e in st.iter() if st is not None else ():
            if _tag(e) == "numFmt":
                codes[int(_att(e, "numFmtId") or 0)] = _att(e, "formatCode") or ""
        for e in st if st is not None else ():
            if _tag(e) == "cellXfs":
                for x in e:
                    n = int(_att(x, "numFmtId") or 0)
                    out.append((_date_kind(n, codes.get(n)), n in (9, 10) or "%" in codes.get(n, "")))
        return out

    def name(self, i):
        return self.sheets[i][0]

    def head(self, i):
        name, _, hidden = self.sheets[i]
        return "--- Hoja %d de %d: «%s»%s ---\n" % (i + 1, self.n, name, " (oculta)" if hidden else "")

    def _strings(self, z):
        if self.strings is None:
            out = []
            if "xl/sharedStrings.xml" in z.namelist():
                _zip_part_size(z, "xl/sharedStrings.xml")
                with z.open("xl/sharedStrings.xml") as f:
                    for _, e in ET.iterparse(f):
                        if _tag(e) == "si":
                            out.append(self._rich(e))
                            e.clear()
            self.strings = out
        return self.strings

    @staticmethod
    def _rich(e):
        """El texto de una cadena con formatos, sin la guía de pronunciación de los textos japoneses."""
        return "".join(t.text or "" for x in e for t in ([x] if _tag(x) == "t" else x if _tag(x) == "r" else ()) if _tag(t) == "t")

    def _value(self, c, val, strings):
        kind = c.get("t")
        if kind == "s":
            return strings[int(val)] if val.isdigit() and int(val) < len(strings) else val
        if kind == "b":
            return "VERDADERO" if val == "1" else "FALSO"
        if kind in ("str", "e", "d", "inlineStr") or not val:
            return val
        try:
            v = float(val)
            style = int(c.get("s") or 0)
            date, pct = self.formats[style] if style < len(self.formats) else ("", False)
            if date and 0 <= v < 2958466:
                return _date(v, date, self.d1904)
            if pct:
                return "%.10g%%" % (v * 100)
            return "%d" % v if v == int(v) and abs(v) < 1e15 else "%.15g" % v
        except (ValueError, OverflowError):
            return val

    def read_part(self, i, ocr, stop):
        """Una fila por línea: su número y las celdas separadas por tabuladores, cada una en su columna (la primera línea dice cuál).
        Una fórmula se muestra junto a su valor; si las filas siguientes repiten la misma, no se repite."""
        with zipfile.ZipFile(self.path) as z:
            strings, target = self._strings(z), self.sheets[i][1]
            _zip_part_size(z, target)
            rows, wide, r, prev, same, sheet = [], 0, 0, {}, False, None
            with z.open(target) as f:
                for ev, e in ET.iterparse(f, events=("start", "end")):
                    t = _tag(e)
                    if ev == "start":
                        sheet = e if t == "sheetData" else sheet
                        continue
                    if t != "row":
                        continue
                    r = int(e.get("r") or r + 1)
                    cells, at, formulas = {}, -1, {}
                    for c in e:
                        at = _col_of(c.get("r")) if c.get("r") else at + 1
                        val, formula = "", None
                        for x in c:
                            if _tag(x) == "v":
                                val = x.text or ""
                            elif _tag(x) == "is":
                                val = self._rich(x)
                            elif _tag(x) == "f":
                                formula = x
                        val = self._value(c, val, strings)
                        if formula is not None:
                            if formula.text:
                                rel = _REF.sub(lambda m: m.group(1) + (m.group(3) if m.group(2) else "[%d]" % (int(m.group(3)) - r)), formula.text)
                                formulas[at] = rel
                                if val and prev.get(at) == rel:
                                    same = True
                                else:
                                    val = "%s [=%s]" % (val, formula.text) if val else "=" + formula.text
                            else:                                    # fórmula compartida: la escribe su primera celda
                                formulas[at], same = prev.get(at), True
                        if val:
                            cells[at] = re.sub(r"[ \t]*[\r\n]+[ \t]*", " / ", val).replace("\t", " ")
                    prev = formulas
                    if cells:
                        last = max(cells)
                        wide = max(wide, last + 1)
                        rows.append("%d\t%s" % (r, "\t".join(cells.get(k, "") for k in range(last + 1))))
                    if sheet is not None:
                        sheet.clear()                                # una hoja de un millón de filas no se queda entera en memoria
                    if len(rows) % 5000 == 4999 and stop is not None and stop.is_set():
                        raise RuntimeError("Lectura cancelada.")
            notes = self._comments(z, target)
        if not rows:
            return "(hoja vacía)" + notes
        return "fila\t" + "\t".join(column(k) for k in range(wide)) + "\n" + "\n".join(rows) + (
            "\n(Una fórmula que se repite en las filas siguientes solo se muestra la primera vez.)" if same else "") + notes

    def _comments(self, z, target):
        out = []
        for part in _rels(z, target).values():
            if re.search(r"/comments[^/]*\.xml$", part):
                root = _xml(z, part)
                for e in root.iter() if root is not None else ():
                    if _tag(e) == "comment":
                        out.append("%s: %s" % (e.get("ref"), " ".join("".join(x.text or "" for x in e.iter() if _tag(x) == "t").split())))
        return "\nComentarios:\n" + "\n".join(out) if out else ""


def _zip_part_size(z, name):
    if z.getinfo(name).file_size > PART_MAX * 4:
        raise RuntimeError("La hoja ocupa demasiado (%d MB): ábrela con run_python (pandas) por trozos." % (z.getinfo(name).file_size // 1_000_000))


# ---------------------------------------------------------------- PowerPoint
class Slides(Document):
    unit, units, title = "diapositiva", "diapositivas", "Diapositiva"

    def __init__(self, path):
        super().__init__(path)
        with zipfile.ZipFile(path) as z:
            pr, rels = _xml(z, "ppt/presentation.xml"), _rels(z, "ppt/presentation.xml")
            order = [rels.get(_att(e, "id")) for lst in (pr if pr is not None else ()) if _tag(lst) == "sldIdLst" for e in lst if _tag(e) == "sldId"]
            # (el atributo id de la diapositiva y el r:id se llaman igual sin su espacio de nombres: se queda con el que apunta a algo)
            if None in order or not order:
                ids = [[v for v in e.attrib.values() if v in rels] for lst in (pr if pr is not None else ()) if _tag(lst) == "sldIdLst" for e in lst]
                order = [rels[v[0]] for v in ids if v]
            names = set(z.namelist())
            self.files = [n for n in order if n in names] or sorted(
                (n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))
        self.n = len(self.files)

    def read_part(self, i, ocr, stop):
        with zipfile.ZipFile(self.path) as z:
            root = _xml(z, self.files[i])
            if root is None:
                return "(no se pudo leer)"
            out = ["(oculta)"] if root.get("show") == "0" else []
            self._shapes(root, out)
            for part in _rels(z, self.files[i]).values():
                if "/notesSlides/" in part:
                    note, r = [], _xml(z, part)
                    if r is not None:
                        self._shapes(r, note, notes=True)
                    if any(n.strip() for n in note):
                        out += ["Notas: " + "\n".join(note)]
            return "\n".join(x for x in out if x.strip())

    def _shapes(self, e, out, notes=False):
        for x in e:
            t = _tag(x)
            if t in ("sp", "graphicFrame", "pic"):
                kind = next((_att(p, "type") or "body" for p in x.iter() if _tag(p) == "ph"), "")
                if kind in ("sldNum", "dt", "ftr", "hdr", "sldImg"):
                    continue
                table = next((g for g in x.iter() if _tag(g) == "tbl"), None)
                if table is not None:
                    out.append(_md_table([["\n".join(self._paras(c)) for c in r if _tag(c) == "tc"] for r in table if _tag(r) == "tr"]))
                    continue
                ps = self._paras(x)
                if ps and kind in ("title", "ctrTitle") and not notes:
                    ps = ["# " + " ".join(ps)]
                if t == "pic":
                    alt = next((_att(p, "descr") for p in x.iter() if _tag(p) == "cNvPr"), "")
                    ps = ["[imagen: %s]" % " ".join(alt.split())[:300]] if alt else []
                out += ps
            elif t != "Fallback":
                self._shapes(x, out, notes)

    @staticmethod
    def _paras(e):
        out = []
        for p in e.iter():
            if _tag(p) != "p":
                continue
            lvl = next((int(_att(x, "lvl") or 0) for x in p if _tag(x) == "pPr"), 0)
            t = "".join((x.text or "") if _tag(x) == "t" else "\n" if _tag(x) == "br" else "\t" if _tag(x) == "tab" else "" for x in p.iter())
            if t.strip():
                out.append("  " * lvl + t.strip())
        return out


# ---------------------------------------------------------------- OpenDocument (LibreOffice)
class Open(Document):
    """Texto (.odt), hojas (.ods) y presentaciones (.odp)."""

    def __init__(self, path):
        super().__init__(path)
        with zipfile.ZipFile(path) as z:
            root = _xml(z, "content.xml")
        body = next((e for e in root.iter() if _tag(e) in ("text", "spreadsheet", "presentation") and "office" in e.tag), None) if root is not None else None
        if body is None:
            raise RuntimeError("El documento está dañado: no se encuentra su contenido.")
        kind = _tag(body)
        self.items = [body] if kind == "text" else [e for e in body if _tag(e) == ("table" if kind == "spreadsheet" else "page")]
        if kind != "text":
            self.unit, self.units, self.title = ("hoja", "hojas", "Hoja") if kind == "spreadsheet" else ("diapositiva", "diapositivas", "Diapositiva")
        self.kind, self.n = kind, max(1, len(self.items))

    def name(self, i):
        return (_att(self.items[i], "name") or "") if self.kind == "spreadsheet" and self.items else ""

    def head(self, i):
        return "--- Hoja %d de %d: «%s» ---\n" % (i + 1, self.n, self.name(i)) if self.name(i) else super().head(i)

    def read_part(self, i, ocr, stop):
        if not self.items:
            return ""
        if self.kind == "spreadsheet":
            return self._sheet(self.items[i])
        return re.sub(r"\n{3,}", "\n\n", "\n".join(self._blocks(self.items[i]))).strip()

    def _inline(self, e):
        out = [e.text or ""]
        for x in e:
            t = _tag(x)
            out.append("\t" if t == "tab" else "\n" if t == "line-break" else " " * int(_att(x, "c") or 1) if t == "s" else
                       "" if t in ("annotation", "tracked-changes") else self._inline(x))
            out.append(x.tail or "")
        return "".join(out)

    def _blocks(self, e, deep=-1):
        out = []
        for x in e:
            t = _tag(x)
            if t == "h":
                out.append("#" * min(6, int(_att(x, "outline-level") or 1)) + " " + self._inline(x).strip())
            elif t == "p":
                out.append(("  " * deep + "- " if deep >= 0 else "") + self._inline(x).strip())
            elif t == "list":
                out += self._blocks(x, deep + 1)
            elif t == "table":
                out += ["", _md_table([["\n".join(self._blocks(c)) for c in r if _tag(c) == "table-cell"] for r in x.iter() if _tag(r) == "table-row"]), ""]
            elif t == "notes":
                n = " ".join(b for b in self._blocks(x) if b.strip())
                out += ["Notas: " + n] if n else []
            elif t not in ("tracked-changes", "forms", "sequence-decls"):
                out += self._blocks(x, deep)
        return out

    def _sheet(self, table):
        rows, r, wide = [], 0, 0
        for row in (x for x in table.iter() if _tag(x) == "table-row"):
            cells, at = {}, 0
            for c in row:
                if _tag(c) not in ("table-cell", "covered-table-cell"):
                    continue
                n = int(_att(c, "number-columns-repeated") or 1)
                kind = _att(c, "value-type")
                val = ((_att(c, "date-value") or "").replace("T", " ") if kind == "date" else _att(c, "value") if kind in ("float", "currency") else None) or \
                    " / ".join(self._inline(p).strip() for p in c if _tag(p) == "p")
                f = re.sub(r"\[\.([^\]]+)\]", lambda m: m.group(1).replace(".", ""), re.sub(r"^\w+:", "", _att(c, "formula") or ""))
                val = "%s [%s]" % (val, f) if f and val else f or val
                for k in range(min(n, 1000) if val else 0):
                    cells[at + k] = val.replace("\t", " ")
                at += n
            n = int(_att(row, "number-rows-repeated") or 1)
            for k in range(min(n, 1000) if cells else 0):
                wide = max(wide, max(cells) + 1)
                rows.append("%d\t%s" % (r + k + 1, "\t".join(cells.get(j, "") for j in range(max(cells) + 1))))
            r += n
        return ("fila\t" + "\t".join(column(k) for k in range(wide)) + "\n" + "\n".join(rows)) if rows else "(hoja vacía)"


# ---------------------------------------------------------------- libros electrónicos y RTF
class Epub(Document):
    unit, units, title = "capítulo", "capítulos", "Capítulo"

    def __init__(self, path):
        super().__init__(path)
        with zipfile.ZipFile(path) as z:
            c = _xml(z, "META-INF/container.xml")
            opf = next((_att(e, "full-path") for e in c.iter() if _tag(e) == "rootfile"), "") if c is not None else ""
            root = _xml(z, opf) if opf else None
            if root is None:
                raise RuntimeError("El libro está dañado: no se encuentra su índice.")
            items = {e.get("id"): os.path.normpath(os.path.join(os.path.dirname(opf), e.get("href") or "")).replace("\\", "/")
                     for e in root.iter() if _tag(e) == "item"}
            names = set(z.namelist())
            self.files = [items[e.get("idref")] for e in root.iter() if _tag(e) == "itemref" and items.get(e.get("idref")) in names]
        self.n = max(1, len(self.files))

    def read_part(self, i, ocr, stop):
        from .tools import html_to_text
        if not self.files:
            return ""
        with zipfile.ZipFile(self.path) as z:
            return html_to_text(_zip_part(z, self.files[i]).decode("utf-8", "replace"), True)


class Rtf(Document):
    _SKIP = {"fonttbl", "colortbl", "stylesheet", "info", "pict", "object", "header", "footer", "generator", "themedata", "listtable",
             "listoverridetable", "rsidtbl", "datastore", "xmlnstbl", "latentstyles"}

    def read_part(self, i, ocr, stop):
        with open(self.path, "rb") as f:
            raw = f.read().decode("latin-1")
        m = re.search(r"\\ansicpg(\d+)", raw)
        cp = "cp" + m.group(1) if m else "cp1252"
        out, stack, skip, uc, jump = [], [], False, 1, 0
        for m in re.finditer(r"\\([a-z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\(\*|[^a-z])|([{}])|([^\\{}\r\n]+)", raw):
            word, num, hexa, sym, brace, text = m.groups()
            if brace == "{":
                stack.append((skip, uc))
            elif brace == "}":
                skip, uc = stack.pop() if stack else (False, 1)
            elif sym == "*" or word in self._SKIP:
                skip = True
            elif skip:
                continue
            elif word == "uc":
                uc = int(num or 1)
            elif word == "u" and num:
                out.append(chr(int(num) % 65536))
                jump = uc
            elif word in ("par", "line", "row", "sect", "page"):
                out.append("\n")
            elif word in ("tab", "cell"):
                out.append("\t")
            elif hexa:
                if jump:
                    jump -= 1
                    continue
                try:
                    out.append(bytes([int(hexa, 16)]).decode(cp, "replace"))
                except LookupError:
                    out.append(bytes([int(hexa, 16)]).decode("cp1252", "replace"))
            elif text:
                text, jump = text[jump:], 0
                out.append(text)
            elif sym in ("{", "}", "\\"):
                out.append(sym)
            elif sym == "~":
                out.append(" ")
        t = "".join(out).encode("utf-16", "surrogatepass").decode("utf-16", "replace")
        return re.sub(r"\n{3,}", "\n\n", t).strip()


# ---------------------------------------------------------------- PDF
class Pdf(Document):
    unit, units, title = "página", "páginas", "Página"
    AHEAD = 6                        # páginas escaneadas que se leen de una vez (arrancar el lector de texto es lo que más tarda)

    def __init__(self, path):
        super().__init__(path)
        try:
            from pypdf import PdfReader
        except ImportError:
            raise RuntimeError("Para leer PDF hace falta el paquete pypdf (pip install pypdf).")
        try:
            self.r = PdfReader(path)
            if self.r.is_encrypted and not self.r.decrypt(""):
                raise RuntimeError("El PDF está protegido con contraseña: hace falta una copia sin ella.")
            self.n = len(self.r.pages)
        except RuntimeError:
            raise
        except Exception as e:
            raise RuntimeError("No se pudo abrir el PDF (¿está dañado o a medias?): %s: %s" % (type(e).__name__, e))
        self.scans, self.scanned = _load_scans(path), []

    def _plain(self, i):
        """(texto de la página, si parece escaneada: casi sin letras y con una imagen, o letras que no se pueden descifrar)."""
        try:
            p = self.r.pages[i]
            t = (p.extract_text() or "").strip()
        except Exception as e:
            return "(no se pudo leer esta página: %s)" % type(e).__name__, True
        letters = sum(c.isalnum() for c in t)
        if letters >= 25 and t.count("\ufffd") + len(re.findall(r"\(cid:\d+\)|/g\d+", t)) * 3 < letters // 4:
            return t, False
        try:
            res = p.get("/Resources")
            pics = (res.get_object() if res is not None else {}).get("/XObject")
            return t, bool(pics is not None and len(pics.get_object())) or "\ufffd" in t or "(cid:" in t
        except Exception:
            return t, False

    def read_part(self, i, ocr, stop):
        t, scan = self._plain(i)
        if not scan:
            return t
        if str(i) not in self.scans and ocr:
            todo, k = [i], i + 1
            while k < self.n and len(todo) < self.AHEAD:
                if k not in self.parts and str(k) not in self.scans:
                    more, s = self._plain(k)
                    if s:
                        todo.append(k)
                    else:
                        self.parts[k] = more
                k += 1
                if k - i > self.AHEAD * 2:
                    break
            got = ocr_pdf(self.path, todo, stop)
            if got:
                self.scans.update({str(p): x for p, x in got.items()})
                _save_scans(self.path, self.scans)
        if str(i) in self.scans:
            best = tidy_ocr(self.scans[str(i)])                     # (también lo guardado antes de saber corregirlo)
            return (best if len(best) > len(t) else t) or "(página sin texto)"
        if i not in self.scanned:
            self.scanned.append(i)
        return t + ("\n" if t else "") + "(página escaneada: es una imagen, sin texto dentro)"

    def part(self, i, ocr=True, stop=None):
        with self.lock:
            if ocr and i in self.scanned and i in self.parts and ocr_engine():     # se buscó sin reconocer el texto y ahora sí se pide
                self.scanned.remove(i)
                del self.parts[i]
            return super().part(i, ocr, stop)

    def full(self, ocr=False, stop=None):
        t = super().full(ocr, stop)
        try:
            fields = {k: v for k, v in (self.r.get_form_text_fields() or {}).items() if v}
        except Exception:
            fields = {}
        return t + ("\n\nCampos rellenos del formulario:\n" + "\n".join("%s: %s" % kv for kv in fields.items()) if fields else "")


def page_images(path, pages, dpi=150, folder=None, stop=None):
    """Páginas de un PDF como PNG: [(página, ruta)]. [] si aquí no hay con qué dibujarlas."""
    folder = folder or tempfile.mkdtemp(prefix="jayth_pdf_")
    out = []
    try:
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtPdf import QPdfDocument
        d = QPdfDocument(None)
        if d.load(path) != QPdfDocument.Error.None_:
            raise RuntimeError
        for i in pages:
            if stop is not None and stop.is_set():
                break
            s = d.pagePointSize(i)
            k = min(dpi / 72.0, 4000.0 / max(1.0, s.width(), s.height()))
            img = d.render(i, QSize(max(1, int(s.width() * k)), max(1, int(s.height() * k))))
            sheet = QImage(img.size(), QImage.Format_RGB32)          # el papel es blanco; pdfium lo deja transparente
            sheet.fill(0xFFFFFFFF)
            p = QPainter(sheet)
            p.drawImage(0, 0, img)
            p.end()
            f = os.path.join(folder, "p%05d.png" % i)
            if sheet.save(f):
                out.append((i, f))
        d.close()
        return out
    except (ImportError, RuntimeError):
        pass
    tool = shutil.which("pdftoppm")                                   # Linux: poppler
    for i in pages if tool else ():
        f = os.path.join(folder, "p%05d" % i)
        subprocess.run([tool, "-r", str(dpi), "-f", str(i + 1), "-l", str(i + 1), "-singlefile", "-png", path, f], capture_output=True, timeout=60)
        if os.path.isfile(f + ".png"):
            out.append((i, f + ".png"))
    return out


# ---------------------------------------------------------------- reconocimiento de texto del sistema
_PS_OCR = r"""$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$as = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, $type) { $t = $as.MakeGenericMethod($type).Invoke($null, @($op)); [void]$t.Wait(60000); $t.Result }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) {
  $l = @([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages)[0]
  if ($l) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($l) }
}
if (-not $engine) { exit 3 }
$out = @()
foreach ($p in (Get-Content -Raw -Encoding UTF8 $env:JAYTH_OCR_IN | ConvertFrom-Json)) {
  try {
    $file = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p)) ([Windows.Storage.StorageFile])
    $s = Wait-Op ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $d = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $b = Wait-Op ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $r = Wait-Op ($engine.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult])
    $lines = @($r.Lines | ForEach-Object {
      $w = @($_.Words); $f = $w[0].BoundingRect; $z = $w[-1].BoundingRect
      $h = ($w | ForEach-Object { $_.BoundingRect.Height } | Measure-Object -Maximum).Maximum
      , @($_.Text, [int]$f.X, [int]$f.Y, [int]($z.X + $z.Width), [int]$h) })
    $s.Dispose()
    $out += @{ ok = $true; lines = $lines }
  } catch { $out += @{ ok = $false; lines = @() } }
}
[System.IO.File]::WriteAllText($env:JAYTH_OCR_OUT, (ConvertTo-Json -Compress -Depth 5 -InputObject @($out)), (New-Object System.Text.UTF8Encoding $false))
"""
_JXA_OCR = r"""ObjC.import('Vision'); ObjC.import('Foundation');
function run(argv) {
  return JSON.stringify(argv.map(function (p) {
    const h = $.VNImageRequestHandler.alloc.initWithURLOptions($.NSURL.fileURLWithPath(p), $.NSDictionary.dictionary);
    const r = $.VNRecognizeTextRequest.alloc.init;
    r.recognitionLevel = 0; r.usesLanguageCorrection = true;
    try { r.automaticallyDetectsLanguage = true; } catch (e) {}
    if (!h.performRequestsError($.NSArray.arrayWithObject(r), null)) return { ok: false, lines: [] };
    const lines = [], n = Number(r.results.count);
    for (let i = 0; i < n; i++) {
      const o = r.results.objectAtIndex(i), b = o.boundingBox, t = o.topCandidates(1);
      if (Number(t.count)) lines.push([ObjC.unwrap(t.objectAtIndex(0).string), Math.round(b.origin.x * 10000),
        Math.round((1 - b.origin.y - b.size.height) * 10000), Math.round((b.origin.x + b.size.width) * 10000), Math.round(b.size.height * 10000)]);
    }
    return { ok: true, lines: lines };
  }));
}"""


def ocr_engine():
    """Con qué puede leer este equipo el texto de una imagen: «windows», «vision», «tesseract» o «» (con nada)."""
    if osys.WIN:
        return "windows"
    if osys.MAC:
        return "vision"
    return "tesseract" if shutil.which("tesseract") else ""


def ocr_help():
    """Qué decir cuando no se pudo leer una imagen."""
    if osys.WIN:
        return "Windows no tiene ningún idioma con reconocimiento de texto instalado (Configuración › Hora e idioma › Idioma y región › añadir uno)."
    if osys.MAC:
        return "El reconocimiento de texto de macOS no respondió (hace falta macOS 11 o posterior)."
    return "Para leer páginas escaneadas en Linux instala tesseract (por ejemplo: sudo apt install tesseract-ocr tesseract-ocr-spa)."


def _layout(lines):
    """Los renglones que da el sistema ([texto, x, y, x final, alto]) en orden de lectura: los que están a la misma altura (celdas de
    una tabla, columnas de una factura) van en la misma línea, separados por tabuladores."""
    rows = []
    for l in sorted(lines, key=lambda l: (l[2], l[1])):
        row = next((r for r in reversed(rows[-4:]) if abs((r[0][2] + r[0][4] / 2) - (l[2] + l[4] / 2)) < max(4, min(r[0][4], l[4]) * 0.5)
                    and all(l[1] >= c[3] or l[3] <= c[1] for c in r)), None)
        if row is None:
            rows.append([l])
        else:
            row.append(l)
    return "\n".join("\t".join(c[0] for c in sorted(r, key=lambda c: c[1])) for r in rows)


# Lo que el reconocimiento de texto confunde siempre igual: el 0 con «()», el 1 con «l» o «I»… En un precio o en una fecha, eso cambia el dato.
_GROUPED = re.compile(r"\d{1,3}(?:([.,' ])\d{3})(?:\1\d{3})*(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?")
# (un espacio solo sigue la cifra si al lado hay un punto o una coma: «$ 500 | 3» son dos columnas, y «$ 5 l», cinco pesos el litro)
_MONEY = re.compile(r"([$€£])[ \t]?([\dlI|O()](?:(?:[\dlI|O().,]|(?<=[.,]) (?=[\dlI|O(])| (?=[.,][\dlI|O( ])|(?<=[$€£ ][\dlI|]) (?=[\dlI|O]{1,2} ?[.,]))*[\dlI|O()])?)")
_ZEROS = re.compile(r"(?<![\w(])\d[\d.,]*(?:\(\)[\d.,]*)+")
_ONE_OF = re.compile(r"\b[Il|](?= (?:de|of|di) (?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|janeiro|fevereiro|maio|junho|julho|setembro|outubro|"
                     r"novembro|dezembro|gennaio|febbraio|aprile|maggio|giugno|luglio|settembre|ottobre|dicembre)\b)", re.I)


def tidy_ocr(text):
    """Corrige las confusiones de letra y número que no dejan duda: solo si lo que sale es una cifra bien escrita. Lo demás se queda como está."""
    def digits(s):
        s = re.sub(r"[lI|]", "1", s.replace("()", "0").replace("O", "0"))
        s = re.sub(r" +(?=[.,])|(?<=[.,]) +|(?<=\d) (?=\d{1,2}(?:[ .,]|$))", "", s)
        return s if _GROUPED.fullmatch(s) else None

    def money(m):
        if not re.search(r"[lI|O(]", m.group(2)):
            return m.group(0)
        n = digits(m.group(2))
        return m.group(1) + n if n else m.group(0)

    def zeros(m):
        s = m.group(0).rstrip(".,")
        n = digits(s)
        return n + m.group(0)[len(s):] if n and len(n) > 4 else m.group(0)
    t = _ZEROS.sub(zeros, _MONEY.sub(money, text or ""))
    t = re.sub(r"\b(primero|uno|una|un) \([lI|]\)", r"\1 (1)", _ONE_OF.sub("1", t))
    return re.sub(r"\bN\.0 (?=\d)", "N.º ", re.sub(r"\bEI(?= [a-záéíóúñ])", "El", t))


def ocr_images(files, stop=None):
    """El texto de cada imagen (None donde no se pudo). None si este equipo no sabe leer texto en imágenes."""
    got = _ocr_images(files, stop)
    return got and [t and tidy_ocr(t) for t in got]


def _ocr_images(files, stop=None):
    kind = ocr_engine()
    if not kind or not files:
        return None
    if kind == "tesseract":
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=20).stdout.split()
        from .i18n import LANG
        want = {"es": "spa", "en": "eng", "pt": "por", "fr": "fra", "de": "deu", "it": "ita", "ja": "jpn", "zh": "chi_sim"}
        use = [x for x in dict.fromkeys([want.get(str(LANG)[:2], "eng"), "spa", "eng"]) if x in langs]
        out = []
        for f in files:
            if stop is not None and stop.is_set():
                out.append(None)
                continue
            r = subprocess.run(["tesseract", f, "-"] + (["-l", "+".join(use)] if use else []), capture_output=True, timeout=180)
            out.append(r.stdout.decode("utf-8", "replace").strip() if r.returncode == 0 else None)
        return out
    d = tempfile.mkdtemp(prefix="jayth_ocr_")
    try:
        if kind == "windows":
            src, dst, ps1 = (os.path.join(d, n) for n in ("in.json", "out.json", "ocr.ps1"))
            with open(src, "w", encoding="utf-8") as f:
                json.dump([os.path.abspath(p) for p in files], f, ensure_ascii=False)
            with open(ps1, "w", encoding="utf-8-sig") as f:
                f.write(_PS_OCR)
            cmd, env = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", ps1], dict(os.environ, JAYTH_OCR_IN=src, JAYTH_OCR_OUT=dst)
        else:
            dst = os.path.join(d, "out.json")
            cmd, env = ["osascript", "-l", "JavaScript", "-e", _JXA_OCR] + [os.path.abspath(p) for p in files], None
        with open(dst if kind == "vision" else os.devnull, "wb") as f:
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.DEVNULL, env=env,
                                 **({"creationflags": osys.NO_WINDOW} if osys.WIN else {}))
            end = time.time() + 60 + 30 * len(files)
            while p.poll() is None:
                if time.time() > end or (stop is not None and stop.is_set()):
                    p.kill()
                    p.wait()
                    return None
                time.sleep(0.05)
        with open(dst, encoding="utf-8") as f:
            got = json.load(f)
        return [_layout(g["lines"]) if g.get("ok") else None for g in (got if isinstance(got, list) else [got])]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    finally:
        shutil.rmtree(d, ignore_errors=True)


def ocr_pdf(path, pages, stop=None):
    """{página: texto} de páginas escaneadas; {} si no se pudo."""
    if not ocr_engine():
        return {}
    d = tempfile.mkdtemp(prefix="jayth_pdf_")
    try:
        imgs = page_images(path, pages, 200, d, stop)
        got = ocr_images([f for _, f in imgs], stop) if imgs else None
        return {i: t for (i, _), t in zip(imgs, got or []) if t is not None}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _scan_file(path):
    from . import paths
    st = os.stat(path)
    key = "%s|%d|%d" % (os.path.normcase(os.path.abspath(path)), st.st_mtime_ns, st.st_size)
    return os.path.join(paths.HOME, "cache", "paginas", hashlib.sha256(key.encode("utf-8", "replace")).hexdigest()[:32] + ".json")


def _load_scans(path):
    """Lo ya reconocido de este mismo archivo otro día (leer cien páginas escaneadas tarda un minuto: solo una vez)."""
    try:
        with open(_scan_file(path), encoding="utf-8") as f:
            return dict(json.load(f))
    except (OSError, ValueError):
        return {}


def _save_scans(path, scans):
    try:
        f = _scan_file(path)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f + ".tmp", "w", encoding="utf-8") as h:
            json.dump(scans, h, ensure_ascii=False)
        os.replace(f + ".tmp", f)
        d = os.path.dirname(f)
        for x in sorted((os.path.join(d, n) for n in os.listdir(d)), key=os.path.getmtime)[:-60]:
            os.remove(x)
    except OSError:
        pass


# ---------------------------------------------------------------- lo que usan los demás
_CACHE, _LOCK = OrderedDict(), threading.Lock()
KEEP_CHARS = 30_000_000


class Mail(Document):
    """Un correo guardado: quién, a quién, cuándo, el asunto y el texto; y, aparte, el texto de cada adjunto que se sepa leer."""
    unit, units = "parte", "partes"

    def __init__(self, path):
        super().__init__(path)
        import email, email.policy
        with open(path, "rb") as f:
            self.msg = email.message_from_binary_file(f, policy=email.policy.default)
        if not self.msg.keys():
            raise RuntimeError("No es un correo válido: no tiene remitente, fecha ni asunto.")
        self.files = [(p.get_filename() or "adjunto %d" % (k + 1), p) for k, p in enumerate(self.msg.iter_attachments())] if self.msg.is_multipart() else []
        self.n = 1 + len(self.files)

    def name(self, i):
        return self.files[i - 1][0] if i else ""

    def head(self, i):
        return "--- Adjunto: %s ---\n" % self.files[i - 1][0] if i else ""

    @staticmethod
    def _content(p):
        try:
            c = p.get_content()
        except (LookupError, KeyError, ValueError):                # un juego de caracteres que no existe: lo que se pueda
            c = (p.get_payload(decode=True) or b"").decode("utf-8", "replace")
        return c if isinstance(c, (str, bytes)) else ""

    def read_part(self, i, ocr, stop):
        if i:
            return self._attached(*self.files[i - 1], ocr, stop)
        m, out = self.msg, []
        for k, label in (("From", "De"), ("To", "Para"), ("Cc", "Copia"), ("Date", "Fecha"), ("Subject", "Asunto")):
            if m[k]:
                out.append("%s: %s" % (label, " ".join(str(m[k]).split())))
        if self.files:
            out.append("Adjuntos: " + ", ".join(n for n, _ in self.files))
        body = m.get_body(preferencelist=("plain", "html"))
        text = self._content(body) if body is not None else ""
        if isinstance(text, str) and body is not None and body.get_content_type() == "text/html":
            from .tools import html_to_text
            text = html_to_text(text)
        return "\n".join(out) + "\n\n" + (text if isinstance(text, str) else "").replace("\r\n", "\n").strip()

    def _attached(self, name, p, ocr, stop):
        from . import conocimiento
        ext = os.path.splitext(name)[1].lower()
        if ext in conocimiento.TEXT_EXT:
            c = self._content(p)
            return (c if isinstance(c, str) else c.decode("utf-8", "replace")).strip()
        image = ext in (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff")
        if (ext not in EXTS and not image) or ext == ".eml":
            return "(%s: no se puede leer su texto)" % (ext or "adjunto sin extensión")
        if image and not ocr:
            return "(imagen: su texto se lee al abrir el correo)"
        fd, tmp = tempfile.mkstemp(ext, "jayth_adjunto_")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(p.get_payload(decode=True) or b"")
            if image:
                got = ocr_images([tmp], stop)
                return "\n".join(str(x) for x in (got.values() if isinstance(got, dict) else got or []) if x).strip()
            return full_text(tmp, ocr, stop).strip()
        except Exception as e:                                     # un adjunto roto o con contraseña no impide leer el correo
            return "(no se pudo leer: %s)" % (str(e) or type(e).__name__)[:200]
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass


def open_document(path):
    """El documento, abierto (o el que ya se abrió, si el archivo no ha cambiado). RuntimeError con un motivo claro si no se puede."""
    ext = os.path.splitext(path)[1].lower()
    cls = (Word if ext in WORD else Excel if ext in SHEETS else Slides if ext in SLIDES else Open if ext in OPEN else
           {".pdf": Pdf, ".epub": Epub, ".rtf": Rtf, ".eml": Mail}.get(ext))
    if cls is None:
        raise RuntimeError(_unsupported(path, ext))
    st = os.stat(path)
    key = (os.path.normcase(os.path.abspath(path)), st.st_mtime_ns, st.st_size)
    with _LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]
    try:
        d = cls(path)
    except zipfile.BadZipFile:
        with open(path, "rb") as f:
            old = f.read(4) == b"\xd0\xcf\x11\xe0"
        raise RuntimeError("El documento está protegido con contraseña (o es del formato antiguo de Office): hace falta una copia sin ella."
                           if old else "No es un %s válido: está dañado o se guardó a medias." % ext)
    with _LOCK:
        _CACHE[key] = d
        while len(_CACHE) > 1 and (len(_CACHE) > 200 or sum(x.size() for x in list(_CACHE.values())) > KEEP_CHARS):
            _CACHE.popitem(last=False)
    return d


def _unsupported(path, ext):
    if ext in OLD:
        return ("%s es el formato antiguo de Office, que no se puede leer directamente. Conviértelo a .%s: con LibreOffice, «soffice --headless "
                "--convert-to %s archivo%s», o abriéndolo en Office y guardándolo con el formato nuevo." % (ext, OLD[ext], OLD[ext], ext))
    try:                                                   # según lo que es de verdad: texto → read_file; binario → mirar sus bytes
        with open(path, "rb") as f:
            binary = b"\0" in f.read(4096)
    except OSError:
        binary = False
    if binary:
        return ("Formato no soportado: %s, y es un archivo binario (read_file tampoco lo lee). Para ver sus primeros bytes usa run_command (%s); "
                "si es de un programa concreto, ábrelo con él (open_target)." % (
                    ext or "sin extensión", "Format-Hex -Path 'archivo' | Select-Object -First 8" if osys.WIN else "xxd archivo | head"))
    return "Formato no soportado: %s. Parece texto: léelo con read_file." % (ext or "sin extensión")


def full_text(path, ocr=False, stop=None):
    """Todo el texto de un documento. Sin `ocr`, las páginas escaneadas solo salen si ya se leyeron antes (para buscar deprisa)."""
    return open_document(path).full(ocr, stop)


def excerpt(path, limit):
    """Lo que se adjunta a un mensaje: (texto, qué falta o ""). Las páginas escaneadas no se reconocen aquí (el mensaje se está
    enviando y puede tardar minutos): se dice cuáles son, y el agente las lee si le hacen falta."""
    d = open_document(path)
    r = d.read(max(1, int(limit)), ocr=False)
    more = []
    if r["next"] is not None:
        more.append("solo se ve el principio: sigue con read_document y start=%d" % r["next"])
    if getattr(d, "scanned", None):
        more.append("hay páginas escaneadas (%s): read_document lee su texto" % ", ".join(str(i + 1) for i in sorted(d.scanned)[:20]))
    return r["text"], "; ".join(more)


def read_document(path, limit=60000, start=0, stop=None):
    """Un trozo del texto; si queda más, lo dice al final con el `start` por el que seguir."""
    d = open_document(path)
    r = d.read(max(1, int(limit)), max(0, int(start or 0)), stop=stop)
    if r["next"] is None:
        return r["text"]
    where = " (%s %d de %d)" % (d.unit, r["last"] + 1, d.n) if d.unit and r["last"] is not None else ""
    return r["text"].rstrip() + "\n…[el documento sigue%s: read_document con start=%d]" % (where, r["next"])
