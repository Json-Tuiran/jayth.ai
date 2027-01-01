# Lo que cruza de una parte de Jayth a otra: adjuntos, imágenes por acción y ayudas entre el agente y sus herramientas.
import os, sys, zipfile, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_agente      # noqa: E402  (pone el perfil de pruebas)
from test_agente import ConModelo, carpeta, escribe      # noqa: E402
from jayth import agent as A, core, office, tools as T, lectura      # noqa: E402

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")


def setUpModule():
    os.makedirs(test_agente.TMP, exist_ok=True)          # (test_agente la borra al terminar las suyas)


def tearDownModule():
    test_agente.tearDownModule()


class Adjuntos(unittest.TestCase):
    def test_con_sus_tildes_y_sin_letras_partidas(self):
        d = carpeta()
        ansi = escribe(os.path.join(d, "ventas.csv"), "Peña;Bogotá\r\n".encode("cp1252"))
        utf16 = escribe(os.path.join(d, "notas.txt"), "Reunión del día\n".encode("utf-16"))
        self.assertEqual(T.decode_file("Peñón".encode("cp1252")), "Peñón")
        self.assertEqual(T.decode_file("añ".encode("cp1252")), "añ")
        self.assertEqual(T.decode_file("año ñ".encode("utf-8")[:-1], cut=True), "año ")
        self.assertEqual(T.decode_file("Peña y Muñoz".encode("cp1252"), cut=True), "Peña y Muñoz")
        largo = escribe(os.path.join(d, "largo.txt"), ("a" * 3 + "ñ" * 5000).encode("utf-8"))
        binario = escribe(os.path.join(d, "x.bin"), bytes(range(256)) * 40)
        t = core.attachments_text([ansi, utf16, largo, binario], 1000)
        self.assertIn("Peña;Bogotá", t)
        self.assertIn("Reunión del día", t)
        self.assertNotIn("Ã", t)
        self.assertNotIn("\ufffd", t)
        self.assertIn("binario", t)
        self.assertIn("lee el resto con read_file", t)

    def test_documentos_nuevos_y_por_donde_seguir(self):
        d = carpeta()
        p = os.path.join(d, "informe.docx")
        office.write_docx(p, "# Informe\n\n" + "\n\n".join("Párrafo número %d del informe." % i for i in range(400)))
        t = core.attachments_text([p], 2000)
        n = int(t.split("start=")[1].split(".")[0])
        self.assertIn("Párrafo número", lectura.read_document(p, 500, n))
        rtf = escribe(os.path.join(d, "carta.rtf"), rb"{\rtf1\ansi\ansicpg1252 Se\'f1or director}")
        self.assertIn("Señor director", core.attachments_text([rtf]))
        self.assertIn("documentos", A.detect_groups("mira esto", {}, [rtf]))


class Imagenes(ConModelo):
    def test_las_imagenes_por_accion_crecen_con_el_modelo(self):
        fn = lambda a, ctx: {"text": "cinco", "images": [PNG] * 5}
        for ctx, llegan in ((16384, 2), (200000, 5)):
            srv = self.servidor({"acciones": [("list_dir", {"path": "."})]}, {"texto": "Vistas."},
                                rutas={"/v1/models/modelo": {"id": "modelo", "context_length": ctx}}, external_model="modelo", api_ctx_max=0)
            antes = T.TOOLS["list_dir"]["fn"]
            T.TOOLS["list_dir"]["fn"] = fn
            try:
                s, _evs = self.corre("mira las cinco")
            finally:
                T.TOOLS["list_dir"]["fn"] = antes
            vistas = sum(1 for m in srv.pedidos[-1]["messages"] if isinstance(m.get("content"), list) for p in m["content"] if p.get("type") == "image_url")
            self.assertEqual(vistas, llegan, ctx)


class Nombres(unittest.TestCase):
    """Lo que se crea no pisa un archivo que ya estaba, salvo que se pida con su nombre exacto."""

    def test_lo_nuevo_no_pisa_lo_que_habia(self):
        d = carpeta()
        ctx = T.Ctx(d, None, d)
        for n in ("transcripciones/clase.srt", "voz.wav"):
            escribe(os.path.join(d, *n.split("/")), "mío")
        nombre = lambda *a: os.path.basename(T._new_file(ctx, *a))
        self.assertEqual(nombre(None, "transcripciones", "clase", ".txt"), "clase.txt")
        self.assertEqual(nombre(None, "transcripciones", "clase", ".txt", ".srt"), "clase_2.txt")
        self.assertEqual(nombre("voz.mp3", "audios", "x", ".wav"), "voz_2.wav")
        self.assertEqual(nombre("voz.wav", "audios", "x", ".wav"), "voz.wav")


class CodigoLimpio(unittest.TestCase):
    def test_ningun_nombre_se_define_dos_veces(self):
        """Un segundo «def spans» o «_NO = …» más abajo cambia lo que hacía el primero, sin avisar."""
        import ast, glob
        for p in sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jayth", "*.py"))):
            seen, twice = {}, []
            for n in ast.parse(open(p, encoding="utf-8").read()).body:
                names = [n.name] if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else [x.id for x in n.targets if isinstance(x, ast.Name)] if isinstance(n, ast.Assign) else []
                uses = {x.id for x in ast.walk(n) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load)}
                twice += ["%s (líneas %d y %d)" % (x, seen[x], n.lineno) for x in names if x in seen and x not in uses]       # (X = f(X) la completa, no la pisa)
                seen.update({x: n.lineno for x in names})
            self.assertEqual([], twice, os.path.basename(p))


class Conocimiento(unittest.TestCase):
    def test_el_indice_lee_todos_los_formatos_y_enteros(self):
        from jayth import conocimiento as KN
        d = carpeta()
        p = os.path.join(d, "manual.docx")
        office.write_docx(p, "\n\n".join("Párrafo %06d con bastante texto para que el manual sea muy largo de verdad." % i for i in range(9000)))
        t = KN.read_text(p)
        self.assertGreater(len(t), 500_000)
        self.assertIn("Párrafo 008999", t)
        self.assertIn("Señor", KN.read_text(escribe(os.path.join(d, "carta.rtf"), rb"{\rtf1\ansi\ansicpg1252 Se\'f1or}")))
        for e in (".odt", ".epub", ".rtf", ".pdf"):
            self.assertIn(e, KN.DOC_EXT)


class Lectura(unittest.TestCase):
    def test_pesos_o_dolares_segun_el_pais(self):
        from unittest import mock
        from jayth import habla, osys
        for pais, texto, dice in (("CO", "$1.250.000", "1.250.000 pesos"), ("CO", "$35/mes", "35 dólares al mes"), ("MX", "$35", "35 pesos"),
                                  ("ES", "$1.250.000", "1.250.000 dólares"), ("CO", "$3 millones", "3 millones de pesos"), ("CO", "US$900", "900 dólares")):
            with mock.patch.object(osys, "region", lambda: pais):
                self.assertEqual(habla.say(texto, "es"), dice)
        with mock.patch.object(osys, "region", lambda: "CO"):
            self.assertEqual(habla.say("$1,250", "en"), "1,250 dollars")

    def test_numero_o_no(self):
        from jayth import habla
        self.assertEqual(habla.say("el Decreto No. 5 y la casa Nro. 8", "es"), "el Decreto número 5 y la casa número 8")
        self.assertEqual(habla.say("¿Va bien? No. 5 pruebas fallan.", "es"), "¿Va bien? No. 5 pruebas fallan.")


class Frases(unittest.TestCase):
    """El chat cuenta cada acción con una frase y su icono, nunca con el nombre interno de la herramienta."""

    def test_todas_tienen_frase_e_icono(self):
        from jayth import chatview, piezas
        aparte = {"browser_nav", "window_action", "clipboard"}             # tienen su propia frase según lo que hagan
        for name in T.TOOLS:
            for phase in ("pending", "run", "done", "err", "denied"):
                self.assertNotIn(name, piezas.describe_parts(name, {}, phase)[0], name)
            if name not in aparte:
                self.assertIn(name, piezas.GERUND)
            self.assertIn(name, chatview.TOOL_ICON)

    def test_varios_archivos_de_una_vez(self):
        from jayth import piezas
        self.assertEqual(piezas.describe_parts("read_file", {"path": "a/x.py"}, "done")[1], "x.py")
        self.assertIn("x.py", piezas.describe_parts("read_file", {"paths": ["a/x.py", "b.py", "c.py"]}, "done")[1])
        self.assertIn("2", piezas.describe_parts("read_file", {"paths": ["a/x.py", "b.py", "c.py"]}, "done")[1])
        self.assertEqual(piezas.describe_parts("browser_nav", {"action": "key", "key": "Escape"}, "done")[1], "Escape")


class Descargas(unittest.TestCase):
    """Una descarga que se corta sigue donde iba: nunca se da por buena a medias."""

    def test_un_corte_no_es_el_final(self):
        import http.server, threading
        from jayth import provision as P
        todo, veces = bytes(range(256)) * 4000, []

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                desde = int((self.headers.get("Range") or "bytes=0-")[6:-1])
                veces.append(desde)
                self.send_response(206 if desde else 200)
                self.send_header("Content-Length", str(len(todo) - desde))
                self.end_headers()
                self.wfile.write(todo[desde:desde + (300000 if len(veces) == 1 else len(todo))])     # la primera se corta
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        dest, antes = os.path.join(carpeta(), "paquete.bin"), P.time.sleep
        P.time.sleep = lambda s: antes(min(s, 0.01))
        self.addCleanup(setattr, P.time, "sleep", antes)
        P.download("http://127.0.0.1:%d/paquete.bin" % srv.server_port, dest)                # sin tamaño conocido de antemano
        with open(dest, "rb") as f:
            self.assertEqual(f.read(), todo)
        self.assertEqual(veces, [0, 300000])


class Ventanas(unittest.TestCase):
    """Con la letra más grande, una ventana de tamaño fijo crece lo mismo; la que se mide por su texto, no crece dos veces."""

    def test_crecen_con_la_letra(self):
        from test_magnitude import APP
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout
        from jayth import theme, widgets
        filtro, antes = widgets.ScreenFit(), theme.SCALE[0]
        APP.installEventFilter(filtro)
        self.addCleanup(APP.removeEventFilter, filtro)
        self.addCleanup(theme.SCALE.__setitem__, 0, antes)
        for letra, sale in ((1.0, (300, 200)), (1.3, (390, 260)), (0.9, (300, 200))):
            theme.SCALE[0] = letra
            d = QDialog()
            d.resize(300, 200)
            for _ in range(2):                       # la segunda vez que se enseña ya no crece más
                d.show()
                self.assertEqual((d.width(), d.height()), sale)
                d.hide()
            d.deleteLater()
        theme.SCALE[0] = 1.3
        d = QDialog()
        QVBoxLayout(d).addWidget(QLabel("Un aviso que se mide por su texto"))
        d.show()
        self.assertLessEqual(d.width(), d.sizeHint().width() + 2)
        d.resize(5000, 5000)
        d.hide()
        d.show()
        self.assertLess(d.width(), APP.primaryScreen().availableGeometry().width())
        d.close()


if __name__ == "__main__":
    unittest.main()
