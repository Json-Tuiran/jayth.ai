# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Ventana de Ajustes con secciones (los cambios se guardan al instante)."""
import os, re, json, time, threading, webbrowser, urllib.request, datetime
from PySide6.QtCore import Qt, QTimer, QSize, QLocale, QEvent
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import (QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QStackedWidget, QScrollArea, QCheckBox, QSpinBox, QDoubleSpinBox, QComboBox, QLineEdit,
                               QPlainTextEdit, QFrame, QFileDialog, QMessageBox, QGridLayout, QApplication)
from . import APP_NAME, __version__, core, paths, osys, i18n, hardware as HW, agent as A, tools as T
from .i18n import tr
from . import theme
from .theme import C, icon, pix
from .wizard import open_wizard, ModelsDialog, btn, lbl, browse_row, run_bg, ok_to_cut, where_runs, where_url
from .widgets import Switch, ElideCombo, Columns, SettingRow, buttons, name_with_help, narrow, run_dialog
import shutil
from html import escape as html_escape


def short_paths(text):
    """C:\\Users\\…\\carpeta\\archivo.py -> …\\archivo.py (los errores se leen mejor; la ruta completa va en el tooltip)."""
    return re.sub(r"[A-Za-z]:\\[^\s'\"]+", lambda m: "…\\" + m.group(0).replace("\\\\", "\\").rstrip("\\").split("\\")[-1], text or "")

# Conectores MCP conocidos: rellenan el formulario (el usuario revisa y pulsa «Añadir y probar»)
MCP_TEMPLATES = [
    {"label": tr("Archivos de una carpeta"), "name": tr("Archivos"), "command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "{carpeta}"],
     "note": tr("Da acceso a la carpeta indicada (puedes cambiarla en los argumentos). Necesita Node.js.")},
    {"label": tr("Memoria (grafo de conocimiento)"), "name": tr("Memoria"), "command": "npx", "args": ["-y", "@modelcontextprotocol/server-memory"],
     "note": tr("El agente guarda y consulta datos entre conversaciones. Necesita Node.js.")},
    {"label": tr("Navegador web (Playwright)"), "name": tr("Navegador"), "command": "npx", "args": ["-y", "@playwright/mcp@latest"],
     "note": tr("El agente abre y maneja un navegador real. Necesita Node.js.")},
    {"label": tr("Pensamiento paso a paso"), "name": tr("Pensamiento"), "command": "npx", "args": ["-y", "@modelcontextprotocol/server-sequential-thinking"],
     "note": tr("Ayuda a los modelos pequeños a razonar problemas largos. Necesita Node.js.")},
    {"label": tr("Git (historial de un repositorio)"), "name": "Git", "command": "uvx", "args": ["mcp-server-git", "--repository", "{carpeta}"],
     "note": tr("Consulta el historial y los cambios de un repositorio. Necesita uv.")},
    {"label": tr("Leer páginas web (Fetch)"), "name": "Fetch", "command": "uvx", "args": ["mcp-server-fetch"],
     "note": tr("Descarga páginas web convertidas a texto. Necesita uv.")},
    {"label": tr("GitHub (remoto)"), "name": "GitHub", "url": "https://api.githubcopilot.com/mcp/",
     "note": tr("Pega abajo un token personal de GitHub (github.com/settings/tokens).")},
]

REPO = "Json-Tuiran/jayth.ai"
NO_WINDOW = osys.NO_WINDOW
SYSTEM = "Windows" if osys.WIN else ("macOS" if osys.MAC else "Linux")
FILE_MANAGER = tr("el Explorador") if osys.WIN else (tr("el Finder") if osys.MAC else tr("el gestor de archivos"))

LANGS = [(tr("Automático (el idioma de tu mensaje)"), "auto"), ("Español", "es"), ("English", "en"), ("Português", "pt"), ("Français", "fr"),
         ("Deutsch", "de"), ("Italiano", "it"), ("日本語", "ja"), ("中文", "zh")]
SHORTCUTS = [("Ctrl+N", tr("Nueva conversación")), ("Ctrl+K", tr("Buscar en tus conversaciones")),
             ("Ctrl+F", tr("Buscar en esta conversación o en el archivo abierto")), ("Ctrl+,", tr("Ajustes")),
             ("Ctrl+1 / Ctrl+2", tr("Cambiar entre Chat y Code")),
             ("Ctrl+Shift+S", tr("Mostrar u ocultar la barra lateral")), ("Enter / Shift+Enter", tr("Enviar / nueva línea")),
             ("Ctrl+V", tr("Pegar una imagen en el mensaje")), ("Ctrl+S", tr("Guardar el archivo (Code)")), ("Ctrl+W", tr("Cerrar la pestaña (Code)")),
             ("Ctrl+`", tr("Mostrar u ocultar la terminal (Code)")), ("Ctrl+B", tr("Mostrar u ocultar el explorador de archivos (Code)")),
             ("Ctrl+L", tr("Mostrar u ocultar el panel del agente (Code)")), ("Ctrl+Shift+M", tr("Modo enfoque: solo el editor (Code)")),
             (tr("Doble clic en un divisor"), tr("Plegar o recuperar el panel de al lado")), ("Esc", tr("Cerrar el buscador")),
             (tr("Ratón a la esquina superior izquierda"), tr("Detener al instante el control del ratón"))]


# nombres de las teclas en los atajos, como los escribe cada idioma en Windows y Linux (en macOS los pone Qt: ⌘ ⇧ ⏎)
KEY_NAMES = {"de": {"Ctrl": "Strg", "Shift": "Umschalt", "Enter": "Eingabe"},
             "fr": {"Shift": "Maj", "Enter": "Entrée", "Esc": "Échap"},
             "it": {"Shift": "Maiusc", "Enter": "Invio"}}


def keys_text(k):
    """«Ctrl+Shift+S» como se escribe en el idioma de la interfaz (Strg+Umschalt+S en alemán; ⌘⇧S en macOS).
    Lo que no es un atajo («Doble clic en un divisor») se deja tal cual."""
    out = []
    for part in k.split(" / "):
        if osys.MAC:
            from PySide6.QtGui import QKeySequence
            s = QKeySequence(part, QKeySequence.PortableText)
            if not s.isEmpty() and s.toString(QKeySequence.PortableText) == part:
                part = s.toString(QKeySequence.NativeText)
        else:
            names = KEY_NAMES.get(i18n.LANG, {})
            part = "+".join(names.get(x, x) for x in part.split("+"))
        out.append(part)
    return " / ".join(out)


# ---------------------------------------------------------------- acciones del sistema
def set_autostart(on):
    """Inicio con el sistema: carpeta Inicio (Windows), LaunchAgent (macOS) o ~/.config/autostart (Linux)."""
    osys.set_autostart(on, APP_NAME)


def export_conversations(folder):
    n = 0
    for s in core.sorted_sessions():
        lines = ["# " + s.title, "", "_%s_" % datetime.datetime.fromtimestamp(s.created).strftime("%Y-%m-%d %H:%M"), ""]
        for e in s.events:
            if e["t"] == "user":
                lines += [tr("## Tú"), "", e.get("text", ""), ""]
            elif e["t"] == "assistant_end" and e.get("text"):
                lines += ["## " + APP_NAME, "", e["text"], ""]
            elif e["t"] == "tool_call":
                lines += [tr("> Acción: `%s` %s") % (e["name"], json.dumps(e.get("args", {}), ensure_ascii=False)[:300]), ""]
        name = re.sub(r'[<>:"/\\|?*]+', "_", s.title)[:60] or s.id
        with open(os.path.join(folder, "%s - %s.md" % (datetime.datetime.fromtimestamp(s.created).strftime("%Y%m%d"), name)), "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        n += 1
    return n


def unused_images():
    used = set()
    for s in list(core.SESSIONS.values()):
        for e in list(s.events):
            used.update(e.get("images") or [])
            if e.get("image"):
                used.add(e["image"])
    return [os.path.join(paths.IMG_DIR, f) for f in os.listdir(paths.IMG_DIR) if f not in used]


def local_commit():
    head = os.path.join(paths.APP_DIR, ".git", "HEAD")
    try:
        ref = open(head).read().strip()
        if ref.startswith("ref:"):
            return open(os.path.join(paths.APP_DIR, ".git", ref[5:].strip())).read().strip()
        return ref
    except OSError:
        return ""


# ---------------------------------------------------------------- dialogo
# una frase bajo el título de cada página (por su nombre interno)
SUBTITLES = {
    "General": tr("Idioma, aspecto de la ventana y cómo se abre %s.") % APP_NAME,
    "Personalización": tr("Cómo te llama, cómo responde y lo que recuerda de ti."),
    "Voz": tr("Con qué voz lee las respuestas, tus propias voces y el dictado."),
    "Modelos": tr("El modelo que usa el agente y de dónde lo obtiene."),
    "Generación": tr("Cómo escribe el modelo: cuánto piensa, cuánta creatividad y qué longitud."),
    "Rendimiento": tr("Velocidad y memoria del motor en este equipo."),
    "Agente y permisos": tr("Qué puede hacer el agente sin preguntarte y hasta dónde llega."),
    "Herramientas": tr("Internet, control del ordenador, búsqueda web y conectores con otros servicios."),
    "Imágenes": tr("Imágenes creadas en tu propio equipo, sin internet."),
    "Música": tr("Canciones y música de fondo creadas en tu propio equipo, sin internet."),
    "Conocimiento": tr("Carpetas en las que el agente busca por significado: tus notas, documentos y proyectos."),
    "Datos y privacidad": tr("Dónde se guarda todo y cómo exportarlo o borrarlo."),
    "Registro del modelo": tr("Lo que escribe el motor al trabajar, para diagnosticar problemas."),
    "Atajos de teclado": tr("Combinaciones de teclas de %s.") % APP_NAME,
    "Actualizaciones": tr("%s, sus motores y sus modelos: versiones nuevas, cómo se instalan y qué pasa con las anteriores.") % APP_NAME,
    "Acerca de": tr("Versión, licencia y comentarios."),
}


def _hidden(w):
    """¿Se escondió a propósito? (Un control recién creado también dice estar oculto hasta que se enseña la ventana.)"""
    return w.isHidden() and w.testAttribute(Qt.WA_WState_ExplicitShowHide)


class _Card(QFrame):
    """La tarjeta de una sección: una línea fina entre las filas que se ven. Lo que se esconde no deja hueco ni línea, y sin nada
    a la vista tampoco se ve la tarjeta ni su título (las filas de Azure sin elegir dejaban una barra gruesa vacía)."""

    def __init__(self, title=()):
        super().__init__()
        self.setObjectName("setCard")
        self.title, self.rows = title, []
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(16, 4, 16, 4)
        self.v.setSpacing(0)

    def add(self, row, inside=None):
        """row: la fila; inside: lo que lleva dentro, si es ese el que se esconde y se enseña."""
        sep = None
        if self.rows:
            sep = QFrame()
            sep.setObjectName("setSep")
            self.v.addWidget(sep)
        self.v.addWidget(row)
        self.rows.append((row, inside or row, sep))
        (inside or row).installEventFilter(self)
        self.sync()

    def eventFilter(self, o, e):
        if e.type() in (QEvent.ShowToParent, QEvent.HideToParent):
            self.sync()
        return False

    def sync(self):
        seen = False
        for row, inside, sep in self.rows:
            on = not _hidden(inside)
            if row is not inside:
                row.setVisible(on)
            if sep is not None:
                sep.setVisible(on and seen)
            seen = seen or on
        if self.parent() is not None:
            for w in (self,) + tuple(self.title):
                if _hidden(w) == seen:
                    w.setVisible(seen)


class Page:
    """Contenido de una página de Ajustes. Ofrece lo que usan las páginas de un QVBoxLayout (addWidget, addLayout,
    addSpacing, addStretch), pero lo agrupa: lo que se añade va a la tarjeta de la sección en curso, con una línea fina
    entre filas; section() cierra la tarjeta y pone el título de la siguiente."""

    def __init__(self, layout):
        self.root = layout
        self.card, self.title = None, ()

    def section(self, text, help=""):
        """help: la explicación, recogida tras un «?» junto al título."""
        t = QLabel(text)
        t.setObjectName("setSection")
        head = QWidget()
        hv = QVBoxLayout(head)
        hv.setContentsMargins(0, 12, 0, 2)
        hv.setSpacing(2)
        if help:
            h = QLabel(help)
            h.setObjectName("setHelp")
            h.setWordWrap(True)
            h.setContentsMargins(8, 0, 8, 2)
            hv.addLayout(name_with_help(t, h))
            hv.addWidget(h)
        else:
            hv.addWidget(t)
        self.root.addWidget(head)
        self.card, self.title = None, (head,)

    def _next(self, row, inside=None):
        if self.card is None:
            self.card = _Card(self.title)
            self.root.addWidget(self.card)
        self.card.add(row, inside)

    def addWidget(self, w, *a):
        if w.objectName() == "noteBox" and self.card is None:          # un recuadro propio al empezar: él es la tarjeta
            w.setObjectName("setCard")
            self.root.addWidget(w, *a)
            return
        if w.property("setRow"):
            return self._next(w)
        holder = QWidget()                                       # el resto, con el mismo aire que una fila
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 10, 0, 10)
        hl.addWidget(w, *a)
        self._next(holder, w)

    def addLayout(self, lay, *a):
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 10, 0, 10)
        hl.addLayout(lay, *a)
        self._next(holder)

    def addSpacing(self, n):
        (self.card.v if self.card is not None else self.root).addSpacing(n)

    def addStretch(self, n=0):
        self.root.addStretch(n)


_Row = SettingRow                       # (la usan también los paneles de voz y de actualizaciones)


def leaves(cfg):
    """Qué viaja fuera de este equipo con los ajustes de ahora: [(icono, color, frase)]. La página de privacidad aseguraba que
    las conversaciones no salían nunca, también usando un modelo por API."""
    where, who = where_runs(cfg)
    out = [{"aqui": ("ui_check", "ok", tr("Tus conversaciones no salen: el modelo funciona en este equipo.")),
            "red": ("herr_espacio_mundo", "warn", tr("Tus mensajes y lo que el agente lea van a otro equipo de tu red (%s), donde está el modelo.") % who),
            "internet": ("herr_espacio_mundo", "warn", tr("Tus mensajes y lo que el agente lea van a %s, que es quien responde. Con un modelo en tu "
                                                          "equipo no saldrían.") % who)}[where]]
    on = [s["name"] for s in cfg.get("mcp_servers") or [] if s.get("enabled", True) and s.get("name")]
    if on:
        out.append(("hub_conectar", "mut", tr("A tus conectores (%s) les llega lo que el agente les pida.") % (", ".join(on[:6]) + ("…" if len(on) > 6 else ""))))
    from . import voice
    eng = voice.choice(cfg)[0]
    api = where_url(cfg.get("tts_api_url") or "")[0] if cfg.get("tts_api_url") else ""
    if (eng == "azure" and cfg.get("azure_speech_key")) or (eng == "api" and api in ("red", "internet")):
        out.append(("voz_altavoz", "mut", tr("Al leer en voz alta, el texto va a %s.") % ("Azure" if eng == "azure" else where_url(cfg["tts_api_url"])[1])))
    if cfg.get("web_access", True):
        out.append(("acc_buscar", "mut", tr("Las búsquedas y las páginas que abra el agente, como en un navegador.")))
    out.append(("acc_descargar", "mut", tr("Descargas y avisos de versiones nuevas: no llevan nada tuyo.")))
    return out


class SettingsDialog(QDialog):
    def __init__(self, parent=None, page="General"):
        super().__init__(parent)
        self.setWindowTitle(tr("Ajustes"))
        self.setObjectName("settings")
        self.resize(1000, 700)
        self.before = core.SET.snapshot()
        self.timers = {}
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        side = QWidget()
        side.setObjectName("setSide")
        side.setAttribute(Qt.WA_StyledBackground, True)
        side.setFixedWidth(224)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(12, 18, 12, 12)
        t = QLabel(tr("Ajustes"))
        t.setObjectName("h1")
        t.setContentsMargins(8, 0, 0, 0)
        sv.addWidget(t)
        sv.addSpacing(10)
        # buscar un ajuste: 13 páginas y unas 70 opciones; filtra por el nombre y la explicación de cada una
        self.find = QLineEdit()
        self.find.setObjectName("search")
        self.find.setPlaceholderText(tr("Buscar ajuste"))
        self.find.setClearButtonEnabled(True)
        self.find.textChanged.connect(self._search)
        self.find.returnPressed.connect(self._search_next)
        sv.addWidget(self.find)
        sv.addSpacing(6)
        self._marked = []
        self.nav = QListWidget()
        self.nav.setObjectName("setNav")
        self.nav.setAccessibleName(tr("Secciones de Ajustes"))
        self.nav.setIconSize(QSize(17, 17))
        sv.addWidget(self.nav, 1)
        root.addWidget(side)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(0)
        self.banner = QFrame()
        self.banner.setObjectName("banner")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(12, 6, 8, 6)
        bl.addWidget(QLabel(tr("Algunos cambios se aplican al reiniciar el modelo.")), 1)
        bl.addWidget(btn(tr("Reiniciar modelo"), "primary", self._restart_llm))
        self.banner.hide()
        bw = QWidget()
        bwl = QHBoxLayout(bw)
        bwl.setContentsMargins(32, 12, 32, 0)
        bwl.addWidget(self.banner)
        rv.addWidget(bw)
        self.pages = QStackedWidget()
        rv.addWidget(self.pages, 1)
        fw = QWidget()
        fw.setObjectName("setFoot")
        fw.setAttribute(Qt.WA_StyledBackground, True)
        foot = QHBoxLayout(fw)
        foot.setContentsMargins(32, 10, 20, 12)
        self.saved = QLabel(tr("Los cambios se guardan automáticamente."))
        self.saved.setObjectName("faint")
        self._quiet = QTimer(self, singleShot=True, interval=1500,
                             timeout=lambda: self.saved.setText(tr("Los cambios se guardan automáticamente.")))
        foot.addWidget(self.saved, 1)
        foot.addWidget(btn(tr("Cerrar"), "primary", self.accept))
        rv.addWidget(fw)
        root.addWidget(right, 1)
        # key: nombre interno de la página (lo usan SettingsDialog(page=…) y _rebuild); label: el texto que se muestra.
        # Cada una se monta al entrar en ella: las quince de golpe tardaban 3 o 4 segundos en abrir la ventana
        self.builders = []
        for key, label, ico, build in (("General", tr("General"), "acc_ajustes", self.p_general),
                                       ("Personalización", tr("Personalización"), "mat_comentario", self.p_personal),
                                       ("Voz", tr("Voz"), "voz_altavoz", self.p_voice),
                                       ("Modelos", tr("Modelos"), "ia_controlador", self.p_models),
                                       ("Generación", tr("Generación"), "vfx_magia", self.p_generation),
                                       ("Rendimiento", tr("Rendimiento"), "prof_cpu", self.p_performance),
                                       ("Agente y permisos", tr("Agente y permisos"), "est_bloqueado", self.p_agent),
                                       ("Herramientas", tr("Herramientas"), "cod_terminal", self.p_tools),
                                       ("Imágenes", tr("Imágenes"), "uij_imagen", self.p_images),
                                       ("Música", tr("Música"), "med_musica", self.p_music),
                                       ("Conocimiento", tr("Conocimiento"), "acc_examinar", self.p_knowledge),
                                       ("Datos y privacidad", tr("Datos y privacidad"), "prof_disco", self.p_data),
                                       ("Registro del modelo", tr("Registro del modelo"), "pan_consola", self.p_log),
                                       ("Atajos de teclado", tr("Atajos de teclado"), "inp_teclado", self.p_keys),
                                       ("Actualizaciones", tr("Actualizaciones"), "acc_refrescar", self.p_updates),
                                       ("Acerca de", tr("Acerca de"), "est_info", self.p_about)):
            it = QListWidgetItem(icon(ico, C["mut"], 17), label)
            it.setData(Qt.UserRole, key)
            self.nav.addItem(it)
            self.pages.addWidget(QWidget())
            self.builders.append((label, build, SUBTITLES.get(key, "")))
        self._rest = QTimer(self, interval=0, timeout=self._build_next)     # para buscar hacen falta todas: de una en una
        # la barra lateral se ensancha si en este idioma algún nombre no cabe (la página elegida va en negrita)
        self.nav.ensurePolished()                     # con la fuente del tema ya aplicada
        bold = QFont(self.nav.font())
        bold.setWeight(QFont.DemiBold)
        need = max(QFontMetrics(bold).horizontalAdvance(self.nav.item(i).text()) for i in range(self.nav.count()))
        side.setFixedWidth(max(224, need + 17 + 8 + 20 + 12 + 24))      # icono, separación, relleno, holgura y márgenes
        self.nav.currentRowChanged.connect(self._enter)
        keys = [self.nav.item(i).data(Qt.UserRole) for i in range(self.nav.count())]
        labels = [self.nav.item(i).text() for i in range(self.nav.count())]
        self.nav.setCurrentRow(keys.index(page) if page in keys else labels.index(page) if page in labels else 0)

    # ---- las páginas, según hacen falta
    def _build(self, i):
        """Monta la página i si aún no lo está. Devuelve True si había que montarla."""
        if self.builders[i] is None:
            return False
        (label, build, sub), self.builders[i] = self.builders[i], None
        self._place(i, self._scroll(label, build, sub))
        return True

    def _place(self, i, page):
        old, cur = self.pages.widget(i), self.pages.currentIndex()
        self.pages.insertWidget(i, page)
        self.pages.removeWidget(old)
        old.deleteLater()
        self.pages.setCurrentIndex(cur)
        if self.isVisible():
            self._fit_combos(page)

    def _enter(self, i):
        if i < 0:
            return
        if self.builders[i] is not None and self.isVisible():        # (Rendimiento o Herramientas tardan un instante)
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self._build(i)
            finally:
                QApplication.restoreOverrideCursor()
        else:
            self._build(i)
        self.pages.setCurrentIndex(i)
        self._mark_current()

    def _build_next(self):
        i = next((i for i, b in enumerate(self.builders) if b is not None), None)
        if i is None:
            return self._rest.stop()
        self._build(i)
        self._filter()

    def _rebuild(self, key):
        """Vuelve a montar una página cuyos valores cambiaron por detrás (restablecer, optimizar, borrar…)."""
        build = {"Generación": self.p_generation, "Rendimiento": self.p_performance, "Datos y privacidad": self.p_data}[key]
        i = next(i for i in range(self.nav.count()) if self.nav.item(i).data(Qt.UserRole) == key)
        self._marked = []
        self.builders[i] = None
        self._place(i, self._scroll(self.nav.item(i).text(), build, SUBTITLES.get(key, "")))
        self._mark_current()

    def done(self, r):
        self._rest.stop()
        super().done(r)

    # ---- buscar un ajuste
    @staticmethod
    def _norm(s):
        import unicodedata
        s = re.sub(r"<[^>]+>", " ", str(s or ""))
        return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")

    def _matches(self, i, q):
        """Etiquetas de la página i que contienen lo buscado (en su texto o en su explicación)."""
        if self.builders[i] is not None:
            return []
        page = self.pages.widget(i)
        rx = re.compile(r"(?<![a-z0-9])" + re.escape(q))       # desde el principio de una palabra («tema», no «sistema»)
        return [l for l in page.findChildren(QLabel) if rx.search(self._norm(l.text())) or rx.search(self._norm(l.toolTip()))]

    def _search(self, text):
        if text.strip() and any(self.builders):
            self._rest.start()                       # las que faltan se montan mientras escribes y se van sumando
        self._filter()

    def _filter(self):
        q = self._norm(self.find.text()).strip()
        first = None
        for i in range(self.nav.count()):
            hit = not q or bool(self._matches(i, q)) or self._norm(self.nav.item(i).text()).startswith(q)
            self.nav.item(i).setHidden(not hit)
            if hit and first is None:
                first = i
        cur = self.nav.currentRow()
        if q and first is not None and (cur < 0 or self.nav.item(cur).isHidden()):
            self.nav.setCurrentRow(first)
        self._mark_current()

    def _search_next(self):
        """Intro: la siguiente página con resultados."""
        n = self.nav.count()
        cur = self.nav.currentRow()
        for k in range(1, n + 1):
            i = (cur + k) % n
            if not self.nav.item(i).isHidden():
                self.nav.setCurrentRow(i)
                return

    def _mark_current(self):
        """Resalta en la página abierta lo que encaja con la búsqueda y lleva hasta lo primero (despliega las explicaciones
        recogidas que encajan y vuelve a recogerlas al borrar la búsqueda)."""
        for l, css in self._marked:
            try:
                l.setStyleSheet(css)
                if getattr(l, "_opened_by_search", False):
                    l._opened_by_search = False
                    l.helpBtn.setChecked(False)
            except RuntimeError:
                pass
        self._marked = []
        q = self._norm(self.find.text()).strip() if hasattr(self, "find") else ""
        i = self.pages.currentIndex()
        if not q or i < 0:
            return
        hits = self._matches(i, q)
        for l in hits:
            b = getattr(l, "helpBtn", None)
            if b is not None and not b.isChecked():
                b.setChecked(True)
                l._opened_by_search = True
            self._marked.append((l, l.styleSheet()))
            l.setStyleSheet(l.styleSheet() + "; background:%s; border-radius:4px" % C["acc_bg"])
        sc = self.pages.widget(i)
        if hits and isinstance(sc, QScrollArea):
            QTimer.singleShot(0, lambda: sc.ensureWidgetVisible(hits[0], 40, 80))

    # ---- infraestructura
    def showEvent(self, e):
        super().showEvent(e)
        self._fit_combos()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.isVisible():
            QTimer.singleShot(0, self._fit_combos)

    def _fit_combos(self, page=None):
        """Las listas de cada página, todas del mismo ancho: el de su opción más larga (entre 300 y 480 px, y nunca más que la
        tarjeta; si no cabe, «…»). Se mide ya dentro de la ventana, con su letra de verdad."""
        page = page or self.pages.currentWidget()
        if not isinstance(page, QScrollArea) or page.widget() is None:
            return
        combos = [c for c in page.findChildren(QComboBox) if c.property("setChoice")]
        if not combos:
            return
        from PySide6.QtWidgets import QStyle, QStyleOptionComboBox
        for c in combos:
            c.ensurePolished()
        c = combos[0]                                 # lo que ocupan la flecha y el relleno, medido con el estilo
        opt = QStyleOptionComboBox()
        c.initStyleOption(opt)
        extra = c.width() - c.style().subControlRect(QStyle.CC_ComboBox, opt, QStyle.SC_ComboBoxEditField, c).width() + 8
        need = max((c.fontMetrics().horizontalAdvance(c.itemText(i)) for c in combos for i in range(c.count())), default=0)
        room = max(220, min(self.pages.width() - 100, 740))
        want = min(room, max(300, min(480, need + extra)))
        rows = [r for r in page.findChildren(SettingRow) if r.side in combos]
        beside = min((r.width() - r.texts.minimumSize().width() - r.GAP for r in rows if r.isVisible()), default=want)
        if 300 <= beside < want:                      # algo más estrechas, pero al lado de su nombre
            want = beside
        for c in combos:
            c.setFixedWidth(want)

    def _scroll(self, title, build, sub=""):
        """Página con su título, una frase que explica para qué sirve y las opciones agrupadas en tarjetas."""
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        w = QWidget()
        w.setObjectName("chatHolder")
        sc.viewport().setObjectName("chatHolder")
        outer = QHBoxLayout(w)
        outer.setContentsMargins(32, 22, 24, 24)
        col = QWidget()
        col.setMaximumWidth(780)                    # en ventanas anchas no se estira de lado a lado
        outer.addWidget(col, 1)
        outer.addStretch(0)
        v = QVBoxLayout(col)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        h = QLabel(title)
        h.setObjectName("setTitle")
        v.addWidget(h)
        if sub:
            s = QLabel(sub)
            s.setObjectName("setSub")
            s.setWordWrap(True)
            v.addWidget(s)
        v.addSpacing(8)
        page = Page(v)
        build(page)
        v.addStretch(1)
        sc.setWidget(w)
        return sc

    def _section(self, v, text, help=""):
        v.section(text, help)

    def _say(self, text):
        """Un aviso corto en el pie, que enseguida vuelve a lo de siempre."""
        self.saved.setText(text)
        self._quiet.start()

    def _save(self, key, value):
        core.SET.update({key: value})
        self._say(tr("Guardado ✓"))
        if key in core.RESTART_KEYS and core.LLM_MGR.mine():
            self.banner.show()
        if key == "start_with_windows":
            set_autostart(bool(value))
        if key == "ui_language":
            QTimer.singleShot(0, self._ask_restart_language)
        if key == "share_model":
            QTimer.singleShot(0, self._share_show)
        if key in ("image_model", "image_size", "models_dir", "backend") and getattr(self, "img_box", None) is not None:
            self.img_box.refresh()
        if key in ("tts_voice", "tts_gender", "azure_speech_key", "tts_llama_model", "tts_voices", "tts_api_url") \
                and getattr(self, "tts_lbl", None) is not None:
            QTimer.singleShot(0, self._tts_show)          # qué voz sonará ahora, y los campos de Azure o del servidor
            if getattr(self, "vpanel", None) is not None:
                QTimer.singleShot(0, self.vpanel.refresh)

    def _ask_restart_language(self):
        """El idioma se elige al arrancar: ofrece reiniciar Jayth para verlo ya."""
        want = core.SET.snapshot().get("ui_language", "auto")
        now = i18n.LANG
        new = want if want in i18n.LANGS else i18n.system_lang()
        if new == now:
            return
        r = QMessageBox.question(self, tr("Idioma de la interfaz"),
                                 tr("El nuevo idioma se verá al reiniciar %s. ¿Reiniciar ahora?") % APP_NAME,
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        main = getattr(QApplication.instance(), "_main", None)
        if r == QMessageBox.StandardButton.Yes and main is not None:
            self.close()
            main.restart_app()

    def _debounced(self, key, getter, ms=600):
        t = self.timers.get(key)
        if t is None:
            t = QTimer(self, singleShot=True, interval=ms)
            t.timeout.connect(lambda: self._save(key, getter()))
            self.timers[key] = t
        t.start()

    def field(self, v, key, label, kind, help="", **kw):
        """Crea una fila enlazada a un ajuste y lo guarda al cambiar: nombre y explicación a la izquierda y el control a
        la derecha (interruptor, lista o número); los textos y carpetas, a todo el ancho debajo del nombre."""
        val = core.SET.snapshot()[key]
        box = _Row()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 11, 0, 11)
        bl.setSpacing(8)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        name = QLabel(label)
        name.setObjectName("setLabel")
        name.setWordWrap(True)
        if help:                                       # la explicación, recogida tras un «?» junto al nombre
            h = QLabel(help)
            h.setObjectName("setHelp")
            h.setWordWrap(True)
            texts.addLayout(name_with_help(name, h))
            texts.addWidget(h)
            box.help_lbl = h
        else:
            texts.addWidget(name)
        side = below = None                            # el control: a la derecha, o a todo el ancho debajo
        if kind == "bool":
            w = Switch(label)
            w.setChecked(bool(val))
            w.toggled.connect(lambda on: self._save(key, on))
            box.switch = side = w
            box.setCursor(Qt.PointingHandCursor)
        elif kind == "int":
            w = QSpinBox()
            w.setRange(kw.get("min", 0), kw.get("max", 1_000_000))
            w.setValue(int(val))
            if kw.get("suffix"):
                w.setSuffix(kw["suffix"])
            if kw.get("special"):
                w.setSpecialValueText(kw["special"])
            w.valueChanged.connect(lambda x: self._debounced(key, w.value, 400))
            w.setFixedWidth(150)
            side = w
        elif kind == "float":
            w = QDoubleSpinBox()
            # separador decimal como en el resto de Jayth: coma en portugués, francés, alemán e italiano; punto en los demás
            w.setLocale(QLocale(i18n.LANG) if i18n.LANG in i18n.COMMA else QLocale.c())
            w.setRange(kw.get("min", 0.0), kw.get("max", 2.0))
            w.setSingleStep(kw.get("step", 0.05))
            w.setDecimals(kw.get("decimals", 2))
            w.setValue(float(val))
            w.valueChanged.connect(lambda x: self._debounced(key, w.value, 400))
            w.setFixedWidth(150)
            side = w
        elif kind == "choice":
            w = ElideCombo()                          # todas del mismo ancho; si no cabe, «…» (entera al desplegarla)
            for t, d in kw["choices"]:
                w.addItem(t, d)
            i = w.findData(val)
            if i < 0:
                w.addItem(str(val), val)
                i = w.count() - 1
            w.setCurrentIndex(i)
            w.currentIndexChanged.connect(lambda _: self._save(key, w.currentData()))
            w.setFixedWidth(300)                      # luego la página iguala todas al ancho de su opción más larga
            w.setProperty("setChoice", True)
            side = w
        elif kind in ("text", "secret"):
            w = QLineEdit(str(val))
            if kind == "secret":
                w.setEchoMode(QLineEdit.Password)
            if kw.get("placeholder"):
                w.setPlaceholderText(kw["placeholder"])
            w.textChanged.connect(lambda _: self._debounced(key, w.text))
            below = w
        elif kind in ("area", "list"):
            w = QPlainTextEdit("\n".join(val) if kind == "list" else str(val))
            w.setFixedHeight(kw.get("height", 96))
            if kw.get("placeholder"):
                w.setPlaceholderText(kw["placeholder"])
            getter = (lambda: [l.strip() for l in w.toPlainText().splitlines() if l.strip()]) if kind == "list" else w.toPlainText
            w.textChanged.connect(lambda: self._debounced(key, getter))
            below = w
        elif kind == "dir":
            w = QLineEdit(str(val))
            w.textChanged.connect(lambda _: self._debounced(key, w.text, 900))
            row = browse_row(w, folder=True, parent=self)
            below = QWidget()
            below.setLayout(row)
            row.setContentsMargins(0, 0, 0, 0)
        w.setAccessibleName(label)
        name.setBuddy(w)
        bl.addLayout(box.put(texts, side))
        if below is not None:
            bl.addWidget(below)
        v.addWidget(box)
        return box

    def _action(self, v, label, button, state=None, help=""):
        """Fila con un botón a la derecha; state: etiqueta con cómo está ahora, debajo del nombre."""
        box = _Row()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 11, 0, 11)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        name = QLabel(label)
        name.setObjectName("setLabel")
        if help:
            h = QLabel(help)
            h.setObjectName("setHelp")
            h.setWordWrap(True)
            texts.addLayout(name_with_help(name, h))
            texts.addWidget(h)
        else:
            texts.addWidget(name)
        if state is not None:
            texts.addWidget(state)
        bl.addLayout(box.put(texts, button))
        v.addWidget(box)
        return box

    # ---- paginas
    def p_general(self, v):
        self.field(v, "ui_language", tr("Idioma de la interfaz"), "choice",
                   choices=[(tr("Automático (el idioma del sistema)"), "auto")] + [(n, c) for c, n in i18n.NAMES.items()],
                   help=tr("Menús, botones y mensajes de %s. Se aplica al reiniciar.") % APP_NAME)
        self.field(v, "theme",tr("Tema"), "choice", choices=[(tr("Según el sistema"), "system"), (tr("Oscuro"), "dark"), (tr("Claro"), "light")])
        self.field(v, "font_scale", tr("Tamaño del texto"), "choice", choices=[(tr("Pequeño"), 90), (tr("Normal"), 100), (tr("Grande"), 115), (tr("Muy grande"), 130)],
                   help=tr("El tema y el tamaño se aplican al cerrar esta ventana."))
        self.field(v, "animations", tr("Animaciones (aparición de mensajes, barra lateral, avisos)"), "bool")
        if osys.WIN:      # en macOS y Linux se usa siempre la barra del sistema (semáforos de macOS, decoraciones del escritorio)
            self.field(v, "custom_titlebar", tr("Barra de título integrada en la ventana"), "bool",
                       help=tr("Como en las apps de escritorio modernas. Si la desactivas se usa la barra de Windows (al reiniciar %s).") % APP_NAME)
        self._section(v, tr("Editor de %s Code") % APP_NAME)
        self.field(v, "editor_autosave", tr("Guardado automático de los archivos"), "choice",
                   choices=[(tr("Al hacer una pausa al escribir (1 segundo)"), "delay"),
                            (tr("Al cambiar de pestaña o de ventana"), "focus"),
                            (tr("Desactivado: guardar con Ctrl+S"), "off")],
                   help=tr("Con el guardado desactivado, las pestañas con cambios sin guardar llevan un punto (●) y %s pregunta antes de "
                           "cerrarlas.") % APP_NAME)
        self._section(v, tr("Inicio y ventana"))
        self.field(v, "start_with_windows", tr("Abrir %s al iniciar %s (minimizado en la bandeja)") % (APP_NAME, SYSTEM), "bool")
        self.field(v, "autostart_llm", tr("Encender el modelo al abrir %s") % APP_NAME, "bool",
                   help=tr("Así está listo cuando lo necesites. Usa la memoria del modelo mientras la app esté abierta."))
        self.field(v, "close_to_tray", tr("Al cerrar la ventana, seguir funcionando en la bandeja del sistema"), "bool")
        self.field(v, "notifications", tr("Avisarme cuando el agente necesite mi aprobación"), "bool")
        self.field(v, "quick_hotkey", tr("Atajo de la ventana rápida"), "text", placeholder="Ctrl+Alt+J",
                   help=tr("Abre una barrita para preguntar a %s desde cualquier programa, con opción de adjuntar una captura de la pantalla. "
                        "Funciona mientras %s esté abierto (también en la bandeja). Déjalo vacío para desactivarlo.") % (APP_NAME, APP_NAME))

    def p_personal(self, v):
        self.field(v, "user_name", tr("¿Cómo quieres que te llame?"), "text", placeholder=tr("Tu nombre (opcional)"),
                   help=tr("Se usa en el saludo y para que el agente sepa cómo dirigirse a ti."))
        self.field(v, "about_me", tr("¿Qué debería saber %s de ti?") % APP_NAME, "area",
                   placeholder=tr("Ej.: Soy diseñador, trabajo con Python y Figma, uso %s y guardo mis proyectos en %s.") % (SYSTEM, "D:\\Trabajo" if osys.WIN else "~/Trabajo"))
        self.field(v, "response_style", tr("¿Cómo quieres que responda?"), "area",
                   placeholder=tr("Ej.: Respuestas breves y directas, con ejemplos de código y sin relleno."))
        self.field(v, "response_language", tr("Idioma de las respuestas"), "choice", choices=LANGS)
        self.field(v, "custom_instructions", tr("Instrucciones adicionales para el agente"), "area",
                   placeholder=tr("Ej.: Antes de borrar o mover archivos, explícame qué vas a hacer."),
                   help=tr("En los proyectos, %s también lee AGENTS.md, JAYTH.md o CLAUDE.md de la carpeta: escribe ahí las normas del proyecto.") % APP_NAME)
        self._section(v, tr("Memoria"), tr("Lo que %s recuerda de ti entre conversaciones (lo guarda cuando le dices algo duradero, como "
                                          "«uso pnpm»). Puedes editarlo o borrarlo.") % APP_NAME)
        self.field(v, "memory_enabled", tr("Usar la memoria (recordar cosas entre conversaciones)"), "bool",
                   help=tr("Apagada, %s no lee ni guarda recuerdos. Para una sola conversación sin memoria usa el chat temporal.") % APP_NAME)
        self.mem_box = QVBoxLayout()
        self.mem_box.setSpacing(4)
        v.addLayout(self.mem_box)
        self.mem_new = QLineEdit()
        self.mem_new.setPlaceholderText(tr("Añadir un recuerdo, p. ej.: Prefiero respuestas cortas"))
        self.mem_new.returnPressed.connect(self._mem_add)
        self.mem_clear = btn(tr("Borrar toda la memoria"), "danger", self._mem_clear)
        r = QVBoxLayout()
        r.addWidget(self.mem_new)
        r.addLayout(buttons(btn(tr("Añadir"), None, self._mem_add, "acc_anadir"), self.mem_clear))
        v.addLayout(r)
        self._mem_render()

    def p_voice(self, v):
        from . import voice as _voice
        self._section(v, tr("Leer en voz alta"))
        cfg = core.SET.snapshot()
        if ":" in str(cfg.get("tts_voice") or ""):        # formato de la 0.9.8 («kokoro:f»): motor y tipo de voz por separado
            eng, g = _voice.choice(cfg)
            core.SET.update({"tts_voice": eng, "tts_gender": g})
        self.tts_voice_box = self.field(
            v, "tts_voice", tr("Voz para leer en voz alta"), "choice",
            choices=[(tr("Automática: la mejor que haya en tu equipo (recomendada)"), "auto"),
                     (tr("Modelo de voz (ZONOS3, VoxCPM2…), en tu equipo"), "llama"),
                     (tr("Natural, en tu equipo (sin internet)"), "kokoro"),
                     (tr("Microsoft Azure (con tu clave)"), "azure"),
                     (tr("Servidor de voz por API (compatible con OpenAI)"), "api"),
                     (tr("Del sistema (la de tu Windows, macOS o Linux)"), "system")],
            help=tr("Lee cada respuesta en su idioma. Los modelos de voz (ZONOS3, VoxCPM2) dan varias voces por idioma, "
                    "clonan tu voz o crean voces nuevas, con el mismo motor que los modelos de texto. Las naturales "
                    "(Kokoro) hablan español, inglés, portugués, francés e italiano. Todo eso funciona sin internet y el "
                    "texto no sale de tu equipo. Azure y los servidores por API reciben el texto. Sin tarjeta gráfica, "
                    "«Automática» lee con las naturales (más rápidas) salvo que elijas una voz para ese idioma; si tu "
                    "modelo de texto también habla, lee él."))
        self.field(v, "tts_gender", tr("Tipo de voz"), "choice", choices=[(tr("Mujer"), "f"), (tr("Hombre"), "m")])
        self.field(v, "voice_rate", tr("Velocidad de lectura"), "choice",
                   choices=[(tr("Lenta"), -0.3), (tr("Normal"), 0.0), (tr("Algo rápida"), 0.25), (tr("Rápida"), 0.5)])
        self.tts_prep = btn(tr("Preparar las voces naturales"), "primary", self._tts_prepare, "acc_descargar")
        self.tts_try = btn(tr("Probar la voz"), None, self._tts_try, "voz_altavoz")
        self.tts_lang = QComboBox()                       # en qué idioma se prueba (no es un ajuste)
        for code in _voice.TTS_LANGS:
            self.tts_lang.addItem(_voice.lang_name(code), code)
        self.tts_lang.setCurrentIndex(max(0, self.tts_lang.findData(_voice.prior_lang(cfg))))
        self.tts_lang.setAccessibleName(tr("Idioma de la prueba"))
        self.tts_lang.setToolTip(tr("Idioma de la prueba"))
        self.tts_lang.currentIndexChanged.connect(lambda _i: (self._tts_show(), getattr(self, "vpanel", None) and self.vpanel.refresh()))
        self.tts_fix = btn(tr("Reinstalar las voces naturales"), None, self._tts_reinstall, "acc_refrescar")
        self.tts_del = btn(tr("Quitar las voces naturales"), "danger", self._tts_remove, "acc_eliminar")
        self.tts_lbl = lbl("", "faint")
        tl = QVBoxLayout()
        tl.setSpacing(8)
        tl.addLayout(buttons(self.tts_try, self.tts_lang, self.tts_prep, self.tts_fix, self.tts_del))
        tl.addWidget(self.tts_lbl)
        v.addLayout(tl)
        self._tts_sp = None
        self._tts_until = 0.0                             # tras «Probar», vigilar unos segundos aunque aún no suene
        self._tts_timer = QTimer(self, interval=400, timeout=self._tts_show)
        self.az_rows = [
            self.field(v, "azure_speech_key", tr("Clave de Azure Speech"), "secret",
                       help=tr("Solo para las voces de Azure. Se crea gratis en portal.azure.com con un recurso «Speech» (el nivel "
                               "gratuito incluye 500 000 caracteres al mes). Se guarda cifrada en este equipo.")),
            self.field(v, "azure_speech_region", tr("Región de Azure Speech"), "text", placeholder="eastus",
                       help=tr("La región en la que creaste el recurso, por ejemplo eastus o westeurope."))]
        self.api_rows = [
            self.field(v, "tts_api_url", tr("Dirección del servidor de voz"), "text", placeholder="http://192.168.1.20:8080/v1",
                       help=tr("Un servicio compatible con la API de voz de OpenAI: OpenAI, o un llama-server con un modelo de "
                               "voz en otro equipo de tu red (ese también clona Mis voces).")),
            self.field(v, "tts_api_key", tr("Clave del servidor de voz"), "secret", help=tr("Vacía si el servidor no la pide. Se guarda cifrada.")),
            self.field(v, "tts_api_model", tr("Modelo en el servidor"), "text", placeholder="tts-1"),
            self.field(v, "tts_api_voice", tr("Voz en el servidor"), "text", placeholder="alloy",
                       help=tr("El nombre de una de sus voces. Si eliges una de Mis voces, se envía tu audio para clonarla."))]
        from .voces_ui import VoicesPanel
        self.vpanel = VoicesPanel(self, v)
        self._tts_show()
        self.vpanel.refresh()
        self._section(v, tr("Dictado"))
        self.field(v, "voice_lang", tr("Idioma del dictado"), "choice",
                   choices=[(tr("El de la interfaz (recomendado)"), ""), (tr("Detectar automáticamente"), "auto"),
                            (tr("Español"), "es"), (tr("Inglés"), "en"), (tr("Portugués"), "pt"), (tr("Francés"), "fr"),
                            (tr("Alemán"), "de"), (tr("Italiano"), "it"), (tr("Japonés"), "ja"), (tr("Chino"), "zh")],
                   help=tr("Con el idioma fijado, el dictado no confunde tu voz con otro idioma, sobre todo en frases cortas."))
        box = self.field(v, "voice_model", tr("Precisión del dictado"), "choice",
                         choices=[(tr("Automática: la mejor para tu equipo"), "auto")] +
                                 [("%s: %s" % (_voice.DICT_MODELS[k]["name"], d), k) for k, d in _voice.MODELS.items()],
                         help=tr("El dictado funciona en tu equipo, con Whisper. Cuanto más grande el modelo, más preciso y más "
                                 "lento; «Automática» elige según tu procesador y tu memoria. El modelo elegido se descarga la "
                                 "primera vez que lo uses."))
        combo = box.findChild(QComboBox)
        self._with_hw(lambda: (combo.setItemText(0, tr("Automática: la mejor para tu equipo (ahora, %s)")
                                                 % _voice.DICT_MODELS[_voice.auto_model()]["name"]), self._fit_combos()))

    # ---- memoria: un recuerdo por fila, cada uno se puede corregir o borrar
    def _mem_render(self):
        from . import harness
        while self.mem_box.count():
            w = self.mem_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        items = harness.memory_items()
        self.mem_clear.setVisible(bool(items))
        if not items:
            self.mem_box.addWidget(lbl(tr("Todavía no hay recuerdos guardados."), "faint"))
        for i, (text, date) in enumerate(items):
            row = QFrame()
            row.setObjectName("noteBox")
            h = QHBoxLayout(row)
            h.setContentsMargins(10, 4, 4, 4)
            e = QLineEdit(text)
            e.setFrame(False)
            e.setStyleSheet("background: transparent")
            e.setToolTip(tr("Edita el recuerdo y pulsa Enter para guardarlo"))
            e.editingFinished.connect(lambda i=i, e=e: self._mem_edit(i, e.text()))
            h.addWidget(e, 1)
            if date:
                h.addWidget(lbl(date, "faint", wrap=False))
            b = btn(tr("Olvidar"), None, lambda _=False, i=i: self._mem_edit(i, ""))
            b.setProperty("kind", "flat")
            h.addWidget(b)
            self.mem_box.addWidget(row)

    def _mem_edit(self, i, text):
        from . import harness
        items = harness.memory_items()
        if i >= len(items) or items[i][0] == text.strip():
            return
        if text.strip():
            items[i] = (text.strip(), items[i][1])
        else:
            del items[i]
        harness.memory_save(items)
        self._say(tr("Memoria actualizada."))
        if not text.strip():
            QTimer.singleShot(0, self._mem_render)

    def _mem_add(self):
        from . import harness
        t = self.mem_new.text().strip()
        if t:
            harness.remember(t)
            self.mem_new.clear()
            self._mem_render()

    def _mem_clear(self):
        from . import harness
        if QMessageBox.question(self, tr("Borrar la memoria"), tr("¿Borrar todos los recuerdos? No se puede deshacer.")) == QMessageBox.StandardButton.Yes:
            harness.memory_save([])
            self._mem_render()

    def p_models(self, v):
        cfg = core.SET.snapshot()
        m = core.active_model(cfg)
        card = QFrame()
        card.setObjectName("noteBox")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.addWidget(lbl(tr("<b>Modelo activo:</b> %s") % ((core.model_title(m) if m else tr("ninguno")) if cfg["llm_mode"] == "local" else tr("servidor externo"))))
        if m and cfg["llm_mode"] == "local":
            cl.addWidget(lbl("%s · %s · %s" % (core.model_quant(m) or "GGUF", HW.human(m.get("size", 0)), m.get("path", "")), "faint"))
        cl.addLayout(buttons(btn(tr("Gestionar modelos…"), cb=lambda: run_dialog(ModelsDialog(self)), ico="ia_controlador"),
                             btn(tr("Añadir modelo…"), cb=lambda: open_wizard(self, start="model"), ico="acc_anadir"),
                             btn(tr("Asistente de configuración…"), cb=lambda: open_wizard(self), ico="vfx_magia")))
        v.addWidget(card)
        self.field(v, "models_dir", tr("Carpeta donde se descargan los modelos"), "dir")
        self._section(v, tr("Proveedor"))
        self.field(v, "llm_mode", tr("¿Qué motor usa el agente?"), "choice",
                   choices=[(tr("Local: llama.cpp en este equipo"), "local"), (tr("Servidor externo compatible con OpenAI"), "external")])
        self.field(v, "external_url", tr("URL del servidor externo (termina en /v1)"), "text", placeholder="http://127.0.0.1:11434/v1",
                   help=tr("Ollama: http://127.0.0.1:11434/v1 · LM Studio: http://127.0.0.1:1234/v1 · Magnitude: "
                                 "http://127.0.0.1:10100/inference/v1 · otro PC de tu red: http://IP:puerto/v1"))
        self.field(v, "external_model", tr("Nombre del modelo en ese servidor"), "text", placeholder="qwen3:8b")
        self.field(v, "external_key", tr("Clave de API (si el servidor la pide)"), "secret")
        res = lbl("", "faint")
        b = btn(tr("Probar conexión"), cb=lambda: self._test_ext(res), ico="hub_conectar")
        r = QHBoxLayout()
        r.addWidget(b)
        r.addWidget(res, 1)
        v.addLayout(r)
        self._section(v, tr("Gasto con modelos por API"))
        self.field(v, "spend_alert_conv", tr("Avisar si una conversación supera (US$)"), "float", min=0.0, max=10000.0, step=0.5,
                   help=tr("0 = nunca. Lo que lleva cada conversación se ve al pasar el ratón por el indicador de memoria."))
        self.field(v, "spend_alert_day", tr("Avisar si el gasto del día supera (US$)"), "float", min=0.0, max=10000.0, step=1.0,
                   help=tr("0 = nunca. Suma todas las conversaciones del día con modelos por API."))
        self.field(v, "spend_alert_pause", tr("Al avisar, pausar la tarea hasta que digas si sigue"), "bool")
        self.field(v, "api_ctx_max", tr("Conversación que se envía en cada paso, como mucho"), "choice",
                   choices=[(tr("200 000 tokens (recomendado)"), 200000), (tr("400 000 tokens"), 400000),
                            (tr("1 000 000 tokens"), 1000000), (tr("Toda la que admita el modelo"), 0)],
                   help=tr("En cada paso se envía la conversación entera, y el servicio la cobra. Con más, un modelo de contexto muy "
                           "grande tiene presente todo en las tareas largas; al llegar al tope, se resume lo antiguo."))

    def _test_ext(self, out):
        cfg = core.SET.snapshot()
        out.setText(tr("Probando…"))

        def probe():
            req = urllib.request.Request(cfg["external_url"].rstrip("/") + "/models", headers={"Authorization": "Bearer " + (cfg["external_key"] or "local")})
            return [m.get("id") for m in json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8")).get("data", [])]
        run_bg(probe, lambda r: out.setText((tr("✗ No responde: %s") % r) if isinstance(r, Exception) else tr("✓ Conectado · %s") % (", ".join(r[:6]) or tr("sin modelos listados"))))

    def p_generation(self, v):
        self.field(v, "thinking", tr("Pensar a fondo por defecto (mejores respuestas, más lento)"), "bool")
        self.field(v, "sampling", tr("Parámetros de muestreo"), "choice",
                   choices=[(tr("Recomendados para el modelo activo (automático)"), "auto"), (tr("Personalizados (los de abajo)"), "custom")],
                   help=tr("Automático usa los valores que publica cada laboratorio (Qwen, Gemma, Llama, Mistral, DeepSeek…) según si piensa o no."))
        self.field(v, "temperature", tr("Temperatura"), "float", min=0, max=2, help=tr("Más alta = más creativa y variada; más baja = más precisa y estable."))
        cut = tr("Si una respuesta se corta por el límite, su última acción no se ejecuta y el modelo la repite en partes.")
        if core.DEFAULTS.get("max_tokens") == 0:
            self._limit(v, "max_tokens", tr("Longitud máxima de cada respuesta (tokens)"), "max_tokens", 64, 1_000_000,
                        tr("Automático: todo lo que permita el modelo.") + " " + cut)
        else:
            self.field(v, "max_tokens", tr("Longitud máxima de cada respuesta (tokens)"), "int", min=64, max=65536,
                       help=tr("Con el modelo de este equipo. Con un modelo por API se piden al menos 32 000 (o lo que admita el "
                               "servicio, si es menos), porque una acción larga, como escribir un archivo entero, no cabría en menos: "
                               "este valor solo cuenta si es mayor.") + " " + cut)
        self._section(v, tr("Muestreo avanzado"))
        self.field(v, "top_p", "Top-p", "float", min=0, max=1)
        self.field(v, "top_k", "Top-k", "int", min=0, max=500, special=tr("sin límite"))
        self.field(v, "min_p", "Min-p", "float", min=0, max=1)
        self.field(v, "repeat_penalty", tr("Penalización por repetición"), "float", min=1, max=2, help=tr("1.00 = desactivada."))
        self.field(v, "seed", tr("Semilla"), "int", min=-1, max=2_000_000_000, special=tr("aleatoria"), help=tr("Fija un número para obtener siempre la misma respuesta."))
        r = QHBoxLayout()
        r.addWidget(btn(tr("Restablecer valores recomendados"), cb=self._reset_generation))
        r.addStretch(1)
        v.addLayout(r)

    def _reset_generation(self):
        core.SET.update({k: core.DEFAULTS[k] for k in ("temperature", "top_p", "top_k", "min_p", "repeat_penalty", "seed", "max_tokens")})
        self._rebuild("Generación")

    def p_performance(self, v):
        cfg = core.SET.snapshot()
        card = QFrame()
        card.setObjectName("noteBox")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        hw = lbl(tr("Detectando tu equipo…"))
        cl.addWidget(hw)
        eng = tr("Motor: llama.cpp %s · %s") % (cfg["llama_tag"] or "", {"cpu": "CPU", "cuda": tr("GPU NVIDIA (CUDA)"), "vulkan": "GPU (Vulkan)",
                                                                       "metal": tr("GPU de Apple (Metal)")}.get(cfg["backend"], cfg["backend"])
                                            + (" %s" % cfg["cuda_major"] if cfg["backend"] == "cuda" and cfg.get("cuda_major") else ""))
        cl.addWidget(lbl(re.sub(r" {2,}", " ", eng), "faint"))     # sin versión conocida (motor elegido a mano): sin doble espacio
        acc = lbl(core.accel_text(cfg), "faint")                   # qué acelera de verdad el modelo (gráfica, capas…)
        acc.setVisible(bool(acc.text()))
        cl.addWidget(acc)
        self.tune_btn = btn(tr("Optimizar para este equipo"), "primary", self._tune, "prof_cpu")
        self.tune_btn.setToolTip(tr("Prueba de verdad varias configuraciones del motor con tu modelo (unos minutos) y deja la más rápida."))
        self.tune_cancel = btn(tr("Cancelar"), None, self._tune_cancel)
        self.tune_cancel.hide()
        cl.addLayout(buttons(btn(tr("Cambiar o actualizar el motor…"), cb=lambda: open_wizard(self), ico="acc_refrescar"),
                             self.tune_btn, self.tune_cancel))
        self.tune_lbl = lbl("", "faint")
        cl.addWidget(self.tune_lbl)
        self._tune_show()
        v.addWidget(card)
        run_bg(HW.detect, lambda h: hw.setText(HW.summary(h) if not isinstance(h, Exception) else tr("No se pudo detectar el hardware.")))
        self.field(v, "warmup", tr("Precalentar al encender el modelo"), "bool",
                   help=tr("Procesa una vez las instrucciones y herramientas del agente: el primer mensaje responde muchísimo antes."))
        cfg = core.SET.snapshot()
        ctx_help = tr("Automático usa todo el contexto que admite el modelo de fábrica, reducido si no cabe en la memoria de tu equipo.")
        ctx_more = tr("Más contexto permite tareas más largas, pero usa más memoria.")

        def ctx_now():                                # cuánto sale con el modelo activo
            now = core.effective_ctx(dict(cfg, n_ctx=0))
            native = int((core.model_caps(core.active_model(cfg), compute=False) or {}).get("ctx") or 0)
            num = lambda n: "{:,}".format(n).replace(",", " ")
            box.help_lbl.setText(tr("Automático usa todo el contexto que admite el modelo de fábrica, reducido si no cabe en la memoria de "
                                    "tu equipo. Con el modelo activo serían %s tokens%s.") % (
                num(now), (tr(" (máximo del modelo: %s)") % num(native)) if native else "") + " " + ctx_more)
        box = self.field(v, "n_ctx", tr("Memoria de la conversación (contexto)"), "choice",
                         choices=[(tr("Automático: lo que admita el modelo (recomendado)"), 0), (tr("4 000 tokens"), 4096), (tr("8 000 tokens"), 8192),
                                  (tr("16 000 tokens"), 16384), (tr("32 000 tokens"), 32768), (tr("64 000 tokens"), 65536), (tr("128 000 tokens"), 131072),
                                  (tr("256 000 tokens"), 262144)],
                         help=ctx_help + " " + ctx_more)
        self._with_hw(ctx_now)
        self.field(v, "idle_unload", tr("Apagar el modelo si no se usa durante"), "choice",
                   choices=[(tr("Nunca"), 0), (tr("5 minutos"), 5), (tr("15 minutos"), 15), (tr("30 minutos"), 30), (tr("1 hora"), 60)], help=tr("Libera memoria cuando no lo estás usando."))
        self._section(v, tr("Ajustes del motor"))
        self.field(v, "threads", tr("Hilos de CPU"), "int", min=1, max=256, help=tr("Lo ideal suele ser el número de núcleos físicos."))
        self.field(v, "threads_batch", tr("Hilos al leer"), "int", min=0, max=256, special=tr("automático"),
                   help=tr("Leer tu mensaje es sobre todo cálculo: sin gráfica suele ir más rápido con todos los hilos del procesador. "
                           "Escribir depende de la memoria y va mejor con los núcleos físicos. La optimización medida elige los dos."))
        self.field(v, "backend_auto", tr("Proponer el motor acelerado"), "bool",
                   help=tr("Si el equipo tiene una tarjeta gráfica que el motor no aprovecha (por ejemplo, una que se añadió después), Jayth "
                           "ofrece instalar el motor para ella con un clic. Si la gráfica falla al cargar un modelo, vuelve solo al procesador."))
        self.field(v, "gpu_layers", tr("Capas en la GPU"), "int", min=-1, max=999, special=tr("automático"), help=tr("Solo con GPU. Automático reparte el modelo entre GPU y RAM."))
        self.field(v, "batch_size", tr("Tamaño de lote"), "choice", choices=[(tr("Automático"), 0)] + [(str(x), x) for x in (128, 256, 512, 1024, 2048, 4096)],
                   help=tr("Más grande procesa más rápido los textos largos, con algo más de memoria. Automático lo decide según la memoria libre de tu gráfica."))
        self.field(v, "cache_type", tr("Contexto comprimido"), "choice",
                   choices=[(tr("Automático (8 bits solo si no cabe)"), "auto"), (tr("No (máxima calidad)"), "f16"),
                            (tr("8 bits (la mitad de memoria, casi sin pérdida)"), "q8_0"), (tr("4 bits (un cuarto de memoria)"), "q4_0")])
        self.field(v, "flash_attn", "Flash attention", "choice", choices=[(tr("Automático"), "auto"), (tr("Activado"), "on"), (tr("Desactivado"), "off")])
        self.field(v, "spec_type", tr("Aceleración al escribir"), "choice",
                   choices=[(tr("Automática (la que elija «Optimizar»)"), "auto"), (tr("Desactivada"), "none"),
                            (tr("MTP (capas de predicción del modelo)"), "draft-mtp"), (tr("Repetición de texto (n-gramas)"), "ngram-mod"),
                            (tr("MTP y n-gramas"), "draft-mtp,ngram-mod")],
                   help=tr("Decodificación especulativa: el modelo adelanta varias palabras y las comprueba de una vez. MTP usa capas "
                           "que traen algunos modelos (p. ej. Qwen 3.5 y 3.8); los n-gramas aceleran al reescribir código o texto. "
                           "Solo se usa si tu motor y tu modelo lo admiten."))
        self.field(v, "mmap", tr("Cargar el modelo con mmap (arranque más rápido)"), "bool")
        self.field(v, "mlock", tr("Bloquear el modelo en la RAM (evita que el sistema lo mueva al disco)"), "bool",
                   help=tr("Útil si tienes RAM de sobra; si no, puede ralentizar el equipo."))
        self.field(v, "llm_port", tr("Puerto local del motor"), "int", min=1024, max=65535)
        self._section(v, tr("Equipos grandes y varios ordenadores"))
        self.field(v, "rpc_servers", tr("Repartir el modelo con otros equipos de la red"), "list", height=70,
                   placeholder="192.168.1.20:50052",
                   help=tr("Para modelos que no caben en un solo equipo (por ejemplo, Kimi K3). En cada equipo que vaya a ayudar, "
                           "abre Jayth y pulsa «Prestar este equipo»; luego escribe aquí su dirección, una por línea. El motor "
                           "usará también su gráfica o su RAM. La red tiene que ser rápida: mejor por cable."))
        self._share_row(v)
        self.rpc_btn = btn("", None, self._rpc_toggle, "prof_cpu")
        self.rpc_lbl = lbl("", "faint")
        self.rpc_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._action(v, tr("Prestar este equipo a otro Jayth"), self.rpc_btn, self.rpc_lbl,
                     help=tr("Deja que otro Jayth de tu red use la gráfica o la RAM de este equipo para un modelo enorme. "
                             "Se apaga al cerrar Jayth. Windows puede preguntar si el motor puede usar la red: permítelo "
                             "solo en redes privadas."))
        self._rpc_show()
        self.field(v, "rpc_port", tr("Puerto para prestar este equipo"), "int", min=1024, max=65535)
        self.field(v, "llama_extra_args", tr("Argumentos extra del motor (avanzado)"), "text", placeholder="-sm row -ts 3,1",
                   help=tr("Se añaden al encender el modelo con llama-server. Ejemplos: «-sm row -ts 3,1» reparte entre dos gráficas "
                           "en proporción 3 a 1; «--numa distribute» ayuda en servidores con dos procesadores; «-ot exps=CPU» deja "
                           "los expertos de un modelo MoE en la RAM. Jayth no deja cambiar el modelo, la dirección ni el puerto."))
        self._section(v, tr("Descargas"))
        self.field(v, "download_connections", tr("Conexiones simultáneas al descargar modelos"), "int", min=1, max=16,
                   help=tr("Varias conexiones aprovechan mejor tu internet (como un gestor de descargas). Pon 1 si tu red "
                        "o tu router van mal con muchas conexiones a la vez."))

    # ---- permisos recordados («Permitir siempre» en las tarjetas de permiso)
    def _perm_show(self):
        keys = core.SET.snapshot().get("always_allow") or []
        names = []
        for k in keys:
            kind, _, val = k.partition(":")
            if kind == "peligro" and val in T.DANGER_KINDS:
                names.append(T.DANGER_KINDS[val][0])
            elif kind == "cat":
                names.append(T.CATEGORIES.get(val, val))
        self.perm_lbl.setText(", ".join(names) if names else tr("Ninguno."))
        self.perm_btn.setVisible(bool(names))

    def _perm_forget(self):
        self._save("always_allow", [])
        self._perm_show()

    # ---- voces naturales (voice.py)
    _TTS_JOB = {"running": False, "text": "", "error": ""}

    def _tts_show(self):
        """Estado de la voz: qué voz sonará (o suena) en el idioma de la prueba, si falta prepararla o la clave, y los
        campos de Azure solo cuando se eligió Azure."""
        from . import voice as V
        job = SettingsDialog._TTS_JOB
        try:
            cfg = core.SET.snapshot()
            eng, _g = V.choice(cfg)
            ready = V.kokoro_ready()
            sp = self._tts_sp
            playing = sp is not None and sp.speaking()
            best = V.plan(cfg, self.tts_lang.currentData())["kind"]     # con «Automática», qué voz saldría ahora
            self.tts_prep.setVisible((eng == "kokoro" or (eng == "auto" and best == "system")) and not ready and not job["running"])
            self.tts_fix.setVisible(ready and not job["running"])
            self.tts_del.setVisible(ready and not job["running"])
            for row in self.az_rows:
                row.setVisible(eng == "azure")
            for row in getattr(self, "api_rows", ()):
                row.setVisible(eng == "api")
            if getattr(self, "vpanel", None) is not None:
                self.vpanel.set_mode(eng)
            self.tts_try.setText(tr("Detener") if playing else tr("Probar la voz"))
            if job["running"]:
                text = tr("Preparando las voces naturales: %s") % job["text"]
            elif job["error"]:
                text = tr("No se pudieron preparar: %s") % job["error"]
            elif playing and sp.now:
                text = tr("Sonando: %s") % sp.now
                if sp.error():                             # la natural no arrancó: suena la del sistema, y el porqué
                    text += "\n" + tr("No se pudo leer con la voz elegida: %s") % sp.error()
            else:
                p = V.plan(cfg, self.tts_lang.currentData())
                lines = [tr("Sonará: %s") % V.describe(p)]
                if p["note"]:
                    lines.append(p["note"])
                if V.slow_note(cfg, p):
                    lines.append(V.slow_note(cfg, p))
                elif eng == "auto" and not ready and p["kind"] == "system":
                    lines.append(tr("«Preparar las voces naturales» las descarga una vez (unos 400 MB) y ya funcionan sin internet."))
                err = sp.error() if sp is not None else ""
                if sp is not None and sp.note and sp.note not in lines and sp.note != err:
                    lines.append(sp.note)
                if err:
                    lines.append(tr("No se pudo leer con la voz elegida: %s") % err)
                text = "\n".join(lines)
            self.tts_lbl.setText(text)
            if not job["running"] and not playing and time.time() > self._tts_until:
                self._tts_timer.stop()
        except RuntimeError:                               # la ventana de Ajustes ya se cerró
            pass

    def _tts_prepare(self):
        from . import voice as V
        import threading
        job = SettingsDialog._TTS_JOB
        if job["running"]:
            return
        if V.choice(core.SET.snapshot())[0] == "system":   # quien prepara las naturales quiere oírlas: «Automática»
            combo = self.tts_voice_box.findChild(QComboBox)
            if combo is not None:
                combo.setCurrentIndex(max(0, combo.findData("auto")))
        job.update(running=True, text=tr("empezando…"), error="")

        def prog(done, total, phase=""):
            if total:
                job["text"] = "%d %% · %s" % (int(100 * done / total), i18n.size(total))
            elif phase:
                job["text"] = str(phase)[:80]

        def work():
            try:
                V.ensure_kokoro(prog)
            except Exception as e:
                job["error"] = str(e)
            finally:
                job["running"] = False
        threading.Thread(target=work, daemon=True).start()
        self._tts_timer.start()
        self._tts_show()

    def _tts_reinstall(self):
        """Vuelve a crear el Python aislado de las voces naturales (el modelo, ya comprobado, se conserva)."""
        from . import voice as V
        if QMessageBox.question(self, tr("Reinstalar las voces naturales"),
                                tr("Se vuelve a preparar el programa de las voces naturales (unos minutos; el modelo ya "
                                   "descargado se conserva). ¿Continuar?")) != QMessageBox.StandardButton.Yes:
            return
        if self._tts_sp is not None:
            self._tts_sp.stop()
        V.reset_kokoro_env()
        self._tts_prepare()

    def _tts_remove(self):
        """Quita las voces naturales de este equipo (~700 MB); se pueden volver a preparar cuando se quiera."""
        from . import voice as V
        if QMessageBox.question(self, tr("Quitar las voces naturales"),
                                tr("Se borran de este equipo las voces naturales (unos 700 MB). Se leerá con la voz del "
                                   "sistema hasta que las vuelvas a preparar. ¿Quitarlas?")) != QMessageBox.StandardButton.Yes:
            return
        if self._tts_sp is not None:
            self._tts_sp.stop()
        ok = V.remove_kokoro()
        if V.choice(core.SET.snapshot())[0] == "kokoro":     # sin ellas, «Natural» no tendría con qué leer
            combo = self.tts_voice_box.findChild(QComboBox)
            if combo is not None:
                combo.blockSignals(True)
                combo.setCurrentIndex(max(0, combo.findData("auto")))
                combo.blockSignals(False)
            self._save("tts_voice", "auto")
        SettingsDialog._TTS_JOB.update(error="" if ok else tr("No se pudieron borrar todos los archivos; cierra y abre Jayth y vuelve a intentarlo."))
        self._tts_show()

    def _tts_try(self):
        """Lee una frase de prueba en el idioma elegido junto al botón, con la voz de Ajustes; si ya suena, la detiene."""
        from .desktop import speaker
        from . import voice as V
        sp = self._tts_sp = speaker()
        if sp.speaking():
            sp.stop()
            return self._tts_show()
        lang = self.tts_lang.currentData()
        sp.speak(V.SAMPLES[lang], core.SET.snapshot().get("voice_rate", 0.0), lang=lang)
        self._tts_until = time.time() + 4
        self._tts_timer.start()
        self._tts_show()

    # ---- compartir el modelo de este equipo con otros de la red
    def _share_row(self, v):
        """Solo si esta versión del agente sabe hacerlo (core.share_info). Siempre con clave: se enseña para copiarla."""
        self.share_box = None
        if not hasattr(core, "share_info") or "share_model" not in core.DEFAULTS:
            return
        self.field(v, "share_model", tr("Compartir el modelo con tus otros equipos"), "bool",
                   help=tr("Otro Jayth, o cualquier programa que admita un servidor compatible con OpenAI, podrá usar el modelo de "
                           "este equipo desde tu red, siempre con la clave. Se deja de compartir al cerrar %s o al apagar el modelo. "
                           "Windows puede preguntar si se permite la conexión: acéptala solo en redes privadas.") % APP_NAME)
        self.share_box = QWidget()
        g = QVBoxLayout(self.share_box)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(6)
        self.share_lbl = lbl("", "faint")
        self.share_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.share_url = btn(tr("Copiar la dirección"), None, lambda: self._share_copy("url"), "acc_copiar")
        self.share_key = btn(tr("Copiar la clave"), None, lambda: self._share_copy("key"), "acc_copiar")
        g.addWidget(self.share_lbl)
        g.addLayout(buttons(self.share_url, self.share_key))
        v.addWidget(self.share_box)
        self._share_show()

    def _share_show(self):
        if getattr(self, "share_box", None) is None:
            return
        on = bool(core.SET.snapshot().get("share_model"))
        info = core.share_info(core.SET.snapshot()) if on else {}
        urls = info.get("urls") or []
        n = int(info.get("lanes") or 1)
        many = tr("Atiende hasta a %d personas a la vez.") % n if n > 1 else tr("Atiende de uno en uno: los demás esperan su turno.")
        self.share_lbl.setText("\n".join(x for x in (
            tr("Escribe en el otro equipo, en Ajustes › Modelos › Proveedor: %s") % "  ·  ".join(urls) if urls else "",
            many if urls else "", info.get("why") or "") if x))
        self.share_url.setVisible(bool(urls))
        self.share_key.setVisible(bool(info.get("key")))
        self.share_box.setVisible(on)

    def _share_copy(self, what):
        info = core.share_info(core.SET.snapshot())
        text = info.get("key") if what == "key" else (info.get("urls") or [""])[0]
        if text:
            QApplication.clipboard().setText(text)
            self._say(tr("Copiado."))

    # ---- prestar este equipo a otro Jayth (ggml-rpc-server)
    def _rpc_show(self):
        h = core.RPC_HOST
        if h.running():
            port = int(core.SET.snapshot().get("rpc_port") or 50052)
            ips = h.addresses() or ["?"]
            self.rpc_btn.setText(tr("Dejar de prestarlo"))
            self.rpc_lbl.setText(tr("Prestando este equipo. En el otro Jayth, escribe en «Repartir el modelo con otros equipos de "
                                    "la red»: %s. La conexión no lleva contraseña: úsalo solo en tu red de casa o de la oficina.")
                                 % "  ·  ".join("%s:%d" % (ip, port) for ip in ips))
        else:
            self.rpc_btn.setText(tr("Prestar este equipo"))
            self.rpc_lbl.clear()
        self.rpc_lbl.setVisible(bool(self.rpc_lbl.text()))

    def _rpc_toggle(self):
        h = core.RPC_HOST
        if h.running():
            h.stop()
        else:
            err = h.start()
            if err:
                self._rpc_show()
                self.rpc_lbl.setText(err)
                self.rpc_lbl.show()
                return
        self._rpc_show()

    # ---- ajuste medido del motor (ajuste.py)
    def _tune_show(self):
        from . import ajuste
        job = ajuste.JOB
        busy = bool(job and job["running"])
        self.tune_btn.setVisible(not busy)
        self.tune_cancel.setVisible(busy)
        if busy:
            self.tune_lbl.setText(tr("Optimizando: %s") % job["text"])
        elif job and job.get("error"):
            self.tune_lbl.setText(tr("No se pudo optimizar: %s") % job["error"])
        else:
            rep = core.SET.snapshot().get("tuning") or {}
            self.tune_lbl.setText(tr("Última optimización (%s, %s): %s") % (rep["date"], rep.get("model", ""), ajuste.summary(rep)) if rep
                                  else tr("Aún sin optimizar: %s usa valores calculados. «Optimizar» mide tu equipo de verdad.") % APP_NAME)

    def _tune(self):
        from . import ajuste
        if core.SET.snapshot().get("llm_mode") == "external":
            return QMessageBox.information(self, APP_NAME, tr("La optimización es para modelos locales."))
        was = core.LLM_MGR.mine()
        if was:
            r = QMessageBox.question(self, tr("Optimizar para este equipo"),
                                     tr("Para medir bien, %s apaga el modelo unos minutos y lo vuelve a encender al terminar. ¿Seguir?") % APP_NAME,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes or not ok_to_cut(self, tr("Optimizar para este equipo")):
                return
            core.LLM_MGR.stop()

        def done(job):
            if was:
                core.LLM_MGR.start()
        ajuste.start(done=done)
        self._tune_timer = QTimer(self, interval=500, timeout=self._tune_tick)
        self._tune_timer.start()
        self._tune_show()

    def _tune_tick(self):
        from . import ajuste
        self._tune_show()
        if ajuste.JOB and not ajuste.JOB["running"]:
            self._tune_timer.stop()
            if ajuste.JOB.get("report"):
                QTimer.singleShot(0, lambda: self._rebuild("Rendimiento"))     # se ven los valores nuevos (hilos, flash attention…)

    def _tune_cancel(self):
        from . import ajuste
        if ajuste.JOB:
            ajuste.JOB["stop"].set()

    def p_agent(self, v):
        self.field(v, "mode", tr("Permisos por defecto"), "choice", choices=[(d, k) for k, d in A.MODES.items()])
        self.field(v, "workspace", tr("Carpeta de trabajo del modo Chat"), "dir")
        self.field(v, "auto_allow_commands", tr("Comandos que se permiten sin preguntar"), "list", height=90,
                   placeholder="git status\nnpm test\npython -m pytest",
                   help=tr("Uno por línea. Se aplica si el comando empieza así y no encadena otros (; | &). Las acciones delicadas "
                           "preguntan aparte (abajo, las que ya permitiste siempre)."))
        self.field(v, "approval_timeout", tr("Si no respondes a un permiso"), "choice",
                   choices=[(tr("Esperar mi respuesta"), 0), (tr("Denegarlo a los 5 minutos y seguir"), 5),
                            (tr("Denegarlo a los 10 minutos y seguir"), 10), (tr("Denegarlo a los 30 minutos y seguir"), 30),
                            (tr("Denegarlo a la hora y seguir"), 60)],
                   help=tr("Para dejar a %s trabajando solo: si nadie responde, esa acción no se hace, el agente sigue con el "
                           "resto de la tarea y al final te dice qué quedó pendiente de tu permiso. Con sus preguntas espera lo "
                           "mismo: luego sigue con lo que no depende de tu respuesta y te la repite al final.") % APP_NAME)
        self.perm_lbl = lbl("", "faint")
        self.perm_btn = btn(tr("Olvidarlos"), None, self._perm_forget, "acc_eliminar")
        self._action(v, tr("Permisos que diste para siempre"), self.perm_btn, self.perm_lbl,
                     help=tr("Cuando %s pida permiso, «Permitir siempre» lo guarda aquí y no vuelve a preguntar por ese tipo de "
                             "acción en ninguna conversación.") % APP_NAME)
        self._perm_show()
        self._section(v, tr("Límites"))
        self._limit(v, "max_steps", tr("Máximo de pasos por tarea"), "steps", 1, 5000,
                    tr("Automático: sin un tope que estorbe; el agente se detiene si deja de avanzar."))
        self.field(v, "command_timeout", tr("Tiempo máximo de cada comando"), "int", min=5, max=3600, suffix=" s")
        self._limit(v, "max_tool_output", tr("Máximo de texto que recibe el modelo de cada acción"), "tool_output", 1000, 1_000_000,
                    tr("Automático: según la memoria de conversación del modelo que uses."), suffix=tr(" caracteres"))
        self.field(v, "vision", tr("Enviar capturas e imágenes al modelo (si tiene visión)"), "bool")
        self._limit(v, "keep_images", tr("Imágenes recientes que recuerda"), "images", 0, 50,
                    tr("Automático: más cuanta más memoria de conversación tenga el modelo."))

    def _limit(self, v, key, label, prof, lo, hi, auto, **kw):
        """Un tope del agente. Si ya sabe calcularlo según el modelo (0 = automático de fábrica), se ofrece así y se dice en
        cuánto queda ahora; si no, el número de siempre."""
        if core.DEFAULTS.get(key) != 0:
            return self.field(v, key, label, "int", min=lo, max=hi, **kw)
        box = self.field(v, key, label, "int", min=0, max=hi, special=tr("automático"), help=auto, **kw)

        def now():
            try:
                from . import capacidad
                n = capacidad.perfil(dict(core.SET.snapshot(), **{key: 0}))[prof]
            except Exception:                        # sin modelo elegido todavía
                return
            box.help_lbl.setText(auto + " " + tr("Con el modelo de ahora: %s.") % "{:,}".format(n).replace(",", " "))
        self._with_hw(now)
        return box

    @staticmethod
    def _with_hw(cb):
        """Llama a cb cuando ya se sabe qué equipo es: detectar la gráfica tarda segundos y no puede parar la ventana."""
        if core._HW:
            return cb()
        run_bg(core._hardware, lambda _r: cb())

    def p_tools(self, v):
        self.field(v, "web_access", tr("Permitir el acceso a internet (buscar, leer páginas y descargar)"), "bool")
        self.field(v, "computer_control", tr("Permitir el control del ordenador (ratón, teclado, capturas)"), "bool")
        self.field(v, "tools_mode", tr("Herramientas que se cargan"), "choice",
                   choices=[(tr("Solo las que necesita cada tarea (recomendado)"), "auto"), (tr("Todas siempre"), "all")],
                   help=tr("Con solo las necesarias, el modelo tiene más memoria para la conversación, responde antes y se equivoca "
                           "menos; el agente activa las demás en cuanto las necesita. «Todas siempre» gasta unas 6000 palabras más "
                           "de contexto en cada conversación."))
        self._section(v, tr("Herramientas disponibles"), tr("Las que desmarques no las usará el agente. Pasa el ratón por una para ver qué hace."))
        off = set(core.SET.snapshot()["tools_disabled"])
        cats = {}
        for name, t in T.TOOLS.items():
            cats.setdefault(t["category"], []).append(name)
        blocks = []
        for cat, names in cats.items():
            bw = QWidget()
            box = QVBoxLayout(bw)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(5)
            h = QLabel(T.CATEGORIES.get(cat, cat))
            h.setStyleSheet("font-weight:600")
            box.addWidget(h)
            for n in names:
                cb = QCheckBox(T.TOOL_LABELS.get(n, n))      # nombre comprensible; el interno, en el tooltip
                cb.setChecked(n not in off)
                cb.setToolTip("%s\n(%s)" % (T.TOOLS[n]["description"], n))
                cb.toggled.connect(lambda on, n=n: self._toggle_tool(n, on))
                box.addWidget(cb)
            box.addStretch(1)
            blocks.append(bw)
        v.addWidget(Columns(blocks))                         # dos columnas; una sola si los nombres no caben enteros
        self._section(v, tr("Búsqueda web"))
        self.field(v, "search_provider", tr("Buscador"), "choice",
                   choices=[(tr("Automático (DuckDuckGo o Bing, sin clave)"), "auto"), (tr("Brave Search (necesita clave)"), "brave"), (tr("SearXNG (tu propio buscador)"), "searxng")])
        self.field(v, "brave_key", tr("Clave de Brave Search"), "secret", help=tr("Gratis en api.search.brave.com para uso personal."))
        self.field(v, "searxng_url", tr("URL de SearXNG"), "text", placeholder="http://127.0.0.1:8888")
        from .conectores_ui import services_grid
        self._section(v, tr("Servicios con tu cuenta"),
                      tr("Opcional: conecta servicios en línea para que el agente trabaje con ellos (Gmail, Drive, Notion, "
                           "Higgsfield…). Inicias sesión tú en la página de cada servicio; %s no ve tu contraseña y guarda el permiso "
                           "cifrado en este equipo. Lo que cambie algo en tu cuenta (enviar, publicar, gastar créditos) siempre te lo "
                           "pregunta.") % APP_NAME)
        self.svc_grid = services_grid(lambda: QTimer.singleShot(0, self._mcp_render))
        v.addWidget(self.svc_grid)
        self._section(v, tr("Conectores MCP"),
                      tr("Amplían lo que puede hacer el agente con herramientas externas (archivos, GitHub, bases de datos, navegador, "
                        "Notion…) mediante el estándar Model Context Protocol. Pueden ser un programa de tu equipo o un servicio "
                        "remoto con su dirección; si pide iniciar sesión, se abre su página."))
        self.mcp_box = QVBoxLayout()
        self.mcp_box.setSpacing(6)
        v.addLayout(self.mcp_box)
        self._mcp_render()
        f = QFrame()
        f.setObjectName("noteBox")
        g = QGridLayout(f)
        g.setContentsMargins(12, 10, 12, 10)
        g.setVerticalSpacing(6)
        title = QLabel(tr("Añadir conector"))
        title.setStyleSheet("font-weight:600")
        g.addWidget(title, 0, 0)
        self.mcp_tpl = narrow(ElideCombo())
        self.mcp_tpl.setAccessibleName(tr("Plantillas"))
        self.mcp_tpl.addItem(tr("Plantillas…"), None)
        for t in MCP_TEMPLATES:
            self.mcp_tpl.addItem(t["label"], t)
        self.mcp_tpl.activated.connect(self._mcp_template)
        g.addWidget(self.mcp_tpl, 0, 1)
        self.mcp_kind = narrow(ElideCombo())
        self.mcp_kind.setAccessibleName(tr("Tipo de conector"))
        self.mcp_kind.addItem(tr("Programa de este equipo"), "local")
        self.mcp_kind.addItem(tr("Servicio remoto (dirección web)"), "remote")
        self.mcp_kind.currentIndexChanged.connect(self._mcp_kind_changed)
        self.mcp_name = QLineEdit()
        self.mcp_name.setPlaceholderText(tr("Nombre (p. ej. Archivos)"))
        g.addWidget(self.mcp_name, 1, 0)
        g.addWidget(self.mcp_kind, 1, 1)
        self.mcp_cmd = QLineEdit()
        self.mcp_cmd.setPlaceholderText(tr("Comando (p. ej. npx, uvx o python)"))
        self.mcp_args = QLineEdit()
        self.mcp_args.setPlaceholderText(tr("Argumentos (p. ej. -y @modelcontextprotocol/server-filesystem C:\\Users\\tú\\Documents)"))
        self.mcp_env = QLineEdit()
        self.mcp_env.setPlaceholderText(tr("Variables (opcional): CLAVE=valor; OTRA=valor"))
        self.mcp_url = QLineEdit()
        self.mcp_url.setPlaceholderText(tr("Dirección del servicio (p. ej. https://servicio.com/mcp)"))
        self.mcp_hdr = QLineEdit()
        self.mcp_hdr.setPlaceholderText(tr("Clave o token (opcional): se envía como «Authorization: Bearer …»"))
        self.mcp_hdr.setEchoMode(QLineEdit.Password)
        g.addWidget(self.mcp_cmd, 2, 0, 1, 2)
        g.addWidget(self.mcp_args, 3, 0, 1, 2)
        g.addWidget(self.mcp_env, 4, 0, 1, 2)
        g.addWidget(self.mcp_url, 5, 0, 1, 2)
        g.addWidget(self.mcp_hdr, 6, 0, 1, 2)
        self.mcp_res = lbl("", "faint")
        g.addWidget(self.mcp_res, 7, 0)
        g.addWidget(btn(tr("Añadir y probar"), "primary", self._mcp_add, "acc_anadir"), 7, 1, Qt.AlignRight)
        v.addWidget(f)
        self._mcp_kind_changed()

    def _mcp_kind_changed(self, *_):
        remote = self.mcp_kind.currentData() == "remote"
        for w in (self.mcp_cmd, self.mcp_args, self.mcp_env):
            w.setVisible(not remote)
        for w in (self.mcp_url, self.mcp_hdr):
            w.setVisible(remote)

    def _mcp_template(self, i):
        t = self.mcp_tpl.itemData(i)
        if not t:
            return
        self.mcp_name.setText(t["name"])
        self.mcp_kind.setCurrentIndex(1 if t.get("url") else 0)
        ws = core.SET.snapshot().get("workspace") or os.path.expanduser("~")
        if t.get("url"):
            self.mcp_url.setText(t["url"])
            self.mcp_hdr.clear()
        else:
            self.mcp_cmd.setText(t["command"])
            self.mcp_args.setText(" ".join(('"%s"' % a if " " in a else a) for a in [x.replace("{carpeta}", ws) for x in t["args"]]))
            self.mcp_env.setText(t.get("env", ""))
        self.mcp_res.setText(t.get("note", ""))
        self.mcp_tpl.setCurrentIndex(0)

    def _mcp_render(self):
        from . import harness
        while self.mcp_box.count():
            it = self.mcp_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        servers = [s for s in core.SET.snapshot().get("mcp_servers") or [] if not s.get("catalog")]   # los del catálogo, en sus fichas
        if not servers:
            self.mcp_box.addWidget(lbl(tr("Aún no hay conectores. Elige una plantilla abajo o añade el tuyo."), "faint"))
        for s in servers:
            row = QFrame()
            row.setObjectName("noteBox")
            h = QHBoxLayout(row)
            h.setContentsMargins(12, 6, 6, 6)
            srv = harness.MCP.get(s["name"])
            err = harness.MCP_STATUS.get(s["name"])
            if not s.get("enabled", True):
                state, col = tr("○ desactivado"), C["faint"]
            elif srv:
                state, col = tr("● conectado · %d herramientas") % len(srv.tools), C["ok"]
            elif err:
                state, col = tr("✗ no conecta"), C["bad"]
            else:
                state, col = tr("○ sin conectar"), C["faint"]
            full = s.get("url") or ("%s %s" % (s.get("command", ""), " ".join(s.get("args") or [])))
            short = lambda a: ("…" + os.sep + os.path.basename(a.rstrip("\\/"))) if os.path.isabs(a) and len(a) > 32 else a
            where = s.get("url") or " ".join([os.path.basename(s.get("command", ""))] + [short(a) for a in s.get("args") or []])
            info = lbl("<b>%s</b>  <span style='color:%s'>%s</span><br><span style='color:%s'>%s</span>%s" % (
                html_escape(s["name"]), col, state, C["faint"], html_escape(where[:140]),
                ("<br><span style='color:%s'>%s</span>" % (C["bad"], html_escape(short_paths(err)[:220])))
                if err and not srv and s.get("enabled", True) else ""))
            tip = full
            if srv and srv.tools:
                tip += "\n\n" + tr("Herramientas:\n%s") % "\n".join("• %s — %s" % (t["name"], (t.get("description") or "")[:80]) for t in srv.tools[:40])
            info.setToolTip(tip)
            h.addWidget(info, 1)
            if s.get("auth") == "oauth":
                from . import oauth
                if oauth.signed_in(s["url"]):
                    h.addWidget(btn(tr("Cerrar sesión"), None, lambda _=False, s=s: (oauth.logout(s["url"]), self._mcp_update(s["name"], reconnect=True))))
                else:
                    h.addWidget(btn(tr("Iniciar sesión"), "primary", lambda _=False, s=s: self._mcp_login(s), "hub_conectar"))
            cb = QCheckBox(tr("Activo"))
            cb.setChecked(s.get("enabled", True))
            cb.toggled.connect(lambda on, n=s["name"]: self._mcp_update(n, enabled=on))
            h.addWidget(cb)
            h.addWidget(btn(tr("Reconectar"), None, lambda _=False, n=s["name"]: self._mcp_update(n, reconnect=True), "acc_refrescar"))
            h.addWidget(btn(tr("Quitar"), "danger", lambda _=False, n=s["name"]: self._mcp_update(n, remove=True)))
            self.mcp_box.addWidget(row)

    def _mcp_update(self, name, enabled=None, remove=False, reconnect=False):
        from . import harness
        servers = [dict(s) for s in core.SET.snapshot().get("mcp_servers") or [] if not (remove and s["name"] == name)]
        for s in servers:
            if s["name"] == name and enabled is not None:
                s["enabled"] = enabled
        core.SET.update({"mcp_servers": servers})
        if reconnect and name in harness.MCP:
            harness.MCP.pop(name).stop()
        run_bg(lambda: harness.mcp_sync(servers), lambda r: self._mcp_render())

    def _mcp_add(self):
        import shlex
        from . import harness
        name = self.mcp_name.text().strip()
        remote = self.mcp_kind.currentData() == "remote"
        if remote:
            url = self.mcp_url.text().strip()
            if not name or not re.match(r"(?i)https?://", url):
                return self.mcp_res.setText(tr("Escribe un nombre y una dirección que empiece por https://"))
            entry = {"name": name, "url": url, "enabled": True}
            tok = self.mcp_hdr.text().strip()
            if tok:
                entry["headers"] = {"Authorization": tok if " " in tok else "Bearer " + tok}
        else:
            cmd = self.mcp_cmd.text().strip()
            if not name or not cmd:
                return self.mcp_res.setText(tr("Escribe un nombre y un comando."))
            if cmd in ("npx", "node") and not shutil.which("npx"):
                return self.mcp_res.setText(tr("Este conector necesita Node.js. Instálalo desde nodejs.org y vuelve a intentarlo."))
            if cmd == "uvx" and not shutil.which("uvx"):
                return self.mcp_res.setText(tr("Este conector necesita uv (docs.astral.sh/uv). Instálalo y vuelve a intentarlo."))
            try:
                args = [a.strip('"') for a in shlex.split(self.mcp_args.text(), posix=False)]
            except ValueError:
                args = self.mcp_args.text().split()
            env = {}
            for part in re.split(r"[;\n]", self.mcp_env.text()):
                if "=" in part:
                    k, val = part.split("=", 1)
                    env[k.strip()] = val.strip()
            entry = {"name": name, "command": cmd, "args": args, "enabled": True}
            if env:
                entry["env"] = env
        servers = [s for s in core.SET.snapshot().get("mcp_servers") or [] if s["name"] != name] + [entry]
        core.SET.update({"mcp_servers": servers})
        self.mcp_res.setText(tr("Conectando… (la primera vez npx o uvx pueden tardar en descargar el conector)") if not remote else
                             tr("Conectando… si el servicio pide iniciar sesión, se abrirá su página en tu navegador."))

        def work():
            if remote and not entry.get("headers"):        # ¿pide iniciar sesión con una cuenta? (OAuth del estándar MCP)
                from . import oauth
                wa = oauth.probe(entry["url"])
                if wa is not None:
                    entry["auth"] = "oauth"
                    core.SET.update({"mcp_servers": servers})
                    oauth.login(entry["url"], www_auth=wa)
            return harness.mcp_sync(servers)

        def done(st):
            if isinstance(st, Exception):
                self.mcp_res.setText("✗ %s" % st)
            elif st.get(name):
                self.mcp_res.setText(tr("✗ No se pudo conectar: %s") % st[name][:220])
            else:
                n = len(harness.MCP[name].tools) if name in harness.MCP else 0
                self.mcp_res.setText(tr("✓ Conectado: %d herramientas disponibles para el agente.") % n)
                for w in (self.mcp_name, self.mcp_cmd, self.mcp_args, self.mcp_env, self.mcp_url, self.mcp_hdr):
                    w.clear()
            self._mcp_render()
        run_bg(work, done)

    def _mcp_login(self, s):
        """Iniciar sesión en un conector remoto añadido a mano que pide cuenta."""
        from . import harness, oauth
        self.mcp_res.setText(tr("Inicia sesión en la ventana del navegador que se abrió…"))
        run_bg(lambda: (oauth.login(s["url"]), harness.MCP.pop(s["name"], None), harness.mcp_sync(core.SET.snapshot().get("mcp_servers") or []))[2],
               lambda r: (self.mcp_res.setText(("✗ %s" % r) if isinstance(r, Exception) else tr("✓ Sesión iniciada en %s.") % s["name"]),
                          self._mcp_render()))

    def _toggle_tool(self, name, on):
        off = set(core.SET.snapshot()["tools_disabled"])
        off.discard(name) if on else off.add(name)
        self._save("tools_disabled", sorted(off))

    def p_music(self, v):
        from .musica_ui import MusicPanel
        self.music_panel = MusicPanel(self, v)

    def p_images(self, v):
        from . import imagegen as IG, provision as P
        from .imagen_ui import ImageInstallBox
        self.field(v, "image_gen", tr("Permitir que el agente cree imágenes"), "bool",
                   help=tr("Las crea cuando se lo pides o cuando una tarea las necesita (una web, una presentación…). Cada una "
                           "se aprueba como el resto de acciones de escritura y aparece en el chat.") + "\n" +
                   tr("Si el modelo de texto que usas ya crea imágenes por sí mismo, las hace él."))
        self._section(v, tr("Modelo de imagen"),
                      tr("Licencias: stable-diffusion.cpp y TAESDXL son MIT; FLUX.2 [klein] 4B, Z-Image Turbo, Qwen3 4B y Segmind Vega "
                         "son Apache-2.0. Ambas permiten también el uso comercial. Registro de la última imagen: %s") % IG.LOG)
        self.field(v, "image_model", tr("Modelo elegido"), "choice",
                   choices=[(tr("Automático (según tu equipo)"), "auto")] +
                           [("%s · %s · %s" % (m["name"], P.fmt_bytes(IG.total_size(m)), m["license"]), m["id"]) for m in IG.MODELS],
                   help=tr("En automático: Segmind Vega RT (rápido) sin tarjeta gráfica y FLUX.2 [klein] con ella. FLUX.2 y Z-Image "
                           "comparten el lector de la descripción: si instalas los dos, descarga menos."))
        self.img_box = ImageInstallBox(removable=True)
        v.addWidget(self.img_box)
        self._section(v, tr("Imágenes creadas"))
        self.field(v, "image_size", tr("Tamaño de las imágenes"), "choice",
                   choices=[(tr("Automático (según tu equipo)"), "auto"), (tr("512 px (más rápido)"), "512"), ("768 px", "768"),
                            (tr("1024 px (más detalle)"), "1024")],
                   help=tr("El lado de una imagen cuadrada; las horizontales y verticales tienen los mismos píxeles. En automático, "
                           "512 px sin tarjeta gráfica y 1024 px con ella."))
        self.field(v, "image_dir", tr("Carpeta donde se guardan"), "dir",
                   help=tr("Vacío: la carpeta «%s» dentro de la carpeta de trabajo o del proyecto.") % tr("imagenes"))

    # ---- conocimiento local (conocimiento.py)
    def p_knowledge(self, v):
        from . import conocimiento as KN, provision as P
        self._section(v, tr("Buscador por significado"),
                      tr("Elige carpetas (notas, documentos, proyectos) y el agente buscará en ellas por significado, sin tener "
                         "que leerlas enteras: ideal con modelos locales, que tienen poca memoria de conversación. Todo se queda "
                         "en tu equipo."))
        self.kn_model = lbl("")
        self.kn_install = btn(tr("Instalar (%s)") % P.fmt_bytes(KN.EMB["size"]), "primary", self._kn_install, "acc_descargar")
        box = QVBoxLayout()
        box.setSpacing(8)
        box.addWidget(self.kn_model)
        box.addLayout(buttons(self.kn_install))
        v.addLayout(box)
        self._section(v, tr("Carpetas de conocimiento"))
        self.kn_list = QVBoxLayout()
        self.kn_list.setSpacing(6)
        v.addLayout(self.kn_list)
        r = buttons()
        r.addWidget(btn(tr("Añadir carpeta…"), None, self._kn_add, "acc_anadir"))
        v.addLayout(r)
        self._section(v, tr("Índice"))
        self.kn_stats = lbl("")
        r = buttons()
        self.kn_btn = btn(tr("Actualizar el índice"), None, self._kn_index, "acc_refrescar")
        self.kn_cancel = btn(tr("Cancelar"), None, self._kn_stop)
        r.addWidget(self.kn_btn)
        r.addWidget(self.kn_cancel)
        box = QVBoxLayout()
        box.setSpacing(8)
        box.addWidget(self.kn_stats)
        box.addLayout(r)
        v.addLayout(box)
        self.field(v, "knowledge_auto", tr("Actualizar el índice al abrir %s") % APP_NAME, "bool",
                   help=tr("Solo vuelve a leer los archivos nuevos o cambiados."))
        self._kn_timer = QTimer(self, interval=500, timeout=self._kn_refresh)
        self._kn_render()
        self._kn_refresh()

    def _kn_render(self):
        from . import conocimiento as KN
        while self.kn_list.count():
            w = self.kn_list.takeAt(0).widget()
            if w:
                w.deleteLater()
        fs = KN.folders()
        if not fs:
            self.kn_list.addWidget(lbl(tr("Aún no hay carpetas. Añade las que quieras que el agente pueda consultar."), "faint"))
        for f in fs:
            row = QFrame()
            row.setObjectName("noteBox")
            h = QHBoxLayout(row)
            h.setContentsMargins(10, 4, 4, 4)
            h.addWidget(lbl(f), 1)
            h.addWidget(btn(tr("Quitar"), "danger", lambda _=False, f=f: self._kn_remove(f)))
            self.kn_list.addWidget(row)

    def _kn_add(self):
        from . import conocimiento as KN
        d = QFileDialog.getExistingDirectory(self, tr("Carpeta de conocimiento"), os.path.expanduser("~"))
        if not d:
            return
        d = os.path.normpath(d)
        fs = KN.folders()
        if d not in fs:
            core.SET.update({"knowledge_folders": fs + [d]})
        self._kn_render()
        if KN.installed():
            self._kn_index()

    def _kn_remove(self, f):
        from . import conocimiento as KN
        core.SET.update({"knowledge_folders": [x for x in KN.folders() if x != f]})
        self._kn_render()
        if KN.installed():
            self._kn_index()                   # olvida lo que ya no está en ninguna carpeta

    def _kn_install(self):
        from . import conocimiento as KN
        KN.install()
        self._kn_timer.start()
        self._kn_refresh()

    def _kn_index(self):
        from . import conocimiento as KN
        if not KN.installed():
            return self._kn_refresh()
        KN.start_index()
        self._kn_timer.start()
        self._kn_refresh()

    def _kn_stop(self):
        from . import conocimiento as KN
        if KN.INDEX_JOB and KN.INDEX_JOB.get("running"):
            KN.INDEX_JOB["stop"].set()
        elif KN.JOB is not None and not KN.JOB.finished:
            KN.JOB.cancel()

    def _kn_refresh(self):
        from . import conocimiento as KN, provision as P
        job, ij = KN.JOB, KN.INDEX_JOB
        downloading = job is not None and not job.finished
        indexing = bool(ij and ij.get("running"))
        if KN.installed():
            self.kn_model.setText(tr("✓ Instalado: Qwen3-Embedding 0.6B (Apache-2.0), en tu equipo."))
        elif downloading:
            self.kn_model.setText(tr("Instalando: %s") % P.describe_overall(job.overall()))
        elif job is not None and job.error:
            self.kn_model.setText(tr("No se pudo instalar: %s") % job.error)
        else:
            self.kn_model.setText(tr("Hace falta descargarlo una vez (%s). Entiende español, inglés, portugués y muchos más idiomas.")
                                  % P.fmt_bytes(KN.EMB["size"]))
        self.kn_install.setVisible(not KN.installed() and not downloading)
        st = KN.stats()
        if indexing:
            txt = tr("Actualizando: %s") % ij["text"]
        elif ij and ij.get("error"):
            txt = tr("No se pudo actualizar: %s") % ij["error"]
        elif st["chunks"]:
            txt = tr("%d archivos · %d fragmentos · actualizado %s") % (st["files"], st["chunks"], core.SET.snapshot().get("knowledge_indexed") or "—")
            last = (ij or {}).get("result") or {}
            if last.get("offline"):                # el disco no está conectado: lo suyo se conserva, no hay que volver a leerlo
                txt += "\n" + tr("Sin conectar ahora (lo ya leído se conserva): %s") % ", ".join(last["offline"])
            if last.get("failed"):
                txt += "\n" + tr("%d archivos no se pudieron leer; se intentará de nuevo la próxima vez.") % last["failed"]
        else:
            txt = tr("Vacío.") if KN.installed() else tr("Se crea al instalar el buscador y elegir carpetas.")
        self.kn_stats.setText(txt)
        self.kn_btn.setVisible(KN.installed() and bool(KN.folders()) and not indexing)
        self.kn_cancel.setVisible(indexing or downloading)
        if not indexing and not downloading and self._kn_timer.isActive():
            self._kn_timer.stop()
            if KN.installed() and KN.folders() and job is not None and job.finished and not job.error and not st["chunks"]:
                self._kn_index()               # recién instalado: primer índice

    def p_data(self, v):
        self._section(v, tr("Qué sale de este equipo"))
        for ico, col, text in leaves(core.SET.snapshot()):
            r = QHBoxLayout()
            r.setSpacing(10)
            g = QLabel()
            g.setPixmap(pix(ico, C[col], 16))
            r.addWidget(g, 0, Qt.AlignTop)
            r.addWidget(lbl(text), 1)
            v.addLayout(r)
        self._section(v, tr("En este equipo"))
        r = QHBoxLayout()
        r.addWidget(lbl(tr("Conversaciones, ajustes y claves: %s") % paths.HOME, "faint"), 1)
        r.addWidget(btn(tr("Abrir carpeta"), cb=lambda: osys.open_path(paths.HOME), ico="act_carpeta_abierta"))
        v.addLayout(r)
        self._section(v, tr("Conversaciones"))
        n = len(core.SESSIONS)
        r = QHBoxLayout()
        r.addWidget(btn(tr("Exportar conversaciones (Markdown)…"), cb=self._export, ico="acc_descargar"))
        r.addStretch(1)
        v.addLayout(r)
        b = btn(tr("Buscando imágenes sin usar…"), cb=self._clean_images, ico="acc_eliminar")
        b.setEnabled(False)
        r = QHBoxLayout()
        r.addWidget(b)
        r.addStretch(1)
        v.addLayout(r)

        def count():                                 # aparte: hay que mirar todas las conversaciones
            imgs = unused_images()
            return len(imgs), sum(os.path.getsize(f) for f in imgs if os.path.isfile(f))

        def show(res):
            n, size = res if isinstance(res, tuple) else (0, 0)
            try:
                b.setText(tr("Liberar espacio: borrar %d imágenes sin usar (%s)") % (n, HW.human(size)) if n else
                          tr("No hay imágenes sin usar que borrar"))
                b.setEnabled(bool(n))
            except RuntimeError:                     # la ventana ya se cerró
                pass
        run_bg(count, show)
        r = QHBoxLayout()
        r.addWidget(btn(tr("Borrar todas las conversaciones (%d)…") % n, "danger", self._delete_all))
        r.addStretch(1)
        v.addLayout(r)

    def _export(self):
        d = QFileDialog.getExistingDirectory(self, tr("Exportar conversaciones a…"), os.path.expanduser("~"))
        if d:
            QMessageBox.information(self, tr("Exportado"), tr("%d conversaciones exportadas a %s") % (export_conversations(d), d))

    def _clean_images(self):
        for f in unused_images():
            try:
                os.remove(f)
            except OSError:
                pass
        self._rebuild("Datos y privacidad")

    def _delete_all(self):
        n = len(core.SESSIONS)
        if QMessageBox.question(self, tr("Borrar todo"), tr("Se borrarán permanentemente %d conversaciones (las de Chat y las de tus proyectos). "
                                "No se puede deshacer. ¿Continuar?") % n) != QMessageBox.StandardButton.Yes:
            return
        for s in list(core.SESSIONS.values()):
            s.delete()
        self._rebuild("Datos y privacidad")

    def p_log(self, v):
        self.log = QPlainTextEdit(core.LLM_MGR.tail(300) or tr("(vacío)"))
        self.log.setObjectName("mono")
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(380)
        v.addWidget(self.log)
        v.addWidget(lbl(tr("Comando: %s") % " ".join(core.LLM_MGR.command()), "faint"))
        r = QHBoxLayout()
        r.addWidget(btn(tr("Actualizar"), cb=lambda: self.log.setPlainText(core.LLM_MGR.tail(300) or tr("(vacío)")), ico="acc_refrescar"))
        r.addStretch(1)
        v.addLayout(r)

    def p_keys(self, v):
        g = QGridLayout()
        g.setHorizontalSpacing(24)
        for i, (k, d) in enumerate(SHORTCUTS):
            kl = QLabel(keys_text(k))
            kl.setStyleSheet("font-family: '%s'; color:%s" % (osys.mono_font(), C["acc"]))
            kl.setWordWrap(True)
            g.addWidget(kl, i, 0)
            g.addWidget(lbl(d), i, 1)
        g.setColumnStretch(0, 2)
        g.setColumnStretch(1, 3)
        v.addLayout(g)

    def p_about(self, v):
        cfg = core.SET.snapshot()
        head = QHBoxLayout()
        lg = QLabel()
        from .theme import logo
        lg.setPixmap(logo(64))
        head.addWidget(lg)
        tl = QVBoxLayout()
        n = QLabel(APP_NAME)
        n.setStyleSheet(theme.css("font-size:18pt; font-weight:700"))
        tl.addWidget(n)
        tl.addWidget(lbl(tr("Agente de IA local para tu escritorio · versión %s") % __version__, "muted"))
        tl.addWidget(lbl(tr("Creado por Ing. Jeison Tuiran"), "muted"))
        head.addLayout(tl, 1)
        v.addLayout(head)
        lic = QVBoxLayout()
        h = lbl(tr("El nombre «Jayth» y su logotipo son la marca del proyecto: las versiones modificadas deben llevar otro nombre."), "faint")
        lic.addLayout(name_with_help(lbl(tr("Software libre con licencia GNU GPL-3.0 · Copyright (C) 2026 Ing. Jeison Tuiran."), "faint"), h))
        lic.addWidget(h)
        lic.addSpacing(6)
        lic.addLayout(buttons(
            btn(tr("Ver la licencia"), cb=lambda: webbrowser.open("https://github.com/%s/blob/main/LICENSE" % REPO), ico="est_info"),
            btn(tr("Política de marca"), cb=lambda: webbrowser.open("https://github.com/%s/blob/main/MARCA.md" % REPO), ico="est_info")))
        v.addLayout(lic)
        commit = local_commit()
        v.addWidget(lbl(tr("Código: %s%s\nMotor: llama.cpp %s\nDatos: %s") % (paths.APP_DIR, (" · " + commit[:7]) if commit else "", cfg["llama_tag"] or "", paths.HOME), "faint"))
        r = buttons()
        r.addWidget(btn(tr("Actualizaciones"), cb=lambda: self.go("Actualizaciones"), ico="acc_refrescar"))
        r.addWidget(btn(tr("Abrir en GitHub"), cb=lambda: webbrowser.open("https://github.com/" + REPO), ico="acc_abrir_externo"))
        v.addLayout(r)
        self._section(v, tr("Comentarios"))
        r = buttons()
        from .feedback import FeedbackDialog
        r.addWidget(btn(tr("Informar de un error…"), cb=lambda: run_dialog(FeedbackDialog(self, "error")), ico="est_error"))
        r.addWidget(btn(tr("Sugerir una mejora…"), cb=lambda: run_dialog(FeedbackDialog(self, "idea")), ico="vfx_magia"))
        v.addLayout(r)
        self._section(v, tr("Apoyar a %s") % APP_NAME,
                      tr("%s es gratis, sin anuncios ni cuentas, y lo mantiene una sola persona. Si te resulta útil, puedes apoyarlo "
                         "con una aportación, con una estrella en GitHub o contándoselo a alguien.") % APP_NAME)
        r = buttons()
        from . import support_url
        r.addWidget(btn(tr("Apoyar a %s") % APP_NAME, cb=lambda: webbrowser.open(support_url(i18n.LANG)), ico="mat_corazon"))
        r.addWidget(btn(tr("Dar una estrella en GitHub"), cb=lambda: webbrowser.open("https://github.com/" + REPO), ico="acc_abrir_externo"))
        v.addLayout(r)

    def go(self, key):
        """Muestra la página `key` (su nombre interno)."""
        for i in range(self.nav.count()):
            if self.nav.item(i).data(Qt.UserRole) == key:
                self.nav.setCurrentRow(i)
                return

    def p_updates(self, v):
        """Todo lo que se actualiza: Jayth, sus componentes (motores, modelos de imágenes, voz y memoria, entornos de
        Python) y los modelos de texto."""
        self._section(v, APP_NAME)
        v.addWidget(lbl(tr("Versión instalada: %s") % __version__, "muted"))
        self.upd = lbl("", "muted")
        self.upd.hide()
        r = buttons()
        r.addWidget(btn(tr("Buscar actualizaciones"), cb=self._check_updates, ico="acc_refrescar"))
        box = QVBoxLayout()                    # el resultado de la búsqueda aparece bajo los botones (sin banda vacía antes)
        box.setSpacing(8)
        box.addLayout(r)
        box.addWidget(self.upd)
        v.addLayout(box)
        self.field(v, "auto_update_check", tr("Avisarme cuando haya una versión nueva de %s") % APP_NAME, "bool")
        self.field(v, "auto_install_updates", tr("Descargar las actualizaciones en segundo plano e instalarlas al cerrar %s") % APP_NAME, "bool",
                   help=tr("No interrumpe lo que estés haciendo. Si quieres tenerla antes, pulsa «Reiniciar para actualizar» en la "
                           "barra lateral cuando te venga bien."))
        self._section(v, tr("Motores y modelos"),
                      tr("Lo que %s usa por dentro para cada cosa: el motor de los modelos (llama.cpp), el de las imágenes, "
                           "los modelos de imágenes, voz y memoria, y los entornos de Python del dictado, las voces naturales y el "
                           "análisis de datos. Cuando sale una versión mejor se instala al lado de la que funciona, se comprueba "
                           "que arranca y solo entonces se usa; si algo falla, sigues con la que tenías. Todo se descarga de "
                           "fuentes oficiales y se comprueba su huella SHA-256.") % APP_NAME)
        self.field(v, "comp_mode", tr("Cuando haya una versión nueva"), "choice",
                   choices=[(tr("Avisarme (recomendado)"), "avisar"), (tr("Instalarla sola en segundo plano"), "auto"),
                            (tr("Nada: la busco yo cuando quiera"), "manual")],
                   help=tr("Para todos los componentes; cada uno puede tener el suyo en la lista de abajo. Se busca una vez "
                           "por semana. De los motores solo se ofrecen versiones con al menos un día publicadas."))
        self.field(v, "comp_keep", tr("Versiones anteriores"), "choice",
                   choices=[(tr("Conservar la anterior para poder volver a ella (recomendado)"), "anterior"),
                            (tr("Borrarlas al actualizar, para ahorrar espacio"), "ultima"),
                            (tr("Conservarlas todas"), "todas")],
                   help=tr("Si el modelo no arranca con un motor recién actualizado, %s vuelve solo al anterior (si lo "
                           "conservas).") % APP_NAME)
        from .componentes_ui import UpdatesPanel
        self.comp_panel = UpdatesPanel(self, v)
        self._section(v, tr("Modelos de texto"))
        self.field(v, "model_news", tr("Avisarme cuando se publique una versión nueva de mis modelos"), "bool",
                   help=tr("Busca en Hugging Face versiones más recientes de la misma familia, tamaño y variante (p. ej. de Gemma 3 12B a Gemma 4 12B)."))

    def _check_updates(self):
        self.upd.show()
        from . import updater
        if updater.installed()["kind"] == "store":
            return self.upd.setText(tr("Las actualizaciones de %s llegan por la Microsoft Store.") % APP_NAME)
        self.upd.setText(tr("Consultando GitHub…"))

        def done(r):
            if isinstance(r, Exception):
                return self.upd.setText(tr("No se pudo consultar GitHub (¿sin internet?)."))
            if not r:
                return self.upd.setText(tr("✓ Tienes la última versión de %s.") % APP_NAME)
            self.upd.setText(tr("Hay una versión nueva (%s): «%s».\nSe descarga en segundo plano; cuando esté lista, pulsa «Reiniciar para "
                                "actualizar» en la barra lateral o se instalará al cerrar %s.") % (r.get("date") or r.get("version"), r["message"], APP_NAME))
            win = self.parent()
            if hasattr(win, "_got_app_news"):
                win._got_app_news(r, False)
        run_bg(updater.check_app, done)

    def _restart_llm(self):
        if not ok_to_cut(self, tr("Reiniciar el modelo")):
            return
        core.LLM_MGR.stop()
        err = core.LLM_MGR.start()
        if err:
            QMessageBox.warning(self, APP_NAME, err)
        self.banner.hide()
