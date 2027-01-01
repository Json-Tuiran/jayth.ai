# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Piezas del chat: los pasos del agente, las tarjetas de lo que crea, los avisos, la respuesta con sus acciones, el mensaje del
usuario y la caja de escribir. El panel que las junta (ChatPanel) y la ventana están en desktop.py, que las vuelve a exportar."""
import os, re, html, json, time, shutil, datetime
from PySide6.QtCore import Qt, QTimer, Signal, QSize, QPoint, QRect, QRectF, QEvent, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import (QPixmap, QImage, QKeySequence, QShortcut, QGuiApplication, QTransform, QTextCursor, QColor, QFontMetrics,
                           QAccessible, QAccessibleAnnouncementEvent)
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QProgressBar, QPushButton, QListWidgetItem, QFrame,
                               QPlainTextEdit, QFileDialog, QMenu, QSizePolicy, QToolButton, QLineEdit,
                               QGraphicsOpacityEffect)
from . import APP_NAME, core, paths, osys, i18n, agent as A, tools as T
from .i18n import tr
from . import theme
from .theme import C, restyle, icon, pix
from .wizard import btn, lbl, where_runs
from .feedback import FeedbackDialog
from .widgets import TextView, FlowLayout, OptionRow, ElidedLabel, FitLabel, Collapsible, run_dialog
from . import chatview as CV

MODE_LABEL = {k: re.split("[:：]", v)[0] for k, v in A.MODES.items()}       # japonés y chino usan «：»
EFFORT_CHIP = {"low": tr("esfuerzo bajo"), "medium": tr("esfuerzo medio"), "high": tr("esfuerzo alto"), "max": tr("esfuerzo máximo")}


def efforts(cfg):
    """(nivel, nombre, explicación) de los niveles de esfuerzo que ofrece el modelo elegido: tres y, algunos, «Máximo»."""
    known = {k: (l, d) for k, l, d in core.EFFORTS}
    known.setdefault("max", (tr("Máximo"), tr("Todo lo que da el modelo, tarde lo que tarde.")))
    f = getattr(core, "effort_levels", None)
    return [(k, *known[k]) for k in (f(cfg) if f else ("low", "medium", "high")) if k in known]


def effort_now(cfg):
    """El nivel en uso, como lo da efforts()."""
    ls, k = efforts(cfg), core.effort_of(cfg)
    return next((x for x in ls if x[0] == k), ls[-1])


MODE_ICON = {"readonly": "est_bloqueado", "plan": "ui_menu_hamburguesa", "ask": "ui_ayuda", "edits": "acc_renombrar", "auto": "hub_lanzar"}


def where_text(cfg):
    """El pie del chat: dónde piensa el modelo que usas de verdad (decía «Se ejecuta en tu equipo» también con uno por API)."""
    where, who = where_runs(cfg)
    if where == "aqui":
        return tr("Se ejecuta en tu equipo")
    if where == "red":
        return tr("El modelo está en otro equipo de tu red (%s)") % who
    return tr("Responde %s, por internet") % who


CODE_NAME = APP_NAME + " Code"
SHOW_IN = tr("Mostrar en el Explorador") if osys.WIN else (tr("Mostrar en el Finder") if osys.MAC else tr("Abrir la carpeta"))


# ---------------------------------------------------------------- utilidades de interfaz
def pix_label(name, color=None, size=16):
    l = QLabel()
    l.setPixmap(pix(name, color, size))
    l.setFixedSize(size + 4, size + 4)
    l.setAlignment(Qt.AlignCenter)
    return l


def tbtn(ico, tip="", cb=None, color=None, size=18, name=None):
    b = QToolButton()
    b.setIcon(icon(ico, color or C["mut"], size))
    b.setIconSize(QSize(size, size))
    b.setToolTip(tip)                  # (de aquí sale también su nombre para los lectores de pantalla: theme._name)
    b.setCursor(Qt.PointingHandCursor)
    if name:
        b.setObjectName(name)
    if cb:
        b.clicked.connect(cb)
    return b


def hline():
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet("background:%s" % C["line"])
    return f


def mono(text, kind=None, max_h=260):
    """Codigo o salida de un comando: caja monoespaciada que se parte al ancho; si es larga se muestra plegada
    (difuminado abajo y flecha para verla entera) en vez de una barra de desplazamiento dentro del chat."""
    return Collapsible(TextView(text, "plain", mono=True, kind=kind), limit=max_h, fade=C["bg"], slack=40)


def md_label(text=""):
    """Respuesta del agente en Markdown. Nunca ensancha el panel: parte código, rutas y URL largas. Los bloques de código
    llevan barra propia, los comandos botones de copiar y ejecutar y las rutas son enlaces (ver chatview)."""
    v = CV.MessageView("10.5pt")
    v.setText(text)
    return v


class Clickable(QWidget):
    clicked = Signal()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()


class Veil(Clickable):
    """Velo semitransparente sobre el contenido (p. ej. detrás de la barra lateral que se asoma); un clic lo cierra."""

    def __init__(self, parent, alpha=60):
        super().__init__(parent)
        self.alpha = alpha

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, self.alpha))
        p.end()


_SPEAKER, _SPEAKING, _SPEAK_OK = None, None, None


def speaker():
    """Lector de voz único de la aplicación."""
    global _SPEAKER
    if _SPEAKER is None:
        from .voice import Speaker
        _SPEAKER = Speaker()
    return _SPEAKER


def speaker_available():
    global _SPEAK_OK
    if _SPEAK_OK is None:
        try:
            from .voice import Speaker
            _SPEAK_OK = Speaker.available()
        except Exception:
            _SPEAK_OK = False
    return _SPEAK_OK

# ---------------------------------------------------------------- animaciones
def animations_on():
    return core.SET.snapshot().get("animations", True)


def fade_in(w, ms=220):
    """Aparicion suave; el efecto se retira al terminar (los efectos graficos ralentizan el texto)."""
    if not animations_on():
        return
    eff = QGraphicsOpacityEffect(w)
    eff.setOpacity(0.0)
    w.setGraphicsEffect(eff)
    a = QPropertyAnimation(eff, b"opacity", w)
    a.setDuration(ms)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.OutCubic)
    a.finished.connect(lambda: w.setGraphicsEffect(None))
    a.start(QPropertyAnimation.DeleteWhenStopped)


class Spinner(QLabel):
    """Icono de carga que gira (o fijo si las animaciones estan desactivadas)."""

    def __init__(self, name="est_cargando", color=None, size=14):
        super().__init__()
        self.base = pix(name, color or C["acc"], size)
        self.size_ = size
        self.setFixedSize(size + 4, size + 4)
        self.setAlignment(Qt.AlignCenter)
        self.angle = 0
        self.t = QTimer(self, interval=60, timeout=self._step)
        self.setPixmap(self.base)

    def start(self, name=None, color=None):
        if name:
            self.base = pix(name, color or C["acc"], self.size_)
        self.setPixmap(self.base)
        if animations_on():
            self.t.start()

    def stop(self, pixmap=None):
        self.t.stop()
        self.setPixmap(pixmap or self.base)

    def _step(self):
        self.angle = (self.angle + 30) % 360
        p = self.base.transformed(QTransform().rotate(self.angle), Qt.SmoothTransformation)
        p.setDevicePixelRatio(self.base.devicePixelRatio())
        self.setPixmap(p)


class WaveBars(QWidget):
    """Onda de audio: barras que avanzan de derecha a izquierda con el volumen del micrófono. En modo «procesando»
    las barras ondulan suavemente (mientras la voz se pasa a texto)."""

    def __init__(self, bars=48):
        super().__init__()
        from collections import deque
        self.levels = deque([0.0] * bars, maxlen=bars)
        self.busy = False
        self.phase = 0.0
        self.setMinimumHeight(28)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def push(self, level):
        self.levels.append(max(0.0, min(1.0, level)))
        self.update()

    def set_busy(self, on):
        self.busy = on
        self.update()

    def tick(self):
        self.phase += 0.35
        self.update()

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter, QColor
        import math
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = len(self.levels)
        w, h = self.width(), self.height()
        step = w / float(n)
        bw = max(2.0, step * 0.55)
        col = QColor(C["acc"] if not self.busy else C["mut"])
        p.setPen(Qt.NoPen)
        for i, lv in enumerate(self.levels):
            if self.busy:
                lv = 0.25 + 0.2 * math.sin(self.phase + i * 0.45)
            bh = max(3.0, lv * (h - 4))
            x = i * step + (step - bw) / 2
            col.setAlphaF(0.45 + 0.55 * (i / float(n)))       # lo más reciente (a la derecha) más intenso
            p.setBrush(col)
            p.drawRoundedRect(x, (h - bh) / 2, bw, bh, bw / 2, bw / 2)
        p.end()


class Toast(QFrame):
    """Aviso flotante dentro de la ventana (abajo a la derecha) con accion opcional. Si hay varios se apilan, el último abajo:
    antes salían uno encima de otro y el de debajo no se podía leer. Con el ratón encima no se va."""
    GAP = 8

    def __init__(self, parent, text, action=None, on_action=None, ms=7000, icon_name="est_info", color=None, above=None):
        super().__init__(parent)
        self.setObjectName("toast")
        self.text = text
        for t in self.alive(parent):
            if t is not self and t.text == text:                 # el mismo otra vez: se queda uno
                t.close_()
        self.above = above                    # función que da la altura (en la ventana) por encima de la cual debe quedar
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 10, 8, 10)
        h.setSpacing(10)
        h.addWidget(pix_label(icon_name, color or C["acc"], 16), 0, Qt.AlignTop)
        t = lbl(text)
        t.setMaximumWidth(330)
        h.addWidget(t, 1)
        if action:
            b = btn(action, "primary")
            b.clicked.connect(lambda: (on_action(), self.close_()))
            h.addWidget(b, 0, Qt.AlignVCenter)
        h.addWidget(tbtn("ui_cerrar", tr("Cerrar"), self.close_, size=11), 0, Qt.AlignTop)
        self.adjustSize()
        self.eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.eff)
        self.eff.setOpacity(0.0)
        self.setAccessibleName(text)
        QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self, text))     # los lectores de pantalla lo dicen
        parent.installEventFilter(self)
        self.show()
        self.stack(parent)
        self.raise_()
        self._anim(1.0)
        self._life = QTimer(self, interval=ms, singleShot=True, timeout=self._expire)
        self._life.start()

    @staticmethod
    def alive(parent):
        """Los avisos a la vista, del más antiguo al más reciente."""
        return [t for t in parent.findChildren(Toast, options=Qt.FindDirectChildrenOnly) if not getattr(t, "_closing", False)]

    @staticmethod
    def stack(parent):
        """Coloca los avisos a la vista: el último, justo encima del cuadro de mensaje; los demás, por encima de él."""
        ts = Toast.alive(parent)[::-1]
        y = parent.height() - 120
        try:                                   # el cuadro de mensaje crece al escribir: el aviso queda siempre por encima
            top = ts[0].above() if ts and ts[0].above else None
            if top is not None:
                y = min(y, int(top) - 12)
        except Exception:
            pass
        for i, t in enumerate(ts):
            y -= t.height()
            if i and y < 48:                   # no caben más: el más antiguo deja su sitio
                t.close_()
                continue
            t.move(max(12, parent.width() - t.width() - 22), max(48, y))
            y -= Toast.GAP

    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize and o is self.parentWidget():
            self.stack(o)
        return False

    def _expire(self):
        if self.underMouse():                  # se está leyendo, o a punto de pulsar su botón
            return self._life.start(1500)
        self.close_()

    def _anim(self, to, done=None):
        a = QPropertyAnimation(self.eff, b"opacity", self)
        a.setDuration(200 if animations_on() else 1)
        a.setStartValue(self.eff.opacity())
        a.setEndValue(to)
        if done:
            a.finished.connect(done)
        a.start(QPropertyAnimation.DeleteWhenStopped)

    def close_(self):
        try:
            if self.isVisible() and not getattr(self, "_closing", False):
                self._closing = True
                self._anim(0.0, self.deleteLater)
                self.stack(self.parentWidget())
        except RuntimeError:      # ya destruido
            pass


class ImageLabel(QLabel):
    """Imagen que se reduce al ancho disponible (sin ensanchar el panel); clic para verla a tamaño completo."""

    def __init__(self, path, max_w=600, max_h=380):
        super().__init__()
        self.path = path
        self.max_w, self.max_h = max_w, max_h
        self.src = QPixmap(path)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setMinimumWidth(40)
        self._scaled_w = -1
        self._rescale(max_w)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tr("Clic para verla en grande"))

    def _rescale(self, avail):
        if self.src.isNull():
            return
        w = max(40, min(self.max_w, avail))
        if w == self._scaled_w:
            return
        self._scaled_w = w
        pm = self.src.scaled(w, self.max_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.setPixmap(pm)
        self.setFixedHeight(pm.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._rescale(self.width())

    def sizeHint(self):
        pm = self.pixmap()
        return QSize(pm.width() if pm is not None and not pm.isNull() else 40, self.height())

    def mousePressEvent(self, e):
        if os.path.isfile(self.path):
            show_image(self, self.path)


def note(text, error=False):
    f = QFrame()
    f.setObjectName("errBox" if error else "noteBox")
    h = QHBoxLayout(f)
    h.setContentsMargins(12, 8, 12, 8)
    h.addWidget(pix_label("est_error" if error else "est_info", C["bad"] if error else C["mut"]), 0, Qt.AlignTop)
    h.addWidget(TextView(text, "plain", color=C["bad"] if error else C["mut"]), 1)
    return f


GROUP_ROLE = Qt.UserRole + 1
# nombre interno del grupo (se guarda en «folded» de los ajustes) -> texto que se muestra
GROUP_NAMES = {"Hoy": tr("Hoy"), "Ayer": tr("Ayer"), "Últimos 7 días": tr("Últimos 7 días"),
               "Últimos 30 días": tr("Últimos 30 días"), "Anteriores": tr("Anteriores")}


def fill_history(lst, sessions, current, query="", empty_text=tr("Aún no hay conversaciones"), folded=()):
    """Rellena una lista con conversaciones agrupadas por fecha (Hoy, Ayer, …). Los grupos en 'folded' salen plegados
    (clic en la cabecera del grupo para plegar o desplegar). Al buscar se muestran todos."""
    lst.blockSignals(True)
    lst.clear()
    today = datetime.date.today()
    groups = []
    for s in sessions:
        d = (today - datetime.date.fromtimestamp(s.updated)).days
        grp = "Hoy" if d <= 0 else "Ayer" if d == 1 else "Últimos 7 días" if d < 7 else "Últimos 30 días" if d < 30 else "Anteriores"
        if not groups or groups[-1][0] != grp:
            groups.append((grp, []))
        groups[-1][1].append(s)
    for grp, items in groups:
        shut = grp in folded and not query and not any(s.id == current for s in items)
        shown = GROUP_NAMES.get(grp, grp)
        h = QListWidgetItem(("▸  %s  ·  %d" % (shown, len(items))) if shut else ("▾  " + shown))
        h.setFlags(Qt.ItemIsEnabled)
        h.setData(GROUP_ROLE, grp)
        h.setToolTip(tr("Clic para desplegar") if shut else tr("Clic para plegar"))
        h.setForeground(QGuiApplication.palette().placeholderText())
        f = h.font()
        f.setPointSizeF(theme.fs(8.5))
        h.setFont(f)
        lst.addItem(h)
        if shut:
            continue
        for s in items:
            _history_item(lst, s, current)
    if not sessions:
        e = QListWidgetItem(tr("Sin resultados") if query else empty_text)
        e.setFlags(Qt.NoItemFlags)
        e.setForeground(QGuiApplication.palette().placeholderText())
        lst.addItem(e)
    lst.blockSignals(False)


def _history_item(lst, s, current):
    it = QListWidgetItem(s.title)
    if s.run is not None:
        it.setIcon(icon("est_cargando", C["warn"], 14))
    it.setData(Qt.UserRole, s.id)
    it.setToolTip(s.title)
    lst.addItem(it)
    if s.id == current:
        it.setSelected(True)
        lst.setCurrentItem(it)


# ---------------------------------------------------------------- descripcion legible de cada accion
def _n(n, one, many):
    """'1 cambio' / '3 cambios'."""
    return "%d %s" % (n, one if n == 1 else many)


def _b(p):
    p = str(p or "").rstrip("\\/")
    if p in ("", ".", "./", ".\\"):          # la propia carpeta de trabajo: quien llama pone «la carpeta de trabajo»
        return ""
    return os.path.basename(p) or p


def _q(s, n=56):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"


def _files(a):
    """'main.py' / 'main.py y 3 más': el agente puede leer varios archivos de una vez (paths)."""
    ps = a.get("paths") or a.get("path") or []
    ps = [ps] if isinstance(ps, str) else [p for p in ps if p]
    if a.get("path") and isinstance(a["path"], str) and a["path"] not in ps:
        ps = [a["path"]] + ps
    return "" if not ps else _b(ps[0]) if len(ps) == 1 else tr("%s y %d más") % (_b(ps[0]), len(ps) - 1)


STEP = {  # herramienta: (infinitivo, pasado, objeto)
    "read_file": (tr("leer"), tr("Leyó"), _files),
    "write_file": (tr("escribir"), tr("Escribió"), lambda a: _b(a.get("path"))),
    "create_document": (tr("crear el documento"), tr("Creó el documento"), lambda a: _b(a.get("path"))),
    "review_files": (tr("revisar los documentos"), tr("Revisó los documentos"), lambda a: _files({"paths": a.get("files")})),
    "query_tables": (tr("hacer cuentas con las tablas"), tr("Hizo cuentas con las tablas"), lambda a: _files({"paths": a.get("files")})),
    "run_python": (tr("analizar con Python"), tr("Analizó con Python"), lambda a: ""),
    "show_canvas": (tr("mostrar en el lienzo"), tr("Mostró en el lienzo"), lambda a: tr("«%s»") % _q(a.get("title"), 50)),
    "edit_canvas": (tr("cambiar el lienzo"), tr("Cambió el lienzo"), lambda a: tr("«%s»") % _q(a.get("title") or tr("lo último"), 50)),
    "read_canvas": (tr("leer el lienzo"), tr("Leyó el lienzo"), lambda a: tr("«%s»") % _q(a.get("title") or tr("lo último"), 50)),
    "search_knowledge": (tr("buscar en tu conocimiento"), tr("Buscó en tu conocimiento"), lambda a: tr("«%s»") % _q(a.get("query"), 50)),
    "edit_file": (tr("editar"), tr("Editó"), lambda a: _b(a.get("path"))),
    "list_dir": (tr("listar"), tr("Listó"), lambda a: _b(a.get("path")) or tr("la carpeta de trabajo")),
    "search_files": (tr("buscar"), tr("Buscó"), lambda a: tr("«%s»") % _q(a.get("pattern") or a.get("glob") or "*", 40)),
    "run_command": (tr("ejecutar"), tr("Ejecutó"), lambda a: _q(a.get("command", "").splitlines()[0] if a.get("command") else "")),
    "open_target": (tr("abrir"), tr("Abrió"), lambda a: _b(a.get("target"))),
    "wait": (tr("esperar"), tr("Esperó"), lambda a: "%s s" % a.get("seconds")),
    "web_fetch": (tr("leer"), tr("Leyó"), lambda a: _q(str(a.get("url", "")).split("//")[-1], 48)),
    "web_search": (tr("buscar en la web"), tr("Buscó en la web"), lambda a: tr("«%s»") % _q(a.get("query"), 44)),
    "download_file": (tr("descargar"), tr("Descargó"), lambda a: _b(str(a.get("url", "")).split("?")[0])),
    "screenshot": (tr("capturar la pantalla"), tr("Capturó la pantalla"), lambda a: ""),
    "click": (tr("hacer clic"), tr("Hizo clic"), lambda a: tr("en (%s, %s)") % (a.get("x"), a.get("y"))),
    "move_mouse": (tr("mover el ratón"), tr("Movió el ratón"), lambda a: tr("a (%s, %s)") % (a.get("x"), a.get("y"))),
    "scroll": (tr("desplazar"), tr("Desplazó"), lambda a: str(a.get("amount"))),
    "type_text": (tr("escribir"), tr("Escribió"), lambda a: tr("«%s»") % _q(a.get("text"), 40)),
    "press_keys": (tr("pulsar"), tr("Pulsó"), lambda a: str(a.get("keys", ""))),
    "list_windows": (tr("listar las ventanas"), tr("Listó las ventanas"), lambda a: ""),
    "focus_window": (tr("activar la ventana"), tr("Activó la ventana"), lambda a: tr("«%s»") % _q(a.get("title"), 40)),
    "multi_edit": (tr("editar"), tr("Editó"), lambda a: "%s (%s)" % (_b(a.get("path")), _n(len(a.get("edits") or []), tr("cambio"), tr("cambios")))),
    "move_path": (tr("mover"), tr("Movió"), lambda a: "%s → %s" % (_b(a.get("source")), _b(a.get("dest")))),
    "delete_path": (tr("enviar a la papelera"), tr("Envió a la papelera"), lambda a: _b(a.get("path"))),
    "command_output": (tr("revisar la salida de"), tr("Revisó la salida de"), lambda a: str(a.get("id"))),
    "stop_command": (tr("detener"), tr("Detuvo"), lambda a: str(a.get("id"))),
    "read_document": (tr("leer el documento"), tr("Leyó el documento"), lambda a: _b(a.get("path"))),
    "view_image": (tr("ver la imagen"), tr("Vio la imagen"), lambda a: _b(a.get("path"))),
    "remember": (tr("recordar"), tr("Recordó"), lambda a: tr("«%s»") % _q(a.get("fact"), 50)),
    "forget": (tr("olvidar"), tr("Olvidó"), lambda a: tr("«%s»") % _q(a.get("text"), 50)),
    "schedule_task": (tr("programar la tarea"), tr("Programó la tarea"), lambda a: tr("«%s»") % _q(a.get("name"), 50)),
    "list_tasks": (tr("ver las tareas programadas"), tr("Consultó las tareas programadas"), lambda a: ""),
    "jayth_guide": (tr("consultar la guía de Jayth"), tr("Consultó la guía de Jayth"), lambda a: (tr("«%s»") % _q(a.get("topic"), 50)) if a.get("topic") else ""),
    "cancel_task": (tr("quitar la tarea"), tr("Quitó la tarea"), lambda a: tr("«%s»") % _q(a.get("task"), 50)),
    "use_skill": (tr("usar la habilidad"), tr("Usó la habilidad"), lambda a: tr("«%s»") % _q(a.get("name"), 50)),
    "ui_elements": (tr("leer la interfaz de"), tr("Leyó la interfaz de"), lambda a: tr("«%s»") % _q(a.get("window"), 40)),
    "click_element": (tr("pulsar"), tr("Pulsó"), lambda a: (tr("«%s»") % _q(a.get("name"), 40)) if a.get("name") else tr("el elemento %s") % a.get("index")),
    "drag": (tr("arrastrar"), tr("Arrastró"), lambda a: tr("de (%s, %s) a (%s, %s)") % (a.get("x1"), a.get("y1"), a.get("x2"), a.get("y2"))),
    "browser_open": (tr("abrir"), tr("Abrió"), lambda a: _q(str(a.get("url", "")).split("//")[-1], 48)),
    "browser_read": (tr("leer la página"), tr("Leyó la página"), lambda a: ""),
    "browser_click": (tr("pulsar"), tr("Pulsó"), lambda a: (tr("«%s»") % _q(a.get("text"), 40)) if a.get("text") else tr("el elemento %s") % a.get("index")),
    "browser_type": (tr("escribir"), tr("Escribió"), lambda a: tr("«%s»") % _q(a.get("text"), 40)),
    "browser_screenshot": (tr("capturar la página"), tr("Capturó la página"), lambda a: ""),
    "generate_image": (tr("crear la imagen"), tr("Creó la imagen"), lambda a: tr("«%s»") % _q(a.get("prompt"), 50)),
    "connect_service": (tr("proponer conectar"), tr("Propuso conectar"), lambda a: _svc_name(a.get("service"))),
    "replace_in_files": (tr("reemplazar en varios archivos"), tr("Reemplazó en varios archivos"),
                         lambda a: tr("«%s» → «%s»") % (_q(a.get("pattern"), 24), _q(a.get("replacement"), 24))),
    "delegate": (tr("encargar a un ayudante"), tr("Encargó a un ayudante"), lambda a: tr("«%s»") % _q(a.get("title") or a.get("task"), 50)),
    "undo_changes": (tr("deshacer sus cambios"), tr("Deshizo sus cambios"), lambda a: ""),
    "generate_speech": (tr("crear el audio"), tr("Creó el audio"), lambda a: tr("«%s»") % _q(a.get("text"), 50) if a.get("text") else ""),
    "generate_music": (tr("crear la música"), tr("Creó la música"), lambda a: tr("«%s»") % _q(a.get("style"), 50) if a.get("style") else ""),
    "create_video": (tr("crear el vídeo"), tr("Creó el vídeo"), lambda a: _b(a.get("path"))),
    "create_voice": (tr("crear la voz"), tr("Creó la voz"), lambda a: tr("«%s»") % _q(a.get("name"), 40) if a.get("name") else ""),
    "transcribe_audio": (tr("transcribir"), tr("Transcribió"), lambda a: _b(a.get("file"))),
    "list_voices": (tr("ver las voces"), tr("Consultó las voces"), lambda a: ""),
    "list_memory": (tr("repasar lo que recuerda"), tr("Repasó lo que recuerda"), lambda a: ""),
    "list_commands": (tr("ver los procesos en marcha"), tr("Consultó los procesos en marcha"), lambda a: ""),
    "ask_user": (tr("preguntarte"), tr("Te preguntó"), lambda a: tr("«%s»") % _q(a.get("question"), 50) if a.get("question") else ""),
    "update_plan": (tr("actualizar el plan"), tr("Actualizó el plan"), lambda a: ""),
}


def _svc_name(cid):
    from . import conectores as CN
    c = CN.find(str(cid or "").lower())
    return c["name"] if c else str(cid or "")
BROWSER_NAV = {"back": (tr("volver atrás"), tr("Volvió atrás"), tr("Volviendo atrás…")), "forward": (tr("ir adelante"), tr("Fue adelante"), tr("Yendo adelante…")),
               "reload": (tr("recargar la página"), tr("Recargó la página"), tr("Recargando la página…")),
               "down": (tr("bajar por la página"), tr("Bajó por la página"), tr("Bajando por la página…")),
               "up": (tr("subir por la página"), tr("Subió por la página"), tr("Subiendo por la página…")),
               "top": (tr("ir al principio de la página"), tr("Fue al principio de la página"), tr("Yendo al principio…")),
               "bottom": (tr("ir al final de la página"), tr("Fue al final de la página"), tr("Yendo al final…"))}
WINDOW_ACT = {"maximize": (tr("maximizar la ventana"), tr("Maximizó la ventana"), tr("Maximizando la ventana")),
              "minimize": (tr("minimizar la ventana"), tr("Minimizó la ventana"), tr("Minimizando la ventana")),
              "restore": (tr("restaurar la ventana"), tr("Restauró la ventana"), tr("Restaurando la ventana")),
              "close": (tr("cerrar la ventana"), tr("Cerró la ventana"), tr("Cerrando la ventana")),
              "move": (tr("mover la ventana"), tr("Movió la ventana"), tr("Moviendo la ventana")),
              "resize": (tr("cambiar el tamaño de la ventana"), tr("Cambió el tamaño de la ventana"), tr("Cambiando el tamaño de la ventana"))}


# mientras se ejecuta: «Escribiendo calculadora.py…», «Ejecutando python app.py…»
GERUND = {
    "read_file": tr("Leyendo"), "write_file": tr("Escribiendo"), "create_document": tr("Creando el documento"), "review_files": tr("Revisando los documentos"), "query_tables": tr("Haciendo cuentas con las tablas"), "run_python": tr("Analizando con Python"),
    "show_canvas": tr("Preparando el lienzo"), "edit_canvas": tr("Cambiando el lienzo"), "read_canvas": tr("Leyendo el lienzo"), "edit_file": tr("Editando"), "list_dir": tr("Explorando"), "search_files": tr("Buscando"),
    "run_command": tr("Ejecutando"), "open_target": tr("Abriendo"), "wait": tr("Esperando"), "web_fetch": tr("Leyendo"), "web_search": tr("Buscando en la web"),
    "download_file": tr("Descargando"), "screenshot": tr("Capturando la pantalla"), "click": tr("Haciendo clic"), "move_mouse": tr("Moviendo el ratón"),
    "scroll": tr("Desplazando"), "type_text": tr("Escribiendo"), "press_keys": tr("Pulsando"), "list_windows": tr("Revisando las ventanas"),
    "focus_window": tr("Activando la ventana"), "multi_edit": tr("Editando"), "move_path": tr("Moviendo"), "delete_path": tr("Enviando a la papelera"),
    "command_output": tr("Revisando la salida de"), "stop_command": tr("Deteniendo"), "read_document": tr("Leyendo el documento"),
    "view_image": tr("Mirando la imagen"), "jayth_guide": tr("Consultando la guía de Jayth"), "remember": tr("Guardando en la memoria"), "forget": tr("Olvidando"), "schedule_task": tr("Programando la tarea"),
    "list_tasks": tr("Consultando las tareas programadas"), "cancel_task": tr("Quitando la tarea"), "use_skill": tr("Usando la habilidad"),
    "ui_elements": tr("Leyendo la interfaz de"), "click_element": tr("Pulsando"), "drag": tr("Arrastrando"),
    "browser_open": tr("Abriendo"), "browser_read": tr("Leyendo la página"), "browser_click": tr("Pulsando"), "browser_type": tr("Escribiendo"),
    "browser_screenshot": tr("Capturando la página"), "generate_image": tr("Creando la imagen"), "connect_service": tr("Proponiendo conectar"),
    "search_knowledge": tr("Buscando en tu conocimiento"), "replace_in_files": tr("Reemplazando en varios archivos"),
    "delegate": tr("Un ayudante trabaja en"), "undo_changes": tr("Deshaciendo sus cambios"),
    "generate_speech": tr("Creando el audio"), "generate_music": tr("Creando la música"), "create_video": tr("Creando el vídeo"),
    "create_voice": tr("Creando la voz"), "transcribe_audio": tr("Transcribiendo"), "list_voices": tr("Consultando las voces"),
    "list_memory": tr("Repasando lo que recuerda"), "list_commands": tr("Consultando los procesos en marcha"),
    "ask_user": tr("Preguntándote"), "update_plan": tr("Actualizando el plan"),
}


def _lead(phase, inf, past, ger):
    """La acción según la fase: pendiente («Quiere leer»), denegada, en curso («Leyendo») o hecha («Leyó»)."""
    if phase == "pending":
        return tr("Quiere %s") % inf
    if phase == "denied":
        return tr("No se permitió %s") % inf
    if phase == "err":                          # falló: nunca en pasado, que diría que se hizo
        return tr("No se pudo %s") % inf
    return ger if phase == "run" else past


def describe_parts(name, args, phase):
    """(verbo, objeto): «Escribió» + «calculadora.py». El objeto se resalta en la interfaz.
    phase: pending, denied, run, done o err."""
    args = args or {}
    if name.startswith("mcp__"):           # herramienta de un conector MCP: «Usó servidor › herramienta»
        parts = name.split("__")
        srv, tool = (parts[1].replace("_", " "), parts[2].replace("_", " ")) if len(parts) > 2 else (name, "")
        return _lead(phase, tr("usar"), tr("Usó"), tr("Usando")), "%s › %s%s" % (srv, tool, "…" if phase == "run" else "")
    if name == "browser_nav" and str(args.get("action", "")).lower() == "key":
        return _lead(phase, tr("pulsar"), tr("Pulsó"), tr("Pulsando")), str(args.get("key") or "") + ("…" if phase == "run" else "")
    if name == "browser_nav":
        inf, past, ger = BROWSER_NAV.get(str(args.get("action", "")).lower(), (tr("navegar"), tr("Navegó"), tr("Navegando…")))
        return _lead(phase, inf, past, ger), ""
    if name == "window_action":
        inf, past, ger = WINDOW_ACT.get(str(args.get("action", "")).lower(),
                                        (tr("manejar la ventana"), tr("Manejó la ventana"), tr("Manejando la ventana")))
        return _lead(phase, inf, past, ger), tr("«%s»%s") % (_q(args.get("window"), 40), "…" if phase == "run" else "")
    if name == "clipboard":
        w = str(args.get("action", "")).lower() in ("write", "set", "copy")
        inf, past, ger = (tr("copiar al portapapeles"), tr("Copió al portapapeles"), tr("Copiando al portapapeles")) if w else                          (tr("leer el portapapeles"), tr("Leyó el portapapeles"), tr("Leyendo el portapapeles") + "…")
        return _lead(phase, inf, past, ger), (tr("«%s»") % _q(args.get("text"), 40)) if w else ""
    if name == "screenshot" and args.get("zoom"):
        return _lead(phase, tr("ampliar una zona de la pantalla"), tr("Amplió una zona de la pantalla"),
                     tr("Ampliando una zona de la pantalla…")), ""
    if name == "screenshot" and args.get("window"):            # captura de una sola ventana
        return _lead(phase, tr("capturar la ventana"), tr("Capturó la ventana"), tr("Capturando la ventana")),             tr("«%s»%s") % (_q(args["window"], 40), "…" if phase == "run" else "")
    if name == "run_command" and args.get("background") and phase in ("run", "done"):
        return (tr("Iniciando en segundo plano") if phase == "run" else tr("Inició en segundo plano")), _q(args.get("command", "")) + ("…" if phase == "run" else "")
    inf, past, obj = STEP.get(name, (name, name, lambda a: ""))
    try:
        o = obj(args)
    except Exception:
        o = ""
    if phase == "run":
        lead = GERUND.get(name, inf[:1].upper() + inf[1:])
        return (lead, o + "…") if o else (lead + "…", "")
    return _lead(phase, inf, past, ""), o


def join_step(lead, obj):
    """Une la acción y su objeto como lo escribe cada idioma («Leyó main.py»; en alemán «Gelesen: main.py»).
    Devuelve el texto y dónde empieza el objeto (para resaltarlo), o -1 si no hay objeto."""
    if not obj:
        return lead.strip(), -1
    fmt = tr("%s %s")
    return fmt % (lead, obj), len(fmt % (lead, ""))


def describe(name, args, phase):
    return join_step(*describe_parts(name, args, phase))[0]


def about_to(name):
    """«Va a escribir»: el modelo ya eligió la herramienta y está escribiendo sus datos (un archivo largo puede tardar)."""
    if name.startswith("mcp__"):
        parts = name.split("__")
        inf = tr("usar %s") % (parts[1].replace("_", " ") if len(parts) > 1 else name)
    else:
        inf = {"browser_nav": tr("navegar"), "window_action": tr("manejar la ventana"), "clipboard": tr("usar el portapapeles"),
               "use_tools": tr("cargar más herramientas"), "run_tool": tr("cargar más herramientas")}.get(name) or STEP.get(name, (name,))[0]
    return tr("Va a %s") % inf


def diff_badge(name, a):
    if name == "write_file":
        return "+%d" % (str(a.get("content", "")).count("\n") + 1), ""
    if name == "edit_file":
        return "+%d" % (str(a.get("new", "")).count("\n") + 1), "−%d" % (str(a.get("old", "")).count("\n") + 1)
    if name == "multi_edit":
        e = [x for x in (a.get("edits") or []) if isinstance(x, dict)]
        return "+%d" % sum(str(x.get("new", "")).count("\n") + 1 for x in e), "−%d" % sum(str(x.get("old", "")).count("\n") + 1 for x in e)
    return "", ""


# ---------------------------------------------------------------- pasos del agente
# nombres de los datos de cada acción como los lee una persona (si no, salía «path:», «query:»… en cualquier idioma)
ARG_LABEL = {"path": tr("ruta"), "url": tr("dirección"), "query": tr("búsqueda"), "command": tr("comando"), "cwd": tr("carpeta"),
             "content": tr("contenido"), "target": tr("destino"), "dest": tr("destino"), "source": tr("origen"),
             "window": tr("ventana"), "title": tr("título"), "text": tr("texto"), "keys": tr("teclas"), "index": tr("número"),
             "name": tr("nombre"), "filter": tr("filtro"), "code": tr("código"), "question": tr("pregunta"),
             "options": tr("opciones"), "pattern": tr("patrón"), "timeout": tr("tiempo máximo"), "action": tr("acción"),
             "prompt": tr("descripción"), "button": tr("botón"), "max_results": tr("resultados"), "args": tr("argumentos"),
             "items": tr("tareas"), "fact": tr("dato"), "topic": tr("tema"), "reason": tr("motivo"), "service": tr("servicio"),
             "task": tr("tarea"), "language": tr("idioma"), "seconds": tr("segundos")}


class StepRow(QWidget):
    """Una accion del agente en una linea, sin caja: icono de lo que hace (con un arco que gira mientras se ejecuta),
    «Escribiendo calculadora.py…» con un brillo que lo recorre y, al terminar, «Escribió calculadora.py». Se despliega
    para ver detalles y muestra la aprobacion en linea."""

    def __init__(self, ev, on_decide):
        super().__init__()
        self.ev = ev
        self.id = ev["id"]
        self.pending = ev["approval"] == "pending"
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        head = Clickable()
        head.setObjectName("stepHead")
        head.setAttribute(Qt.WA_StyledBackground, True)
        head.setAttribute(Qt.WA_Hover, True)
        head.setCursor(Qt.PointingHandCursor)
        self.head = head
        h = QHBoxLayout(head)
        h.setContentsMargins(0, 1, 6, 1)
        h.setSpacing(6)
        self.st_icon = CV.ActivityIcon(CV.tool_icon(ev["name"]), C["mut"], 14)
        h.addWidget(self.st_icon)
        self.title = CV.Shimmer()             # una linea; si no cabe termina en «…» (completa en el tooltip)
        h.addWidget(self.title, 1)
        add, rem = diff_badge(ev["name"], ev.get("args") or {})
        for txt, col in ((add, C["ok"]), (rem, C["bad"])):
            if txt:
                l = QLabel(txt)
                l.setStyleSheet(theme.css("color:%s; font-size:9pt" % col))
                h.addWidget(l)
        if ev.get("danger"):
            h.addWidget(pix_label("est_aviso", C["warn"], 14))
        # etiqueta discreta en español (categoria), no el nombre interno de la herramienta
        tn = QLabel("MCP" if ev["name"].startswith("mcp__") else T.CATEGORIES.get(ev.get("category"), "") or T.TOOL_LABELS.get(ev["name"], ""))
        tn.setObjectName("faint")
        tn.setToolTip(T.TOOL_LABELS.get(ev["name"], ev["name"]))
        h.addWidget(tn)
        self.box = None
        self.phase = "run"
        self.b_undo = tbtn("acc_refrescar", tr("Deshacer este cambio (restaura los archivos)"), size=13)
        self.b_undo.hide()
        h.addWidget(self.b_undo)
        self.chev = QLabel()
        h.addWidget(self.chev)
        head.clicked.connect(self.toggle)
        v.addWidget(head)
        self.details = QWidget()
        self.dl = QVBoxLayout(self.details)
        self.dl.setContentsMargins(30, 2, 6, 8)
        self.dl.setSpacing(6)
        # el detalle (los datos de la acción y su resultado) se monta la primera vez que se despliega: casi nunca se
        # mira, y en una conversación larga eran cientos de cajas de texto ocultas que costaban segundos al abrirla
        self._filled = False
        self._later = []
        self.details.hide()
        v.addWidget(self.details)
        self.approval = None
        if self.pending:
            self.approval = QFrame()
            self.approval.setObjectName("approval")
            av = QVBoxLayout(self.approval)
            av.setContentsMargins(12, 10, 12, 10)
            if ev.get("danger"):
                p_ = ev.get("perm") or {}
                av.addWidget(TextView(tr("Acción delicada: revisa bien el detalle antes de permitirla. Se pregunta también en el "
                                         "modo automático, salvo que digas que se permita siempre.") if (p_.get("session") or p_.get("always"))
                                      else tr("Acción delicada: revisa bien el detalle antes de permitirla. Esta se confirma siempre, también "
                                              "en el modo automático."), "plain", color=C["warn"], size="9pt"))
            if ev.get("account"):
                av.addWidget(TextView(tr("Actúa en tu cuenta de %s: puede publicar, enviar o gastar créditos.") % ev["account"], "plain",
                                      color=C["warn"], size="9pt"))
            bw = QWidget()
            row = FlowLayout(bw)
            perm = ev.get("perm") or {}
            cat = T.CATEGORIES.get(ev["category"], ev["category"])
            opts = [(tr("Permitir"), "primary", "allow")]
            if perm:            # hasta dónde se puede recordar depende del tipo (lo más grave se confirma cada vez)
                if perm.get("session"):
                    opts.append((tr("Siempre en esta conversación"), None, "allow_session"))
                if perm.get("always"):
                    opts.append((tr("Permitir siempre"), None, "allow_always"))
            elif not ev.get("danger") and not ev.get("account"):    # conversación guardada con una versión anterior
                opts.append((tr("Siempre «%s» aquí") % cat.lower(), None, "allow_category"))
            opts.append((tr("Denegar"), "danger", "deny"))
            if perm.get("label") and (perm.get("session") or perm.get("always")):
                av.addWidget(TextView(tr("Tipo de acción: %s. «Permitir siempre» no vuelve a preguntar por este tipo (se puede "
                                         "olvidar en Ajustes › Agente y permisos).") % perm["label"] if perm.get("always") else
                                      tr("Tipo de acción: %s.") % perm["label"], "plain", color=C["mut"], size="9pt"))
            if perm.get("timeout"):
                av.addWidget(TextView(tr("Si no respondes en %d minutos, no se hace y %s sigue con el resto de la tarea.")
                                      % (perm["timeout"], APP_NAME), "plain", color=C["mut"], size="9pt"))
            for text, kind, dec in opts:
                b = btn(text, kind)
                b.clicked.connect(lambda _=False, d=dec: self._decide(d, on_decide))
                row.addWidget(b)
            av.addWidget(bw)
            # «no, y haz esto otro»: se deniega y el agente recibe tu indicación (como en los agentes de escritorio actuales)
            self.instead = QLineEdit()
            self.instead.setPlaceholderText(tr("O dile qué hacer en su lugar y pulsa Intro…"))
            self.instead.setAccessibleName(tr("Qué hacer en su lugar"))
            self.instead.returnPressed.connect(lambda: self.instead.text().strip() and
                                               self._decide("deny:" + self.instead.text().strip(), on_decide))
            av.addWidget(self.instead)
            wrap = QWidget()
            wl = QVBoxLayout(wrap)
            wl.setContentsMargins(30, 2, 6, 8)
            wl.addWidget(self.approval)
            v.addWidget(wrap)
            self.approval_wrap = wrap
            self.open_details()
            self._set("pending")
        elif ev["approval"] == "blocked":
            self._set("blocked")
        else:
            self._set("run")

    def fill(self):
        """Monta el detalle si aún no lo está: primero los datos de la acción y luego lo que haya llegado después."""
        if self._filled:
            return
        self._filled = True
        self._args(self.ev["name"], self.ev.get("args") or {})
        later, self._later = self._later, []
        for make in later:
            self.dl.addWidget(make())

    def add_detail(self, make):
        """Añade una pieza al detalle: ya, si está montado; si no, cuando se despliegue."""
        if self._filled:
            self.dl.addWidget(make())
        else:
            self._later.append(make)

    def open_details(self):
        self.fill()
        self.details.show()

    def _args(self, name, a):
        kv = lambda k, val: TextView("<span style='color:%s'>%s:</span> %s" % (C["faint"], k, str(val).replace("&", "&amp;").replace("<", "&lt;")), "html")
        if name == "run_command":
            self.dl.addWidget(mono(a.get("command", "")))
            if a.get("cwd"):
                self.dl.addWidget(kv(tr("carpeta"), a["cwd"]))
        elif name == "write_file":
            self.dl.addWidget(kv(tr("archivo"), a.get("path", "")))
            self.dl.addWidget(mono(str(a.get("content", ""))[:20000], "add", 300))
        elif name == "edit_file":
            self.dl.addWidget(kv(tr("archivo"), a.get("path", "")))
            self.dl.addWidget(mono(str(a.get("old", "")), "del", 160))
            self.dl.addWidget(mono(str(a.get("new", "")), "add", 160))
        else:
            for k, val in a.items():
                if k == "_raw":
                    self.dl.addWidget(mono(str(val)))
                elif isinstance(val, str) and ("\n" in val or len(val) > 160):
                    # codigo o texto largo (p. ej. el Python que se envia a Blender): en bloque monoespaciado plegable
                    self.dl.addWidget(kv(ARG_LABEL.get(k, k), ""))
                    self.dl.addWidget(mono(val[:20000], None, 220))
                else:
                    self.dl.addWidget(kv(ARG_LABEL.get(k, k), val if isinstance(val, str) else json.dumps(val, ensure_ascii=False)))

    def _set(self, phase):
        self.phase = phase
        tool = CV.tool_icon(self.ev["name"])
        # pendiente de tu permiso: en ámbar, como lo que espera algo de ti (en verde parecía hecho)
        ico, col = {"pending": ("est_aviso", C["warn"]), "run": (tool, C["acc"]), "ok": (tool, C["mut"]),
                    "err": ("est_error", C["bad"]), "denied": ("est_bloqueado", C["bad"]), "blocked": ("est_bloqueado", C["faint"])}[phase]
        self.st_icon.set_icon(ico, col)
        live = phase == "run" and self.ev.get("ts", 0) > time.time() - 30
        self.st_icon.set_active(live)             # el arco gira mientras se ejecuta
        lead, obj = describe_parts(self.ev["name"], self.ev.get("args"),
                                   {"pending": "pending", "run": "run", "denied": "denied", "err": "err"}.get(phase, "done"))
        if phase == "blocked":
            obj = (tr("%s (bloqueado: solo lectura)") % obj).strip()
        text, at = join_step(lead, obj)
        self.title.setText(text, at)
        self.title.set_active(live)
        self.title.set_color(C["bad"] if phase == "err" else C["mut"], C["tx"])
        self.head.setToolTip(text)
        self._chev()

    def _chev(self):
        # (isHidden y no isVisible: dentro de un resumen plegado nada «es visible», pero el detalle sí puede estar abierto)
        self.chev.setPixmap(pix("ui_chevron_derecha" if self.details.isHidden() else "ui_chevron_abajo", C["faint"], 10))

    def toggle(self):
        opening = self.details.isHidden()
        if opening:
            self.fill()
        self.details.setVisible(opening)
        self._chev()

    def _decide(self, d, cb):
        for b in self.approval.findChildren(QPushButton):
            b.setEnabled(False)
        self.instead.setEnabled(False)
        cb(self.id, d)

    def resolved(self, decision):
        self.pending = False
        if self.approval:
            self.approval_wrap.hide()
        self.details.hide()
        self._set("run" if decision in ("allow", "allow_category", "allow_session", "allow_always") else "denied")
        said = decision[5:].strip() if (decision or "").startswith("deny:") else ""
        note = (tr("Le pediste: «%s»") % said if said else
                tr("Sin respuesta a tiempo: no se hizo y el agente siguió con lo demás.") if decision == "timeout" else "")
        if note and getattr(self, "said", None) is None:     # lo que le dijiste que hiciera en su lugar (o que nadie respondió)
            self.said = TextView(note, "plain", color=C["mut"], size="9pt")
            w = QWidget()
            sl = QVBoxLayout(w)
            sl.setContentsMargins(30, 0, 6, 4)
            sl.addWidget(self.said)
            self.layout().insertWidget(1, w)

    def live(self, info):
        """Avance de una acción larga (crear una imagen): un lienzo animado con la fase, el paso y los tiempos, que
        avanzan cada segundo. No se enseñan las capas a medio hacer: la imagen aparece entera al terminar."""
        if info is getattr(self, "_last_info", None):   # sin novedades desde la última vez (llega cada medio segundo)
            return
        self._last_info = info
        if getattr(self, "live_w", None) is None:
            w = QWidget()
            lv = QVBoxLayout(w)
            lv.setContentsMargins(30, 2, 6, 8)
            lv.setSpacing(6)
            # leer cien documentos, transcribir, descargar…: «37 / 100 · contrato.pdf · quedan unos 2 h» y una barra; el lienzo, solo al dibujar
            self.live_canvas = GenCanvas() if "phase" in info or not info.get("text") else LiveLine()
            lv.addWidget(self.live_canvas, 0, Qt.AlignLeft if isinstance(self.live_canvas, GenCanvas) else Qt.Alignment())
            self.layout().insertWidget(1, w)
            self.live_w = w
            fade_in(w, 300)
        self.live_canvas.set_info(info)

    def result(self, ok, text, image):
        if getattr(self, "live_w", None) is not None:
            self.live_w.hide()
            self.live_w.deleteLater()
            self.live_w = None
        if self.ev["name"] == "generate_image":
            image = None                              # la imagen creada se muestra en grande en su tarjeta
        self._set("ok" if ok else ("denied" if self.phase == "denied" else "err"))    # denegada: sigue «No se permitió…»
        if ok and text and self.ev["name"] in ("browser_click", "click_element"):     # «Pulsó el elemento 7» -> «Pulsó «Iniciar sesión»»
            m = re.search(r"«([^»\n]{1,60})»", text.split("\n", 1)[0])
            if m:
                t, at = join_step(tr("Pulsó"), tr("«%s»") % m.group(1))
                self.title.setText(t, at)
                self.head.setToolTip(t)
        denied = self.phase == "denied"           # «No se permitió…» ya lo dice; el texto para el modelo sobra
        if text and not denied:
            self.add_detail(lambda: mono(text, max_h=300))
        if image and self.ev["name"] not in ("show_canvas", "edit_canvas"):     # (la captura del lienzo es para el modelo: el usuario ya tiene el lienzo)
            # la imagen queda a la vista bajo las acciones (también con el resumen plegado)
            p = os.path.join(paths.IMG_DIR, image)
            if self.box is not None:
                self.box.add_preview(p, self)
            else:
                self.add_detail(lambda: ImageLabel(p))
                self.open_details()
        if not ok and not denied:
            self.open_details()
        if ok and self.ev["name"] in ("create_document", "review_files", "query_tables") and self.box is not None:
            m = re.search(r"documento \w+ (.+?\.(?:docx|xlsx|pptx|pdf|csv)) \(", text or "", re.I)
            if m:
                self.doc_card = self.box.add_doc(m.group(1))
        if ok and self.ev["name"] == "write_file" and self.box is not None and self._in_chat():
            m = re.search(r"Escrito (.+?) \(\d+ bytes\)", text or "")
            if m and os.path.splitext(m.group(1))[1].lower() in TEXT_DOCS:
                self.doc_card = self.box.add_doc(m.group(1))
        self._chev()

    def _in_chat(self):
        """¿Esta acción está en la conversación del modo chat? (en el panel del agente de Code, un Markdown o un HTML es
        un archivo más del proyecto y una tarjeta por cada uno estorbaría)"""
        from .desktop import ChatPanel
        w = self.parent()
        while w is not None and not isinstance(w, ChatPanel):
            w = w.parent()
        return w is not None and not w.compact

    def needs_setup(self):
        """La acción no pudo hacerse porque falta instalar algo (el generador de imágenes): aviso, no error."""
        self.details.hide()
        self.st_icon.set_icon("est_aviso", C["warn"])
        self.st_icon.set_active(False)
        t = tr("Para crear la imagen falta instalar el generador de imágenes")
        self.title.setText(t, -1)
        self.title.set_active(False)
        self.title.set_color(C["mut"], C["tx"])
        self.head.setToolTip(t)
        self._chev()

    def undone(self):
        self.b_undo.hide()
        self.is_undone = True
        card = getattr(self, "doc_card", None)
        if card is not None and not os.path.isfile(card.path):      # el documento ya no existe: fuera su tarjeta
            card.hide()
            if self.box is not None:
                self.box.extras.setVisible(any(not self.box.ev_.itemAt(i).widget().isHidden() for i in range(self.box.ev_.count())))
        self.title.setText(tr("%s  · deshecho") % self.title.text())
        self.title.set_color(C["faint"], C["faint"])
        self.title.set_strike(True)


# Resumen de varias acciones seguidas en una frase («Editó 2 archivos, buscó en los archivos y ejecutó un comando»)
GROUP = {
    "read_file": (tr("leyó un archivo"), tr("leyó %d archivos")), "write_file": (tr("creó un archivo"), tr("creó %d archivos")),
    "edit_file": (tr("editó un archivo"), tr("editó %d archivos")), "list_dir": (tr("exploró una carpeta"), tr("exploró %d carpetas")),
    "search_files": (tr("buscó en los archivos"), tr("hizo %d búsquedas")), "run_command": (tr("ejecutó un comando"), tr("ejecutó %d comandos")),
    "command_output": (tr("revisó un proceso"), tr("revisó %d procesos")), "stop_command": (tr("detuvo un proceso"), tr("detuvo %d procesos")),
    "web_search": (tr("buscó en internet"), tr("hizo %d búsquedas en internet")), "web_fetch": (tr("leyó una página web"), tr("leyó %d páginas web")),
    "download_file": (tr("descargó un archivo"), tr("descargó %d archivos")), "read_document": (tr("leyó un documento"), tr("leyó %d documentos")),
    "create_document": (tr("creó un documento"), tr("creó %d documentos")), "review_files": (tr("revisó unos documentos"), tr("hizo %d revisiones de documentos")), "query_tables": (tr("hizo cuentas con las tablas"), tr("hizo cuentas con las tablas %d veces")), "view_image": (tr("vio una imagen"), tr("vio %d imágenes")),
    "screenshot": (tr("hizo una captura de pantalla"), tr("hizo %d capturas de pantalla")), "move_path": (tr("movió un archivo"), tr("movió %d archivos")),
    "delete_path": (tr("envió un archivo a la papelera"), tr("envió %d archivos a la papelera")), "remember": (tr("guardó una preferencia"), tr("guardó %d preferencias")),
    "control": (tr("usó el ratón y el teclado"), tr("usó el ratón y el teclado")), "open_target": (tr("abrió un programa o archivo"), tr("abrió %d programas o archivos")),
    "wait": (tr("esperó un momento"), tr("esperó %d veces")),
    "browser_open": (tr("abrió una página"), tr("abrió %d páginas")), "browser_read": (tr("leyó la página"), tr("leyó %d veces la página")),
    "browser_click": (tr("pulsó en la página"), tr("pulsó %d veces en la página")), "browser_type": (tr("escribió en la página"), tr("rellenó %d campos")),
    "browser_nav": (tr("navegó por la página"), tr("navegó %d veces")), "browser_screenshot": (tr("capturó la página"), tr("capturó %d veces la página")),
    "run_python": (tr("analizó los datos con Python"), tr("hizo %d análisis con Python")), "show_canvas": (tr("mostró algo en el lienzo"), tr("actualizó el lienzo %d veces")), "edit_canvas": (tr("cambió el lienzo"), tr("cambió el lienzo %d veces")), "read_canvas": (tr("leyó el lienzo"), tr("leyó el lienzo %d veces")),
    "generate_image": (tr("creó una imagen"), tr("creó %d imágenes")),
    "generate_speech": (tr("creó un audio"), tr("creó %d audios")), "generate_music": (tr("creó una música"), tr("creó %d músicas")),
    "create_video": (tr("creó un vídeo"), tr("creó %d vídeos")), "create_voice": (tr("creó una voz"), tr("creó %d voces")),
    "transcribe_audio": (tr("transcribió una grabación"), tr("transcribió %d grabaciones")),
    "delegate": (tr("usó un ayudante"), tr("usó %d ayudantes")),
    "search_knowledge": (tr("buscó en tu conocimiento"), tr("hizo %d búsquedas en tu conocimiento")),
}
_GROUP_ALIAS = {"multi_edit": "edit_file", "click": "control", "move_mouse": "control", "scroll": "control", "type_text": "control",
                "press_keys": "control", "list_windows": "control", "focus_window": "control", "ui_elements": "control",
                "click_element": "control", "drag": "control", "window_action": "control", "clipboard": "control"}


def summarize_steps(rows):
    order, seen = [], {}
    for r in rows:
        name, a = r.ev["name"], r.ev.get("args") or {}
        if name.startswith("mcp__"):
            key = ("mcp", name.split("__")[1].replace("_", " ") if name.count("__") >= 2 else "")
        else:
            key = _GROUP_ALIAS.get(name, name)
        if key not in seen:
            seen[key] = set()
            order.append(key)
        # leer o editar el mismo archivo varias veces cuenta como uno; y leer varios de una vez, como varios
        if key == "read_file" and isinstance(a.get("paths"), list) and a["paths"]:
            seen[key].update(str(p) for p in a["paths"])
            continue
        seen[key].add(str(a.get("path") or a.get("url") or a.get("command") or r.id) if key in ("read_file", "edit_file", "write_file", "read_document") else r.id)
    parts = []
    for key in order:
        n = len(seen[key])
        if isinstance(key, tuple):
            srv = key[1] or tr("un conector")
            parts.append((tr("usó %s") % srv) if n == 1 else (tr("usó %s (%d veces)") % (srv, n)))
        elif key in GROUP:
            one, many = GROUP[key]
            parts.append(one if n == 1 else (many % n if "%d" in many else many))
        else:
            parts.append((tr("hizo %d acción más") if n == 1 else tr("hizo %d acciones más")) % n)
    if not parts:
        return ""
    text = parts[0]
    for p in parts[1:-1]:
        text = tr("%s, %s") % (text, p)              # en japonés y chino, con «、»
    if len(parts) > 1:
        text = tr("%s y %s") % (text, parts[-1])
    text = i18n.cjk_spacing(text)
    return text[:1].upper() + text[1:]


DOC_KIND = {".docx": ("W", "2B579A", tr("Documento de Word")), ".xlsx": ("X", "217346", tr("Hoja de Excel")),
            ".pptx": ("P", "C43E1C", tr("Presentación de PowerPoint")), ".pdf": ("PDF", "B3261E", tr("Documento PDF")),
            ".md": ("MD", "4A5568", tr("Documento Markdown")), ".csv": ("CSV", "217346", tr("Tabla CSV")),
            ".html": ("HTML", "D35F2B", tr("Página web")), ".htm": ("HTML", "D35F2B", tr("Página web")),
            ".svg": ("SVG", "7C5CC4", tr("Dibujo SVG")), ".txt": ("TXT", "607068", tr("Texto"))}
# documentos que el agente escribe como texto (write_file) y que en el chat merecen su tarjeta, como los de Office
TEXT_DOCS = (".md", ".csv", ".html", ".htm", ".svg", ".txt")


def download_copy(widget, path):
    """«Descargar una copia…»: guarda una copia del archivo donde se elija (empezando en Descargas)."""
    main = widget.window() if widget is not None else None
    if not os.path.isfile(path):
        if hasattr(main, "toast"):
            main.toast(tr("«%s» ya no existe.") % os.path.basename(path), icon_name="est_info")
        return None
    from PySide6.QtCore import QStandardPaths
    d = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or os.path.expanduser("~")
    dst, _ = QFileDialog.getSaveFileName(widget, tr("Descargar una copia"), os.path.join(d, os.path.basename(path)))
    if not dst or os.path.normcase(os.path.abspath(dst)) == os.path.normcase(os.path.abspath(path)):
        return None
    try:
        shutil.copy2(path, dst)
    except OSError as e:
        if hasattr(main, "toast"):
            main.toast(tr("No se pudo guardar la copia: %s") % e, icon_name="est_error", color=C["bad"])
        return None
    if hasattr(main, "toast"):
        main.toast(tr("Copia guardada: %s") % os.path.basename(dst), action=tr("Mostrar"), on_action=lambda: reveal(dst),
                   icon_name="ui_check", color=C["ok"])
    return dst


class DocCard(QFrame):
    """Tarjeta de un documento creado por el agente: tipo, nombre, tamaño y botones para abrirlo."""

    def __init__(self, path):
        super().__init__()
        self.setObjectName("docCard")
        self.path = path
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 8, 8, 8)
        h.setSpacing(10)
        tag, col, kind = DOC_KIND.get(os.path.splitext(path)[1].lower(), ("DOC", "607068", tr("Documento")))
        badge = QLabel(tag)
        badge.setAlignment(Qt.AlignCenter)
        badge.setFixedSize(38, 46)
        badge.setStyleSheet("background:#%s; color:white; border-radius:6px; font-weight:700; font-size:%s" % (      # (tamaño fijo, como su recuadro)
            col, "15pt" if len(tag) == 1 else "10pt" if len(tag) < 4 else "8pt"))
        h.addWidget(badge)
        info = QVBoxLayout()
        info.setSpacing(1)
        name = ElidedLabel(os.path.basename(path))
        name.setStyleSheet("font-weight:600")
        info.addWidget(name)
        try:
            size = T._human(os.path.getsize(path))
        except OSError:
            size = ""
        sub = ElidedLabel("%s · %s" % (kind, size) if size else kind)
        sub.setObjectName("faint")
        info.addWidget(sub)
        h.addLayout(info, 1)
        h.addWidget(btn(tr("Ver"), "primary", self._view))
        h.addWidget(tbtn("acc_descargar", tr("Descargar una copia…"), lambda: download_copy(self, self.path), size=15))
        h.addWidget(tbtn("acc_abrir_externo", tr("Abrir con su programa"), lambda: os.path.isfile(self.path) and osys.open_path(self.path), size=15))
        h.addWidget(tbtn("act_carpeta_abierta", tr("Mostrar en la carpeta"), lambda: reveal(self.path), size=15))
        self.setToolTip(path)

    def _view(self):
        """Verlo en el lienzo, junto a la conversación (si no se puede, con su programa)."""
        main = self.window()
        if hasattr(main, "open_file_in_canvas"):
            main.open_file_in_canvas(self.path)
        elif os.path.isfile(self.path):
            osys.open_path(self.path)


# ---------------------------------------------------------------- imágenes del chat: visor superpuesto
GENERATED = {}       # copia interna de una imagen creada -> el archivo real (para «mostrar en la carpeta»)


class Lightbox(QWidget):
    """Una imagen del chat en grande, sobre toda la ventana (como en los programas de chat actuales): fondo oscurecido,
    flechas a los lados si hay varias, contador y un botón de cerrar. Esc o un clic fuera la cierran; ← → cambian."""

    def __init__(self, win, images, start=0):
        super().__init__(win)
        self.images = list(images)
        self.i = max(0, min(start, len(self.images) - 1))
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setCursor(Qt.ArrowCursor)
        self._src, self._scaled, self._hot, self._alpha, self._zones = QPixmap(), None, "", 0.0, {}
        self._win = win
        win.installEventFilter(self)
        self.setGeometry(win.rect())
        self._load()
        self.show()
        self.raise_()
        self.setFocus()
        self._t0 = time.time()
        self._fade = QTimer(self, interval=16, timeout=self._step)
        if animations_on():
            self._fade.start()
        else:
            self._alpha = 1.0

    def _step(self):
        self._alpha = min(1.0, (time.time() - self._t0) / 0.16)
        if self._alpha >= 1.0:
            self._fade.stop()
        self.update()

    def _load(self):
        self._src = QPixmap(self.images[self.i]) if self.images else QPixmap()
        self._scaled = None
        self.update()

    def real_path(self):
        p = self.images[self.i] if self.images else ""
        return GENERATED.get(p, p)

    def go(self, d):
        if len(self.images) > 1:
            self.i = (self.i + d) % len(self.images)
            self._load()

    def eventFilter(self, obj, e):
        if obj is self._win and e.type() == QEvent.Resize:
            self.setGeometry(self._win.rect())
            self._scaled = None
        return False

    def _image_rect(self):
        if self._src.isNull():
            return QRect()
        top = self._top()
        mw, mh = max(80, self.width() - 150), max(80, self.height() - top - 110)
        k = min(mw / self._src.width(), mh / self._src.height(), 1.0 if min(self._src.width(), self._src.height()) >= 400 else 2.0)
        w, h = max(1, int(self._src.width() * k)), max(1, int(self._src.height() * k))
        return QRect((self.width() - w) // 2, top + 30 + (self.height() - top - 110 - h) // 2, w, h)

    def _top(self):
        """Alto de la barra de título propia de la ventana: ahí los clics son del sistema (mover la ventana), así que
        el botón de cerrar va por debajo."""
        return 46 if getattr(self._win, "frameless", False) else 0

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter, QColor, QPen, QPainterPath
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(8, 10, 10, int(222 * self._alpha)))
        p.setOpacity(self._alpha)
        r = self._image_rect()
        self._zones = {}
        if not r.isNull():
            dpr = self.devicePixelRatioF() or 1.0
            if self._scaled is None or self._scaled[0] != (r.width(), r.height()):
                pm = self._src.scaled(int(r.width() * dpr), int(r.height() * dpr), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                pm.setDevicePixelRatio(dpr)
                self._scaled = ((r.width(), r.height()), pm)
            path = QPainterPath()
            path.addRoundedRect(QRectF(r), 8, 8)
            p.save()
            p.setClipPath(path)
            p.drawPixmap(r.topLeft(), self._scaled[1])
            p.restore()
            self._zones["image"] = r
        else:
            p.setPen(QColor(230, 235, 233))
            p.drawText(self.rect(), Qt.AlignCenter, tr("No se pudo leer la imagen."))

        def round_btn(key, cx, cy, glyph):
            rr = QRect(int(cx - 20), int(cy - 20), 40, 40)
            self._zones[key] = rr
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 60 if self._hot == key else 30))
            p.drawEllipse(rr)
            pen = QPen(QColor(240, 244, 242), 2)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            if glyph == "x":
                p.drawLine(int(cx - 6), int(cy - 6), int(cx + 6), int(cy + 6))
                p.drawLine(int(cx + 6), int(cy - 6), int(cx - 6), int(cy + 6))
            else:
                s = 1 if glyph == ">" else -1
                p.drawLine(int(cx - 3 * s), int(cy - 7), int(cx + 4 * s), int(cy))
                p.drawLine(int(cx + 4 * s), int(cy), int(cx - 3 * s), int(cy + 7))
        round_btn("close", self.width() - 38, self._top() + 34, "x")
        if len(self.images) > 1:
            mid = self._top() + (self.height() - self._top()) / 2 - 10
            round_btn("prev", 38, mid, "<")
            round_btn("next", self.width() - 38, mid, ">")
        # pie: nombre, contador y dos acciones discretas
        f = self.font()
        f.setPointSizeF(theme.fs(9.5))
        p.setFont(f)
        fm = p.fontMetrics()
        name = os.path.basename(self.real_path())
        cap = name + ("   %d / %d" % (self.i + 1, len(self.images)) if len(self.images) > 1 else "")
        y = self.height() - 44
        p.setPen(QColor(236, 240, 238))
        p.drawText(QRect(0, y, self.width(), 20), Qt.AlignCenter, fm.elidedText(cap, Qt.ElideMiddle, self.width() - 200))
        links = [("open", tr("Abrir con su programa")), ("folder", tr("Mostrar en la carpeta")), ("save", tr("Descargar una copia"))]
        total = sum(fm.horizontalAdvance(t) for k, t in links) + 28
        x = (self.width() - total) // 2
        for k, t in links:
            w = fm.horizontalAdvance(t)
            rr = QRect(x - 4, y + 20, w + 8, 20)
            self._zones[k] = rr
            p.setPen(QColor(255, 255, 255) if self._hot == k else QColor(170, 182, 176))
            p.drawText(rr, Qt.AlignCenter, t)
            x += w + 28
        p.end()

    def _at(self, pos):
        for k in ("close", "prev", "next", "open", "folder", "save", "image"):
            r = self._zones.get(k)
            if r is not None and r.contains(pos):
                return k
        return ""

    def mouseMoveEvent(self, e):
        hot = self._at(e.position().toPoint())
        hot = "" if hot == "image" else hot
        if hot != self._hot:
            self._hot = hot
            self.setCursor(Qt.PointingHandCursor if hot else Qt.ArrowCursor)
            self.update()

    def mousePressEvent(self, e):
        k = self._at(e.position().toPoint())
        if k == "prev":
            self.go(-1)
        elif k == "next":
            self.go(1)
        elif k == "open":
            osys.open_path(self.real_path())
        elif k == "folder":
            reveal(self.real_path())
        elif k == "save":
            download_copy(self, self.real_path())
        elif k != "image":                       # el botón de cerrar o cualquier punto fuera de la imagen
            self.close()
        e.accept()

    def wheelEvent(self, e):
        if e.angleDelta().y():
            self.go(-1 if e.angleDelta().y() > 0 else 1)
        e.accept()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.close()
        elif e.key() in (Qt.Key_Left, Qt.Key_Up, Qt.Key_PageUp):
            self.go(-1)
        elif e.key() in (Qt.Key_Right, Qt.Key_Down, Qt.Key_PageDown):
            self.go(1)
        else:
            e.accept()

    def closeEvent(self, e):
        try:
            self._win.removeEventFilter(self)
        except RuntimeError:
            pass
        super().closeEvent(e)


def show_image(widget, path):
    """Abre `path` en el visor superpuesto. Si la imagen está en una conversación, las flechas recorren todas las de
    esa conversación, en su orden."""
    if not path or not os.path.isfile(path):
        return None
    win = widget.window()
    group = [path]
    panel = widget
    while panel is not None and not (hasattr(panel, "cl") and hasattr(panel, "sid")):
        panel = panel.parentWidget()
    if panel is not None:
        found = []
        for x in panel.col.findChildren(QLabel):
            q = getattr(x, "path", None)
            if q and isinstance(x, (Preview, ImageLabel)) and os.path.isfile(q):
                try:
                    y = x.mapTo(panel.col, QPoint(0, 0)).y()
                except RuntimeError:
                    continue
                found.append((y, q))
        found.sort(key=lambda t: t[0])
        seen, real = [], set()
        for y, q in found:                         # la misma imagen puede verse dos veces (tarjeta y resumen final)
            key = os.path.normcase(GENERATED.get(q, q))
            if key not in real or q == path:
                if key in real:                    # se queda la que se pulsó
                    seen = [s for s in seen if os.path.normcase(GENERATED.get(s, s)) != key]
                real.add(key)
                seen.append(q)
        if path in seen:
            group = seen
    old = win.findChild(Lightbox)
    if old is not None:
        old.close()
    return Lightbox(win, group, group.index(path))


_NUMBER = r"((?:\d+:)*\d+(?:[.,]\d+)?)\s*([KMGT]?B)?"


def part_done(text):
    """Cuánto va, de 0 a 1, según el texto de un avance: «37 / 100», «0:31 / ~2:10», «12,5 MB / 1.2 GB» o «40 %». None si no lo dice."""
    m = re.search(r"(\d+) ?%", text)
    if m:
        return min(1.0, int(m[1]) / 100)
    m = re.search(_NUMBER + r" / ~?" + _NUMBER, text)
    if not m:
        return None

    def value(n, unit):
        total = 0.0
        for x in n.replace(",", ".").split(":"):
            total = total * 60 + float(x)
        return total * 1024 ** " KMGT".index((unit or " ")[0] if (unit or "B") != "B" else " ")
    whole = value(m[3], m[4])
    return min(1.0, value(m[1], m[2]) / whole) if whole else None


class LiveLine(QWidget):
    """El avance de una acción larga que no dibuja nada: qué va haciendo y, si se sabe, una barra fina con cuánto lleva."""

    def __init__(self):
        super().__init__()
        self.info = None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(5)
        self.text = ElidedLabel("")
        self.text.setStyleSheet("color:%s; font-size:9pt" % C["mut"])
        v.addWidget(self.text)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(4)
        self.bar.setStyleSheet("QProgressBar{border:0;border-radius:2px;background:%s} QProgressBar::chunk{border-radius:2px;background:%s}" % (C["line"], C["acc"]))
        self.bar.hide()
        v.addWidget(self.bar)

    def set_info(self, info):
        self.info = info
        text = str(info.get("text") or "")
        self.text.setText(text)
        part = part_done(text)
        self.bar.setVisible(part is not None)
        if part is not None:
            self.bar.setValue(int(part * 1000))


class GenCanvas(QWidget):
    """Mientras se crea una imagen: un lienzo con su proporción y una animación suave (luces que se mueven y una barra
    de avance), en vez de las capas a medio hacer del generador. Los tiempos avanzan cada segundo."""

    def __init__(self):
        super().__init__()
        self.info = None
        self.setFixedSize(280, 280)
        self._t0 = time.time()
        self._timer = QTimer(self, interval=40 if animations_on() else 500, timeout=self.update)
        self._timer.start()

    def set_info(self, info):
        self.info = info
        w, h = (info.get("size") or (1, 1))
        k = min(300.0 / max(1, w), 230.0 / max(1, h))
        size = QSize(max(120, int(w * k)), max(90, int(h * k)))
        if size != self.size():
            self.setFixedSize(size)
        self.update()

    def paintEvent(self, e):
        import math
        from PySide6.QtGui import QPainter, QColor, QPainterPath, QLinearGradient, QRadialGradient
        from . import imagegen as IG
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 10, 10)
        p.setClipPath(path)
        p.fillPath(path, QColor(C["code"]))
        t = time.time() - self._t0
        acc = QColor(C["acc"])
        for n, (sx, sy, ph, rad, al) in enumerate(((0.9, 0.7, 0.0, 0.75, 70), (0.6, 1.1, 2.1, 0.6, 52), (1.3, 0.5, 4.0, 0.5, 40))):
            cx = r.width() * (0.5 + 0.34 * math.sin(t * 0.45 * sx + ph))
            cy = r.height() * (0.5 + 0.34 * math.cos(t * 0.38 * sy + ph * 1.3))
            g = QRadialGradient(cx, cy, max(r.width(), r.height()) * rad)
            c = QColor(acc) if n != 1 else QColor(C.get("warn", C["acc"]))
            c.setAlpha(al)
            g.setColorAt(0.0, c)
            c2 = QColor(c)
            c2.setAlpha(0)
            g.setColorAt(1.0, c2)
            p.fillRect(r, g)
        # un brillo que recorre el lienzo en diagonal
        x = ((t * 0.28) % 1.6 - 0.3) * r.width()
        sh = QLinearGradient(x - 70, 0, x + 70, 0)
        sh.setColorAt(0.0, QColor(255, 255, 255, 0))
        sh.setColorAt(0.5, QColor(255, 255, 255, 22))
        sh.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(r, sh)
        info = self.info or {}
        f = self.font()
        f.setPointSizeF(theme.fs(10))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(C["tx"]))
        phase = IG.PHASES.get(info.get("phase") or "preparando", IG.PHASES["preparando"])
        if info.get("phase") == "dibujando" and info.get("steps"):
            phase += " · " + tr("paso %d de %d") % (min(info["steps"], (info.get("step") or 0) + 1), info["steps"])
        p.drawText(r.adjusted(10, 0, -10, -18), Qt.AlignCenter | Qt.TextWordWrap, phase)
        f.setBold(False)
        f.setPointSizeF(theme.fs(9))
        p.setFont(f)
        p.setPen(QColor(C["mut"]))
        left = IG.remaining(info)
        line = tr("llevas %s") % IG.clock(IG.elapsed(info)) + (
            (" · " + (tr("quedan ~%s") if info.get("guess") else tr("quedan %s")) % IG.clock(left)) if left is not None else "")
        p.drawText(r.adjusted(10, 26, -10, 0), Qt.AlignCenter, line)
        # barra de avance (cuando se sabe cuánto queda)
        frac = IG.fraction(info)
        bar = QRectF(14, r.height() - 14, r.width() - 28, 4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 28))
        p.drawRoundedRect(bar, 2, 2)
        if frac > 0:
            p.setBrush(acc)
            p.drawRoundedRect(QRectF(bar.x(), bar.y(), max(4.0, bar.width() * frac), bar.height()), 2, 2)
        p.setClipping(False)
        p.setPen(QColor(C["line"]))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.end()


class ImageCard(QFrame):
    """Imagen creada por el agente: a la vista, con su nombre y medidas debajo. Un clic la abre en grande sobre la
    ventana (ahí están «Abrir con su programa» y «Mostrar en la carpeta»)."""

    def __init__(self, path):
        super().__init__()
        self.setObjectName("docCard")
        self.path = path
        v = QVBoxLayout(self)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)
        v.addWidget(Preview(path, 380, 300), 0, Qt.AlignLeft)
        pm = QImage(path)
        try:
            size = T._human(os.path.getsize(path))
        except OSError:
            size = ""
        sub = ElidedLabel(" · ".join(x for x in (os.path.basename(path), "%d × %d" % (pm.width(), pm.height()) if not pm.isNull() else "", size) if x))
        sub.setObjectName("faint")
        v.addWidget(sub)
        self.setToolTip(path)
        self.setMaximumWidth(400)


class CanvasCard(QFrame):
    """Tarjeta de algo que el agente puso en el lienzo; un clic lo vuelve a abrir."""

    def __init__(self, item, on_open):
        super().__init__()
        self.setObjectName("docCard")
        self.setCursor(Qt.PointingHandCursor)
        self.item, self.on_open = item, on_open
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 8, 8, 8)
        h.setSpacing(10)
        tag = {"html": "</>", "markdown": "¶", "svg": "◇", "code": "{ }"}.get(item.get("kind"), "▣")
        badge = QLabel(tag)
        badge.setAlignment(Qt.AlignCenter)
        badge.setFixedSize(38, 46)
        badge.setStyleSheet("background:%s; color:%s; border-radius:6px; font-weight:700; font-size:11pt" % (C["acc_bg"], C["acc"]))
        h.addWidget(badge)
        info = QVBoxLayout()
        info.setSpacing(1)
        name = ElidedLabel(item.get("title", ""))
        name.setStyleSheet("font-weight:600")
        info.addWidget(name)
        kind = {"html": tr("Página web"), "markdown": tr("Documento"), "svg": tr("Dibujo"), "code": tr("Código")}.get(item.get("kind"), tr("Lienzo"))
        sub = ElidedLabel(tr("%s · versión %s") % (kind, item.get("version", 1)))
        sub.setObjectName("faint")
        info.addWidget(sub)
        h.addLayout(info, 1)
        h.addWidget(btn(tr("Ver en el lienzo"), "primary", lambda: self.on_open(self.item)))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.on_open(self.item)


def rounded(pm, r=8):
    """Miniatura con las esquinas redondeadas y un borde fino (como una tarjeta)."""
    from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen
    out = QPixmap(pm.size())
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0.5, 0.5, pm.width() - 1, pm.height() - 1, r, r)
    p.setClipPath(path)
    p.drawPixmap(0, 0, pm)
    p.setClipping(False)
    p.setPen(QPen(QColor(C["line"]), 1))
    p.drawPath(path)
    p.end()
    return out


class Preview(QLabel):
    """Miniatura de una imagen que el agente ha visto o creado (una captura de lo que está probando, un gráfico…);
    un clic la abre en grande."""

    def __init__(self, path, max_w=520, max_h=300):
        super().__init__()
        self.path = path
        pm = QPixmap(path)
        if not pm.isNull():
            self.setPixmap(rounded(pm.scaled(min(max_w, pm.width()), min(max_h, pm.height()), Qt.KeepAspectRatio, Qt.SmoothTransformation)))
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tr("Clic para verla en grande"))
        self.setObjectName("thumb")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and os.path.isfile(self.path):
            show_image(self, self.path)


def reveal(path):
    """Muestra el archivo seleccionado en el Explorador / Finder (o abre su carpeta)."""
    osys.reveal(path)


class StepsBox(QFrame):
    """Acciones seguidas del agente, como líneas del mensaje (sin caja alrededor). Mientras trabaja se ven una a una;
    al terminar, si son varias, se resumen en una línea («Editó 2 archivos y ejecutó un comando  +12 −3 ›») que se
    despliega con un clic. Lo que pensó entre una acción y otra («Pensó 4 s ›») va dentro, entre ellas, en vez de
    repetirse como líneas sueltas en la conversación. Las imágenes que ve y los documentos que crea quedan siempre a la
    vista debajo."""

    def __init__(self):
        super().__init__()
        self.setObjectName("stepsBox")
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(0)
        self.rows = []
        self.thoughts = []                         # lo que pensó antes de cada acción (bloques sin texto)
        self.closed = False
        self.head = Clickable()
        self.head.setObjectName("stepHead")
        self.head.setAttribute(Qt.WA_StyledBackground, True)
        self.head.setAttribute(Qt.WA_Hover, True)
        self.head.setCursor(Qt.PointingHandCursor)
        hh = QHBoxLayout(self.head)
        hh.setContentsMargins(0, 1, 6, 1)
        hh.setSpacing(6)
        self.h_icons = QWidget()                   # iconos de los tipos de acción (hasta tres, superpuestos)
        self.h_icons.setFixedSize(24, 24)
        self.h_icon = QLabel(self.h_icons)
        self.h_icon.setGeometry(0, 0, 24, 24)
        hh.addWidget(self.h_icons)
        self.h_text = ElidedLabel()
        self.h_text.setStyleSheet("color:%s" % C["mut"])
        hh.addWidget(self.h_text, 1)
        self.h_add, self.h_rem, self.h_fail = QLabel(), QLabel(), QLabel()
        for l, col in ((self.h_add, C["ok"]), (self.h_rem, C["bad"]), (self.h_fail, C["bad"])):
            l.setStyleSheet(theme.css("color:%s; font-size:9pt" % col))
            hh.addWidget(l)
        self.h_chev = QLabel()
        hh.addWidget(self.h_chev)
        self.head.clicked.connect(self.toggle)
        self.head.hide()
        self.v.addWidget(self.head)
        self.body = QWidget()
        self.bv = QVBoxLayout(self.body)
        self.bv.setContentsMargins(0, 0, 0, 0)
        self.bv.setSpacing(2)
        self.v.addWidget(self.body)
        self.extras = QWidget()
        self.ev_ = QVBoxLayout(self.extras)
        self.ev_.setContentsMargins(30, 4, 6, 4)
        self.ev_.setSpacing(6)
        self.extras.hide()
        self.v.addWidget(self.extras)

    def add(self, row):
        self.rows.append(row)
        self.bv.addWidget(row)
        if len(self.rows) > 1 and row.ev.get("ts", 0) > time.time() - 3:
            fade_in(row)                       # la primera aparece con la caja entera (sin efectos anidados)
        if self.closed:                      # llegó otra acción a una caja ya resumida: se vuelve a ver entera
            self.closed = False
            self.body.show()
            self.head.hide()
            self._place_previews()
        self.refresh()

    def add_thought(self, block):
        """Un paso en el que solo pensó y luego actuó: su «Pensó 4 s ›» queda aquí, justo antes de la acción."""
        self.thoughts.append(block)
        self.bv.addWidget(block)
        if self.closed:
            self.closed = False
            self.body.show()
            self.head.hide()

    def refresh(self):
        self.setProperty("pending", any(r.pending for r in self.rows))
        restyle(self)

    def add_preview(self, path, row=None):
        if not (path and os.path.isfile(path)):
            return
        self.images = getattr(self, "images", []) + [path]
        # bajo su acción… salvo que una acción posterior esté esperando tu permiso: su tarjeta no debe moverse bajo el ratón
        waiting = row in self.rows and any(r.pending for r in self.rows[self.rows.index(row) + 1:])
        if row is None or row not in self.rows or waiting:
            self.ev_.addWidget(Preview(path, 300, 180), 0, Qt.AlignLeft)     # miniatura: se ve cómo va quedando
            self.extras.show()
            return
        # la de una acción concreta (una captura): justo debajo de esa acción
        wrap = QWidget()
        h = QHBoxLayout(wrap)
        h.setContentsMargins(30, 2, 6, 4)
        h.addWidget(Preview(path, 300, 180), 0, Qt.AlignLeft)
        h.addStretch(1)
        self.row_previews = getattr(self, "row_previews", []) + [(row, wrap)]
        after = row
        for r, w in self.row_previews[:-1]:          # varias de la misma acción: en su orden
            if r is row:
                after = w
        self.bv.insertWidget(self.bv.indexOf(after) + 1, wrap)
        self._place_previews()

    def _place_previews(self):
        """Caja desplegada: cada miniatura bajo su acción. Plegada en una línea: abajo, para que sigan a la vista."""
        folded = not self.body.isVisible() and self.closed
        for row, wrap in getattr(self, "row_previews", []):
            try:
                in_body = self.bv.indexOf(wrap) >= 0
                if folded and in_body:
                    self.bv.removeWidget(wrap)
                    wrap.layout().setContentsMargins(0, 0, 0, 0)
                    self.ev_.addWidget(wrap)
                    self.extras.show()
                elif not folded and not in_body:
                    self.ev_.removeWidget(wrap)
                    wrap.layout().setContentsMargins(30, 2, 6, 4)
                    after = row
                    for r, w in self.row_previews:
                        if r is row and w is not wrap and self.bv.indexOf(w) >= 0:
                            after = w
                    self.bv.insertWidget(self.bv.indexOf(after) + 1, wrap)
            except RuntimeError:
                continue
        if self.ev_.count() == 0:
            self.extras.hide()

    def add_canvas(self, item, on_open):
        self.ev_.addWidget(CanvasCard(item, on_open))
        self.extras.show()

    def add_image(self, path, row=None, copy=None, live=False):
        if path and os.path.isfile(path):
            card = ImageCard(path)
            self.ev_.addWidget(card, 0, Qt.AlignLeft)
            self.images = getattr(self, "images", []) + [path]
            self.cards = getattr(self, "cards", []) + [(card, row, copy)]
            self.extras.show()
            if live:
                fade_in(card, 700)                 # aparece entera, de una vez (no por capas)

    def fold_images(self, shown):
        """Al acabar el turno: las imágenes creadas que ya se ven bajo la respuesta final se pliegan dentro de su
        acción («Creó la imagen …» se despliega con un clic), como el resto de acciones."""
        left = []
        for card, row, copy in getattr(self, "cards", []):
            try:
                if row is not None and copy in shown and card.parent() is not None:
                    self.ev_.removeWidget(card)
                    row.fill()
                    row.dl.addWidget(card)
                    row._chev()
                    continue
            except RuntimeError:
                continue
            left.append((card, row, copy))
        self.cards = left
        if self.ev_.count() == 0:
            self.extras.hide()

    def add_widget(self, w):
        self.ev_.addWidget(w)
        self.extras.show()
        return w

    def add_doc(self, path):
        if path and os.path.isfile(path):
            card = DocCard(path)
            self.ev_.addWidget(card)
            self.extras.show()
            return card
        return None

    def finish(self):
        """El agente pasó a otra cosa: varias acciones terminadas (o una y lo que pensó) se resumen en una línea."""
        if self.closed or not self.rows or len(self.rows) + len(self.thoughts) < 2 or any(r.pending or r.phase == "run" for r in self.rows):
            return
        if len(self.rows) == 1 and self.rows[0].phase != "ok":
            return                                  # una sola acción que falló o no permitiste: su error (o lo que le pediste) a la vista
        self.closed = True
        add = rem = 0
        for r in self.rows:
            if r.phase == "ok" and not getattr(r, "is_undone", False):
                a, d = diff_badge(r.ev["name"], r.ev.get("args") or {})
                add += int(a[1:] or 0)
                rem += int(d[1:] or 0)
        fails = sum(1 for r in self.rows if r.phase in ("err", "denied"))
        self.h_text.setText(summarize_steps(self.rows) if len(self.rows) > 1 else self.rows[0].title.text())
        self.h_text.setToolTip("\n".join(r.title.text() for r in self.rows))
        self.h_add.setText("+%d" % add if add else "")
        self.h_rem.setText("−%d" % rem if rem else "")
        self.h_fail.setText((tr("%d ha fallado") if fails == 1 else tr("%d han fallado")) % fails if fails else "")
        self.h_icon.setPixmap(self._icon_stack(fails))
        self.head.show()
        self.body.hide()
        self._place_previews()
        self._chev()

    def _icon_stack(self, fails):
        """Iconos de los distintos tipos de acción, un poco superpuestos (o el aviso si alguna falló)."""
        from PySide6.QtGui import QPainter, QColor
        names = []
        for r in self.rows:
            n = CV.tool_icon(r.ev["name"])
            if n not in names:
                names.append(n)
        names = ["est_aviso"] if fails else names[:3]
        dpr = self.devicePixelRatioF() or 1.0
        out = QPixmap(int(24 * dpr), int(24 * dpr))
        out.setDevicePixelRatio(dpr)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing)
        n = len(names)
        size = 14 if n == 1 else 11
        offs = [(5, 5)] if n == 1 else [(1, 2), (11, 11)] if n == 2 else [(1, 1), (12, 3), (6, 12)]
        for name, (x, y) in zip(names, offs):
            if n > 1:                              # un círculo del color del fondo separa los iconos superpuestos
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(C["bg"]))
                p.drawEllipse(x - 1, y - 1, size + 2, size + 2)
            p.drawPixmap(x, y, pix(name, C["warn"] if fails else C["mut"], size))
        p.end()
        return out

    def _chev(self):
        self.h_chev.setPixmap(pix("ui_chevron_abajo" if self.body.isVisible() else "ui_chevron_derecha", C["faint"], 10))

    def toggle(self):
        self.body.setVisible(not self.body.isVisible())
        self._place_previews()
        self._chev()


# acciones que cambian archivos (salen en la tarjeta de cambios de la respuesta)
CHANGE_TOOLS = ("write_file", "edit_file", "multi_edit", "replace_in_files", "create_document", "review_files", "query_tables", "delete_path", "move_path")


def divider(text, icon_name=None, color=None):
    """Una línea de texto tenue centrada entre dos rayas finas (marcas de la conversación)."""
    w = QWidget()
    w.setObjectName("divider")
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 2, 0, 2)
    h.setSpacing(8)
    h.addWidget(hline(), 1)
    if icon_name:
        h.addWidget(pix_label(icon_name, color or C["faint"], 13))
    l = QLabel(text)
    l.setObjectName("faint")
    h.addWidget(l)
    h.addWidget(hline(), 1)
    w.label = l
    return w


def worked_line(seconds, spent=None):
    """«Trabajó durante 3 min 12 s»: la línea que cierra un turno con acciones, debajo de la respuesta final. Con un modelo
    por API añade lo que costó el turno: «· 5,8 M tokens · ≈ 23,40 US$»."""
    text = tr("Trabajó durante %s") % CV.fmt_secs(seconds)
    if spent and (spent.get("i") or spent.get("o")):
        from .providers import tok_short, money
        text += " · " + tr("%s tokens") % tok_short(spent["i"] + spent["o"])
        if spent["sin_precio"] < spent["n"]:
            text += " · " + ("≈ " if spent.get("estimado") else "") + money(spent["usd"])
    return divider(text)


def steer_bubble(ev, compact=False):
    """Lo que escribiste mientras el agente trabajaba, en el punto en que lo vio."""
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(2)
    v.addWidget(user_bubble(ev, compact))
    l = QLabel(tr("Lo escribiste mientras trabajaba; lo vio aquí"))
    l.setObjectName("faint")
    l.setAlignment(Qt.AlignRight)
    v.addWidget(l)
    return w


class ChangesCard(QFrame):
    """Bajo la respuesta: los archivos que el agente cambió en ella, con las líneas añadidas y quitadas, para abrirlos o
    devolverlos uno a uno a como estaban (o todos a la vez)."""

    def __init__(self, files, on_open, on_undo):
        super().__init__()
        self.setObjectName("changesCard")
        self.files = files                         # [{path, add, rem, note, can_undo, undone}]
        self.on_undo = on_undo
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 6, 6, 6)
        v.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 2)
        head.setSpacing(6)
        head.addWidget(pix_label("acc_renombrar", C["mut"], 14))
        n = len(files)
        self.h_text = QLabel((tr("Cambió %d archivo") if n == 1 else tr("Cambió %d archivos")) % n)
        self.h_text.setStyleSheet("color:%s; font-weight:600" % C["mut"])
        head.addWidget(self.h_text)
        add, rem = sum(f["add"] for f in files), sum(f["rem"] for f in files)
        for txt, col in (("+%d" % add if add else "", C["ok"]), ("−%d" % rem if rem else "", C["bad"])):
            if txt:
                l = QLabel(txt)
                l.setStyleSheet(theme.css("color:%s; font-size:9pt" % col))
                head.addWidget(l)
        head.addStretch(1)
        self.b_all = QPushButton(tr("Deshacer todo"))
        self.b_all.setProperty("kind", "flat")
        self.b_all.setIcon(icon("acc_refrescar", C["mut"], 13))
        self.b_all.setToolTip(tr("Restaura todos los archivos que el agente cambió en esta respuesta"))
        self.b_all.clicked.connect(lambda: self.on_undo(list(self.files)))
        head.addWidget(self.b_all)
        v.addLayout(head)
        self.rows = []
        for f in files:
            row = Clickable()
            row.setObjectName("changeRow")
            row.setAttribute(Qt.WA_StyledBackground, True)
            row.setAttribute(Qt.WA_Hover, True)
            row.setCursor(Qt.PointingHandCursor)
            row.setToolTip(tr("Abrir %s") % f["path"])
            rh = QHBoxLayout(row)
            rh.setContentsMargins(20, 2, 2, 2)
            rh.setSpacing(8)
            name = ElidedLabel(os.path.basename(f["path"]))
            rh.addWidget(name, 1)
            note_l = QLabel(f.get("note") or "")
            note_l.setObjectName("faint")
            rh.addWidget(note_l)
            for txt, col in (("+%d" % f["add"] if f["add"] else "", C["ok"]), ("−%d" % f["rem"] if f["rem"] else "", C["bad"])):
                l = QLabel(txt)
                l.setStyleSheet(theme.css("color:%s; font-size:9pt" % col))
                rh.addWidget(l)
                l.setVisible(bool(txt))                # (después de colocarla: si no, sale un instante como ventanita)
            dl = tbtn("acc_descargar", tr("Descargar una copia…"), lambda _=False, f=f: download_copy(self, f["path"]), size=13)
            rh.addWidget(dl)
            dl.setVisible(os.path.isfile(f["path"]))  # (después de colocarlo: si no, sale un instante como ventanita)
            row._dl = dl
            b = tbtn("acc_refrescar", tr("Devolver este archivo a como estaba"), lambda _=False, f=f: self.on_undo([f]), size=13)
            rh.addWidget(b)
            row.clicked.connect(lambda f=f: on_open(f["path"]))
            v.addWidget(row)
            self.rows.append((f, row, name, note_l, b))
        # con muchos archivos la tarjeta se comería la pantalla: se ven los primeros y el resto se despliega con un clic
        self.folded = len(files) > self.SHOWN + 1
        self.b_more = QPushButton()
        self.b_more.setProperty("kind", "flat")
        self.b_more.setCursor(Qt.PointingHandCursor)
        self.b_more.setStyleSheet("text-align:left; padding:3px 20px; color:%s" % C["mut"])
        self.b_more.clicked.connect(lambda: self.fold(not self.folded))
        v.addWidget(self.b_more)
        self.b_more.setVisible(self.folded)
        self.fold(self.folded)
        self.refresh()

    SHOWN = 6        # filas a la vista cuando hay más archivos que estos

    def fold(self, on):
        """Plegada: solo los primeros archivos y «Ver los N archivos»; desplegada: todos y «Ver menos»."""
        self.folded = bool(on)
        for i, (f, row, *_r) in enumerate(self.rows):
            row.setVisible(not self.folded or i < self.SHOWN)
        n = len(self.rows)
        self.b_more.setText((tr("Ver los %d archivos") % n) if self.folded else tr("Ver menos"))
        self.b_more.setIcon(icon("ui_chevron_abajo" if self.folded else "ui_chevron_arriba", C["mut"], 12))

    def refresh(self):
        left = 0
        for f, row, name, note_l, b in self.rows:
            b.setVisible(f["can_undo"] and not f["undone"])
            if getattr(row, "_dl", None) is not None:   # deshecho un archivo nuevo, ya no hay nada que descargar
                row._dl.setVisible(os.path.isfile(f["path"]))
            left += bool(f["can_undo"] and not f["undone"])
            if f["undone"]:
                name.setStyleSheet("color:%s; text-decoration: line-through" % C["faint"])
                note_l.setText(tr("deshecho"))
        self.b_all.setVisible(left >= 2)

    def mark_undone(self, paths_):
        keys = {os.path.normcase(os.path.normpath(p)) for p in paths_}
        for f, *_ in self.rows:
            if any(os.path.normcase(os.path.normpath(p)) in keys for p in f["paths"]):
                f["undone"] = True
        self.refresh()


# ---------------------------------------------------------------- mensajes
def _speak_idle(owner):
    """El botón de escuchar vuelve a su estado de reposo (si sigue existiendo)."""
    try:
        owner.b_speak.setIcon(icon("voz_altavoz", C["mut"], owner.SPEAK_ICON))
        owner.b_speak.setToolTip(owner.speak_tip())
    except RuntimeError:
        pass


def speak_toggle(owner, text):
    """Lee `text` en voz alta para `owner` (la respuesta final o un punto de escucha: tienen b_speak, SPEAK_ICON y
    speak_tip()); si ese mismo ya está sonando, lo detiene. Solo suena una lectura a la vez."""
    global _SPEAKING
    sp = speaker()
    if _SPEAKING is owner and sp.speaking():
        sp.stop()
        _SPEAKING = None
        return _speak_idle(owner)
    if _SPEAKING is not None:
        _speak_idle(_SPEAKING)
    if not sp.speak(text, core.SET.snapshot().get("voice_rate", 0.0)):
        return
    _SPEAKING = owner
    owner.b_speak.setIcon(icon("trans_detener", C["acc"], 13))
    owner.b_speak.setToolTip(tr("Detener la lectura"))
    main = owner.window()
    if getattr(sp, "note", "") and hasattr(main, "toast"):     # la voz elegida no puede: lee la del sistema y dice por qué
        main.toast(sp.note, icon_name="est_info")

    shown = []

    def watch():                       # cuando termina de leer, el botón vuelve a su estado
        global _SPEAKING
        if _SPEAKING is not owner:
            return
        err = sp.error() if hasattr(sp, "error") else ""
        if err and not shown and hasattr(main, "toast"):   # en cuanto pasa (la natural no arrancó y sigue la del
            shown.append(err)                               # sistema, o Azure rechazó la clave), no al terminar
            main.toast(tr("No se pudo leer con la voz elegida: %s") % err, icon_name="est_error", color=C["bad"])
        if sp.speaking():
            return QTimer.singleShot(400, watch)
        _SPEAKING = None
        _speak_idle(owner)
    QTimer.singleShot(900, watch)


# puntos de escucha en las respuestas largas: cada parte junta lo que el agente fue contando entre acciones
SEG_MIN = 280        # caracteres legibles para que una parte merezca su botón (~20 s de voz); si no, se une a la siguiente
SEG_TARGET = 900     # con esto (~1 min de voz) la parte se cierra aunque no haya otra razón
SEG_GAP = 120        # segundos trabajando sin escribir nada: la espera también cierra la parte


class ListenMark(QWidget):
    """Punto de escucha dentro de una respuesta larga: lee en voz alta solo esa parte (lo que el agente fue contando
    entre acciones desde el punto anterior), sin tener que ir al final ni escucharlo todo. Va bajo el último paso de la
    parte; las partes se cortan por tareas del plan, esperas (una pregunta, un permiso, un mensaje tuyo, un rato largo
    trabajando) o cantidad de texto, nunca cada N mensajes."""
    SPEAK_ICON = 13

    def __init__(self, blocks):
        super().__init__()
        self.blocks = []
        self._secs = 0
        h = QHBoxLayout(self)                      # un cierre de parte bien visible: aire arriba y abajo, botones y línea
        h.setContentsMargins(0, 14, 0, 16)
        h.setSpacing(10)
        pill = QFrame()
        pill.setObjectName("listenMark")
        ph = QHBoxLayout(pill)
        ph.setContentsMargins(4, 1, 4, 1)
        ph.setSpacing(0)
        self.b_speak = tbtn("voz_altavoz", "", self.speak, size=self.SPEAK_ICON)
        self.b_copy = tbtn("acc_copiar", tr("Copiar esta parte"), self.copy, size=self.SPEAK_ICON)
        ph.addWidget(self.b_speak)
        ph.addWidget(self.b_copy)
        h.addWidget(pill)
        rule = QFrame()
        rule.setObjectName("listenRule")
        rule.setFixedHeight(1)
        h.addWidget(rule, 1, Qt.AlignVCenter)
        self.set_blocks(blocks)

    def set_blocks(self, blocks):
        """Los pasos que lee; el botón se coloca bajo el último."""
        from . import voice
        self.blocks = list(blocks)
        last = self.blocks[-1]
        lay = last.layout()
        if lay.indexOf(self) < 0:
            if self.parent() is not None:
                self.parent().layout().removeWidget(self)
            last.add_extra(self)
        secs = len(voice.plain(voice.speakable(self.text()))) / 15.0     # ~15 caracteres por segundo al leer
        self._secs = max(5, round(secs / 5.0) * 5 if secs < 60 else round(secs / 30.0) * 30)
        self.b_speak.setToolTip(self.speak_tip())
        self.b_speak.setAccessibleName(tr("Escuchar esta parte"))

    def text(self):
        return "\n\n".join(b.text.strip() for b in self.blocks if (b.text or "").strip())

    def speak_tip(self):
        return tr("Escuchar esta parte (~%s): lo que el agente contó desde el punto anterior.") % CV.fmt_secs(self._secs)

    def speak(self):
        speak_toggle(self, self.text())

    def copy(self):
        QGuiApplication.clipboard().setText(self.text())
        self.b_copy.setIcon(icon("ui_check", C["ok"], self.SPEAK_ICON))
        QTimer.singleShot(1200, self.b_copy, lambda: self.b_copy.setIcon(icon("acc_copiar", C["mut"], self.SPEAK_ICON)))


class AltBar(QWidget):
    """«‹ 1/2 ›»: pasa de una respuesta a otra cuando pediste regenerarla."""

    def __init__(self, on_pick=None):
        super().__init__()
        self.on_pick, self.n, self.total = on_pick, 1, 1
        h = QHBoxLayout(self)
        h.setContentsMargins(4, 0, 4, 0)
        h.setSpacing(0)
        self.b_prev = tbtn("ui_chevron_izquierda", tr("Respuesta anterior"), lambda: self._go(-1), size=12)
        self.lab = QLabel()
        self.lab.setObjectName("faint")
        self.b_next = tbtn("ui_chevron_derecha", tr("Respuesta siguiente"), lambda: self._go(1), size=12)
        for w in (self.b_prev, self.lab, self.b_next):
            h.addWidget(w)

    def _go(self, d):
        if self.on_pick and 1 <= self.n + d <= self.total:
            self.on_pick(self.n + d - 1)

    def set(self, n, total, on_pick):
        self.n, self.total, self.on_pick = n, total, on_pick
        self.lab.setText("%d/%d" % (n, total))
        self.lab.setToolTip(tr("Respuesta %d de %d a tu mensaje") % (n, total))
        self.b_prev.setEnabled(n > 1)
        self.b_next.setEnabled(n < total)
        self.show()


class AssistantBlock(QWidget):
    """Un paso del modelo. Arriba, una línea animada con lo que está haciendo («Leyendo tu mensaje…», «Revisando la
    salida…», «Pensando… 12 s»); si razonó, queda «Pensó durante 12 s ›» y un clic despliega el pensamiento. Debajo, su
    texto (con código, comandos y rutas interactivos) y, en la respuesta final, los botones."""

    def __init__(self, started, step=1, after=None):
        super().__init__()
        self.started = started
        # primer paso: el modelo lee el mensaje; despues, lo que devolvieron las herramientas (frases segun la ultima)
        self.kind = CV.activity_kind(after) if (step or 1) > 1 else "start"
        self.r_start = self.r_end = None
        self.reasoning = ""
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.act = CV.ActivityLine()
        self.act.run(CV.WAIT.get(self.kind, CV.WAIT["other"]), started, CV.WAIT_ICON.get(self.kind, "ia_controlador"),
                     live=started > time.time() - 5)
        self.act.clicked.connect(self.toggle_think)
        self.status = self.act                     # (nombre anterior: la línea de espera)
        v.addWidget(self.act)
        self.peek = ElidedLabel()                  # mientras piensa: la última frase de su pensamiento, tenue
        self.peek.setObjectName("thinkPeek")
        self.peek.hide()
        v.addWidget(self.peek)
        self.p_start = None                      # el modelo escribe los datos de una acción: «Va a escribir · 2 KB»
        self.body = md_label()
        self.body.hide()
        v.addWidget(self.body)
        self._read = None                        # avance real de la lectura (tokens leídos, total, velocidad, cuándo)
        self.q_start = None                      # el modelo escribe pero no llega nada visible: se dice, con cuánto lleva
        self.on_regen = None                     # qué hacer al pulsar «Regenerar» (lo pone el panel)
        self._stats = None                       # cifras del paso, a la espera de que exista la fila de botones
        self.text = ""

    # El pensamiento desplegable, las líneas de «va a escribir…» y de silencio y la fila de botones casi nunca se ven
    # (solo la respuesta final lleva botones; el pensamiento se despliega a mano). Se crean la primera vez que alguien
    # las pide —basta con nombrarlas, como siempre— y ocupan su sitio de siempre. Antes se creaban en cada paso: en una
    # conversación larga eran miles de piezas ocultas y la mayor parte del tiempo que tardaba en abrirse.
    _PARTS = {"think_view": "_make_think", "think_fold": "_make_think", "prep": "_make_prep", "quiet_line": "_make_quiet",
              "actions": "_make_actions", "b_copy": "_make_actions", "b_regen": "_make_actions", "b_report": "_make_actions",
              "b_undo_all": "_make_actions", "b_speak": "_make_actions", "stats": "_make_actions", "alts": "_make_actions"}

    def __getattr__(self, name):
        make = AssistantBlock._PARTS.get(name)
        if make is None:
            raise AttributeError(name)
        getattr(self, make)()
        return self.__dict__[name]

    def has(self, name):
        """¿Existe ya esa pieza? (para preguntar por ella sin crearla)"""
        return name in self.__dict__

    @property
    def actions(self):                       # (QWidget ya tiene un «actions» propio: sin esto se devolvería ese)
        if "actions" not in self.__dict__:
            self._make_actions()
        return self.__dict__["actions"]

    def _make_think(self):
        tv = CV.ThinkView()
        fold = Collapsible(tv, limit=280, fade=C["bg"], slack=80)
        fold.hide()
        lay = self.layout()
        lay.insertWidget(lay.indexOf(self.peek) + 1, fold)       # (colocada antes de poder mostrarse: sin ventanitas)
        self.__dict__.update(think_view=tv, think_fold=fold)

    def _make_prep(self):
        w = CV.ActivityLine()
        w.hide()
        lay = self.layout()
        lay.insertWidget(lay.indexOf(self.body), w)
        self.__dict__["prep"] = w

    def _make_quiet(self):
        w = CV.ActivityLine()
        w.hide()
        lay = self.layout()
        lay.insertWidget(lay.indexOf(self.body) + 1, w)
        self.__dict__["quiet_line"] = w

    def _make_actions(self):
        actions = QWidget()
        ah = QHBoxLayout(actions)
        ah.setContentsMargins(0, 0, 0, 0)
        ah.setSpacing(2)
        b_copy = tbtn("acc_copiar", tr("Copiar respuesta"), self.copy, size=15)
        b_regen = tbtn("acc_refrescar", tr("Regenerar respuesta"), size=15)
        b_regen.clicked.connect(lambda *_: self.on_regen() if self.on_regen else None)
        b_report = tbtn("est_aviso", tr("Informar de un problema con esta respuesta"), self.report, size=15)
        b_undo_all = QPushButton(tr("Deshacer cambios"))
        b_undo_all.setProperty("kind", "flat")
        b_undo_all.setIcon(icon("acc_refrescar", C["mut"], 13))
        b_undo_all.setToolTip(tr("Restaura todos los archivos que el agente cambió en esta respuesta"))
        b_undo_all.hide()
        b_speak = tbtn("voz_altavoz", tr("Leer en voz alta"), self.speak, size=15)
        ah.addWidget(b_copy)
        ah.addWidget(b_speak)
        # visible u oculto, pero ya colocado: una pieza sin sitio que se hace visible es, por un instante, una ventanita suelta
        b_speak.setVisible(speaker_available())
        ah.addWidget(b_regen)
        alts = AltBar()                      # «‹ 1/2 ›»: las otras respuestas a este mensaje, si lo regeneraste
        alts.hide()
        ah.addWidget(alts)
        ah.addWidget(b_report)
        ah.addWidget(b_undo_all)
        ah.addStretch(1)
        stats = FitLabel()                   # una sola linea: si no cabe, una version mas corta
        stats.setObjectName("stats")
        stats.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        ah.addWidget(stats, 1)
        actions.hide()
        self.layout().addWidget(actions)     # al final: lo que va «sobre los botones» ya está antes
        self.__dict__.update(actions=actions, b_copy=b_copy, b_regen=b_regen, b_report=b_report, b_undo_all=b_undo_all,
                             b_speak=b_speak, stats=stats, alts=alts)
        if self._stats:
            stats.set_options(*self._stats)

    def set_stats(self, options, tip):
        """Cifras del paso (tokens, velocidad, coste) para la fila de botones; si aún no existe, se guardan."""
        self._stats = (options, tip)
        if self.has("stats"):
            self.stats.set_options(options, tip)

    def set_actions(self, on):
        """Enseña u oculta la fila de botones de la respuesta (sin crearla solo para ocultarla)."""
        if on or self.has("actions"):
            self.actions.setVisible(on)
            self.b_regen.hide()
            self.alts.hide()
            self.b_undo_all.hide()

    def _above_actions(self):
        lay = self.layout()
        return lay.indexOf(self.actions) if self.has("actions") else lay.count()

    def tick(self, now):
        if self.act.live:
            if self._read and self.r_start is None:
                self.act.extra = self._read_text(now)
            self.act.tick(now)
        if self.has("prep") and self.prep.live:
            self.prep.tick(now)
        if self.has("quiet_line") and self.quiet_line.live:
            self.quiet_line.tick(now)

    def reading(self, done, total, tps, ts):
        """El motor dice cuánto lleva leído: «Leyendo tu mensaje… 40 s · 45 % · queda ~1 min»."""
        if self.r_start is not None or self.text or total < 200:      # lecturas cortas: no hace falta
            return
        self._read = (int(done), int(total), float(tps or 0), ts)
        self.act.extra = self._read_text(time.time())
        self.act.tick(time.time())

    def _read_text(self, now):
        done, total, tps, ts = self._read
        if tps > 0:                               # entre aviso y aviso (llegan por tandas) se estima con la velocidad medida
            done = min(total, done + tps * max(0.0, now - ts))
        pct = int(min(99, 100.0 * done / max(1, total)))
        left = (total - done) / tps if tps > 0 else 0
        if pct <= 0 and not left:
            return tr("%s tokens") % i18n.number(total, 0)
        return "%d %%" % pct + ((" · " + tr("queda ~%s") % CV.fmt_secs(left if left < 60 else round(left / 60.0) * 60)) if left >= 5 else "")

    def quiet(self, tokens, secs, ts, api=False):
        """El modelo sigue escribiendo pero no llega texto, pensamiento ni acción: que se vea que trabaja y cuánto lleva."""
        if self.q_start is None:
            self.q_start = ts - secs
            self.quiet_line.show()
            self.quiet_line.run((tr("El servicio prepara la respuesta: piensa sin mostrarlo y entrega cada acción de una vez") if api else
                                 tr("El modelo sigue escribiendo, pero aún no llega nada que mostrar"),), self.q_start, "est_info",
                                live=ts > time.time() - 8)
            self.quiet_line.setToolTip(tr("Los modelos por API no envían su razonamiento ni las acciones a medio escribir, así que pueden "
                                          "pasar minutos sin que llegue nada. Si la petición se queda colgada, Jayth la corta y le pide continuar.")
                                       if api else
                                       tr("El motor confirma que el modelo sigue generando. Si no produce nada, Jayth lo interrumpe y le pide continuar."))
        self.quiet_line.t_start = self.q_start = ts - secs     # el tiempo que lleva callado lo dice el vigilante
        self.quiet_line.extra = (tr("%s tokens") % i18n.number(tokens, 0)) if tokens else ""
        self.quiet_line.tick(time.time())

    def _end_quiet(self):
        if self.q_start is not None:
            self.q_start = None
            self.quiet_line.done("")
            self.quiet_line.hide()

    def delta(self, kind, text, ts):
        self._end_quiet()
        if kind == "reasoning":
            if self.r_start is None:
                self.r_start = ts
                live = ts > time.time() - 5
                self.act.show()
                self.act.run(CV.think_phrases(self.kind), ts, "ia_controlador", live=live)
                self.act.set_expandable(True)
            self.reasoning += text
            if self.has("think_fold") and self.think_fold.isVisible():
                self.think_view.append(text)
            elif self.act.live:
                self._peek()
        else:
            self._end_think(ts)
            if self.r_start is None:
                self.act.hide()                     # empezó a escribir sin pensar: fuera la línea de espera
            self.text += text
            self.body.show()
            # el Markdown se vuelve a dibujar como mucho cada 90 ms: con modelos rapidos llegan decenas de trozos por segundo
            if not getattr(self, "_render_t", None):
                self._render_t = QTimer(self, singleShot=True, interval=90, timeout=lambda: self.body.setText(self.text))
            if not self._render_t.isActive():
                self._render_t.start()

    def _peek(self):
        """La última frase que está pensando, en una línea tenue (para ver que avanza sin desplegar nada)."""
        tail = self.reasoning[-400:].replace("\r", "")
        lines = [l.strip() for l in tail.split("\n") if l.strip()]
        last = lines[-1] if lines else ""
        if tail and not tail[-1].isspace() and tail[-1] not in ".,;:!?)…»\"'。，、！？" and " " in last:
            last = last.rsplit(" ", 1)[0]         # la palabra que aún se está escribiendo no se enseña a medias
        if len(last) > 160:
            cut = last[-159:]
            last = "…" + (cut.split(" ", 1)[1] if " " in cut else cut)    # ni la primera, cortada por delante
        self.peek.setText(last)
        self.peek.setVisible(bool(last))

    def toggle_think(self):
        on = not self.think_fold.isVisible()
        if on:
            self.think_view.setText(self.reasoning)
        self.think_fold.setVisible(on)
        self.act.set_open(on)
        self.peek.setVisible(False if on else (self.act.live and bool(self.peek.text())))

    def preparing(self, name, chars, ts):
        """El modelo está escribiendo una acción (el contenido de un archivo, un comando…): cuál y cuánto lleva."""
        self._end_quiet()
        self._end_think(ts)
        if self.r_start is None:
            self.act.hide()                      # no está leyendo: ya escribe
        if self.p_start is None:
            self.p_start = ts
            self.prep.show()
            self.prep.run((about_to(name),), ts, CV.tool_icon(name), live=ts > time.time() - 5)
        else:
            self.prep.phrases = (about_to(name),)
        self.prep.extra = i18n.size(chars) if chars >= 400 else ""
        self.prep.tick(time.time())

    def halt_prep(self):
        if self.p_start is not None:
            self.prep.done("")
            self.prep.hide()

    def _end_think(self, ts):
        if self.r_start and not self.r_end:
            self.r_end = ts
            self.act.done(self._thought_label())
            self.peek.hide()

    def _thought_label(self):
        return CV.thought_for(self.r_end - self.r_start) + (tr(" · resumen") if getattr(self, "think_summary", False) else "")

    def mark_summary(self):
        """Claude muestra un resumen de lo que pensó (no el razonamiento entero): se dice junto a «Pensó durante…»."""
        if getattr(self, "think_summary", False):
            return
        self.think_summary = True
        if self.r_start and self.r_end:
            self.act.done(self._thought_label())
        try:
            self.act.setToolTip(tr("El servicio muestra un resumen de lo que pensó el modelo, no su razonamiento completo."))
        except Exception:
            pass

    def finish(self, text, ts):
        self._end_think(ts)
        self._end_quiet()
        self.halt_prep()
        if self.r_start is None:
            self.act.done("")
            self.act.hide()
        if getattr(self, "_render_t", None):
            self._render_t.stop()
        if not text and self.text:
            self.body.setText(self.text)            # ultimo trozo pendiente de dibujar
        if text:
            self.text = text
            self.body.setText(text)
            self.body.show()

    def empty(self):
        return not self.text and self.r_start is None

    def thought_only(self):
        """Solo pensó (sin escribir nada): su «Pensó 4 s ›» puede ir dentro de las acciones que siguen."""
        return not (self.text or "").strip() and self.r_start is not None and getattr(self, "gallery", None) is None

    def add_extra(self, w):
        """Algo bajo la respuesta y sobre sus botones (el resumen de los cambios)."""
        self.layout().insertWidget(self._above_actions(), w)
        return w

    def add_gallery(self, paths_):
        """Debajo de la respuesta final: miniaturas de lo que el agente capturó o generó en esta respuesta (cómo quedó)."""
        paths_ = [p for p in paths_ if os.path.isfile(p)]
        if not paths_ or getattr(self, "gallery", None) is not None:
            return
        self.gallery = QWidget()
        fl = FlowLayout(self.gallery, spacing=8)
        for p in paths_:
            fl.addWidget(Preview(p, 340 if len(paths_) == 1 else 220, 210 if len(paths_) == 1 else 140))
        self.layout().insertWidget(self._above_actions(), self.gallery)

    def copy(self):
        QGuiApplication.clipboard().setText(self.text)
        self.b_copy.setIcon(icon("ui_check", C["ok"], 15))
        QTimer.singleShot(1200, self.b_copy, lambda: self.b_copy.setIcon(icon("acc_copiar", C["mut"], 15)))

    SPEAK_ICON = 15

    def speak_tip(self):
        return tr("Leer en voz alta")

    def speak(self):
        """Lee esta respuesta en voz alta; si ya se está leyendo, la detiene."""
        speak_toggle(self, self.text)

    def report(self):
        excerpt = self.text if len(self.text) < 1500 else self.text[:1500] + "…"
        run_dialog(FeedbackDialog(self.window(), "error", tr("Respuesta con problemas:\n\n> %s\n\nQué esperaba: ") % excerpt.replace("\n", "\n> ")))


class UserMessage(QWidget):
    """Mensaje del usuario: la burbuja y, al pasar el ratón, sus acciones (copiar, editar y reenviar, reintentar, volver a
    este punto, nueva conversación desde aquí), como en los agentes de escritorio actuales."""

    def __init__(self, ev, compact=False, panel=None):
        super().__init__()
        self.ev, self.panel = ev, panel
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(0)
        self.v.addWidget(user_bubble(ev, compact))
        self.editor = None
        self.actions = QWidget()
        ah = QHBoxLayout(self.actions)
        ah.setContentsMargins(0, 0, 0, 0)
        ah.setSpacing(2)
        ah.addStretch(1)
        self.b_copy = tbtn("acc_copiar", tr("Copiar mensaje"), self.copy, size=14)
        self.b_edit = tbtn("acc_renombrar", tr("Editar y volver a enviar"), self.start_edit, size=14)
        self.b_retry = tbtn("acc_refrescar", tr("Reintentar desde aquí"), lambda: self.panel.retry_from(self.ev["i"]), size=14)
        self.b_more = tbtn("ui_menu_horizontal", tr("Más acciones"), self.more, size=14)
        for b in (self.b_copy, self.b_edit, self.b_retry, self.b_more):
            ah.addWidget(b)
        self.fx = QGraphicsOpacityEffect(self.actions)
        self.fx.setOpacity(0.0)                       # aparecen al pasar el ratón (el hueco se reserva: nada salta)
        self.actions.setGraphicsEffect(self.fx)
        self.v.addWidget(self.actions)
        if panel is None or "i" not in ev:
            self.actions.hide()

    def enterEvent(self, e):
        self.fx.setOpacity(1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        if not getattr(self, "_menu_open", False):
            self.fx.setOpacity(0.0)
        super().leaveEvent(e)

    def copy(self):
        QGuiApplication.clipboard().setText(self.ev.get("text") or "")
        self.b_copy.setIcon(icon("ui_check", C["ok"], 14))
        QTimer.singleShot(1200, self.b_copy, lambda: self.b_copy.setIcon(icon("acc_copiar", C["mut"], 14)))

    def more(self):
        m = QMenu(self)
        m.addAction(icon("acc_refrescar"), tr("Volver a este punto"), lambda: self.panel.rewind_to(self.ev["i"]))
        m.addAction(icon("acc_nuevo"), tr("Nueva conversación desde aquí"), lambda: self.panel.fork_from(self.ev["i"]))
        self._menu_open = True
        m.exec(self.b_more.mapToGlobal(self.b_more.rect().bottomLeft()))
        self._menu_open = False
        if not self.underMouse():
            self.fx.setOpacity(0.0)

    def start_edit(self):
        if not self.panel.can_rewind():
            return
        if self.editor is None:
            self.editor = QFrame()
            self.editor.setObjectName("composerBox")
            ev = QVBoxLayout(self.editor)
            ev.setContentsMargins(12, 10, 10, 8)
            self.edit = QPlainTextEdit(self.ev.get("text") or "")
            self.edit.setFrameShape(QFrame.NoFrame)
            lines = (self.ev.get("text") or "").count("\n") + 1
            self.edit.setFixedHeight(min(240, max(64, 22 * lines + 18)))
            ev.addWidget(self.edit)
            r = QHBoxLayout()
            hint = lbl(tr("Se quitará lo que vino después de este mensaje."), "faint")
            r.addWidget(hint, 1)
            r.addWidget(btn(tr("Cancelar"), cb=self.cancel_edit))
            r.addWidget(btn(tr("Enviar"), "primary", self.submit_edit))
            ev.addLayout(r)
            QShortcut(QKeySequence("Ctrl+Return"), self.edit, activated=self.submit_edit)
            QShortcut(QKeySequence("Escape"), self.edit, activated=self.cancel_edit)
            self.v.insertWidget(1, self.editor)
        self.edit.setPlainText(self.ev.get("text") or "")
        self.v.itemAt(0).widget().hide()
        self.actions.hide()
        self.editor.show()
        self.edit.setFocus()
        self.edit.moveCursor(QTextCursor.End)

    def cancel_edit(self):
        if self.editor is not None:
            self.editor.hide()
        self.v.itemAt(0).widget().show()
        self.actions.show()

    def submit_edit(self):
        text = self.edit.toPlainText().strip()
        if text:
            self.panel.edit_from(self.ev["i"], text)


def user_bubble(ev, compact=False):
    wrap = QWidget()
    h = QHBoxLayout(wrap)
    h.setContentsMargins(0, 6, 0, 2)
    h.addStretch(1)
    box = QFrame()
    box.setObjectName("userBubble")
    box.setMaximumWidth(380 if compact else 560)
    v = QVBoxLayout(box)
    v.setContentsMargins(14, 9, 14, 9)
    for n in ev.get("images") or []:
        v.addWidget(ImageLabel(os.path.join(paths.IMG_DIR, n), 240, 160))
    for fname in ev.get("files") or []:
        fl = QHBoxLayout()
        fl.addWidget(pix_label("acc_nuevo", C["acc"], 14), 0, Qt.AlignTop)
        fv = TextView(fname, "plain", color=C["mut"])
        fv.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        fl.addWidget(fv, 1)
        v.addLayout(fl)
    t = TextView(ev["text"], "plain", size="10.5pt")
    t.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)     # la burbuja se ajusta al texto y se parte si no cabe
    # un mensaje muy largo se muestra plegado: difuminado abajo y flecha para desplegarlo
    fold = Collapsible(t, limit=200, fade=C["panel2"], slack=50)
    fold.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
    v.addWidget(fold)
    box.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)   # tan ancha como su texto; si no cabe, se estrecha
    h.addWidget(box)
    return wrap


class PlanPanel(QFrame):
    """Lista de tareas que mantiene el agente (update_plan), fija sobre el cuadro de mensaje."""

    def __init__(self):
        super().__init__()
        self.setObjectName("planBox")
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 8, 12, 8)
        v.setSpacing(4)
        head = Clickable()
        head.setCursor(Qt.PointingHandCursor)
        hh = QHBoxLayout(head)
        hh.setContentsMargins(0, 0, 0, 0)
        self.ico = pix_label("ui_check", C["acc"], 14)       # ✓ solo con todo hecho; mientras tanto, el de lista
        hh.addWidget(self.ico)
        self.title = QLabel()
        self.title.setStyleSheet("font-weight:600")
        hh.addWidget(self.title, 1)
        self.chev = QLabel()
        self.chev.setPixmap(pix("ui_chevron_abajo", C["faint"], 10))     # la misma flecha que el resto de plegables
        hh.addWidget(self.chev)
        head.clicked.connect(self.toggle)
        v.addWidget(head)
        self.body = QWidget()
        self.bl = QVBoxLayout(self.body)
        self.bl.setContentsMargins(22, 2, 0, 2)
        self.bl.setSpacing(3)
        v.addWidget(self.body)
        self.done = 0                                        # tareas tachadas
        self.hide()

    def toggle(self):
        self.body.setVisible(self.body.isHidden())
        self.chev.setPixmap(pix("ui_chevron_derecha" if self.body.isHidden() else "ui_chevron_abajo", C["faint"], 10))

    def rest(self, fold):
        """El turno terminó: aquí ya no gira nada (el modelo puede acabar sin tachar la última tarea) y, si dio su respuesta, el
        plan queda recogido; si se detuvo a medias, a la vista."""
        for sp in self.body.findChildren(Spinner):
            sp.stop()
        if fold and not self.done:                  # respondió sin tachar ninguna: «0 de 3» parecería que no hizo nada
            self.title.setText(tr("Plan"))
        if fold and not self.body.isHidden():
            self.toggle()

    def set_items(self, items, live=True):
        while self.bl.count():
            it = self.bl.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if not items:
            return self.hide()
        done = self.done = sum(1 for i in items if i.get("status") == "completed")
        self.title.setText(tr("Plan · %d de %d") % (done, len(items)))
        self.ico.setPixmap(pix("ui_check" if done == len(items) else "uij_alinear_izq", C["acc"], 14))
        for i in items:
            st = i.get("status", "pending")
            row = QWidget()
            r = QHBoxLayout(row)
            r.setContentsMargins(0, 0, 0, 0)
            if st == "in_progress":
                sp = Spinner(size=12)
                if live:
                    sp.start()
                r.addWidget(sp)
            else:
                r.addWidget(pix_label("ui_check", C["ok"], 12) if st == "completed" else QLabel("○"))
            esc = str(i.get("content", "")).replace("&", "&amp;").replace("<", "&lt;")
            style = "text-decoration: line-through;" if st == "completed" else "font-weight:600;" if st == "in_progress" else ""
            t = TextView("<span style='%s'>%s</span>" % (style, esc), "html", color=C["faint"] if st == "completed" else C["tx"])
            r.addWidget(t, 1)
            self.bl.addWidget(row)
        self.show()
        self.body.setVisible(done < len(items))
        self.chev.setPixmap(pix("ui_chevron_abajo" if self.body.isVisible() else "ui_chevron_derecha", C["faint"], 10))


class QuestionCard(QFrame):
    """El agente pregunta (ask_user): opciones como botones y respuesta libre."""

    def __init__(self, ev, on_answer, live=True, on_typing=None):
        super().__init__()
        self.setObjectName("stepsBox")
        self.setProperty("pending", live)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)
        hh = QHBoxLayout()
        hh.addWidget(pix_label("ui_ayuda", C["acc"], 16), 0, Qt.AlignTop)
        hh.addWidget(TextView(ev["question"], "plain", size="10.5pt", bold=True), 1)
        v.addLayout(hh)
        self.inputs = QWidget()
        il = QVBoxLayout(self.inputs)
        il.setContentsMargins(24, 0, 0, 0)
        il.setSpacing(6)
        for o in ev.get("options") or []:
            b = OptionRow(o)
            b.clicked.connect(lambda _=False, o=o: self._send(o, on_answer))
            il.addWidget(b)
        r2 = QHBoxLayout()
        self.free = QLineEdit()
        self.free.setPlaceholderText(tr("Otra respuesta…"))
        self.free.returnPressed.connect(lambda: self.free.text().strip() and self._send(self.free.text().strip(), on_answer))
        if on_typing:
            self.free.textEdited.connect(lambda _: on_typing(self.id))
        r2.addWidget(self.free, 1)
        r2.addWidget(btn(tr("Responder"), "primary", lambda: self.free.text().strip() and self._send(self.free.text().strip(), on_answer)))
        il.addLayout(r2)
        if ev.get("timeout"):
            il.addWidget(TextView(tr("Si no respondes en %d minutos, %s sigue con lo que no depende de tu respuesta y te lo pregunta al final.")
                                  % (ev["timeout"], APP_NAME), "plain", color=C["mut"], size="9pt"))
        v.addWidget(self.inputs)
        self.answer_lbl = TextView("", "plain", color=C["mut"])
        self.answer_lbl.hide()
        v.addWidget(self.answer_lbl)
        self.inputs.setVisible(live)
        self.id = ev["id"]

    def _send(self, text, cb):
        self.inputs.setEnabled(False)
        cb(self.id, text)

    def answered(self, text, late=False):
        self.inputs.hide()
        self.setProperty("pending", False)
        restyle(self)
        self.answer_lbl.setText((tr("Tu respuesta: %s") % text) if text else tr("Sin respuesta a tiempo: el agente siguió con lo demás.") if late else tr("Sin respuesta"))
        self.answer_lbl.show()


class EmptyState(QWidget):
    def __init__(self, title, subtitle, suggestions, on_pick, compact=False):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 30 if compact else 70, 0, 0)
        v.setSpacing(14 if compact else 18)
        logo = QLabel()
        logo.setPixmap(theme.logo(44 if compact else 60))
        logo.setAlignment(Qt.AlignCenter)
        v.addWidget(logo)
        g = QLabel(title)
        g.setObjectName("greeting")
        if compact:
            g.setStyleSheet(theme.css("font-size:14pt"))
        g.setAlignment(Qt.AlignCenter)
        g.setWordWrap(True)
        v.addWidget(g)
        s = QLabel(subtitle)
        s.setObjectName("muted")
        s.setAlignment(Qt.AlignCenter)
        s.setWordWrap(True)
        v.addWidget(s)
        self.sub = s                                   # el chat lo cambia si cambias el modo de permisos
        self.by_mode = False
        grid = QGridLayout()
        grid.setSpacing(8)
        cols = 1 if compact else 2
        for i, (ico, text, order) in enumerate(suggestions):
            b = OptionRow(text, ico, name="suggestion")
            b.setMinimumHeight(42 if compact else 48)
            b.setToolTip("<p style='max-width:380px'>%s</p>" % html.escape(order))
            b.clicked.connect(lambda _=False, t=order: on_pick(t))
            grid.addWidget(b, i // cols, i % cols)
        for c in range(cols):
            grid.setColumnStretch(c, 1)
        v.addLayout(grid)


# ---------------------------------------------------------------- compositor
def local_files(mime):
    """Rutas locales de un arrastre o portapapeles (archivos del Explorador/Finder)."""
    if mime is None or not mime.hasUrls():
        return []
    return [os.path.normpath(u.toLocalFile()) for u in mime.urls() if u.isLocalFile() and u.toLocalFile()]


class ContextRing(QToolButton):
    """Memoria de la conversación que usa el modelo (su «contexto»), como un anillo que se va llenando junto al cuadro de
    texto: del color de acento con sitio de sobra, ámbar desde el 70 % (Jayth empieza a recortar) y rojo desde el 85 % (resume lo antiguo). Con un
    clic: cuánto ocupa, qué hará Jayth al llegar al tope y «Resumir ahora»."""
    TRIM, SUMMARY = A.Run.TRIM_AT, A.Run.SUMMARY_AT

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.used = self.max = 0
        self.setCursor(Qt.PointingHandCursor)
        self.setPopupMode(QToolButton.InstantPopup)
        self.setAccessibleName(tr("Memoria de la conversación"))
        self.setStyleSheet("QToolButton { border: none; background: transparent; border-radius: 16px; }"
                           "QToolButton:hover { background: %s; } QToolButton::menu-indicator { image: none; width: 0; }" % C["hover"])
        self.menu_ = QMenu(self)
        self.menu_.setToolTipsVisible(True)
        self.menu_.aboutToShow.connect(self._fill)
        self.setMenu(self.menu_)
        self.setFixedSize(32, 32)
        self.hide()

    def frac(self):
        return min(1.0, self.used / float(self.max)) if self.max else 0.0

    def color(self):
        f = self.frac()
        return C["acc"] if f < self.TRIM else C["warn"] if f < self.SUMMARY else C["bad"]

    def set_value(self, used, mx):
        self.used, self.max = max(0, int(used)), max(0, int(mx))
        self.setVisible(bool(self.max))
        if not self.max:
            return
        pct = int(round(100 * self.frac()))
        f = self.font()                               # el porcentaje siempre (antes, solo desde el 70 %), y entero con letra grande
        f.setPointSizeF(theme.fs(8.5))
        self.setFixedSize(max(60, 32 + QFontMetrics(f).horizontalAdvance("100 %")), 32)
        self.setToolTip(tr("Memoria de la conversación: %s de %s tokens (%d %%).\nCerca del tope, Jayth recorta y resume lo "
                           "antiguo para no perderlo. Pulsa para ver más.") % (self._k(self.used), self._k(self.max), pct)
                        + (("\n" + self.cost_text()) if self.cost_text() else ""))
        self.update()

    def cost_text(self):
        """Con un modelo por API: lo que lleva gastado esta conversación y cuánto de lo leído salió de la caché (lo que
        sale de la caché se cobra a una fracción). Se recalcula como mucho cada 5 s."""
        sid = getattr(self.panel, "sid", None)
        now = time.time()
        last = getattr(self, "_cost_at", None)
        if last is None or last[0] != sid or now - last[1] > 5:
            from . import consumo as U
            try:
                s = U.session_summary(sid)
            except Exception:
                s = None
            if s:
                from .providers import money
                self._cost = (tr("Esta conversación: %d peticiones") % s["n"]
                              + ((" · ≈ " + money(s["usd"])) if s["usd"] is not None else "")
                              + (tr(" · %d %% leído de la caché") % round(s["cache"])))
            else:
                self._cost = ""
            self._cost_at = (sid, now)
        return self._cost

    @staticmethod
    def _k(n):
        return ("%sk" % i18n.number(n / 1000.0)) if n >= 1000 else str(n)

    def _fill(self):
        m = self.menu_
        m.clear()
        pct = int(round(100 * self.frac()))
        a = m.addAction(tr("Memoria de la conversación: %s de %s tokens (%d %%)") % (self._k(self.used), self._k(self.max), pct))
        a.setEnabled(False)
        self._cost_at = (None, 0)
        if self.cost_text():                             # con un modelo por API: lo gastado y cuánto salió de la caché
            c = m.addAction(self.cost_text())
            c.setEnabled(False)
        left = self.SUMMARY - self.frac()
        info = (tr("Va sobrada: queda mucho antes del tope.") if self.frac() < 0.5 else
                tr("Al llegar al %d %%, Jayth recortará las salidas antiguas de las herramientas y, si no basta, resumirá lo "
                   "antiguo.") % int(100 * self.TRIM) if self.frac() < self.TRIM else
                tr("Casi llena: en el próximo paso Jayth resumirá lo antiguo para no perderlo.") if left > 0 else
                tr("Llena: Jayth resume lo antiguo en el próximo paso. También puedes resumir ahora."))
        b = m.addAction(info)
        b.setEnabled(False)
        m.addSeparator()
        busy = self.panel.busy
        r = m.addAction(icon("ia_memoria", C["mut"]), tr("Resumir ahora"), self.panel.compact_now)
        r.setEnabled(not busy)
        r.setToolTip(tr("El modelo resume lo antiguo de esta conversación y libera memoria (lo reciente se queda tal cual).")
                     if not busy else tr("Espera a que termine lo que está haciendo."))
        m.addAction(icon("acc_nuevo", C["mut"]), tr("Empezar una conversación nueva"), self.panel.main.new_conversation)

    def paintEvent(self, e):
        super().paintEvent(e)
        from PySide6.QtGui import QPainter, QPen, QColor
        from PySide6.QtCore import QRectF
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(7, 7, 18, 18)
        track = QColor(C["faint"])
        track.setAlphaF(0.45)
        p.setPen(QPen(track, 2.2))
        p.drawEllipse(r)
        f = self.frac()
        if f > 0:
            fill = QColor(self.color())                 # el «quesito» de dentro: se lee como un medidor, no como «cargando»
            fill.setAlphaF(0.30)
            p.setPen(Qt.NoPen)
            p.setBrush(fill)
            p.drawPie(r.adjusted(3, 3, -3, -3), 90 * 16, -max(8, int(f * 360 * 16)))
            p.setBrush(Qt.NoBrush)
            pen = QPen(QColor(self.color()), 2.6)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(r, 90 * 16, -max(8, int(f * 360 * 16)))
        if self.width() > 40:
            font = p.font()
            font.setPointSizeF(theme.fs(8.5))
            p.setFont(font)
            p.setPen(QColor(self.color()))
            p.drawText(QRectF(29, 0, self.width() - 30, self.height()), Qt.AlignVCenter | Qt.AlignLeft, "%d %%" % int(round(100 * f)))
        p.end()


class ComposerEdit(QPlainTextEdit):
    submit = Signal()
    pasted_image = Signal(QImage)
    pasted_files = Signal(list)
    focus = Signal(bool)

    def __init__(self):
        super().__init__()
        self.setObjectName("composerEdit")
        self.setPlaceholderText(tr("Escribe un mensaje…"))
        self.textChanged.connect(self._grow)
        self._grow()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.FontChange, QEvent.StyleChange):      # otra letra: el cuadro de una línea también cambia de alto
            self._grow()

    def _grow(self):
        n = int(self.document().size().height())
        lines = max(1, min(9, n))
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded if n > 9 else Qt.ScrollBarAlwaysOff)
        self.setFixedHeight(lines * self.fontMetrics().lineSpacing() + 14)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not (e.modifiers() & Qt.ShiftModifier):
            self.submit.emit()
            return
        super().keyPressEvent(e)

    def insertFromMimeData(self, src):
        files = local_files(src)
        if files:                            # archivos copiados en el Explorador (Ctrl+V) o soltados aqui
            self.pasted_files.emit(files)
            return
        if src.hasImage():
            img = src.imageData()
            if isinstance(img, QImage) and not img.isNull():
                self.pasted_image.emit(img)
                return
        super().insertFromMimeData(src)

    def canInsertFromMimeData(self, src):
        return bool(local_files(src)) or src.hasImage() or super().canInsertFromMimeData(src)

    def focusInEvent(self, e):
        self.focus.emit(True)
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self.focus.emit(False)
        super().focusOutEvent(e)
