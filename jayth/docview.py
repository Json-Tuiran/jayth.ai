# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Vistas de lectura del editor de Jayth Code.

- Markdown formateado (títulos, listas, tablas, código, imágenes relativas) en una columna cómoda de leer.
- Documentos de Office en modo lectura: Word (títulos, negrita, listas, tablas, imágenes, enlaces), Excel (cada hoja
  en su pestaña, como tabla, con fechas y números legibles) y PowerPoint (cada diapositiva como una tarjeta con su título, viñetas,
  tablas e imágenes).
- PDF con el visor del navegador integrado (páginas y zoom); sin navegador, su texto.
- Imágenes ajustadas a la ventana con zoom; SVG dibujado; HTML como página; CSV como tabla.
- Audio y vídeo con su reproductor (Qt Multimedia con FFmpeg): MP4, MOV, MKV, WebM, AVI, MP3, WAV, M4A, FLAC, OGG…
Las de texto (Markdown, HTML, SVG, CSV) también se pueden ver como código y editar; las demás son de solo lectura."""
import os, re, csv, html, io, zipfile, hashlib, datetime, posixpath
import xml.etree.ElementTree as ET
from PySide6.QtCore import Qt, QUrl, QSize, Signal, QByteArray, QAbstractTableModel, QModelIndex
from PySide6.QtGui import QPixmap, QPainter, QDesktopServices, QFont, QKeySequence, QGuiApplication
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextBrowser, QScrollArea, QFrame, QToolButton,
                               QTableView, QTabBar, QAbstractItemView, QSlider)
from . import paths
from .theme import C, icon, pix, css as _scaled
from .i18n import tr

TEXT_PREVIEW = {".md", ".markdown", ".html", ".htm", ".svg", ".csv"}      # texto con vista previa (y «Código» para editarlo)
DOCS = {".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".pdf"}             # solo lectura
DOC_KIND = {".docx": tr("Documento de Word"), ".docm": tr("Documento de Word"), ".xlsx": tr("Hoja de Excel"), ".xlsm": tr("Hoja de Excel"),
            ".pptx": tr("Presentación de PowerPoint"), ".pdf": tr("Documento PDF"), ".md": "Markdown", ".markdown": "Markdown",
            ".html": tr("Página web"), ".htm": tr("Página web"), ".svg": tr("Dibujo SVG"), ".csv": tr("Tabla CSV")}
MAX_DOC = 80 * 1024 * 1024
AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".oga", ".opus", ".wma", ".aif", ".aiff", ".mka"}
VIDEO = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".wmv", ".mpg", ".mpeg", ".3gp", ".ogv", ".m2ts"}   # sin .ts/.mts: son TypeScript
MEDIA = AUDIO | VIDEO
DOC_KIND.update({e: tr("Audio") for e in AUDIO})
DOC_KIND.update({e: tr("Vídeo") for e in VIDEO})

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"


def esc(s):
    return html.escape(s or "", quote=True)


# ---------------------------------------------------------------- utilidades de los paquetes de Office (zip + xml)
def _xml(z, name):
    try:
        return ET.fromstring(z.read(name))
    except (KeyError, ET.ParseError):
        return None


def _rels(z, name):
    """Relaciones de una parte del paquete: {id: ruta dentro del zip (o URL externa)}."""
    folder, base = posixpath.split(name)
    root = _xml(z, posixpath.join(folder, "_rels", base + ".rels"))
    out = {}
    if root is None:
        return out
    for r in root.iter(PR + "Relationship"):
        t = r.get("Target") or ""
        if r.get("TargetMode") == "External":
            out[r.get("Id")] = t
        else:
            out[r.get("Id")] = posixpath.normpath(posixpath.join(folder, t)).lstrip("/") if not t.startswith("/") else t.lstrip("/")
    return out


def _cache_dir(path):
    try:
        key = "%s|%s" % (os.path.abspath(path), os.path.getmtime(path))
    except OSError:
        key = path
    d = os.path.join(paths.DATA, "cache", "vistas", hashlib.sha1(key.encode("utf-8")).hexdigest()[:16])
    os.makedirs(d, exist_ok=True)
    return d


def _media(z, name, cache):
    """Saca una imagen del documento a la caché y devuelve su URL local (o None)."""
    try:
        data = z.read(name)
    except KeyError:
        return None
    dst = os.path.join(cache, re.sub(r"[^\w.-]", "_", name))
    if not os.path.isfile(dst):
        with open(dst, "wb") as f:
            f.write(data)
    if dst.lower().endswith((".emf", ".wmf")):                # formatos de Windows que no se pueden dibujar aquí
        return None
    return QUrl.fromLocalFile(dst).toString()


# ---------------------------------------------------------------- Word
def docx_html(path):
    cache = _cache_dir(path)
    with zipfile.ZipFile(path) as z:
        doc = _xml(z, "word/document.xml")
        if doc is None:
            raise ValueError(tr("no es un documento de Word válido"))
        rels = _rels(z, "word/document.xml")
        styles, style_num, based = {}, {}, {}
        st = _xml(z, "word/styles.xml")
        if st is not None:
            for s in st.iter(W + "style"):
                sid = s.get(W + "styleId")
                n = s.find(W + "name")
                styles[sid] = (n.get(W + "val") if n is not None else "").lower()
                b = s.find(W + "basedOn")
                if b is not None:
                    based[sid] = b.get(W + "val")
                npr = s.find(W + "pPr/" + W + "numPr")         # estilos de lista («List Bullet», «Lista con viñetas»…)
                if npr is not None and npr.find(W + "numId") is not None:
                    il = npr.find(W + "ilvl")
                    style_num[sid] = (npr.find(W + "numId").get(W + "val"), il.get(W + "val") if il is not None else "0")

        def num_of_style(sid):
            for _ in range(8):                           # el estilo puede heredar la lista de otro
                if not sid:
                    return None
                if sid in style_num:
                    return style_num[sid]
                sid = based.get(sid)
            return None
        fmts = {}                                       # (numId, nivel) -> formato de la lista
        nb = _xml(z, "word/numbering.xml")
        if nb is not None:
            absf = {}
            for an in nb.iter(W + "abstractNum"):
                for lvl in an.iter(W + "lvl"):
                    f = lvl.find(W + "numFmt")
                    absf[(an.get(W + "abstractNumId"), lvl.get(W + "ilvl"))] = f.get(W + "val") if f is not None else "bullet"
            for num in nb.iter(W + "num"):
                a = num.find(W + "abstractNumId")
                if a is not None:
                    for (aid, lv), f in absf.items():
                        if aid == a.get(W + "val"):
                            fmts[(num.get(W + "numId"), lv)] = f
        counters = {}

        def run_html(r):
            pr = r.find(W + "rPr")
            out = []
            for ch in r:
                t = ch.tag
                if t == W + "t":
                    out.append(esc(ch.text))
                elif t == W + "tab":
                    out.append("&emsp;")
                elif t in (W + "br", W + "cr"):
                    out.append("<hr>" if ch.get(W + "type") == "page" else "<br>")
                elif t == W + "drawing":
                    for b in ch.iter(A + "blip"):
                        url = _media(z, rels.get(b.get(R + "embed"), ""), cache)
                        if url:
                            ext = next(ch.iter(WP + "extent"), None)
                            wpx = int(int(ext.get("cx", "0")) / 9525) if ext is not None else 0
                            out.append('<img src="%s"%s>' % (url, (' width="%d"' % min(640, wpx)) if wpx else ' width="480"'))
            s = "".join(out)
            if pr is not None and s:
                on = lambda tag: pr.find(W + tag) is not None and pr.find(W + tag).get(W + "val") not in ("0", "false", "none")
                if on("b"):
                    s = "<b>%s</b>" % s
                if on("i"):
                    s = "<i>%s</i>" % s
                if on("u"):
                    s = "<u>%s</u>" % s
                if on("strike"):
                    s = "<s>%s</s>" % s
                v = pr.find(W + "vertAlign")
                if v is not None and v.get(W + "val") in ("superscript", "subscript"):
                    s = "<%s>%s</%s>" % (v.get(W + "val")[:3], s, v.get(W + "val")[:3])
            return s

        def inline(node):
            out = []
            for ch in node:
                t = ch.tag
                if t == W + "r":
                    out.append(run_html(ch))
                elif t == W + "hyperlink":
                    target = rels.get(ch.get(R + "id"), "")
                    inner = inline(ch)
                    out.append('<a href="%s">%s</a>' % (esc(target), inner) if target.startswith(("http", "mailto")) else inner)
                elif t in (W + "ins", W + "smartTag", W + "fldSimple", W + "sdt", W + "sdtContent", W + "customXml"):
                    out.append(inline(ch))
            return "".join(out)

        def para(p):
            pr = p.find(W + "pPr")
            text = inline(p)
            sname, lvl_tag, num = "", None, None
            if pr is not None:
                ps = pr.find(W + "pStyle")
                if ps is not None:
                    sname = styles.get(ps.get(W + "val"), ps.get(W + "val", "")).lower()
                    num = num_of_style(ps.get(W + "val"))
                npr = pr.find(W + "numPr")
                if npr is not None and npr.find(W + "numId") is not None:
                    il = npr.find(W + "ilvl")
                    num = (npr.find(W + "numId").get(W + "val"), il.get(W + "val") if il is not None else (num[1] if num else "0"))
                jc = pr.find(W + "jc")
                align = {"center": "center", "right": "right", "end": "right", "both": "justify"}.get(jc.get(W + "val") if jc is not None else "")
            else:
                align = None
            m = re.match(r"(heading|título|titulo|überschrift|titre)\s*(\d)", sname)
            if m:
                lvl_tag = "h%d" % min(6, int(m.group(2)))
            elif sname in ("title", "título", "titulo"):
                lvl_tag = "h1"
            elif sname in ("subtitle", "subtítulo", "subtitulo"):
                lvl_tag = "h3"
            if not text.strip():
                return "<p>&nbsp;</p>" if not lvl_tag and not num else ""
            if lvl_tag:
                return "<%s>%s</%s>" % (lvl_tag, text, lvl_tag)
            if num and num[0] != "0":
                f = fmts.get(num, "bullet")
                lv = int(num[1] or 0)
                key = num[0]
                cnt = counters.setdefault(key, [0] * 10)
                cnt[lv] += 1
                for k in range(lv + 1, 10):
                    cnt[k] = 0
                n = cnt[lv]
                mark = ("•◦▪"[lv % 3] if f == "bullet" else
                        "%s." % (chr(96 + (n - 1) % 26 + 1) if f == "lowerLetter" else chr(64 + (n - 1) % 26 + 1) if f == "upperLetter" else n))
                return '<p style="margin-left:%dpx; margin-top:2px; margin-bottom:2px">%s&nbsp; %s</p>' % (18 + 22 * lv, mark, text)
            return '<p%s>%s</p>' % ((' align="%s"' % align) if align else "", text)

        def table(t):
            rows = []
            for fila in t.findall(W + "tr"):
                cells = []
                for tc in fila.findall(W + "tc"):
                    span = tc.find(W + "tcPr/" + W + "gridSpan")
                    inner = "".join(para(p) for p in tc.findall(W + "p")) or "&nbsp;"
                    inner = re.sub(r"^<p[^>]*>|</p>$", "", inner) if inner.count("<p") == 1 else inner
                    cells.append("<td%s>%s</td>" % ((' colspan="%s"' % span.get(W + "val")) if span is not None else "", inner))
                rows.append("<tr>%s</tr>" % "".join(cells))
            return '<table border="1" cellspacing="0" cellpadding="6" width="100%%">%s</table>' % "".join(rows)

        body = doc.find(W + "body")
        out = []
        for el in (body if body is not None else []):
            if el.tag == W + "p":
                out.append(para(el))
            elif el.tag == W + "tbl":
                out.append(table(el))
            elif el.tag == W + "sdt":
                for p in el.iter(W + "p"):
                    out.append(para(p))
        return "".join(out) or tr("<p><i>(documento vacío)</i></p>")


# ---------------------------------------------------------------- Excel
def _col_index(ref):
    letters = re.match(r"[A-Z]+", ref or "")
    n = 0
    for ch in (letters.group(0) if letters else "A"):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    if f.is_integer() and abs(f) < 1e15:
        return "%d" % f
    return "%.10g" % f


MAX_ROWS, MAX_COLS = 200_000, 512         # por hoja: más no se lee de un vistazo, y su programa lo abre entero


def _dates(z):
    """Estilos de celda que son fechas (Excel las guarda como un número de días)."""
    out, sty = set(), _xml(z, "xl/styles.xml")
    if sty is None:
        return out
    custom = {nf.get("numFmtId"): nf.get("formatCode", "") for nf in sty.iter(S + "numFmt")}
    xfs = sty.find(S + "cellXfs")
    for i, xf in enumerate(xfs.findall(S + "xf") if xfs is not None else []):
        fid = xf.get("numFmtId", "0")
        code = re.sub(r'"[^"]*"|\[[^\]]*\]', "", custom.get(fid, ""))
        if (fid.isdigit() and (14 <= int(fid) <= 22 or 45 <= int(fid) <= 47)) or (fid in custom and re.search(r"[dmy]", code, re.I) and not re.search(r"0[.,]0", code)):
            out.add(str(i))
    return out


def _cell(c, shared, dates):
    """El valor de una celda como se lee en la hoja."""
    t, v, f = c.get("t"), c.find(S + "v"), c.find(S + "f")
    v = v.text if v is not None else None
    if v is None and f is not None and f.text:             # fórmula sin resultado guardado: se muestra la fórmula
        return "=" + f.text
    if t == "s" and v is not None and v.isdigit() and int(v) < len(shared):
        return shared[int(v)]
    if t == "inlineStr":
        return "".join(x.text or "" for x in c.iter(S + "t"))
    if t == "b":
        return tr("VERDADERO") if v == "1" else tr("FALSO")
    if t in (None, "n") and v is not None:
        if c.get("s") in dates:
            try:
                return (datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(v))).strftime("%d/%m/%Y")
            except (ValueError, OverflowError):
                pass
        return _num(v)
    return v or ""


def xlsx_sheets(path, max_rows=MAX_ROWS, max_cols=MAX_COLS):
    """Las hojas de un libro de Excel: [(nombre, filas, filas que no se leyeron)], cada fila una lista de textos."""
    with zipfile.ZipFile(path) as z:
        wb = _xml(z, "xl/workbook.xml")
        if wb is None:
            raise ValueError(tr("no es una hoja de Excel válida"))
        rels, dates = _rels(z, "xl/workbook.xml"), _dates(z)
        ss = _xml(z, "xl/sharedStrings.xml")
        shared = ["".join(t.text or "" for t in si.iter(S + "t")) for si in ss.findall(S + "si")] if ss is not None else []
        out, sheets = [], wb.find(S + "sheets")
        for sh in (sheets.findall(S + "sheet") if sheets is not None else []):
            rows, more = [], 0
            try:
                part = z.open(rels.get(sh.get(R + "id")) or "")
            except KeyError:                               # un gráfico a toda página u otra cosa sin celdas
                out.append((sh.get("name") or tr("Hoja"), rows, more))
                continue
            with part:
                for _ev, row in ET.iterparse(part):        # fila a fila: una hoja enorme no se carga entera en memoria
                    if row.tag != S + "row":
                        continue
                    n = row.get("r")
                    n = int(n) if n and n.isdigit() else len(rows) + 1
                    if n > max_rows:
                        more += 1
                        row.clear()
                        continue
                    vals = []
                    for k, c in enumerate(row.findall(S + "c")):
                        ci = _col_index(c.get("r")) if c.get("r") else k
                        if ci < max_cols:
                            v = _cell(c, shared, dates)
                            if v:
                                vals += [""] * (ci + 1 - len(vals))
                                vals[ci] = v
                    row.clear()
                    if vals:
                        rows += [[] for _ in range(n - 1 - len(rows))]         # las filas vacías no se guardan en el archivo
                        rows.append(vals)
            out.append((sh.get("name") or tr("Hoja"), rows, more))
        return out


# ---------------------------------------------------------------- PowerPoint
def pptx_html(path):
    cache = _cache_dir(path)
    with zipfile.ZipFile(path) as z:
        pres = _xml(z, "ppt/presentation.xml")
        if pres is None:
            raise ValueError(tr("no es una presentación de PowerPoint válida"))
        prels = _rels(z, "ppt/presentation.xml")
        ids = pres.find(P + "sldIdLst")
        order = [prels.get(s.get(R + "id")) for s in (ids.findall(P + "sldId") if ids is not None else [])]
        out = []
        for n, name in enumerate([o for o in order if o], 1):
            root = _xml(z, name)
            if root is None:
                continue
            rels = _rels(z, name)
            title, parts = "", []
            for el in root.iter():
                if el.tag == P + "sp":
                    ph = el.find(".//" + P + "ph")
                    paras = []
                    for p in el.iter(A + "p"):
                        txt = "".join(esc(t.text) if t.tag == A + "t" else "<br>" for t in p.iter() if t.tag in (A + "t", A + "br"))
                        if txt.strip():
                            ppr = p.find(A + "pPr")
                            paras.append((int(ppr.get("lvl", "0")) if ppr is not None else 0, txt))
                    if not paras:
                        continue
                    if ph is not None and ph.get("type") in ("title", "ctrTitle") and not title:
                        title = " ".join(t for _, t in paras)
                    elif ph is not None and ph.get("type") == "subTitle":
                        parts.append('<p><i>%s</i></p>' % " ".join(t for _, t in paras))
                    else:
                        many = len(paras) > 1 or (ph is not None and ph.get("type") in (None, "body", "obj"))
                        for lv, t in paras:
                            parts.append('<p style="margin-left:%dpx; margin-top:2px; margin-bottom:2px">%s%s</p>' % (
                                22 * lv, ("•&nbsp; " if lv == 0 else "◦&nbsp; ") if many else "", t))
                elif el.tag == P + "pic":
                    b = next(el.iter(A + "blip"), None)
                    url = _media(z, rels.get(b.get(R + "embed"), ""), cache) if b is not None else None
                    if url:
                        parts.append('<p><img src="%s" width="420"></p>' % url)
                elif el.tag == A + "tbl":
                    rows = []
                    for fila in el.findall(A + "tr"):
                        rows.append("<tr>%s</tr>" % "".join("<td>%s</td>" % ("<br>".join(esc("".join(t.text or "" for t in p.iter(A + "t")))
                                                                                      for p in tc.iter(A + "p")) or "&nbsp;") for tc in fila.findall(A + "tc")))
                    parts.append('<table border="1" cellspacing="0" cellpadding="5">%s</table>' % "".join(rows))
            out.append('<table width="100%%" cellspacing="0" cellpadding="18" border="1" style="margin-bottom:14px"><tr><td>'
                       '<p style="color:%s; font-size:%s">%s</p>%s%s</td></tr></table><p>&nbsp;</p>' % (
                           C["faint"], _scaled("9pt"), tr("Diapositiva %d") % n, ("<h2>%s</h2>" % title) if title else "", "".join(parts) or tr("<p><i>(sin texto)</i></p>")))
        return "".join(out) or tr("<p><i>(presentación vacía)</i></p>")


# ---------------------------------------------------------------- piezas de la interfaz
class Reader(QTextBrowser):
    """Lectura de texto con formato (Markdown, Word, PowerPoint): columna centrada de ancho cómodo, enlaces que
    se abren fuera y las imágenes relativas a la carpeta del archivo."""
    open_file = Signal(str)
    COL = 860

    def __init__(self, base_dir):
        super().__init__()
        self.base = base_dir
        self.setObjectName("reader")
        self.setOpenLinks(False)
        self.anchorClicked.connect(self._link)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.document().setDocumentMargin(26)
        self.setSearchPaths([base_dir])
        self.document().setBaseUrl(QUrl.fromLocalFile(base_dir.rstrip("\\/") + "/"))
        self._look()
        self.setStyleSheet(_scaled("QTextBrowser#reader { background: %s; border: none; font-size: 10.5pt; }" % C["bg"]))

    def _look(self):
        self.document().setDefaultStyleSheet(_scaled(
            "h1 { font-size: 20pt; margin-top: 6px; } h2 { font-size: 15pt; margin-top: 14px; } h3 { font-size: 12.5pt; } "
            "p, li { line-height: 145%%; } a { color: %s; } th { background: %s; } table { border-color: %s; }" % (C["acc"], C["panel2"], C["line"])))

    def retheme(self):
        self._look()
        if getattr(self, "_last", None):
            self._redo()

    def resizeEvent(self, e):
        w = self.width()
        side = max(0, (w - self.COL) // 2)              # columna centrada: las líneas no se hacen larguísimas
        self.setViewportMargins(side, 0, side, 0)
        super().resizeEvent(e)
        if getattr(self, "_last", None) and abs(self.viewport().width() - getattr(self, "_fit_w", 0)) > 24:
            if not hasattr(self, "_refit"):
                from PySide6.QtCore import QTimer
                self._refit = QTimer(self, singleShot=True, interval=150, timeout=self._redo)
            self._refit.start()                           # las imágenes se vuelven a ajustar al nuevo ancho

    def _redo(self):
        kind, content = self._last
        (self.show_markdown if kind == "md" else self.show_html)(content)

    def show_markdown(self, text):
        from .widgets import TextView
        from .etiquetas import to_md
        self._last = ("md", text or "")
        y = self.verticalScrollBar().value()
        self.setMarkdown(to_md(text or "", qt=True))      # (un LÉEME suele llevar <div>, <img> y <br>)
        TextView._wrap_code_blocks(self)                 # mismos bloques de código y tablas que en el chat
        TextView._style_tables(self)
        TextView._style_lists(self)
        self._fit_images()
        self.verticalScrollBar().setValue(y)

    def _fit_images(self):
        """Las imágenes grandes se reducen al ancho disponible (no se cortan, tampoco en un panel estrecho)."""
        from PySide6.QtGui import QTextCursor
        self._fit_w = self.viewport().width()
        max_w = max(120, min(self.COL, self._fit_w) - 2 * int(self.document().documentMargin()) - 8)
        doc = self.document()
        b = doc.begin()
        while b.isValid():
            it = b.begin()
            while not it.atEnd():
                frag = it.fragment()
                if frag.isValid() and frag.charFormat().isImageFormat():
                    from PySide6.QtGui import QImageReader
                    f = frag.charFormat().toImageFormat()
                    u = QUrl(f.name())
                    src = u.toLocalFile() if u.isLocalFile() else os.path.join(self.base, f.name())
                    sz = QImageReader(src).size()                 # tamaño sin cargar la imagen entera
                    w = f.width() or max(0, sz.width())
                    h = f.height() or (w * sz.height() / sz.width() if sz.width() > 0 else 0)
                    if w > max_w and h:
                        f.setWidth(max_w)
                        f.setHeight(h * max_w / w)
                        c = QTextCursor(doc)
                        c.setPosition(frag.position())
                        c.setPosition(frag.position() + frag.length(), QTextCursor.KeepAnchor)
                        c.setCharFormat(f)
                it += 1
            b = b.next()

    def show_html(self, body):
        self._last = ("html", body)
        y = self.verticalScrollBar().value()
        self.setHtml("<html><body>%s</body></html>" % body)
        self._fit_images()
        self.verticalScrollBar().setValue(y)

    def _link(self, url):
        s = url.toString()
        if url.scheme() in ("http", "https", "mailto"):
            QDesktopServices.openUrl(url)
            return
        p = url.toLocalFile() if url.isLocalFile() else os.path.join(self.base, s.split("#")[0])
        if p and os.path.isfile(p):
            self.open_file.emit(os.path.normpath(p))


class ImageView(QWidget):
    """Imagen ajustada a la ventana, con zoom: la rueda del ratón acerca y aleja hacia donde está el cursor, se arrastra
    para moverla y doble clic alterna entre ajustada y tamaño real. Arriba, su tamaño y los botones."""

    def __init__(self):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        bar = QWidget()
        h = QHBoxLayout(bar)
        h.setContentsMargins(12, 4, 8, 4)
        h.setSpacing(4)
        self.info = QLabel()
        self.info.setObjectName("faint")
        h.addWidget(self.info, 1)
        self.zoom_lbl = QLabel()
        self.zoom_lbl.setObjectName("faint")
        h.addWidget(self.zoom_lbl)
        self.b_real = None
        for text, tip, cb in (("−", tr("Alejar (rueda del ratón)"), lambda: self.zoom_by(1 / 1.25)), ("+", tr("Acercar (rueda del ratón)"), lambda: self.zoom_by(1.25)),
                              (tr("Ajustar"), tr("Ajustar a la ventana (doble clic en la imagen)"), self.fit),
                              ("100 %", tr("Tamaño real: un píxel de la imagen por cada píxel de la pantalla"), lambda: self.set_zoom(1.0))):
            b = QToolButton()
            b.setText(text)
            b.setToolTip(tip)
            b.setObjectName("chip")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(cb)
            h.addWidget(b)
            if text == "100 %":
                self.b_real = b              # solo se ofrece cuando «ajustar» no es ya el tamaño real (imagen mayor que la ventana)
        v.addWidget(bar)
        self.area = QScrollArea()
        self.area.setFrameShape(QFrame.NoFrame)
        self.area.setAlignment(Qt.AlignCenter)
        self.area.setObjectName("imageArea")
        self.area.setStyleSheet("QScrollArea#imageArea { background: %s; } QScrollBar:horizontal { height: 10px; }" % C["code"])
        self.lbl = QLabel()
        self.lbl.setAlignment(Qt.AlignCenter)
        self.lbl.setStyleSheet("background: transparent")
        self.area.setWidget(self.lbl)
        self.area.viewport().installEventFilter(self)
        v.addWidget(self.area, 1)
        self.src, self.svg, self.zoom, self.fitting = QPixmap(), None, 1.0, True

    def set_pixmap(self, pm, info=""):
        self.src, self.svg = pm, None
        self.info.setText(info or ("%d × %d" % (pm.width(), pm.height()) if not pm.isNull() else tr("No se pudo leer la imagen.")))
        self._render()

    def set_svg(self, data, info=""):
        from PySide6.QtSvg import QSvgRenderer
        r = QSvgRenderer(QByteArray(data))
        if not r.isValid():
            self.src, self.svg = QPixmap(), None
            self.info.setText(tr("El SVG tiene errores y no se puede dibujar (míralo en «Código»)."))
            self.lbl.clear()
            return
        self.svg = r
        s = r.defaultSize()
        self.src = QPixmap(max(1, s.width()), max(1, s.height()))
        self.info.setText(info or tr("%d × %d (vectorial)") % (s.width(), s.height()))
        self._render()

    def fit(self):
        self.fitting = True
        self._render()

    def set_zoom(self, z):
        self.fitting = False
        self.zoom = max(0.05, min(16.0, z))
        self._render()

    def zoom_by(self, k):
        self.set_zoom(self.zoom * k)

    def _render(self):
        if self.src.isNull():
            self.lbl.clear()
            self.zoom_lbl.setText("")
            return
        vw, vh = max(50, self.area.viewport().width() - 16), max(50, self.area.viewport().height() - 16)
        if self.fitting:
            self.zoom = min(1.0, vw / self.src.width(), vh / self.src.height()) if self.svg is None else min(vw / self.src.width(), vh / self.src.height())
        w, h = max(1, int(self.src.width() * self.zoom)), max(1, int(self.src.height() * self.zoom))
        dpr = self.devicePixelRatioF() or 1.0
        if self.svg is not None:                          # vectorial: se dibuja nítido a cualquier tamaño
            pm = QPixmap(int(w * dpr), int(h * dpr))
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            self.svg.render(p)
            p.end()
            pm.setDevicePixelRatio(dpr)
        else:
            pm = self.src.scaled(int(w * dpr), int(h * dpr), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(dpr)
        self.lbl.setPixmap(pm)
        self.lbl.resize(w, h)
        self.zoom_lbl.setText("%d %%" % round(self.zoom * 100))
        fit = min(1.0, vw / self.src.width(), vh / self.src.height())
        if self.b_real is not None:
            self.b_real.setVisible(self.svg is not None or fit < 0.995 or abs(self.zoom - 1.0) > 0.005)
        big = w > vw + 16 or h > vh + 16                 # no cabe: se puede arrastrar para moverla
        self.area.viewport().setCursor(Qt.OpenHandCursor if big else Qt.ArrowCursor)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.fitting:
            self._render()

    def _zoom_at(self, k, pos):
        """Acerca o aleja dejando bajo el cursor el mismo punto de la imagen."""
        hb, vb = self.area.horizontalScrollBar(), self.area.verticalScrollBar()
        lp = self.lbl.mapFrom(self.area.viewport(), pos)
        fx = lp.x() / max(1.0, self.lbl.width())
        fy = lp.y() / max(1.0, self.lbl.height())
        self.zoom_by(k)
        hb.setValue(int(fx * self.lbl.width() - pos.x()))
        vb.setValue(int(fy * self.lbl.height() - pos.y()))

    def eventFilter(self, obj, e):
        t = e.type()
        if t == e.Type.Wheel:
            if e.angleDelta().y():
                self._zoom_at(1.15 if e.angleDelta().y() > 0 else 1 / 1.15, e.position().toPoint())
            return True                                  # la rueda es el zoom (para moverse, arrastrar o las barras)
        if t == e.Type.MouseButtonDblClick and e.button() == Qt.LeftButton:
            if self.fitting and self.zoom < 0.995:       # ajustada y reducida: a tamaño real; en otro caso, a ajustar
                self.set_zoom(1.0)
            else:
                self.fit()
            return True
        if t == e.Type.MouseButtonPress and e.button() == Qt.LeftButton:
            self._drag = (e.globalPosition().toPoint(), self.area.horizontalScrollBar().value(), self.area.verticalScrollBar().value())
            if self.area.viewport().cursor().shape() == Qt.OpenHandCursor:
                self.area.viewport().setCursor(Qt.ClosedHandCursor)
            return True
        if t == e.Type.MouseMove and getattr(self, "_drag", None) and e.buttons() & Qt.LeftButton:
            p0, hx, vy = self._drag
            d = e.globalPosition().toPoint() - p0
            self.area.horizontalScrollBar().setValue(hx - d.x())
            self.area.verticalScrollBar().setValue(vy - d.y())
            return True
        if t == e.Type.MouseButtonRelease and getattr(self, "_drag", None):
            self._drag = None
            if self.area.viewport().cursor().shape() == Qt.ClosedHandCursor:
                self.area.viewport().setCursor(Qt.OpenHandCursor)
            return True
        return False


_NUMBER = re.compile(r"\s*[-+(]?[$€£]?\s?[\d.,]*\d[\d.,]*\s?[%€$£]?\)?\s*$")


def col_name(i):
    """0 → A, 26 → AA: los nombres de columna de una hoja de cálculo."""
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


class GridModel(QAbstractTableModel):
    """Filas de texto para una tabla. La vista solo pide lo que se ve, así que miles de filas se abren igual de rápido que
    diez (antes se creaba una pieza por celda, o una página con la tabla entera, y una hoja de 1.500 filas paraba Jayth 30 s)."""

    def __init__(self, rows, header=None, parent=None):
        super().__init__(parent)
        self.rows, self.header = rows, header
        self.cols = max([len(header or [])] + [len(r) for r in rows], default=0)
        self.bold = QFont()
        self.bold.setBold(True)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.cols

    def text(self, r, c):
        row = self.rows[r]
        return row[c] if c < len(row) else ""

    def data(self, ix, role=Qt.DisplayRole):
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            t = self.text(ix.row(), ix.column())
            return t if role == Qt.DisplayRole or len(t) > 40 else None        # lo que no cabe se lee al pasar el ratón
        if role == Qt.TextAlignmentRole and _NUMBER.match(self.text(ix.row(), ix.column())):
            return Qt.AlignRight | Qt.AlignVCenter
        if role == Qt.FontRole and ix.row() == 0 and self.header is None:
            return self.bold                                                   # en una hoja, la primera fila suele ser la cabecera
        return None

    def headerData(self, i, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Vertical:
            return str(i + 1)
        return (self.header[i] if i < len(self.header) else "") if self.header is not None else col_name(i)


class GridView(QTableView):
    """Tabla de solo lectura: Ctrl+C copia lo seleccionado tal como lo pega Excel."""

    def __init__(self):
        super().__init__()
        self.setObjectName("gridView")
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setStyleSheet("QTableView#gridView QScrollBar:horizontal { height: 10px; }")

    def show_rows(self, rows, header=None):
        old = self.model()
        self.setModel(GridModel(rows, header, self))
        if old is not None:
            old.deleteLater()
        self.fit_columns()

    def fit_columns(self):
        """Cada columna, al ancho de lo que hay en las primeras filas (medir miles no cambia casi nada y tarda)."""
        m = self.model()
        if m is None:
            return
        self.ensurePolished()
        fm = self.fontMetrics()
        self.verticalHeader().setDefaultSectionSize(fm.height() + 12)
        for c in range(m.columnCount()):
            texts = [m.text(r, c) for r in range(min(200, m.rowCount()))] + [m.headerData(c, Qt.Horizontal)]
            w = max((fm.horizontalAdvance(t[:80]) for t in texts if t), default=0)
            self.setColumnWidth(c, max(56, min(320, w + 28)))

    def retheme(self):
        self.fit_columns()

    def keyPressEvent(self, e):
        if not e.matches(QKeySequence.Copy):
            return super().keyPressEvent(e)
        cells = {(ix.row(), ix.column()) for ix in self.selectedIndexes()}
        if cells:
            m, cols = self.model(), sorted({c for _r, c in cells})
            QGuiApplication.clipboard().setText("\n".join("\t".join(m.text(r, c) if (r, c) in cells else "" for c in cols)
                                                          for r in sorted({r for r, _c in cells})))


class CsvView(GridView):
    """Un CSV como tabla (se detecta el separador)."""

    def show_text(self, text):
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.reader(io.StringIO(text), dialect))
        self.show_rows(rows[1:], rows[0] if rows else [])


class SheetView(QWidget):
    """Un libro de Excel: la hoja elegida como tabla y, debajo, las pestañas de las demás. Los grandes se leen en segundo
    plano, con la ventana libre."""
    QUICK = 400_000                  # hasta aquí (bytes) se lee en un momento: sin pasar por «Abriendo…»

    def __init__(self):
        super().__init__()
        self.sheets, self._turn, self._at = [], 0, None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.info = QLabel()
        self.info.setObjectName("muted")
        self.info.setAlignment(Qt.AlignCenter)
        self.info.setWordWrap(True)
        self.info.setMargin(10)
        self.grid = GridView()
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.currentChanged.connect(self._show)
        v.addWidget(self.grid, 1)
        v.addWidget(self.info)
        v.addWidget(self.tabs)

    def load(self, path):
        self._turn += 1
        if os.path.getsize(path) <= self.QUICK:
            return self._loaded(xlsx_sheets(path))
        from .wizard import run_bg
        if not self.sheets:
            self._say(tr("Abriendo la hoja…"), alone=True)
        run_bg(lambda: xlsx_sheets(path), lambda r, turn=self._turn: turn == self._turn and self._loaded(r))

    def _loaded(self, sheets):
        if isinstance(sheets, Exception):
            return self._say(tr("No pude mostrar la vista previa: %s") % sheets, alone=True)
        at = max(0, self.tabs.currentIndex()) if len(sheets) == len(self.sheets) else 0       # se recargó: sigue en la misma hoja
        self.sheets = sheets
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.removeTab(0)
        for name, _rows, _more in sheets:
            self.tabs.addTab(name.replace("&", "&&"))
        self.tabs.setCurrentIndex(at)
        self.tabs.blockSignals(False)
        self.tabs.setVisible(len(sheets) > 1)
        if sheets:
            self._show(at)
        else:
            self._say(tr("Este libro está vacío."), alone=True)

    def _show(self, i):
        if not 0 <= i < len(self.sheets):
            return
        _name, rows, more = self.sheets[i]
        y = self.grid.verticalScrollBar().value() if self._at == i else 0
        self._at = i
        if not rows:
            return self._say(tr("Esta hoja está vacía."), alone=True)
        self.grid.show_rows(rows)
        self.grid.verticalScrollBar().setValue(y)
        self._say(tr("Y %d filas más: ábrela con su programa para verla entera.") % more if more else "")

    def _say(self, text, alone=False):
        self.info.setText(text)
        self.info.setVisible(bool(text))
        self.grid.setVisible(not alone)


def hms(ms):
    """Milisegundos como 1:05 o 1:02:05."""
    s = max(0, int(ms or 0) // 1000)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


class MediaView(QWidget):
    """Reproductor de audio y vídeo del visor de archivos y del lienzo (Qt Multimedia). Nunca empieza a sonar solo: se
    reproduce al pulsar ▶ o la barra espaciadora (←/→ saltan 5 s, M silencia). Al pasar a otra pestaña se pausa y, si el
    archivo cambia en el disco, se suelta y se vuelve a abrir (Windows no deja reemplazar un archivo abierto)."""

    def __init__(self, path, parent=None):
        super().__init__(parent)
        from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
        self.QMP = QMediaPlayer
        self.path = path
        self.is_video = os.path.splitext(path)[1].lower() in VIDEO
        self._seeking = False
        self._shown_frame = False
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.8)
        self.player.setAudioOutput(self.audio)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.screen = None
        if self.is_video:
            try:
                from PySide6.QtMultimediaWidgets import QVideoWidget
                self.screen = QVideoWidget()
                self.screen.setAttribute(Qt.WA_StyledBackground, True)
                self.screen.setStyleSheet("background:#000")
                self.player.setVideoOutput(self.screen)
                v.addWidget(self.screen, 1)
            except Exception:                                   # sin la pieza de vídeo: por lo menos el sonido
                self.screen = None
        if self.screen is None:
            card = QWidget()
            cv = QVBoxLayout(card)
            cv.setAlignment(Qt.AlignCenter)
            cv.setSpacing(10)
            ic = QLabel()
            ic.setPixmap(pix("voz_altavoz", C["acc"], 72))
            ic.setAlignment(Qt.AlignCenter)
            cv.addWidget(ic)
            name = QLabel(os.path.basename(path))
            name.setAlignment(Qt.AlignCenter)
            name.setWordWrap(True)
            cv.addWidget(name)
            v.addWidget(card, 1)
        self.info = QLabel("")
        self.info.setObjectName("faint")
        self.info.setAlignment(Qt.AlignCenter)
        self.info.setWordWrap(True)
        self.info.hide()
        v.addWidget(self.info)
        bar = QWidget()
        bar.setObjectName("fileBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        h = QHBoxLayout(bar)
        h.setContentsMargins(10, 6, 10, 6)
        h.setSpacing(8)
        self.b_play = self._tool("med_reproducir", tr("Reproducir (barra espaciadora)"), self.toggle)
        h.addWidget(self.b_play)
        self.pos = QSlider(Qt.Horizontal)
        self.pos.setRange(0, 0)
        self.pos.setCursor(Qt.PointingHandCursor)
        self.pos.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.pos.sliderReleased.connect(self._seek_done)
        self.pos.sliderMoved.connect(lambda x: self.time.setText("%s / %s" % (hms(x), hms(self.player.duration()))))
        h.addWidget(self.pos, 1)
        self.time = QLabel("0:00 / 0:00")
        self.time.setObjectName("faint")
        h.addWidget(self.time)
        self.b_mute = self._tool("voz_altavoz", tr("Silenciar (M)"), self.toggle_mute)
        h.addWidget(self.b_mute)
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setValue(80)
        self.vol.setFixedWidth(90)
        self.vol.setToolTip(tr("Volumen"))
        self.vol.valueChanged.connect(lambda x: (self.audio.setVolume(x / 100), self.audio.setMuted(False), self._mute_icon()))
        h.addWidget(self.vol)
        v.addWidget(bar)
        self.player.positionChanged.connect(self._pos)
        self.player.durationChanged.connect(self._dur)
        self.player.playbackStateChanged.connect(self._state)
        self.player.mediaStatusChanged.connect(self._status)
        self.player.errorOccurred.connect(self._error)
        self.setFocusPolicy(Qt.StrongFocus)
        self.player.setSource(QUrl.fromLocalFile(path))

    def _tool(self, ico, tip, cb):
        b = QToolButton()
        b.setAutoRaise(True)
        b.setIcon(icon(ico, C["tx"], 16))
        b.setIconSize(QSize(16, 16))
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(cb)
        return b

    # ---- control
    def toggle(self):
        if self.player.playbackState() == self.QMP.PlayingState:
            self.player.pause()
        else:
            if self.player.mediaStatus() == self.QMP.EndOfMedia:
                self.player.setPosition(0)
            self.player.play()

    def toggle_mute(self):
        self.audio.setMuted(not self.audio.isMuted())
        self._mute_icon()

    def _mute_icon(self):
        self.b_mute.setIcon(icon("voz_silencio" if self.audio.isMuted() or self.vol.value() == 0 else "voz_altavoz", C["tx"], 16))

    def seek_by(self, ms):
        d = self.player.duration()
        self.player.setPosition(max(0, min(d or 0, self.player.position() + ms)))

    def _seek_done(self):
        self._seeking = False
        self.player.setPosition(self.pos.value())

    def stop(self):
        """Para y suelta el archivo."""
        self.player.stop()
        self.player.setSource(QUrl())

    def reload(self):
        """El archivo cambió (p. ej. el agente lo volvió a crear): se vuelve a abrir en el mismo punto, en pausa."""
        at = self.player.position()
        self.stop()
        self._shown_frame = False
        self.info.hide()
        self.player.setSource(QUrl.fromLocalFile(self.path))
        if at:
            self.player.setPosition(at)

    # ---- avisos del reproductor
    def _pos(self, ms):
        if not self._seeking:
            self.pos.setValue(int(ms))
        self.time.setText("%s / %s" % (hms(ms), hms(self.player.duration())))

    def _dur(self, ms):
        self.pos.setRange(0, int(ms))
        self.time.setText("%s / %s" % (hms(self.player.position()), hms(ms)))

    def _state(self, st):
        playing = st == self.QMP.PlayingState
        self.b_play.setIcon(icon("med_pausa" if playing else "med_reproducir", C["tx"], 16))
        self.b_play.setToolTip(tr("Pausa (barra espaciadora)") if playing else tr("Reproducir (barra espaciadora)"))

    def _status(self, st):
        # un vídeo recién abierto muestra su primer fotograma (en pausa, sin sonido) en vez de una pantalla negra
        if st == self.QMP.LoadedMedia and self.is_video and self.screen is not None and not self._shown_frame:
            self._shown_frame = True
            self.player.pause()

    def _error(self, err, text=""):
        if err == self.QMP.NoError:
            return
        self.info.setText(tr("No se pudo reproducir: %s") % (text or self.player.errorString() or tr("formato no admitido")))
        self.info.show()

    # ---- teclado y visibilidad
    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key_Space:
            self.toggle()
        elif k == Qt.Key_Left:
            self.seek_by(-5000)
        elif k == Qt.Key_Right:
            self.seek_by(5000)
        elif k == Qt.Key_M:
            self.toggle_mute()
        else:
            return super().keyPressEvent(e)
        e.accept()

    def hideEvent(self, e):
        if self.player.playbackState() == self.QMP.PlayingState:
            self.player.pause()
        super().hideEvent(e)


def web_preview():
    """Vista web (HTML y visor de PDF) si hay navegador integrado; si no, None."""
    from .canvas import web_view_class
    cls = web_view_class()
    if not cls:
        return None
    v = cls()
    try:
        from PySide6.QtWebEngineCore import QWebEngineSettings
        s = v.settings()
        s.setAttribute(QWebEngineSettings.PluginsEnabled, True)          # visor de PDF de Chromium
        s.setAttribute(QWebEngineSettings.PdfViewerEnabled, True)
    except Exception:
        pass
    return v


def document_html(path):
    """HTML de lectura de un documento de Office (o el texto de un PDF, si no hay visor)."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".docx", ".docm"):
        return docx_html(path)
    if ext == ".pptx":
        return pptx_html(path)
    if ext == ".pdf":
        from . import harness
        txt = harness.read_document(path, limit=400000)
        return "".join("<h3>%s</h3>" % esc(tr("Página %s") % b[11:-4]) if b.startswith("--- ") else "<p>%s</p>" % esc(b).replace("\n", "<br>")
                       for b in re.split(r"(--- Página \d+ ---)", txt) if b.strip())
    raise ValueError(tr("formato no soportado"))
