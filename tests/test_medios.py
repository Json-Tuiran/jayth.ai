# Voz, música, vídeo, imágenes, componentes, conocimiento y tareas programadas: un fallo corregido, una prueba. Sin
# pantalla, sonido, internet ni modelos: los motores son un servidor de mentira que se arranca con el propio Python.
import os, sys, json, time, shutil, tempfile, threading, unittest
HOME = os.environ.get("JAYTH_HOME") if "jayth" in sys.modules else tempfile.mkdtemp(prefix="jayth_medios_")
os.environ.update(JAYTH_HOME=HOME, QT_QPA_PLATFORM="offscreen", JAYTH_LANG="es")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jayth import core, osys, paths, componentes as CP, conocimiento as KN, imagegen, musica, provision as P, schedule as SC, voces, voice

TMP = tempfile.mkdtemp(prefix="jayth_medios_t_")


def tearDownModule():
    KN.stop()
    musica.stop()
    voces.LLAMA.close()
    shutil.rmtree(TMP, ignore_errors=True)


# Un llama-server de mentira: responde a /health, a los embeddings y al /tts. Lo que tarda va en la variable TARDA.
FALSO = r'''
import sys, os, json, time, http.server, wave, io, socketserver
port = int(sys.argv[sys.argv.index("--port") + 1])
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, b, ct="application/json"):
        self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.out(b'{"status":"ok"}')
    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        time.sleep(float(os.environ.get("TARDA") or 0))
        if "embeddings" in self.path:
            v = lambda t: [1.0 if "gato" in t else 0.1, 1.0 if "perro" in t else 0.1] + [0.01] * 1022
            return self.out(json.dumps({"data": [{"index": i, "embedding": v(t)} for i, t in enumerate(q["input"])]}).encode())
        b = io.BytesIO(); w = wave.open(b, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
        w.writeframes(b"\x10\x20" * 24000); w.close(); self.out(b.getvalue(), "audio/wav")
class S(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True
S(("127.0.0.1", port), H).serve_forever()
'''


class Base(unittest.TestCase):
    """Cambia cosas del módulo y las devuelve a su sitio al terminar."""

    def put(self, obj, name, val):
        old = getattr(obj, name)
        setattr(obj, name, val)
        self.addCleanup(setattr, obj, name, old)
        return val

    def settings(self, **kw):
        old = core.SET.snapshot()
        core.SET.update(kw)
        self.addCleanup(core.SET.update, {k: old[k] for k in kw})

    def folder(self):
        d = tempfile.mkdtemp(dir=TMP)
        self.addCleanup(shutil.rmtree, d, True)
        return d

    def fake_server(self, tarda=0):
        """Los tres motores arrancan el servidor de mentira en lugar de llama-server."""
        f = os.path.join(self.folder(), "falso.py")
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(FALSO)
        real, opened = KN.subprocess.Popen, []

        def popen(cmd, *a, **kw):
            if "--port" not in cmd:                                 # taskkill y compañía, de verdad
                return real(cmd, *a, **kw)
            kw["env"] = dict(kw.get("env") or os.environ, TARDA=str(tarda))
            p = real([sys.executable, f] + [str(x) for x in cmd[1:]], **kw)
            opened.append(p)
            return p
        self.put(KN.subprocess, "Popen", popen)
        self.addCleanup(lambda: [p.kill() for p in opened if p.poll() is None])
        self.settings(llama_exe=sys.executable)
        return opened


# ---------------------------------------------------------------- componentes
class Componentes(Base):
    def image_engine(self, tag="viejo"):
        """Un motor de imágenes instalado, de mentira; devuelve (carpeta, fila para actualizarlo a «nuevo»)."""
        b = imagegen.backend(core.SET.snapshot())
        if b is None:
            self.skipTest("sin motor de imágenes para este sistema")
        d = imagegen.engine_dir(b)
        shutil.rmtree(os.path.dirname(d), ignore_errors=True)
        self.addCleanup(shutil.rmtree, os.path.dirname(d), True)

        def make(folder, t):
            os.makedirs(folder)
            for n, txt in ((osys.exe("sd-cli"), t), ("version.txt", t)):
                with open(os.path.join(folder, n), "w") as fh:
                    fh.write(txt)
        make(d, tag)
        self.put(P, "download", lambda *a, **k: None)
        self.put(P, "extract_archive", lambda z, dest: make(dest, "nuevo"))
        up = {"tag": "nuevo", "version": "nuevo", "assets": [{"name": "x.zip", "url": "", "size": 1, "sha256": ""}]}
        return b, {"id": "motor_imagen", "name": "Motor de imágenes", "kind": "engine", "version": tag, "prev": [], "update": up}

    def test_motor_de_imagenes_que_no_arranca(self):
        """No se queda bloqueado: vuelve el que funcionaba, el malo no se ofrece más y lo demás se puede actualizar."""
        self.settings(comp_keep="ultima", comp_bad={}, comp_modes={}, comp_pending=[])
        b, row = self.image_engine()
        self.put(CP, "_runs", lambda *a: False)
        got = []

        def go():
            try:
                CP.update(row)
            except Exception as e:
                got.append(str(e))
        th = threading.Thread(target=go, daemon=True)
        th.start()
        th.join(10)
        self.assertFalse(th.is_alive(), "update() se quedó esperando a su propio cerrojo")
        self.assertIn("no arranca", got[0])
        self.assertEqual(imagegen.engine_tag(b), "viejo")
        cfg = core.SET.snapshot()
        self.assertIn("nuevo", cfg["comp_bad"]["motor_imagen"])
        self.assertNotIn("motor_imagen", cfg["comp_modes"])        # no lo eligió el usuario: su modo no cambia
        self.put(CP, "_runs", lambda *a: True)                      # y el siguiente intento funciona
        CP.update(row)
        self.assertEqual(imagegen.engine_tag(b), "nuevo")

    def test_volver_atras_no_espera_a_otra_descarga(self):
        self.settings(comp_keep="anterior", comp_bad={}, comp_modes={})
        b, row = self.image_engine()
        self.put(CP, "_runs", lambda *a: True)
        CP.update(row)
        with CP._busy("imagen:otro"):                               # otra actualización en marcha
            CP.rollback(row, "viejo")
        self.assertEqual(imagegen.engine_tag(b), "viejo")
        with CP._busy("motor_imagen"), self.assertRaises(RuntimeError):    # la suya sí: se dice, no se espera
            CP.rollback(row, "nuevo")

    def test_limpiar_no_borra_el_motor_en_uso(self):
        """Con «conservar solo la última»: el motor nuevo falla, se vuelve al anterior (pendiente de borrar) y cleanup()
        lo borraba, así que Jayth se quedaba sin motor."""
        rt = paths.RUNTIME_DIR

        def engine(tag):
            d = os.path.join(rt, "llama-%s-cpu" % tag)
            os.makedirs(d, exist_ok=True)
            self.addCleanup(shutil.rmtree, d, True)
            exe = os.path.join(d, osys.exe("llama-server"))
            open(exe, "wb").close()
            return exe
        old = engine("b100")
        self.settings(llama_exe=old, llama_tag="b100", backend="cpu", comp_keep="ultima", comp_modes={}, comp_last={}, comp_bad={},
                      comp_pending=[])
        self.put(P, "install_llama", lambda b, cu, pr, st, rel=None: (engine(rel["tag"]), rel["tag"]))
        self.put(CP, "_runs", lambda *a: True)
        real = CP.remove_path
        self.put(CP, "remove_path", lambda p: CP._pending(p) or 0)   # el motor viejo está en marcha: no se puede borrar
        row = next(c for c in CP.components() if c["id"] == "motor")
        CP.update(dict(row, update={"tag": "b200", "assets": [], "version": "b200"}))
        self.assertTrue(core.SET.snapshot()["comp_pending"])
        self.assertEqual(CP.engine_failed(), "b100")
        CP.remove_path = real
        core.SET.update({"comp_pending": [os.path.dirname(old)]})    # y aunque siguiera apuntado (perfil de antes)
        CP.cleanup()
        self.assertTrue(os.path.isfile(old))
        self.assertEqual(core.SET.snapshot()["comp_pending"], [])

    def test_un_motor_al_que_le_falta_algo_no_arranca(self):
        class R:
            def __init__(self, code, out):
                self.returncode, self.stdout, self.stderr = code, b"", out.encode()
        casos = [(1, "./llama-server: /lib/x86_64-linux-gnu/libc.so.6: version `GLIBC_2.38' not found (required by ./llama-server)", False),
                 (127, "error while loading shared libraries: libgomp.so.1: cannot open shared object file", False),
                 (3221225781, "", False), (0, "version: 7000 (abc)", True), (1, "usage: sd-cli [options]", True),
                 (1, "version: 7000\nerror", True)]
        for code, out, ok in casos:
            self.put(CP.subprocess, "run", lambda *a, c=code, o=out, **k: R(c, o))
            self.assertEqual(CP._runs("x", ["--version"]), ok, out)

    def test_entorno_en_uso_no_se_queda_a_medias(self):
        """Actualizar el dictado con él encendido y «conservar solo la última» lo dejaba sin dictado al reabrir."""
        home = self.folder()
        os.makedirs(os.path.join(home, "env"))
        for n in (osys.exe("uv"), os.path.join("env", "viejo.txt")):
            open(os.path.join(home, n), "w").close()
        closed, real = [], os.rename
        self.put(voice.DICTATION, "close", lambda: closed.append(1))
        self.settings(comp_keep="ultima", comp_pending=[])

        class R:
            returncode, stdout, stderr = 0, b"", b""

        def run(cmd, **k):
            if cmd[1] == "venv":
                os.makedirs(os.path.join(home, "env.nuevo"))
            return R

        def rename(a, b):
            if busy and os.path.basename(a) == "env.nuevo":
                raise PermissionError("en uso")
            return real(a, b)
        self.put(CP.subprocess, "run", run)
        self.put(CP.os, "rename", rename)
        for busy in (True, False):
            args = (home, ["faster-whisper"], "faster-whisper", "faster_whisper", "2.0", lambda *a: None, None)
            if busy:
                with self.assertRaises(RuntimeError):
                    CP._rebuild_env(*args)
            else:
                CP._rebuild_env(*args)
            # si no se pudo, el de antes sigue en su sitio; si se pudo, está el nuevo y no queda nada por borrar
            self.assertEqual(os.path.isfile(os.path.join(home, "env", "viejo.txt")), busy)
            self.assertEqual(sorted(x for x in os.listdir(home) if x.startswith("env")), ["env"])
        self.assertEqual(closed, [1, 1])
        self.assertEqual(core.SET.snapshot()["comp_pending"], [])

    def test_catalogo_de_voz(self):
        """Se conserva el volumen de las voces clonadas y se descarta un modelo con archivos de más."""
        f = lambda n: {"file": n, "size": 5, "sha256": "a" * 64}
        e = {"id": "voz-z", "name": "Z", "repo": "org/z", "files": [f("a.gguf"), f("mm.gguf")], "clone": True, "loudness": True}
        cat = CP.validate({"formato": 1, "voz": [e, dict(e, id="voz-tres", files=[f("a.gguf"), f("b.gguf"), f("c.gguf")])]})
        self.assertEqual([(x["id"], x["loudness"]) for x in cat["voz"]], [("voz-z", True)])


# ---------------------------------------------------------------- conocimiento
class Conocimiento(Base):
    def setUp(self):
        KN.stop()
        self.put(KN, "installed", lambda cfg=None: True)
        self.put(KN, "DB", os.path.join(self.folder(), "c.sqlite3"))
        KN._CACHE.clear()
        self.addCleanup(KN._CACHE.clear)

    def notes(self, **files):
        d = self.folder()
        for n, txt in files.items():
            with open(os.path.join(d, n + ".txt"), "w", encoding="utf-8") as f:
                f.write(txt)
        self.settings(knowledge_folders=[d])
        return d

    def fake_embed(self):
        calls = []

        def embed(cfg, texts):
            calls.extend(texts)
            return [KN.array.array("f", [1.0 if "gato" in t else 0.0, 1.0 if "perro" in t else 0.0]) for t in texts]
        self.put(KN.ENGINE, "embed", embed)
        return calls

    def test_unidad_desconectada(self):
        """Quitar el USB no vacía el índice: volver a leerlo todo puede costar horas."""
        calls = self.fake_embed()
        d = self.notes(a="mi gato", b="mi perro")
        self.assertEqual(KN.index()["files"], 2)
        os.rename(d, d + "_fuera")
        r = KN.index()
        self.assertEqual((r["files"], r["removed"], r["offline"]), (2, 0, [d]))
        self.assertEqual(KN.search("gato", 1)[0]["text"], "mi gato")
        os.rename(d + "_fuera", d)
        calls.clear()
        self.assertEqual(KN.index()["updated"], 0)
        self.assertEqual(calls, [])
        os.remove(os.path.join(d, "a.txt"))                         # borrar un archivo sí lo olvida
        self.assertEqual(KN.index()["files"], 1)
        core.SET.update({"knowledge_folders": [self.folder()]})     # y quitar la carpeta de la lista también
        self.assertEqual(KN.index()["files"], 0)

    def test_punto_de_montaje_vacio(self):
        """En Linux la carpeta de una unidad desconectada sigue ahí, vacía y en otro dispositivo."""
        self.fake_embed()
        d = self.notes(a="mi gato")
        KN.index()
        f = os.path.join(d, "a.txt")
        os.rename(f, os.path.join(TMP, "a_fuera.txt"))
        c = KN._db()
        c.execute("UPDATE meta SET v='otro' WHERE k=?", ("unidad:" + d,))
        c.commit()
        c.close()
        self.assertEqual(KN.index()["files"], 1)
        c = KN._db()
        c.execute("UPDATE meta SET v=? WHERE k=?", (str(os.stat(d).st_dev), "unidad:" + d))
        c.commit()
        c.close()
        self.assertEqual(KN.index()["files"], 0)                    # el mismo disco y vacía: se borraron de verdad

    def test_archivo_ocupado_se_reintenta(self):
        self.fake_embed()
        d = self.notes(a="mi gato")
        KN.index()
        with open(os.path.join(d, "a.txt"), "w") as f:
            f.write("mi gato y mi perro")
        real = KN.read_text
        self.put(KN, "read_text", lambda p: (_ for _ in ()).throw(PermissionError("ocupado")))
        self.assertEqual(KN.index()["failed"], 1)
        self.assertEqual(KN.search("gato", 1)[0]["text"], "mi gato")       # se conserva lo que había
        KN.read_text = real
        self.assertEqual(KN.index()["updated"], 1)
        self.assertEqual(KN.search("gato", 1)[0]["text"], "mi gato y mi perro")

    def test_codificaciones(self):
        t = "Dirección: Peñón nº 5, «año» — 3 €"
        for enc in ("utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "cp1252"):
            self.assertEqual(KN.decode(t.encode(enc)), t, enc)
        self.assertEqual(KN.decode("Café".encode("cp1252")), "Café")
        self.assertEqual(KN.decode("日本語のメモ".encode("utf-16")), "日本語のメモ")
        self.assertEqual(KN.decode(bytes(range(256)) * 20), "")            # un binario no se indexa
        roto = ("Dirección y año, " * 30).encode() + b"\xf3"
        self.assertTrue(KN.decode(roto).startswith("Dirección y año"))    # un byte suelto no estropea el resto

    def test_no_se_apaga_a_mitad(self):
        """La petición tarda más que el plazo de inactividad: antes se cortaba y el índice fallaba."""
        opened = self.fake_server(tarda=1.2)
        self.put(KN.Engine, "IDLE", 0.3)
        self.put(KN.Engine, "STEP", 0.1)
        self.assertEqual(len(KN.ENGINE.embed(core.SET.snapshot(), ["gato", "perro"])), 2)
        end = time.time() + 8
        while opened[-1].poll() is None and time.time() < end:
            time.sleep(0.05)
        self.assertIsNotNone(opened[-1].poll(), "después sí se apaga solo")

    def test_stop_rapido(self):
        """Cerrar Jayth con el índice en marcha: se para enseguida, cierra solo su proceso y no vuelve a abrirlo."""
        opened = self.fake_server(tarda=30)
        self.notes(a="mi gato", b="mi perro")
        job = KN.start_index()
        end = time.time() + 15
        while KN.ENGINE.busy == 0 or not KN.ENGINE.alive():
            self.assertLess(time.time(), end)
            time.sleep(0.05)
        time.sleep(0.5)
        t = time.time()
        KN.stop()
        self.assertLess(time.time() - t, 3)
        while job["running"] and time.time() < end + 10:
            time.sleep(0.05)
        self.assertEqual(job["error"], "Cancelado.")
        self.assertEqual([p.poll() is None for p in opened], [False])
        KN.stop()                                                   # sin nada en marcha no hace nada

    def test_reindexar_mientras_se_para(self):
        """Cambiar de modelo con el índice en marcha: el trabajo nuevo espera al viejo en vez de perderse."""
        self.fake_embed()
        self.notes(a="mi gato")
        hold = threading.Event()
        old = {"running": True, "stop": threading.Event(), "text": "", "error": "", "result": None}
        self.put(KN, "INDEX_JOB", old)
        self.assertIs(KN.start_index(), old)
        KN.stop()
        new = KN.start_index()
        self.assertIsNot(new, old)
        time.sleep(0.2)
        self.assertTrue(new["running"])
        old["running"] = False
        end = time.time() + 10
        while new["running"] and time.time() < end:
            hold.wait(0.05)
        self.assertEqual(new["result"]["files"], 1)


# ---------------------------------------------------------------- servidores de voz y de música
class Servidores(Base):
    def test_disenar_voz_no_se_corta(self):
        """Diseñar una voz tarda más que el plazo de inactividad (minutos en un equipo sin gráfica)."""
        opened = self.fake_server(tarda=1.2)
        f = os.path.join(self.folder(), "m.gguf")
        open(f, "wb").close()
        self.put(voces, "model_ready", lambda *a: True)
        self.put(voces, "model_files", lambda *a: [f])               # un modelo de un solo archivo también vale
        self.put(voces, "engine_exe", lambda cfg: sys.executable)
        self.put(voces.LLAMA, "_warmup", lambda *a: None)
        self.put(voces.LlamaVoice, "IDLE", 0.2)
        self.put(voces.LlamaVoice, "STEP", 0.1)
        seen = []
        self.put(voces, "add_user_voice", lambda name, path, **k: seen.append((path, os.path.getsize(path))) or "id1")
        self.assertEqual(voces.design_voice("mujer joven", "Hola.", "es", "Prueba"), "id1")
        self.assertGreater(seen[0][1], 1000)
        self.assertFalse(os.path.exists(seen[0][0]), "la muestra temporal se borra")
        voces.LLAMA.close()
        self.assertEqual(len(opened), 1)

    def test_soltar_la_voz_sin_cortar_la_lectura(self):
        closed = []
        ll = voces.LlamaVoice()
        ll.close = lambda: (closed.append(1), setattr(ll, "retire", False))
        with ll.using():
            ll.release()
            self.assertEqual(closed, [])
        self.assertEqual(closed, [1])
        ll.release()
        self.assertEqual(closed, [1, 1])

    def test_parar_la_musica(self):
        opened = self.fake_server(tarda=30)
        mid = "yue2"
        self.put(musica, "model_ready", lambda *a: True)
        self.put(voces, "engine_exe", lambda cfg: sys.executable)
        got = []

        def go():
            try:
                musica.SERVER.generate(mid, "x", os.path.join(TMP, "m.wav"))
            except Exception as e:
                got.append(str(e))
        th = threading.Thread(target=go, daemon=True)
        th.start()
        end = time.time() + 15
        while not musica.SERVER.running() and time.time() < end:
            time.sleep(0.05)
        time.sleep(0.8)
        t = time.time()
        musica.stop()
        self.assertLess(time.time() - t, 3)
        th.join(5)
        self.assertEqual(got, ["Cancelado."])
        self.assertIsNotNone(opened[-1].poll())
        musica.stop()


# ---------------------------------------------------------------- tareas programadas
class Tareas(Base):
    def setUp(self):
        self.settings(tasks=[])

    def test_un_fallo_no_pierde_la_tarea(self):
        now = time.time()
        t = SC.add(dict(SC.new_task("Una vez", "x", "once", "09:00", "2030-01-01"), enabled=False, last_run=now, next=None))
        at = SC.retry(t["id"], "sin internet", now)
        self.assertEqual(at, now + 120)
        self.assertEqual(SC.due(now + 60), [])
        self.assertEqual([x["id"] for x in SC.due(at + 1)], [t["id"]])
        waits = [SC.retry(t["id"], "x", now) for _ in range(4)]
        self.assertEqual([w and round((w - now) / 60) for w in waits], [10, 30, 120, None])
        self.assertFalse(SC.all_tasks()[0]["enabled"])
        self.assertEqual(SC.all_tasks()[0]["last_error"], "x")
        d = SC.add(SC.new_task("Diaria", "x"))
        for _ in range(4):
            SC.retry(d["id"], "x", now)
        self.assertIsNone(SC.retry(d["id"], "x", now))
        d = SC.all_tasks()[1]
        self.assertTrue(d["enabled"] and d["next"] > now)            # la que se repite sigue con su próxima vez
        SC.update(d["id"], enabled=False)
        self.assertIsNone(SC.retry(d["id"], "x", now))               # en pausa por el usuario: se respeta
        self.assertFalse(SC.all_tasks()[1]["enabled"])

    def test_un_dato_raro_no_para_las_demas(self):
        SC.add(dict(SC.new_task("Rara", "x", "weekly"), days=["lunes", 9, None], every_min="nada", next=None))
        b = SC.add(dict(SC.new_task("Buena", "x"), next=time.time() - 5))
        self.assertEqual([t["id"] for t in SC.due()], [b["id"]])
        self.assertTrue(SC.describe(SC.all_tasks()[0]))

    def test_dos_cambios_a_la_vez(self):
        ids = [SC.add(SC.new_task("T%d" % i, "x"))["id"] for i in range(4)]
        ths = [threading.Thread(target=lambda i=i: [SC.update(i, name="N"), SC.add(SC.new_task("n", "x"))]) for i in ids]
        [t.start() for t in ths]
        [t.join() for t in ths]
        got = SC.all_tasks()
        self.assertEqual(len(got), 8)
        self.assertEqual([t["name"] for t in got if t["id"] in ids], ["N"] * 4)


if __name__ == "__main__":
    unittest.main(verbosity=1)
