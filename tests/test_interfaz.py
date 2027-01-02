# La interfaz: que no se pierda lo que escribes, que los textos digan la verdad y que las ventanas se usen con comodidad.
# Sin ventanas a la vista, sin internet y sin modelos: la ventana principal se crea fuera de la pantalla y se maneja por código.
import os, sys, time, atexit, shutil, tempfile, unittest
from unittest import mock
if not os.environ.get("JAYTH_HOME"):
    os.environ["JAYTH_HOME"] = tempfile.mkdtemp(prefix="jayth_interfaz_")
    atexit.register(shutil.rmtree, os.environ["JAYTH_HOME"], True)       # (solo el perfil que se crea aquí, nunca uno que ya venía)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("JAYTH_LANG", "es")
os.environ["JAYTH_NO_HOTKEY"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget, QVBoxLayout
from PySide6.QtCore import Qt, QEvent, QCoreApplication
APP = QApplication.instance() or QApplication([])
from jayth import core, paths, theme, desktop as D

_VENTANA = []


def vueltas(n=5, hasta=None, tope=20.0):
    """Deja correr la interfaz: n vueltas o, si se da una condición, hasta que se cumpla."""
    fin = time.time() + tope
    while (hasta is None and n > 0) or (hasta is not None and not hasta() and time.time() < fin):
        APP.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)        # (sin bucle propio, Qt no borra lo ya cerrado)
        n -= 1
        if hasta is not None:
            time.sleep(0.005)
    return hasta() if hasta is not None else None


def ventana():
    """La ventana principal (una para todas las pruebas: crearla tarda), con un servicio por API de mentira."""
    core.SET.update({"setup_done": True, "llm_mode": "external", "external_url": "http://127.0.0.1:1/v1", "external_model": "prueba",
                     "mode": "ask", "quick_hotkey": "", "auto_update_check": False, "model_news": False, "notifications": False,
                     "theme": "light", "font_scale": 100, "close_to_tray": False})
    if not _VENTANA:
        theme.apply(APP, "light", 100)
        w = D.Main()
        for t in (w.poll_t, w.news_t, w.task_t, w.models_t):
            t.stop()
        w.tray.hide()
        w.resize(1200, 800)
        _VENTANA.append(w)
    w = _VENTANA[0]
    w.poll = lambda: None
    w.llm = {"state": "ready"}
    w.set_mode("chat", save=False)
    w.chat._outbox, w.chat._drafts = [], {}
    w.chat.open_session(None)
    w.chat.input.clear()
    w.chat.pending_imgs, w.chat.pending_files = [], []
    return w


class Enviados:
    """Sustituye al envío de verdad: apunta a qué conversación fue cada mensaje."""

    def __enter__(self):
        self.lista = []

        def send(s, text, images=(), files=(), **k):
            self.lista.append((s.id, text, list(images), list(files)))
            s.add_event({"t": "user", "text": text, "images": list(images), "files": [os.path.basename(f) for f in files]})
        self.p = mock.patch.object(core.Session, "send", send)
        self.p.start()
        return self.lista

    def __exit__(self, *a):
        self.p.stop()


def charla(titulo, *mensajes):
    """Una conversación ya hecha. Cada mensaje: lo que escribiste, o (lo que escribiste, la respuesta)."""
    s = core.new_session()
    s.title = titulo
    for m in mensajes or ("hola",):
        m, r = m if isinstance(m, tuple) else (m, "respuesta a " + m)
        s.add_event({"t": "user", "text": m, "images": [], "files": []})
        s.data["messages"].append({"role": "user", "content": m})
        s.add_event({"t": "turn_start", "step": 1})
        s.add_event({"t": "delta", "kind": "content", "text": r})
        s.add_event({"t": "assistant_end", "text": r, "final": True})
        s.add_event({"t": "turn_end"})
        s.data["messages"].append({"role": "assistant", "content": r})
    s.save()
    return s


SEGOE = os.path.join(os.environ.get("WINDIR", ""), "Fonts", "segoeui.ttf")


def montada(p):
    """Espera a que la conversación esté entera en pantalla (se monta a trozos: con el equipo cargado, en varias vueltas)."""
    vueltas(2)
    for _ in range(3):                      # (al ponerse al día puede volver a montarla: tras regenerar, por ejemplo)
        vueltas(hasta=lambda: p._loading is None, tope=10.0)
        p.pump()


class NoPerderLoEscrito(unittest.TestCase):
    def setUp(self):
        self.w = ventana()
        self.p = self.w.chat

    def test_cada_conversacion_guarda_su_borrador(self):
        a, b = charla("A"), charla("B")
        self.p.open_session(a.id)
        self.p.input.setPlainText("para A")
        self.p.pending_files = ["C:/x/informe.pdf"]
        self.p.open_session(b.id)
        self.assertEqual(self.p.input.toPlainText(), "")
        self.assertEqual(self.p.pending_files, [])
        self.p.input.setPlainText("para B")
        self.p.open_session(a.id)
        self.assertEqual((self.p.input.toPlainText(), self.p.pending_files), ("para A", ["C:/x/informe.pdf"]))
        self.p.open_session(b.id)
        self.assertEqual(self.p.input.toPlainText(), "para B")

    def _modelo_local(self, estado):
        core.SET.update({"llm_mode": "local"})
        self.addCleanup(core.SET.update, {"llm_mode": "external"})
        self.w.llm = {"state": estado}
        for quien, que in ((self.w, "toggle_llm"), (core.LLM_MGR, "mine")):
            p = mock.patch.object(quien, que, (lambda: self.w.llm.update(state="loading")) if que == "toggle_llm" else (lambda: False))
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(core.SET, "ready", lambda: True)
        p.start()
        self.addCleanup(p.stop)

    def test_el_mensaje_en_espera_va_a_su_chat(self):
        a, b = charla("A"), charla("B")
        self._modelo_local("off")
        with Enviados() as env:
            self.p.open_session(a.id)
            self.p.input.setPlainText("esto era para A")
            self.p.send()
            self.assertEqual(env, [])
            self.assertFalse(self.p.queue_box.isHidden(), "debe verse que el mensaje espera")
            self.p.open_session(b.id)                    # mientras se enciende, miras otro
            self.p.input.setPlainText("borrador de B")
            self.w.llm = {"state": "ready"}
            self.p.sync()
            vueltas(hasta=lambda: env)
            self.assertEqual([(i, t) for i, t, _, _ in env], [(a.id, "esto era para A")])
            self.assertEqual(self.p.input.toPlainText(), "borrador de B")
            self.assertEqual(self.p.sid, b.id)

    def test_si_el_modelo_no_enciende_el_mensaje_vuelve_a_su_chat(self):
        a, b = charla("A"), charla("B")
        self._modelo_local("off")
        with Enviados() as env:
            self.p.open_session(a.id)
            self.p.input.setPlainText("importante")
            self.p.send()
            self.p.open_session(b.id)
            self.w.llm = {"state": "off"}
            self.p.sync()
            vueltas()
            self.assertEqual(env, [])
            self.assertEqual(self.p.input.toPlainText(), "")
            self.p.open_session(a.id)
            self.assertEqual(self.p.input.toPlainText(), "importante")

    def test_adjuntos_mientras_trabaja_no_se_pierden(self):
        a = charla("A")
        self.p.open_session(a.id)
        a.run = mock.Mock(t0=time.time())
        a.run.queued.return_value = []
        self.p.busy = True
        with Enviados() as env:
            self.p.input.setPlainText("mira este archivo")
            self.p.pending_files = ["C:/x/datos.csv"]
            self.p.send()
            self.assertEqual(env, [])
            a.run = None
            self.p.pump()
            vueltas(hasta=lambda: env)
            self.assertEqual(env, [(a.id, "mira este archivo", [], ["C:/x/datos.csv"])])

    def test_pregunta_rapida_con_el_agente_ocupado(self):
        a = charla("A")
        self.p.open_session(a.id)
        self.p.input.setPlainText("a medio escribir en A")
        a.run = mock.Mock(t0=time.time())
        a.run.queued.return_value = []
        self.p.busy = True
        try:
            with Enviados() as env, mock.patch.object(self.w, "_show"):
                self.w.quick_send("¿qué hora es en Tokio?", None)
                vueltas(hasta=lambda: env)
                self.assertEqual([t for _, t, _, _ in env], ["¿qué hora es en Tokio?"])
                self.assertNotEqual(env[0][0], a.id)
        finally:
            a.run = None
        self.p.open_session(a.id)
        self.assertEqual(self.p.input.toPlainText(), "a medio escribir en A")

    def test_mensaje_que_no_llego_a_verse_aunque_mires_otro_chat(self):
        a, b = charla("A"), charla("B")
        self.p.open_session(b.id)
        a.leftover = ["esto no lo vio"]              # terminó mientras mirabas B
        self.p.open_session(a.id)
        montada(self.p)
        self.assertEqual(self.p.input.toPlainText(), "esto no lo vio")

    def test_ajustes_no_apaga_el_chat_temporal(self):
        self.w.toggle_temp(True)
        self.assertTrue(self.p.temp_next)
        with mock.patch.object(D, "SettingsDialog"):
            self.w.settings()
        self.assertTrue(self.p.temp_next, "lo que escribieras después se guardaría en el historial")
        self.w.toggle_temp(False)


class RespuestasAnteriores(unittest.TestCase):
    def setUp(self):
        self.w = ventana()
        self.p = self.w.chat

    def _responder(self, s, texto):
        """Hace de agente: contesta al último mensaje con ese texto."""
        def send(ses, text, images=(), files=(), attach_text=None, marker=None, **k):
            ses.data["messages"] += [{"role": "user", "content": text}, {"role": "assistant", "content": texto}]
            ses.add_event({"t": "user", "text": text, "images": list(images), "files": []})
            ses.add_event({"t": "turn_start", "step": 1})
            for x in (texto[:4], texto[4:]):
                ses.add_event({"t": "delta", "kind": "content", "text": x})
            ses.add_event({"t": "assistant_end", "text": texto})
            ses.add_event({"t": "turn_end"})
        return mock.patch.object(core.Session, "send", send)

    def test_regenerar_conserva_la_anterior(self):
        s = charla("Con alternativas", "uno", "dos")
        self.p.open_session(s.id)
        montada(self.p)
        with self._responder(s, "otra respuesta"):
            self.p.regenerate()
        montada(self.p)
        ult = self.p.blocks[-1]
        self.assertEqual(ult.text, "otra respuesta")
        self.assertFalse(ult.alts.isHidden(), "debe poder volverse a la anterior")
        self.assertEqual(ult.alts.lab.text(), "2/2")
        self.p.pick_answer(0)
        montada(self.p)
        self.assertEqual(self.p.blocks[-1].text, "respuesta a dos")
        self.assertEqual(self.p.blocks[-1].alts.lab.text(), "1/2")
        self.assertEqual([m["content"] for m in s.data["messages"]], ["uno", "respuesta a uno", "dos", "respuesta a dos"])
        self.assertEqual([e["i"] for e in s.events], list(range(len(s.events))))
        self.p.pick_answer(1)
        montada(self.p)
        self.assertEqual(self.p.blocks[-1].text, "otra respuesta")
        self.assertEqual(s.data["messages"][-1]["content"], "otra respuesta")
        core.SESSIONS.pop(s.id)                          # y sigue ahí al volver a abrir Jayth
        core.load_sessions()
        self.p.open_session(None)
        montada(self.p)
        self.p.open_session(s.id)
        montada(self.p)
        vueltas(hasta=lambda: self.p._loading is None)
        self.assertEqual(self.p.blocks[-1].alts.lab.text(), "2/2")

    def test_regenerar_con_el_modelo_apagado_no_borra_nada(self):
        s = charla("Apagado", "uno")
        self.p.open_session(s.id)
        montada(self.p)
        core.SET.update({"llm_mode": "local"})
        self.addCleanup(core.SET.update, {"llm_mode": "external"})
        self.w.llm = {"state": "off"}
        with mock.patch.object(core.SET, "ready", lambda: True), Enviados() as env:
            self.p.regenerate()
            self.assertEqual(env, [])
        self.assertEqual(s.data["messages"][-1]["content"], "respuesta a uno")


class EditorQueNoEstropea(unittest.TestCase):
    def setUp(self):
        from jayth.codeview import EditorTabs
        self.d = tempfile.mkdtemp(prefix="jayth_editor_")
        self.addCleanup(shutil.rmtree, self.d, True)
        core.SET.update({"editor_autosave": "off"})
        self.addCleanup(core.SET.update, {"editor_autosave": "delay"})
        self.tabs = EditorTabs()

    def _editar(self, nombre, datos, escribir="X"):
        p = os.path.join(self.d, nombre)
        with open(p, "wb") as f:
            f.write(datos)
        t = self.tabs.open(p)
        self.assertIsNotNone(t.editor, "debe abrirse como texto")
        t.editor.insertPlainText(escribir)                # al principio del archivo
        self.assertTrue(t.dirty)
        self.assertTrue(t.save())
        self.assertFalse(t.dirty or t.changed_on_disk())
        with open(p, "rb") as f:
            return f.read()

    def test_archivo_ansi_conserva_las_tildes(self):
        datos = "canción;año\r\ncamión;5 €\r\n".encode("cp1252")
        self.assertEqual(self._editar("lista.txt", datos), b"X" + datos)

    def test_saltos_de_linea_bom_y_espacios_duros(self):
        for nombre, datos, ini in (("a.py", b"uno\r\ndos\r\n", b""), ("b.py", b"uno\ndos\n", b""),
                                   ("c.txt", "á\u00a0b\r\n".encode("utf-8"), b"\xef\xbb\xbf"),
                                   ("d.txt", "señal\r\n".encode("utf-16-le"), b"\xff\xfe")):
            x = "X".encode("utf-16-le") if ini == b"\xff\xfe" else b"X"
            self.assertEqual(self._editar(nombre, ini + datos), ini + x + datos, nombre)

    def test_un_signo_que_no_cabe_no_se_pierde(self):
        r = self._editar("e.txt", "año\r\n".encode("cp1252"), "→")
        self.assertIn("→año", r.decode("utf-8-sig"))

    def test_solo_lectura_avisa_y_no_pierde_lo_escrito(self):
        p = os.path.join(self.d, "fijo.txt")
        with open(p, "w") as f:
            f.write("original")
        t = self.tabs.open(p)
        t.editor.insertPlainText("nuevo ")
        os.chmod(p, 0o444)
        self.addCleanup(os.chmod, p, 0o666)
        with mock.patch.object(QMessageBox, "exec"), mock.patch.object(QMessageBox, "clickedButton", return_value=None):
            self.tabs.save_current()                      # Ctrl+S: antes, una excepción
        self.assertTrue(t.dirty and t.save_error)
        self.assertFalse(self.tabs.close_all(), "lo que no se guardó se queda abierto")
        self.assertEqual(self.tabs.tabs(), [t])
        self.assertIn("nuevo original", t.text())


class TemaYLetra(unittest.TestCase):
    def setUp(self):
        self.w = ventana()

    def _aplicar(self, tema, letra):
        core.SET.update({"theme": tema, "font_scale": letra})
        self.w.apply_theme()
        vueltas(3)

    def test_cambiar_el_tema_no_pierde_nada(self):
        d = tempfile.mkdtemp(prefix="jayth_tema_")
        self.addCleanup(shutil.rmtree, d, True)
        f = os.path.join(d, "a.py")
        with open(f, "w") as h:
            h.write("x = 1\n")
        core.SET.update({"editor_autosave": "off"})
        self.addCleanup(core.SET.update, {"editor_autosave": "delay"})
        t = self.w.code.tabs.open(f)
        t.editor.insertPlainText("sin guardar ")
        s = charla("Tema")
        self.w.chat.open_session(s.id)
        self.w.chat.input.setPlainText("a medio escribir")
        antes = [x for x in APP.topLevelWidgets() if isinstance(x, D.Main)]

        def cambiar(**k):                                 # como al cerrar Ajustes con otro tema
            core.SET.update({"theme": "dark", "font_scale": 130})
            return mock.Mock()
        with mock.patch.object(D, "SettingsDialog", side_effect=lambda *a: cambiar()):
            self.w.settings()
        self.addCleanup(self._aplicar, "light", 100)
        vueltas(3)
        self.assertEqual([x for x in APP.topLevelWidgets() if isinstance(x, D.Main)], antes, "ni otra ventana ni la vieja por detrás")
        self.assertEqual(self.w.code.tabs.tabs(), [t])
        self.assertTrue(t.dirty)
        self.assertIn("sin guardar", t.editor.toPlainText())
        self.assertEqual(self.w.chat.input.toPlainText(), "a medio escribir")
        # y de verdad cambió: ni un color del tema claro en los estilos escritos a mano
        claros = {v.lower() for k, v in theme.PALETTES["light"].items() if v.lower() not in ("#ffffff", "#c42b35")}
        from PySide6.QtWidgets import QWidget
        for x in [self.w] + self.w.findChildren(QWidget):
            self.assertFalse([c for c in claros if c in x.styleSheet().lower()], x)
        t.dirty = False
        self.w.code.tabs.close_all()

    def test_el_medidor_de_memoria_se_lee_entero(self):
        from PySide6.QtGui import QFontMetrics
        self._aplicar("light", 130)
        self.addCleanup(self._aplicar, "light", 100)
        r = self.w.chat.ctx_ring
        r.set_value(100, 100)
        f = r.font()
        f.setPointSizeF(theme.fs(8.5))
        self.assertGreaterEqual(r.width() - 30, QFontMetrics(f).horizontalAdvance("100 %"))

    def test_la_letra_grande_llega_a_las_respuestas(self):
        from jayth import chatview as CV
        def alto(texto):
            v = CV.MessageView()
            v.setText(texto)
            v.resize(600, 100)
            return [x.font().pointSizeF() for x in v.findChildren(CV.TextView) if not x.ensurePolished()]
        txt = "Hola\n\n```py\nx = 1\n```\n\n```bash\nls\n```"
        a = alto(txt)
        self._aplicar("light", 130)
        self.addCleanup(self._aplicar, "light", 100)
        b = alto(txt)
        self.assertEqual(len(a), 3)
        for x, y in zip(a, b):
            self.assertAlmostEqual(y, x * 1.3, delta=0.15)

    def test_contraste_de_la_letra(self):
        def lum(h):
            v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
            return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]

        def con(a, b):
            a, b = sorted((lum(a), lum(b)), reverse=True)
            return (a + .05) / (b + .05)
        for tema, p in theme.PALETTES.items():
            for k in ("tx", "mut", "faint", "acc", "ok", "warn", "bad", "info"):
                for f in ("bg", "side", "panel"):
                    self.assertGreaterEqual(con(p[k], p[f]), 4.5, (tema, k, f))
            self.assertGreaterEqual(con(p["on_acc"], p["acc"]), 4.5)


B = QMessageBox.StandardButton


class Trabajando:
    """Una conversación con el agente en marcha."""

    def __enter__(self):
        self.s = charla("Informe")
        self.s.run = mock.Mock(waiting=None)
        return self.s

    def __exit__(self, *a):
        self.s.run = None


class NoCortarAlAgente(unittest.TestCase):
    def setUp(self):
        self.w = ventana()
        self.addCleanup(core.SET.update, {"llm_mode": "external", "models": [], "active_model": ""})
        self.addCleanup(setattr, self.w, "llm", {"state": "ready"})

    def _cortes(self, fn, respuesta):
        with Trabajando(), mock.patch.object(core.LLM_MGR, "stop") as stop, mock.patch.object(core.LLM_MGR, "start", return_value=None), \
                mock.patch.object(QMessageBox, "question", return_value=respuesta) as q:
            fn()
        return stop.call_count, q.call_count

    def test_apagar_el_modelo_pregunta(self):
        core.SET.update({"llm_mode": "local", "models": [{"id": "a", "name": "A", "path": __file__}], "active_model": "a"})
        self.w.llm = {"state": "ready"}
        with mock.patch.object(core.SET, "ready", return_value=True):
            self.assertEqual(self._cortes(self.w.toggle_llm, B.No), (0, 1))
            self.assertEqual(self.w.llm["state"], "ready")
            self.assertEqual(self._cortes(self.w.toggle_llm, B.Yes), (1, 1))

    def test_cambiar_de_modelo_pregunta(self):
        core.SET.update({"llm_mode": "local", "models": [{"id": "a", "name": "A", "path": __file__}, {"id": "b", "name": "B", "path": __file__}],
                         "active_model": "a"})
        self.assertEqual(self._cortes(lambda: self.w._use_model("b"), B.No), (0, 1))
        self.assertEqual(core.SET.snapshot()["active_model"], "a")
        from jayth.wizard import ModelsDialog
        d = ModelsDialog(None)
        self.addCleanup(d.deleteLater)
        d.t.selectRow(1)
        self.assertEqual(self._cortes(d.activate, B.No), (0, 1))
        self.assertEqual(core.SET.snapshot()["active_model"], "a")


class LoQueSeVeMientrasTrabaja(unittest.TestCase):
    """Leer cien contratos tarda horas: la ventana enseñaba el lienzo de crear imágenes («Preparando, llevas 0 s») en vez de por cuál va,
    y el plan seguía girando al terminar."""

    def setUp(self):
        self.w = ventana()
        self.s = core.new_session()
        self.addCleanup(self.s.delete)
        self.w.chat.open_session(self.s.id)

    def pasa(self, *evs):
        for e in evs:
            self.s.events.append(dict(e, ts=time.time()))
        self.w.chat.pump()
        vueltas(3)

    def test_una_lectura_larga_dice_por_donde_va(self):
        from jayth import piezas as P, tools as T
        for text, part in (("37 / 100 · 048 escaneo.pdf · quedan unos 2 h 10 min", 0.37), ("0:31 / ~2:04", 0.25), ("1:00:00 / 2:00:00", 0.5), ("512 KB / 2 MB", 0.25), ("12,5 MB / 50.0 MB", 0.25),
                           ("Voz, escena 2 de 5 · 1 / 4", 0.25), ("40 %", 0.4), ("0:45", None), ("Trabajando…", None), ("3 / 0", None), ("9 / 3", 1.0)):
            self.assertEqual(P.part_done(text), part, text)
        self.s.run = mock.Mock(t0=time.time(), queued=lambda: [])
        self.addCleanup(setattr, self.s, "run", None)
        self.addCleanup(T.PROGRESS.clear)
        self.pasa({"t": "user", "text": "Lee los contratos"}, {"t": "tool_call", "id": "c1", "name": "review_files", "args": {"files": ["Contratos"]}, "approval": "auto"})
        T.PROGRESS["c1"] = {"text": "37 / 100 · 048 escaneo.pdf"}
        self.pasa()
        line = self.w.chat.rows["c1"].live_canvas
        self.assertIsInstance(line, P.LiveLine)
        self.assertEqual((line.text.text(), line.bar.value(), line.bar.isHidden()), ("37 / 100 · 048 escaneo.pdf", 370, False))
        T.PROGRESS.clear()
        T.PROGRESS["c2"] = {"phase": "dibujando", "step": 1, "steps": 4, "size": (512, 512)}      # crear una imagen: el lienzo de siempre
        self.pasa({"t": "tool_call", "id": "c2", "name": "generate_image", "args": {"prompt": "un gato"}, "approval": "auto"})
        self.assertIsInstance(self.w.chat.rows["c2"].live_canvas, P.GenCanvas)

    def test_al_terminar_el_plan_se_recoge_y_no_gira(self):
        from jayth import piezas as P
        plan = {"t": "plan", "items": [{"content": "Leer", "status": "in_progress"}, {"content": "Contar", "status": "pending"}]}
        panel = self.w.chat.plan_panel
        for fin, recogido in (([{"t": "turn_end"}], True), ([{"t": "info", "text": "Detenido."}, {"t": "turn_end"}], False), ([{"t": "error", "text": "se cortó"}, {"t": "turn_end"}], False)):
            self.s.run = mock.Mock(t0=time.time(), queued=lambda: [])
            self.pasa({"t": "user", "text": "Hazlo"}, plan)
            self.assertFalse(panel.body.isHidden())
            self.s.run = None
            self.pasa(*fin)
            self.assertEqual((panel.body.isHidden(), [sp.t.isActive() for sp in panel.body.findChildren(P.Spinner)]), (recogido, [False]), fin)
            self.assertEqual(panel.title.text(), "Plan" if recogido else "Plan · 0 de 2")      # «0 de 2» con el trabajo hecho engañaba
            self.s.data["plan"] = plan["items"]
            self.w.chat.open_session(self.s.id)                                             # y al volver a abrirla, igual
            self.assertEqual((panel.body.isHidden(), panel.title.text()), (recogido, "Plan" if recogido else "Plan · 0 de 2"), fin)

    def test_las_rutas_largas_se_ven_cortas_y_se_copian_enteras(self):
        from jayth import chatview as V
        base = tempfile.mkdtemp(prefix="jayth_rutas_")
        self.addCleanup(shutil.rmtree, base, True)
        dentro = os.path.join(base, "cuentas", "enero.xlsx")
        os.makedirs(os.path.dirname(dentro))
        fuera = os.path.join(tempfile.mkdtemp(prefix="jayth_otra_carpeta_bastante_larga_", dir=base), "informes de este trimestre", "resumen.docx")
        os.makedirs(os.path.dirname(fuera))
        for f in (dentro, fuera):
            open(f, "w").close()
        no_esta = os.path.join(base, "cuentas", "febrero.xlsx")
        with mock.patch.object(self.w.chat, "workspace", lambda: base):
            t = V.RichText()
            t.setParent(self.w.chat)
            self.addCleanup(t.deleteLater)
            t.setText("📄 Está en `%s`, y falta `%s`." % (dentro, no_esta))
            ver = t.document().toPlainText().replace("\ufffc", "").replace("\u2009", "")
            self.assertEqual(ver, "📄 Está en %s, y falta %s." % (os.path.join("cuentas", "enero.xlsx"), no_esta))
            self.assertEqual(sorted(t._links), sorted([dentro, no_esta]))
            t.selectAll()
            self.assertEqual(t.createMimeDataFromSelection().text(), "📄 Está en %s, y falta %s." % (dentro, no_esta))
            t.setText("📄📄 %s listo" % dentro)                     # sin comillas, y con emojis delante
            self.assertEqual(t.document().toPlainText().replace("\ufffc", "").replace("\u2009", ""), "📄📄 %s listo" % os.path.join("cuentas", "enero.xlsx"))
        corta = V.short_path(fuera, os.path.join(base, "cuentas"))
        self.assertTrue(corta.endswith(os.sep.join(["…", "informes de este trimestre", "resumen.docx"])), corta)
        self.assertEqual(V.short_path(os.path.join(base[:3], "a", "b.txt")), os.path.join(base[:3], "a", "b.txt"))


class FormulariosSinGuardar(unittest.TestCase):
    def test_tareas(self):
        from jayth.tasks_ui import TasksDialog
        from jayth import schedule as SC
        core.SET.update({"tasks": []})
        self.addCleanup(core.SET.update, {"tasks": []})
        a, b = SC.add(SC.new_task("A", "haz a")), SC.add(SC.new_task("B", "haz b"))
        d = TasksDialog(None)
        self.addCleanup(d.deleteLater)
        d.e_prompt.setPlainText("texto largo que no quiero perder")
        with mock.patch.object(QMessageBox, "question", return_value=B.Cancel) as q:
            d.lst.setCurrentRow(1)
            d.reject()
            d._new()
        self.assertEqual(q.call_count, 3)
        self.assertEqual(d.e_prompt.toPlainText(), "texto largo que no quiero perder")
        self.assertEqual((d.cur, d.lst.currentRow()), (a["id"], 0))
        with mock.patch.object(QMessageBox, "question", return_value=B.Save):
            d.lst.setCurrentRow(1)
        self.assertEqual((d.cur, d.lst.currentRow(), d.e_prompt.toPlainText()), (b["id"], 1, "haz b"))
        self.assertEqual(SC.all_tasks()[0]["prompt"], "texto largo que no quiero perder")
        with mock.patch.object(QMessageBox, "question") as q:         # sin cambios, ni una pregunta
            d.lst.setCurrentRow(0)
            d.reject()
        self.assertEqual(q.call_count, 0)

    def test_asistentes_y_habilidades(self):
        from jayth.assistants import AssistantsDialog
        core.SET.update({"assistants": [{"id": "x", "name": "Uno", "instructions": "i", "files": []}]})
        self.addCleanup(core.SET.update, {"assistants": []})
        d = AssistantsDialog(None)
        self.addCleanup(d.deleteLater)
        d._a_new()
        d.a_inst.setPlainText("instrucciones largas")
        with mock.patch.object(QMessageBox, "question", return_value=B.Save) as q:      # sin nombre no se puede guardar: no se cierra
            d.reject()
        self.assertEqual((q.call_count, d.a_inst.toPlainText()), (1, "instrucciones largas"))
        with mock.patch.object(QMessageBox, "question", return_value=B.Cancel) as q:
            d.a_list.setCurrentRow(0)
        self.assertEqual((q.call_count, d.a_inst.toPlainText(), d.a_list.currentRow()), (1, "instrucciones largas", -1))
        with mock.patch.object(QMessageBox, "question", return_value=B.Discard):
            d.a_list.setCurrentRow(0)
        d.s_body.setPlainText("pasos")
        with mock.patch.object(QMessageBox, "question", return_value=B.Cancel) as q:
            d.reject()
        self.assertEqual((q.call_count, d.tabs.currentIndex()), (1, 1))


class TareasProgramadas(unittest.TestCase):
    def setUp(self):
        self.w = ventana()
        core.SET.update({"tasks": []})
        self.addCleanup(core.SET.update, {"tasks": []})
        self.w._task_runs, self.w._task_queue = {}, []

    def test_un_fallo_no_la_apaga(self):
        from jayth import schedule as SC
        t = SC.add(SC.new_task("Noticias", "resume"))
        SC.update(t["id"], next=time.time() - 5)
        with mock.patch.object(core.Session, "send", return_value="sin conexión"), mock.patch.object(self.w, "toast") as aviso:
            self.w._tick_tasks()
        t = SC.all_tasks()[0]
        self.assertTrue(t["enabled"])
        self.assertTrue(30 < t["next"] - time.time() < 600, "se reintenta pronto")
        self.assertIn("sin conexión", aviso.call_args[0][0])

    def test_si_falla_a_medias_tambien_se_reintenta(self):
        from jayth import schedule as SC
        t = SC.add(SC.new_task("Una vez", "haz", kind="once", time_="23:59"))
        s = charla("Tarea")
        s.add_event({"t": "error", "text": "se cayó"})
        s.data["task"] = t["id"]
        SC.update(t["id"], enabled=False, last_run=time.time(), next=None)
        self.w._task_runs = {s.id: "Una vez"}
        with mock.patch.object(self.w, "toast") as aviso:
            self.w._tick_tasks()
        t = SC.all_tasks()[0]
        self.assertTrue(t["enabled"] and t["next"] and t["next"] > time.time())
        self.assertIn("se cayó", aviso.call_args[0][0])


class TextosCiertos(unittest.TestCase):
    def setUp(self):
        self.w = ventana()
        self.addCleanup(core.SET.update, {"llm_mode": "external", "external_url": "http://127.0.0.1:1/v1", "external_model": "prueba",
                                          "external_provider": "", "providers": [], "mcp_servers": [], "rpc_servers": []})

    def _pie(self, **cfg):
        core.SET.update(cfg)
        self.w.chat.sync()
        return self.w.chat.hint.text()

    def test_el_pie_dice_donde_piensa_el_modelo(self):
        self.assertEqual(self._pie(llm_mode="local"), "Se ejecuta en tu equipo")
        self.assertEqual(self._pie(llm_mode="external", external_url="http://localhost:11434/v1", external_model="qwen3:8b"), "Se ejecuta en tu equipo")
        nube = self._pie(external_url="https://api.openai.com/v1", external_provider="p", external_model="gpt",
                         providers=[{"id": "p", "name": "OpenAI", "url": "https://api.openai.com/v1", "models": ["gpt"]}])
        self.assertNotIn("en tu equipo", nube)
        self.assertIn("OpenAI", nube)
        self.assertIn("192.168.1.20", self._pie(external_url="http://192.168.1.20:8080/v1", external_provider=""))
        self.assertIn("Ollama Cloud", self._pie(external_url="http://127.0.0.1:11434/v1", external_model="gpt-oss:120b-cloud"))
        self.assertIn("10.0.0.7", self._pie(llm_mode="local", rpc_servers=["10.0.0.7:50052"]))

    def test_privacidad_segun_lo_que_se_usa(self):
        from jayth.settings_ui import leaves
        base = core.SET.snapshot()
        local = " ".join(x[2] for x in leaves(dict(base, llm_mode="local", mcp_servers=[], tts_voice="auto")))
        self.assertIn("no salen", local)
        nube = " ".join(x[2] for x in leaves(dict(base, llm_mode="external", external_url="https://api.anthropic.com/v1", external_provider="",
                                                  mcp_servers=[{"name": "Gmail", "url": "https://x"}, {"name": "Apagado", "url": "https://y", "enabled": False}],
                                                  tts_voice="azure", azure_speech_key="k")))
        for x in ("api.anthropic.com", "Gmail", "Azure"):
            self.assertIn(x, nube)
        self.assertNotIn("no salen", nube)
        self.assertNotIn("Apagado", nube)

    def test_el_dictado_dice_lo_que_baja(self):
        from jayth import voice
        core.SET.update({"voice_model": "large-v3"})
        self.addCleanup(core.SET.update, {"voice_model": "auto"})
        with mock.patch.object(voice, "stt_ready", return_value=False), mock.patch.object(voice, "model_ready", return_value=False), \
                mock.patch.object(QMessageBox, "question", return_value=B.No) as q, mock.patch.object(core, "_HW", []), \
                mock.patch.object(core, "_hardware", side_effect=lambda: core._HW.append({"gpus": [], "ram_total": 16.0, "cpu_cores": 8}) or core._HW[0]) as mira:
            self.w.chat._prepare_dictation()
            self.assertFalse(q.called, "el equipo se detecta aparte (tarda segundos): la ventana no espera")
            vueltas(hasta=lambda: q.called)
            self.assertEqual(mira.call_count, 1)
        self.assertIn("3.0 GB", q.call_args[0][2].replace(",", "."))          # 3090 + 130 MB de verdad, en unidades del sistema

    def test_los_dialogos_se_borran_al_cerrarlos(self):
        from PySide6.QtWidgets import QDialog
        vistos = []

        def exec_(d):
            vistos.append(d)
            d.destroyed.connect(lambda *_: vistos.append("borrado"))
            return 0
        with mock.patch.object(QDialog, "exec", exec_):
            self.w.tasks()
        vueltas(3)
        self.assertEqual(vistos[-1], "borrado", "quedaba vivo, con sus temporizadores, hasta cerrar Jayth")

    def test_las_grabaciones_de_voz_no_se_quedan(self):
        from jayth import voces_ui as VU, voces as VS
        import glob
        aparte = tempfile.mkdtemp(prefix="jayth_prueba_")               # (en la carpeta temporal común puede haber restos de otros)
        self.addCleanup(shutil.rmtree, aparte, True)
        t = mock.patch.object(tempfile, "tempdir", aparte)
        t.start()
        self.addCleanup(t.stop)
        d = VU.CreateVoiceDialog(None, "es")
        self.addCleanup(d.deleteLater)
        d.rec = mock.Mock()
        d.rec.stop = lambda path: (os.makedirs(os.path.dirname(path), exist_ok=True), open(path, "wb").write(b"RIFF"), path)[2]
        with mock.patch.object(VS, "audio_seconds", return_value=20.0), mock.patch.object(VS, "_to_wav", side_effect=lambda a, b: shutil.copyfile(a, b)), \
                mock.patch.object(VS, "analyze_voice", return_value={"good": True, "notes": []}):
            d._toggle()
            vueltas(hasta=lambda: "Pulsa" in d.state.text())
        self.assertTrue(os.path.isfile(d.audio))
        with mock.patch.object(QMessageBox, "question", return_value=B.No):         # una grabación no se tira sin preguntar
            d.reject()
        self.assertTrue(os.path.isfile(d.audio))
        antes = d.audio
        with mock.patch.object(QMessageBox, "question", return_value=B.Yes):
            d.reject()
        self.assertFalse(os.path.exists(antes))
        self.assertFalse(os.path.exists(os.path.join(VS.VOICE_DIR, "_grabacion.wav")))
        self.assertEqual(glob.glob(os.path.join(aparte, "jayth_voz_*")), [])


class Asistente(unittest.TestCase):
    def setUp(self):
        from jayth import wizard as WZ, provision as P
        self.WZ, self.P = WZ, P
        self.w = ventana()
        self.addCleanup(WZ.BACKGROUND.clear)
        self.addCleanup(core.SET.update, {"mode": "ask", "llm_mode": "external", "models": [], "active_model": ""})
        for x in (mock.patch.object(WZ.HW, "detect", return_value={"cpu": "x", "cores": 4, "ram": 8 << 30, "vram": 0, "gpus": [], "nvidia": []}),
                  mock.patch.object(WZ.CV, "other_apps_models", return_value=[]), mock.patch.object(P, "catalog", return_value=[])):
            x.start()
            self.addCleanup(x.stop)

    def _z(self):
        z = self.WZ.SetupWizard(None)
        self.addCleanup(z.deleteLater)
        return z

    def test_se_elige_cuanto_permiso(self):
        z = self._z()
        self.assertTrue(z.mode_radios["ask"].isChecked(), "marca el que hay")
        z.mode_radios["edits"].setChecked(True)
        z.next()
        self.assertEqual(core.SET.snapshot()["mode"], "edits")

    def _bajar(self, z, paso):
        job = self.P.Job()
        job.add("Modelo", paso, size=100)
        z.pending_model = {"id": "nuevo", "name": "Nuevo", "quant": "Q4", "path": __file__, "mmproj": "", "size": 1}
        z.pending_cfg = {"backend": "cpu", "threads": 2, "n_ctx": 0, "models_dir": tempfile.gettempdir()}
        z.next()
        z._start_job(job)
        return job

    def test_la_descarga_sigue_en_segundo_plano(self):
        import threading
        z, sigue = self._z(), threading.Event()

        def paso(pr, stop, res):
            pr(40, 100, "descargando")
            sigue.wait(5)
            res.update(llama_exe=sys.executable, llama_tag="b1")
        job = self._bajar(z, paso)
        vueltas(hasta=lambda: z.pct == 40)
        with mock.patch.object(self.w, "toast") as aviso, mock.patch.object(self.w, "_use_model") as usar:
            z.reject()                                       # la ×: antes cancelaba la descarga
            self.assertFalse(job.stop.is_set())
            self.assertEqual(self.WZ.BACKGROUND, [z])
            self.assertIn("40 %", z.progress_text())
            sigue.set()
            vueltas(hasta=lambda: not self.WZ.BACKGROUND)
            self.assertIn("está listo", aviso.call_args[0][0])
            self.assertEqual(core.SET.snapshot()["llm_mode"], "external", "no cambia el modelo con el que estás trabajando")
            aviso.call_args[0][2]()
            usar.assert_called_with("nuevo")

    def test_si_falla_se_puede_volver_atras(self):
        z = self._z()

        def paso(pr, stop, res):
            raise RuntimeError("sin espacio")
        self._bajar(z, paso)
        vueltas(hasta=lambda: z.job is None)
        self.assertFalse(z.b_back.isHidden())
        self.assertEqual(z.b_next.text(), "Reintentar")
        z.back()
        self.assertIs(z.stack.currentWidget(), z.p_model)

    def test_el_buscador_encuentra_modelos_de_cualquier_autor(self):
        P, entrada = self.P, lambda r, n, **k: dict(self.P._entry(r, n, pipeline="text-generation"), **k)
        cat = [entrada("unsloth/Qwen3.5-2B-GGUF", 2e9), entrada("unsloth/Gemma-4-4B-GGUF", 4e9)]
        hub = [entrada("AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF", 56e9, author="AtomicChat"), entrada("otro/Qwen4-2B-Uncensored-GGUF", 2e9, author="otro"),
               entrada("unsloth/Qwen3.5-2B-GGUF", 2e9, author="unsloth")]
        for x in (mock.patch.object(P, "catalog", return_value=cat), mock.patch.object(P, "hf_files", side_effect=OSError("sin internet"))):
            x.start()
            self.addCleanup(x.stop)
        z = self._z()
        z.hub_t.setInterval(0)
        z.go(z.p_model)
        filas = lambda: [" · ".join(z.cat_table.item(i, c).text() for c in (0, 2)) for i in range(z.cat_table.rowCount())]
        vueltas(hasta=lambda: len(filas()) == 2)
        with mock.patch.object(P, "search_models", return_value=hub) as busca:
            z.cat_search.setText("qw")
            vueltas(20)
            busca.assert_not_called()                                            # con dos letras aún no se pregunta a internet
            z.cat_search.setText("Qwen uncensored")
            vueltas(hasta=lambda: any("AtomicChat" in t for t in filas()))
            self.assertIn("Qwen4 35B A3B Uncensored · AtomicChat", filas())
            self.assertEqual(sum("Qwen3.5" in t for t in filas()), 0, "lo del catálogo no se repite")
            self.assertEqual(z.hub_lbl.text(), "Hugging Face: 2 de otros autores.")
            z.cat_filter.setCurrentIndex(z.cat_filter.findData("fit"))            # en 8 GB no cabe: se dice que está, pero oculto
            self.assertNotIn("Qwen4 35B A3B Uncensored · AtomicChat", filas())
            self.assertEqual(z.hub_lbl.text(), "Hugging Face: 1 de otros autores. Los filtros ocultan 1.")
            z.cat_filter.setCurrentIndex(0)
            z.cat_search.setText("https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF")
            vueltas(hasta=lambda: bool(filas()) and "AtomicChat" in filas()[0])
            self.assertIn("AtomicChat", filas()[0], "el que se pide por su nombre, el primero")
            z.cat_search.clear()
            self.assertEqual(len(filas()), 2)
        with mock.patch.object(P, "search_models", side_effect=OSError("sin internet")):
            z.cat_search.setText("gemma")
            vueltas(hasta=lambda: "sin internet" in z.hub_lbl.text())
            self.assertEqual(len(filas()), 1)
            self.assertTrue(filas()[0].startswith("Gemma 4 4B"))

    def test_intro_en_una_casilla_no_cierra_el_asistente(self):
        from PySide6.QtTest import QTest
        z = self._z()
        z.go(z.p_model)
        z.cat_search.setText("qwen")
        with mock.patch.object(self.P, "search_models", return_value=[]) as busca:
            z.show()                                     # (fuera de la pantalla) Qt solo elige el botón que se pulsa solo al mostrarla
            z.activateWindow()
            for casilla in (z.cat_search, z.dest):
                casilla.setFocus()
                vueltas(3)
                QTest.keyClick(casilla, Qt.Key_Return)
                self.assertTrue(z.isVisible(), "Intro cerraba el asistente")
                self.assertIs(z.stack.currentWidget(), z.p_model)
            vueltas(hasta=lambda: busca.called)
            self.assertTrue(busca.called)

    def test_propuestas_segun_el_equipo(self):
        from jayth import sugerencias as S
        cfg = dict(core.SET.snapshot(), llm_mode="external", image_gen=True)
        with mock.patch.object(S, "_media", return_value=(True, True)), mock.patch.object(S, "_video", return_value=True), \
                mock.patch.object(S, "pequeno", return_value=False):
            self.assertIn("música", S.chat(cfg)[1][2])
        with mock.patch.object(S, "_media", return_value=(False, False)), mock.patch.object(S, "_video", return_value=False), \
                mock.patch.object(S, "pequeno", return_value=False):
            self.assertNotIn("vídeo", " ".join(x[2] for x in S.chat(cfg)))
        solo = {"id": "c", "name": "c", "path": __file__}
        with mock.patch.object(core, "model_caps", return_value={"tools": False}):
            self.assertEqual(len(S.chat(dict(cfg, llm_mode="local", models=[solo], active_model="c"))), 2)
        d = tempfile.mkdtemp(prefix="jayth_prop_")
        self.addCleanup(shutil.rmtree, d, True)
        self.assertIs(S.code(d), S.CODE_NEW)
        open(os.path.join(d, "a.py"), "w").close()
        self.assertIs(S.code(d), S.CODE_HERE)


class Ajustes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):                                              # (una vez: aplicar el tema repinta todo lo abierto)
        cls.addClassCleanup(theme.apply, APP, "light", 100)           # la ventana de las demás pruebas está en claro
        theme.apply(APP, "dark", 100)

    def setUp(self):
        from jayth import settings_ui as S
        self.S = S
        x = mock.patch.object(core, "_HW", [{"cpu": "x", "cores": 4, "ram": 8 << 30, "vram": 0, "gpus": [], "engine": {}}])
        x.start()
        self.addCleanup(x.stop)

    def _abrir(self, page="General", w=1000, h=700):
        d = self.S.SettingsDialog(None, page)
        self.addCleanup(d.deleteLater)
        d.resize(w, h)
        d.show()
        vueltas(3)
        return d

    def _fila(self, key):
        return {it.data(0x0100): i for i, it in ((i, self.d.nav.item(i)) for i in range(self.d.nav.count()))}[key]

    def test_cada_pagina_se_monta_al_entrar_y_el_buscador_las_encuentra(self):
        d = self.d = self._abrir()
        self.assertEqual(sum(b is None for b in d.builders), 1, "al abrir solo se monta la que se ve")
        d.find.setText("semilla")                            # está en Generación, que no se ha visitado
        vueltas(hasta=lambda: not any(d.builders), tope=60)
        self.assertEqual(d.nav.currentItem().data(0x0100), "Generación")
        self.assertTrue(d.nav.item(self._fila("Música")).isHidden())
        d.find.clear()
        self.assertFalse(d.nav.item(self._fila("Música")).isHidden())

    @unittest.skipUnless(os.path.isfile(SEGOE), "sin la letra de la aplicación los anchos no son los de verdad")
    def test_no_se_corta_nada_con_la_letra_muy_grande(self):
        from PySide6.QtGui import QFontDatabase
        for f in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"):
            QFontDatabase.addApplicationFont(os.path.join(os.path.dirname(SEGOE), f))
        self.addCleanup(theme.apply, APP, "dark", 100)
        theme.apply(APP, "light", 130)
        self.addCleanup(theme.apply, APP, "dark", 100)
        d = self._abrir()
        for i in range(d.nav.count()):
            d.nav.setCurrentRow(i)
            vueltas(4)
            sc = d.pages.currentWidget()
            self.assertLessEqual(sc.widget().minimumSizeHint().width(), sc.viewport().width(), d.nav.item(i).text())

    def test_la_rueda_baja_la_pagina(self):
        from PySide6.QtCore import QPoint, QPointF
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QComboBox, QSpinBox
        d = self._abrir("Rendimiento", h=500)
        sc = d.pages.currentWidget()

        def girar(w):
            sc.ensureWidgetVisible(w)
            vueltas(1)
            QTest.wheelEvent(d.windowHandle(), QPointF(w.mapTo(d, QPoint(8, 8))), QPoint(0, -120))
            vueltas(1)
        lista = next(c for c in sc.findChildren(QComboBox) if c.count() > 3)
        num = next(s for s in sc.findChildren(QSpinBox) if s.value() > s.minimum())
        antes, n, bar = lista.currentIndex(), num.value(), sc.verticalScrollBar()
        for w in (lista, num):
            sc.ensureWidgetVisible(w)
            y = bar.value()
            girar(w)
            self.assertGreater(bar.value(), y, "la página baja")
        self.assertEqual((lista.currentIndex(), num.value()), (antes, n))
        QTest.mouseClick(num.findChild(self.S.QLineEdit), Qt.LeftButton)     # quien pulsa en el número sí puede usar la rueda
        num.setFocus()
        girar(num)
        self.assertEqual(num.value(), n - 1)

    def test_voz_sin_voces_no_ensena_botones_ni_huecos(self):
        d = self._abrir("Voz")
        self.assertFalse(d.vpanel.list.isVisible())
        self.assertFalse(d.vpanel.b_use.isVisible() or d.vpanel.b_del_voice.isVisible())
        card = d.vpanel.r_model.parent()
        lineas = [s for _r, _i, s in card.rows if s is not None and s.isVisible()]
        vistas = [r for r, _i, _s in card.rows if r.isVisible()]
        self.assertEqual(len(lineas), len(vistas) - 1, "una línea entre cada dos filas que se ven")
        core.SET.update({"tts_voice": "system"})
        self.addCleanup(core.SET.update, {"tts_voice": "auto"})
        d._tts_show()
        vueltas(3)
        self.assertFalse(d.vpanel.r_mine.isVisible())
        self.assertEqual([r for r, i, _s in card.rows if r.isVisible() and self.S._hidden(i)], [])

    def test_los_topes_se_pueden_dejar_en_automatico(self):
        """Cuando el agente los calcula (0 de fábrica), el ajuste dice «automático»."""
        self.addCleanup(core.SET.update, {"max_steps": core.SET.snapshot()["max_steps"]})       # (el de fábrica depende de la copia)
        with mock.patch.dict(core.DEFAULTS, {"max_steps": 0, "max_tokens": 0}):
            core.SET.update({"max_steps": 0})
            d = self._abrir("Agente y permisos")
            box = next(s for s in d.pages.currentWidget().findChildren(self.S.QSpinBox) if s.accessibleName() == "Máximo de pasos por tarea")
            self.assertEqual(box.text(), "automático")

    def test_compartir_el_modelo(self):
        info = {"on": True, "urls": ["http://192.168.1.5:8080/v1"], "key": "clave-larga", "why": ""}
        d = self._abrir("Rendimiento")
        self.assertIsNone(d.share_box if not hasattr(core, "share_info") else None)
        self.addCleanup(core.SET.update, {"share_model": False})
        with mock.patch.object(core, "share_info", return_value=info, create=True):
            core.SET.update({"share_model": True})      # (con su cerrojo: a mano, otro hilo que estuviera guardando lo pisaba)
            d = self._abrir("Rendimiento")
            self.assertIn("192.168.1.5", d.share_lbl.text())
            self.assertNotIn("clave-larga", d.share_lbl.text())
            self.assertFalse(d.share_box.isHidden())
            self.assertIn("de uno en uno", d.share_lbl.text())
            info["lanes"] = 5
            d._share_show()
            self.assertIn("hasta a 5 personas a la vez", d.share_lbl.text())

    def test_volver_a_la_version_anterior_no_para_la_ventana(self):
        import threading
        from jayth import componentes as CP
        espera = threading.Event()
        c = {"id": "motor", "name": "llama.cpp", "kind": "engine", "version": "b2", "size": 0, "prev": [{"version": "b1", "path": tempfile.gettempdir()}]}
        with mock.patch.object(CP, "components", return_value=[c]), mock.patch.object(CP, "dir_size", return_value=5), \
                mock.patch.object(CP, "rollback", side_effect=lambda *_a: (espera.wait(10), "Vuelves a b1")[1]):
            d = self._abrir("Actualizaciones")
            p = d.comp_panel
            vueltas(hasta=lambda: p.rows)
            t = time.time()
            p._rollback(c, c["prev"][0])
            self.assertLess(time.time() - t, 7)
            self.assertIn("b1", p.state.text())
            espera.set()
            vueltas(hasta=lambda: not p.checking)
            vueltas(5)


class Comodidad(unittest.TestCase):
    """Buscar en la conversación, avisos, ventana rápida, salir y pantallas pequeñas."""

    def setUp(self):
        self.w = ventana()

    def test_buscar_en_la_conversacion(self):
        s = charla("Facturas", ("Resume las FACTURAS de marzo 😀 por favor", "La información está lista.\n\n```python\nfacturas = 3\n```\n\n"
                                "| Mes | Total |\n|---|---|\n| Marzo | 12 facturas |"), ("Gracias", "De nada."))
        p = self.w.chat
        p.open_session(s.id)
        montada(p)
        self.w.set_mode("chat", save=False)
        self.w.show()
        vueltas(5)
        from PySide6.QtTest import QTest
        p.input.setFocus()
        QTest.keyClick(self.w.windowHandle(), Qt.Key_F, Qt.ControlModifier)
        self.assertTrue(p.finder.isVisible())
        p.finder.edit.setText("facturas")
        p.finder.search()
        self.assertEqual(p.finder.count.text(), "1 de 3")
        marcas = [v for v in p._find_views() if v.extraSelections()]
        self.assertEqual(len(marcas), 3)                                  # tu mensaje, el código y la tabla
        self.assertEqual([m.cursor.selectedText().lower() for v in marcas for m in v.extraSelections()], ["facturas"] * 3)
        p.finder.go(-1)
        self.assertEqual(p.finder.count.text(), "3 de 3")
        p.finder.edit.setText("informacion")                              # sin tilde también
        p.finder.search()
        self.assertEqual(p.finder.count.text(), "1 de 1")
        p.finder.edit.setText("zzz")
        p.finder.search()
        self.assertEqual(p.finder.count.text(), "Sin resultados")
        p.finder.close_()
        self.assertFalse(any(v.extraSelections() for v in p._find_views()))

    def test_buscar_abre_la_parte_plegada_y_baja_hasta_ella(self):
        from PySide6.QtGui import QTextCursor
        largo = "\n".join("línea %d" % i for i in range(80)) + "\naguja"
        s = charla("Largo", (largo, "\n\n".join("párrafo %d" % i for i in range(60)) + "\n\naguja"), ("Otra", "fin"))
        p = self.w.chat
        p.open_session(s.id)
        montada(p)
        self.w.show()
        vueltas(5)
        self.w.find()
        p.finder.edit.setText("aguja")
        p.finder.search()
        vueltas(5)
        for n in (1, 2):
            self.assertEqual(p.finder.count.text(), "%d de 2" % n)
            v, a, _b = p.finder.found[p.finder.at]
            c = QTextCursor(v.document())
            c.setPosition(a)
            y = v.viewport().mapTo(p.scroll.viewport(), v.cursorRect(c).topLeft()).y()
            self.assertTrue(0 <= y <= p.scroll.viewport().height(), y)
            p.finder.go(1)
            vueltas(5)

    def test_buscar_en_el_archivo_abierto(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        ruta = os.path.join(d, "a.py")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("x = 1\ny = x\n")
        tabs = self.w.code.tabs
        tabs.open(ruta)
        self.addCleanup(tabs.close_all)
        t = tabs.currentWidget()
        t.find()
        t.finder.edit.setText("x")
        t.finder.search()
        self.assertEqual(t.finder.count.text(), "1 de 2")
        self.assertEqual(len(t.editor.extraSelections()), 3)              # la línea actual y las dos coincidencias
        t.finder.close_()
        self.assertEqual(len(t.editor.extraSelections()), 1)
        self.assertFalse(t.dirty)

    def test_ajustes_a_la_vista_y_con_atajo(self):
        from PySide6.QtGui import QShortcut
        from jayth import settings_ui as S
        self.assertFalse(self.w.b_settings.isHidden())
        self.assertIn("Ctrl+,", [k.key().toString() for k in self.w.findChildren(QShortcut)])
        self.assertIn("Ctrl+,", [k for k, _t in S.SHORTCUTS])

    def test_los_avisos_no_se_tapan(self):
        self.w.show()
        vueltas(3)
        for t in self.w.centralWidget().findChildren(D.Toast):
            t.close_()
        a = self.w.toast("Uno", ms=60000)
        b = self.w.toast("Dos, con un texto bastante más largo para que ocupe varias líneas en el aviso y se vea si se pisan entre sí", ms=60000)
        c = self.w.toast("Tres", ms=60000)
        self.addCleanup(lambda: [t.close_() for t in D.Toast.alive(self.w.centralWidget())])
        g = [t.geometry() for t in (a, b, c)]
        self.assertFalse(g[0].intersects(g[1]) or g[1].intersects(g[2]) or g[0].intersects(g[2]))
        self.assertGreater(g[2].y(), g[1].y())
        self.w.toast("Uno", ms=60000)                                      # repetido: no se amontona
        self.assertEqual([t.text for t in D.Toast.alive(self.w.centralWidget())].count("Uno"), 1)
        y = b.y()
        c.close_()
        self.assertGreater(b.y(), y, "al irse uno, los demás bajan")

    def test_ventana_rapida_no_pierde_lo_escrito(self):
        from jayth.quick import QuickWindow
        q = QuickWindow()
        self.addCleanup(q.deleteLater)
        q.edit.setText("a medias")
        q.hide()
        q.popup()
        self.assertEqual(q.edit.text(), "a medias")
        q._send()
        q.popup()
        self.assertEqual(q.edit.text(), "")
        q.hide()

    def test_un_atajo_que_no_vale_deja_el_de_antes(self):
        hk = mock.Mock(combo="Ctrl+Alt+J", error="ese no")
        hk.active.return_value = True
        hk.start.side_effect = lambda c: c == "Ctrl+Alt+J"
        core.SET.update({"quick_hotkey": "Ctrl+Alt+K"})
        self.addCleanup(core.SET.update, {"quick_hotkey": "Ctrl+Alt+J"})
        with mock.patch.object(self.w, "hotkey", hk), mock.patch.object(self.w, "toast") as aviso:
            self.w._apply_hotkey(tell=True)
        self.assertEqual(core.SET.snapshot()["quick_hotkey"], "Ctrl+Alt+J")
        self.assertIn("Se queda Ctrl+Alt+J", aviso.call_args[0][0])

    def test_salir_desde_la_bandeja_sin_haber_abierto_la_ventana(self):
        with mock.patch.object(self.w, "close"), mock.patch.object(self.w, "closeEvent") as cierre:
            self.w.quit_app()                                              # Qt no avisa del cierre de una ventana nunca enseñada
        self.addCleanup(setattr, self.w, "_quitting", False)
        cierre.assert_called_once()

    def test_cabe_en_un_portatil_pequeno(self):
        """1366×768 con la escala al 125 %: el cuadro de mensaje se ve entero."""
        from PySide6.QtCore import QRect, QPoint
        pantalla = mock.Mock()
        pantalla.availableGeometry.return_value = QRect(0, 0, 1092, 566)
        self.addCleanup(self.w._fit_screen)
        with mock.patch.object(self.w, "screen", return_value=pantalla):
            self.w._fit_screen()
        self.w.set_mode("chat", save=False)
        self.w.chat.open_session(None)
        self.w.show()
        self.w.resize(1092, 566)
        vueltas(5)
        self.assertLessEqual(self.w.height(), 566)
        for b in (self.w.chat.input, self.w.chat.send_btn if hasattr(self.w.chat, "send_btn") else self.w.chat.input):
            fin = b.mapTo(self.w, QPoint(b.width(), b.height()))
            self.assertLessEqual(fin.y(), 566)
            self.assertLessEqual(fin.x(), 1092)


class Respuestas(unittest.TestCase):
    """Cómo se ve lo que escribe el modelo."""

    def _texto(self, md):
        from jayth.chatview import MessageView
        v = MessageView()
        self.addCleanup(v.deleteLater)
        v.setText(md)
        return v.parts[0][2]

    def test_cada_linea_en_su_linea(self):
        casos = {"¿Qué prefieres?\nA) Un informe\nB) Una presentación": ["¿Qué prefieres?", "A) Un informe", "B) Una presentación"],
                 "Verde que te quiero verde.\nVerde viento. Verdes ramas.": ["Verde que te quiero verde.", "Verde viento. Verdes ramas."],
                 "**A)** uno\n**¿B?** dos": ["A) uno", "¿B? dos"],
                 "uno  \ndos\\\ntres": ["uno", "dos", "tres"],
                 "> cita\n> sigue": ["cita", "sigue"]}
        for md, lineas in casos.items():
            v = self._texto(md)
            self.assertEqual(v.toPlainText().split("\n"), lineas, md)
            self.assertEqual(v.document().blockCount(), 1, "es un solo párrafo, sin aire entre líneas")
            self.assertEqual(v.plain(), md, "al copiar la respuesta sale el Markdown tal cual")

    def test_un_salto_no_crea_otro_punto_de_la_lista(self):
        v = self._texto("1. **Pan**\n   con harina\n2. Leche  \n   entera\n- a\n- b")
        b, puntos = v.document().begin(), []
        while b.isValid():
            puntos.append(b.text().replace("\u2028", "/"))
            b = b.next()
        self.assertEqual(puntos, ["Pan/con harina", "Leche/entera", "a", "b"])

    def test_no_toca_titulos_tablas_ni_texto_cortado_a_lo_ancho(self):
        self.assertEqual(self._texto("# Título\ntexto").document().blockCount(), 2)
        t = self._texto("Mira:\n| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |")
        from PySide6.QtGui import QTextCursor
        c = QTextCursor(t.document())
        c.movePosition(QTextCursor.End)
        c.movePosition(QTextCursor.PreviousBlock)
        self.assertEqual((c.currentTable().rows(), c.currentTable().columns()), (3, 2))
        larga = "Esta frase la cortó el modelo a lo ancho, a los ochenta caracteres más o menos, y\nsigue aquí."
        self.assertNotIn("\n", self._texto(larga).toPlainText())

    def test_las_citas_se_distinguen(self):
        from PySide6.QtGui import QColor, QImage
        v = self._texto("normal\n\n> una cita\n\nnormal")
        self.assertEqual(len(v._quotes), 1)
        b = v.document().findBlockByNumber(v._quotes[0][0])
        self.assertEqual(b.begin().fragment().charFormat().foreground().color().name(), QColor(theme.C["mut"]).name())
        v.resize(300, v.height())
        im = QImage(300, v.height(), QImage.Format_ARGB32)
        im.fill(QColor(theme.C["bg"]))
        v.viewport().render(im)
        r = v.document().documentLayout().blockBoundingRect(b)
        self.assertEqual(im.pixelColor(1, int(r.center().y())).name(), QColor(theme.C["acc"]).name())

    def test_una_ruta_de_red_no_para_la_ventana(self):
        import threading
        from jayth import rutas
        sigue, existe = threading.Event(), os.path.exists

        def lento(p):
            if str(p).startswith("\\\\"):
                sigue.wait(10)
                return True
            return existe(p)
        with mock.patch.object(os.path, "exists", lento), mock.patch.object(os.path, "isdir", lambda p: False if str(p).startswith("\\\\") else existe(p)):
            t = time.time()
            v = self._texto("Está en `\\\\servidor\\facturas\\enero.pdf` y nada más.")
            self.assertLess(time.time() - t, 7)
            sigue.set()
            vueltas(hasta=lambda: "\ufffc\u2009" in v.toPlainText().split("nada")[0].split("servidor")[0])
        self.assertIn("\ufffc", v.toPlainText().split("servidor")[0], "al saber que existe, sale con su icono")


def libro(ruta, *hojas):
    """Un .xlsx mínimo: cada hoja, (nombre, filas); en las filas, textos, números, None o ("fecha", días)."""
    import zipfile
    from xml.sax.saxutils import escape
    from jayth.docview import col_name
    X = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    RN = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

    def celda(r, c, v):
        ref = "%s%d" % (col_name(c), r)
        if v is None:
            return ""
        if isinstance(v, tuple):
            return '<c r="%s" s="1"><v>%s</v></c>' % (ref, v[1])
        if isinstance(v, str):
            return '<c r="%s" t="inlineStr"><is><t>%s</t></is></c>' % (ref, escape(v))
        return '<c r="%s"><v>%s</v></c>' % (ref, v)
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", '<workbook %s xmlns:r="%s"><sheets>%s</sheets></workbook>' % (X, RN, "".join(
            '<sheet name="%s" sheetId="%d" r:id="r%d"/>' % (escape(n), i, i) for i, (n, _f) in enumerate(hojas, 1))))
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s</Relationships>' %
                   "".join('<Relationship Id="r%d" Type="x" Target="worksheets/sheet%d.xml"/>' % (i, i) for i in range(1, len(hojas) + 1)))
        z.writestr("xl/styles.xml", '<styleSheet %s><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>' % X)
        for i, (_n, filas) in enumerate(hojas, 1):
            z.writestr("xl/worksheets/sheet%d.xml" % i, "<worksheet %s><sheetData>%s</sheetData></worksheet>" % (X, "".join(
                '<row r="%d">%s</row>' % (r, "".join(celda(r, c, v) for c, v in enumerate(f))) for r, f in enumerate(filas, 1) if f)))


class Apertura(unittest.TestCase):
    def test_no_se_ensena_mientras_sigue_apretada(self):
        from PySide6.QtCore import QSize
        w = ventana()
        s = charla("Corta")
        w.chat.open_session(s.id)
        montada(w.chat)
        p, caja = w.chat, mock.Mock()
        caja.height.return_value = 100
        caja.minimumSizeHint.return_value = QSize(50, 400)
        hi = p.scroll.verticalScrollBar().maximum()
        with mock.patch.object(p.scroll, "widget", return_value=caja), mock.patch.object(p, "_unveil") as ensena:
            p._settle(p._load, 1, hi)
            self.assertFalse(ensena.called)
            caja.height.return_value = 400
            p._settle(p._load, 1, hi)
            self.assertTrue(ensena.called)
            ensena.reset_mock()
            caja.height.return_value = 100
            p._settle(p._load, 14, hi)                        # pero sin quedarse esperando para siempre
            self.assertTrue(ensena.called)


class Temporizadores(unittest.TestCase):
    def test_un_plegable_borrado_no_se_recoloca(self):
        """Al cerrar una conversación con mensajes largos quedaba una recolocación pendiente de algo ya borrado."""
        import contextlib, io
        from PySide6.QtWidgets import QLabel
        from jayth import widgets as W
        salida = io.StringIO()
        with contextlib.redirect_stderr(salida):
            p = W.Collapsible(QLabel("uno"))
            p.child.setText("dos\n" * 40)
            APP.sendEvent(p.child, QEvent(QEvent.Type.LayoutRequest))
            import shiboken6
            shiboken6.delete(p)
            vueltas(10)
        self.assertEqual(salida.getvalue(), "")


class Paginas(unittest.TestCase):
    def test_una_pagina_corta_no_ensena_barra_por_culpa_de_las_largas(self):
        from PySide6.QtWidgets import QLabel, QStackedWidget
        from jayth.widgets import TightStack, scrollable

        def barra(clase):
            pila = clase()
            for texto in ("corta", "larga " * 900):
                p = QWidget()
                v = QVBoxLayout(p)
                l = QLabel(texto)
                l.setWordWrap(True)
                v.addWidget(l)
                pila.addWidget(p)
            a = scrollable(pila)
            self.addCleanup(a.deleteLater)
            a.resize(300, 200)
            a.show()
            vueltas(5)
            corta = a.verticalScrollBar().maximum()
            pila.setCurrentIndex(1)
            vueltas(5)
            return corta, a.verticalScrollBar().maximum() > 0
        self.assertGreater(barra(QStackedWidget)[0], 0)
        self.assertEqual(barra(TightStack), (0, True))


class HojasDeCalculo(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)

    def _abrir(self, ruta):
        from jayth.codeview import FileTab
        w = FileTab(ruta)
        self.addCleanup(w.deleteLater)
        w.resize(800, 500)
        w.show()
        vueltas(hasta=lambda: w.preview.sheets, tope=30)
        vueltas(3)
        return w

    def test_mil_quinientas_filas_se_abren_en_un_momento(self):
        ruta = os.path.join(self.d, "ventas.xlsx")
        libro(ruta, ("Ventas", [["Fecha", "Cliente", "Total"]] + [[("fecha", 46023 + i % 300), "Cliente %d" % i, i * 1.5] for i in range(1500)]),
              ("Notas & más", [[], [], [None, None, "aquí"]]), ("Vacía", []))
        t = time.time()
        w = self._abrir(ruta)
        self.assertLess(time.time() - t, 20, "antes, unos 30 s con la ventana parada")
        m = w.preview.grid.model()
        self.assertEqual((m.rowCount(), m.columnCount()), (1501, 3))
        self.assertEqual([m.text(1, c) for c in range(3)], ["01/01/2026", "Cliente 0", "0"])
        self.assertTrue(int(m.data(m.index(1500, 2), Qt.TextAlignmentRole)) & int(Qt.AlignRight))
        self.assertEqual([m.headerData(c, Qt.Horizontal) for c in range(3)], ["A", "B", "C"])
        w.preview.tabs.setCurrentIndex(1)                       # las filas vacías de arriba se cuentan: «aquí» está en C3
        m = w.preview.grid.model()
        self.assertEqual((m.rowCount(), m.text(2, 2)), (3, "aquí"))
        w.preview.tabs.setCurrentIndex(2)
        self.assertIn("vacía", w.preview.info.text())

    def test_un_libro_grande_no_para_la_ventana(self):
        ruta = os.path.join(self.d, "grande.xlsx")
        libro(ruta, ("H", [["Fila %d" % i, i, i * 2.5] for i in range(3000)]))
        from jayth import docview as DV
        with mock.patch.object(DV.SheetView, "QUICK", 0):
            w = self._abrir(ruta)
        self.assertEqual(w.preview.grid.model().rowCount(), 3000)

    def test_un_archivo_danado_lo_dice(self):
        ruta = os.path.join(self.d, "roto.xlsx")
        with open(ruta, "wb") as f:
            f.write(b"esto no es un libro")
        from jayth.codeview import FileTab
        w = FileTab(ruta)
        self.addCleanup(w.deleteLater)
        self.assertIn("No pude", w.preview.info.text())

    def test_csv_entero_y_copiar_la_seleccion(self):
        ruta = os.path.join(self.d, "a.csv")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("nombre;total\n" + "".join("n%d;%d\n" % (i, i) for i in range(6000)))
        core.SET.update({"preview_modes": {".csv": "preview"}})
        from jayth.codeview import FileTab
        w = FileTab(ruta)
        self.addCleanup(w.deleteLater)
        g = w.preview
        self.assertEqual((g.model().rowCount(), g.model().headerData(1, Qt.Horizontal)), (6000, "total"))
        g.selectRow(2)
        from PySide6.QtGui import QKeyEvent
        with mock.patch("jayth.docview.QGuiApplication") as app:
            g.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_C, Qt.ControlModifier))
            app.clipboard().setText.assert_called_once_with("n2\t2")


class Teclado(unittest.TestCase):
    """Sin ratón y con lector de pantalla: se ve dónde está el teclado, todo tiene nombre y Entrar hace lo que un clic."""

    def test_se_ve_en_que_boton_esta_el_teclado(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QFocusEvent
        w = QWidget()
        self.addCleanup(w.deleteLater)
        v = QVBoxLayout(w)
        a, b = D.tbtn("acc_ajustes", "Ajustes"), D.tbtn("acc_buscar", "Buscar")
        v.addWidget(a)
        v.addWidget(b)
        w.show()
        APP.sendEvent(a, QFocusEvent(QEvent.FocusIn, Qt.TabFocusReason))
        self.assertIs(theme._ring[0].widget(), a)
        self.assertTrue(theme._ring[0].isVisible())
        APP.sendEvent(a, QFocusEvent(QEvent.FocusOut, Qt.TabFocusReason))
        self.assertIsNone(theme._ring[0].widget())
        APP.sendEvent(b, QFocusEvent(QEvent.FocusIn, Qt.MouseFocusReason))
        self.assertIsNone(theme._ring[0].widget(), "tras un clic no hace falta marco")

    def test_todo_lo_que_se_puede_pulsar_tiene_nombre(self):
        from PySide6.QtGui import QAccessible
        from PySide6.QtWidgets import QAbstractButton, QAbstractItemView, QAbstractSpinBox, QComboBox, QLineEdit, QPlainTextEdit
        from jayth.assistants import AssistantsDialog
        from jayth.tasks_ui import TasksDialog
        w = ventana()
        s = charla("Nombres", ("pregunta", "respuesta\n\n```python\nx = 1\n```"))
        w.chat.open_session(s.id)
        montada(w.chat)
        w.set_sidebar(True)
        w.show()
        self.addCleanup(w.hide)
        vueltas(3)
        ds = [TasksDialog(w), AssistantsDialog(w, 0)]
        for d in ds:
            self.addCleanup(d.deleteLater)
            d.show()
        vueltas(3)
        faltan = []
        for raiz in [w] + ds:
            for x in raiz.findChildren(QWidget):
                if isinstance(x, (QAbstractButton, QAbstractItemView, QComboBox, QAbstractSpinBox, QLineEdit, QPlainTextEdit)) \
                        and x.isVisibleTo(raiz) and x.objectName() != "qt_spinbox_lineedit":
                    i = QAccessible.queryAccessibleInterface(x)
                    if not (i and i.text(QAccessible.Name).strip()):
                        faltan.append((type(raiz).__name__, type(x).__name__, x.objectName(), x.toolTip()))
        self.assertEqual(faltan, [])
        w.chat.send_btn.setToolTip("Detener")                                # el nombre sigue a lo que hace el botón
        self.assertEqual(w.chat.send_btn.accessibleName(), "Detener")

    def test_entrar_abre_la_conversacion_elegida(self):
        from PySide6.QtTest import QTest
        w = ventana()
        s = charla("Elegida con el teclado", ("a", "b"))
        w.set_sidebar(True)
        w.show()
        self.addCleanup(w.hide)
        w._sig_chat = None
        w.refresh_lists()
        it = next(w.list.item(i) for i in range(w.list.count()) if w.list.item(i).data(Qt.UserRole) == s.id)
        w.list.setCurrentItem(it)
        w.activateWindow()
        w.list.setFocus()
        vueltas(3)
        QTest.keyClick(w.list, Qt.Key_Return)
        self.assertEqual(w.chat.sid, s.id)


class Agente014(unittest.TestCase):
    """Lo nuevo del agente en la ventana. Lo que aún no exista en esta copia no enseña nada."""

    def setUp(self):
        self.w = ventana()

    def test_nivel_maximo_solo_si_el_modelo_lo_ofrece(self):
        from PySide6.QtWidgets import QMenu
        cfg = core.SET.snapshot()
        with mock.patch.object(core, "effort_levels", lambda c=None: ["low", "medium", "high"], create=True):
            self.assertEqual([k for k, _l, _d in D.efforts(cfg)], ["low", "medium", "high"])
        with mock.patch.object(core, "effort_levels", lambda c=None: ["low", "medium", "high", "max"], create=True), \
                mock.patch.object(core, "effort_of", lambda c: "max"):
            self.assertEqual(D.effort_now(cfg)[:2], ("max", "Máximo"))
            m = QMenu()
            self.w._fill_model_menu(m)
            niveles = next(a.menu() for a in m.actions() if a.menu() and a.text().startswith("Esfuerzo"))
            self.assertIn("Máximo", " ".join(a.text() for a in niveles.actions()))
            self.w.chat.sync()
            self.assertIn("máximo", self.w.chat._chip_label)
        with mock.patch.object(core, "effort_of", lambda c: "max"):          # se eligió con otro modelo que sí lo tenía
            self.assertIn(D.effort_now(cfg)[0], ("high", "max"))

    def test_responde_ya_solo_mientras_piensa(self):
        s = charla("Piensa")
        p = self.w.chat
        p.open_session(s.id)
        montada(p)
        run = mock.Mock()
        run.can_answer_now.return_value = True
        with mock.patch.object(type(p), "NOW_AFTER", 0):
            p._sync_now(run)
            self.assertFalse(p.now_btn.isHidden())
            s.run = run
            self.addCleanup(setattr, s, "run", None)
            p.answer_now()
            run.answer_now.assert_called_once()
            self.assertTrue(p.now_btn.isHidden())
            run.can_answer_now.return_value = False
            p._sync_now(run)
            self.assertTrue(p.now_btn.isHidden())
        p._sync_now(object())                                                # una copia del agente que aún no lo tiene
        self.assertTrue(p.now_btn.isHidden())

    def test_lo_que_no_se_pudo_leer_o_guardar_se_dice_una_vez(self):
        with mock.patch.object(core, "LOAD_PROBLEMS", ["«Facturas» no se pudo abrir"], create=True), \
                mock.patch.object(core, "save_problem", return_value="El disco está lleno", create=True) as guarda, \
                mock.patch.object(self.w, "toast") as aviso:
            self.w._check_core()
            self.w._check_core()
            self.assertEqual([c[0][0] for c in aviso.call_args_list], ["«Facturas» no se pudo abrir", "El disco está lleno"])
            guarda.return_value = ""
            self.w._check_core()
            self.assertIn("guardado", aviso.call_args[0][0])


@unittest.skipUnless(shutil.which("git"), "sin Git")
class CambiosDeGit(unittest.TestCase):
    def setUp(self):
        import subprocess
        self.d = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        # sin la configuración de Git de este equipo: la prueba no depende de ella
        vacio = os.path.join(self.d, "vacio")
        open(vacio, "w").close()
        x = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": vacio, "GIT_CONFIG_NOSYSTEM": "1"})
        x.start()
        self.addCleanup(x.stop)
        self.p = os.path.join(self.d, "proyecto")
        os.makedirs(os.path.join(self.p, "sub"))
        self.git = lambda *a: subprocess.run(["git", "-C", self.p, *a], check=True, capture_output=True, text=True, encoding="utf-8").stdout
        self.git("init", "-q")
        self._pon("año.txt", "uno\ndos\n")
        self._pon("borrar.txt", "x\n")
        self._pon("aparte.txt", "a\n")
        self.git("add", "-A")
        self.git("-c", "user.name=a", "-c", "user.email=a@b", "commit", "-q", "-m", "primera")
        self._pon("año.txt", "uno\nDOS\ntres\n")
        self._pon("sub/nuevo [1].py", "print(1)\n")
        self._pon("aparte.txt", "b\n")
        os.remove(os.path.join(self.p, "borrar.txt"))

    def _pon(self, n, t):
        with open(os.path.join(self.p, n), "w", encoding="utf-8", newline="\n") as f:
            f.write(t)

    def test_que_cambio_y_guardar_una_version(self):
        from jayth import cambios as G
        st = G.status(self.p)
        por = {f["path"]: f for f in st["files"]}
        self.assertEqual({k: f["kind"] for k, f in por.items()}, {"año.txt": "M", "sub/nuevo [1].py": "A", "aparte.txt": "M", "borrar.txt": "D"})
        self.assertEqual((por["año.txt"]["add"], por["año.txt"]["rem"]), (2, 1))
        dif = G.diff(st["root"], por["año.txt"])
        self.assertIn("-dos", dif)
        self.assertIn("+DOS", dif)
        self.assertEqual(G.diff(st["root"], por["sub/nuevo [1].py"]), "+print(1)")
        elegidos = [f for f in st["files"] if f["path"] != "aparte.txt"]
        with self.assertRaises(G.NoIdentity):
            G.commit(st["root"], elegidos, "segunda")
        G.commit(st["root"], elegidos, "segunda: con «comillas»", "Ana", "ana@example.com")
        self.assertEqual(self.git("log", "-1", "--format=%s|%an").strip(), "segunda: con «comillas»|Ana")
        self.assertEqual([f["path"] for f in G.status(self.p)["files"]], ["aparte.txt"], "lo no elegido sigue pendiente")

    def test_sin_repositorio_no_ensena_nada(self):
        from jayth import cambios as G
        self.assertIsNone(G.status(self.d))
        with mock.patch.object(G.shutil, "which", return_value=None):
            self.assertIsNone(G.status(self.p))

    def test_un_repositorio_recien_creado(self):
        import subprocess
        from jayth import cambios as G
        d = os.path.join(self.d, "otro")
        os.makedirs(d)
        subprocess.run(["git", "-C", d, "init", "-q"], check=True)
        with open(os.path.join(d, "a.txt"), "w") as f:
            f.write("hola")
        st = G.status(d)
        self.assertEqual([f["path"] for f in st["files"]], ["a.txt"])
        G.commit(st["root"], st["files"], "primera", "Ana", "ana@example.com")
        self.assertEqual(G.status(d)["files"], [])

    def test_el_explorador_avisa_y_el_dialogo_guarda(self):
        from jayth import cambios as G
        from jayth.explorer import ExplorerPanel
        e = ExplorerPanel(D.tbtn)
        self.addCleanup(e.deleteLater)
        e.set_project("Proyecto", self.p)
        vueltas(hasta=lambda: e.git, tope=20)
        self.assertFalse(e.b_git.isHidden())
        self.assertIn("4 cambios", e.b_git.text())
        d = G.ChangesDialog(None, self.p, e.git)
        self.addCleanup(d.deleteLater)
        d.show()
        self.assertFalse(d.b_save.isEnabled(), "falta decir qué cambió")
        d.msg.setText("cambios de hoy")
        d._save()
        vueltas(hasta=lambda: not d._busy, tope=20)
        self.assertFalse(d.who.isHidden(), "Git no sabe quién eres: lo pregunta")
        d.name.setText("Ana")
        d.mail.setText("ana@example.com")
        d._save()
        vueltas(hasta=lambda: not d._busy, tope=20)
        self.assertEqual(d.head.text(), "Todo está guardado")
        self.assertIn("cambios de hoy", self.git("log", "-1", "--format=%s"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
