# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Ajustes › Personalización › Voz: modelos de voz de llama.cpp (descarga, voz por idioma) y Mis voces (crear una voz
grabándola o desde un archivo, o diseñarla con una descripción). La lógica está en voces.py."""
import os, glob, time, shutil, tempfile, threading
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QFrame, QDialog, QLineEdit,
                               QPlainTextEdit, QCheckBox, QFileDialog, QMessageBox, QListWidget, QListWidgetItem)
from . import core, i18n, voces as VS, voice as V
from .i18n import tr
from .wizard import btn, lbl
from .widgets import ElideCombo

# descargas de modelos de voz e instalación del motor (siguen aunque se cierre Ajustes)
JOB = {"running": False, "text": "", "error": "", "what": ""}

# texto para leer al grabar una voz (~25 s): frases variadas, con preguntas y números
READ_TEXT = {
    "es": "Hola, esta es mi voz. Me gusta leer en voz alta, con calma y claridad. ¿Sabías que el café se cultiva en más de "
          "setenta países? Hoy es un buen día para aprender algo nuevo, escribir una idea o empezar un proyecto. Uno, dos, "
          "tres: gracias por escucharme.",
    "en": "Hello, this is my voice. I like reading aloud, calmly and clearly. Did you know that coffee grows in more than "
          "seventy countries? Today is a good day to learn something new, write down an idea or start a project. One, two, "
          "three: thanks for listening.",
    "pt": "Olá, esta é a minha voz. Gosto de ler em voz alta, com calma e clareza. Você sabia que o café é cultivado em mais "
          "de setenta países? Hoje é um bom dia para aprender algo novo, anotar uma ideia ou começar um projeto. Um, dois, "
          "três: obrigado por me ouvir.",
    "fr": "Bonjour, voici ma voix. J'aime lire à voix haute, calmement et clairement. Saviez-vous que le café est cultivé "
          "dans plus de soixante-dix pays ? C'est une bonne journée pour apprendre quelque chose, noter une idée ou "
          "commencer un projet. Un, deux, trois : merci de m'écouter.",
    "de": "Hallo, das ist meine Stimme. Ich lese gern laut vor, ruhig und deutlich. Wusstest du, dass Kaffee in mehr als "
          "siebzig Ländern angebaut wird? Heute ist ein guter Tag, um etwas Neues zu lernen, eine Idee aufzuschreiben oder "
          "ein Projekt zu beginnen. Eins, zwei, drei: danke fürs Zuhören.",
    "it": "Ciao, questa è la mia voce. Mi piace leggere ad alta voce, con calma e chiarezza. Sapevi che il caffè si "
          "coltiva in più di settanta paesi? Oggi è un buon giorno per imparare qualcosa di nuovo, scrivere un'idea o "
          "iniziare un progetto. Uno, due, tre: grazie per l'ascolto.",
    "ja": "こんにちは、これは私の声です。落ち着いて、はっきりと音読するのが好きです。コーヒーが七十か国以上で栽培されていることを"
          "知っていましたか。今日は新しいことを学んだり、アイデアを書き留めたり、プロジェクトを始めたりするのにいい日です。"
          "いち、に、さん。聞いてくれてありがとう。",
    "zh": "你好，这是我的声音。我喜欢平静而清晰地朗读。你知道咖啡在七十多个国家种植吗？今天是学习新东西、记下一个想法或开始"
          "一个项目的好日子。一、二、三，谢谢你的收听。",
}


class _Preview:
    """Reproduce un archivo de audio (o el sonido de un vídeo) con Qt: la grabación de una voz, antes o después de
    guardarla. Uno a la vez; volver a pulsar lo detiene."""
    player = out = None
    current = ""

    @classmethod
    def toggle(cls, path):
        from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
        from PySide6.QtCore import QUrl
        if cls.player is None:
            cls.player, cls.out = QMediaPlayer(), QAudioOutput()
            cls.player.setAudioOutput(cls.out)
        if cls.current == path and cls.player.playbackState() == QMediaPlayer.PlayingState:
            cls.player.stop()
            return False
        cls.current = path
        cls.player.setSource(QUrl.fromLocalFile(path))
        cls.player.play()
        return True

    @classmethod
    def stop(cls):
        if cls.player is not None:
            cls.player.stop()


def _row(v, label, help_text, control):
    """Una fila con el aspecto de las de Ajustes (nombre y explicación a la izquierda, control a la derecha)."""
    from .settings_ui import _Row
    box = _Row()
    box.setProperty("setRow", True)
    bl = QVBoxLayout(box)
    bl.setContentsMargins(0, 11, 0, 11)
    top = QHBoxLayout()
    top.setSpacing(18)
    texts = QVBoxLayout()
    texts.setSpacing(2)
    name = QLabel(label)
    name.setObjectName("setLabel")
    name.setWordWrap(True)
    hl = None
    if help_text is not None:                       # la explicación, recogida tras un «?» junto al nombre
        from .widgets import name_with_help
        hl = QLabel(help_text)
        hl.setObjectName("setHelp")
        hl.setWordWrap(True)
        texts.addLayout(name_with_help(name, hl))
        texts.addWidget(hl)
    else:
        texts.addWidget(name)
    top.addLayout(texts, 1)
    if control is not None:
        top.addWidget(control, 0, Qt.AlignVCenter | Qt.AlignRight)
    bl.addLayout(top)
    v.addWidget(box)
    box.name_lbl, box.help_lbl = name, hl
    return box


class VoicesPanel:
    """Las filas de los modelos de voz dentro de la página de Ajustes (se muestran u ocultan según el motor elegido)."""

    def __init__(self, dlg, v):
        self.dlg = dlg
        cfg = core.SET.snapshot()
        # modelo de voz
        self.m_combo = ElideCombo()
        for mid, m in VS.VOICE_MODELS.items():
            self.m_combo.addItem("%s · %s" % (m["name"], i18n.size(VS.model_size(mid))), mid)
        self.m_combo.setCurrentIndex(max(0, self.m_combo.findData(cfg.get("tts_llama_model") or "zonos3")))
        self.m_combo.setFixedWidth(300)
        self.m_combo.setProperty("setChoice", True)
        self.m_combo.currentIndexChanged.connect(lambda _i: (dlg._save("tts_llama_model", self.m_combo.currentData()), self.refresh()))
        self.r_model = _row(v, tr("Modelo de voz"), "", self.m_combo)
        # estado del modelo: descargar, quitar, motor
        box = QFrame()
        box.setObjectName("noteBox")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(14, 10, 14, 10)
        row = QHBoxLayout()
        self.b_get = btn(tr("Descargar el modelo de voz"), "primary", self._download, "acc_descargar")
        self.b_engine = btn(tr("Instalar el motor"), "primary", self._install_engine, "acc_descargar")
        self.b_drop = btn(tr("Quitar el modelo de voz"), "danger", self._remove_model, "acc_eliminar")
        for b in (self.b_get, self.b_engine, self.b_drop):
            row.addWidget(b)
        row.addStretch(1)
        bl.addLayout(row)
        self.m_lbl = lbl("", "faint")
        bl.addWidget(self.m_lbl)
        v.addWidget(box)
        self.r_state = box
        # voz por idioma (el de la prueba)
        self.v_combo = ElideCombo()
        self.v_combo.setFixedWidth(300)
        self.v_combo.setProperty("setChoice", True)
        self.v_combo.activated.connect(self._pick_voice)
        self.r_voice = _row(v, tr("Voz para este idioma"), "", self.v_combo)
        # mis voces
        mine = QFrame()
        mine.setObjectName("noteBox")
        ml = QVBoxLayout(mine)
        ml.setContentsMargins(14, 10, 14, 10)
        how = lbl(tr("Cómo funciona: crea tu voz con 10 a 60 segundos de audio claro (grábala aquí leyendo el texto "
                     "que te propone, o elige un archivo de audio o de vídeo). Al guardarla queda elegida para leer "
                     "en su idioma: Jayth leerá las respuestas con ella, y el agente puede crear audios con tu voz "
                     "(«convierte este texto en un audio con mi voz»). Hace falta el modelo de voz (ZONOS3 o VoxCPM2) "
                     "descargado. Solo tu voz o la de alguien que te dé permiso; se guarda en este equipo."), "faint")
        from .widgets import name_with_help
        ml.addLayout(name_with_help(lbl(tr("MIS VOCES"), "section"), how))
        ml.addWidget(how)
        self.list = QListWidget()
        self.list.setMaximumHeight(110)
        ml.addWidget(self.list)
        self.list.currentRowChanged.connect(lambda _r: self._sync_mine())
        ml.addWidget(self.list)
        pr = QHBoxLayout()                       # con la voz elegida en la lista: oírla, probarla y usarla
        self.b_listen = btn(tr("Escuchar la grabación"), None, self._listen, "voz_altavoz")
        self.b_try = btn(tr("Probar cómo lee"), None, self._try, "voz_altavoz")
        self.b_use = btn(tr("Usarla para leer"), "primary", self._use_selected, "ui_check")
        for b in (self.b_listen, self.b_try, self.b_use):
            pr.addWidget(b)
        pr.addStretch(1)
        ml.addLayout(pr)
        mr = QHBoxLayout()
        mr.addWidget(btn(tr("Crear mi voz…"), None, self._create, "voz_microfono"))
        self.b_design = btn(tr("Diseñar una voz…"), None, self._design, "vfx_magia")
        mr.addWidget(self.b_design)
        self.b_del_voice = btn(tr("Quitar esta voz"), "danger", self._remove_voice, "acc_eliminar")
        mr.addWidget(self.b_del_voice)
        mr.addStretch(1)
        ml.addLayout(mr)
        self.mine_state = lbl("", "muted")
        self.mine_state.setWordWrap(True)
        ml.addWidget(self.mine_state)

        v.addWidget(mine)
        self.r_mine = mine
        self.timer = QTimer(dlg, interval=500, timeout=self.refresh)

    # ---- estado
    def rows(self):
        return (self.r_model, self.r_state, self.r_voice, self.r_mine)

    def set_mode(self, eng):
        """Con «Automática» o «llama.cpp» se ve todo; con un servidor por API, solo la voz por idioma y Mis voces."""
        local = eng in ("auto", "llama")
        for w in (self.r_model, self.r_state):
            w.setVisible(local)
        for w in (self.r_voice, self.r_mine):
            w.setVisible(local or eng == "api")

    def refresh(self):
        try:
            cfg = core.SET.snapshot()
            mid = self.m_combo.currentData() or "zonos3"
            m = VS.VOICE_MODELS[mid]
            ready, exe = VS.model_ready(mid, cfg), VS.engine_exe(cfg)
            self.r_model.help_lbl.setText("%s %s" % (m["about"], tr("Licencia %s.") % m["license"]))
            busy = JOB["running"]
            self.b_get.setVisible(not ready and not busy)
            self.b_get.setText(tr("Descargar el modelo de voz (%s)") % i18n.size(VS.model_size(mid)))
            self.b_drop.setVisible(ready and not busy)
            self.b_engine.setVisible(ready and not exe and not busy)
            if busy:
                text = JOB["text"]
            elif JOB["error"]:
                text = JOB["error"]
            elif not ready:
                text = tr("Se descarga una vez de Hugging Face y luego funciona sin internet, con el mismo motor que los "
                          "modelos de texto.")
            elif not exe:
                text = tr("Falta el motor de Jayth (llama.cpp) para usar el modelo: «Instalar el motor» lo descarga.")
            else:
                text = tr("Listo en este equipo: %s") % VS.model_dir(mid, cfg)
            self.m_lbl.setText(text)
            if not busy:
                self.timer.stop()
            self._fill_voices(cfg, mid)
            self._fill_mine()
        except RuntimeError:                           # la ventana de Ajustes ya se cerró
            self.timer.stop()

    def _lang(self):
        return self.dlg.tts_lang.currentData() or V.prior_lang(core.SET.snapshot())

    def _fill_voices(self, cfg, mid):
        lang = self._lang()
        self.r_voice.name_lbl.setText(tr("Voz en %s") % V.lang_name(lang))
        sel = str((cfg.get("tts_voices") or {}).get(lang) or "")
        items = [(tr("Automática (según el tipo de voz)"), "")]
        if V.choice(cfg)[0] != "api":
            for pv in VS.model_voices(mid, lang):
                g = tr("mujer") if pv["gender"] == "f" else tr("hombre")
                items.append(("%s · %s" % (pv["name"], g) + (" · %s" % pv["style"] if pv["style"] else ""), pv["id"]))
        for uv in VS.user_voices():
            items.append(("%s · %s" % (uv["name"], tr("tu voz") if uv.get("source") != "diseño" else tr("diseñada")), "mia:" + uv["id"]))
        key = [d for _t, d in items]
        cur = [self.v_combo.itemData(i) for i in range(self.v_combo.count())]
        if key != cur:
            self.v_combo.blockSignals(True)
            self.v_combo.clear()
            for t, d in items:
                self.v_combo.addItem(t, d)
            self.v_combo.blockSignals(False)
        self.v_combo.setCurrentIndex(max(0, self.v_combo.findData(sel)))
        n = len(VS.model_voices(mid, lang))
        self.r_voice.help_lbl.setText(tr("Las del modelo en este idioma: %d. Cambia el idioma con «Idioma de la prueba».") % n
                                      if n else tr("Este modelo no trae voces en este idioma: usa una de Mis voces."))

    def _fill_mine(self):
        vs = VS.user_voices()
        ids = [x["id"] for x in vs]
        if ids != [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]:
            self.list.clear()
            for x in vs:
                what = tr("diseñada: %s") % x.get("description", "")[:60] if x.get("source") == "diseño" else tr("%.0f s de audio") % x.get("seconds", 0)
                it = QListWidgetItem("%s  —  %s" % (x["name"], what))
                it.setData(Qt.UserRole, x["id"])
                self.list.addItem(it)
        self.b_del_voice.setEnabled(bool(vs))
        self.b_design.setToolTip(tr("Necesita el modelo VoxCPM2 descargado") if not VS.model_ready("voxcpm2") else "")
        if self.list.count() and self.list.currentRow() < 0:
            self.list.setCurrentRow(0)
        self._sync_mine()

    def _selected(self):
        it = self.list.currentItem()
        return VS.user_voice(it.data(Qt.UserRole)) if it is not None else None

    def _sync_mine(self):
        """Los botones de la voz elegida en la lista, y si ya es la que lee (y en qué idioma)."""
        x = self._selected()
        for b in (self.b_listen, self.b_try, self.b_use):
            b.setEnabled(x is not None)
        if x is None:
            self.mine_state.setText("")
            return
        cfg = core.SET.snapshot()
        langs = [V.lang_name(k) for k, val in (cfg.get("tts_voices") or {}).items() if val == "mia:" + x["id"]]
        text = (tr("«%s» lee las respuestas en: %s.") % (x["name"], ", ".join(langs)) if langs else
                tr("«%s» aún no se usa para leer: pulsa «Usarla para leer».") % x["name"])
        q = x.get("quality") or {}
        if x.get("source") != "diseño" and q and not q.get("good", True):
            text += "\n" + tr("Consejo para una voz más fiel: %s") % q["notes"][0]
        self.mine_state.setText(text)
        self.b_use.setEnabled(not langs or V.lang_name(x.get("lang") or self._lang()) not in langs)

    def _listen(self):
        x = self._selected()
        if x is not None:
            _Preview.toggle(x["path"])

    def _try(self):
        """Lee una frase de prueba con esta voz (en su idioma), como sonará en las respuestas."""
        x = self._selected()
        if x is None:
            return
        lang = x.get("lang") or self._lang()
        cfg = core.SET.snapshot()
        if not VS.model_ready(cfg.get("tts_llama_model") or "zonos3", cfg):
            return QMessageBox.information(self.dlg, tr("Probar cómo lee"), tr("Para leer con tu voz hace falta el modelo de voz: "
                                                                             "descárgalo arriba («Descargar el modelo de voz»)."))
        _Preview.stop()
        from .desktop import speaker
        test = dict(cfg, tts_voice="llama", tts_voices=dict(cfg.get("tts_voices") or {}, **{lang: "mia:" + x["id"]}))
        if not VS.VOICE_MODELS.get(test.get("tts_llama_model") or "zonos3", {}).get("clone"):
            test["tts_llama_model"] = "zonos3"
        speaker().speak(V.SAMPLES.get(lang, V.SAMPLES["en"]), cfg.get("voice_rate", 0.0), cfg=test, lang=lang)
        self.mine_state.setText(tr("Preparando la voz… Con una voz propia, el modelo la analiza antes de empezar: tarda "
                                   "unos segundos más que las voces del modelo."))

    def _use_selected(self):
        x = self._selected()
        if x is not None:
            self._use(x["id"], x.get("lang") or self._lang(), announce=True)

    def _pick_voice(self, _i):
        cfg = core.SET.snapshot()
        d = dict(cfg.get("tts_voices") or {})
        val = self.v_combo.currentData() or ""
        if val:
            d[self._lang()] = val
        else:
            d.pop(self._lang(), None)
        self.dlg._save("tts_voices", d)

    # ---- acciones
    def _run(self, what, work):
        if JOB["running"]:
            return
        JOB.update(running=True, text=tr("Empezando…"), error="", what=what)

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
        mid = self.m_combo.currentData()

        def prog(done, total, phase=""):
            JOB["text"] = tr("Descargando %s: %d %% de %s") % (VS.VOICE_MODELS[mid]["name"], int(100 * done / max(1, total)), i18n.size(total))
        self._run("model", lambda: VS.download_model(mid, prog))

    def _install_engine(self):
        from . import hardware as HW, provision as P

        def work():
            rec = HW.recommend_engine(HW.detect())
            b, cu = rec.get("backend") or "cpu", rec.get("cuda") or ""

            def prog(done, total, phase=""):
                JOB["text"] = tr("Instalando el motor: %d %%") % int(100 * done / max(1, total))
            exe, tag = P.install_llama(b, cu, prog)
            core.engine_installed(exe, tag, b, cu)
        self._run("engine", work)

    def _remove_model(self):
        mid = self.m_combo.currentData()
        if QMessageBox.question(self.dlg, tr("Quitar el modelo de voz"),
                                tr("Se borra de este equipo «%s» (%s). Se puede volver a descargar. ¿Quitarlo?")
                                % (VS.VOICE_MODELS[mid]["name"], i18n.size(VS.model_size(mid)))) != QMessageBox.StandardButton.Yes:
            return
        VS.LLAMA.close()
        for p in VS.model_files(mid):
            for f in (p, p + ".part"):
                try:
                    os.remove(f)
                except OSError:
                    pass
        self.refresh()

    def _create(self):
        d = CreateVoiceDialog(self.dlg, self._lang())
        if d.exec() == QDialog.Accepted and d.voice_id:
            self._use(d.voice_id, d.lang)

    def _design(self):
        if not VS.model_ready("voxcpm2"):
            if QMessageBox.question(self.dlg, tr("Diseñar una voz"),
                                    tr("Para diseñar voces hace falta el modelo VoxCPM2 (%s, una sola vez). ¿Descargarlo ahora?")
                                    % i18n.size(VS.model_size("voxcpm2"))) == QMessageBox.StandardButton.Yes:
                self._run("model", lambda: VS.download_model("voxcpm2", lambda d, t, ph="": JOB.update(
                    text=tr("Descargando VoxCPM2: %d %%") % int(100 * d / max(1, t)))))
            return
        d = DesignVoiceDialog(self.dlg, self._lang())
        if d.exec() == QDialog.Accepted and d.voice_id:
            self._use(d.voice_id, d.lang)

    def _use(self, vid, lang, announce=True):
        """La voz pasa a ser la que lee en ese idioma (con un modelo que clona, y una voz de lectura que la usa)."""
        cfg = core.SET.snapshot()
        d = dict(cfg.get("tts_voices") or {})
        d[lang] = "mia:" + vid
        self.dlg._save("tts_voices", d)
        if not VS.VOICE_MODELS.get(cfg.get("tts_llama_model") or "zonos3", {}).get("clone"):
            self.dlg._save("tts_llama_model", "zonos3")
        if (cfg.get("tts_voice") or "auto") not in ("auto", "llama", "api"):
            self.dlg._save("tts_voice", "auto")          # Automática usa la voz elegida para cada idioma
        self.refresh()
        self.dlg._tts_show()
        if announce:
            x = VS.user_voice(vid) or {"name": vid}
            ready = VS.model_ready(core.SET.snapshot().get("tts_llama_model") or "zonos3")
            QMessageBox.information(self.dlg, tr("Mis voces"),
                                    tr("Listo: «%s» es ahora la voz que lee las respuestas en %s.\n\n"
                                       "• Pulsa «Probar cómo lee» para oírla.\n"
                                       "• En el chat, el botón de escuchar de cada respuesta leerá con ella.\n"
                                       "• También puedes pedirle al agente un audio con tu voz: «convierte este texto en un "
                                       "audio con mi voz».") % (x["name"], V.lang_name(lang)) +
                                    ("" if ready else "\n\n" + tr("Falta descargar el modelo de voz (arriba, «Descargar el modelo de voz»).")))

    def _remove_voice(self):
        it = self.list.currentItem() or (self.list.item(0) if self.list.count() == 1 else None)
        if it is None:
            return QMessageBox.information(self.dlg, tr("Quitar esta voz"), tr("Elige en la lista la voz que quieres quitar."))
        vid = it.data(Qt.UserRole)
        if QMessageBox.question(self.dlg, tr("Quitar esta voz"), tr("¿Borrar la voz «%s» de este equipo?") % it.text().split("  —  ")[0]) \
                != QMessageBox.StandardButton.Yes:
            return
        VS.remove_user_voice(vid)
        cfg = core.SET.snapshot()
        d = {k: v for k, v in (cfg.get("tts_voices") or {}).items() if v != "mia:" + vid}
        self.dlg._save("tts_voices", d)
        self.refresh()


TMP = "jayth_voz_"


def forget_recordings(mine=""):
    """Borra las grabaciones de voz que ya no hacen falta: la carpeta de esta vez y las que dejaban las versiones anteriores
    (una copia en la carpeta de voces y otra en la temporal cada vez que se comprobaba una grabación)."""
    old = time.time() - 3600
    for d in glob.glob(os.path.join(glob.escape(tempfile.gettempdir()), TMP + "*")):
        try:
            if os.path.isdir(d) and (d == mine or os.path.getmtime(d) < old):
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass
    try:
        os.remove(os.path.join(VS.VOICE_DIR, "_grabacion.wav"))
    except OSError:
        pass


class CreateVoiceDialog(QDialog):
    """Crear mi voz: grabarla leyendo un texto (o elegir un archivo), ponerle nombre y confirmar el permiso."""

    def __init__(self, parent, lang):
        super().__init__(parent)
        self.setWindowTitle(tr("Crear mi voz"))
        self.setMinimumWidth(560)
        self.voice_id, self.lang, self.audio = "", lang, ""
        self.rec, self.t0 = None, 0.0
        self.tmp = tempfile.mkdtemp(prefix=TMP)      # aquí se graba y se comprueba: se borra al cerrar (ver done)
        v = QVBoxLayout(self)
        v.addWidget(lbl(tr("Nombre de la voz:")))
        self.name = QLineEdit()
        self.name.setPlaceholderText(tr("p. ej. Mi voz"))
        v.addWidget(self.name)
        lr = QHBoxLayout()
        lr.addWidget(lbl(tr("Idioma:"), wrap=False))
        self.lang_c = QComboBox()
        for code in V.TTS_LANGS:
            self.lang_c.addItem(V.lang_name(code), code)
        self.lang_c.setCurrentIndex(max(0, self.lang_c.findData(lang)))
        self.lang_c.currentIndexChanged.connect(lambda _i: self.text.setPlainText(READ_TEXT.get(self.lang_c.currentData(), READ_TEXT["en"])))
        lr.addWidget(self.lang_c)
        lr.addWidget(lbl(tr("Tipo:"), wrap=False))
        self.gender = QComboBox()
        self.gender.addItem(tr("Mujer"), "f")
        self.gender.addItem(tr("Hombre"), "m")
        lr.addWidget(self.gender)
        lr.addStretch(1)
        v.addLayout(lr)
        v.addWidget(lbl(tr("Pulsa «Grabar» y lee este texto con calma, en un sitio sin ruido (20 a 30 segundos):"), "muted"))
        self.text = QPlainTextEdit(READ_TEXT.get(lang, READ_TEXT["en"]))
        self.text.setFixedHeight(110)
        v.addWidget(self.text)
        br = QHBoxLayout()
        self.b_rec = btn(tr("Grabar"), "primary", self._toggle, "voz_microfono")
        br.addWidget(self.b_rec)
        br.addWidget(btn(tr("Elegir un archivo de audio o vídeo…"), None, self._file, "act_carpeta_abierta"))
        self.b_hear = btn(tr("Escuchar"), None, lambda: self.audio and _Preview.toggle(self.audio), "voz_altavoz")
        self.b_hear.setEnabled(False)
        br.addWidget(self.b_hear)
        br.addStretch(1)
        v.addLayout(br)
        self.state = lbl("", "muted")
        v.addWidget(self.state)
        self.consent = QCheckBox(tr("Es mi voz, o tengo permiso de la persona para usarla."))
        v.addWidget(self.consent)
        fr = QHBoxLayout()
        fr.addStretch(1)
        fr.addWidget(btn(tr("Cancelar"), None, self.reject))
        self.b_ok = btn(tr("Guardar la voz"), "primary", self._save)
        fr.addWidget(self.b_ok)
        v.addLayout(fr)
        self.timer = QTimer(self, interval=250, timeout=self._tick)

    def _toggle(self):
        if self.rec is None:
            try:
                self.rec = V.Recorder()
                self.rec.start()
            except Exception as e:
                self.rec = None
                return self.state.setText(str(e))
            self.t0 = time.time()
            self.b_rec.setText(tr("Detener"))
            self.timer.start()
        else:
            self.timer.stop()
            _Preview.stop()                          # (Windows no deja reescribir la grabación que está sonando)
            got = self.rec.stop(os.path.join(self.tmp, "grabacion.wav"))
            self.rec = None
            self.b_rec.setText(tr("Grabar de nuevo"))
            if got:
                self.audio = got
                self.b_hear.setEnabled(True)
                self._check(got, tr("Grabado: %.0f s.") % VS.audio_seconds(got))
            else:
                self.state.setText(tr("No se grabó nada: revisa el micrófono."))

    def _tick(self):
        s = time.time() - self.t0
        self.state.setText(tr("Grabando… %.0f s") % s)
        if s >= 60:
            self._toggle()

    def _file(self):
        p, _ = QFileDialog.getOpenFileName(self, tr("Elegir un archivo de audio o vídeo"), os.path.expanduser("~"),
                                           tr("Audio o vídeo con tu voz") + " (%s);;" % " ".join("*." + x for x in VS.AUDIO_EXT) + tr("Todos (*.*)"))
        if p:
            self.audio = p
            self.b_hear.setEnabled(True)
            self._check(p, tr("Archivo: %s.") % os.path.basename(p))

    def _check(self, path, head):
        """Revisa la grabación antes de guardarla (voz útil, volumen, saturación, ruido) y da consejos concretos."""
        self.state.setText(head + " " + tr("Comprobando la grabación…"))

        def go():
            try:
                tmp = os.path.join(self.tmp, "voz.wav")
                VS._to_wav(path, tmp)
                q = VS.analyze_voice(tmp)
                text = head + "\n" + "\n".join(("" if q["good"] else "• ") + n for n in q["notes"])
                if q["good"]:
                    text += "\n" + tr("Pulsa «Escuchar» para oírla y «Guardar la voz» para crearla.")
                else:
                    text += "\n" + tr("Puedes guardarla igual, o grabar de nuevo para que tu voz salga mejor.")
                self.state.setText(text)
            except Exception as e:
                self.state.setText(head + " " + str(e))
        QTimer.singleShot(30, go)

    def _save(self):
        if not self.audio:
            return self.state.setText(tr("Graba tu voz o elige un archivo de audio."))
        if not self.consent.isChecked():
            return self.state.setText(tr("Confirma que es tu voz o que tienes permiso para usarla."))
        try:
            self.lang = self.lang_c.currentData()
            self.voice_id = VS.add_user_voice(self.name.text().strip() or tr("Mi voz"), self.audio, source="audio",
                                              lang=self.lang, gender=self.gender.currentData())
        except Exception as e:
            return self.state.setText(str(e))
        _Preview.stop()
        self.accept()

    def reject(self):
        mine = self.rec is not None or self.audio.startswith(self.tmp)
        if mine and QMessageBox.question(self, tr("Crear mi voz"), tr("¿Descartar la grabación?")) != QMessageBox.StandardButton.Yes:
            return
        super().reject()

    def done(self, r):
        """Al cerrar no queda ninguna grabación suelta: solo la voz que se haya guardado."""
        self.timer.stop()
        _Preview.stop()
        if self.rec is not None:
            self.rec.cancel()
            self.rec = None
        forget_recordings(self.tmp)
        super().done(r)


class DesignVoiceDialog(QDialog):
    """Diseñar una voz: describirla con palabras; VoxCPM2 la crea y queda en Mis voces."""

    def __init__(self, parent, lang):
        super().__init__(parent)
        self.setWindowTitle(tr("Diseñar una voz"))
        self.setMinimumWidth(560)
        self.voice_id, self.lang = "", lang
        v = QVBoxLayout(self)
        v.addWidget(lbl(tr("Nombre de la voz:")))
        self.name = QLineEdit()
        self.name.setPlaceholderText(tr("p. ej. Narradora"))
        v.addWidget(self.name)
        v.addWidget(lbl(tr("Descríbela (en inglés suele funcionar mejor):")))
        self.desc = QLineEdit()
        self.desc.setPlaceholderText(tr("p. ej. A young woman, warm and calm, clear diction"))
        v.addWidget(self.desc)
        lr = QHBoxLayout()
        lr.addWidget(lbl(tr("Idioma:"), wrap=False))
        self.lang_c = QComboBox()
        for code in V.TTS_LANGS:
            self.lang_c.addItem(V.lang_name(code), code)
        self.lang_c.setCurrentIndex(max(0, self.lang_c.findData(lang)))
        lr.addWidget(self.lang_c)
        lr.addStretch(1)
        v.addLayout(lr)
        self.state = lbl(tr("Crearla tarda de uno a varios minutos según el equipo."), "muted")
        v.addWidget(self.state)
        fr = QHBoxLayout()
        fr.addStretch(1)
        fr.addWidget(btn(tr("Cancelar"), None, self.reject))
        self.b_ok = btn(tr("Crear la voz"), "primary", self._go, "vfx_magia")
        fr.addWidget(self.b_ok)
        v.addLayout(fr)
        self.result = None
        self.timer = QTimer(self, interval=300, timeout=self._poll)

    def _go(self):
        desc = self.desc.text().strip()
        if not desc:
            return self.state.setText(tr("Escribe cómo es la voz."))
        self.lang = self.lang_c.currentData()
        name = self.name.text().strip() or tr("Voz diseñada")
        self.b_ok.setEnabled(False)
        self.state.setText(tr("Creando la voz… (la primera vez también carga el modelo)"))
        self.t0 = time.time()

        def work():
            try:
                self.result = ("ok", VS.design_voice(desc, READ_TEXT.get(self.lang, READ_TEXT["en"])[:220], self.lang, name))
            except Exception as e:
                self.result = ("err", str(e))
        threading.Thread(target=work, daemon=True).start()
        self.timer.start()

    def _poll(self):
        if self.result is None:
            return self.state.setText(tr("Creando la voz… %.0f s") % (time.time() - self.t0))
        self.timer.stop()
        kind, val = self.result
        if kind == "ok":
            self.voice_id = val
            self.accept()
        else:
            self.b_ok.setEnabled(True)
            self.state.setText(tr("No se pudo crear: %s") % val)
