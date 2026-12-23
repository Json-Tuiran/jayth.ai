"""Ajustes › Música: el modelo de música (elegir, descargar, quitar), su licencia y lo que hace falta en el equipo. La
música la crea el agente cuando se la pides (generate_music); la lógica está en musica.py."""
import os, threading
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QVBoxLayout, QMessageBox
from . import core, i18n, musica as M
from .i18n import tr
from .wizard import btn, lbl, run_bg
from .widgets import ElideCombo, buttons
from .voces_ui import _row

JOB = {"running": False, "text": "", "error": ""}


class MusicPanel:
    def __init__(self, dlg, v):
        self.dlg = dlg
        dlg._section(v, tr("Modelo de música"),
                    tr("Pídele al agente una canción o una música de fondo («crea una música tranquila de 30 segundos para "
                       "mi vídeo», «haz una canción pop sobre mi tienda con esta letra») y la crea en tu equipo, sin "
                       "internet, con voz y acompañamiento. Con tarjeta gráfica tarda unos minutos; sin ella, unos 6 "
                       "minutos por cada 20 segundos de música (en modo rápido, algo menos de calidad). No imita a "
                       "artistas reales ni copia canciones."))
        self.combo = ElideCombo()
        for mid, m in M.MUSIC_MODELS.items():
            self.combo.addItem("%s · %s" % (m["name"], i18n.size(M.model_size(mid))), mid)
        self.combo.setFixedWidth(300)
        self.combo.setCurrentIndex(max(0, self.combo.findData(M.choice())))
        self.combo.currentIndexChanged.connect(lambda _: (self.dlg._save("music_model", self.combo.currentData()), self.refresh()))
        self.r_model = _row(v, tr("Modelo elegido"), "", self.combo)
        self.b_get = btn(tr("Descargar el modelo de música"), "primary", self._download, "acc_descargar")
        self.b_engine = btn(tr("Instalar el motor"), cb=self._install_engine, ico="acc_descargar")
        self.b_del = btn(tr("Quitar el modelo de música"), "danger", self._remove, "acc_eliminar")
        self.state = lbl("", "faint")
        box = QVBoxLayout()
        box.setSpacing(8)
        box.addLayout(buttons(self.b_get, self.b_engine, self.b_del))
        box.addWidget(self.state)
        v.addLayout(box)
        self.timer = QTimer(dlg, interval=500, timeout=self._tick)
        self.ram = 0
        self.refresh()
        from . import hardware as HW
        run_bg(HW.detect, self._got_hw)              # la memoria del equipo: detectar tarda y congelaba la ventana

    def _got_hw(self, hw):
        from . import hardware as HW
        if isinstance(hw, dict):
            self.ram = int(round((hw.get("ram") or 0) / HW.GB))
            self.refresh()

    def refresh(self):
        from . import voces
        mid = self.combo.currentData()
        m = M.MUSIC_MODELS[mid]
        norm = lambda x: x.replace("-", " ").lower()      # la licencia, si la descripción no la dice ya
        said = norm(m["license"])[:8] in norm(m["about"])
        self.r_model.help_lbl.setText(m["about"] + ("" if said else " " + tr("Licencia: %s.") % m["license"]))
        cfg = core.SET.snapshot()
        ready, eng = M.model_ready(mid, cfg), bool(voces.engine_exe(cfg))
        busy = JOB["running"]
        self.b_get.setVisible(not ready and not busy)
        self.b_get.setText(tr("Descargar el modelo de música (%s)") % i18n.size(M.model_size(mid)))
        self.b_engine.setVisible(ready and not eng and not busy)
        self.b_del.setVisible(ready and not busy)
        if busy:
            text = JOB["text"]
        elif JOB["error"]:
            text = tr("No se pudo: %s") % JOB["error"]
        elif ready:
            text = tr("Listo en este equipo: %s") % M.model_dir(mid, cfg)
        else:
            text = tr("Se descarga una vez y después funciona sin internet.")
        ram = self.ram
        if ram and ram < m["ram"]:
            text += "\n" + tr("Este equipo tiene %d GB de memoria; este modelo necesita unos %d GB. Puede no caber o ir muy lento.") % (ram, m["ram"])
        self.state.setText(text)

    def _tick(self):
        if not JOB["running"]:
            self.timer.stop()
        self.refresh()

    def _run(self, work):
        if JOB["running"]:
            return
        JOB.update(running=True, text=tr("Empezando…"), error="")

        def go():
            try:
                work()
            except Exception as e:
                JOB["error"] = str(e)
            finally:
                JOB["running"] = False
        threading.Thread(target=go, daemon=True).start()
        self.timer.start()
        self.refresh()

    def _download(self):
        mid = self.combo.currentData()

        def prog(done, total, phase=""):
            JOB["text"] = tr("Descargando %s: %d %% de %s") % (M.MUSIC_MODELS[mid]["name"], int(100 * done / max(1, total)), i18n.size(total))
        self._run(lambda: M.download_model(mid, prog))

    def _install_engine(self):
        from . import hardware as HW, provision as P

        def work():
            rec = HW.recommend_engine(HW.detect())
            b, cu = rec.get("backend") or "cpu", rec.get("cuda") or ""

            def prog(done, total, phase=""):
                JOB["text"] = tr("Instalando el motor: %d %%") % int(100 * done / max(1, total))
            exe, tag = P.install_llama(b, cu, prog)
            core.engine_installed(exe, tag, b, cu)
        self._run(work)

    def _remove(self):
        mid = self.combo.currentData()
        if QMessageBox.question(self.dlg, tr("Quitar el modelo de música"),
                                tr("Se borra de este equipo «%s» (%s). Se puede volver a descargar. ¿Quitarlo?")
                                % (M.MUSIC_MODELS[mid]["name"], i18n.size(M.model_size(mid)))) != QMessageBox.StandardButton.Yes:
            return
        M.remove_model(mid)
        self.refresh()
