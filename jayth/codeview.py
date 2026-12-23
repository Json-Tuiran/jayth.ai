# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Piezas del modo Jayth Code: editor con resaltado, pestañas, arbol de archivos, terminal y dialogo de proyecto."""
import os, re, json, time, uuid
from PySide6.QtCore import Qt, QEvent, QRect, QSize, Signal, QFileSystemWatcher, QProcess, QDir, QModelIndex, QTimer, QUrl
from PySide6.QtGui import (QColor, QFont, QPainter, QTextFormat, QSyntaxHighlighter, QTextCharFormat, QKeySequence, QShortcut,
                           QPixmap, QGuiApplication, QTextCursor, QDesktopServices, QTextOption)
from PySide6.QtWidgets import (QWidget, QPlainTextEdit, QTextEdit, QTabWidget, QTreeView, QFileSystemModel, QVBoxLayout, QHBoxLayout,
                               QLabel, QLineEdit, QMenu, QMessageBox, QInputDialog, QDialog, QFormLayout, QFileDialog, QHeaderView,
                               QAbstractItemView, QScrollArea, QToolButton, QPushButton, QDialogButtonBox, QRadioButton, QButtonGroup,
                               QStackedWidget, QFrame, QApplication)
from . import core, paths, osys
from .theme import C, icon, pix, css as _scaled
from .wizard import btn, lbl, browse_row
from .i18n import tr

MONO = QFont(osys.mono_font(), 10)
MONO.setStyleHint(QFont.Monospace)
MONO_CSS = "'%s'" % osys.mono_font()
TEXT_EXT = {".py", ".pyw", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".json", ".html", ".htm", ".css", ".scss", ".md", ".txt", ".ps1", ".psm1",
            ".bat", ".cmd", ".sh", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".xml", ".svg", ".csv", ".sql", ".c", ".h", ".cpp", ".hpp", ".cs",
            ".java", ".go", ".rs", ".php", ".rb", ".lua", ".gd", ".env", ".gitignore", ".log", ".vue", ".kt", ".swift", ".r", ".dart"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico"}


# ---------------------------------------------------------------- resaltado de sintaxis
KW = {
    "py": "and as assert async await break class continue def del elif else except False finally for from global if import in is lambda None nonlocal not or pass raise return True try while with yield self match case",
    "js": "async await break case catch class const continue debugger default delete do else export extends false finally for from function if import in instanceof let new null of return static super switch this throw true try typeof undefined var void while with yield interface type enum implements",
    "ps": "begin break catch class continue data do dynamicparam else elseif end exit filter finally for foreach from function if in param process return switch throw trap try until using var while $true $false $null",
    "c": "auto break case char const continue default do double else enum extern float for goto if int long register return short signed sizeof static struct switch typedef union unsigned void volatile while class public private protected namespace using new delete template typename virtual override bool true false nullptr string var func package import fn let mut impl pub use match",
}
LANG = {".py": "py", ".pyw": "py", ".gd": "py", ".js": "js", ".mjs": "js", ".cjs": "js", ".ts": "js", ".tsx": "js", ".jsx": "js", ".vue": "js",
        ".ps1": "ps", ".psm1": "ps", ".c": "c", ".h": "c", ".cpp": "c", ".hpp": "c", ".cs": "c", ".java": "c", ".go": "c", ".rs": "c",
        ".kt": "c", ".swift": "c", ".dart": "c", ".php": "c", ".json": "json", ".html": "html", ".htm": "html", ".xml": "html", ".svg": "html",
        ".css": "css", ".scss": "css", ".md": "md", ".yml": "yaml", ".yaml": "yaml", ".toml": "yaml", ".ini": "yaml", ".cfg": "yaml",
        ".bat": "bat", ".cmd": "bat", ".sh": "ps", ".lua": "js", ".rb": "py", ".sql": "c"}


def _fmt(color, bold=False, italic=False):
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    if bold:
        f.setFontWeight(QFont.Bold)
    f.setFontItalic(italic)
    return f


class Highlighter(QSyntaxHighlighter):
    def __init__(self, doc, ext):
        super().__init__(doc)
        dark = C["bg"] < "#8"
        col = ({"kw": "#c792ea", "str": "#c3e88d", "num": "#f78c6c", "com": "#8a92a5", "fn": "#82aaff", "tag": "#f07178", "attr": "#ffcb6b"} if dark else
               {"kw": "#7c3aed", "str": "#15803d", "num": "#c2410c", "com": "#6a7182", "fn": "#2563eb", "tag": "#be123c", "attr": "#a16207"})
        lang = LANG.get(ext, "")
        self.rules = []
        self.ml = None   # comentario multilinea (inicio, fin)
        if lang in KW:
            words = [re.escape(w) for w in KW[lang].split()]
            self.rules.append((re.compile(r"(?<![\w$])(%s)(?![\w])" % "|".join(words), re.I if lang == "ps" else 0), _fmt(col["kw"], True)))
            self.rules.append((re.compile(r"\b([A-Za-z_]\w*)(?=\s*\()"), _fmt(col["fn"])))
            if lang == "ps":
                self.rules.append((re.compile(r"\$[\w:]+"), _fmt(col["attr"])))
        if lang in ("py", "js", "ps", "c", "json", "yaml", "css", "bat"):
            self.rules.append((re.compile(r"\b\d+(\.\d+)?\b"), _fmt(col["num"])))
        if lang in ("py", "js", "ps", "c", "json", "yaml", "css", "html"):
            self.rules.append((re.compile(r"\"([^\"\\\n]|\\.)*\"|'([^'\\\n]|\\.)*'|`[^`\n]*`"), _fmt(col["str"])))
        if lang == "json":
            self.rules.append((re.compile(r"\"[^\"\n]*\"(?=\s*:)"), _fmt(col["fn"])))
        if lang == "html":
            self.rules.append((re.compile(r"</?[\w:-]+|/?>"), _fmt(col["tag"])))
            self.rules.append((re.compile(r"\b[\w:-]+(?==)"), _fmt(col["attr"])))
            self.ml = ("<!--", "-->")
        if lang == "css":
            self.rules.append((re.compile(r"[\w-]+(?=\s*:)"), _fmt(col["fn"])))
        if lang == "md":
            self.rules.append((re.compile(r"^#{1,6} .*"), _fmt(col["fn"], True)))
            self.rules.append((re.compile(r"`[^`\n]+`"), _fmt(col["str"])))
            self.rules.append((re.compile(r"\*\*[^*\n]+\*\*"), _fmt(C["tx"], True)))
        if lang in ("py", "ps", "yaml", "sh"):
            self.rules.append((re.compile(r"#.*$"), _fmt(col["com"], italic=True)))
        if lang in ("js", "c", "css"):
            self.rules.append((re.compile(r"//.*$"), _fmt(col["com"], italic=True)))
            self.ml = ("/*", "*/")
        if lang == "bat":
            self.rules.append((re.compile(r"^\s*(rem|::).*$", re.I), _fmt(col["com"], italic=True)))
        if lang == "ps":
            self.ml = ("<#", "#>")
        self.com_fmt = _fmt(col["com"], italic=True)

    def highlightBlock(self, text):
        # Qt cuenta en unidades UTF-16 y Python en caracteres: con emojis (fuera del plano básico) hay que convertir
        wide = any(ord(ch) > 0xFFFF for ch in text)
        u16 = (lambda i: len(text[:i].encode("utf-16-le")) // 2) if wide else (lambda i: i)
        for rx, f in self.rules:
            for m in rx.finditer(text):
                a, b = u16(m.start()), u16(m.end())
                self.setFormat(a, b - a, f)
        if not self.ml:
            return
        a, b = self.ml
        self.setCurrentBlockState(0)
        start = 0 if self.previousBlockState() == 1 else text.find(a)
        while start >= 0:
            end = text.find(b, start + (0 if self.previousBlockState() == 1 and start == 0 else len(a)))
            if end < 0:
                self.setCurrentBlockState(1)
                self.setFormat(u16(start), u16(len(text)) - u16(start), self.com_fmt)
                break
            self.setFormat(u16(start), u16(end + len(b)) - u16(start), self.com_fmt)
            start = text.find(a, end + len(b))


# ---------------------------------------------------------------- editor
class _Gutter(QWidget):
    def __init__(self, ed):
        super().__init__(ed)
        self.ed = ed

    def sizeHint(self):
        return QSize(self.ed.gutter_width(), 0)

    def paintEvent(self, e):
        self.ed.paint_gutter(e)


class CodeEditor(QPlainTextEdit):
    """Editor de código. Las líneas largas se leen con la barra de abajo o Mayús + rueda, o se ajustan al ancho con
    «Ajustar líneas» (Alt+Z)."""
    BOTTOM = 14
    marks = ()                                       # lo que resalta la búsqueda (Ctrl+F)

    def __init__(self):
        super().__init__()
        self.setObjectName("codeEditor")             # el tema le deja ver su barra horizontal (en el resto de la app no hay)
        self.setFont(MONO)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setStyleSheet(_scaled("QPlainTextEdit { background: %s; border: none; border-radius: 0; padding: 0; font-family: %s; font-size: 10pt; }"
                                   % (C["bg"], MONO_CSS)))
        self.gutter = _Gutter(self)
        self._sizes()
        # un poco de aire bajo la última línea: el código no queda pegado al borde de abajo
        self.blockCountChanged.connect(lambda _: self.setViewportMargins(self.gutter_width(), 0, 0, self.BOTTOM))
        self.updateRequest.connect(self._upd)
        self.cursorPositionChanged.connect(self._hl_line)
        self.setViewportMargins(self.gutter_width(), 0, 0, self.BOTTOM)
        self._hl_line()

    def _sizes(self):
        """Lo que depende del tamaño de letra elegido: los números de línea y el ancho del tabulador."""
        from .theme import fs
        f = QFont(MONO)
        f.setPointSizeF(fs(10))
        self.gutter.setFont(f)
        self.ensurePolished()
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)

    def retheme(self):
        self._sizes()
        self.setViewportMargins(self.gutter_width(), 0, 0, self.BOTTOM)
        self._hl_line()

    def set_wrap(self, on):
        """Ajustar las líneas largas al ancho (sin desplazarse de lado) o dejarlas enteras."""
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth if on else QPlainTextEdit.NoWrap)
        self.gutter.update()

    def wheelEvent(self, e):
        """Mayús + rueda: desplaza de lado (para leer el final de las líneas largas)."""
        if e.modifiers() & Qt.ShiftModifier and self.lineWrapMode() == QPlainTextEdit.NoWrap:
            hsb = self.horizontalScrollBar()
            d = e.angleDelta().y() or e.angleDelta().x()
            hsb.setValue(hsb.value() - d)
            e.accept()
            return
        super().wheelEvent(e)

    def gutter_width(self):
        return 18 + self.fontMetrics().horizontalAdvance("9") * max(3, len(str(self.blockCount())))

    def _upd(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        cr = self.contentsRect()
        self.gutter.setGeometry(QRect(cr.left(), cr.top(), self.gutter_width(), cr.height()))

    def paint_gutter(self, e):
        p = QPainter(self.gutter)
        p.fillRect(e.rect(), QColor(C["bg"]))
        block = self.firstVisibleBlock()
        n = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        cur = self.textCursor().blockNumber()
        while block.isValid() and top <= e.rect().bottom():
            if block.isVisible() and bottom >= e.rect().top():
                p.setPen(QColor(C["tx"] if n == cur else C["faint"]))
                p.drawText(0, top, self.gutter.width() - 10, self.fontMetrics().height(), Qt.AlignRight, str(n + 1))
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            n += 1

    def _hl_line(self):
        sel = QTextEdit.ExtraSelection()
        sel.format.setBackground(QColor(C["panel"]))
        sel.format.setProperty(QTextFormat.FullWidthSelection, True)
        sel.cursor = self.textCursor()
        sel.cursor.clearSelection()
        self.setExtraSelections([sel, *self.marks])
        self.gutter.update()

    def set_marks(self, sels):
        self.marks = sels
        self._hl_line()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Tab and not self.textCursor().hasSelection():
            self.insertPlainText("    ")
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):      # mantener la sangria
            line = self.textCursor().block().text()
            ind = re.match(r"\s*", line).group(0)
            if line.rstrip().endswith((":", "{", "(", "[")):
                ind += "    "
            self.insertPlainText("\n" + ind)               # (también con Mayús: Qt metía un signo raro de «salto de línea»)
            self.ensureCursorVisible()
            return
        super().keyPressEvent(e)


class FileTab(QWidget):
    """Una pestaña del editor. Elige cómo mostrar cada archivo: código con colores; Markdown formateado (y «Código» para
    editarlo); HTML, SVG y CSV con vista previa; Word, Excel, PowerPoint y PDF en modo lectura; imágenes con zoom; audio y
    vídeo con su reproductor."""
    changed = Signal()
    saved = Signal(str)            # se escribió en el disco
    open_file = Signal(str)        # un enlace de la vista previa lleva a otro archivo del proyecto

    def __init__(self, path, parent=None):
        super().__init__(parent)      # (sin padre sería, un instante, una ventana suelta)
        from . import docview as DV
        self.DV = DV
        self.path = path
        self.dirty = False
        self.save_error = ""
        self._loading = False
        self.editor = self.preview = self.stack = self.finder = None
        self.mode, self._stale = "code", True
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.v = v
        ext = os.path.splitext(path)[1].lower()
        self.ext = ext
        size = os.path.getsize(path) if os.path.isfile(path) else 0
        if ext in IMG_EXT:                                   # imagen: ajustada a la ventana, con zoom
            self.kind = "image"
            self.preview = DV.ImageView()
            self.preview.layout().itemAt(0).widget().layout().addWidget(self._open_btn())
            v.addWidget(self.preview)
            self.reload()
            return
        if ext in DV.MEDIA:                                  # audio o vídeo: su reproductor (no suena hasta pulsar ▶)
            self.kind = "media"
            v.addWidget(self._bar("%s · %s" % (DV.DOC_KIND.get(ext, ""), _human(size)), toggle=False))
            self.preview = DV.MediaView(path)
            v.addWidget(self.preview, 1)
            return
        if ext in DV.DOCS:                                   # documento de Office o PDF: solo lectura
            self.kind = "doc"
            v.addWidget(self._bar(tr("%s · solo lectura") % DV.DOC_KIND.get(ext, tr("Documento")), toggle=False))
            if size > DV.MAX_DOC:
                v.addWidget(self._note(tr("Es muy grande para verlo aquí (%s). Ábrelo con su programa.") % _human(size)), 1)
                return
            self.preview = DV.web_preview() if ext == ".pdf" else None
            if self.preview is not None:                 # si el visor de PDF no puede con él, se muestra su texto
                self.preview.loadFinished.connect(lambda ok_: ok_ or self._pdf_as_text())
            elif ext in (".xlsx", ".xlsm"):
                self.preview = DV.SheetView()
            else:
                self.preview = DV.Reader(os.path.dirname(path))
                self.preview.open_file.connect(self.open_file.emit)
            v.addWidget(self.preview, 1)
            self.reload()
            return
        with open(path, "rb") as f:
            head = f.read(4096)
        if (b"\0" in head and not head.startswith((b"\xff\xfe", b"\xfe\xff"))) or size > 3_000_000:      # (UTF-16 es texto)
            self.kind = "none"
            v.addWidget(self._note(tr("No se muestra: %s (%s).") % (tr("archivo binario") if b"\0" in head else tr("archivo demasiado grande"), _human(size))), 1)
            return
        self.editor = CodeEditor()
        # el resaltado se calcula en Python línea a línea: en archivos grandes, sin colores (sería lentísimo)
        self.hl = Highlighter(self.editor.document(), ext if ext in LANG else os.path.basename(path).lower()) \
            if size <= HL_MAX_BYTES else None
        if ext in DV.TEXT_PREVIEW:                           # texto con vista previa: Markdown, HTML, SVG, CSV
            self.kind = "text"
            if ext in (".md", ".markdown"):
                self.preview = DV.Reader(os.path.dirname(path))
                self.preview.open_file.connect(self.open_file.emit)
            elif ext in (".html", ".htm"):
                self.preview = DV.web_preview() or DV.Reader(os.path.dirname(path))
            elif ext == ".svg":
                self.preview = DV.ImageView()
            else:
                self.preview = DV.CsvView()
            v.addWidget(self._bar(DV.DOC_KIND.get(ext, ""), toggle=True))
            self.stack = QStackedWidget()
            self.stack.addWidget(self.preview)
            self.stack.addWidget(self.editor)
            v.addWidget(self.stack, 1)
            modes = core.SET.snapshot().get("preview_modes") or {}
            self.mode = modes.get(ext) or ("preview" if ext in (".md", ".markdown", ".csv") else "code")
        else:
            self.kind = "code"
            v.addWidget(self.editor)
        self.reload()
        self.editor.textChanged.connect(self._edited)
        # autoguardado (ajuste editor_autosave): tras una pausa al escribir, como en los editores modernos
        self._autosave_t = QTimer(self, singleShot=True, interval=AUTOSAVE_MS, timeout=lambda: self.autosave("delay"))
        if self.stack is not None:
            self.set_mode(self.mode, save=False)

    def retheme(self):
        """Cambió el tema o la letra: colores del código y vista previa, sin tocar el texto ni lo que esté sin guardar."""
        if self.editor is not None and self.hl is not None:
            self.hl.setDocument(None)
            self.hl.deleteLater()
            loading, self._loading = self._loading, True
            self.hl = Highlighter(self.editor.document(), self.ext if self.ext in LANG else os.path.basename(self.path).lower())
            self.hl.rehighlight()
            self._loading = loading
        if self.finder is not None:
            self.finder.retheme()

    def can_find(self):
        return self.editor is not None

    def find(self):
        """Ctrl+F: buscar en el texto del archivo (si se ve la vista previa, pasa al código)."""
        if self.stack is not None and self.mode != "code":
            self.set_mode("code", save=False)
        if self.finder is None:
            from .buscar import FindBar
            self.finder = FindBar(tr("Buscar en el archivo"), lambda: [self.editor], self._show_match,
                                  lambda ed, sels: ed.set_marks(sels), self.editor.setFocus)
            self.v.insertWidget(self.v.indexOf(self.stack or self.editor), self.finder)
        self.finder.open_()

    def _show_match(self, ed, cursor):
        ed.setTextCursor(cursor)
        ed.centerCursor()

    def _pdf_as_text(self):
        if isinstance(self.preview, self.DV.Reader):
            return
        old = self.preview
        self.preview = self.DV.Reader(os.path.dirname(self.path))
        self.v.replaceWidget(old, self.preview)
        old.hide()
        old.deleteLater()
        self.render_preview()

    # ---- barra de arriba y modos
    def _open_btn(self):
        b = QToolButton()
        b.setObjectName("chip")
        b.setIcon(icon("acc_abrir_externo", C["mut"], 13))
        b.setText(tr("Abrir con su programa"))
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(tr("Abrirlo con el programa del sistema (Word, Excel, el visor de imágenes…)"))
        b.clicked.connect(lambda: osys.open_path(self.path))
        return b

    def _note(self, text):
        l = lbl(text, "muted")
        l.setAlignment(Qt.AlignCenter)
        l.setWordWrap(True)
        return l

    def _bar(self, label, toggle):
        bar = QWidget()
        bar.setObjectName("fileBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        h = QHBoxLayout(bar)
        h.setContentsMargins(12, 4, 8, 4)
        h.setSpacing(6)
        k = QLabel(label)
        k.setObjectName("faint")
        h.addWidget(k)
        h.addStretch(1)
        self._bar_kind = k
        if toggle:
            seg = QFrame()
            seg.setObjectName("segment")
            sh = QHBoxLayout(seg)
            sh.setContentsMargins(3, 3, 3, 3)
            sh.setSpacing(2)
            self.b_prev, self.b_code = QPushButton(tr("Vista previa")), QPushButton(tr("Código"))
            for b, m in ((self.b_prev, "preview"), (self.b_code, "code")):
                b.setObjectName("segBtn")
                b.setCheckable(True)
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _=False, m=m: self.set_mode(m))
                sh.addWidget(b)
            self.b_prev.setToolTip(tr("Ver el archivo ya formateado"))
            self.b_code.setToolTip(tr("Ver y editar el texto del archivo"))
            h.addWidget(seg)
        self._bar_open = self._open_btn()
        h.addWidget(self._bar_open)
        self._bar_w = bar
        bar.installEventFilter(self)
        return bar

    def eventFilter(self, obj, ev):
        if obj is getattr(self, "_bar_w", None) and ev.type() == QEvent.Resize:
            self._fit_bar(ev.size().width())
        return super().eventFilter(obj, ev)

    def _fit_bar(self, w):
        """La barra del archivo en un panel estrecho: antes se cortaba por los dos lados («a pr», «ódig»). Por debajo de
        ~460 px se quita la etiqueta del tipo y «Abrir con su programa» queda en su icono; por debajo de ~330, «Vista
        previa» pasa a «Vista». Lo que se quita sigue en la explicación al pasar el ratón."""
        narrow, tiny = w < 460, w < 330
        self._bar_kind.setVisible(not narrow)
        style = Qt.ToolButtonIconOnly if narrow else Qt.ToolButtonTextBesideIcon
        if self._bar_open.toolButtonStyle() != style:
            self._bar_open.setToolButtonStyle(style)
        if getattr(self, "b_prev", None) is not None:
            self.b_prev.setText(tr("Vista") if tiny else tr("Vista previa"))

    def set_mode(self, mode, save=True):
        """«Vista previa» o «Código» (se recuerda para ese tipo de archivo)."""
        if self.stack is None:
            return
        self.mode = mode
        self.b_prev.setChecked(mode == "preview")
        self.b_code.setChecked(mode == "code")
        self.stack.setCurrentWidget(self.preview if mode == "preview" else self.editor)
        if mode == "preview":
            self.render_preview()
        else:
            self.editor.setFocus()
        if save:
            modes = dict(core.SET.snapshot().get("preview_modes") or {})
            modes[self.ext] = mode
            core.SET.update({"preview_modes": modes})

    def render_preview(self):
        """Dibuja la vista previa con lo último (el texto del editor, aunque no esté guardado, o el archivo)."""
        DV, p, ext = self.DV, self.preview, self.ext
        if p is None:
            return
        try:
            if self.kind == "image":
                pm = QPixmap(self.path)
                try:
                    size = _human(os.path.getsize(self.path))
                except OSError:
                    size = ""
                p.set_pixmap(pm, "%d × %d · %s" % (pm.width(), pm.height(), size) if not pm.isNull() else "")
            elif self.kind == "media":
                p.reload()
            elif self.kind == "doc":
                if isinstance(p, DV.SheetView):
                    p.load(self.path)
                elif isinstance(p, DV.Reader):
                    p.show_html(DV.document_html(self.path))
                elif p.url().isEmpty() or p.url().toLocalFile() != self.path:
                    p.load(QUrl.fromLocalFile(self.path))
                else:
                    p.reload()
            else:
                text = self.editor.toPlainText()
                if ext in (".md", ".markdown"):
                    p.show_markdown(text)
                elif ext in (".html", ".htm"):
                    if isinstance(p, DV.Reader):
                        p.show_html(text)
                    else:
                        p.setHtml(text, QUrl.fromLocalFile(os.path.dirname(self.path).rstrip("\\/") + "/"))
                elif ext == ".svg":
                    p.set_svg(text.encode("utf-8"))
                else:
                    p.show_text(text)
            self._stale = False
        except Exception as e:                                # documento dañado o formato raro: se dice, no se rompe
            msg = tr("No pude mostrar la vista previa: %s") % e
            if isinstance(p, DV.Reader):
                p.show_html("<p><i>%s</i></p>" % DV.esc(msg))
            elif isinstance(p, DV.SheetView):
                p._loaded(e)
            elif hasattr(p, "info"):
                p.info.setText(msg)

    def reload(self):
        if self._loading or not _alive(self) or (self.editor is not None and not _alive(self.editor)):
            return                       # ya se está cargando (reentrada) o la pestaña se cerró
        if not self.editor:
            if self.preview is not None:
                self.render_preview()
            return
        try:
            text, self.disk_info = read_keep(self.path)
        except (OSError, ValueError):    # (ValueError: ahora es un archivo binario)
            return
        if getattr(self, "disk_text", None) == text and self.editor.document().characterCount() > 1:
            return                       # no cambió: no se toca el editor (cada carga cuesta y mueve el cursor)
        self.disk_text = text
        self._loading = True
        pos = self.editor.textCursor().position()
        sb = self.editor.verticalScrollBar().value()
        hb = self.editor.horizontalScrollBar().value()
        _note_load(self.path, text)
        if self.hl is not None:          # sin resaltado enganchado durante la carga: se aplica después, fuera de esta pila
            self.hl.setDocument(None)
        # bytes sueltos que no son de su codificación (un registro cortado a media letra): Qt los tiraba. Se enseñan como un
        # signo raro y, al guardar, vuelven a ser el mismo byte
        self._loose = any("\udc80" <= c <= "\udcff" for c in text) if not text.isascii() else False
        try:
            self.editor.setPlainText(text.translate(_LOOSE) if self._loose else text)
        finally:
            if self.hl is not None:
                self.hl.setDocument(self.editor.document())
        c = self.editor.textCursor()
        c.setPosition(min(pos, len(text)))
        self.editor.setTextCursor(c)
        self.editor.verticalScrollBar().setValue(sb)
        self.editor.horizontalScrollBar().setValue(hb)      # al recargar (cambios del agente) no se pierde la posición
        self._loading = False
        self.dirty = False
        self.changed.emit()
        if self.stack is not None and self.mode == "preview":   # el agente cambió el archivo: la vista previa también
            self.render_preview()

    def _edited(self):
        if self._loading:
            return
        # aplicar los colores también avisa de «texto cambiado»: solo cuenta si el documento cambió de verdad
        # (setPlainText lo deja como no modificado; escribir lo marca)
        if self.editor is not None and not self.editor.document().isModified():
            return
        if not self.dirty:
            self.dirty = True
            self.changed.emit()
        if autosave_mode() == "delay":
            self._autosave_t.start()                # cada tecla aplaza el guardado: se guarda al hacer una pausa

    def autosave(self, when):
        """Guarda sola si el ajuste lo pide para este momento («delay»: pausa al escribir; «focus»: al cambiar de pestaña
        o de ventana, que también vale con «delay»). Si no se puede escribir, lo dice y deja los cambios sin guardar."""
        mode = autosave_mode()
        if not self.dirty or mode == "off" or (mode == "focus" and when == "delay"):
            return
        self.save()

    def text(self):
        """El texto del editor tal cual. (toPlainText cambia los espacios duros por normales: al guardar se perdían.)"""
        text = self.editor.document().toRawText().replace("\u2029", "\n")
        return text.translate(_LOOSE_BACK) if getattr(self, "_loose", False) else text

    def save(self):
        """Guarda el archivo como estaba: con su codificación (un archivo ANSI sigue siéndolo) y sus saltos de línea.
        Devuelve False si no se pudo (de solo lectura, disco lleno…): el motivo queda en save_error y nada se pierde."""
        if not self.editor:
            return True
        text = self.text()
        try:
            self.save_note = write_keep(self.path, text, getattr(self, "disk_info", None)) or ""
        except OSError as e:
            self.save_error = tr("No se pudo guardar «%s»: %s") % (os.path.basename(self.path), e.strerror or e)
            self.changed.emit()
            return False
        try:                             # (si se escribió un signo que su codificación no tiene, el archivo pasa a UTF-8)
            self.disk_text, self.disk_info = read_keep(self.path)
        except (OSError, ValueError):
            self.disk_text = text        # el aviso de «cambió fuera» que provoca este guardado se ignora (no recarga)
        self.dirty = False
        self.editor.document().setModified(False)
        self.save_error = ""
        self.changed.emit()
        self.saved.emit(self.path)
        return True

    def changed_on_disk(self):
        """¿El archivo en disco es distinto de lo último que el editor leyó o guardó? (lo cambió otro: el agente, otro programa)"""
        if self.editor is None:
            return True
        try:
            return tuple(read_keep(self.path)) != (getattr(self, "disk_text", None), getattr(self, "disk_info", None))
        except (OSError, ValueError):
            return False


# ---- leer y guardar sin estropear: cada archivo conserva su codificación, su marca inicial y sus saltos de línea
_BOMS = ((b"\xef\xbb\xbf", "utf-8"), (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be"))
_LOOSE = {0xDC80 + i: 0xEF80 + i for i in range(128)}
_LOOSE_BACK = {v: k for k, v in _LOOSE.items()}


def read_keep(path):
    """(texto con saltos «\\n», cómo estaba escrito). Lo segundo se le da a write_keep para devolverlo igual."""
    from . import tools as T
    fn = getattr(T, "read_text_keep", None)
    if fn is not None and hasattr(T, "write_text_keep"):         # el agente y el editor leen y escriben con lo mismo
        text, info = fn(path)
        return text.replace("\r\n", "\n"), info
    with open(path, "rb") as f:
        raw = f.read()
    bom, enc = next(((b, e) for b, e in _BOMS if raw.startswith(b)), (b"", ""))
    body = raw[len(bom):]
    import locale
    for enc in ((enc,) if enc else ("utf-8", locale.getpreferredencoding(False), "cp1252")) + ("latin-1",):
        try:
            text = body.decode(enc)
            break
        except (UnicodeDecodeError, LookupError):
            continue                                             # latin-1 lo admite todo y lo devuelve igual
    crlf, cr = text.count("\r\n"), text.count("\r")
    lf = text.count("\n") - crlf
    eol = "\r\n" if crlf and crlf >= lf else "\r" if cr > crlf and not lf else "\n"
    return text.replace("\r\n", "\n").replace("\r", "\n"), {"enc": enc, "bom": bom, "eol": eol}


def write_keep(path, text, info=None):
    from . import tools as T
    fn = getattr(T, "write_text_keep", None)
    if fn is not None and hasattr(T, "read_text_keep"):
        return fn(path, text, info)
    info = info or {"enc": "utf-8", "bom": b"", "eol": "\n"}
    out = text if info["eol"] == "\n" else text.replace("\n", info["eol"])
    try:
        raw, note = info["bom"] + out.encode(info["enc"]), ""
    except UnicodeEncodeError:                                   # un «→» en un archivo ANSI: mejor UTF-8 que perderlo
        raw, note = out.encode("utf-8", "replace"), tr("Tenía un signo que su codificación no admite: ahora está en UTF-8.")
    with open(path, "wb") as f:                                  # (ya convertido: un fallo no deja el archivo a medias)
        f.write(raw)
    return note


AUTOSAVE_MS = 1000
HL_MAX_BYTES = 300_000          # por encima, el editor muestra el texto sin colores


def _alive(w):
    try:
        import shiboken6
        return shiboken6.isValid(w)
    except Exception:
        return True


def _note_load(path, text):
    """Antes de cargar un archivo en el editor se anota qué es (tamaño, líneas, la más larga, caracteres fuera del plano
    básico). Si Jayth se cerrara al cargarlo, data/editor.log dice qué archivo fue. Se queda en los últimos ~100 KB."""
    try:
        lines = text.split("\n")
        wide = sum(1 for ch in text if ord(ch) > 0xFFFF)
        log = os.path.join(paths.DATA, "editor.log")
        if os.path.isfile(log) and os.path.getsize(log) > 100_000:
            with open(log, "rb") as f:
                keep = f.read()[-50_000:]
            with open(log, "wb") as f:
                f.write(keep)
        with open(log, "a", encoding="utf-8") as f:
            f.write("%s carga %s · %d bytes · %d líneas · la más larga %d · %d fuera del plano básico\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), path, len(text.encode("utf-8", "replace")), len(lines),
                max((len(l) for l in lines), default=0), wide))
    except Exception:
        pass


def autosave_mode():
    """«delay» (tras una pausa al escribir), «focus» (al cambiar de pestaña o de ventana) u «off» (solo con Ctrl+S)."""
    return core.SET.snapshot().get("editor_autosave", "delay")


def _human(n):
    from .i18n import size
    return size(n)


class EditorTabs(QTabWidget):
    file_saved = Signal(str)

    def __init__(self):
        super().__init__()
        self.setMovable(True)
        self.setDocumentMode(True)
        self.tabBar().setDrawBase(False)          # sin la raya clara que el estilo dibuja sobre la barra de pestañas
        self.watch = QFileSystemWatcher(self)
        self.watch.fileChanged.connect(self._external)
        # lo que escribe el agente se abre o recarga agrupado y fuera de la pila del chat (ver refresh)
        self._pending = []
        self._refresh_t = QTimer(self, singleShot=True, interval=200, timeout=self._do_refresh)
        self._asking = set()                 # archivos sobre los que ya hay una pregunta abierta
        self.welcome = lbl(tr("Abre un archivo del árbol o pide al agente que cree uno.\nLos cambios del agente aparecen aquí al instante."), "muted")
        self.welcome.setAlignment(Qt.AlignCenter)
        self.addTab(self.welcome, tr("Inicio"))
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_current)
        QShortcut(QKeySequence("Ctrl+W"), self, activated=lambda: self.close_tab(self.currentIndex()))
        # ajustar las líneas largas al ancho (se recuerda); Alt+Z como en otros editores
        self.wrap = bool(core.SET.snapshot().get("editor_wrap", False))
        self.b_wrap = QToolButton()
        self.b_wrap.setCheckable(True)
        self.b_wrap.setChecked(self.wrap)
        self.b_wrap.setIcon(icon("uij_alinear_izq", C["mut"], 14))
        self.b_wrap.setText(tr("Ajustar líneas"))
        self.b_wrap.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.b_wrap.setObjectName("chip")
        self.b_wrap.setCursor(Qt.PointingHandCursor)
        self.b_wrap.setToolTip(tr("Ajustar las líneas largas al ancho del editor, sin desplazarse de lado  ·  Alt+Z\n"
                                  "(sin ajustar: barra de abajo o Mayús + rueda para ver el final de cada línea)"))
        self.b_wrap.toggled.connect(self.set_wrap)
        self.setCornerWidget(self.b_wrap, Qt.TopRightCorner)
        QShortcut(QKeySequence("Alt+Z"), self, activated=self.b_wrap.toggle)
        # autoguardado al cambiar de pestaña o al pasar a otra ventana o programa
        self._prev_tab = None
        self.currentChanged.connect(self._tab_changed)
        app = QApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(lambda st: st != Qt.ApplicationActive and self.autosave_all())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # en un panel estrecho, «Ajustar líneas» queda en su icono (la explicación sigue al pasar el ratón)
        style = Qt.ToolButtonIconOnly if self.width() < 560 else Qt.ToolButtonTextBesideIcon
        if self.b_wrap.toolButtonStyle() != style:
            self.b_wrap.setToolButtonStyle(style)

    def _tab_changed(self, i):
        prev = self._prev_tab
        self._prev_tab = self.widget(i)
        if isinstance(prev, FileTab) and prev is not self._prev_tab:
            try:
                prev.autosave("focus")
            except RuntimeError:                # la pestaña ya se cerró
                pass

    def autosave_all(self):
        for t in self.tabs():
            t.autosave("focus")

    def set_wrap(self, on):
        self.wrap = bool(on)
        if self.b_wrap.isChecked() != self.wrap:
            self.b_wrap.setChecked(self.wrap)
        for t in self.tabs():
            if t.editor is not None:
                t.editor.set_wrap(self.wrap)
        core.SET.update({"editor_wrap": self.wrap})

    def tabs(self):
        return [self.widget(i) for i in range(self.count()) if isinstance(self.widget(i), FileTab)]

    def open(self, path, focus=True):
        path = os.path.normpath(path)
        if not os.path.isfile(path):
            return
        for t in self.tabs():
            if os.path.normcase(t.path) == os.path.normcase(path):
                if focus:
                    self.setCurrentWidget(t)
                return t
        try:
            t = FileTab(path, self)
        except OSError as e:
            QMessageBox.warning(self, tr("No se pudo abrir"), str(e))
            return
        if self.indexOf(self.welcome) >= 0:
            self.removeTab(self.indexOf(self.welcome))
        if t.editor is not None:
            t.editor.set_wrap(self.wrap)
        t.open_file.connect(lambda p: self.open(p))           # enlaces de la vista previa a otros archivos
        i = self.addTab(t, os.path.basename(path))
        self.setTabToolTip(i, path)
        x = QToolButton()
        x.setIcon(icon("ui_cerrar", C["faint"], 9))
        x.setFixedSize(18, 18)
        x.setToolTip(tr("Cerrar (Ctrl+W)"))
        x.clicked.connect(lambda _=False, t=t: self.close_tab(self.indexOf(t)))
        self.tabBar().setTabButton(i, self.tabBar().ButtonPosition.RightSide, x)
        t.changed.connect(lambda t=t: self._title(t))
        t.saved.connect(self.file_saved.emit)
        self.watch.addPath(path)
        if focus:
            self.setCurrentIndex(i)
        return t

    def _title(self, t):
        i = self.indexOf(t)
        if i >= 0:
            err = getattr(t, "save_error", "")
            say = err or getattr(t, "save_note", "")
            self.setTabText(i, ("⚠ " if err else "● " if t.dirty else "") + os.path.basename(t.path))
            self.setTabToolTip(i, t.path + ("\n" + say if say else ""))

    def _tab_of(self, path):
        n = os.path.normcase(os.path.normpath(path))
        return next((t for t in self.tabs() if os.path.normcase(os.path.normpath(t.path)) == n), None)

    def _external(self, path):
        if os.path.exists(path) and path not in self.watch.files():
            self.watch.addPath(path)     # algunos editores reemplazan el archivo: volver a vigilarlo
        if any(os.path.normcase(p) == os.path.normcase(path) for p, _ in self._pending):
            return                       # lo escribió el agente: ya lo recarga refresh (una sola vez)
        t = self._tab_of(path)
        if t is None or not os.path.exists(path) or not t.changed_on_disk():
            return                       # nuestro propio guardado (o solo cambió la fecha o los permisos)
        self._update_tab(t)

    def _update_tab(self, t):
        """El archivo de esta pestaña cambió en disco: se recarga; si tienes cambios sin guardar, se pregunta (sin un
        diálogo que bloquee: con uno modal, el chat seguía trabajando debajo y podía volver a recargarla)."""
        if not t.dirty:
            t.reload()
            return
        key = os.path.normcase(t.path)
        if key in self._asking:
            return
        self._asking.add(key)
        box = QMessageBox(QMessageBox.Question, tr("Archivo modificado"),
                          tr("«%s» cambió fuera del editor (¿el agente?). ¿Recargarlo y perder tus cambios sin guardar?")
                          % os.path.basename(t.path), QMessageBox.Yes | QMessageBox.No, self)

        def done(btn, t=t, key=key):
            self._asking.discard(key)
            if box.standardButton(btn) == QMessageBox.Yes and _alive(t):
                t.dirty = False
                t.reload()
        box.buttonClicked.connect(done)
        box.open()

    def refresh(self, path, focus=True):
        """El agente escribió o editó este archivo: abrirlo o recargarlo. Se agrupa (varias escrituras seguidas, una
        sola carga) y se hace un instante después, fuera de la pila del chat."""
        p = os.path.normpath(path)
        self._pending = [(q, f) for q, f in self._pending if os.path.normcase(q) != os.path.normcase(p)] + [(p, focus)]
        self._refresh_t.start()

    def _do_refresh(self):
        pending, self._pending = self._pending, []
        for p, focus in pending:
            if not os.path.isfile(p):
                continue
            t = self._tab_of(p)
            if t is None:
                self.open(p, focus=focus)        # nueva: se carga una vez, al crearla
                continue
            if focus:
                self.setCurrentWidget(t)
            if t.changed_on_disk():
                self._update_tab(t)

    def save_current(self):
        w = self.currentWidget()
        if isinstance(w, FileTab) and not w.save():
            self._save_failed(w)

    def _save_failed(self, t):
        """No se pudo escribir el archivo: se dice por qué y se ofrece guardar lo que tienes en otro sitio."""
        box = QMessageBox(QMessageBox.Warning, tr("No se pudo guardar"),
                          t.save_error + "\n\n" + tr("Tus cambios siguen en el editor."), parent=self)
        copy = box.addButton(tr("Guardar una copia…"), QMessageBox.AcceptRole)
        box.addButton(tr("Entendido"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not copy:
            return False
        from PySide6.QtWidgets import QFileDialog
        root, ext = os.path.splitext(t.path)
        dst, _ = QFileDialog.getSaveFileName(self, tr("Guardar una copia"), tr("%s (copia)") % root + ext)
        if not dst:
            return False
        try:
            write_keep(dst, t.text(), getattr(t, "disk_info", None))
        except OSError as e:
            QMessageBox.warning(self, tr("No se pudo guardar"), str(e))
            return False
        t.dirty, t.save_error = False, ""
        t.editor.document().setModified(False)
        t.changed.emit()
        self.open(dst)
        return True

    def close_tab(self, i):
        w = self.widget(i)
        if not isinstance(w, FileTab):
            return
        if w.dirty:
            r = QMessageBox.question(self, tr("Cambios sin guardar"), tr("¿Guardar «%s» antes de cerrarlo?") % os.path.basename(w.path),
                                     QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
            if r == QMessageBox.StandardButton.Cancel:
                return
            if r == QMessageBox.StandardButton.Save and not w.save() and not self._save_failed(w):
                return                           # sin guardar no se cierra: se perdería lo escrito
            i = self.indexOf(w)
        self.watch.removePath(w.path)
        self.removeTab(i)
        w.deleteLater()
        if not self.tabs():
            self.addTab(self.welcome, tr("Inicio"))

    def close_all(self):
        """Guarda y cierra todas (al cambiar de proyecto). La que no se pueda guardar se queda abierta, con su aviso."""
        for t in self.tabs():
            if t.dirty and not t.save():
                continue
            self.close_tab(self.indexOf(t))
        return not self.tabs()

    def has_dirty(self):
        return any(t.dirty for t in self.tabs())


# ---------------------------------------------------------------- arbol de archivos
from .explorer import FileTree   # el explorador vive en explorer.py (iconos, guías, «Ir a un archivo»)


# ---------------------------------------------------------------- terminal
MARK = "__JAYTH_CWD__"


class Terminal(QWidget):
    """Terminal persistente del sistema (PowerShell en Windows, zsh/bash en macOS y Linux) (el cd y las variables se conservan entre comandos).
    Pensada para comandos; los programas interactivos que esperan teclado no funcionan aqui."""

    def __init__(self):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        bar = QHBoxLayout()
        bar.setContentsMargins(10, 4, 6, 4)
        t = QLabel("TERMINAL")
        t.setObjectName("faint")
        bar.addWidget(t)
        bar.addStretch(1)
        for ico, tip, cb in (("trans_detener", tr("Detener el comando (reinicia la sesión)"), self.restart), ("acc_eliminar", tr("Limpiar"), lambda: self.out.clear())):
            b = QToolButton()
            b.setIcon(icon(ico, C["mut"], 14))
            b.setToolTip(tip)
            b.clicked.connect(cb)
            bar.addWidget(b)
        v.addLayout(bar)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setAccessibleName(tr("Terminal"))
        self.out.setFont(MONO)
        self.out.setMaximumBlockCount(5000)
        self.out.setStyleSheet(_scaled("QPlainTextEdit { background: %s; border: none; border-radius: 0; padding: 6px 10px; font-family: %s; "
                                       "font-size: 9.5pt; }" % (C["code"], MONO_CSS)))
        v.addWidget(self.out, 1)
        row = QHBoxLayout()
        row.setContentsMargins(10, 4, 10, 6)
        self.prompt = QLabel(">")
        self.prompt.setFont(MONO)
        self.prompt.setStyleSheet(_scaled("color:%s; font-family: %s; font-size: 9.5pt;" % (C["acc"], MONO_CSS)))
        row.addWidget(self.prompt)
        self.inp = QLineEdit()
        self.inp.setFont(MONO)
        self.inp.setPlaceholderText(tr("Escribe un comando y pulsa Enter (↑ ↓ historial)"))
        self.inp.setStyleSheet(_scaled("QLineEdit { background: transparent; border: none; font-family: %s; font-size: 9.5pt; }" % MONO_CSS))
        self.inp.returnPressed.connect(self.run_input)
        self.inp.installEventFilter(self)
        row.addWidget(self.inp, 1)
        v.addLayout(row)
        self.hist, self.hi = [], 0
        self.cwd = os.path.expanduser("~")
        self.proc = None
        self._buf = ""

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if obj is self.inp and e.type() == QEvent.KeyPress and self.hist:
            if e.key() == Qt.Key_Up:
                self.hi = max(0, self.hi - 1)
                self.inp.setText(self.hist[self.hi])
                return True
            if e.key() == Qt.Key_Down:
                self.hi = min(len(self.hist), self.hi + 1)
                self.inp.setText(self.hist[self.hi] if self.hi < len(self.hist) else "")
                return True
        return super().eventFilter(obj, e)

    def start(self, cwd):
        self.stop()
        self.cwd = cwd
        if not getattr(self, "root", None) or not os.path.normcase(cwd).startswith(os.path.normcase(self.root)):
            self.root = cwd
        self.proc = QProcess(self)
        self.proc.setWorkingDirectory(cwd)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._read)
        from PySide6.QtCore import QProcessEnvironment
        env = QProcessEnvironment.systemEnvironment()
        env.insert("TERM", "dumb")                     # sin colores ANSI ni paginadores
        env.insert("PAGER", "cat")
        env.insert("GIT_PAGER", "cat")
        self.proc.setProcessEnvironment(env)
        argv = osys.interactive_shell_argv()
        self.proc.start(argv[0], argv[1:])
        self.proc.waitForStarted(3000)
        if osys.WIN:
            self._send("[Console]::OutputEncoding=[Text.Encoding]::UTF8; $OutputEncoding=[Text.Encoding]::UTF8; $ProgressPreference='SilentlyContinue'")
        self._send(self._mark_cmd())
        self._update_prompt()

    def stop(self):
        if self.proc is not None:
            self.proc.kill()
            self.proc.waitForFinished(1500)
            self.proc = None

    def restart(self):
        self.out.appendPlainText(tr("^C  (sesión reiniciada)"))
        self.start(self.cwd)

    def _send(self, line):
        if self.proc is not None:
            self.proc.write((line + "\n").encode("utf-8"))

    def run_input(self):
        cmd = self.inp.text()
        self.inp.clear()
        self.run(cmd)

    def run(self, cmd):
        if not cmd.strip():
            return
        if self.proc is None or self.proc.state() != QProcess.Running:
            self.start(self.cwd)
        self.hist.append(cmd)
        self.hi = len(self.hist)
        self.out.appendHtml("<span style='color:%s'>%s&gt;</span> %s" % (C["acc"], self._short().replace("<", "&lt;"), cmd.replace("<", "&lt;")))
        if cmd.strip().lower() in ("cls", "clear"):
            self.out.clear()
            return
        if osys.WIN:
            # ". { }" ejecuta en el ambito actual: las variables y el cd se conservan; Out-String vuelca la salida antes de la marca
            self._send(". { %s } 2>&1 | Out-String -Width 200" % cmd)
        else:
            self._send("{ %s\n} 2>&1 </dev/null" % cmd)
        self._send(self._mark_cmd())

    @staticmethod
    def _mark_cmd():
        return ("Write-Output \"%s$($PWD.Path)\"" if osys.WIN else "printf '%s%%s\\n' \"$PWD\"") % MARK

    def _read(self):
        self._buf += bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        lines = self._buf.split("\n")
        self._buf = lines.pop()
        for l in lines:
            l = l.rstrip("\r")
            if MARK in l:                                  # la marca puede quedar pegada a una salida sin salto final
                before, _, after = l.partition(MARK)
                if before:
                    self.out.appendPlainText(before)
                self.cwd = after.strip() or self.cwd
                self._update_prompt()
            else:
                self.out.appendPlainText(l)
        self.out.verticalScrollBar().setValue(self.out.verticalScrollBar().maximum())

    def _short(self):
        """Ruta corta para el prompt: relativa a la raiz del proyecto si esta dentro."""
        root = getattr(self, "root", "") or ""
        if root and os.path.normcase(self.cwd).startswith(os.path.normcase(root)):
            rel = os.path.relpath(self.cwd, root)
            return os.path.basename(root) + ("" if rel == "." else os.sep + rel)
        return self.cwd if len(self.cwd) < 40 else "…" + self.cwd[-38:]

    def _update_prompt(self):
        self.prompt.setText("%s>" % self._short())


# ---------------------------------------------------------------- dialogo de proyecto
class ProjectDialog(QDialog):
    def __init__(self, parent=None, proj=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Editar proyecto") if proj else tr("Nuevo proyecto"))
        self.resize(560, 360)
        self.proj = proj
        v = QVBoxLayout(self)
        v.addWidget(lbl(tr("Editar proyecto") if proj else tr("Nuevo proyecto"), "h1"))
        v.addWidget(lbl(tr("El agente trabajará dentro de la carpeta del proyecto y seguirá sus instrucciones."), "muted"))
        f = QFormLayout()
        self.name = QLineEdit(proj["name"] if proj else "")
        self.name.setPlaceholderText(tr("Mi app de notas"))
        f.addRow(tr("Nombre:"), self.name)
        self.r_new = QRadioButton(tr("Crear una carpeta nueva en Documentos\\Jayth\\Proyectos"))
        self.r_old = QRadioButton(tr("Usar una carpeta existente"))
        g = QButtonGroup(self)
        g.addButton(self.r_new)
        g.addButton(self.r_old)
        self.path = QLineEdit(proj["path"] if proj else "")
        if proj:
            self.r_old.setChecked(True)
            self.r_new.setEnabled(False)
        else:
            self.r_new.setChecked(True)
        f.addRow(self.r_new)
        f.addRow(self.r_old)
        f.addRow(tr("Carpeta:"), browse_row(self.path, folder=True, parent=self))
        self.sync_note = lbl("", "faint")            # la carpeta se sincroniza con la nube: se avisa, decide el usuario
        self.sync_note.setWordWrap(True)
        self.sync_note.setStyleSheet("color:%s" % C["warn"])
        self.sync_note.hide()
        f.addRow(self.sync_note)
        self.instr = QPlainTextEdit(proj.get("instructions", "") if proj else "")
        self.instr.setPlaceholderText(tr("Ej.: Es una app web en React con TypeScript. Usa pnpm. Escribe pruebas para cada función nueva."))
        self.instr.setFixedHeight(90)
        f.addRow(tr("Instrucciones:"), self.instr)
        v.addLayout(f)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr("Guardar") if proj else tr("Crear proyecto"))
        bb.button(QDialogButtonBox.Ok).setProperty("kind", "primary")
        bb.button(QDialogButtonBox.Cancel).setText(tr("Cancelar"))
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.r_new.toggled.connect(lambda on: self.path.setEnabled(not on))
        self.r_new.toggled.connect(lambda *_: self._sync_hint())
        self.path.textChanged.connect(lambda *_: self._sync_hint())
        self.path.setEnabled(not self.r_new.isChecked())
        self.result_project = None
        self._sync_hint()

    def _sync_hint(self):
        """Si la carpeta elegida está dentro de OneDrive, Dropbox…, lo dice: con entornos de Python, node_modules o bases de
        datos en uso la sincronización estorba y puede dañar archivos."""
        from . import osys
        where = os.path.join(paths.WORKSPACE_DEFAULT, "Proyectos") if self.r_new.isChecked() else self.path.text().strip()
        svc = osys.synced_service(where) if where else ""
        self.sync_note.setVisible(bool(svc))
        if svc:
            self.sync_note.setText(tr("Esta carpeta se sincroniza con %s. Si el proyecto va a tener bases de datos, entornos de Python "
                                      "o node_modules, la sincronización puede estorbar o dañar archivos: en ese caso elige con «Usar una "
                                      "carpeta existente» una que esté fuera de %s.") % (svc, svc))

    def _ok(self):
        name = self.name.text().strip()
        if self.r_new.isChecked():
            if not name:
                return QMessageBox.warning(self, tr("Falta el nombre"), tr("Escribe un nombre para el proyecto."))
            path = os.path.join(paths.WORKSPACE_DEFAULT, "Proyectos", re.sub(r'[<>:"/\\|?*]+', "_", name))
        else:
            path = self.path.text().strip()
            if not path:
                return QMessageBox.warning(self, tr("Falta la carpeta"), tr("Elige la carpeta del proyecto."))
            name = name or os.path.basename(os.path.normpath(path))
        if self.proj:
            core.SET.update_project(self.proj["id"], name=name, path=os.path.normpath(path), instructions=self.instr.toPlainText())
            self.result_project = core.project(core.SET.snapshot(), self.proj["id"])
        else:
            self.result_project = core.SET.add_project(name, path, self.instr.toPlainText())
        self.accept()
