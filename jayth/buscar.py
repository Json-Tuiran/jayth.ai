# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Ctrl+F: buscar en la conversación a la vista o en el archivo abierto. Resalta todo lo que coincide y va saltando de una
coincidencia a otra; no distingue mayúsculas ni tildes («informacion» encuentra «Información»)."""
import unicodedata
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QColor, QTextCursor, QTextCharFormat
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QLabel, QToolButton, QTextEdit
from .theme import C, icon
from .i18n import tr

MAX = 2000                # coincidencias que se resaltan como mucho (una sola letra en una conversación larga)


def _base(ch):
    """La letra sin tilde y en minúscula, siempre una sola: las posiciones no se mueven."""
    b = unicodedata.normalize("NFD", ch)[0].lower()
    return b if len(b) == 1 else ch


_PLAIN = {i: b for i in (*range(0x41, 0x250), *range(0x370, 0x530), *range(0x1E00, 0x2000)) for b in (_base(chr(i)),) if b != chr(i)}
_PLAIN[0xA0] = " "


def matches(text, what):
    """Posiciones (inicio, fin) de `what` en `text`, contadas como las cuenta Qt (los emojis valen por dos)."""
    t, w = text.translate(_PLAIN), what.translate(_PLAIN)
    out, i = [], t.find(w) if w.strip() else -1
    wide = any(ord(c) > 0xFFFF for c in text) if i >= 0 else False

    def at(n):
        return len(text[:n].encode("utf-16-le", "surrogatepass")) // 2 if wide else n
    while i >= 0 and len(out) < MAX:
        out.append((at(i), at(i + len(w))))
        i = t.find(w, i + len(w))
    return out


class FindBar(QFrame):
    """Barra de búsqueda. views(): los textos donde buscar, en el orden en que se leen; show_match(vista, cursor): llevarla
    a la vista; mark(vista, selecciones): pintarlas."""

    def __init__(self, hint, views, show_match, mark, back_to=None):
        super().__init__()
        self.setObjectName("findBar")
        self.views, self.show_match, self.mark, self.back_to = views, show_match, mark, back_to
        self.found, self.at, self._marked = [], -1, []
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 5, 8, 5)
        h.setSpacing(4)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(hint)
        self.edit.setAccessibleName(hint)
        self.edit.setClearButtonEnabled(True)
        self.edit.installEventFilter(self)
        h.addWidget(self.edit, 1)
        self.count = QLabel()
        self.count.setObjectName("muted")
        h.addWidget(self.count)
        self.btns = []
        for ico, tip, cb in (("ui_chevron_arriba", tr("Anterior (Mayús+Intro)"), lambda: self.go(-1)), ("ui_chevron_abajo", tr("Siguiente (Intro)"), lambda: self.go(1)),
                             ("ui_cerrar", tr("Cerrar la búsqueda (Esc)"), self.close_)):
            b = QToolButton()
            b.setToolTip(tip)
            b.setAccessibleName(tip.split(" (")[0])
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(cb)
            h.addWidget(b)
            self.btns.append((b, ico))
        self.retheme()
        self._soon = QTimer(self, singleShot=True, interval=120, timeout=self.search)
        self.edit.textChanged.connect(lambda *_: self._soon.start())
        self.hide()

    def retheme(self):
        for b, ico in self.btns:
            b.setIcon(icon(ico, C["mut"], 13))
        if self.found:
            self._paint()

    def open_(self):
        self.show()
        self.edit.setFocus()
        self.edit.selectAll()
        if self.edit.text():
            self.search()

    def close_(self):
        if self.isHidden():
            return
        self._clear()
        self.found, self.at = [], -1
        self.count.setText("")
        self.hide()
        if self.back_to:
            self.back_to()

    def eventFilter(self, obj, e):
        if e.type() == e.Type.KeyPress:
            if e.key() == Qt.Key_Escape:
                self.close_()
                return True
            if e.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.go(-1 if e.modifiers() & Qt.ShiftModifier else 1)
                return True
        return super().eventFilter(obj, e)

    # ---- buscar
    def _scan(self):
        what = self.edit.text()
        self.found = [(v, a, b) for v in self.views() for a, b in matches(v.toPlainText(), what)][:MAX] if what.strip() else []

    def search(self):
        """Busca de nuevo y se queda en la primera coincidencia a partir de donde estaba."""
        self._soon.stop()
        old = self.found[self.at][:2] if 0 <= self.at < len(self.found) else None
        self._scan()
        self.at = -1
        if self.found:
            self.at = next((i for i, f in enumerate(self.found) if old and f[0] is old[0] and f[1] >= old[1]), 0)
        self._paint(go=True)

    def go(self, step):
        if self._soon.isActive():                # Intro nada más escribir: la búsqueda pendiente ya es el primer salto
            return self.search()
        at, n = self.at, len(self.found)
        self._scan()                             # la conversación pudo crecer desde la última vez
        if self.found:
            self.at = (at + step) % len(self.found) if n else 0
        else:
            self.at = -1
        self._paint(go=True)

    def _clear(self):
        for v in self._marked:
            try:
                self.mark(v, [])
            except RuntimeError:                 # esa respuesta ya no está
                pass
        self._marked = []

    def _paint(self, go=False):
        self._clear()
        by, soft = {}, QColor(C["warn"])
        soft.setAlpha(70)
        for i, (v, a, b) in enumerate(self.found):
            s = QTextEdit.ExtraSelection()
            s.cursor = QTextCursor(v.document())
            s.cursor.setPosition(a)
            s.cursor.setPosition(b, QTextCursor.KeepAnchor)
            f = QTextCharFormat()
            f.setBackground(QColor(C["warn"]) if i == self.at else soft)
            if i == self.at:
                f.setForeground(QColor(C["bg"]))
            s.format = f
            by.setdefault(id(v), (v, []))[1].append(s)
            if i == self.at and go:
                here = (v, s.cursor)
        for v, sels in by.values():
            self.mark(v, sels)
            self._marked.append(v)
        if self.found:
            self.count.setText(tr("%d de %d") % (self.at + 1, len(self.found)))
            if go:
                self.show_match(*here)
        else:
            self.count.setText(tr("Sin resultados") if self.edit.text().strip() else "")
        self.edit.setProperty("miss", bool(self.edit.text().strip()) and not self.found)


def scroll_to(area, view, cursor):
    """Lleva a la vista, a un tercio de la altura, el punto de `view` donde está el cursor."""
    r = view.cursorRect(cursor)
    y = view.viewport().mapTo(area.widget(), QPoint(0, r.top())).y()
    bar, h = area.verticalScrollBar(), area.viewport().height()
    if not bar.value() + 30 <= y <= bar.value() + h - 60:
        bar.setValue(int(y - h / 3))
