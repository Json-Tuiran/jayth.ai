# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Ventana de tareas programadas: lista con su próxima ejecución y formulario para crearlas o cambiarlas."""
import datetime
from PySide6.QtCore import Qt, QTime, QDate
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QListWidget, QListWidgetItem, QWidget,
                               QComboBox, QTimeEdit, QDateEdit, QCheckBox, QSpinBox, QMessageBox)
from . import APP_NAME, core, schedule as SC
from .wizard import btn, lbl, Form
from .widgets import ElideCombo, FlowLayout, named, title_help
from .i18n import tr

MODES = [("auto", tr("Automático: actúa sin preguntar (lo delicado siempre pide permiso)")),
         ("readonly", tr("Solo lectura: puede mirar y buscar, pero no cambia nada")),
         ("ask", tr("Preguntar: espera tu permiso antes de cada acción"))]


class TasksDialog(QDialog):
    def __init__(self, main=None):
        super().__init__(main)
        self.main = main
        self.setWindowTitle(tr("Tareas programadas"))
        self.resize(900, 620)
        self.cur = None
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        left = QWidget()
        left.setObjectName("sidebar")
        left.setFixedWidth(290)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(10, 14, 10, 10)
        t = QLabel(tr("Tus tareas"))
        t.setObjectName("h1")
        lv.addLayout(title_help(t, tr("%s hace el encargo solo a su hora y te avisa al terminar. Las tareas se ejecutan mientras %s esté abierto "
                                      "(también minimizado en la bandeja); si a esa hora estaba cerrado, se hacen al abrirlo.") % (APP_NAME, APP_NAME)))
        self.lst = QListWidget()
        self.lst.setObjectName("history")
        self.lst.setAccessibleName(tr("Tus tareas"))
        self.lst.setWordWrap(True)
        self.lst.currentRowChanged.connect(self._pick)
        lv.addWidget(self.lst, 1)
        lv.addWidget(btn(tr("Nueva tarea"), None, self._new, "acc_anadir"))
        root.addWidget(left)
        right = QWidget()
        v = QVBoxLayout(right)
        v.setContentsMargins(22, 16, 22, 14)
        v.setSpacing(7)
        self.e_name = QLineEdit()
        v.addWidget(named(self.e_name, tr("Nombre")))
        self.e_name.setPlaceholderText(tr("Ej.: Resumen de noticias"))
        v.addWidget(self.e_name)
        self.e_prompt = QPlainTextEdit()
        v.addWidget(named(self.e_prompt, tr("Qué debe hacer")))
        self.e_prompt.setPlaceholderText(tr("Ej.: Busca las noticias de hoy sobre inteligencia artificial y hazme un resumen de 5 puntos con sus enlaces."))
        v.addWidget(self.e_prompt, 1)
        row = QHBoxLayout()
        self.kind = QComboBox()
        row.addWidget(named(self.kind, tr("Cuándo")))
        for k, l in SC.KINDS:
            self.kind.addItem(l, k)
        self.kind.currentIndexChanged.connect(self._sync_kind)
        row.addWidget(self.kind, 1)
        self.l_at = QLabel(tr("a las"))
        row.addWidget(self.l_at)
        self.time = QTimeEdit(QTime(9, 0))
        self.time.setDisplayFormat("HH:mm")
        self.time.setAccessibleName(tr("Hora"))
        row.addWidget(self.time)
        self.date = QDateEdit(QDate.currentDate())
        self.date.setDisplayFormat("dd/MM/yyyy")
        self.date.setCalendarPopup(True)
        self.date.setAccessibleName(tr("Fecha"))
        row.addWidget(self.date)
        self.every = QSpinBox()
        self.every.setRange(5, 10080)
        self.every.setValue(60)
        self.every.setSuffix(tr(" minutos"))
        row.addWidget(self.every)
        v.addLayout(row)
        self.days_w = QWidget()
        dl = QHBoxLayout(self.days_w)
        dl.setContentsMargins(0, 0, 0, 0)
        self.days = []
        for i, d in enumerate(SC.DAYS):
            cb = QCheckBox(d[:3])
            cb.setToolTip(d)
            cb.setAccessibleName(d)
            dl.addWidget(cb)
            self.days.append(cb)
        dl.addStretch(1)
        v.addWidget(self.days_w)
        self.mode = ElideCombo()                 # (en francés e italiano, lo que explica cada opción ensanchaba la ventana)
        self.mode.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.mode.setMinimumContentsLength(24)
        v.addWidget(named(self.mode, tr("Cómo actúa")))
        for k, l in MODES:
            self.mode.addItem(l, k)
        v.addWidget(self.mode)
        self.on = QCheckBox(tr("Tarea activa"))
        self.on.setChecked(True)
        v.addWidget(self.on)
        self.info = lbl("", "faint")
        v.addWidget(self.info)
        self.msg = lbl("", "faint")
        v.addWidget(self.msg)
        acts = FlowLayout(spacing=8)              # en su fila: con las de abajo no cabían en todos los idiomas
        self.b_run = btn(tr("Ejecutar ahora"), None, self._run_now, "hub_lanzar")
        acts.addWidget(self.b_run)
        self.b_open = btn(tr("Ver último resultado"), None, self._open_last)
        acts.addWidget(self.b_open)
        v.addLayout(acts)
        foot = QHBoxLayout()
        self.b_del = btn(tr("Quitar"), "danger", self._delete)
        foot.addWidget(self.b_del)
        foot.addStretch(1)
        foot.addWidget(btn(tr("Guardar"), "primary", self._save))
        foot.addWidget(btn(tr("Cerrar"), None, self.accept))
        v.addLayout(foot)
        root.addWidget(right, 1)
        self.form = Form(self, self._values, self._save, lambda: self.e_name.text().strip())
        self._reload()
        if self.lst.count():
            self.lst.setCurrentRow(0)
        else:
            self._new()

    def _reload(self, select=None):
        self.lst.blockSignals(True)
        self.lst.clear()
        for t in SC.all_tasks():
            state = (tr("Próxima: %s") % SC.when_text(t.get("next"))) if t.get("enabled", True) and t.get("next") else \
                (tr("Hecha") if t.get("kind") == "once" and t.get("last_run") and not t.get("last_error") else tr("En pausa"))
            it = QListWidgetItem("%s\n%s · %s" % (t["name"], SC.describe(t), state))
            it.setData(Qt.UserRole, t["id"])
            self.lst.addItem(it)
            if t["id"] == select:
                self.lst.setCurrentItem(it)
        self.lst.blockSignals(False)

    def _task(self):
        return next((t for t in SC.all_tasks() if t["id"] == self.cur), None)

    def _pick(self, row):
        want = self.lst.item(row).data(Qt.UserRole) if row >= 0 else None
        if want != self.cur and not self.form.leave():
            return self._select(self.cur)
        self.cur = want
        self._select(want)                          # (guardar rehace la lista y deja marcado lo guardado)
        t = self._task()
        if not t:
            return
        self.e_name.setText(t["name"])
        self.e_prompt.setPlainText(t["prompt"])
        self.kind.setCurrentIndex(max(0, self.kind.findData(t.get("kind", "daily"))))
        h, m = SC._hm(t)
        self.time.setTime(QTime(h, m))
        try:
            d = datetime.date.fromisoformat(t.get("date") or "")
            self.date.setDate(QDate(d.year, d.month, d.day))
        except ValueError:
            self.date.setDate(QDate.currentDate())
        self.every.setValue(int(t.get("every_min") or 60))
        for i, cb in enumerate(self.days):
            cb.setChecked(i in (t.get("days") or []))
        self.mode.setCurrentIndex(max(0, self.mode.findData(t.get("mode") or "auto")))
        self.on.setChecked(t.get("enabled", True))
        last = (tr("Última vez: %s. ") % SC.when_text(t["last_run"])) if t.get("last_run") else tr("Aún no se ha ejecutado. ")
        self.info.setText(last + (tr("Próxima: %s.") % SC.when_text(t["next"]) if t.get("enabled", True) and t.get("next") else "") +
                          ("\n⚠ " + tr("Falló: %s") % " ".join(str(t["last_error"]).split())[:200] if t.get("last_error") else ""))
        for b in (self.b_del, self.b_run):
            b.show()
        self.b_open.setVisible(bool(t.get("last_session")) and t["last_session"] in core.SESSIONS)
        self.msg.setText("")
        self._sync_kind()
        self.form.mark()

    def _select(self, tid):
        """Marca en la lista la tarea que se está editando (ninguna, si es nueva)."""
        self.lst.blockSignals(True)
        self.lst.setCurrentRow(next((i for i in range(self.lst.count()) if self.lst.item(i).data(Qt.UserRole) == tid), -1))
        self.lst.blockSignals(False)

    def done(self, r):
        if self.form.leave():                       # Cerrar, Esc y la × pasan todos por aquí
            super().done(r)

    def _new(self):
        if not self.form.leave():
            return
        self.cur = None
        self._select(None)
        self.e_name.clear()
        self.e_prompt.clear()
        self.kind.setCurrentIndex(self.kind.findData("daily"))
        self.time.setTime(QTime(9, 0))
        self.date.setDate(QDate.currentDate())
        for cb in self.days:
            cb.setChecked(False)
        self.on.setChecked(True)
        self.info.setText("")
        for b in (self.b_del, self.b_run, self.b_open):
            b.hide()
        self._sync_kind()
        self.form.mark()
        self.e_name.setFocus()

    def _sync_kind(self, *_):
        k = self.kind.currentData()
        self.date.setVisible(k == "once")
        self.every.setVisible(k == "interval")
        self.time.setVisible(k != "interval")
        self.l_at.setVisible(k != "interval")
        self.days_w.setVisible(k == "weekly")

    def _values(self):
        k = self.kind.currentData()
        d = self.date.date()
        return dict(name=self.e_name.text().strip(), prompt=self.e_prompt.toPlainText().strip(), kind=k,
                    time=self.time.time().toString("HH:mm"), date="%04d-%02d-%02d" % (d.year(), d.month(), d.day()),
                    days=[i for i, cb in enumerate(self.days) if cb.isChecked()], every_min=self.every.value(),
                    mode=self.mode.currentData(), enabled=self.on.isChecked())

    def _save(self):
        val = self._values()
        if not val["name"] or not val["prompt"]:
            return self.msg.setText(tr("La tarea necesita un nombre y saber qué debe hacer."))
        if val["kind"] == "weekly" and not val["days"]:
            return self.msg.setText(tr("Marca al menos un día de la semana."))
        if self.cur and self._task():
            SC.update(self.cur, **val)
        else:
            t = SC.new_task(val["name"], val["prompt"], val["kind"], val["time"], val["date"], val["days"], val["every_min"], val["mode"])
            t["enabled"] = val["enabled"]
            if val["kind"] == "once" and not t["next"]:
                return self.msg.setText(tr("Esa fecha y hora ya han pasado."))
            SC.add(t)
            self.cur = t["id"]
        self.form.mark()
        self._reload(self.cur)
        self._pick(self.lst.currentRow())
        self.msg.setText(tr("✓ Tarea guardada."))
        return True

    def _delete(self):
        t = self._task()
        if t and QMessageBox.question(self, tr("Quitar tarea"), tr("¿Quitar la tarea «%s»?") % t["name"]) == QMessageBox.StandardButton.Yes:
            SC.remove(t["id"])
            self.form.mark()
            self._reload()
            if self.lst.count():
                self.lst.setCurrentRow(0)
            else:
                self._new()

    def _run_now(self):
        t = self._task()
        if not t or self.main is None:
            return
        if self.form.state() != self.form.clean:         # se prueba lo que está escrito, no la versión de antes
            if not self._save():
                return
            t = self._task()
        err = self.main.run_task(t, manual=True)
        self.msg.setText(("✗ %s" % err) if err else tr("✓ En marcha. Te aviso cuando termine; el resultado queda en el historial."))
        self._reload(self.cur)

    def _open_last(self):
        t = self._task()
        if t and self.main is not None and t.get("last_session") in core.SESSIONS and self.form.leave():
            self.accept()
            self.main.open_task_result(t["last_session"])
