"""Ajustes › Actualizaciones › Componentes: cada motor, modelo y entorno de Python instalado, con su versión, la nueva si
la hay, cómo se actualiza (en general o ese en concreto), volver a la versión anterior y liberar espacio."""
import time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QMessageBox
from . import core, i18n, componentes as CP, provision as P
from .i18n import tr
from .wizard import btn, lbl, run_bg
from .widgets import ElideCombo, SettingRow, buttons

MODE_TXT = (("", tr("Como el general")), ("auto", tr("Automático")), ("avisar", tr("Avisarme")), ("manual", tr("Solo cuando lo pida")))


def _when(ts):
    if not ts:
        return tr("nunca")
    return time.strftime("%d/%m/%Y %H:%M", time.localtime(ts))


def _measured(comps):
    """Añade a cada componente lo que ocupan sus versiones anteriores (en el mismo hilo que los lee: medir carpetas tarda)."""
    for c in comps:
        if c.get("prev"):
            c["freed"] = sum(CP.dir_size(p["path"]) for p in c["prev"]) if c["kind"] != "model" else \
                sum(CP._size(c["area"], CP._by_id(c["area"])[p["id"]]) for p in c["prev"] if p["id"] in CP._by_id(c["area"]))
    return comps


class UpdatesPanel:
    """La lista de componentes dentro de la página (v: el layout de la página)."""

    def __init__(self, dlg, v):
        self.dlg, self.rows, self.comps, self.checking = dlg, [], [], False
        top = QHBoxLayout()
        self.b_check = btn(tr("Buscar versiones nuevas ahora"), cb=self.check, ico="acc_refrescar")
        top.addWidget(self.b_check)
        top.addStretch(1)
        v.addLayout(top)
        self.state = lbl("", "faint")
        self.state.setWordWrap(True)
        v.addWidget(self.state)
        self.box = QVBoxLayout()
        self.box.setSpacing(0)
        v.addLayout(self.box)
        self.timer = QTimer(dlg, interval=600, timeout=self._tick)
        self.timer.start()
        self._busy_seen = ""
        self.refresh()

    # ---- datos
    def refresh(self):
        """Vuelve a leer lo instalado (sin internet) y conserva lo último que se supo de versiones nuevas."""
        run_bg(lambda: _measured(CP.components()), self._got)

    def check(self):
        if self.checking:
            return
        self.checking = True
        self.b_check.setEnabled(False)
        self.state.setText(tr("Buscando versiones nuevas…"))
        run_bg(lambda: _measured(CP.check()), self._checked)

    def _checked(self, r):
        self.checking = False
        self.b_check.setEnabled(True)
        if isinstance(r, Exception):
            self.state.setText(tr("No pude buscar versiones nuevas: %s") % r)
            return
        self._got(r)

    def _got(self, comps):
        if isinstance(comps, Exception):
            self.state.setText(tr("No pude leer los componentes: %s") % comps)
            return
        for c in comps:
            if "update" not in c:
                c["update"] = CP.LAST.get(c["id"])
        self.comps = comps
        self._render()

    # ---- vista
    def _render(self):
        while self.box.count():
            it = self.box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.rows = []
        cfg = core.SET.snapshot()
        n_up = sum(1 for c in self.comps if c.get("update"))
        if not self.checking:
            self.state.setText(tr("Última búsqueda: %s.%s") % (_when(cfg.get("comp_checked")),
                               (" " + tr("Hay %d con versión nueva.") % n_up) if n_up else ""))
        if not self.comps:
            self.box.addWidget(lbl(tr("Todavía no hay motores ni modelos instalados."), "muted"))
            return
        for c in self.comps:
            self.box.addWidget(self._row(c))

    def _row(self, c):
        box = SettingRow()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 11, 0, 11)
        bl.setSpacing(6)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        name = QLabel(c["name"])
        name.setObjectName("setLabel")
        name.setWordWrap(True)
        texts.addWidget(name)
        bits = [] if c["kind"] == "model" else [tr("Versión: %s") % (c["version"] or "?")]   # (un modelo ya dice cuál es en el nombre)
        if c.get("size"):
            bits.append(P.fmt_bytes(c["size"]))
        if c.get("note"):
            bits.append(c["note"])
        info = QLabel(" · ".join(bits))
        info.setObjectName("setHelp")
        info.setWordWrap(True)
        texts.addWidget(info)
        up = c.get("update")
        if up:
            extra = up.get("size") and (" (%s)" % P.fmt_bytes(up["size"])) or ""
            new = QLabel(tr("Versión nueva: %s%s") % (up["version"], extra))
            new.setObjectName("setHelp")
            new.setStyleSheet("color: %s;" % _acc())
            new.setWordWrap(True)
            texts.addWidget(new)
        if c.get("error"):
            e = QLabel(tr("No se pudo comprobar: %s") % c["error"])
            e.setObjectName("setHelp")
            e.setWordWrap(True)
            texts.addWidget(e)
        if c.get("prev"):
            pv = QLabel(tr("Versiones anteriores guardadas: %s") % ", ".join(p["version"] or "?" for p in c["prev"]))
            pv.setObjectName("setHelp")
            pv.setWordWrap(True)
            texts.addWidget(pv)
        mode = ElideCombo()
        for d, t in MODE_TXT:
            if c["kind"] == "text" and d == "auto":
                continue                                 # los modelos de texto nuevos solo se avisan
            mode.addItem(t, d)
        mode.setCurrentIndex(max(0, mode.findData((core.SET.snapshot().get("comp_modes") or {}).get(c["id"], ""))))
        mode.setFixedWidth(210)
        mode.setToolTip(tr("Cómo se actualiza este componente"))
        mode.currentIndexChanged.connect(lambda _, cid=c["id"], w=mode: self._set_mode(cid, w.currentData()))
        mode.setAccessibleName(tr("Cómo se actualiza este componente"))
        bl.addLayout(box.put(texts, None if c.get("own") else mode, Qt.AlignTop))
        acts = buttons()
        busy = CP.STATE.get("id") == c["id"] or any(q["id"] == c["id"] for q in CP.STATE.get("queue", []))
        if up and c["kind"] == "text":
            acts.addWidget(btn(tr("Ver %s") % up["version"], cb=lambda r=up.get("repo"): self._open_text(r), ico="ia_controlador"))
        elif up:
            b = btn(tr("Actualizar a %s") % up["version"], "primary", lambda cc=c: self._update(cc), "acc_descargar")
            b.setEnabled(not busy)
            acts.addWidget(b)
        if c.get("prev"):
            p0 = c["prev"][0]
            b = btn(tr("Volver a %s") % (p0["version"] or "?"), cb=lambda cc=c, p=p0: self._rollback(cc, p), ico="app_restaurar")
            b.setEnabled(not busy)
            acts.addWidget(b)
            b = btn(tr("Borrar las anteriores (%s)") % P.fmt_bytes(c.get("freed") or 0), "danger", lambda cc=c: self._purge(cc), "acc_eliminar")
            b.setEnabled(not busy)
            acts.addWidget(b)
        prog = lbl("", "muted")
        prog.setVisible(busy)
        acts.addWidget(prog)
        if acts.count() > 1 or busy:
            bl.addLayout(acts)
        box.cid, box.prog = c["id"], prog
        self.rows.append(box)
        return box

    def _tick(self):
        """Progreso de la actualización en curso; al terminar, la lista se vuelve a leer."""
        cur = CP.STATE.get("id") or ""
        for r in self.rows:
            if r.cid == cur:
                d, t, ph = CP.STATE.get("d", 0), CP.STATE.get("t", 0), CP.STATE.get("ph", "")
                r.prog.setVisible(True)
                r.prog.setText(tr("Actualizando… %s") % ("%d %%" % (100 * d / t) if t else (ph or "")))
        if self._busy_seen and not cur:
            self.refresh()
        self._busy_seen = cur

    # ---- acciones
    def _set_mode(self, cid, m):
        modes = dict(core.SET.snapshot().get("comp_modes") or {})
        if m:
            modes[cid] = m
        else:
            modes.pop(cid, None)
        self.dlg._save("comp_modes", modes)

    def _update(self, c):
        if c["kind"] == "engine" and any(s.run for s in core.SESSIONS.values()):
            QMessageBox.information(self.dlg, tr("Actualizar"), tr("El motor nuevo se instala al lado del que usas y se usará al "
                                                                  "volver a encender el modelo: el agente puede seguir trabajando."))
        CP.start_update(c)
        self._render()

    def _rollback(self, c, p):
        if self.checking:
            return
        self.checking = True                             # (mover carpetas y esperar a que acabe otra tarea puede tardar)
        self.b_check.setEnabled(False)
        self.box.parentWidget().setEnabled(False)
        self.state.setText(tr("Volviendo a %s…") % (p["version"] or "?"))

        def done(r):
            self.checking = False
            self.b_check.setEnabled(True)
            self.box.parentWidget().setEnabled(True)
            if isinstance(r, Exception):
                self.state.setText("")
                QMessageBox.warning(self.dlg, tr("Volver a la versión anterior"), str(r))
            else:
                self.state.setText(r or "")
            self.refresh()
        run_bg(lambda: CP.rollback(c, p["id"] if c["kind"] == "model" else p["version"]), done)

    def _purge(self, c):
        names = ", ".join(p["version"] or "?" for p in c["prev"])
        if QMessageBox.question(self.dlg, tr("Borrar las versiones anteriores"),
                                tr("Se borrarán de este equipo: %s.\nYa no podrás volver a ellas (sí descargarlas de nuevo). ¿Borrar?") % names) \
                != QMessageBox.StandardButton.Yes:
            return
        freed = CP.purge(c)
        self.state.setText(tr("Liberados %s.") % P.fmt_bytes(freed) if freed else
                           tr("Algunas versiones estaban en uso: se borrarán en cuanto se dejen de usar."))
        self.refresh()

    def _open_text(self, repo):
        main = self.dlg.parent()
        if repo and main is not None and hasattr(main, "setup"):
            self.dlg.close()
            main.setup("model", repo)


def _acc():
    from .theme import C
    return C["acc"]
