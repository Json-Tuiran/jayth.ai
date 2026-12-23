# Sistema de actualizaciones de componentes (sin pantalla ni internet): el catálogo publicado se valida, las familias de
# modelos («reemplaza»), la elección de compilaciones de los motores, actualizar, volver atrás, borrar las anteriores y
# volver solo al motor anterior si el modelo no arranca. Perfil aparte en JAYTH_HOME.
import os, sys, json, time, tempfile, unittest
HOME = tempfile.mkdtemp(prefix="jayth_comp_")
os.environ.update(JAYTH_HOME=HOME, QT_QPA_PLATFORM="offscreen", JAYTH_LANG="es")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jayth import core, paths, componentes as CP, imagegen, voces, conocimiento, provision as P

SHA = "a" * 64
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def iso(h_ago):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - h_ago * 3600))


def img(id_, rep=(), size=10, **kw):
    e = {"id": id_, "name": id_.upper(), "license": "Apache-2.0", "reemplaza": list(rep), "steps": 4, "cfg": 1.0,
         "files": [{"role": "model", "repo": "org/" + id_, "file": id_ + ".safetensors", "size": size, "sha256": SHA}]}
    e.update(kw)
    return e


class Catalogo(unittest.TestCase):
    def test_publicado_valido(self):
        with open(os.path.join(RAIZ, "catalogo", "componentes.json"), encoding="utf-8") as f:
            CP.validate(json.load(f))           # el del repositorio tiene el formato que esta versión entiende

    def test_modelos_recomendados_publicados(self):
        with open(os.path.join(RAIZ, "catalogo", "modelos.json"), encoding="utf-8") as f:
            d = json.load(f)
        ok = P.check_short_list(d)
        self.assertEqual(len(ok["modelos"]), len(d["modelos"]))              # ninguna entrada se descarta
        self.assertGreaterEqual(d["fecha"], P.SHORT_LIST["fecha"])

    def test_descarta_lo_peligroso_o_desconocido(self):
        malas = [img("ruta-mala", files=[{"role": "model", "repo": "org/x", "file": "../../evil.exe", "size": 1, "sha256": SHA}]),
                 img("sin-huella", files=[{"role": "model", "repo": "org/x", "file": "a.gguf", "size": 1, "sha256": "x"}]),
                 img("papel-raro", files=[{"role": "script", "repo": "org/x", "file": "a.gguf", "size": 1, "sha256": SHA}]),
                 img("futuro", min_app="99.0"), img("Mayúsculas"), img("muestreo", sampler="euler; rm -rf /"),
                 img("absoluta", files=[{"role": "model", "repo": "org/x", "file": "/etc/passwd", "size": 1, "sha256": SHA}])]
        cat = CP.validate({"formato": 1, "imagen": malas + [img("buena")], "paquetes": {"pandas": "2.3.3", "x y": "1", "numpy": "latest"},
                           "motores": {"llama.cpp": {"evitar": ["b1"]}, "otro": {"evitar": ["b2"]}}})
        self.assertEqual([e["id"] for e in cat["imagen"]], ["buena"])
        self.assertEqual(cat["paquetes"], {"pandas": "2.3.3"})
        self.assertEqual(list(cat["motores"]), ["llama.cpp"])
        with self.assertRaises(ValueError):
            CP.validate({"formato": 2})

    def test_voz_y_memoria(self):
        cat = CP.validate({"formato": 1, "voz": [{"id": "voz-x", "name": "X", "repo": "org/x", "files": [{"file": "a.gguf", "size": 5, "sha256": SHA}],
                                                  "voices": ["Ana_es_F_1"], "clone": True},
                                                 {"id": "voz-mala", "name": "Y", "repo": "org/y", "files": [{"file": "a.gguf", "size": 5, "sha256": SHA}],
                                                  "voices": ["; borrar"]}],
                           "memoria": [{"id": "emb-x", "name": "E", "repo": "org/e", "file": "e.gguf", "size": 9, "sha256": SHA, "dims": 1024},
                                       {"id": "emb-corta", "name": "E", "repo": "org/e", "file": "e.gguf", "size": 9, "sha256": SHA, "dims": 128}]})
        self.assertEqual([e["id"] for e in cat["voz"]], ["voz-x"])
        self.assertEqual([e["id"] for e in cat["memoria"]], ["emb-x"])


class Familias(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        core.SET.update({"models_dir": os.path.join(HOME, "modelos")})
        CP.apply(CP.validate({"formato": 1, "imagen": [img("fam-a"), img("fam-b", ["fam-a"]), img("fam-c", ["fam-b"])]}))

    def put(self, mid):
        cfg = core.SET.snapshot()
        m = next(m for m in imagegen.MODELS if m["id"] == mid)
        for f in m["files"]:
            p = imagegen.file_path(cfg, m, f)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as fh:
                fh.write(b"x" * f["size"])

    def test_cadena_y_actualizar(self):
        self.assertEqual(CP.lineage("imagen", "fam-b"), ["fam-a", "fam-b", "fam-c"])
        self.put("fam-a")
        core.SET.update({"image_model": "fam-a", "comp_keep": "anterior"})
        row = next(c for c in CP.components() if c["id"] == "imagen:fam-a")
        up = CP.latest(row)
        self.assertEqual(up["to"], "fam-c")                       # salta a la más nueva de la familia
        orig = CP._download
        CP._download = lambda area, e, pr, st: self.put(e["id"])
        try:
            msg = CP.update(dict(row, update=up))
        finally:
            CP._download = orig
        self.assertEqual(core.SET.snapshot()["image_model"], "fam-c", msg)
        row = next(c for c in CP.components() if c["id"] == "imagen:fam-a")
        self.assertEqual([p["id"] for p in row["prev"]], ["fam-a"])     # «anterior»: se conserva una
        self.assertIsNone(CP.latest(row))
        CP.rollback(row, "fam-a")                                  # volver atrás: queda en manual
        cfg = core.SET.snapshot()
        self.assertEqual(cfg["image_model"], "fam-a")
        self.assertEqual(cfg["comp_modes"]["imagen:fam-a"], "manual")
        row = next(c for c in CP.components() if c["id"] == "imagen:fam-a")
        CP.purge(row)                                              # borrar las anteriores (aquí, fam-c)
        self.assertFalse(CP.is_installed("imagen", "fam-c"))
        self.assertTrue(CP.is_installed("imagen", "fam-a"))

    def test_auto_sigue_a_la_familia(self):
        self.put("fam-a")
        self.put("fam-b")
        self.assertEqual(CP.newest_installed("imagen", "fam-a"), "fam-b")


class Motores(unittest.TestCase):
    def test_elegir_compilacion(self):
        pats = [r"-win-cpu-x64\.zip$"]
        rel = lambda tag, h, ok=True: {"tag_name": tag, "published_at": iso(h), "assets": [
            {"name": "llama-%s-bin-win-cpu-x64.zip" % tag if ok else "otro.zip", "browser_download_url": "https://github.com/x", "size": 5,
             "digest": "sha256:" + SHA}]}
        rels = [rel("b300", 5), rel("b299", 30), rel("b298", 60), rel("b297", 80, ok=False), rel("b296", 100)]
        self.assertEqual(CP.pick_release(rels, pats, "b200")["tag"], "b299")            # un día publicada
        self.assertEqual(CP.pick_release(rels, pats, "b200", avoid={"b299", "b298"})["tag"], "b296")
        self.assertIsNone(CP.pick_release(rels, pats, "b299"))                           # ya la tiene
        self.assertIsNone(CP.pick_release(rels, pats, "b300"))                           # tiene una más nueva aún
        self.assertEqual(CP.pick_release(rels, pats, "")["tag"], "b299")

    def test_actualizar_volver_y_recuperarse(self):
        rt = paths.RUNTIME_DIR

        def fake_engine(tag):
            d = os.path.join(rt, "llama-%s-cpu" % tag)
            os.makedirs(d, exist_ok=True)
            exe = os.path.join(d, "llama-server.exe")
            open(exe, "wb").close()
            return exe
        old = fake_engine("b100")
        core.SET.update({"llama_exe": old, "llama_tag": "b100", "backend": "cpu", "comp_keep": "anterior", "comp_modes": {},
                         "comp_last": {}, "comp_bad": {}})
        row = next(c for c in CP.components() if c["id"] == "motor")
        self.assertFalse(row["own"])
        orig_inst, orig_runs = P.install_llama, CP._runs
        P.install_llama = lambda b, cu, pr, st, rel=None: (fake_engine(rel["tag"]), rel["tag"])
        CP._runs = lambda exe, args: True
        try:
            CP.update(dict(row, update={"tag": "b200", "assets": [], "version": "b200"}))
            self.assertEqual(core.SET.snapshot()["llama_tag"], "b200")
            self.assertEqual([v["version"] for v in CP.llama_versions()], ["b200", "b100"])
            # el modelo no arranca con el motor nuevo: se vuelve solo al anterior y b200 no se ofrece más
            self.assertEqual(CP.engine_failed(), "b100")
            cfg = core.SET.snapshot()
            self.assertEqual((cfg["llama_tag"], cfg["llama_exe"]), ("b100", old))
            self.assertIn("b200", cfg["comp_bad"]["motor"])
            self.assertIsNone(CP.engine_failed())                 # solo una vez
            # con «ultima», al actualizar se borra la anterior
            core.SET.update({"comp_keep": "ultima"})
            row = next(c for c in CP.components() if c["id"] == "motor")
            CP.update(dict(row, update={"tag": "b300", "assets": [], "version": "b300"}))
            self.assertEqual([v["version"] for v in CP.llama_versions()], ["b300"])
            # una versión que no arranca no se usa
            CP._runs = lambda exe, args: False
            row = next(c for c in CP.components() if c["id"] == "motor")
            with self.assertRaises(RuntimeError):
                CP.update(dict(row, update={"tag": "b400", "assets": [], "version": "b400"}))
            self.assertEqual(core.SET.snapshot()["llama_tag"], "b300")
        finally:
            P.install_llama, CP._runs = orig_inst, orig_runs

    def test_motor_propio_no_se_toca(self):
        core.SET.update({"llama_exe": __file__, "llama_tag": "propio"})
        row = next(c for c in CP.components() if c["id"] == "motor")
        self.assertTrue(row["own"])
        self.assertIsNone(CP.latest(row))


class Memoria(unittest.TestCase):
    def test_cambiar_de_modelo_vacia_el_indice(self):
        c = conocimiento._db()
        conocimiento._same_model(c)
        c.execute("INSERT INTO files VALUES ('a.txt', 1, 1, 1)")
        c.commit()
        CP.apply(CP.validate({"formato": 1, "memoria": [{"id": "emb-nueva", "name": "E", "repo": "org/e", "file": "e.gguf", "size": 9,
                                                          "sha256": SHA, "dims": 1024, "reemplaza": ["qwen3-embedding-0.6b"]}]}))
        core.SET.update({"knowledge_model": "emb-nueva"})
        conocimiento._same_model(c)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM files").fetchone()[0], 0)
        c.close()
        core.SET.update({"knowledge_model": ""})


class Musica(unittest.TestCase):
    def test_catalogo_y_salvaguardas(self):
        from jayth import musica as M
        cat = CP.validate({"formato": 1, "musica": [
            {"id": "canciones-x", "name": "X", "repo": "org/x", "ctx": 20480, "ram": 16, "score": 0, "reemplaza": ["yue2"],
             "files": [{"file": "a.gguf", "size": 5, "sha256": SHA}, {"file": "mm.gguf", "size": 5, "sha256": SHA}]},
            {"id": "sin-mmproj", "name": "Y", "repo": "org/y", "ctx": 20480, "ram": 16,
             "files": [{"file": "a.gguf", "size": 5, "sha256": SHA}]}]})
        self.assertEqual([e["id"] for e in cat["musica"]], ["canciones-x"])
        CP.apply(cat)
        self.assertIn("canciones-x", M.MUSIC_MODELS)
        self.assertEqual(CP.lineage("musica", "yue2"), ["yue2", "canciones-x"])
        self.assertTrue(M.safe_request("reggaeton al estilo de Bad Bunny"))
        self.assertFalse(M.safe_request("pop al estilo de los 80, sintetizadores"))
        self.assertIn("[instrumental]", M.song_text("lofi", "", True))

    def test_herramienta_sin_modelo(self):
        from jayth import tools as T

        class Ctx:
            workspace, call_id, stop = HOME, "m1", None

            def path(self, p):
                return p if os.path.isabs(p) else os.path.join(HOME, p)
        with self.assertRaises(T.ToolError) as e:
            T.TOOLS["generate_music"]["fn"]({"style": "acoustic pop"}, Ctx())
        self.assertIn("Ajustes › Música", str(e.exception))
        with self.assertRaises(T.ToolError) as e:
            T.TOOLS["generate_music"]["fn"]({"style": "in the style of Taylor Swift"}, Ctx())
        self.assertIn("artista", str(e.exception))


class Dictado(unittest.TestCase):
    def test_eleccion_automatica_por_equipo(self):
        from jayth import voice
        self.assertEqual(voice.auto_model({"cores": 2, "ram": 4 << 30}), "base")
        self.assertEqual(voice.auto_model({"cores": 4, "ram": 20 << 30}), "medium")
        self.assertEqual(voice.auto_model({"cores": 8, "ram": 32 << 30}), "large-v3-turbo")
        self.assertEqual(voice.resolve_model("loquesea"), "base")
        self.assertIn("mobiuslabsgmbh--faster-whisper-large-v3-turbo", voice.model_dir("large-v3-turbo"))

    def test_catalogo_suma_modelos_de_dictado(self):
        from jayth import voice
        cat = CP.validate({"formato": 1, "dictado": [
            {"id": "large-v4-turbo", "name": "Turbo 4", "repo": "org/whisper-v4-turbo-ct2", "mb": 1700, "reemplaza": ["large-v3-turbo"],
             "desc": {"es": "Más preciso"}},
            {"id": "malo", "name": "X", "repo": "no es un repo", "mb": 10}]})
        self.assertEqual([e["id"] for e in cat["dictado"]], ["large-v4-turbo"])
        CP.apply(cat)
        self.assertIn("large-v4-turbo", voice.DICT_MODELS)
        self.assertEqual(CP.lineage("dictado", "large-v3-turbo"), ["large-v3-turbo", "large-v4-turbo"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
