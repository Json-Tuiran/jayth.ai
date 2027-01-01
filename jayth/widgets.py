# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Piezas de interfaz que se adaptan a cualquier ancho (el panel del agente puede ser muy estrecho).

- TextView: texto (Markdown, HTML o plano) que se parte donde haga falta, tambien codigo, rutas y URL sin espacios;
  su alto se ajusta solo al contenido y se puede seleccionar y copiar tal cual (sin caracteres invisibles).
- FlowLayout: coloca botones en fila y baja a la siguiente linea los que no caben.
- OptionRow: opcion clicable de ancho completo con texto que se ajusta (preguntas del agente, sugerencias).
"""
import math, re
from html import escape as _escape
from PySide6.QtCore import Qt, QSize, QRect, QPoint, Signal, QTimer
from PySide6.QtGui import (QTextOption, QTextCursor, QColor, QTextFormat, QDesktopServices, QPainter, QLinearGradient, QTextCharFormat,
                           QTextFrameFormat)
from PySide6.QtWidgets import (QTextBrowser, QFrame, QLayout, QSizePolicy, QHBoxLayout, QLabel, QWidget, QAbstractScrollArea, QApplication,
                               QToolButton, QPushButton, QStyledItemDelegate, QScrollArea, QDialog, QBoxLayout)
from PySide6.QtCore import QObject, QEvent, QRectF, QVariantAnimation
from PySide6.QtWidgets import QCheckBox, QComboBox, QStackedWidget
from PySide6.QtGui import QKeySequence, QShortcut, QTextListFormat
from . import etiquetas
from .theme import C, pix, icon, css as _scaled
from .i18n import tr


def docs_filter():
    """Filtro de «Adjuntar archivos»: los documentos que Jayth sabe leer (los mismos que el agente) y los de texto y código."""
    from .tools import DOC_EXTS
    text = ("txt md csv tsv json jsonl html css xml yml yaml log ini toml sql srt vtt tex py ipynb js jsx ts tsx vue svelte php rb go rs "
            "java kt swift dart c h cpp hpp cs lua r sh ps1 bat").split()
    return "%s (%s);;%s" % (tr("Documentos y texto"), " ".join(["*" + e for e in DOC_EXTS] + ["*." + e for e in text]), tr("Todos (*.*)"))


# ---------------------------------------------------------------- ventanas que caben en la pantalla
def _screen_of(win, parent=None):
    from PySide6.QtGui import QGuiApplication, QCursor
    ref = parent if parent is not None else win.parentWidget()
    scr = ref.screen() if ref is not None else None
    return scr or QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()


def fit_to_screen(win, w, h, parent=None):
    """Tamaño deseado, pero nunca mayor que la pantalla (en portátiles de 768 px de alto las ventanas se salían)."""
    g = _screen_of(win, parent).availableGeometry()
    win.resize(min(w, g.width() - 24), min(h, g.height() - 48))


def scrollable(widget):
    """Envuelve una zona para que se desplace en vertical si no cabe (sin marco y sin barra horizontal)."""
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setObjectName("pageScroll")
    sa.viewport().setAutoFillBackground(False)
    widget.setAutoFillBackground(False)
    sa.setWidget(widget)
    return sa


def run_dialog(d):
    """Abre un diálogo y lo destruye al cerrarlo: con su ventana madre viva, cada vez que se abría quedaba otro en memoria (y sus
    temporizadores, en marcha). Devuelve lo mismo que exec()."""
    r = d.exec()
    d.deleteLater()
    return r


class TightStack(QStackedWidget):
    """Páginas de las que se ve una: mide lo que la que está a la vista, no lo que la más grande. (Las cortas enseñaban una barra
    de desplazamiento sin nada que desplazar.)"""

    def __init__(self):
        super().__init__()
        self.currentChanged.connect(lambda _i: self.updateGeometry())

    def sizeHint(self):
        p = self.currentWidget()
        return p.sizeHint() if p else super().sizeHint()

    def minimumSizeHint(self):
        p = self.currentWidget()
        return p.minimumSizeHint() if p else super().minimumSizeHint()

    def hasHeightForWidth(self):
        p = self.currentWidget()
        return bool(p and p.hasHeightForWidth())

    def heightForWidth(self, w):
        p = self.currentWidget()
        return p.heightForWidth(w) if p else -1


class ScreenFit(QObject):
    """Para toda la aplicación: un diálogo crece lo mismo que la letra elegida (con «Muy grande» y el tamaño de siempre, todo
    quedaba apretado) y, si es más grande que la pantalla, se encoge y se centra."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Show and isinstance(obj, QDialog) and obj.isWindow():
            g = _screen_of(obj).availableGeometry()
            fr = obj.frameGeometry()
            extra_h, extra_w = fr.height() - obj.height(), fr.width() - obj.width()
            f = 1.0
            if obj.testAttribute(Qt.WA_Resized) and not obj.property("_crecido"):      # (los que se miden por su texto ya crecen solos)
                from .theme import SCALE
                f = max(1.0, SCALE[0])
                obj.setProperty("_crecido", True)                                       # una vez: luego manda lo que haga el usuario
            w = min(int(obj.width() * f), g.width() - extra_w - 8)
            h = min(int(obj.height() * f), g.height() - extra_h - 8)
            if (w, h) != (obj.width(), obj.height()):
                obj.resize(max(w, 200), max(h, 150))
                fr = obj.frameGeometry()
            if not g.contains(fr):           # que no quede ningún borde fuera (el título tampoco)
                x = min(max(fr.x(), g.x()), g.right() - fr.width() + 1)
                y = min(max(fr.y(), g.y()), g.bottom() - fr.height() + 1)
                obj.move(max(x, g.x()), max(y, g.y()))
        return False


_FIT = []


def install_screen_fit(app):
    if not _FIT:
        _FIT.append(ScreenFit(app))
        app.installEventFilter(_FIT[0])


class ElideDelegate(QStyledItemDelegate):
    """Listas de una linea (historial): cada fila mide como mucho el ancho visible y el texto que no cabe
    termina en «…» (el tema oculta las barras horizontales, asi que sin esto el texto se cortaba en el borde)."""

    def sizeHint(self, opt, idx):
        s = super().sizeHint(opt, idx)
        view = self.parent()
        if view is not None:
            s.setWidth(min(s.width(), max(40, view.viewport().width() - 2)))
        return s


def elide_list(lst):
    lst.setItemDelegate(ElideDelegate(lst))
    lst.setTextElideMode(Qt.ElideRight)
    lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    lst.setUniformItemSizes(False)
    _orig = lst.resizeEvent

    def resized(e):           # al cambiar el ancho del panel, recalcula las filas
        _orig(e)
        lst.doItemsLayout()
    lst.resizeEvent = resized

_CODE_FENCE = int(getattr(getattr(QTextFormat, "Property", QTextFormat), "BlockCodeFence", 0x1060))   # bloque ``` del Markdown


BREAK = "\u2063"              # marca invisible de «aquí hay un salto de línea» mientras se importa el Markdown
QUOTE_STEP = 14
_QUOTE = re.compile(r"^\s{0,3}(?:>\s?)+")
_STARTS = re.compile(r"\s*(?:[-*+](?:\s|$)|\d{1,9}[.)](?:\s|$)|#{1,6}(?:\s|$)|>|`{3}|~{3}|</?[a-zA-Z!]|(?:[-*_]\s*){3,}$|=+\s*$|-+\s*$)")
_ALONE = re.compile(r"\s*(?:#{1,6}(?:\s|$)|`{3}|~{3}|</?[a-zA-Z!]|(?:[-*_]\s*){3,}$)")
_TABLE = re.compile(r"\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*$|\s*\|\s*:?-+:?\s*\|\s*$")


def line_breaks(md):
    """Los saltos de línea sueltos de una respuesta, marcados para que se vean. Markdown los convierte en un espacio y juntaba
    los versos de un poema o las opciones «A) … B) …» en un solo renglón; en un chat, lo que el modelo escribe en otra línea
    va en otra línea. No se tocan títulos, tablas ni código, ni un texto cortado a lo ancho («…una frase larga que / sigue»)."""
    lines, out, table = (md or "").split("\n"), [], False
    for i, l in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        q, qn = _QUOTE.match(l), _QUOTE.match(nxt)
        a, b = l[q.end():] if q else l, nxt[qn.end():] if qn else nxt
        if not a.strip():
            table = False
        elif "|" in a and _TABLE.match(b):
            table = True
        ahead = i + 2 < len(lines) and "|" in b and _TABLE.match(_QUOTE.sub("", lines[i + 2]))
        if a.strip() and ahead and not table and "|" not in a:       # una tabla pegada al texto de arriba: Qt no la reconocería
            out += [l, q.group().rstrip() if q else ""]
            continue
        hard = a.endswith("  ") or a.endswith("\\") and not a.endswith("\\\\")
        if not a.strip() or not b.strip() or table or ahead or _ALONE.match(a) or _STARTS.match(b) \
                or (qn and (not q or q.group().count(">") != qn.group().count(">"))) \
                or (not hard and len(a) >= 68 and b.lstrip()[:1].islower()):
            out.append(l)
            continue
        out.append((l.rstrip()[:-1] if hard and a.endswith("\\") else l.rstrip()) + " " + BREAK + "  ")
    return "\n".join(out)


class TextView(QTextBrowser):
    """Texto de solo lectura que nunca ensancha a su contenedor: se ajusta al ancho disponible y crece en alto."""

    def __init__(self, text="", fmt="plain", color=None, size=None, bold=False, selectable=True, mono=False, kind=None):
        super().__init__()
        self.setObjectName("textView")
        self.fmt = fmt
        self.mono = mono
        self.setReadOnly(True)
        self.setOpenLinks(False)                 # nunca navegar dentro del mensaje (lo dejaria en blanco)
        self.anchorClicked.connect(self._open_link)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizeAdjustPolicy(QAbstractScrollArea.AdjustIgnored)
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)    # parte palabras larguisimas si no hay otra
        self.setLineWrapMode(QTextBrowser.WidgetWidth)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.NoFocus)
        self.setContextMenuPolicy(Qt.DefaultContextMenu)
        self.setTextInteractionFlags((Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse) if selectable else Qt.LinksAccessibleByMouse)
        self.viewport().setAutoFillBackground(False)
        extra = ((" color: %s;" % color) if color else "") + ((" font-size: %s;" % size) if size else "") + (" font-weight: 600;" if bold else "")
        if mono:            # salida de comandos y codigo: caja con fondo propio, fuente monoespaciada y borde segun el tipo
            from .osys import mono_font
            self.document().setDocumentMargin(8)
            left = {"add": C["ok"], "del": C["bad"]}.get(kind)
            css = ("QTextBrowser#textView { background: %s; border: 1px solid %s; %s border-radius: 8px; padding: 0; margin: 0; "
                   "font-family: '%s'; font-size: 9.5pt;%s }" % (C["code"], C["line"], ("border-left: 3px solid %s;" % left) if left else "",
                                                                 mono_font(), extra))
        else:
            self.document().setDocumentMargin(0)
            css = "QTextBrowser#textView { background: transparent; border: none; padding: 0; margin: 0;%s }" % extra
        self.setStyleSheet(_scaled(css))
        self._natural = None
        self.setText(text)

    def setText(self, text):
        text = text or ""
        self._quotes = []
        if self.fmt == "md":
            self.setMarkdown(line_breaks(etiquetas.to_md(text, qt=True)))
            self._join_breaks()
            self._wrap_code_blocks()
            self._style_tables()
            self._style_lists()
            self._style_quotes()
        elif self.fmt == "html":
            self.setHtml(text)
        else:
            self.setPlainText(text)
        self._natural = None
        self._fit()

    def text(self):
        return self.toPlainText()

    def _wrap_code_blocks(self):
        """Bloques de codigo del Markdown: se permite partirlos (no desbordan) y llevan fondo propio para leerse mejor."""
        doc = self.document()
        b = doc.begin()
        bg = QColor(C["code"])
        from .osys import mono_font
        mono = QTextCharFormat()
        mono.setFontFamilies([mono_font()])          # el Markdown usa la monoespaciada del sistema (Courier); la de la app se lee mejor
        base = doc.defaultFont().pointSizeF()
        if base <= 0:
            base = self.font().pointSizeF()
        if base > 0:                                  # la monoespaciada se ve más grande que el texto al mismo tamaño
            mono.setFontPointSize(round(base * 0.9, 1))
        while b.isValid():
            f = b.blockFormat()
            if f.nonBreakableLines() or f.hasProperty(_CODE_FENCE):
                f.setNonBreakableLines(False)
                f.setBackground(bg)
                f.setLeftMargin(2)
                c = QTextCursor(b)
                c.setBlockFormat(f)
            it = b.begin()
            while not it.atEnd():
                frag = it.fragment()
                if frag.isValid() and frag.charFormat().fontFixedPitch():
                    c = QTextCursor(doc)
                    c.setPosition(frag.position())
                    c.setPosition(frag.position() + frag.length(), QTextCursor.KeepAnchor)
                    c.mergeCharFormat(mono)
                it += 1
            b = b.next()

    def _style_tables(self):
        """Tablas del Markdown con aspecto de la app: borde fino y discreto, celdas con aire y cabecera con fondo."""
        doc = self.document()
        seen = set()
        b = doc.begin()
        while b.isValid():
            c = QTextCursor(b)
            t = c.currentTable()
            if t is not None and id(t) not in seen and t.firstPosition() not in seen:
                seen.add(t.firstPosition())
                f = t.format()
                f.setBorder(1)
                f.setBorderBrush(QColor(C["line"]))
                f.setBorderStyle(QTextFrameFormat.BorderStyle_Solid)
                f.setBorderCollapse(True)
                f.setCellPadding(6)
                f.setCellSpacing(0)
                f.setTopMargin(4)
                f.setBottomMargin(4)
                t.setFormat(f)
                head = QColor(C["panel2"])
                for col in range(t.columns()):
                    cell = t.cellAt(0, col)
                    cf = cell.format()
                    cf.setBackground(head)
                    cell.setFormat(cf)
            b = b.next()

    def _join_breaks(self):
        """Los saltos marcados por line_breaks: Qt los importa como otro párrafo (y, en una lista, como otro punto); aquí
        vuelven a ser un salto de línea dentro del mismo."""
        doc = self.document()
        at = []
        b = doc.begin()
        while b.isValid():
            t = b.text()
            if t.endswith(" " + BREAK) and b.next().isValid():
                at.append(b.position() + b.length() - 3)
            b = b.next()
        for pos in reversed(at):                     # de atrás hacia delante: las posiciones anteriores no se mueven
            c = QTextCursor(doc)
            c.setPosition(pos)
            c.setPosition(pos + 3, QTextCursor.KeepAnchor)
            c.insertText("\u2028")
        c = doc.find(BREAK)
        while not c.isNull():                        # alguna que cayó donde no era un salto
            c.removeSelectedText()
            c = doc.find(BREAK, c)

    def _style_lists(self):
        """Las viñetas, por su nivel (● ○ ■) y no por el signo que escribió el modelo: Qt pinta «*» como un círculo hueco."""
        seen, b = set(), self.document().begin()
        while b.isValid():
            lst = b.textList()
            if lst is not None and lst.objectIndex() not in seen:
                seen.add(lst.objectIndex())
                f = lst.format()
                if f.style() in (QTextListFormat.ListDisc, QTextListFormat.ListCircle, QTextListFormat.ListSquare):
                    want = {1: QTextListFormat.ListDisc, 2: QTextListFormat.ListCircle}.get(f.indent(), QTextListFormat.ListSquare)
                    if f.style() != want:
                        f.setStyle(want)
                        lst.setFormat(f)
            b = b.next()

    def _style_quotes(self):
        """Citas (>): con sangría corta, algo más tenues y una línea a la izquierda (la pinta paintEvent)."""
        doc = self.document()
        dim = QTextCharFormat()
        dim.setForeground(QColor(C["mut"]))
        b = doc.begin()
        while b.isValid():
            level = b.blockFormat().intProperty(QTextFormat.BlockQuoteLevel)
            if level > 0:
                f = b.blockFormat()
                f.setLeftMargin(QUOTE_STEP * level)
                f.setRightMargin(0)
                c = QTextCursor(b)
                c.setBlockFormat(f)
                it = b.begin()
                while not it.atEnd():
                    frag = it.fragment()
                    if frag.isValid() and not frag.charFormat().isAnchor():
                        c.setPosition(frag.position())
                        c.setPosition(frag.position() + frag.length(), QTextCursor.KeepAnchor)
                        c.mergeCharFormat(dim)
                    it += 1
                self._quotes.append((b.blockNumber(), level))
            b = b.next()

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self._quotes:
            return
        doc, p = self.document(), QPainter(self.viewport())
        lay, prev = doc.documentLayout(), (-2, 0, 0)          # (bloque, fin, nivel) de la línea de cita anterior
        for n, level in self._quotes:
            b = doc.findBlockByNumber(n)
            r = lay.blockBoundingRect(b)
            left = r.left() + b.layout().lineAt(0).x() - QUOTE_STEP * level
            for i in range(level):                            # párrafos seguidos de la misma cita: una sola línea, sin cortes
                top = prev[1] if prev[0] == n - 1 and i < prev[2] else r.top()
                p.fillRect(QRectF(left + QUOTE_STEP * i, top, 3, r.bottom() - top), QColor(C["acc"]))
            prev = (n, r.bottom(), level)
        p.end()

    def _open_link(self, url):
        """Enlaces de una respuesta: web y correo en el navegador; rutas de archivo existentes con su programa."""
        from . import osys
        import os
        s = url.toString()
        if url.scheme() in ("http", "https", "mailto"):
            QDesktopServices.openUrl(url)
        elif url.isLocalFile() and os.path.exists(url.toLocalFile()):
            osys.open_path(url.toLocalFile())
        elif os.path.exists(s):
            osys.open_path(s)

    def natural_width(self):
        """Ancho que ocuparia el texto sin partir lineas (para burbujas que se ajustan a su contenido)."""
        if self._natural is None:
            doc = self.document().clone()
            doc.setTextWidth(-1)
            self._natural = int(math.ceil(doc.idealWidth())) + 2
        return self._natural

    def _fit(self):
        w = max(20, self.viewport().width())
        doc = self.document()
        doc.setTextWidth(w)
        h = int(math.ceil(doc.size().height())) + 1 + 2 * self.frameWidth()
        if h != self.height():
            self.setFixedHeight(h)
            self.updateGeometry()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def sizeHint(self):
        return QSize(min(self.natural_width(), 4000), self.height())

    def minimumSizeHint(self):
        return QSize(24, self.height())

    def wheelEvent(self, e):
        """La rueda desplaza la conversacion que contiene este texto (el texto nunca tiene barra propia)."""
        area = self.parentWidget()
        while area is not None and not isinstance(area, QAbstractScrollArea):
            area = area.parentWidget()
        if area is not None:
            QApplication.sendEvent(area.viewport(), e)
            e.accept()
        else:
            e.ignore()


class _Fade(QWidget):
    """Degradado de transparente al color de fondo: indica que hay mas contenido debajo."""

    def __init__(self, parent, color):
        super().__init__(parent)
        self.color = QColor(color)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def paintEvent(self, e):
        p = QPainter(self)
        g = QLinearGradient(0, 0, 0, self.height())
        c0 = QColor(self.color)
        c0.setAlpha(0)
        g.setColorAt(0.0, c0)
        g.setColorAt(0.75, self.color)
        g.setColorAt(1.0, self.color)
        p.fillRect(self.rect(), g)
        p.end()


class Collapsible(QWidget):
    """Muestra solo el principio de un contenido largo (mensaje, salida de un comando…) con un difuminado abajo y una
    flecha para desplegarlo; desplegado, la flecha lo vuelve a plegar. Si el contenido es corto no cambia nada."""
    toggled = Signal(bool)

    def __init__(self, child, limit=220, fade=None, slack=60):
        super().__init__()
        self.child, self.limit, self.slack, self.expanded = child, limit, slack, False
        child.setParent(self)
        child.installEventFilter(self)
        self.fade = _Fade(self, fade or C["bg"])
        self.btn = QToolButton(self)
        self.btn.setObjectName("expandBtn")
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setFixedSize(26, 26)
        self.btn.setIconSize(QSize(12, 12))
        self.btn.clicked.connect(self.toggle)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._busy = False
        self._relayout()

    def foldable(self):
        return self._full() > self.limit + self.slack

    def _full(self):
        w = max(40, self.width())
        if self.child.hasHeightForWidth():
            return self.child.heightForWidth(w)
        if isinstance(self.child, TextView):
            return self.child.height()
        return self.child.sizeHint().height()

    def toggle(self):
        self.expanded = not self.expanded
        self._relayout()
        self.toggled.emit(self.expanded)

    def eventFilter(self, obj, e):
        if obj is self.child and e.type() in (e.Type.Resize, e.Type.LayoutRequest) and not self._busy:
            QTimer.singleShot(0, self, self._relayout)            # (con su dueño: si se borra antes, no llega a correr)
        return False

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._relayout()

    def _relayout(self):
        if self._busy:
            return
        self._busy = True
        try:
            w = max(40, self.width())
            if not isinstance(self.child, TextView):
                self.child.resize(w, self._full())
            else:
                self.child.setGeometry(0, 0, w, self.child.height())
            full = self._full()
            fold = full > self.limit + self.slack
            if not fold:
                self.fade.hide()
                self.btn.hide()
                h = full
            elif self.expanded:
                self.fade.hide()
                h = full + 30                       # sitio para la flecha de plegar
            else:
                h = self.limit
                self.fade.setGeometry(0, h - 70, w, 70)
                self.fade.show()
                self.fade.raise_()
            if fold:
                self.btn.setIcon(_icon("ui_chevron_abajo" if not self.expanded else "ui_chevron_arriba", C["tx"], 12))
                self.btn.setToolTip(tr("Mostrar todo") if not self.expanded else tr("Mostrar menos"))
                self.btn.move((w - self.btn.width()) // 2, h - self.btn.height() - 2)
                self.btn.show()
                self.btn.raise_()
            if self.height() != h:
                self.setFixedHeight(h)
        finally:
            self._busy = False

    def sizeHint(self):
        return QSize(self.child.sizeHint().width(), self.height())

    def minimumSizeHint(self):
        return QSize(40, self.height())


def _icon(name, color, size):
    from .theme import icon
    ic = icon(name, color, size)
    if ic.isNull() and name == "ui_chevron_arriba":            # si falta el icono, el de abajo girado
        from PySide6.QtGui import QTransform, QIcon
        return QIcon(pix("ui_chevron_abajo", color, size).transformed(QTransform().rotate(180)))
    return ic


class FitLabel(QLabel):
    """Una línea que elige, de varias versiones del texto (de la más larga a la más corta), la que cabe.
    Así las estadísticas no se parten en cuatro líneas en un panel estrecho; la completa queda en el tooltip."""

    def __init__(self):
        super().__init__()
        self.options, self.tip = [], ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(20)

    def set_options(self, options, tip=""):
        self.options = [o for o in options if o]
        self.tip = tip
        self._fit()

    def _fit(self):
        if not self.options:
            return super().setText("")
        w = max(10, self.width())
        fm = self.fontMetrics()
        pick = next((o for o in self.options if fm.horizontalAdvance(o) <= w), None)
        super().setText(pick if pick is not None else fm.elidedText(self.options[-1], Qt.ElideRight, w))
        full = self.options[0]
        self.setToolTip(full + ("\n" + self.tip if self.tip else "") if pick != full else self.tip)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def sizeHint(self):
        s = super().sizeHint()
        return QSize(self.fontMetrics().horizontalAdvance(self.options[-1]) if self.options else 0, s.height())

    def minimumSizeHint(self):
        return QSize(20, super().minimumSizeHint().height())


class ElidedLabel(QLabel):
    """Una línea que se recorta con «…» cuando no cabe (el texto completo queda en el tooltip)."""

    def __init__(self, text=""):
        super().__init__()
        self.full = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(30)
        self.setText(text)

    def setText(self, text):
        self.full = text or ""
        self._elide()

    def text(self):
        return self.full

    def _elide(self):
        w = max(10, self.width())
        super().setText(self.fontMetrics().elidedText(self.full, Qt.ElideRight, w))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.full) + 4, super().sizeHint().height())


class FlowLayout(QLayout):
    """Como un QHBoxLayout pero baja a la siguiente fila lo que no cabe (botones de aprobacion, etiquetas…)."""

    def __init__(self, parent=None, spacing=6):
        super().__init__(parent)
        self._items = []
        self._sp = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return s + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do(self, rect, test):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = r.x(), r.y(), 0
        for it in self._items:
            if it.widget() is not None and it.widget().isHidden():
                continue
            sh = it.sizeHint()
            w = min(sh.width(), r.width())
            nx = x + w + self._sp
            if nx - self._sp > r.right() + 1 and line_h > 0:
                x, y = r.x(), y + line_h + self._sp
                nx, line_h = x + w + self._sp, 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), QSize(w, sh.height())))
            x, line_h = nx, max(line_h, sh.height())
        return y + line_h - rect.y() + m.bottom()


def buttons(*widgets, spacing=8):
    """Una fila de botones que baja a la siguiente lo que no cabe (con letra grande o en idiomas largos se cortaban)."""
    f = FlowLayout(spacing=spacing)
    for w in widgets:
        f.addWidget(w)
    return f


class SettingRow(QWidget):
    """Fila de una opción: nombre y explicación a la izquierda y el control a la derecha; si no caben los dos (letra grande,
    ventana estrecha), el control pasa debajo. Un clic en la fila de un interruptor lo cambia (no hace falta acertar en él)."""
    switch = None
    GAP = 18

    def __init__(self):
        super().__init__()
        self.setProperty("setRow", True)
        self.top = self.texts = self.side = None

    def put(self, texts, side=None, align=Qt.AlignVCenter):
        """texts: layout con el nombre y lo que lo explica; side: el control. Devuelve la fila para añadirla al layout."""
        self.top, self.texts, self.side, self.align = QBoxLayout(QBoxLayout.LeftToRight), texts, side, align
        self.top.setSpacing(self.GAP)
        self.top.addLayout(texts, 1)
        if side is not None:
            self.top.addWidget(side, 0, align | Qt.AlignRight)
        return self.top

    def _side_width(self):
        return max(self.side.minimumWidth(), min(self.side.sizeHint().width(), self.side.maximumWidth()))

    def _fit(self):
        if self.side is None:
            return
        below = self.texts.minimumSize().width() + self.GAP + self._side_width() > self.width()
        if below != (self.top.direction() == QBoxLayout.TopToBottom):
            self.top.setDirection(QBoxLayout.TopToBottom if below else QBoxLayout.LeftToRight)
            self.top.setSpacing(8 if below else self.GAP)
            self.top.setAlignment(self.side, Qt.AlignLeft if below else self.align | Qt.AlignRight)
            self.layout().invalidate()                    # si no, sigue diciendo el ancho de antes y la fila va y viene
            self.updateGeometry()

    def resizeEvent(self, e):
        self._fit()
        super().resizeEvent(e)

    def event(self, e):
        if e.type() == QEvent.LayoutRequest:              # cambió el texto o el ancho del control
            self._fit()
        return super().event(e)

    def minimumSizeHint(self):
        s = super().minimumSizeHint()
        if self.side is None:
            return s
        # siempre el ancho que hace falta con el control debajo, esté donde esté: así el sitio no depende de cómo esté puesta
        return QSize(max(self.texts.minimumSize().width(), self._side_width()), s.height())

    def mouseReleaseEvent(self, e):
        if self.switch is not None and e.button() == Qt.LeftButton and self.switch.isEnabled():
            self.switch.toggle()
        super().mouseReleaseEvent(e)


class OptionRow(QPushButton):
    """Opcion a todo el ancho (boton de verdad: teclado, foco y lector de pantalla), con icono opcional y texto que
    se ajusta en varias lineas."""

    def __init__(self, text, ico=None, name="optionRow", color=None):
        super().__init__()
        self.setObjectName(name)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(text)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 9, 12, 9)
        h.setSpacing(10)
        self.icon_lbl = None
        if ico:
            il = self.icon_lbl = QLabel()
            il.setPixmap(pix(ico, color or C["acc"], 16))
            il.setFixedSize(18, 18)
            h.addWidget(il, 0, Qt.AlignTop)
        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)     # nunca impone su ancho
        self.label.setMinimumWidth(40)
        self.label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        h.addWidget(self.label, 1)
        self.text_value = text

    # el tamaño lo decide el contenido (icono + texto ajustable), no el texto del boton
    def sizeHint(self):
        return self.layout().sizeHint()

    def minimumSizeHint(self):
        m = self.layout().contentsMargins()
        return QSize(60, self.label.minimumSizeHint().height() + m.top() + m.bottom())

    def heightForWidth(self, w):
        return self.layout().heightForWidth(w)

    def hasHeightForWidth(self):
        return True

    def resizeEvent(self, e):
        # el texto va centrado en vertical: con una sola línea el icono también (si no, queda más alto que el texto
        # cuando la fila es más alta); con varias, arriba, a la altura de la primera
        super().resizeEvent(e)
        if self.icon_lbl is not None and self.label.width() > 0:
            one = self.label.heightForWidth(self.label.width()) < self.label.fontMetrics().lineSpacing() * 1.6
            want = Qt.AlignVCenter if one else Qt.AlignTop
            if self.layout().itemAt(0).alignment() != want:
                self.layout().setAlignment(self.icon_lbl, want)


class Switch(QCheckBox):
    """Interruptor de encendido/apagado con el estilo de Jayth. Es un QCheckBox (toggled, isChecked, text) que se
    dibuja como un interruptor: el texto no se pinta, va en la etiqueta de su fila."""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(text)
        self._pos = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.valueChanged.connect(self._moved)
        self.toggled.connect(self._go)

    def sizeHint(self):
        return QSize(40, 22)

    def minimumSizeHint(self):
        return self.sizeHint()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def _moved(self, v):
        self._pos = float(v)
        self.update()

    def _go(self, on):
        if not self.isVisible():
            self._pos = 1.0 if on else 0.0
            return self.update()
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def showEvent(self, e):
        self._pos = 1.0 if self.isChecked() else 0.0
        super().showEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = 40, 22
        y = (self.height() - h) / 2.0
        k = self._pos
        off, on = QColor(C["panel2"]), QColor(C["acc"])
        track = QColor(int(off.red() + (on.red() - off.red()) * k), int(off.green() + (on.green() - off.green()) * k),
                       int(off.blue() + (on.blue() - off.blue()) * k))
        if not self.isEnabled():
            track.setAlpha(110)
        p.setPen(QColor(C["line"]) if k < 0.5 else Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(0.5, y + 0.5, w - 1, h - 1, h / 2.0, h / 2.0)
        d = h - 6
        x = 3 + (w - 6 - d) * k
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF") if k >= 0.5 else QColor(C["mut"]))
        p.drawEllipse(QRectF(x, y + 3, d, d))
        if self.hasFocus():
            p.setPen(QColor(C["acc"]))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(-0.5, y - 0.5, w + 1, h + 1), h / 2.0 + 1, h / 2.0 + 1)
        p.end()


def _tip(text):
    return "<p style='max-width:340px'>%s</p>" % _escape(text).replace("\n", "<br>")


class HelpButton(QToolButton):
    """El «?» junto al nombre de un ajuste. (Clase aparte: crear una por botón se llevaba parte de lo que tarda Ajustes.)"""

    def __init__(self, text, target=None):
        super().__init__()
        self.text_value, self.target = text, target
        self.setObjectName("helpBtn")
        self.setIcon(icon("ui_ayuda", C["faint"], 14))
        self.setIconSize(QSize(14, 14))
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(_tip(text))
        self.setAccessibleName(tr("Más información"))
        self.setFocusPolicy(Qt.TabFocus)
        if target is not None:
            self.setCheckable(True)
            target.setVisible(False)
            self.toggled.connect(self._show)

    def _show(self, on):
        self.target.setVisible(on)
        self.setIcon(icon("ui_ayuda", C["acc"] if on else C["faint"], 14))

    def event(self, e):                               # el texto se lee al mostrarse: puede haber cambiado
        if e.type() == QEvent.ToolTip:
            self.setToolTip(_tip(self.target.text() if self.target is not None else self.text_value))
        return super().event(e)


def help_button(text, target=None):
    """El «?» junto al nombre de un ajuste: al pasar el ratón muestra la explicación y al pulsarlo la despliega (o la
    recoge) debajo, en `target`. Así la página enseña solo los nombres y quien quiera saber más lo tiene a un clic."""
    return HelpButton(text, target)


def title_help(title, text):
    """Un título con su «?» al lado: la explicación larga, para quien la quiera."""
    row = QHBoxLayout()
    row.setSpacing(4)
    row.addWidget(title)
    b = help_button(text)
    b.setAccessibleName(tr("Más información: %s") % title.text())
    row.addWidget(b)
    row.addStretch(1)
    return row


def named(w, text):
    """La etiqueta de un campo: el lector de pantalla dice su nombre al llegar a él, y pulsarla lleva al campo."""
    l = QLabel(text)
    l.setBuddy(w)
    w.setAccessibleName(text)
    return l


def by_keyboard(lst, on_item):
    """En una lista en la que se elige con un clic, Entrar hace lo mismo sobre el elemento señalado con las flechas."""
    for k in ("Return", "Enter"):
        QShortcut(QKeySequence(k), lst, lambda: lst.currentItem() and on_item(lst.currentItem()), context=Qt.WidgetShortcut)


def name_with_help(name, help_label):
    """Fila con el nombre del ajuste y su «?» pegado (la explicación, en help_label, queda recogida)."""
    row = QHBoxLayout()
    row.setSpacing(4)
    row.setContentsMargins(0, 0, 0, 0)
    if name.fontMetrics().horizontalAdvance(name.text()) * 1.1 <= 430:   # corto: en una línea, con el «?» pegado
        name.setWordWrap(False)
        row.addWidget(name, 0, Qt.AlignVCenter)
        fits = True
    else:                                                            # largo: ocupa la columna y se parte
        row.addWidget(name, 1, Qt.AlignVCenter)
        fits = False
    b = help_button(help_label.text(), help_label)
    b.setAccessibleName(tr("Más información: %s") % name.text())
    row.addWidget(b, 0, Qt.AlignVCenter)
    if fits:
        row.addStretch(1)
    help_label.helpBtn = b
    return row


class ElideCombo(QComboBox):
    """Lista desplegable de ancho fijo: si la opción elegida no cabe, termina en «…» (completa en el tooltip y en la
    lista desplegada, que se abre con el ancho de la opción más larga)."""

    def paintEvent(self, e):
        from PySide6.QtWidgets import QStylePainter, QStyleOptionComboBox, QStyle
        p = QStylePainter(self)
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        room = self.style().subControlRect(QStyle.CC_ComboBox, opt, QStyle.SC_ComboBoxEditField, self).width()
        full = opt.currentText
        opt.currentText = self.fontMetrics().elidedText(full, Qt.ElideRight, max(20, room - 4))
        self.setToolTip(full if opt.currentText != full else "")
        p.drawComplexControl(QStyle.CC_ComboBox, opt)
        p.drawControl(QStyle.CE_ComboBoxLabel, opt)

    def showPopup(self):
        fm = self.fontMetrics()
        widest = max((fm.horizontalAdvance(self.itemText(i)) for i in range(self.count())), default=0)
        self.view().setMinimumWidth(min(620, max(self.width(), widest + 48)))
        super().showPopup()


def narrow(combo, least=12):
    """Una lista desplegable que puede estrecharse (y acaba en «…»): con el ancho de su opción más larga, sacaba la página de
    la ventana con letra grande."""
    combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(least)
    combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    return combo


class Columns(QWidget):
    """Bloques en dos columnas que pasan a una sola cuando no caben (idiomas con textos largos o letra grande)."""

    def __init__(self, blocks, cols=2, hspace=24, vspace=14, least=0):
        """least: ancho con el que cada bloque ya se lee bien, si lleva texto que se parte (si no, el de su contenido)."""
        super().__init__()
        self.least = least
        from PySide6.QtWidgets import QGridLayout
        self.blocks, self.cols, self.n = list(blocks), cols, 0
        self.g = QGridLayout(self)
        self.g.setContentsMargins(0, 0, 0, 0)
        self.g.setHorizontalSpacing(hspace)
        self.g.setVerticalSpacing(vspace)
        self._place(cols)

    def _need(self):
        return max((max(self.least, b.minimumSizeHint().width()) if self.least else b.sizeHint().width() for b in self.blocks), default=0)

    def _place(self, n):
        if n == self.n:
            return
        for b in self.blocks:
            self.g.removeWidget(b)
        for i, b in enumerate(self.blocks):
            self.g.addWidget(b, i // n, i % n)
        for c in range(self.cols):
            self.g.setColumnStretch(c, 1 if c < n else 0)
        self.n = n

    def minimumSizeHint(self):
        return QSize(min(self._need(), 280), super().minimumSizeHint().height())

    def resizeEvent(self, e):
        need = self._need()
        n = max(1, min(self.cols, (e.size().width() + self.g.horizontalSpacing()) // max(1, need + self.g.horizontalSpacing())))
        if n != self.n:
            self._place(n)
            self.updateGeometry()
        super().resizeEvent(e)
