# Las etiquetas HTML que los modelos mezclan en su Markdown: ni se comen texto en la ventana ni quedan escritas en un documento.
import os, sys, atexit, shutil, tempfile, unittest, zipfile
if "JAYTH_HOME" not in os.environ:
    os.environ["JAYTH_HOME"] = tempfile.mkdtemp(prefix="jayth_etiquetas_")
    atexit.register(shutil.rmtree, os.environ["JAYTH_HOME"], True)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("JAYTH_LANG", "es")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
from jayth import etiquetas as E, lectura, office

APP = QApplication.instance() or QApplication([])
PLAN = "<details>\n<summary>Plan de trabajo</summary>\n\n1. **Investigar**: ver `Facturas/` y seguir\n2. Cruzar\n</details>\n\nSigo"


class Convertir(unittest.TestCase):
    def test_a_markdown(self):
        for md, bien in (
                ("Uno<br>\ndos<br/>tres", "Uno\u2028dos\u2028tres"),
                ("| A |\n|---|\n| m<ul><li>a</li><li>b</li></ul> |", "| A |\n|---|\n| m\u2028• a\u2028• b |"),
                ("<b>Nota:</b>sigue, <i>x</i>", "**Nota:** sigue, *x*"),
                ("H<sub>2</sub>O y x<sup>2</sup>", "H₂O y x²"),
                ("<kbd>Ctrl</kbd>", "`Ctrl`"),
                ('Mira <a href="https://jayth.ai">la web</a> ya', "Mira [la web](https://jayth.ai) ya"),
                ("<table>\n<tr><th>A</th><th>B</th></tr>\n\n<tr><td>1</td><td>x | y</td></tr>\n</table>", "| A | B |\n|---|---|\n| 1 | x \\| y |"),
                ("<ol><li>a<ul><li>a1</li></ul></li><li>b</li></ol>", "1. a\n   - a1\n2. b"),
                (PLAN, "**Plan de trabajo**\n\n1. **Investigar**: ver `Facturas/` y seguir\n2. Cruzar\n\nSigo"),
                ("AT&amp;T y &lt;b&gt;", "AT&T y <b>"), ("<code>&lt;b&gt;</code> negrita", "`<b>` negrita"),
                ("| a &#124;&#124; b | o |\n|---|---|", "| a \\|\\| b | o |\n|---|---|"),
                ("<strong><span style='color:red'>Ojo</span></strong> ya", "**Ojo** ya"), ("<b>Uno<br>Dos</b>", "**Uno**\u2028**Dos**"), ("<b><i>muy</i></b> bien", "***muy*** bien"),
                ("Texto uno<br>\n\n---\nsigue", "Texto uno\n\n---\nsigue"), ("Lista:<br>\n\n2. a\n3. b", "Lista:\n\n2. a\n3. b"), ("<ul>\n<li>\nUno\n</li>\n<li>\nDos\n</li>\n</ul>", "- Uno\n\n- Dos"),
                ('<table><caption>Ventas</caption><tr><th>P</th><th>N</th><th>T</th></tr><tr><td colspan="2">Total</td><td>10</td></tr></table>', "**Ventas**\n\n| P | N | T |\n|---|---|---|\n| Total |  | 10 |"),
                ("<details>\n<summary>Pla", "Pla")):
            self.assertEqual(E.to_md(md).strip("\n"), bien, md)

    def test_cada_linea_en_la_suya_y_lo_cortado_a_lo_ancho_junto(self):
        """«**Hotel Sol**» y debajo «Hola, te confirmamos…» salían en el mismo renglón del Word (panadería, 1-1-2027)."""
        p = lambda md: [b[1].replace("\u2028", "/") for b in office.parse(md) if b[0] == "p"]
        self.assertEqual(["**Hotel Sol**/Hola, te confirmamos tu pedido para mañana a las seis y media de la mañana:", "Total: 68.000./*¡Feliz cumpleaños!*"],
                         p("**Hotel Sol**\nHola, te confirmamos tu pedido para mañana a las seis y media de la mañana:\n- 2 panes\nTotal: 68.000.\n*¡Feliz cumpleaños!*"))
        self.assertEqual(["Atentamente,/Marta Ruiz/Gerente"], p("Atentamente,\nMarta Ruiz\nGerente"))
        largo = "Este es un párrafo largo que alguien ha cortado a lo ancho en setenta y\ndos columnas, como hacen los editores de texto, y que tiene que salir en\nun solo párrafo, sin saltos en medio."
        self.assertEqual([largo.replace("\n", " ")], p(largo))
        self.assertEqual(["uno/dos//tres"], p("uno  \ndos<br><br>tres"))

    def test_lo_que_no_es_formato_ni_lo_que_va_como_codigo_no_cambia(self):
        for md in ("Si a < b y c > d", "List<String> n; Vector<Map<String, Integer>> v;", "Usa la etiqueta <form> o <div> para eso",
                   "foto_<i>.png", "Optional<S> y Caja<B>", "si a <b y c> d", "El token <s> marca el inicio y </s> el final", "Usa <details> y <summary> para plegar",
                   "Correo <ana@ejemplo.com> y <https://jayth.ai>", "```html\n<div>a<br>b</div>\n```", "Escribe `<br>` o ``a`<b>`` y ya",
                   "Código:\n\n    a<br>b\n    c\n\nfin", "https://x.com/?a=1&copy=2", "<!-- salto de página -->"):
            self.assertEqual(E.to_md(md), md)


class EnLaVentana(unittest.TestCase):
    def ver(self, md):
        from jayth.widgets import TextView
        t = TextView(md, "md")
        self.addCleanup(t.deleteLater)
        return t.toPlainText()

    def test_no_desaparece_texto(self):
        for md, bien in (("Uno<br>dos y `tres` cuatro", "Uno\ndos y tres cuatro"), ("List<String> nombres = `x` y", "List<String> nombres = x y"),
                         ("foto_<i>.png y Optional<S>", "foto_<i>.png y Optional<S>"), ("El token <s> marca y </s> acaba", "El token <s> marca y </s> acaba"), ("Empieza con <!DOCTYPE html> y <?php", "Empieza con <!DOCTYPE html> y <?php"),
                         ("Cambia <nombre> por el tuyo y `listo`", "Cambia <nombre> por el tuyo y listo"),
                         (PLAN, "Plan de trabajo\nInvestigar: ver Facturas/ y seguir\nCruzar\nSigo")):
            self.assertEqual(self.ver(md), bien)
        self.assertEqual(self.ver("| A | B |\n|---|---|\n| x<br>y | `k` z |").split(), ["A", "B", "x", "y", "k", "z"])


    def test_las_vinetas_van_por_nivel(self):
        from PySide6.QtGui import QTextListFormat as L
        from jayth.widgets import TextView
        t = TextView("* uno\n* dos\n    * tres\n\ntexto\n\n1. a\n2. b\n\n+ x", "md")
        self.addCleanup(t.deleteLater)
        b, got = t.document().begin(), {}
        while b.isValid():
            if b.textList() is not None:
                got[b.text()] = b.textList().format().style()
            b = b.next()
        self.assertEqual(got, {"uno": L.ListDisc, "dos": L.ListDisc, "tres": L.ListCircle, "a": L.ListDecimal, "b": L.ListDecimal, "x": L.ListDisc})


class EnLosDocumentos(unittest.TestCase):
    def test_saltos_y_etiquetas(self):
        md = "Calle 1  \nBogotá\n\nUno<br>dos <b>tres</b>\n\n| A | B |\n|---|---|\n| **x<br>y** | 45.000 |\n\nantes ~~diez~~ doce\n"
        d = tempfile.mkdtemp(prefix="jayth_etiquetas_")
        self.addCleanup(shutil.rmtree, d, True)
        for ext, escribe in (("docx", office.write_docx), ("pptx", office.write_pptx), ("pdf", office.write_pdf), ("xlsx", office.write_xlsx)):
            p = os.path.join(d, "a." + ext)
            escribe(p, md)
            t = lectura.read_document(p)
            self.assertNotRegex(t, r"<br>|<b>|\u2028|~~|\*\*", ext)
            if ext != "xlsx":
                self.assertIn("Calle 1\nBogotá", t, ext)
                self.assertIn("Uno\ndos tres", t, ext)
        with zipfile.ZipFile(os.path.join(d, "a.xlsx")) as z:
            self.assertIn(">x\ny<", z.read("xl/worksheets/sheet1.xml").decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
