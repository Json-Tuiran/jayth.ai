# Vídeo y voz clonada: montar un MP4 con la parte multimedia de Qt (sin pantalla ni sonido), validar la herramienta del
# agente y lo que se pide al motor de voz con una voz propia.
import os, sys, json, tempfile, threading, unittest, wave, array
from unittest import mock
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

    def _habla(self, amp, secs=14, ruido=40, rate=24000, pausa=0.25):
        """Algo parecido a hablar: ráfagas de 0,4 s con pausas (de 0,25 s) y un ruido de fondo bajo."""
        import random
        random.seed(3)
        a = array.array("h")
        for i in range(int(secs * rate)):
            on = (i % int((0.4 + pausa) * rate)) < int(0.4 * rate)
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
        src = self._habla(1200, pausa=0.8)                  # baja y con pausas largas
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
        self.assertTrue(ref.endswith("voz_ref_08.wav"))
        self.assertLessEqual(VS.audio_seconds(ref), 8.1)

    def test_la_copia_para_clonar_es_el_trozo_con_mas_entonacion(self):
        """Antes se quedaba con los primeros segundos: si empezabas leyendo plano, la voz clonada leía plano."""
        import math
        rate, pcm, fase = 16000, array.array("h"), 0.0
        for i in range(30 * rate):
            t = i / rate
            tono = 130.0 if t < 16 else 130.0 * 2 ** (0.5 * math.sin(2 * math.pi * t / 1.7))     # plana y, después, viva
            fase += 2 * math.pi * tono / rate
            habla = (t % 3.0) < 2.5                                                              # una pausa cada 3 s
            pcm.append(int((5000 * math.sin(fase) + 2500 * math.sin(2 * fase)) if habla else 12 * math.sin(i)))
        src = os.path.join(tempfile.mkdtemp(), "voz.wav")
        with wave.open(src, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm.tobytes())
        ref = VS.prepare_ref(src, src + ".ref.wav", 8)
        self.assertAlmostEqual(VS.audio_seconds(ref), 8.0, delta=0.1)
        a, r = VS._read_mono(ref)
        f0 = sorted(x for x in VS._pitch(a, r) if x)
        self.assertGreater(f0[int(len(f0) * 0.92)] / f0[int(len(f0) * 0.08)], 1.5)

    def test_los_archivos_llevan_la_grabacion_entera(self):
        """Leer al momento manda pocos segundos (tarda menos); un audio o un vídeo, todos los que admite el modelo."""
        pedidos = []
        with mock.patch.object(VS, "user_voice", lambda i: {"name": "Yo", "path": "x.wav"}), \
                mock.patch.object(VS, "clone_ref", lambda v, s=8: pedidos.append(s) or "ref.wav"):
            cfg = {"backend": "cpu", "tts_llama_model": "zonos3", "tts_voices": {"es": "mia:yo"}}
            V.voice_for(cfg, "es", "f")
            V.voice_for(cfg, "es", "f", best=True)
        self.assertEqual(pedidos, [8, VS.CLONE_MAX])

    def _tono(self, path, hz, secs=1.6, rate=24000):
        import math
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(array.array("h", [int(6000 * math.sin(2 * math.pi * hz * i / rate) + 2500 * math.sin(4 * math.pi * hz * i / rate))
                                            for i in range(int(secs * rate))]).tobytes())
        return path

    def test_una_frase_que_se_va_de_tono_se_repite(self):
        """Con una voz propia, la toma demasiado aguda se repite y se queda la más parecida; si la primera va bien, o la
        voz es del modelo, no se gasta ni una toma de más."""
        d = tempfile.mkdtemp()
        ref, out = self._tono(os.path.join(d, "ref.wav"), 140), os.path.join(d, "f.wav")
        tonos, semillas = [], []

        def toma(p, part, o, speed, cfg, cut=None, seed=None):
            semillas.append(seed)
            return self._tono(o, tonos.pop(0))
        with mock.patch.object(V, "synth_runs", toma):
            clon = {"kind": "llama", "ref": ref, "lang": "es"}
            for prueba, hechas, queda in (([143], 1, 143), ([180, 146, 999], 2, 146), ([180, 200, 170], 3, 170)):
                tonos[:], semillas[:] = prueba, []
                V.synth_takes(clon, "Hola", out, 1.0, {})
                self.assertEqual(len(semillas), hechas)
                self.assertEqual(len(set(semillas)), hechas)            # cada toma, con otra semilla
                self.assertLess(abs(VS.voice_tone(out) - queda), 4)
            tonos[:], semillas[:] = [220], []
            V.synth_takes({"kind": "llama", "ref": "", "voice": "Ximena_es_F_1", "lang": "es"}, "Hola", out, 1.0, {})
            self.assertEqual(len(semillas), 1)
        self.assertEqual(sorted(os.listdir(d)), ["f.wav", "ref.wav"])   # no deja tomas sueltas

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
