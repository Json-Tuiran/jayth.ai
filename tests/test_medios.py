# Voz, música, vídeo, imágenes, componentes, conocimiento y tareas programadas: un fallo corregido, una prueba. Sin
# pantalla, sonido, internet ni modelos: los motores son un servidor de mentira que se arranca con el propio Python.
import os, re, sys, json, time, wave, shutil, tempfile, threading, unittest, importlib.util
HOME = os.environ.get("JAYTH_HOME") if "jayth" in sys.modules else tempfile.mkdtemp(prefix="jayth_medios_")
os.environ.update(JAYTH_HOME=HOME, QT_QPA_PLATFORM="offscreen", JAYTH_LANG="es")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jayth import core, hardware, osys, paths, componentes as CP, conocimiento as KN, imagegen, musica, provision as P, schedule as SC, tools, voces, voice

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


# ---------------------------------------------------------------- lectura en voz alta
def dice(t, lang):
    """Lo que oye el usuario: el texto de una respuesta, sin marcas."""
    return " ".join(voice.plain(voice.spoken(voice.speakable(t), lang)).split())


# Por idioma: (lo escrito, lo que se dice). Fechas, horas, monedas, porcentajes, unidades, abreviaturas, comparaciones…
LEE = {
    "es": [
        ("Lee en inglés/francés/alemán.", "Lee en inglés, francés, alemán."),
        ("Si a < 5 y b > 3, sigue.", "Si a menor que 5 y b mayor que 3, sigue."),
        ("Cuesta $35. Luego sube a $1.5M.", "Cuesta 35 dólares. Luego sube a 1.5 millones de dólares."),
        ("Tarda 1 h o 1h30, no 24 h.", "Tarda una hora o una hora y 30 minutos, no 24 horas."),
        ("Pon 1/2 taza y 1 1/2 taza más. Paso 1/3.", "Pon media taza y 1 y media taza más. Paso 1 de 3."),
        ("Es el 24/12 a las 20:00, no el 2026-12-15.", "Es el 24 de diciembre a las 20:00, no el 15 de diciembre de 2026."),
        ("Pagas US$35, 35 USD, 1 € y 20 €/mes.", "Pagas 35 dólares, 35 dólares, un euro y 20 euros al mes."),
        ("Del 5-10% y 10-20 GB, 2024-2025; 3-2 en el partido.",
         "Del 5 a 10 por ciento y 10 a 20 gigas, 2024 a 2025; 3-2 en el partido."),
        ("A 60 km/h, 30 tokens/s, 8 horas/día.", "A 60 kilómetros por hora, 30 tokens por segundo, 8 horas al día."),
        ("El Sr. Pérez vive en la Av. Bolívar n.º 5, pág. 3.", "El señor Pérez vive en la avenida Bolívar número 5, página 3."),
        ("Entre -5 °C y 20 °C, mín. 3; 1.º y 2.ª.", "Entre menos 5 grados y 20 grados, mínimo 3; primero y segunda."),
        ("Pulsa Ajustes > Voz. 2 + 2 = 4, 3×4, x >= 5.",
         "Pulsa Ajustes, Voz. 2 más 2 igual a 4, 3 por 4, x mayor o igual que 5."),
        ("A. Pérez llegó ayer.", "A. Pérez llegó ayer."),
        ("A) Uno\nB) Dos", "Opción A. Uno. Opción B. Dos."),
        ("- [ ] Comprar pan\n- [x] Pagar luz", "pendiente: Comprar pan. hecho: Pagar luz."),
        ("| Función | Listo |\n|---|---|\n| Voz | ✅ |\n| Vídeo | ❌ |", "Función, Listo. Voz, sí. Vídeo, no."),
        ("Escribe <tu nombre> y pulsa <Enter>. Es <b>fácil</b>.", "Escribe tu nombre y pulsa Enter. Es fácil."),
        ("¡Listo! 🎉 Mira https://www.ejemplo.com/a/b?c=1.", "¡Listo! Mira ejemplo.com."),
        ("dijo —riendo— y se fue", "dijo, riendo, y se fue."),
        ("**Nota:** _esto_ es ~~viejo~~ *nuevo*.", "Nota: esto es viejo nuevo."),
        ("c/u, s/n, y/o, cliente/servidor", "cada uno, sin número, y o, cliente, servidor."),
        ("R&D, AT&T y ~5 min", "R y D, AT y T y unos 5 minutos."),
    ],
    "en": [
        ("Is it No. 5? No. It is 7.", "Is it number 5? No. It is 7."),
        ("It takes 5 min. Then wait 30s, or 1h30.", "It takes 5 minutes. Then wait 30 seconds, or 1 hour 30 minutes."),
        ("80s music from the 1990s; 1 GB.", "80s music from the 1990s; 1 gigabyte."),
        ("Pay $35. Or $5-$10, or $1.5M.", "Pay 35 dollars. Or 5 dollars to 10 dollars, or 1.5 million dollars."),
        ("Dr. Smith, 3.5%, 60 mph, 1/2 cup, step 1/3.",
         "Doctor Smith, 3.5 percent, 60 miles per hour, one half cup, step 1 of 3."),
        ("On 2026-12-15 if x >= 5 && y != 3.",
         "On December 15, 2026 if x greater than or equal to 5 and y not equal to 3."),
        ("and/or, client/server, true/false", "and or, client, server, true, false."),
    ],
    "pt": [
        ("O Sr. Silva paga R$ 10,50/mês por 1 h.", "O senhor Silva paga 10,50 reais por mês por uma hora."),
        ("No dia 15/12, 5% de 3 GB, 2ª vez.", "No dia 15 de dezembro, 5 por cento de 3 gigabytes, segunda vez."),
    ],
    "fr": [
        ("Mme Dupont à 10h30, le 15/12/2026.", "Madame Dupont à 10 heures 30, le 15 décembre 2026."),
        ("1 h, 3 M€, 5 Go, 20 %, moins de 1 s.",
         "une heure, 3 millions d'euros, 5 gigaoctets, 20 pour cent, moins d'une seconde."),
        ("anglais/français, p. ex. n° 5, 60 km/h", "anglais, français, par exemple numéro 5, 60 kilomètres par heure."),
    ],
    "de": [
        ("Am 15.12.2026 um 14:30 Uhr.", "Am 15. Dezember 2026 um 14:30 Uhr."),
        ("Hr. Müller zahlt 1 € für 1 h, z.B. Nr. 5.", "Herr Müller zahlt ein Euro für eine Stunde, zum Beispiel Nummer 5."),
        ("5 Mrd. Euro; 2,5 %; 60 km/h; a < 5", "5 Milliarden Euro; 2,5 Prozent; 60 Kilometer pro Stunde; a kleiner als 5."),
    ],
    "it": [
        ("Il Sig. Rossi paga 5 €/mese il 15/12.", "Il signor Rossi paga 5 euro al mese il 15 dicembre."),
        ("1 h, 100 km/h, 1ª volta, 1/2 bicchiere, 50%",
         "un'ora, 100 chilometri all'ora, prima volta, mezzo bicchiere, 50 per cento."),
    ],
    "ja": [
        ("価格は$35です。約5%増。", "価格は35ドルです。約5パーセント増。"),
        ("2026-12-15の10:30に5kmを60km/hで。", "2026年12月15日の10時30分に5キロメートルを毎時60キロメートルで。"),
        ("20°C、-5°C。3/4、10-20人", "20度、マイナス5度。4分の3、10から20人。"),
    ],
    "zh": [
        ("价格是$35。约80%。", "价格是35美元。约百分之80。"),
        ("2026-12-15 10:30 跑了5km，60km/h", "2026年12月15日10点30分 跑了5公里，每小时60公里."),
        ("20°C，-5°C。3/4，10-20人", "20度，负5度。4分之3，10到20人。"),
    ],
}
# palabras que al leerse se dicen de otra forma (abreviaturas, unidades y extensiones de los textos de la aplicación)
CAMBIA = set("""min ing aprox ca mrd md json gguf cpp js src main py server filesystem users modelcontextprotocol zip txt pdf
docx xlsx pptx csv html png jpg jpeg webp bmp ej ex es ad px gb mb kb go mo hz khz tok api v ko tb to p e g z b no nr n
https http www com i a d x f s c h y rtf odt""".split())


class Lectura(Base):
    def test_se_dice_lo_que_hay_escrito(self):
        for lang, casos in LEE.items():
            for t, want in casos:
                with self.subTest(lang=lang, t=t):
                    self.assertEqual(dice(t, lang), want)

    def test_no_se_pierde_ninguna_palabra(self):
        """Los textos de la aplicación, en los 8 idiomas: lo que se lee contiene cada palabra escrita."""
        self.put(voice, "_SAY", {})                                # (sin «Google» → «Gúgol»: aquí se cuentan palabras)
        d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "i18n")
        words = lambda s: {x.lower() for x in re.findall(r"[^\W\d_]{2,}", s)}
        for i, lang in enumerate(LEE):
            with open(os.path.join(d, ("en" if lang == "es" else lang) + ".json"), encoding="utf-8") as f:
                cat = json.load(f)
            texts = list(cat if lang == "es" else cat.values())[i::20]
            for t in texts:
                t = re.sub(r"%\(\w+\)[sd]|%[.\d]*[sdf]", "7", t)
                if re.search(r"\w[/\\]\w+[/\\.]|://", t):          # una ruta o una dirección se dice abreviada
                    continue
                out = dice(t, lang)
                lost = {w for w in words(t) - words(out) - CAMBIA
                        if w not in out.lower().replace(" ", "")}
                self.assertFalse(lost, "%s: %r → %r" % (lang, t[:200], out[:200]))

    def test_un_tramo_en_otro_idioma_sigue_en_su_idioma(self):
        t = voice.spoken(voice.speakable("Abre «Settings and privacy» y pulsa *save the current changes* para guardar."), "es")
        self.assertIn("en", [l for _, l in voice.runs(t, "es")])
        self.assertEqual([l for _, l in voice.runs(voice.spoken(voice.speakable("Lee en inglés/francés/alemán."), "es"), "es")],
                         ["es"])

    def test_un_texto_raro_no_atasca_la_lectura(self):
        for raro in ("a" * 12000, "<" * 6000, "." * 12000, "5 km " * 3000):
            t = time.time()
            dice(raro, "es")
            self.assertLess(time.time() - t, 3, raro[:5])

    def test_las_frases_en_japones_y_chino_se_parten(self):
        for t in ("これは最初の文です。" * 40, "这是第一句话。" * 60):
            parts = [x for x, _ in voice.speech_parts(t, 160, 420)]
            self.assertGreater(len(parts), 1)
            self.assertEqual("".join(parts).replace(" ", ""), t)
            self.assertTrue(all(x.strip().endswith("。") for x in parts))


KOKORO_FALSO = {
    "numpy.py": "class A(list):\n    def __mul__(s, n): return s\n    def astype(s, t): return s\n"
                "    def tobytes(s): return b'\\0\\0' * len(s)\nint16 = 0\ndef clip(a, *_): return A(a)\n",
    "onnxruntime.py": "class RunOptions:\n    terminate = False\n",
    "kokoro_onnx.py": """
import re, time
class S:
    def run(self, outs, feed, opts=None):
        for _ in range(feed * 20):
            time.sleep(0.05)
            if opts is not None and opts.terminate: raise RuntimeError("terminate")
class T:
    def phonemize(self, t, l): return t
class Kokoro:
    def __init__(self, *a): self.sess, self.tokenizer = S(), T()
    def create(self, text, **kw):
        assert max(len(x) for x in re.split("[.,!?;]", text)) < 510, "se comia el final"
        self.sess.run(None, 6 if "larga" in text else 0)
        return [0] * 240, 24000
"""}


class PararLectura(Base):
    def corta(self, synth):
        """Empieza un trozo largo, lo corta a los 0,3 s y devuelve cuánto tarda en soltar el motor."""
        cut, r = voice.Cut(), []

        def go():
            try:
                r.append(synth("Una frase larga.", cut))
            except RuntimeError as e:
                r.append(e)
        h = threading.Thread(target=go)
        h.start()
        time.sleep(0.6)
        t = time.time()
        cut.cut()
        h.join(20)
        self.assertIsInstance(r[0], RuntimeError)
        return time.time() - t

    def test_kokoro_suelta_el_trozo_a_medias(self):
        home = self.put(voice, "TTS_HOME", self.folder())
        for n, txt in KOKORO_FALSO.items():
            with open(os.path.join(home, n), "w", encoding="utf-8") as f:
                f.write(txt)
        self.put(voice, "tts_python", lambda: sys.executable)
        k = voice.KokoroWorker()
        self.addCleanup(lambda: (k.close(), time.sleep(0.2)))
        out = os.path.join(home, "a.wav")
        k.synth("Corta.", "ef_dora", "es", 1.0, out)
        self.assertLess(self.corta(lambda t, c: k.synth(t, "ef_dora", "es", 1.0, out, cut=c)), 1.5)
        pid = k.proc.pid
        self.assertEqual(k.synth("Corta.", "ef_dora", "es", 1.0, out), out)      # y sirve la siguiente, sin reiniciarse
        self.assertEqual(k.proc.pid, pid)
        k.synth("cuarenta y dos mil " * 40, "ef_dora", "es", 1.0, out)          # sin una coma: no se pierde el final

    def test_el_modelo_de_voz_suelta_el_trozo_a_medias(self):
        self.fake_server(tarda=5)
        port = voces._free_port()
        p = voces.subprocess.Popen(["falso", "--port", str(port)], stdout=voces.subprocess.DEVNULL,
                                   stderr=voces.subprocess.DEVNULL)
        self.addCleanup(lambda: (p.kill(), p.wait(5)))
        for _ in range(80):
            try:
                voces.urllib.request.urlopen("http://127.0.0.1:%d/health" % port, timeout=2).close()
                break
            except OSError:
                time.sleep(0.1)
        out = os.path.join(self.folder(), "a.wav")
        self.assertLess(self.corta(lambda t, c: voces.tts_request("http://127.0.0.1:%d/tts" % port, t, "es", out, cut=c)), 1.5)

    def test_parar_corta_lo_que_se_genera(self):
        n = voice.NeuralSpeaker()
        c, hecho = n._cut, []
        c.bind(lambda: hecho.append(1))
        n.stop()
        self.assertEqual(hecho, [1])
        with self.assertRaises(RuntimeError):                       # lo que llegue tarde con ese interruptor no empieza
            c.bind(lambda: None)


# ---------------------------------------------------------------- dictado y transcripción
# un reconocedor de mentira con el mismo protocolo: «cuda» falla si se le pide; el archivo dice lo que responde
OIDO = r'''
import sys, json, time
device = sys.argv[2]
print("JAYTH_READY", flush=True)
for line in sys.stdin:
    q = json.loads(line)
    if device == "cuda":
        print("JAYTH_ERR RuntimeError: Library cublas64_12.dll is not found or cannot be loaded", flush=True); continue
    t = open(q["path"], encoding="utf-8").read() if q.get("path") else ""
    if t == "mudo":
        print("JAYTH_ERR ValueError: JAYTH_NO_AUDIO", flush=True); continue
    for i, x in enumerate(t.split("|") if t else []):
        if x.startswith("espera"): time.sleep(20)
        print("JAYTH_SEG " + json.dumps({"start": i * 10.0, "end": i * 10.0 + 4, "text": x}), flush=True)
        print("JAYTH_POS " + json.dumps({"pos": i * 10.0 + 4, "total": 40.0}), flush=True)
    print("JAYTH_JSON " + json.dumps({"language": q.get("lang") or "es", "seconds": 40.0}), flush=True)
'''


class Dictado(Base):
    def setUp(self):
        self.home = self.put(voice, "HOME", self.folder())
        self.models = {"base"}
        self.put(voice, "model_ready", lambda m="base": m in self.models)
        self.put(voice, "stt_ready", lambda: True)
        self.put(voice, "env_python", lambda: sys.executable)
        self.put(voice, "WHISPER", OIDO)
        self.put(voice, "_GPU", {"bad": False})
        self.settings(voice_model="base", voice_lang="", backend="cpu", threads=2)
        self.addCleanup(lambda: (voice.DICTATION.close(), time.sleep(0.3)))

    def file(self, text, name="a.mp3"):
        p = os.path.join(self.folder(), name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def nvidia(self, free=9000):
        """Una gráfica NVIDIA de mentira con `free` megas libres y las bibliotecas que trae el motor de Jayth."""
        d = os.path.join(paths.RUNTIME_DIR, "llama-b1-cuda12")
        os.makedirs(d, exist_ok=True)
        self.addCleanup(shutil.rmtree, d, True)
        open(os.path.join(d, "cublas64_12.dll" if osys.WIN else "libcublas.so.12"), "w").close()
        self.put(hardware, "_nvidia_smi", lambda: "nvidia-smi")
        self.put(hardware, "_run", lambda cmd, timeout=10: "300\n%d\n" % free)
        self.settings(backend="cuda", llama_exe="")
        return d

    def test_el_dictado_usa_todos_los_nucleos(self):
        self.put(core, "_hardware", lambda: {"cores": 16, "ram": 64 << 30, "vram": 0})
        self.settings(threads=0)
        self.assertEqual(voice.device_for(1500)["threads"], 16)
        self.settings(threads=12)                                   # medido o elegido en Ajustes: manda
        self.assertEqual(voice.device_for(1500)["threads"], 12)
        self.assertIn("cpu_threads=threads", SCRIPT)

    @unittest.skipIf(osys.MAC, "en Mac no hay NVIDIA")
    def test_la_grafica_solo_si_cabe(self):
        d = self.nvidia(9000)
        got = voice.device_for(1500)
        self.assertEqual((got["device"], got["index"], got["dirs"][0]), ("cuda", 1, d))
        self.nvidia(1200)                                           # la tiene llena el modelo de texto
        self.assertEqual(voice.device_for(1500)["device"], "cpu")
        self.nvidia(9000)
        self.settings(backend="cpu")                                # el usuario eligió no usarla
        self.assertEqual(voice.device_for(1500)["device"], "cpu")

    @unittest.skipIf(osys.MAC, "en Mac no hay NVIDIA")
    def test_si_la_grafica_falla_sigue_con_el_procesador(self):
        self.nvidia()
        self.assertEqual(voice.transcribe(self.file("hola|mundo"), "base"), "hola mundo")
        self.assertTrue(voice._GPU["bad"])
        self.assertFalse(voice.DICTATION.gpu)

    def test_lo_que_se_descargara_de_verdad(self):
        self.models.clear()
        self.settings(voice_model="medium")
        self.assertEqual(voice.dictation_size(core.SET.snapshot()), 1530)
        self.put(voice, "stt_ready", lambda: False)
        self.assertEqual(voice.dictation_size({"voice_model": "medium"}), 1530 + voice.ENV_MB)
        self.put(voice, "stt_ready", lambda: True)
        self.models.add("medium")
        self.assertEqual(voice.dictation_size(core.SET.snapshot()), 0)

    def test_la_grabacion_del_dictado_se_borra(self):
        from PySide6.QtMultimedia import QAudioFormat
        fmt = QAudioFormat()
        fmt.setSampleRate(16000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.Int16)
        names = []
        for _ in range(2):
            r = voice.Recorder()
            r.src, r.fmt = type("S", (), {"stop": lambda s: None})(), fmt
            r.buf = type("B", (), {"data": lambda s: b"\0" * 32000})()
            names.append(r.stop())
        self.assertNotEqual(names[0], names[1])
        with open(names[0], "w") as f:
            f.write("hola")
        self.assertEqual(voice.transcribe(names[0], "base"), "hola")
        with open(names[1], "w") as f:
            f.write("mudo")
        self.assertRaises(RuntimeError, voice.transcribe, names[1], "base")
        self.assertFalse(os.path.exists(names[0]) or os.path.exists(names[1]))
        mine = self.file("hola")
        voice.transcribe(mine, "base")
        self.assertTrue(os.path.exists(mine))                       # un archivo del usuario no se toca

    def test_transcribir_un_archivo(self):
        seen = []
        r = voice.transcribe_file(self.file("Hola a todos.|Empezamos ya.|" + "Una frase larga de verdad. " * 6),
                                  progress=lambda *a: seen.append(a))
        self.assertEqual((r["lang"], r["seconds"], len(r["segments"])), ("es", 40.0, 3))
        self.assertTrue(r["text"].startswith("[00:00] Hola a todos.\n\n[00:10] Empezamos ya."))
        self.assertEqual(seen[1], (14.0, 40.0, "Empezamos ya."))
        self.assertNotIn("[00", voice.transcribe_file(self.file("Hola."), stamps=False)["text"])
        s = voice.srt(r["segments"])
        self.assertIn("1\n00:00:00,000 --> 00:00:04,000\nHola a todos.\n\n2\n00:00:10,000", s)
        self.assertLessEqual(max(len(x) for x in s.splitlines()), 84)
        self.assertEqual(voice.clock(3725), "1:02:05")

    def test_la_herramienta_guarda_el_texto_y_los_subtitulos(self):
        ws, src = self.folder(), self.file("Hola a todos.|" + "|".join("Punto %d del día." % i for i in range(400)), "reunión 1.mp4")
        ctx = tools.Ctx(ws, threading.Event(), ws, max_out=3000)
        ctx.call_id = "c1"
        fn = tools.TOOLS["transcribe_audio"]["fn"]
        r = fn({"file": src, "srt": True}, ctx)
        txt = os.path.join(ws, "transcripciones", "reunión_1.txt")
        with open(txt, encoding="utf-8") as f:
            whole = f.read()
        self.assertIn("Punto 399 del día.", whole)
        self.assertTrue(os.path.isfile(txt[:-4] + ".srt"))
        self.assertLess(len(r), 3000)
        self.assertIn("read_file", r)                               # no cabe entero: dice cómo seguir
        self.assertNotIn("c1", tools.PROGRESS)
        self.assertIn("reunión_1_2.txt", fn({"path": src, "timestamps": False}, ctx))    # sin pisar el anterior
        with self.assertRaisesRegex(tools.ToolError, "No existe"):
            fn({"file": "nada.mp3"}, ctx)
        self.models.clear()
        with self.assertRaisesRegex(tools.ToolError, "micrófono"):
            fn({"file": src}, ctx)

    def test_un_archivo_sin_sonido_se_explica(self):
        with self.assertRaisesRegex(RuntimeError, "no tiene sonido"):
            voice.transcribe_file(self.file("mudo", "a.mp4"))
        self.assertIsNotNone(voice.FILES.proc)                      # el modelo sigue cargado: la culpa no era suya

    def test_transcribir_se_cancela_y_no_bloquea_el_microfono(self):
        stop, r = threading.Event(), []

        def go():
            try:
                r.append(voice.transcribe_file(self.file("uno|espera|dos"), stop=stop))
            except RuntimeError as e:
                r.append(e)
        h = threading.Thread(target=go)
        h.start()
        time.sleep(0.8)
        self.assertEqual(voice.transcribe(self.file("dictado"), "base"), "dictado")
        self.assertTrue(h.is_alive())
        t = time.time()
        stop.set()
        h.join(10)
        self.assertLess(time.time() - t, 3)
        self.assertIsInstance(r[0], RuntimeError)

    def test_transcribir_no_descarga_nada(self):
        self.models.clear()
        self.put(voice.subprocess, "Popen", lambda *a, **k: self.fail("no debía descargar nada"))
        with self.assertRaisesRegex(RuntimeError, "micrófono"):
            voice.transcribe_file(self.file("hola"))

    def test_la_descarga_del_modelo_avisa_y_se_cancela(self):
        self.models.clear()
        d = os.path.join(voice.model_dir("base"), "blobs")
        self.put(voice, "DOWNLOAD", "import os, sys, time\nd = %r\nos.makedirs(d)\nfor i in range(40):\n"
                                    "    open(os.path.join(d, str(i)), 'wb').write(b'x' * 50000)\n    time.sleep(0.25)\n" % d)
        seen, stop = [], threading.Event()

        def progress(done, total, phase):
            seen.append(done)
            if done:
                stop.set()
        with self.assertRaises(P.Cancelled):
            voice.ensure_model("base", progress=progress, stop=stop)
        self.assertTrue(seen[-1] > 0)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "sin numpy")
    def test_un_audio_largo_va_por_tramos_cortando_en_silencio(self):
        self.put(voice, "WHISPER", SCRIPT.replace("16000, 300", "16000, 20"))
        with open(os.path.join(self.home, "faster_whisper.py"), "w", encoding="utf-8") as f:
            f.write(OREJA)
        p = os.path.join(self.folder(), "largo.wav")
        with wave.open(p, "wb") as w:                               # 50 s: 3 s de voz (un tono) y 1 s de silencio
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(8000)
            voz, nada = b"\x00\x30\x00\x30\x00\xd0\x00\xd0" * 12000, b"\0" * 32000
            w.writeframes((voz + nada) * 12 + voz[:64000])
        r = voice.transcribe_file(p)
        self.assertEqual(r["seconds"], 50.0)
        self.assertEqual([round(g["start"]) for g in r["segments"]], list(range(0, 50, 4)))
        self.assertTrue(all(2.9 < g["end"] - g["start"] < 3.3 for g in r["segments"][:-1]), r["segments"])


SCRIPT = voice.WHISPER
OREJA = r'''
import sys, types, numpy as np
__path__ = []
utils = sys.modules["faster_whisper.utils"] = types.ModuleType("u")
utils.download_model = lambda repo, **k: repo
class WhisperModel:
    def __init__(self, path, device, compute_type, cpu_threads): assert cpu_threads >= 1
    def transcribe(self, x, **kw):
        assert len(x) <= 16000 * 51, "el archivo entero en memoria"
        e, out, i = np.abs(x[:len(x) // 1600 * 1600]).reshape(-1, 1600).max(axis=1) > 0.1, [], 0
        while i < len(e):
            j = i
            while j < len(e) and e[j]: j += 1
            if j > i: out.append(types.SimpleNamespace(start=i / 10, end=j / 10, text=" voz %.1f" % ((j - i) / 10)))
            i = max(j, i + 1)
        return iter(out), types.SimpleNamespace(language="es", language_probability=1.0)
'''


if __name__ == "__main__":
    unittest.main(verbosity=1)
