# Vídeo y voz clonada: montar un MP4 con la parte multimedia de Qt (sin pantalla ni sonido), validar la herramienta del
# agente y lo que se pide al motor de voz con una voz propia.
import os, sys, json, tempfile, threading, unittest, wave, array
os.environ.setdefault("JAYTH_HOME", tempfile.mkdtemp(prefix="jayth_video_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor
APP = QApplication.instance() or QApplication([])
from jayth import video as VID, tools as T, voces as VS, voice as V


def tono(path, secs=1.0, rate=24000):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(array.array("h", (int(8000 * ((i // 40) % 2 * 2 - 1)) for i in range(int(secs * rate)))).tobytes())
    return path


class Montaje(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ok, cls.why = VID.can_encode()
        if not cls.ok:                                      # aviso visible en GitHub (sin iniciar sesión)
            print("::warning title=Vídeo no disponible en este sistema::%s" % cls.why.replace("\n", " "), flush=True)

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="jayth_video_t_")

    def _need(self):
        if not self.ok:
            self.skipTest("este sistema no codifica vídeo: " + self.why)

    def test_mp4_con_imagen_voz_y_musica(self):
        self._need()
        img = os.path.join(self.d, "foto.png")
        q = QImage(400, 900, QImage.Format_RGB32)          # vertical en un vídeo horizontal: se ve entera
        q.fill(QColor("#336699"))
        q.save(img)
        out = os.path.join(self.d, "v.mp4")
        secs = VID.assemble([{"color": "#8a4b2a", "title": "Hola", "seconds": 1},
                             {"image": img, "caption": "Abajo", "audio": tono(os.path.join(self.d, "a.wav"), 1.0)}],
                            out, music=tono(os.path.join(self.d, "m.wav"), 3.0), aspect="16:9")
        self.assertGreater(secs, 2.5)
        self.assertGreater(os.path.getsize(out), 5000)
        self.assertFalse(os.path.exists(out + ".parcial.mp4"))

    def test_errores_claros(self):
        with self.assertRaises(RuntimeError):
            VID.assemble([], os.path.join(self.d, "x.mp4"))
        with self.assertRaises(RuntimeError):
            VID.assemble([{"image": os.path.join(self.d, "no.png")}], os.path.join(self.d, "x.mp4"))

    def test_herramienta_valida(self):
        ctx = T.Ctx(self.d, threading.Event(), self.d)
        for a in ({}, {"scenes": []}, {"scenes": [{"title": "x"}], "aspect": "4:3"},
                  {"scenes": [{"image": "no_existe.png"}]}, {"scenes": [{"title": "x"}], "music": "no.mp3"}):
            with self.assertRaises(T.ToolError):
                T.TOOLS["create_video"]["fn"](a, ctx)
        self._need()
        r = T.TOOLS["create_video"]["fn"]({"scenes": [{"title": "Uno", "seconds": 1}, {"title": "Dos", "seconds": 1}],
                                           "aspect": "1:1"}, ctx)
        self.assertIn("1080×1080", r)
        self.assertTrue(os.path.isfile(os.path.join(self.d, "videos", "Uno.mp4")))


class VozPropia(unittest.TestCase):
    def test_volumen_fijado_al_clonar(self):
        sent = []

        class R:
            def __init__(self, data):
                self.data = data

            def read(self, *a):
                return b"RIFF" + b"\0" * 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        orig, orig_start = VS.urllib.request.urlopen, VS.LLAMA.start
        VS.urllib.request.urlopen = lambda req, timeout=0: sent.append(json.loads(req.data)) or R(req.data)
        try:
            ref = tono(os.path.join(tempfile.mkdtemp(), "r.wav"), 1.0)
            out = os.path.join(tempfile.mkdtemp(), "o.wav")
            VS.LLAMA.start = lambda mid, cfg=None, timeout=240: 1
            VS.LLAMA.synth("Hola", "es", out, ref=ref, mid="zonos3")
            VS.LLAMA.synth("Hola", "es", out, voice="Ximena_es_F_1", mid="zonos3")
        finally:
            VS.urllib.request.urlopen, VS.LLAMA.start = orig, orig_start
        self.assertEqual(sent[0].get("loudness"), VS.CLONE_LOUDNESS)
        self.assertIn("speaker_ref_b64", sent[0])
        self.assertNotIn("loudness", sent[1])               # las voces del modelo, como siempre

    def test_voz_clonada_al_volumen_de_las_demas(self):
        p = os.path.join(tempfile.mkdtemp(), "baja.wav")
        with wave.open(p, "wb") as w:                       # una voz muy baja (como salía la clonada)
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(array.array("h", (int(900 * ((i // 30) % 2 * 2 - 1)) for i in range(48000))).tobytes())
        self.assertTrue(VS.level_wav(p))
        with wave.open(p) as w:
            a = array.array("h", w.readframes(w.getnframes()))
        self.assertGreater(max(a), 4000)
        self.assertLessEqual(max(a), 30000)
        self.assertFalse(VS.level_wav(p))                   # ya nivelada: no se vuelve a tocar

    def _habla(self, amp, secs=14, ruido=40, rate=24000):
        """Algo parecido a hablar: ráfagas de 0,4 s con pausas de 0,25 s y un ruido de fondo bajo."""
        import random
        random.seed(3)
        a = array.array("h")
        for i in range(int(secs * rate)):
            on = (i % int(0.65 * rate)) < int(0.4 * rate)
            v = (amp if (i // 20) % 2 else -amp) if on else 0
            a.append(int(max(-32767, min(32767, v + random.gauss(0, ruido)))))
        p = os.path.join(tempfile.mkdtemp(), "voz.wav")
        with wave.open(p, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(a.tobytes())
        return p

    def test_revisar_grabacion(self):
        q = VS.analyze_voice(self._habla(5000))
        self.assertTrue(q["good"], q)
        self.assertGreater(q["voiced"], 7)
        q = VS.analyze_voice(self._habla(32767))
        self.assertFalse(q["good"])
        self.assertTrue(any("satur" in n.lower() for n in q["notes"]), q)
        q = VS.analyze_voice(self._habla(5000, secs=5))
        self.assertTrue(any("poca voz" in n.lower() for n in q["notes"]), q)

    def test_copia_limpia_para_clonar(self):
        src = self._habla(1200)                             # baja y con pausas
        ref = VS.prepare_ref(src, os.path.join(tempfile.mkdtemp(), "ref.wav"))
        self.assertLess(VS.audio_seconds(ref), VS.audio_seconds(src))      # pausas recortadas
        with wave.open(ref) as w:
            a = array.array("h", w.readframes(w.getnframes()))
        self.assertGreater(max(a), 3000)                    # a un volumen normal
        self.assertLessEqual(max(a), 29500)

    def test_segundos_de_voz_segun_el_equipo(self):
        cpu, gpu = {"backend": "cpu"}, {"backend": "cuda"}
        self.assertEqual(VS.clone_seconds(cpu), 8)                     # sin medir: prudente sin gráfica…
        self.assertEqual(VS.clone_seconds(gpu), 20)                    # …y generoso con ella
        lento = dict(cpu, clone_cost={"zonos3|cpu": 0.9})
        rapido = dict(gpu, clone_cost={"zonos3|cuda": 0.03})
        self.assertEqual(VS.clone_seconds(lento), 7)
        self.assertEqual(VS.clone_seconds(rapido), VS.CLONE_MAX)       # con gráfica, toda la grabación útil
        self.assertEqual(VS.clone_seconds(dict(cpu, clone_cost={"zonos3|cpu": 3.0})), VS.CLONE_MIN)
        self.assertGreater(VS.clone_overhead(lento), 3)                # trozos grandes solo si analizar cuesta
        self.assertLess(VS.clone_overhead(rapido), 3)
        v = {"path": self._habla(5000, secs=20)}
        ref = VS.clone_ref(v, 8)
        self.assertTrue(ref.endswith("voz_clon_08.wav"))
        self.assertLessEqual(VS.audio_seconds(ref), 8.1)

    def test_trozos_grandes_con_voz_clonada(self):
        units = [("Frase número %d con algo de texto para leer." % i, False) for i in range(60)]
        c = V.Chunker(units, 220, 700, fixed=True)
        first, _ = c.next()
        c.measured(40.0, 14.0)                              # mucho más lento que el audio: aun así, trozos grandes
        second, _ = c.next()
        self.assertLessEqual(len(first), 220)
        self.assertGreater(len(second), 600)


if __name__ == "__main__":
    unittest.main()
