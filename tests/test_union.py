# Lo que cruza de una parte de Jayth a otra: adjuntos, imágenes por acción y ayudas entre el agente y sus herramientas.
import os, sys, zipfile, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_agente import ConModelo, carpeta, escribe      # noqa: E402  (pone el perfil de pruebas)
from jayth import agent as A, core, office, tools as T, lectura      # noqa: E402

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")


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


if __name__ == "__main__":
    unittest.main()
