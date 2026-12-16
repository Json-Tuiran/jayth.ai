# Cómo se prepara una respuesta para leerla en voz alta (sin sonido ni motores de voz): casos reales de chats, para que
# un cambio no vuelva a romper la lectura. Cada caso: el texto del chat → lo que debe (o no) decirse.
import os, sys, tempfile, unittest
os.environ.setdefault("JAYTH_HOME", tempfile.mkdtemp(prefix="jayth_lectura_"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jayth import voice as V


def leer(md, lang=None):
    t = V.speakable(md)
    return V.plain(V.spoken(t, lang or V.detect_lang(t, "es")))


class Lectura(unittest.TestCase):
    def test_opciones_con_su_letra_y_pausa(self):
        t = leer("¿Qué prefieres?\nA) Instalar el modelo\n**B) Usar las voces**\n- **C)** Dejarlo\n1. Abre Ajustes")
        for x in ("Opción A. Instalar", "Opción B. Usar", "Opción C. Dejarlo", "1. Abre Ajustes"):
            self.assertIn(x, t)
        self.assertIn("Option A.", leer("Which one?\nA) Keep it", "en"))

    def test_cada_linea_una_frase(self):
        self.assertEqual(leer("Pasos\nprimera cosa\nsegunda cosa"), "Pasos. primera cosa. segunda cosa.")

    def test_codigo_comandos_y_rutas(self):
        t = leer("Ejecuta `git -C D:\\Jayth push` y abre `C:\\Users\\ana\\Mis cosas\\prueba_local`.\n```python\nprint(1)\n```")
        self.assertIn("git push", t)
        self.assertIn("prueba local", t)
        self.assertIn("(bloque de código)", t)
        self.assertNotIn("print", t)
        self.assertIn("la función media", leer("Usa la función `media(numeros)`."))
        self.assertIn("Cambia E por", leer("Cambia `E:` por la letra."))
        self.assertIn("la línea script después de html", leer("Quité la línea `<script>x();</script>` después de `</html>`."))

    def test_archivos_y_webs(self):
        t = leer("Revisa `informe_final.pdf`, voice.py y https://github.com/x/y: listo.")
        self.assertIn("informe final punto pe de efe", t)
        self.assertIn("voice punto pai", t)
        self.assertIn("github.com: listo", t)

    def test_codigos_y_nombres_pegados(self):
        t = leer("Falla con 0x8001010d en el commit b4eeddd017c9 y lanza ErrorNoEncontrado.")
        self.assertNotIn("8001010d", t)
        self.assertNotIn("b4eeddd", t)
        self.assertIn("un código", t)
        self.assertIn("Error No Encontrado", t)
        self.assertIn("Carrera de autos", leer("El texto CARRERA DE AUTOS en neón."))
        self.assertIn("la a pe i de", leer("Usa la API de Google."))       # las siglas cortas, letra a letra

    def test_simbolos_unidades_fechas_abreviaturas(self):
        t = leer("El 80% ocupa 2 GB, p. ej. el 15/12/2026 → listo ✅")
        for x in ("80 por ciento", "2 gigas", "por ejemplo", "15 de diciembre de 2026"):
            self.assertIn(x, t)
        self.assertNotIn("✅", t)
        self.assertNotIn("→", t)

    def test_tablas_por_filas(self):
        t = leer("| Archivo | Tamaño |\n|---|---|\n| a.gguf | 2 GB |")
        self.assertIn("Archivo, Tamaño.", t)
        self.assertIn("a punto ge ge u efe, 2 gigas.", t)

    def test_otro_idioma_en_su_voz(self):
        t = V.spoken(V.speakable("Ejecuta `git push origin main` y pulsa «Download the voice model»."), "es")
        rs = V.runs(t, "es")
        self.assertIn(("git push origin main", "en"), rs)
        self.assertIn(("Download the voice model.", "en"), rs)          # la puntuación va con su tramo, nunca sola
        self.assertTrue(all(any(ch.isalnum() for ch in t) for t, _ in rs))

    def test_sin_signos_dobles_ni_simbolos_sueltos(self):
        t = leer("Lo dejé así: `x = 1`, y luego [nota interna] en Carrera\\imagenes\\.")
        for x in (",,", "[", "]", "\\", "`"):
            self.assertNotIn(x, t)

    def test_trozos_crecen_con_la_velocidad(self):
        u = V.speech_units("Una frase corta. " * 40)
        rapido, lento = V.Chunker(u, 160, 420), V.Chunker(u, 160, 420)
        a, _ = rapido.next(); rapido.measured(1.0, 4.0)                    # genera 4 veces más rápido de lo que se oye
        b, _ = lento.next(); lento.measured(4.0, 4.0)                      # al mismo ritmo
        self.assertGreater(len(rapido.next()[0]), len(a))
        self.assertLessEqual(len(lento.next()[0]), len(b))


if __name__ == "__main__":
    unittest.main(verbosity=1)
