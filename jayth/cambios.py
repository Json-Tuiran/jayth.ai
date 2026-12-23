# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Cambios de un proyecto con Git, para Jayth Code: qué archivos cambiaron desde la última versión guardada, qué líneas, y
guardar una versión (un commit) en este equipo. Nunca sube nada.

Las funciones de arriba no tocan la ventana (se llaman desde un hilo); el diálogo, abajo."""
import os, shutil, subprocess
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit, QLineEdit, QSplitter,
                               QWidget)
from . import APP_NAME, core, osys
from .theme import C, css as _scaled
from .i18n import tr
from .wizard import btn, lbl, run_bg
from .widgets import help_button

MAX_FILES, MAX_DIFF = 500, 400_000
KINDS = {"A": tr("nuevo"), "M": tr("cambiado"), "D": tr("borrado"), "R": tr("cambió de nombre"), "U": tr("en conflicto")}


# ---------------------------------------------------------------- Git
def _git(folder, *args, ok=(0,), extra=()):
    """Ejecuta Git en la carpeta y devuelve su salida (bytes). Sin ventana, sin preguntar nada por la consola y sin lanzar los
    programas que el propio repositorio pueda llevar apuntados para mirar cambios (uno bajado de internet no es de fiar)."""
    exe = shutil.which("git")
    if not exe:
        raise FileNotFoundError("git")
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", LC_ALL="C", GIT_LITERAL_PATHSPECS="1")
    r = subprocess.run([exe, "-C", folder, "-c", "core.fsmonitor=false", "-c", "core.quotepath=false", *extra, *args],
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=60, env=env, creationflags=osys.NO_WINDOW)
    if r.returncode not in ok:
        raise OSError((r.stderr or r.stdout).decode("utf-8", "replace").strip() or "git %d" % r.returncode)
    return r.stdout


def status(folder):
    """{"root", "branch", "files": [{"path", "old", "kind", "add", "rem"}], "more"} de esa carpeta, o None si no hay Git o no es
    un repositorio. Las rutas son relativas a "root"."""
    try:
        root = _git(folder, "rev-parse", "--show-toplevel").decode("utf-8", "replace").strip()
        root = os.path.normpath(root)
        raw = _git(folder, "status", "--porcelain=v1", "-z", "-b", "--untracked-files=all", "--", ".").decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return None
    parts, files, branch, i = raw.split("\0"), [], "", 0
    while i < len(parts):
        p = parts[i]
        i += 1
        if p.startswith("## "):
            branch = p[3:].split("...")[0].replace("No commits yet on ", "")
        elif len(p) > 3:
            xy, path, old = p[:2], p[3:], ""
            if "R" in xy or "C" in xy:
                old = parts[i] if i < len(parts) else ""
                i += 1
            kind = "U" if "U" in xy or xy in ("AA", "DD") else "A" if xy == "??" or "A" in xy else "R" if "R" in xy else "D" if "D" in xy else "M"
            files.append({"path": path, "old": old, "kind": kind, "add": None, "rem": None})
    out = {"root": root, "branch": branch, "files": files[:MAX_FILES], "more": max(0, len(files) - MAX_FILES)}
    try:                                                 # líneas de más y de menos
        nums = _git(root, "diff", "--numstat", "-z", "--no-renames", "--no-ext-diff", "--no-textconv", _base(root)).decode("utf-8", "replace")
        by = {f["path"]: f for f in files}
        for l in nums.split("\0"):
            t = l.split("\t", 2)
            if len(t) == 3 and t[2] in by and t[0].isdigit():
                by[t[2]].update(add=int(t[0]), rem=int(t[1]))
    except (OSError, subprocess.SubprocessError):
        pass
    return out


def _base(root):
    """Con qué se compara: la última versión guardada o, si aún no hay ninguna, nada."""
    try:
        _git(root, "rev-parse", "--verify", "-q", "HEAD")
        return "HEAD"
    except OSError:
        return "4b825dc642cb6eb9a060e54bf8d69288fbee4904"           # el árbol vacío de Git


def diff(root, f):
    """La diferencia de un archivo, como texto (líneas con «+» y «-»)."""
    if f["kind"] == "A":
        full = os.path.join(root, f["path"])
        try:
            with open(full, "rb") as fh:
                raw = fh.read(MAX_DIFF)
        except OSError as e:
            return str(e)
        if b"\0" in raw[:8000]:
            return tr("No es un archivo de texto.")
        return "\n".join("+" + l for l in raw.decode("utf-8", "replace").splitlines())
    names = [f["path"]] + ([f["old"]] if f["old"] else [])
    raw = _git(root, "diff", "--no-color", "--no-ext-diff", "--no-textconv", "-M", _base(root), "--", *names)[:MAX_DIFF].decode("utf-8", "replace")
    lines = raw.splitlines()
    if any(l.startswith("Binary files ") for l in lines[:8]):
        return tr("No es un archivo de texto.")
    at = next((i for i, l in enumerate(lines) if l.startswith("@@")), None)
    return "\n".join(lines[at:]) if at is not None else tr("Sin líneas distintas.")


class NoIdentity(Exception):
    """Git no sabe a nombre de quién guardar."""


def commit(root, files, message, name="", email=""):
    """Guarda una versión solo con esos archivos (lo demás se queda como estaba)."""
    names = [n for f in files for n in (f["path"], f["old"]) if n]
    who = ("-c", "user.name=" + name, "-c", "user.email=" + email) if name and email else ()
    if not who:
        try:
            _git(root, "var", "GIT_COMMITTER_IDENT", extra=("-c", "user.useConfigOnly=true"))
        except OSError:
            raise NoIdentity()
    _git(root, "add", "-A", "--", *names)
    _git(root, "commit", "-m", message, "--", *names, extra=who)
    if who:                                              # la próxima vez ya lo sabe (solo en este proyecto)
        _git(root, "config", "--local", "user.name", name)
        _git(root, "config", "--local", "user.email", email)
    return _git(root, "rev-parse", "--short", "HEAD").decode().strip()


# ---------------------------------------------------------------- ventana
class _Lines(QSyntaxHighlighter):
    def highlightBlock(self, text):
        col = {"+": C["ok"], "-": C["bad"], "@": C["info"]}.get(text[:1])
        if col:
            f = QTextCharFormat()
            f.setForeground(QColor(col))
            self.setFormat(0, len(text), f)


class ChangesDialog(QDialog):
    """Lo que cambió desde la última versión: la lista, la diferencia del elegido y «Guardar versión»."""
    open_file = Signal(str)
    saved = Signal(str)

    def __init__(self, parent, folder, st):
        super().__init__(parent)
        self.folder, self.st = folder, st
        self.setWindowTitle(tr("Cambios del proyecto"))
        self.resize(980, 620)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 14)
        v.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(4)
        self.head = lbl("", "h1", wrap=False)
        top.addWidget(self.head)
        top.addWidget(help_button(tr("Lo que ha cambiado desde la última versión que guardaste con Git. Al guardar otra, podrás volver a este "
                                     "punto cuando quieras. Se queda en tu equipo: %s no sube nada.") % APP_NAME))
        top.addStretch(1)
        self.branch = lbl(st["branch"], "faint", wrap=False)
        self.branch.setToolTip(tr("Rama de Git"))
        top.addWidget(self.branch)
        v.addLayout(top)
        sp = QSplitter(Qt.Horizontal)
        self.list = narrow_list(QListWidget())
        self.list.setAccessibleName(tr("Archivos que cambiaron"))
        self.list.currentRowChanged.connect(self._pick)
        self.list.itemChanged.connect(lambda _i: self._sync())
        self.list.itemDoubleClicked.connect(lambda it: self.open_file.emit(os.path.join(self.st["root"], it.data(Qt.UserRole)["path"])))
        sp.addWidget(self.list)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.view.setAccessibleName(tr("Diferencia"))
        self.view.setStyleSheet(_scaled("QPlainTextEdit { font-family: '%s'; font-size: 9.5pt; background: %s; }" % (osys.mono_font(), C["code"])))
        self.lines = _Lines(self.view.document())
        sp.addWidget(self.view)
        sp.setStretchFactor(0, 0)
        sp.setStretchFactor(1, 1)
        sp.setSizes([330, 620])
        v.addWidget(sp, 1)
        self.who = QWidget()                             # solo si Git no sabe quién eres
        wh = QHBoxLayout(self.who)
        wh.setContentsMargins(0, 0, 0, 0)
        self.name, self.mail = QLineEdit(core.SET.snapshot().get("user_name") or ""), QLineEdit()
        self.name.setPlaceholderText(tr("Tu nombre"))
        self.mail.setPlaceholderText(tr("Tu correo"))
        wh.addWidget(self.name)
        wh.addWidget(self.mail)
        self.who.hide()
        v.addWidget(self.who)
        row = QHBoxLayout()
        self.msg = QLineEdit()
        self.msg.setPlaceholderText(tr("Qué cambiaste, en una frase"))
        self.msg.setAccessibleName(self.msg.placeholderText())
        self.msg.textChanged.connect(lambda *_: self._sync())
        self.msg.returnPressed.connect(self._save)
        row.addWidget(self.msg, 1)
        self.b_save = btn(tr("Guardar versión"), "primary", self._save, "ui_check")
        self.b_save.setAutoDefault(False)
        row.addWidget(self.b_save)
        v.addLayout(row)
        self.state = lbl("", "muted")
        self.state.hide()
        v.addWidget(self.state)
        self._busy = False
        self._fill()

    def _fill(self):
        self.list.blockSignals(True)
        self.list.clear()
        for f in self.st["files"]:
            nums = "" if f["add"] is None else "   +%d −%d" % (f["add"], f["rem"])
            it = QListWidgetItem("%s\n%s%s" % (f["path"], KINDS[f["kind"]], nums))
            it.setToolTip((f["old"] + "  →  " if f["old"] else "") + f["path"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked if f["kind"] == "U" else Qt.Checked)
            it.setData(Qt.UserRole, f)
            it.setForeground(QColor({"A": C["ok"], "D": C["bad"], "U": C["warn"]}.get(f["kind"], C["tx"])))
            self.list.addItem(it)
        self.list.blockSignals(False)
        n = len(self.st["files"]) + self.st["more"]
        self.head.setText((tr("%d archivos cambiaron") % n if n != 1 else tr("1 archivo cambió")) if n else tr("Todo está guardado"))
        self.view.clear()
        if n:
            self.list.setCurrentRow(0)
        self._sync()

    def _chosen(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count()) if self.list.item(i).checkState() == Qt.Checked]

    def _sync(self):
        self.b_save.setEnabled(bool(not self._busy and self.msg.text().strip() and self._chosen()))

    def _pick(self, i):
        it = self.list.item(i)
        if it is None:
            return
        f, root = it.data(Qt.UserRole), self.st["root"]
        run_bg(lambda: diff(root, f), lambda r: self.list.currentRow() == i and self.view.setPlainText(str(r)))

    def _say(self, text, bad=False):
        self.state.setText(text)
        self.state.setStyleSheet("color:%s" % C["bad" if bad else "mut"])
        self.state.setVisible(bool(text))

    def _save(self):
        if not self.b_save.isEnabled():
            return
        files, msg, name, mail = self._chosen(), self.msg.text().strip(), self.name.text().strip(), self.mail.text().strip()
        if not self.who.isHidden() and not (name and "@" in mail):
            return self._say(tr("Escribe tu nombre y tu correo: Git los apunta en cada versión."), bad=True)
        ask = (name, mail) if not self.who.isHidden() else ("", "")
        self._busy = True
        self._sync()
        self._say(tr("Guardando…"))
        root, folder = self.st["root"], self.folder

        def work():
            commit(root, files, msg, *ask)
            return status(folder)

        def done(r):
            self._busy = False
            if isinstance(r, NoIdentity):
                self.who.show()
                self.name.setFocus()
                self._say(tr("Escribe tu nombre y tu correo: Git los apunta en cada versión."))
            elif isinstance(r, Exception):
                self._say(tr("No se pudo guardar: %s") % str(r)[:400], bad=True)
            else:
                self.st = r or dict(self.st, files=[], more=0)
                self.who.hide()
                self.msg.clear()
                self._fill()
                self._say(tr("Versión guardada en tu equipo: «%s».") % msg)
                self.saved.emit(msg)
            self._sync()
        run_bg(work, done)


def narrow_list(w):
    """Lista cuyas líneas largas se recortan por el centro (lo que importa de una ruta es el final)."""
    w.setTextElideMode(Qt.ElideMiddle)
    w.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    w.setMinimumWidth(180)
    w.setSpacing(1)
    return w
