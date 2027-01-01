# Cuentas con tablas (query_tables), los renglones de cada documento (review_files) y el código de Python metido en la terminal.
# Sin pantalla, sin internet y sin modelos.
import datetime, os, re, sys, json, time, atexit, shutil, tempfile, threading, unittest, zipfile
from unittest import mock
if not os.environ.get("JAYTH_HOME"):
    os.environ["JAYTH_HOME"] = tempfile.mkdtemp(prefix="jayth_tablas_")
    atexit.register(shutil.rmtree, os.environ["JAYTH_HOME"], True)
os.environ.setdefault("JAYTH_LANG", "es")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jayth import tablas as TB, revision as R, office, osys, tools as T      # noqa: E402

PRECIOS = [["Producto", "Precio por unidad"], ["Pan francés", 900], ["Pandebono", 2200], ["Empanada de pollo", 3500]]
RECETAS = [["Producto", "harina (g)", "queso (g)", "pollo (g)", "sal (g)"], ["Pan francés", 70, 0, 0, 1.3], ["Pandebono", 0, 55, 0, 0], ["Empanada de pollo", 0, 0, 35, 0]]
INVENTARIO = [["Ingrediente", "Cantidad", "Unidad"], ["Harina", 5000, "g"], ["queso", 1000, "g"], ["pollo", 9000, "g"], ["sal", 500, "g"]]
PEDIDO = [["Archivo", "Producto", "Cantidad"], ["a.txt", "pan frances", 100], ["a.txt", "Pandebono", 45], ["b.txt", "Empanada de pollo", 25], ["b.txt", "Empanada de carne", 25], ["c.txt", "Pan francés", 7]]


class ConCarpeta(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ws, True)
        self.ctx = T.Ctx(self.ws, threading.Event(), self.ws)
        for name, rows in (("Precios", PRECIOS), ("Recetas", RECETAS), ("Inventario", INVENTARIO), ("Pedido", PEDIDO)):
            office.write_sheets(self.at(name + ".xlsx"), [("Hoja1", rows)])

    def at(self, name):
        return os.path.join(self.ws, name)

    def write(self, name, text, enc="utf-8"):
        with open(self.at(name), "w", encoding=enc, newline="") as f:
            f.write(text)

    def db(self):
        b = TB.Base()
        self.addCleanup(b.close)
        return b

    def call(self, **a):
        return T.query_tables(a, self.ctx)

    def rows(self, name):
        return {s: rows for s, rows in TB.grids(self.at(name))}


def de_otro_programa(path, *rows):
    """Un Excel que no ha escrito Jayth: el suyo, firmado por otro programa. (openpyxl no está en todos los equipos donde se prueba)"""
    office.write_sheets(path, [("Sheet", [list(r) for r in rows])])
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    parts["docProps/app.xml"] = b'<?xml version="1.0"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>Otro</Application></Properties>'
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in parts.items():
            z.writestr(n, b)


class Leer(ConCarpeta):
    def test_cada_hoja_es_una_tabla_con_nombres_faciles(self):
        b = self.db()
        b.load(self.at("Precios.xlsx"))
        self.assertEqual(b.tables["precios"]["cols"], ["producto", "precio_por_unidad"])
        self.assertEqual(b.ask("SELECT precio_por_unidad FROM precios WHERE producto = 'PAN FRANCES'")[1], [[900]])
        self.assertEqual(b.title("precio_por_unidad"), "Precio por unidad")

    def test_una_tabla_ancha_se_pone_a_lo_largo(self):
        b = self.db()
        b.load(self.at("Recetas.xlsx"))
        self.assertEqual(b.ask("SELECT columna, unidad, valor FROM recetas_filas WHERE producto = 'Pandebono' AND valor > 0")[1], [["queso", "g", 55]])
        self.assertIn("harina", b.tables["recetas"]["cols"])       # sin la unidad en el nombre

    def test_titulo_encima_y_totales_debajo(self):
        office.write_sheets(self.at("v.xlsx"), [("Ventas", [["Informe de ventas"], ["Cliente", "Importe"], ["Ana", 10], ["Luis", 5], ["TOTAL", 15]])])
        b = self.db()
        b.load(self.at("v.xlsx"))
        self.assertEqual(b.ask("SELECT SUM(importe) AS t FROM v")[1], [[15]])
        self.assertIn("totales", b.notes[0])

    def test_csv_con_importes_escritos_a_la_espanola(self):
        self.write("g.csv", "Fecha;Concepto;Importe;Código\r\n2026-01-05;Luz;$ 45.000;007\r\n2026-02-05;Agua;$ 1.250.500;012\r\n", "cp1252")
        b = self.db()
        b.load(self.at("g.csv"))
        self.assertEqual(b.ask("SELECT SUM(importe) AS t, MIN(codigo) AS c FROM g")[1], [[1295500, "007"]])
        self.assertEqual(b.ask("SELECT month(fecha) AS mes, importe FROM g ORDER BY mes DESC")[1], [[2, 1250500], [1, 45000]])

    def test_dos_hojas_y_una_que_se_llama_como_una_orden(self):
        office.write_sheets(self.at("libro.xlsx"), [("Clientes", [["Group", "n"], ["x", 1]]), ("Hoja2", [["a", "b"], ["y", 2]])])
        b = self.db()
        self.assertEqual(b.load(self.at("libro.xlsx")), ["clientes", "libro_hoja2"])
        self.assertEqual(b.tables["clientes"]["cols"][0], "group_")

    def test_lo_que_no_es_una_tabla(self):
        self.write("x.txt", "hola")
        self.assertRaises(TB.Bad, TB.grids, self.at("x.txt"))


class Consultas(ConCarpeta):
    def base(self):
        b = self.db()
        for n in ("Precios", "Recetas", "Inventario", "Pedido"):
            b.load(self.at(n + ".xlsx"))
        return b

    def test_solo_se_puede_leer(self):
        b = self.base()
        for q in ("DROP TABLE precios", "DELETE FROM precios", "SELECT load_extension('x')", "ATTACH 'x.db' AS y", "SELECT 1; SELECT 2", "WITH a AS (SELECT 1) DELETE FROM precios",
                  "SELECT * FROM pragma_database_list"):
            with self.assertRaises(TB.Bad, msg=q):
                b.ask(q)
        self.assertEqual(b.ask("SELECT COUNT(*) AS n FROM precios")[1], [[3]])

    def test_una_consulta_sin_fin_se_corta(self):
        b = self.base()
        self.assertRaises(TB.Bad, b.ask, "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT x FROM c")
        b.seconds = 0.2
        t = time.time()
        with self.assertRaisesRegex(TB.Bad, "tarda demasiado"):
            b.ask("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT MAX(x) FROM c")
        self.assertLess(time.time() - t, 10)

    def test_acentos_en_la_consulta(self):
        b = self.base()
        b.add("Producción", ["Producto", "Cantidad"], [["Pan", 2]])
        h, r = b.ask("SELECT Cantidad AS Unión FROM Producción WHERE producto LIKE 'PÁN%'")
        self.assertEqual((h, r), (["Unión"], [[2]]))

    def test_avisa_de_lo_que_se_perderia_al_cruzar(self):
        b = self.base()
        self.assertEqual([(a, d, g) for a, _, d, _, g in b.orphans(["pedido", "precios"])], [("pedido", "precios", ["Empanada de carne"])])
        used = b.used("SELECT 1 FROM pedido p JOIN recetas_filas r ON r.producto = p.producto")
        self.assertIn(("pedido", "recetas"), [(a, d) for a, _, d, _, _ in b.orphans(used)])

    def test_sin_colas_de_decimales(self):
        self.assertEqual(TB._round(0.1 + 0.2), 0.3)
        self.assertEqual(TB._round(3810.0000000001), 3810)


class Herramienta(ConCarpeta):
    QS = [{"sheet": "Producción", "sql": "SELECT producto, SUM(cantidad) AS unidades FROM pedido WHERE archivo NOT IN ('c.txt') GROUP BY producto"},
          {"sheet": "Falta comprar", "sql": "SELECT r.columna AS ingrediente, SUM(p.unidades * r.valor) - i.cantidad AS falta, i.unidad FROM produccion p JOIN recetas_filas r ON r.producto = p.producto "
                                            "JOIN inventario i ON i.ingrediente = r.columna GROUP BY r.columna HAVING falta > 0"}]
    FILES = ["Pedido.xlsx", "Precios.xlsx", "Recetas.xlsx", "Inventario.xlsx"]

    def test_sin_consultas_dice_que_hay(self):
        got = self.call(files=self.FILES)
        self.assertIn("recetas_filas(producto, ingrediente, unidad, valor)", got)       # como en el inventario; «columna» sigue valiendo
        self.assertEqual(self.ctx.extras["tablas"], {})

    def test_varias_hojas_y_una_usa_la_anterior(self):
        got = self.call(files=self.FILES, queries=self.QS, path="Produccion.xlsx")
        r = self.rows("Produccion.xlsx")
        self.assertEqual(r["Falta comprar"], [["Ingrediente", "Falta", "Unidad"], ["harina", 2000, "g"], ["queso", 1475, "g"]])
        self.assertIn("Empanada de carne", got)
        self.assertRegex(got, r"^Creado el documento Excel .+Produccion\.xlsx \(")
        self.assertIn("exactas", got)

    def test_otra_llamada_anade_hojas_y_corrige_la_que_repite(self):
        self.call(files=self.FILES, queries=self.QS[:1], path="P.xlsx")
        got = self.call(files=["P.xlsx", "Precios.xlsx"], path="P.xlsx", queries=[{"sheet": "Cobro", "sql": "SELECT SUM(p.unidades * r.precio_por_unidad) AS total FROM produccion p JOIN precios r USING (producto)"}])
        self.assertIn("Actualizado", got)
        self.assertEqual(self.rows("P.xlsx")["Cobro"], [["Total"], [90000 + 99000 + 87500]])
        self.call(files=["Pedido.xlsx"], path="P.xlsx", queries=[{"sheet": "Producción", "sql": "SELECT COUNT(*) AS n FROM pedido"}])
        r = self.rows("P.xlsx")
        self.assertEqual(list(r), ["Producción", "Cobro"])
        self.assertEqual(r["Producción"][1], [5])

    def test_no_pisa_los_datos_ni_lo_que_cambio_el_usuario(self):
        with self.assertRaisesRegex(T.ToolError, "path no puede ser uno de los archivos"):
            self.call(files=self.FILES, queries=[dict(self.QS[0], sheet="Hoja1")], path="Pedido.xlsx")
        self.assertEqual(self.rows("Pedido.xlsx"), {"Hoja1": PEDIDO})
        self.call(files=self.FILES, queries=self.QS, path="P.xlsx")
        office.write_sheets(self.at("P.xlsx"), [("Mía", [["a"], ["b"]])])
        with self.assertRaisesRegex(T.ToolError, "ha cambiado"):
            self.call(files=self.FILES, queries=self.QS, path="P.xlsx")
        self.assertEqual(list(self.rows("P.xlsx")), ["Mía"])

    def test_un_error_dice_que_columnas_hay(self):
        with self.assertRaisesRegex(T.ToolError, r"(?s)no such column.*precios\(producto, precio_por_unidad\)"):
            self.call(files=["Precios.xlsx"], queries=[{"sheet": "x", "sql": "SELECT importe FROM precios"}])

    def test_una_columna_a_medio_escribir(self):
        got = self.call(files=["Precios.xlsx"], queries=[{"sheet": "x", "sql": "SELECT producto AS Artículo, precio FROM precios WHERE precio > 0"}])
        self.assertIn("se ha usado «precio_por_unidad»", got)
        self.assertIn("Artículo | Precio por unidad", got)
        db, res, _ = TB.run([self.at("Precios.xlsx")], [("a", "SELECT producto AS precio_x, precio_por_unidad AS precio_y FROM precios"), ("b", "SELECT precio FROM a")])
        db.close()
        self.assertEqual([s for s, _, _ in res], ["a"])                       # puede ser cualquiera de las dos: no se adivina
        self.assertIn("no such column", db.failed[0][1])

    def test_el_unico_precio_de_la_tabla_con_otro_nombre(self):
        pide = lambda *qs: TB.run([self.at("Pedido.xlsx"), self.at("Precios.xlsx")], [("t%d" % i, q) for i, q in enumerate(qs)])
        cuenta = "SELECT p.archivo, SUM(p.cantidad * r.%s) AS total FROM pedido p JOIN precios r ON p.producto = r.producto GROUP BY p.archivo"
        db, res, _ = pide(cuenta % "precio_por_unidad", cuenta % "precio_unitario", cuenta % "unit_price", "SELECT producto, precio_unitario AS pu FROM precios")
        db.close()
        self.assertEqual(([], res[0][2], res[0][2]), (db.failed, res[1][2], res[2][2]))
        self.assertIn("No hay ninguna columna «r.precio_unitario»: se ha usado «r.precio_por_unidad».", db.notes)
        db, res, _ = pide(cuenta % "precio_caja", cuenta % "precio_de_compra", "SELECT producto, precio_por_unidad AS precio_a, 2 * precio_por_unidad AS precio_b FROM precios", "SELECT precio_unitario FROM t2")
        db.close()
        self.assertEqual(["t0", "t1", "t3"], [f[0] for f in db.failed])         # otra cosa, o hay dos: no se adivina

    def test_una_columna_con_el_alias_de_otra_tabla(self):
        got = self.call(files=["Pedido.xlsx", "Precios.xlsx"], queries=[{"sheet": "x", "sql": "SELECT p.archivo, SUM(pr.cantidad * p.precio) AS total FROM pedido p JOIN precios pr ON p.producto = pr.producto GROUP BY p.archivo"}])
        self.assertIn("No hay ninguna columna «pr.cantidad»: se ha usado «p.cantidad».", got)
        self.assertIn("se ha usado «pr.precio_por_unidad»", got)
        bien = self.call(files=["Pedido.xlsx", "Precios.xlsx"], queries=[{"sheet": "x", "sql": "SELECT p.archivo, SUM(p.cantidad * pr.precio_por_unidad) AS total FROM pedido p JOIN precios pr ON p.producto = pr.producto GROUP BY p.archivo"}])
        self.assertEqual(got[got.index("x: "):], bien[bien.index("x: "):])
        self.assertNotIn("ojo", got)                            # lo de después se mira en la consulta corregida

    def test_los_ingredientes_estan_en_la_tabla_a_lo_largo(self):
        pide = lambda sql: self.call(files=["Pedido.xlsx", "Recetas.xlsx", "Inventario.xlsx"], queries=[{"sheet": "x", "sql": sql}])
        bien = pide("SELECT r.ingrediente, SUM(r.valor * p.cantidad) AS n FROM pedido p JOIN recetas_filas r ON p.producto = r.producto GROUP BY r.ingrediente")
        for sql in ("SELECT r.ingrediente, SUM(r.cantidad * p.cantidad) AS n FROM pedido p JOIN recetas r ON p.producto = r.producto GROUP BY r.ingrediente",
                    "SELECT recetas.ingrediente, SUM(recetas.cantidad_necesaria * p.cantidad) AS n FROM pedido p JOIN recetas ON p.producto = recetas.producto GROUP BY recetas.ingrediente",
                    "SELECT ingrediente, SUM(valor * p.cantidad) AS n FROM pedido p, recetas r WHERE p.producto = r.producto GROUP BY ingrediente",
                    "SELECT r.ingrediente, SUM(r.cantidad * p.cantidad) AS n FROM pedido p JOIN recetas_filas r ON p.producto = r.producto GROUP BY r.ingrediente"):
            got = pide(sql)
            self.assertEqual(got[got.index("x: "):], bien[bien.index("x: "):], sql)
            if "recetas_filas" not in sql:
                self.assertIn("En recetas cada uno es una columna: se ha usado recetas_filas", got)
        got = pide("SELECT r.ingrediente, SUM(r.cantidad) AS n FROM pedido p JOIN recetas r ON p.producto = r.producto GROUP BY r.ingrediente")
        self.assertIn("«r.valor» es lo de una sola unidad: he multiplicado por «p.cantidad»", got)
        self.assertEqual(got[got.index("x: "):], bien[bien.index("x: "):])
        with self.assertRaisesRegex(T.ToolError, "no such column: r.gramos"):                # no se sabe qué quería
            pide("SELECT SUM(r.gramos * p.cantidad) FROM pedido p JOIN recetas r ON p.producto = r.producto")

    def test_las_hojas_van_en_el_excel_que_pide(self):
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "Crea Produccion.xlsx con lo que hay que hacer y el total según Precios.xlsx. Crea también Respuestas.docx."}
        pide = lambda sheet, sql, path=None: self.call(files=["Pedido.xlsx", "Precios.xlsx"], queries=[{"sheet": sheet, "sql": sql}], **({"path": path} if path else {}))
        got = pide("Unidades", "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto", "Temporal.xlsx")
        self.assertIn('El usuario pide Produccion.xlsx: en la próxima llamada pon path="Produccion.xlsx" y todas las hojas que quiere quedarán en él. Las que ya tienes hechas se pasan sin copiarlas a mano, con una consulta por hoja: SELECT * FROM unidades.', got)
        got = pide("Hacer", "SELECT * FROM unidades", "Produccion.xlsx")
        self.assertNotIn("El usuario pide", got)
        self.assertEqual(self.rows("Produccion.xlsx")["Hacer"], self.rows("Temporal.xlsx")["Unidades"])
        self.assertIn("ha quedado aparte, en Otra.xlsx", pide("Más", "SELECT * FROM unidades", "Otra.xlsx"))
        self.assertNotIn("El usuario pide", pide("Más", "SELECT * FROM unidades", "Otra.xlsx"))         # ya se le ha dicho: no se insiste
        self.ctx.extras.pop("ask")
        self.assertNotIn("El usuario pide", pide("Más", "SELECT * FROM pedido"))
        pedido = lambda t: T._asked_book(t, "", set(), self.ctx)
        for t in ("Crea un Excel llamado Plan.xlsx con todo.", "Suma los pedidos y guárdalo en Plan.xlsx", "Usa Precios.xlsx y haz Plan.xlsx", "Save it as Plan.xlsx", "Erstelle Plan.xlsx mit allem", "Crie o Plan.xlsx", "Fais-moi Plan.xlsx", "生成 Plan.xlsx"):
            self.assertEqual(pedido(t), "Plan.xlsx", t)
        for t in ("Calcula el total según Tarifas.xlsx", "¿Cuánto suman los de Tarifas.xlsx?", "Crea la cuenta según Tarifas.xlsx", "Compara con Tarifas.xlsx y dime", "Create the total using Tarifas.xlsx"):
            self.assertEqual(pedido(t), "", t)
        self.assertEqual(pedido("Crea «Producción mañana.xlsx» con todo"), "Producción mañana.xlsx")
        self.assertEqual(pedido("Por favor crea Producción mañana.xlsx con todo"), "Producción mañana.xlsx")
        for dice, es in (("Crea Cuentas por pagar.xlsx con las facturas pendientes", "Cuentas por pagar.xlsx"), ("Hazme un Excel llamado Ventas de mayo.xlsx", "Ventas de mayo.xlsx"),
                         ("Create Sales report.xlsx from Orders.xlsx", "Sales report.xlsx"), ("Crea Produccion.xlsx con el total según Lista de precios.xlsx", "Produccion.xlsx"),
                         ("Compara Pagos del banco.xlsx con las facturas", ""), ("Guárdalo en Ingresos y gastos.xlsx", "Ingresos y gastos.xlsx"),
                         ("Guarda en Documentos el informe Ventas.xlsx", "Ventas.xlsx")):
            self.assertEqual(pedido(dice), es, dice)
        self.assertEqual(T._asked_book("Crea Producción mañana.xlsx", self.at("Producción mañana.xlsx"), set(), self.ctx), "")
        self.assertEqual(T._asked_book("Crea Plan.xlsx según Precios.xlsx", self.at("Temporal_Precios.xlsx"), set(), self.ctx), "Plan.xlsx")
        # la única hoja se llama como el archivo: no hay ninguna que copiar, y la cuenta se da igual
        self.write("Ventas.csv", "cliente;importe\nAna;100\nLuis;50\n")
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "Suma Ventas.csv y crea Resumen9.xlsx"}
        self.assertIn("150", self.call(files=["Ventas.csv"], queries=[{"sheet": "Ventas", "sql": "SELECT SUM(importe) AS total FROM ventas"}]))

    def test_un_excel_copiado_a_mano_avisa_de_lo_que_falta(self):
        self.call(files=["Pedido.xlsx", "Precios.xlsx"], path="Cuentas.xlsx", queries=[{"sheet": "Unidades", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto"},
                                                                                     {"sheet": "Más caros", "sql": "SELECT producto, precio FROM precios WHERE precio > 1000"}])
        filas = self.rows("Cuentas.xlsx")["Unidades"]
        tabla = "## Hacer\n| Producto | Unidades |\n|---|---|\n" + "\n".join("| %s | %s |" % (a, b) for a, b in filas[1:])
        got = T.create_document({"path": "Plan.xlsx", "content": tabla}, self.ctx)
        self.assertIn("No están en él estas hojas que ya calculaste: «Más caros».", got)
        self.assertIn('query_tables {"files": ["Cuentas.xlsx"], "path": "Plan.xlsx", "queries": [{"sheet": "Más caros", "sql": "SELECT * FROM mas_caros"}]}', got)
        self.call(**json.loads(got[got.index("query_tables {") + 13:got.index("]}.") + 2]))               # tal cual: se añade y lo que había se queda
        hojas = self.rows("Plan.xlsx")
        self.assertEqual(list(hojas), ["Hacer", "Más caros"])
        self.assertEqual(hojas["Hacer"][1:], filas[1:])
        self.assertEqual(hojas["Más caros"], self.rows("Cuentas.xlsx")["Más caros"])
        self.assertNotIn("No están en él", T.create_document({"path": "Otro.xlsx", "content": tabla + "\n\n## Caros\n| Producto | Precio |\n|---|---|\n" + "\n".join(
            "| %s | %s |" % (a, b) for a, b in hojas["Más caros"][1:])}, self.ctx))

    def test_un_excel_hecho_a_mano_no_estropea_lo_siguiente(self):
        T.create_document({"path": "Notas.xlsx", "content": "| Nombre | 2025 | 2026 |\n|---|---|---|\n| Ana | 1 | 2 |\n| Luis | 3 |  |"}, self.ctx)
        self.assertIn("150", self.call(files=["Pedido.xlsx"], queries=[{"sheet": "x", "sql": "SELECT SUM(cantidad) - 52 AS n FROM pedido"}]))        # (filas cortas y cabeceras que son años)
        T.create_document({"path": "Formulas.xlsx", "content": "| Producto | Cantidad | Precio | Total |\n|---|---|---|---|\n| Pan | 2 | 900 | =B2*C2 |"}, self.ctx)
        self.call(files=["Pedido.xlsx"], path="Formulas.xlsx", queries=[{"sheet": "x", "sql": "SELECT * FROM pedido"}])
        with zipfile.ZipFile(self.at("Formulas.xlsx")) as z:                     # la hoja que ya estaba se queda tal cual, con su fórmula
            self.assertIn("<f>B2*C2</f>", z.read("xl/worksheets/sheet1.xml").decode("utf-8"))
        self.assertEqual(list(self.rows("Formulas.xlsx"))[1:], ["x"])
        self.assertIn("fórmulas que nadie ha calculado", self.call(files=["Formulas.xlsx"], queries=[{"sheet": "t", "sql": "SELECT producto, total FROM formulas_hoja1"}]))
        self.assertIn("152", self.call(files=[], queries=[{"sheet": "s", "sql": "SELECT SUM(cantidad) - 50 AS n FROM x"}]))
        self.call(files=["Pedido.xlsx"], path="Cuentas.xlsx", queries=[{"sheet": "Totales", "sql": "SELECT producto, cantidad * 2 AS doble FROM pedido"}])
        self.assertIn('se han perdido las hojas que ya tenía calculadas: «Totales». Vuelve a crearlas con query_tables y path="Cuentas.xlsx"',
                      T.create_document({"path": "Cuentas.xlsx", "content": "| Nota |\n|---|\n| Revisar |"}, self.ctx))

    def test_un_nombre_que_pone_la_propia_consulta(self):
        self.write("v.csv", "producto;cantidad;precio;fecha\nPan;10;500;2026-12-01\n")
        hace = lambda q: self.call(files=["v.csv"], queries=[{"sheet": "x", "sql": q}])
        self.assertIn("Pan | 5000 | 950", hace("SELECT producto, cantidad*precio AS precio_total, precio_total*0.19 AS iva FROM v"))       # daba 95: usaba «precio»
        self.assertIn("5000 | 1.67", hace("SELECT cantidad*precio AS t, ROUND(t/3000, 2) AS u FROM v WHERE t > 3"))
        for q in ("SELECT precio_total FROM v", "SELECT fecha_entrega FROM v"):
            with self.assertRaisesRegex(T.ToolError, "no such column"):
                hace(q)

    def test_no_pide_multiplicar_lo_que_ya_es_un_total(self):
        self.write("meses.csv", "producto;enero;febrero;marzo;abril\nPan francés;10;20;30;40\nPandebono;1;2;3;4\n")
        self.write("stock.csv", "producto;cantidad\nPan francés;5\nPandebono;6\n")
        self.assertNotIn("una sola unidad", self.call(files=["meses.csv", "stock.csv"], queries=[{"sheet": "x", "sql": "SELECT v.producto, SUM(v.valor) AS n FROM meses_filas v JOIN stock i ON v.producto = i.producto GROUP BY v.producto"}]))
        self.write("compras.csv", "producto;proveedor;coste\nPan francés;A;100\nPan francés;B;200\n")
        self.assertNotIn("una sola unidad", self.call(files=["compras.csv", "Pedido.xlsx"], queries=[{"sheet": "x", "sql": "SELECT c.producto, SUM(c.coste) AS n FROM compras c JOIN pedido p ON c.producto = p.producto GROUP BY c.producto"}]))

    def test_la_herramienta_es_la_que_es(self):
        self.assertIs(T.TOOLS["query_tables"]["fn"], T.query_tables)
        self.assertIs(T.TOOLS["review_files"]["fn"], T.review_files)

    def test_no_adivina_si_la_columna_ya_se_usa(self):
        with self.assertRaisesRegex(T.ToolError, "no such column: pr.cantidad"):
            self.call(files=["Pedido.xlsx", "Precios.xlsx"], queries=[{"sheet": "x", "sql": "SELECT SUM(pr.cantidad * p.cantidad) AS n FROM pedido p JOIN precios pr ON p.producto = pr.producto"}])

    def test_falta_multiplicar_por_las_unidades(self):
        pide = lambda sql: self.call(files=["Pedido.xlsx", "Precios.xlsx", "Recetas.xlsx", "Inventario.xlsx"], queries=[{"sheet": "Pan", "sql": "SELECT producto, SUM(cantidad) AS cantidad_total FROM pedido GROUP BY producto"}, {"sheet": "x", "sql": sql}])
        got = pide("SELECT rf.columna AS ingrediente, SUM(rf.valor) AS hace_falta FROM recetas_filas AS rf JOIN pan AS pp ON rf.producto = pp.producto JOIN inventario AS i ON rf.columna = i.ingrediente GROUP BY rf.columna HAVING SUM(rf.valor) > i.cantidad")
        self.assertIn("Fíjate: en «x», «rf.valor» es lo de una sola unidad: he multiplicado por «pp.cantidad_total», que dice cuántas son; he añadido «Falta»: lo que hace falta menos lo que hay.", got)
        self.assertIn("harina | 7490 | 2490 | g\nqueso | 2475 | 1475 | g", got)
        self.assertIn("«precio_por_unidad» es lo de una sola unidad: he multiplicado por «pedido.cantidad»", pide("SELECT archivo, SUM(precio_por_unidad) AS total FROM pedido JOIN precios ON pedido.producto = precios.producto GROUP BY archivo"))
        for bien in ("SELECT rf.ingrediente, SUM(rf.valor * pp.cantidad_total) AS n FROM recetas_filas rf JOIN pan pp ON rf.producto = pp.producto GROUP BY rf.ingrediente",
                     "SELECT SUM(precio_por_unidad) AS n FROM precios", "SELECT p.archivo, SUM(p.cantidad) AS n FROM pedido p JOIN precios pr ON p.producto = pr.producto GROUP BY p.archivo",
                     "SELECT p.archivo, SUM(p.cantidad * pr.precio_por_unidad) AS n FROM pedido p JOIN precios pr ON p.producto = pr.producto GROUP BY p.archivo"):
            self.assertNotIn("una sola unidad", pide(bien), bien)

    def test_el_total_por_cliente_se_llama_asi(self):
        for columna, hoja in (("Nombre Cliente", "Total por cliente"), ("Nombre del cliente", "Total por cliente"), ("Cliente", "Total por cliente"), ("Producto", "Total por producto"), ("Nombre", "Total por nombre")):
            self.assertEqual(hoja, TB._total_of(columna))

    def test_contar_renglones_no_son_unidades(self):
        """SUM(1) AS Unidades_a_Hacer: salieron 3 croissants en vez de 90 (panadería, 1-1-2027)."""
        pide = lambda sql: self.call(files=["Pedido.xlsx"], queries=[{"sheet": "x", "sql": sql}])
        for mal in ("SUM(1) AS Unidades_a_Hacer", "COUNT(*) AS unidades", "COUNT(producto) AS cantidad"):
            self.assertIn("cuenta renglones, no unidades: cuántas son lo dice «cantidad» de pedido. Repítela con SUM(cantidad).", pide("SELECT producto, %s FROM pedido GROUP BY producto" % mal), mal)
        for bien in ("SUM(cantidad) AS unidades", "COUNT(*) AS veces", "COUNT(*) AS cantidad_de_pedidos", "COUNT(DISTINCT archivo) AS pedidos"):
            self.assertNotIn("cuenta renglones", pide("SELECT producto, %s FROM pedido GROUP BY producto" % bien), bien)

    def test_un_archivo_no_es_una_tabla(self):
        office.write_sheets(self.at("Mis pedidos.xlsx"), [("Pan", [["a", "n"], ["x", 1], ["y", 2]]), ("Citas", [["a", "b"], ["x", "z"], ["y", "z"]])])
        with self.assertRaisesRegex(T.ToolError, "«mis_pedidos» es el archivo; sus tablas son pan, citas"):
            self.call(files=["Mis pedidos.xlsx"], queries=[{"sheet": "t", "sql": "SELECT SUM(n) FROM pan JOIN mis_pedidos ON pan.a = mis_pedidos.a"}])

    def test_si_una_falla_las_demas_se_quedan(self):
        mala = {"sheet": "Cobro", "sql": "SELECT SUM(x.importe) FROM produccion p"}
        got = self.call(files=self.FILES, queries=self.QS[:1] + [mala, {"sheet": "Resumen", "sql": "SELECT * FROM cobro"}], path="P.xlsx")
        self.assertRegex(got, r"(?s)NO HAN SALIDO 2 de 3:\n- «Cobro»: .*no such column: x\.importe.*«Resumen»: usa «cobro».*solo esas consultas")
        self.assertNotIn("exactas", got)
        self.assertEqual(list(self.rows("P.xlsx")), ["Producción"])
        got = self.call(files=self.FILES, queries=[{"sheet": "Cobro", "sql": "SELECT SUM(unidades) AS total FROM produccion"}], path="P.xlsx")
        self.assertIn("exactas", got)
        self.assertEqual(list(self.rows("P.xlsx")), ["Producción", "Cobro"])
        with self.assertRaisesRegex(T.ToolError, "Cobro"):                    # ninguna salió: es un fallo
            self.call(files=self.FILES, queries=[mala], path="Q.xlsx")
        self.assertFalse(os.path.exists(self.at("Q.xlsx")))

    def test_un_texto_nunca_es_una_formula(self):
        office.write_sheets(self.at("m.xlsx"), [("Hoja1", [["nombre", "n"], [("t", "=1+1"), 1], [("t", "@SUM(A1)"), 2]])])
        self.write("m.csv", "nombre,n\n+CMD|calc,1\n-x,2\n")
        self.call(files=["m.csv"], queries=[{"sheet": "m", "sql": "SELECT nombre FROM m"}], path="s.xlsx")
        self.assertEqual(self.rows("s.xlsx")["m"][1:], [["+CMD|calc"], ["-x"]])

    def test_archivo_que_no_existe(self):
        with self.assertRaises(T.ToolError):
            self.call(files=["Nada.xlsx"], queries=self.QS)


class LosQueNoValen(ConCarpeta):
    """Una cuenta sobre pedidos ya revisados: ni sumar el que otro corrige, repite o cancela, ni dejarse los que no dicen nada."""
    CAB = ["Archivo", "Cliente", "Mañana", "Cancelado", "Producto", "Cantidad", "Vigente", "Por comprobar"]
    FILAS = [["a.eml", "Hotel", "sí", None, "Pan", 120, "no: lo corrige b.eml", None], ["b.eml", "Hotel", "sí", "sí", "Pan", 150, "sí", None], ["c.txt", "Bar", "sí", None, "Pan", 30, "sí", None],
             ["d.txt", "Bar", "sí", "no", "Pan", 30, "no: repite c.txt", None], ["e.txt", "Club", "no", None, "Pan", 80, "sí", None], ["f.txt", "Yuli", None, None, "Pan", None, "sí", "no dice cuántos"]]

    def pan(self, sql, valen=True):
        cab, filas = (self.CAB, self.FILAS) if valen else ([c for c in self.CAB if c != "Vigente"], [r[:6] + r[7:] for r in self.FILAS])
        office.write_sheets(self.at("Pedidos.xlsx"), [("Pedidos", [cab] + [[TB.cell(c) for c in r] for r in filas])])
        self.dice = self.call(files=["Pedidos.xlsx"], queries=[{"sheet": "Pan", "sql": sql}], path="r.xlsx")
        return [r[-1] for r in self.rows("r.xlsx")["Pan"][1:]]

    def test_no_cancelado_incluye_a_los_que_no_lo_dicen(self):
        for sql in ("SELECT SUM(cantidad) AS n FROM pedidos WHERE manana = 'sí' AND cancelado = 'no'", "SELECT SUM(cantidad) AS n FROM pedidos WHERE manana = 'sí' AND cancelado IS NULL",
                    "SELECT SUM(cantidad) AS n FROM pedidos WHERE manana = 'sí' AND cancelado <> 'sí'", "SELECT SUM(p.cantidad) AS n FROM pedidos p WHERE p.manana = 'sí' AND COALESCE(p.cancelado, '') <> 'sí'",
                    "SELECT SUM(cantidad) AS n FROM pedidos WHERE manana = 'sí' AND (cancelado IS NULL OR cancelado = 'no')", "SELECT p.producto, SUM(p.cantidad) AS n FROM pedidos p WHERE p.manana = 'sí' AND p.cancelado = 'No' GROUP BY 1"):
            self.assertEqual(self.pan(sql), [180], sql)
            self.assertIn("he cambiado", self.dice)
            self.assertIn("exactas", self.dice)

    def test_quita_los_que_no_valen(self):
        for sql, n in (("SELECT SUM(cantidad) AS n FROM pedidos WHERE manana = 'sí'", [180]), ("SELECT cliente, SUM(cantidad) AS n FROM Pedidos AS x WHERE x.manana = 'sí' GROUP BY cliente ORDER BY 2", [30, 150]),
                       ("SELECT p.cliente, SUM(p.cantidad) AS n FROM pedidos p JOIN (SELECT DISTINCT cliente FROM pedidos) q ON q.cliente = p.cliente WHERE p.manana = 'sí' GROUP BY 1 ORDER BY 2", [30, 150])):
            self.assertEqual(self.pan(sql), n, sql)
            self.assertRegex(self.dice, r"Fíjate: en «Pan», he quitado los que no valen \(a\.eml: lo corrige b\.eml; d\.txt: repite c\.txt\)\.")
            self.assertIn("exactas", self.dice)

    def test_la_correccion_vale_aunque_diga_que_lo_es(self):
        self.FILAS = [r[:3] + [{"a": None, "b": "Corrección", "d": "Repetido"}.get(r[0][0])] + r[4:] for r in self.FILAS]
        self.assertEqual(self.pan("SELECT SUM(cantidad) AS n FROM pedidos WHERE manana = 'sí' AND cancelado != 'Corrección' AND cancelado != 'Cancelado'"), [180])
        self.assertIn("he cambiado «cancelado != 'Corrección'» y «cancelado != 'Cancelado'» por «vigente = 'sí'»", self.dice)
        self.assertEqual(self.pan("SELECT archivo FROM pedidos WHERE cancelado = 'Corrección'"), ["b.eml"])
        self.assertNotRegex(self.dice, "ojo|Fíjate")

    def test_dice_si_cuenta_los_de_otro_dia(self):
        dia = {"e.txt": "2026-12-30", "f.txt": None}
        cab = self.CAB[:2] + ["Para cuándo"] + self.CAB[3:]
        office.write_sheets(self.at("Pedidos.xlsx"), [("Pedidos", [cab] + [[TB.cell(c) for c in r[:2] + [dia.get(r[0], "2026-12-29")] + r[3:]] for r in self.FILAS])])
        def pide(sql):
            return self.call(files=["Pedidos.xlsx"], queries=[{"sheet": "Pan", "sql": sql}], path="r.xlsx")
        got = pide("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'")               # nadie ha dicho que sea de un día: se avisa y ya está
        self.assertIn("Si el usuario solo quiere ese día, añade para_cuando = '2026-12-29'", got)
        self.assertNotIn("repítela", got)
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "Prepara el trabajo de mañana"}
        got = pide("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'")
        self.assertIn("Fíjate: en «Pan», he dejado solo los del 2026-12-29, que es para cuando son casi todos y el encargo es de un día (fuera quedan e.txt).", got)
        self.assertEqual(self.rows("r.xlsx")["Pan"][1], [180])
        for sql in ("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí' AND para_cuando = '2026-12-29'", "SELECT SUM(cantidad) AS n FROM pedidos WHERE archivo NOT IN ('a.eml', 'd.txt', 'e.txt')"):
            got = pide(sql)
            self.assertNotRegex(got, "ojo|Fíjate", sql)
            self.assertEqual(self.rows("r.xlsx")["Pan"][1], [180])
        # una columna de fecha cualquiera: se dice, pero los números valen
        office.write_sheets(self.at("Pedidos.xlsx"), [("Pedidos", [[c if c != "Para cuándo" else "Fecha" for c in cab]] + [[TB.cell(c) for c in r[:2] + [dia.get(r[0], "2026-12-29")] + r[3:]] for r in self.FILAS])])
        got = pide("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'")
        self.assertRegex(got, r"Fíjate: en «Pan», cuenta también los que son para otro día \(e\.txt\).* Si el usuario solo quiere ese día, añade fecha = '2026-12-29'")
        self.assertNotIn("repítela", got)
        # …salvo que sea la de la entrega y el encargo sea de un día
        from jayth import revision as RV
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "Prepara el trabajo de mañana"}
        with mock.patch.object(RV, "recall", return_value={"fields": [{"name": "Fecha", "type": "texto", "ask": "Fecha de entrega"}]}):
            self.assertIn("he dejado solo los del 2026-12-29", pide("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'"))
            self.assertEqual(self.rows("r.xlsx")["Pan"][1], [180])
            self.ctx.extras["ask"]["request"] = lambda: "Suma todo lo pedido"
            self.assertNotIn("repítela", pide("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'"))
        self.ctx.extras.pop("ask")

    def test_el_que_no_dice_su_dia_no_desaparece(self):
        """«para_cuando = '2026-12-29'» se llevaba, sin decirlo, a dos clientes que no decían el día (panadería, 1-1-2027)."""
        for nada in (None, "cuanto antes"):
            self.sin_dia(nada)

    def sin_dia(self, nada):
        dia = {"e.txt": "2026-12-30", "b.eml": nada}
        cab = self.CAB[:2] + ["Para cuándo"] + self.CAB[3:]
        filas = [[TB.cell(c) for c in r[:2] + [dia.get(r[0], "2026-12-29")] + r[3:]] for r in self.FILAS + [["g%d.txt" % k, "Peña %d" % k, "sí", None, "Pan", 10, "sí", None] for k in range(3)]]
        office.write_sheets(self.at("Pedidos.xlsx"), [("Pedidos", [cab] + filas)])
        todos = self.call(files=["Pedidos.xlsx"], queries=[{"sheet": "Pan", "sql": "SELECT archivo, cantidad FROM pedidos WHERE vigente = 'sí' AND archivo <> 'e.txt'"}], path="t.xlsx") and self.rows("t.xlsx")["Pan"][1:]
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "Prepara el trabajo de mañana"}
        got = self.call(files=["Pedidos.xlsx"], queries=[{"sheet": "Pan", "sql": "SELECT archivo, cantidad FROM pedidos WHERE vigente = 'sí'"}, {"sheet": "Suma", "sql": "SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'"}], path="r.xlsx")
        self.ctx.extras.pop("ask")
        self.assertIn("(fuera quedan e.txt; entran b.eml, que no dicen para qué día son: pregúntaselo al usuario)", got)
        self.assertEqual([[sum(r[1] or 0 for r in todos if len(r) > 1)]], self.rows("r.xlsx")["Suma"][1:])
        self.assertIn("b.eml", [r[0] for r in todos])

    def test_no_pide_rehacer_lo_que_sale_de_unas_hojas_que_no_cambian(self):
        self.pan("SELECT 1 AS n FROM pedidos")
        pide = lambda path, *qs: self.call(files=["Pedidos.xlsx"], queries=[{"sheet": s, "sql": q} for s, q in qs], path=path)
        pide("Uno.xlsx", ("Total", "SELECT cliente, SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí' GROUP BY cliente"))
        pide("Dos.xlsx", ("Doble", "SELECT cliente, n * 2 AS doble FROM total"))
        self.assertNotIn("ojo", pide("Uno.xlsx", ("Total", "SELECT * FROM total"), ("Doble", "SELECT * FROM doble")))
        self.assertIn("«Doble» de Dos.xlsx, ojo: sale de lo que acabas de cambiar", pide("Uno.xlsx", ("Total", "SELECT cliente, SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí' AND cliente <> 'Bar' GROUP BY cliente")))

    def test_la_hoja_escrita_con_su_archivo(self):
        """«FROM Pedidos_revisados.Pedido», «FROM Recetas.Producto» y «FROM Pedidos_revisados»: se entiende cuál es, sin otra vuelta."""
        with tempfile.TemporaryDirectory() as d:
            office.write_sheets(os.path.join(d, "Pedidos revisados.xlsx"), [("Revisión", [["Archivo", "Cliente"], ["a.txt", "Ana"], ["b.txt", "Beto"]]),
                                                                            ("Pedido", [["Archivo", "Cliente", "Producto", "Cantidad"], ["a.txt", "Ana", "Pan", 10], ["b.txt", "Beto", "Pan", 5], ["b.txt", "Beto", "Torta", 1]])])
            office.write_sheets(os.path.join(d, "Precios.xlsx"), [("Precios", [["Producto", "Precio"], ["Pan", 2], ["Torta", 30]])])
            fs = [os.path.join(d, x) for x in ("Pedidos revisados.xlsx", "Precios.xlsx")]
            for sql in ("SELECT producto, SUM(cantidad) AS n FROM Pedidos_revisados.Pedido WHERE producto IN (SELECT Producto FROM Precios.Producto) GROUP BY producto",
                        "SELECT producto, SUM(cantidad) AS n FROM Pedidos_revisados GROUP BY producto",
                        "SELECT p.producto, SUM(p.cantidad) AS n FROM Pedidos_revisados.Pedido p JOIN Precios.Precios r ON r.producto = p.producto GROUP BY p.producto"):
                db, out, _ = TB.run(fs, [("Total", sql)])
                db.close()
                self.assertEqual([("Pan", 15), ("Torta", 1)], sorted(map(tuple, out[0][2])), sql)
            with self.assertRaises(TB.Bad):                     # el cliente está en las dos: no se adivina
                TB.run(fs, [("X", "SELECT cliente FROM Pedidos_revisados")])

    def test_las_cuentas_de_costumbre_ya_escritas(self):
        with tempfile.TemporaryDirectory() as d:
            def book(name, sheet, *rows):
                office.write_sheets(os.path.join(d, name), [(sheet, [[("t", c) if isinstance(c, str) else c for c in r] if k else list(r) for k, r in enumerate(rows)])])
                return os.path.join(d, name)
            fs = [book("Pedido.xlsx", "Hoja1", ("Archivo", "Cliente", "Hora", "Dudas", "Producto", "Cantidad", "Vigente"), ("a", "Ana", "8:00", None, "Pan", 10, "sí"), ("b", "Beto", "9:00", None, "Pan", 5, "sí"),
                       ("b", "Beto", "9:00", "¿?", "Torta", 1, "sí"), ("c", "Ana", "8:00", None, "Pan", 99, "no: lo corrige a"), ("d", "Caro", "7:00", None, "Arepa", 3, "sí")),
                  book("Precios.xlsx", "Hoja1", ("Producto", "Precio"), ("Pan", 2), ("Torta", 30)),
                  book("Recetas.xlsx", "Hoja1", ("Producto", "harina (g)", "azúcar (g)", "leche (ml)", "huevos"), ("Pan", 100, 5, 0, 0), ("Torta", 300, 200, 100, 4)),
                  book("Inventario.xlsx", "Hoja1", ("Ingrediente", "Cantidad", "Unidad"), ("harina", 1000, "g"), ("azúcar", 900, "g"), ("leche", 500, "ml"), ("huevos", 3, "unidades"))]
            qs, used = TB.ready_made(fs, "pedido", "producto", "cantidad", "cliente", ["hora", "dudas"], ["vigente = 'sí'"])
            self.assertEqual(["Pedido.xlsx", "Precios.xlsx", "Recetas.xlsx", "Inventario.xlsx"], [os.path.basename(p) for p in used])
            db, out, notes = TB.run(fs, qs)
            db.close()
            got = {s: [tuple(r) for r in rows] for s, _, rows in out}
            self.assertEqual([("Pan", 15), ("Torta", 1)], sorted(got["Total por producto"]))       # la arepa no está en la lista: se pregunta, no se hace
            self.assertEqual([("Ana", 20), ("Beto", 40)], sorted(got["Total por cliente"]))
            self.assertEqual({("harina", 1800, 1000, 800, "g"), ("huevos", 4, 3, 1, "unidades")}, set(got["Falta"]))
            self.assertEqual(4, len(got["Detalle"]))
            self.assertNotIn("dudas", qs[1][1])
            self.assertFalse([n for n in notes if n.startswith("En «")], notes)
            # sin recetas, del almacén salen las mismas cosas que se piden; y sin nada que cruzar, solo lo suyo
            stock = book("Existencias.xlsx", "Hoja1", ("Producto", "Unidades"), ("Pan", 12), ("Torta", 4), ("Arepa", 9))
            qs, _ = TB.ready_made([fs[0], stock], "pedido", "producto", "cantidad", "cliente", [], ["vigente = 'sí'"])
            db, out, _ = TB.run([fs[0], stock], qs)
            db.close()
            self.assertEqual([("Pan", 15, 12, 3)], [tuple(r) for s, _, rows in out if s == "Falta" for r in rows])
            self.assertEqual(([], []), TB.ready_made([fs[1]], "pedido", "producto", "cantidad"))

    def test_los_de_otro_dia_dichos_con_un_si_o_un_no(self):
        """«Válido: ¿es para el martes 29?» lo contestaba bien, y al sumar se olvidaba de mirarlo."""
        from jayth import revision as RV
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "Prepara el trabajo de mañana, martes 29"}
        self.addCleanup(self.ctx.extras.pop, "ask", None)
        campo = {"name": "Mañana", "type": "si_no", "ask": "¿El pedido es para el martes 29 de diciembre?"}
        fuera = "Fíjate: en «Pan», he dejado solo los del encargo, que son los que tienen «manana» = 'sí', como casi todos (fuera quedan e.txt)."
        with mock.patch.object(RV, "recall", return_value={"fields": [campo]}):
            for sql in ("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'", "SELECT SUM(p.cantidad) AS n FROM pedidos p WHERE p.vigente = 'sí' AND NOT (p.archivo = 'f.txt' AND p.producto = 'Pan')"):
                self.assertEqual(self.pan(sql), [180], sql)
                self.assertIn(fuera, self.dice)
                self.assertNotIn("repítela", self.dice)
            self.assertEqual(self.pan("SELECT cliente, cantidad FROM pedidos WHERE vigente = 'sí' AND cantidad > 0"), [150, 30])      # también en una lista, que no diría cuáles son de otro día
            self.assertIn(fuera, self.dice)
            for sql, n in (("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí' AND manana = 'sí'", [180]), ("SELECT cliente, manana, cantidad FROM pedidos WHERE vigente = 'sí' AND cantidad > 0", [150, 30, 80]),
                           ("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí' AND manana = 'no'", [80]), ("SELECT SUM(cantidad) AS n FROM pedidos WHERE archivo = 'e.txt'", [80])):
                self.assertEqual(self.pan(sql), n, sql)               # si la mira, sabe lo que hace
                self.assertNotIn("he dejado solo", self.dice)
            self.FILAS = [[*r[:2], {"sí": "no", "no": "sí"}.get(r[2]), *r[3:]] for r in self.FILAS]      # «¿es para otro día?»: al revés
            self.assertEqual(self.pan("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'"), [180])
            self.assertIn("«manana» = 'no'", self.dice)
            self.ctx.extras["ask"]["request"] = lambda: "Suma todo lo pedido"
            self.assertEqual(self.pan("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'"), [260])
        self.ctx.extras["ask"]["request"] = lambda: "Prepara el trabajo de mañana"
        with mock.patch.object(RV, "recall", return_value={"fields": [{"name": "Mañana", "type": "si_no", "ask": "¿Pagó ya?"}, {"name": "Cancelado", "type": "si_no", "ask": "¿Lleva gluten?"}]}):
            self.assertEqual(self.pan("SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí'", ), [180])      # (el nombre ya lo dice)
        self.assertFalse(RV.is_flag({"name": "Lleva gluten", "type": "si_no", "ask": "¿Lleva gluten?"}))
        self.assertFalse(RV.is_flag({"name": "Pagado", "type": "si_no", "ask": "¿Está pagado?"}))

    def test_los_que_no_dicen_para_cuando_son(self):
        cab, filas = self.CAB[:2] + ["Para cuándo"] + self.CAB[3:], [list(r) for r in self.FILAS]
        f = next(r for r in filas if r[0] == "f.txt")
        f[5], f[7] = 40, None                                               # ahora sí dice cuántos, pero no para qué día
        for r in filas:
            r[2] = None if r[0] == "f.txt" else "2026-12-29"
        office.write_sheets(self.at("Pedidos.xlsx"), [("Pedidos", [cab] + [[TB.cell(c) for c in r] for r in filas])])
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "Prepara el trabajo de mañana"}
        self.addCleanup(self.ctx.extras.pop, "ask", None)
        got = self.call(files=["Pedidos.xlsx"], queries=[{"sheet": "Pan", "sql": "SELECT SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí' AND para_cuando = '2026-12-29'"}])
        self.assertIn("no entran f.txt, que no dicen para qué día son: pregúntaselo al usuario", got)

    def test_uno_sin_cantidad_se_pregunta(self):
        self.pan("SELECT cliente, SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí' GROUP BY cliente")
        self.assertIn("Fíjate: en «Pan», Yuli sale sin «n» porque su documento no lo dice: no lo cuentes y pregúntaselo al usuario.", self.dice)
        self.assertIn("exactas", self.dice)

    def test_si_pide_los_cancelados_se_los_da(self):
        self.assertEqual(self.pan("SELECT COUNT(*) AS n FROM pedidos WHERE cancelado = 'sí'"), [1])
        self.assertNotRegex(self.dice, "ojo|Fíjate")

    def test_avisa_si_cuenta_uno_que_no_vale(self):
        self.pan("SELECT SUM(b.cantidad) AS n FROM (SELECT 1 AS uno) a, pedidos b WHERE b.manana = 'sí'")       # escrita así no se sabe corregir
        self.assertRegex(self.dice, r"En «Pan», ojo: cuenta documentos que no valen \(a\.eml: lo corrige b\.eml; d\.txt: repite c\.txt\)\. Añade vigente = 'sí'")
        self.assertIn("Repite «Pan»", self.dice)
        self.assertNotIn("330", self.dice)                                      # ni se le enseña
        db, res, _ = TB.run([self.at("Pedidos.xlsx")], [("Pan", "SELECT SUM(b.cantidad) AS n FROM (SELECT 1 AS uno) a, pedidos b"), ("Doble", "SELECT n * 2 AS d FROM pan")])
        db.close()
        self.assertEqual(db.wrong, {"Pan", "Doble"})                            # ni lo que sale de ella

    def test_si_esta_bien_no_dice_nada(self):
        for sql, n in (("SELECT SUM(cantidad) AS n FROM pedidos WHERE manana = 'sí' AND vigente = 'sí'", [180]), ("SELECT SUM(cantidad) AS n FROM pedidos WHERE archivo IN ('b.eml', 'c.txt')", [180]),
                       ("SELECT archivo, vigente FROM pedidos WHERE vigente <> 'sí'", ["no: lo corrige b.eml", "no: repite c.txt"]), ("SELECT archivo FROM pedidos WHERE por_comprobar <> ''", ["f.txt"]),
                       ("SELECT SUM(cantidad) AS n FROM pedidos WHERE manana = 'no'", [80]),
                       ("SELECT cliente, cancelado, SUM(cantidad) AS n FROM pedidos WHERE vigente = 'sí' AND manana = 'sí' GROUP BY 1, 2 ORDER BY 3", [30, 150])):
            self.assertEqual(self.pan(sql), n, sql)
            self.assertNotRegex(self.dice, "ojo|Fíjate", sql)

    def test_sin_saber_cuales_valen_solo_lo_dice(self):
        self.assertEqual(self.pan("SELECT SUM(cantidad) AS n FROM pedidos WHERE cancelado = 'no'", False), [30])
        self.assertRegex(self.dice, r"Fíjate: en «Pan», con «cancelado = 'no'» no entran a\.eml, c\.txt, e\.txt, que tienen «cancelado» en blanco")
        self.assertIn("exactas", self.dice)


CAMPOS = [{"name": "Cliente", "type": "texto", "ask": "quién"}, {"name": "Pedido", "type": "filas", "ask": "qué pide", "columns": [{"name": "Producto", "type": "texto", "options_from": "Precios.xlsx"}, {"name": "Cantidad", "type": "numero"}]}]


class Renglones(ConCarpeta):
    def setUp(self):
        super().setUp()
        self.fs = R.fields(CAMPOS)
        self.fs[1]["columns"][0]["options"] = R.options(self.at("Precios.xlsx"), "Producto")

    def one(self, text, *rows):
        d, b = R.check_all(self.fs, {"cliente": {"cita": "Colegio Los Almendros", "valor": "Colegio Los Almendros"},
                                     "pedido": [{"cita": c, "producto": p, "cantidad": n} for c, p, n in rows]}, R.Doc("Colegio Los Almendros\n\n" + text))
        return [i["cells"] for i in d["pedido"]["items"]], b.get("pedido", ""), d

    def test_un_renglon_por_producto_con_el_nombre_de_la_lista(self):
        got, bad, d = self.one("Necesitamos 90 empanadas de pollo y 45 pandebonos para el 29 de diciembre a las 9:15.", ("90 empanadas de pollo", "Empanada de pollo", 90), ("45 pandebonos", "Pandebono", 45))
        self.assertEqual((got, bad), ([{"producto": "Empanada de pollo", "cantidad": 90}, {"producto": "Pandebono", "cantidad": 45}], ""))
        self.assertEqual(R.show(self.fs[1], d["pedido"]), "90 × Empanada de pollo · 45 × Pandebono")

    def test_se_nota_el_que_se_ha_dejado(self):
        self.assertIn("45 pandebonos", self.one("Necesitamos 90 empanadas de pollo y 45 pandebonos.", ("90 empanadas de pollo", "Empanada de pollo", 90))[1])

    def test_lo_que_no_esta_en_la_lista_no_se_cambia_por_otro(self):
        got, bad, _ = self.one("Quiero 25 empanadas de carne.", ("25 empanadas de carne", R.OTHER, 25))
        self.assertEqual(got, [{"producto": "Empanadas de carne", "cantidad": 25}])
        self.assertIn("Precios.xlsx", bad)
        self.assertIn("¿es Empanada de pollo?", self.one("Quiero 25 empanadas de carne.", ("25 empanadas de carne", "Empanada de pollo", 25))[1])

    def test_el_mismo_dos_veces_y_el_otro_ninguna(self):
        texto = "Quiero 25 empanadas de pollo y 25 empanadas de carne."
        for orden in ((0, 1), (1, 0)):
            filas = [("25 empanadas de pollo", "Empanada de pollo", 25), ("25 empanadas de carne", "Empanada de pollo", 25)]
            got, bad, _ = self.one(texto, *[filas[i] for i in orden])
            self.assertEqual((len(got), "«empanadas de carne»: ¿es Empanada de pollo?" in bad), (2, True), orden)

    def test_cantidades_con_letra(self):
        self.assertEqual(self.one("Mándame una empanada de pollo.", ("una empanada de pollo", "Empanada de pollo", 1))[1], "")
        self.assertEqual(self.one("Mándame dos docenas de pandebonos.", ("dos docenas de pandebonos", "Pandebono", 24))[1], "")
        self.assertNotEqual(self.one("Mándame los pandebonos de siempre.", ("los pandebonos de siempre", "Pandebono", 30))[1], "")

    def test_el_esquema_ata_los_nombres(self):
        p = R.schema(self.fs)["properties"]["pedido"]["items"]["properties"]
        self.assertEqual(p["producto"]["enum"], ["Pan francés", "Pandebono", "Empanada de pollo", R.OTHER])

    def test_como_mande_las_columnas_el_modelo(self):
        f = R.fields([{"name": "Pedido", "type": "filas", "ask": "x", "columns": ["Producto (texto)", "Cantidad"]}])[0]
        self.assertEqual([(c["key"], c["type"]) for c in f["columns"]], [("producto", "texto"), ("cantidad", "numero")])
        self.assertEqual(R.fields([{"name": "Pedido", "type": "filas", "ask": "x"}])[0]["type"], "lista")

    def test_de_los_documentos_a_la_cuenta(self):
        os.makedirs(self.at("Pedidos"))
        self.write("Pedidos/1.txt", "Soy Ana. Quiero 90 empanadas de pollo y 45 pandebonos.")
        self.write("Pedidos/2.txt", "Soy Luis. ¿Me hacen un pedido de los de siempre?")

        def ask(msgs, schema=None):
            t = msgs[1]["content"]
            if "Ana" in t:
                return json.dumps({"cliente": {"cita": "Soy Ana", "valor": "Ana"}, "pedido": [{"cita": "90 empanadas de pollo", "producto": "Empanada de pollo", "cantidad": 90}, {"cita": "45 pandebonos", "producto": "Pandebono", "cantidad": 45}]})
            return json.dumps({"cliente": {"cita": "", "valor": "no consta"}, "pedido": []})
        self.ctx.extras["ask"] = {"fn": ask, "chars": lambda n: 9000, "model": "m", "workers": 1}
        got = T.review_files({"files": ["Pedidos"], "fields": CAMPOS, "path": "r.xlsx"}, self.ctx)
        self.assertIn("2.txt: «Soy Luis", got)
        self.assertIn("query_tables", got)
        self.assertEqual(self.rows("r.xlsx")["Pedido"][1:], [["1.txt", "Ana", "Empanada de pollo", 90], ["1.txt", "Ana", "Pandebono", 45]])
        self.call(files=["r.xlsx", "Precios.xlsx"], path="c.xlsx", queries=[{"sheet": "Cobro", "sql": "SELECT p.cliente, SUM(p.cantidad * r.precio_por_unidad) AS total FROM pedido p JOIN precios r ON r.producto = p.producto GROUP BY p.archivo"}])
        self.assertEqual(self.rows("c.xlsx")["Cobro"], [["Cliente", "Total"], ["Ana", 90 * 3500 + 45 * 2200]])


class LoQueParecíaBuenoYNo(ConCarpeta):
    """Cifras falsas que parecían buenas, y consultas buenas que no se hacían (revisión del 31-12-2026)."""
    def hoja(self, name, *rows):
        os.makedirs(os.path.dirname(self.at(name)), exist_ok=True)
        office.write_sheets(self.at(name), [("Hoja1", [list(r) for r in rows])])
        return self.at(name)

    def sale(self, sql, *files):
        db, out, notes = TB.run([self.at(f) for f in files], [("x", sql)])
        self.addCleanup(db.close)
        self.assertFalse(db.failed)
        return out[0][2], " ".join(notes), out

    def test_la_fecha_en_una_condicion_no_es_lo_que_se_suma(self):
        self.hoja("v.xlsx", ("Cliente", "Fecha", "Entrega", "Estado", "Importe"), ("Ana", ("d", "2026-01-05"), ("d", "2026-01-08"), "Pagado", 100), ("Ana", ("d", "2026-02-05"), ("d", "2026-02-06"), "Cancelado", 50),
                  ("Luis", ("d", "2026-01-09"), ("d", "2026-01-19"), "", 30))
        for sql, bien in (("SUM(CASE WHEN strftime('%Y-%m', fecha) = '2026-01' THEN importe ELSE 0 END)", 130), ("SUM(CASE WHEN COALESCE(estado, '') <> 'Cancelado' THEN importe ELSE 0 END)", 130),
                          ("ROUND(AVG(DATEDIFF(entrega, fecha)), 2)", 4.67)):
            self.assertEqual([[bien]], self.sale("SELECT %s AS t FROM v" % sql, "v.xlsx")[0], sql)
        for mal in ("SUM(fecha)", "SUM(COALESCE(estado, 0))", "SUM(CASE WHEN importe > 1 THEN estado END)"):
            with self.assertRaises(TB.Bad):
                TB.run([self.at("v.xlsx")], [("x", "SELECT %s AS t FROM v" % mal)])

    def test_un_precio_que_ya_es_el_total_no_se_multiplica(self):
        self.hoja("Socios.xlsx", ("Socio", "Plan", "Cantidad de visitas"), ("Ana", "Oro", 3), ("Luis", "Oro", 8), ("Eva", "Plata", 2))
        self.hoja("Tarifas.xlsx", ("Plan", "Precio mensual"), ("Oro", 50), ("Plata", 30))
        self.assertEqual([[130]], self.sale("SELECT SUM(t.precio_mensual) AS t FROM socios s JOIN tarifas t ON t.plan = s.plan", "Socios.xlsx", "Tarifas.xlsx")[0])
        self.hoja("Precios_obra.xlsx", ("Partida", "Precio total"), ("Muro", 1000), ("Suelo", 500))
        self.hoja("Mediciones.xlsx", ("Partida", "Cantidad"), ("Muro", 10), ("Suelo", 5))
        self.assertEqual([[1500]], self.sale("SELECT SUM(p.precio_total) AS t FROM precios_obra p JOIN mediciones m ON m.partida = p.partida", "Precios_obra.xlsx", "Mediciones.xlsx")[0])

    def test_dos_archivos_que_se_llaman_igual(self):
        self.hoja("enero/ventas.xlsx", ("Cliente", "Importe"), ("Ana", 100), ("Luis", 1))
        self.hoja("febrero/ventas.xlsx", ("Cliente", "Importe"), ("Ana", 700), ("Luis", 79))
        suma = lambda t: {"sheet": t, "sql": "SELECT SUM(importe) AS t FROM " + t}
        self.assertIn("febrero/ventas.xlsx", self.call(files=["enero/ventas.xlsx", "febrero/ventas.xlsx"]))
        self.call(files=["enero/ventas.xlsx", "febrero/ventas.xlsx"], queries=[suma("ventas_2")])
        for orden in (("ventas", "ventas_2"), ("ventas_2", "ventas")):
            got = self.call(files=["Precios.xlsx"], queries=[suma(t) | {"sheet": "de_" + t} for t in orden])
            self.assertRegex(got, r"(?s)de_ventas: 1 filas\nt\n101" if orden[0] == "ventas" else r"(?s)de_ventas_2: 1 filas\nt\n779")
            self.assertTrue("101" in got and "779" in got, got)

    def test_un_producto_que_se_llama_total(self):
        self.hoja("Aceites.xlsx", ("Producto", "Unidades", "Precio"), ("Shell Helix", 1, 45), ("Total Quartz", 1, 48), ("Castrol", 2, 50))
        self.assertEqual([[4]], self.sale("SELECT SUM(unidades) AS n FROM aceites", "Aceites.xlsx")[0])
        self.hoja("Meses.xlsx", ("Concepto", "Unidades", "Importe"), ("Luz", 1, 45), ("Agua", 2, 50), ("Total enero", 3, 95), ("Gas", 5, 20), ("Total febrero", 5, 20))
        self.assertEqual([[115]], self.sale("SELECT SUM(importe) AS n FROM meses", "Meses.xlsx")[0])

    def test_lo_que_va_entre_comillas_no_se_cambia(self):
        self.hoja("Ven.xlsx", ("Cliente", "Precio por unidad", "Nota"), ("Ana", 10, "precio especial de enero"), ("Luis", 20, "nada"))
        self.assertEqual([["Luis", 20]], self.sale("SELECT cliente, precio FROM ven WHERE nota NOT LIKE '%precio especial%'", "Ven.xlsx")[0])
        self.assertEqual([["Ana", 10]], self.sale("SELECT cliente, precio FROM ven WHERE nota LIKE '%precio%'", "Ven.xlsx")[0])

    def test_el_total_de_la_factura_en_cada_linea(self):
        self.hoja("Lineas.xlsx", ("Cliente", "Factura", "Producto", "Total"), ("Ana", "F1", "Pan", 100), ("Ana", "F1", "Torta", 100), ("Ana", "F2", "Pan", 50), ("Luis", "F3", "Pan", 70), ("Luis", "F3", "Bollo", 70))
        self.assertEqual(1, len(self.sale("SELECT cliente, factura, producto, total FROM lineas", "Lineas.xlsx")[2]))
        self.hoja("Renglones.xlsx", ("Cliente", "Producto", "Total"), ("Ana", "Pan", 100), ("Ana", "Torta", 40), ("Luis", "Pan", 70), ("Luis", "Bollo", 5))
        self.assertEqual([["Ana", 140], ["Luis", 75]], sorted(self.sale("SELECT cliente, producto, total FROM renglones", "Renglones.xlsx")[2][1][2]))

    def test_palma_no_es_las_palmas(self):
        self.assertFalse(TB.same("Palma", "Las Palmas"))
        self.assertTrue(TB.same("los panes franceses", "Pan francés") and TB.same("Coruña", "La Coruña") and TB.same("Galletas de Avena", "galleta avena"))

    def test_escribir_en_un_excel_que_ya_estaba(self):
        total = lambda s: [{"sheet": s, "sql": "SELECT producto, cantidad FROM pedido WHERE cantidad > 20"}]
        otro = lambda pide: T.Ctx(self.ws, threading.Event(), self.ws, extras={"ask": {"fn": None, "request": lambda: pide}})
        T.create_document({"path": "Resumen.xlsx", "content": "## Notas\n\n| Concepto | IVA |\n|---|---|\n| Pan | 21 % |"}, self.ctx)
        antes = zipfile.ZipFile(self.at("Resumen.xlsx")).read("xl/worksheets/sheet1.xml")
        T.query_tables({"files": ["Pedido.xlsx"], "path": "Resumen.xlsx", "queries": total("Muchos")}, otro("ponme también los que piden muchos"))      # otro mensaje: se añade
        self.assertEqual(["Notas", "Muchos"], list(self.rows("Resumen.xlsx")))
        self.assertEqual(antes, zipfile.ZipFile(self.at("Resumen.xlsx")).read("xl/worksheets/sheet1.xml"))                                             # con su formato: 21 % no pasa a 0,21
        dice = T.query_tables({"files": ["Pedido.xlsx"], "path": "Resumen", "queries": total("Nuevo")}, otro("Crea Resumen.xlsx con lo que más se pide"))     # lo pide de nuevo: de cero, y lo dice
        self.assertEqual(["Nuevo"], list(self.rows("Resumen.xlsx")))
        self.assertIn("ya no tiene las hojas de antes («Notas», «Muchos»)", dice)
        self.assertEqual(self.at("Resumen.xlsx"), T.written_to("query_tables", self.at("Resumen")))                                                   # y Deshacer guarda el de verdad
        for k, dicho in enumerate(("Apunta lo de hace dos semanas en Resumen.xlsx", "Haz el total de febrero y ponlo en Resumen.xlsx", "Pon los créditos en Resumen.xlsx", "Make the February total and put it in Resumen.xlsx")):
            T.query_tables({"files": ["Pedido.xlsx"], "path": "Resumen.xlsx", "queries": total("H%d" % k)}, otro(dicho))
            self.assertEqual(["Nuevo"] + ["H%d" % x for x in range(k + 1)], list(self.rows("Resumen.xlsx")), dicho)                                    # ninguna de estas pide tirar lo que había
        for dicho in ("Prepara el archivo Resumen.xlsx", "Haz Resumen.xlsx de nuevo", "Create the workbook Resumen.xlsx", "Resumen.xlsxを作成して"):
            T.query_tables({"files": ["Pedido.xlsx"], "path": "Resumen.xlsx", "queries": total("Solo")}, otro(dicho))
            self.assertEqual(["Solo"], list(self.rows("Resumen.xlsx")), dicho)
        de_otro_programa(self.at("Mio.xlsx"), ["mío"])
        for hace in (lambda: T.query_tables({"files": ["Pedido.xlsx"], "path": "Mio.xlsx", "queries": total("x")}, otro("Crea Mio.xlsx")), lambda: T.review_files({"files": ["Pedido.xlsx"], "path": "Mio.xlsx", "fields": ["a"]}, otro("x"))):
            with self.assertRaisesRegex(T.ToolError, "no lo ha hecho Jayth.*«Mio 2.xlsx»"):
                hace()


    def test_el_excel_del_usuario_que_toca_un_programa(self):
        """Un programa le añadió una fila y Jayth lo dio por suyo: al añadirle una hoja se llevó por delante las fórmulas y el gráfico."""
        de_otro_programa(self.at("Mio.xlsx"), ["Partida", "Importe"], ["Pintura", 60])
        os.utime(self.at("Mio.xlsx"), (time.time() - 999,) * 2)
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "pon un resumen en los dos"}
        had, t0 = T._books_near(self.ws), time.time() - 0.5
        de_otro_programa(self.at("Mio.xlsx"), ["Partida", "Importe"], ["Pintura", 60], ["Azulejo", 40])
        de_otro_programa(self.at("Suyo.xlsx"), ["Producto", "Cantidad"], ["Pan", 30])
        de_otro_programa(self.at("Formula.xlsx"), ["Producto", "Cantidad"], ["Pan", "=15*2"])
        T.made_note(self.ctx, self.ws, t0, had=had)
        self.assertEqual({"Suyo.xlsx", "Formula.xlsx"}, {os.path.basename(x) for x in self.ctx.extras["de_programa"]})
        q = [{"sheet": "Muchos", "sql": "SELECT producto, cantidad FROM pedido WHERE cantidad > 20"}]
        for suyo in ("Mio.xlsx", "Formula.xlsx"):
            with self.assertRaisesRegex(T.ToolError, "no lo ha hecho Jayth"):
                T.query_tables({"files": ["Pedido.xlsx"], "path": suyo, "queries": q}, self.ctx)
        T.query_tables({"files": ["Pedido.xlsx"], "path": "Suyo.xlsx", "queries": q}, self.ctx)
        self.assertIn("Muchos", self.rows("Suyo.xlsx"))


class CuentasHechasDeOficina(ConCarpeta):
    """Facturas y pagos, cotizaciones de varios proveedores y descuentos por tramos: lo que Jayth le da al modelo, ya escrito y probado."""
    def hoja(self, name, *rows):
        office.write_sheets(self.at(name), [(rows[0], [list(r) for r in rows[1:]])] + [("Citas", [["Archivo", "Dato"], ["a", "b"]])] * ("Archivo" in rows[1]))      # (como la deja la revisión)
        return self.at(name)

    def hace(self, ready):
        db, out, notes = TB.run([self.at(f) for f in ready[1]], ready[0])
        self.addCleanup(db.close)
        self.assertFalse(db.failed)
        return {n: r for n, _, r in out}, " ".join(notes)

    def test_lo_que_queda_por_pagar(self):
        self.hoja("F.xlsx", "Revisión", ("Archivo", "Proveedor", "Número de factura", "Vencimiento", "Total"), ("a.pdf", "Aceros", "AN-1", ("d", "2026-12-20"), 100), ("b.pdf", "Aceros", "AN-2", ("d", "2027-01-08"), 200),
                  ("c.pdf", "Pinturas", "PC-3", ("d", "2027-01-09"), 300), ("d.pdf", "Pinturas", "PC-3", ("d", "2027-01-09"), 300), ("e.pdf", "Pinturas", "PC-9", ("d", "2027-02-09"), 50))
        self.write("Pagos.csv", "Fecha;Referencia;Valor\n01/12/2026;AN-1;100\n02/12/2026;ARR-12;999\n")
        r = TB.unpaid([self.at("F.xlsx"), self.at("Pagos.csv")], "revision", [("Hasta enero", "vencimiento", "", "2027-01-31")])
        out, notes = self.hace(r)
        self.assertEqual([["Aceros", "AN-2", "2027-01-08", 200], ["Pinturas", "PC-3", "2027-01-09", 300], ["Pinturas", "PC-9", "2027-02-09", 50]], out["Pendientes"])
        self.assertEqual({"Aceros": 200, "Pinturas": 350}, dict(out["Total por proveedor"]))
        self.assertEqual(2, len(out["Hasta enero"]))
        self.write("Pagos.csv", "Fecha;Referencia;Valor\n01/12/2026;AN-1;100\n02/12/2026;PC-3;120\n")        # una pagada solo en parte
        out, _ = self.hace(TB.unpaid([self.at("F.xlsx"), self.at("Pagos.csv")], "revision"))
        self.assertEqual([200, 180, 50], [x[-1] for x in out["Pendientes"]])
        self.assertEqual({"Aceros": 200, "Pinturas": 230}, dict(out["Total por proveedor"]))
        self.write("Clientes.csv", "Código;Ciudad\nAN-1;Cali\nAN-2;Bogotá\n")                                # no son pagos: nada que proponer
        self.assertEqual(([], []), TB.unpaid([self.at("F.xlsx"), self.at("Clientes.csv")], "revision"))

    def test_el_proveedor_mas_barato(self):
        cot = [("Archivo", "Proveedor", "Producto", "Unidades por caja", "Precio")] + [("%s.pdf" % p, p, x, u, c) for p, x, u, c in (("Uno", "Lija", 10, 100), ("Uno", "Broca", 1, 30), ("Dos", "Lija", 100, 900), ("Dos", "Broca", 5, 200))]
        self.hoja("C.xlsx", "Productos", *cot)
        self.hoja("Pedido.xlsx", "Pedido", ("Producto", "Unidades"), ("Lija", 50), ("Broca", 10))
        out, notes = self.hace(TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor"))
        self.assertEqual({"Lija": ("Dos", 9), "Broca": ("Uno", 30)}, {a: (b, c) for a, b, c in out["Más barato"]})
        self.assertEqual({"Uno": 800, "Dos": 850}, dict(out["Total por proveedor"]))
        self.assertEqual([[800, 750, 50]], out["Ahorro"])
        self.hoja("C.xlsx", "Productos", *cot[:-1])                         # Dos no vende brocas: su total no se compara, y se ve cuántos vende
        out, _ = self.hace(TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor"))
        self.assertNotIn("Ahorro", out)
        self.assertEqual({("Uno", 2, 800), ("Dos", 1, 450)}, set(map(tuple, out["Total por proveedor"])))
        self.hoja("C.xlsx", "Productos", *[cot[0]] + cot[1:3])              # un solo proveedor: no hay nada que comparar
        self.assertEqual(([], []), TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor"))

    def test_el_empaque_escrito(self):
        for s, n in (("caja x 1000", 1000), ("unidad", 1), ("Paquete de 12 uds de 330 ml", 12), ("24x330ml", 24), ("caja x 1.000 und", 1000), ("docena", 12), ("bulto de 50 kg", None), ("1/2 galón", None), ("caja", None), ("12 x 6", None),
                     ("box of 1,000", 1000), ("Beutel 50 Stück", 50), (30, 30), (None, None)):
            self.assertEqual(n, TB.pack_size(s), s)
        filas = [("Archivo", "Proveedor", "Producto", "Presentación", "Precio"), ("u", "Uno", "Lija", "caja x 10", 100), ("u", "Uno", "Broca", "unidad", 30), ("d", "Dos", "Lija", "caja x 100", 900), ("d", "Dos", "Broca", "bolsa x 5", 200)]
        self.hoja("C.xlsx", "Productos", *filas)
        self.hoja("Pedido.xlsx", "Pedido", ("Producto", "Unidades"), ("Lija", 50), ("Broca", 10))
        out, _ = self.hace(TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor"))
        self.assertEqual([[800, 750, 50]], out["Ahorro"])
        self.hoja("C.xlsx", "Productos", *filas[:-1] + [("d", "Dos", "Broca", "bulto", 200)])       # un empaque que no se entiende: mejor no comparar que comparar mal
        self.assertEqual(([], []), TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor"))

    def test_descuento_por_tramos_y_existencias_en_la_lista(self):
        self.hoja("P.xlsx", "Pedido", ("Archivo", "Cliente", "Producto", "Cantidad"), ("a", "Ana", "Teja", 5), ("a", "Ana", "Cable", 2), ("b", "Luis", "Cable", 1))
        office.write_sheets(self.at("Lista.xlsx"), [("Precios", [["Producto", "Precio", "Existencias"], ["Teja", 300, 4], ["Cable", 100, 90]]), ("Descuentos", [["Desde", "Descuento"], [0, 0], [1000, 0.1]])])
        lista = lambda said: TB.ready_made([self.at("P.xlsx"), self.at("Lista.xlsx")], "pedido", "producto", "cantidad", "cliente", said=said)
        out, _ = self.hace(lista("crea las cotizaciones"))
        self.assertEqual([["Ana", 1700, 0.1, 1530], ["Luis", 100, 0, 100]], out["Total por cliente"])
        self.assertEqual(["Ana", "Teja", 5, 300, 1500], out["Detalle"][0])
        self.assertEqual([["Teja", 5, 4, 1]], out["Falta"])
        self.assertEqual(["Ana", "Teja", 5], self.hace(lista("prepara el trabajo"))[0]["Detalle"][0])
        office.write_sheets(self.at("Lista.xlsx"), [("Precios", [["Producto", "Precio"], ["Teja", 300], ["Cable", 100]]), ("Descuentos", [["Desde (unidades)", "Descuento"], [0, 0], [6, 0.1]])])
        self.sin_total(lista)                                               # por unidades: no es ese caso, y no se inventa
        office.write_sheets(self.at("Lista.xlsx"), [("Precios", [["Producto", "Precio"], ["Teja", 300], ["Cable", 100]]), ("Descuento por volumen", [["Desde", "Descuento"], [0, 0], [6, 0.1]])])
        self.sin_total(lista)                                               # lo dice la hoja, no la columna
        office.write_sheets(self.at("Lista.xlsx"), [("Precios", [["Producto", "Precio"], ["Teja", 300], ["Cable", 100]]), ("Descuentos", [["Desde", "Descuento (%)"], [0, 0], [500, 0.5], [1000, 1]])])
        self.sin_total(lista)                                               # un 1 es el 1 %, no el 100 %: ante la duda, no se aplica

    def sin_total(self, lista):
        say = []
        ready = TB.ready_made([self.at("P.xlsx"), self.at("Lista.xlsx")], "pedido", "producto", "cantidad", "cliente", said="crea las cotizaciones", say=say)
        out, _ = self.hace(ready)
        self.assertNotIn("Total por cliente", out)
        self.assertEqual([["Ana", 7, 1700], ["Luis", 1, 100]], out["Subtotal por cliente"])
        self.assertIn("SIN descuento", " ".join(say))

    def test_lo_que_falta_en_la_misma_unidad(self):
        """4000 g frente a 10 kg no son 3990 de menos, y el tiempo de horno no se compra."""
        self.hoja("P.xlsx", "Pedido", ("Archivo", "Cliente", "Producto", "Cantidad"), ("a", "Ana", "Crema", 20), ("b", "Luis", "Jabón", 10))
        self.hoja("Formulas.xlsx", "Formulas", ("Producto", "Insumo", "Unidad", "Cantidad"), ("Crema", "Aceite", "ml", 150), ("Crema", "Esencia", "ml", 6), ("Crema", "Tiempo", "min", 30), ("Jabón", "Aceite", "ml", 100), ("Jabón", "Cera", "g", 100))
        self.hoja("Inventario.xlsx", "Inventario", ("Insumo", "Hay", "Unidad"), ("Aceite", 10, "litros"), ("Esencia", 0.05, "l"), ("Cera", 2, "kg"))
        ready = lambda say: TB.ready_made([self.at(x) for x in ("P.xlsx", "Formulas.xlsx", "Inventario.xlsx")], "pedido", "producto", "cantidad", "cliente", say=say)
        out, notes = self.hace(ready([]))
        self.assertEqual([["Esencia", 0.12, 0.05, 0.07, "l"]], out["Falta"])
        self.assertEqual("", notes)
        self.hoja("Inventario.xlsx", "Inventario", ("Insumo", "Hay", "Unidad"), ("Aceite", 10, "cajas"), ("Esencia", 0.05, "l"), ("Cera", 2, "kg"))
        say = []
        self.assertNotIn("Falta", dict(ready(say)[0]))                      # ml y cajas no se comparan: se dice
        self.assertIn("no se pueden comparar", " ".join(say))
        self.assertEqual([4, None, 5, 1.5], [TB.in_unit(4000, "gr", "Kilos"), TB.in_unit(1, "g", "ml"), TB.in_unit(5, "", "kg"), TB.in_unit(18, "uds", "docenas")])

    def test_ni_un_numero_cualquiera_es_un_empaque(self):
        """«Cotización 1.docx», «2 días» o «Ref. 1021» no son lo que trae la caja: el precio se dividía entre eso."""
        for s in ("2 días", "3 a 5 días", "24 meses", "Ref. 1021", "talla 38", "docena x 3", "2 docenas", "lote 4", "Norma 60335"):
            self.assertIsNone(TB.pack_size(s), s)
        self.assertEqual([500, 60, 12], [TB.pack_size(s) for s in ("resma 500 hojas", "bote 60 cápsulas", "caja de 12 botellas")])
        cab = ("Archivo", "Proveedor", "Producto", "Entrega", "Precio")
        self.hoja("C.xlsx", "Productos", cab, ("Cot 1.docx", "Uno", "Lija", "5 días", 30), ("Cot 1.docx", "Uno", "Broca", "5 días", 8), ("Cot 2.docx", "Dos", "Lija", "2 días", 40), ("Cot 2.docx", "Dos", "Broca", "2 días", 10))
        self.hoja("Pedido.xlsx", "Pedido", ("Producto", "Unidades"), ("Lija", 10), ("Broca", 20))
        buy = lambda size="": TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor", size=size)
        out, _ = self.hace(buy())
        self.assertEqual({"Uno": 460, "Dos": 600}, dict(out["Total por proveedor"]))
        self.hoja("C.xlsx", "Productos", ("Archivo", "Proveedor", "Producto", "Cantidad", "Precio"), ("1", "Uno", "Lija", 10, 30), ("1", "Uno", "Broca", 20, 8), ("2", "Dos", "Lija", 10, 40), ("2", "Dos", "Broca", 20, 10))
        self.assertEqual(([], []), buy("cantidad"))                          # ¿la que trae el paquete, o la que se le pidió? No se adivina

    def test_dos_presentaciones_y_un_precio_que_falta(self):
        cab, uno = ("Archivo", "Proveedor", "Producto", "Presentación", "Precio"), [("1", "Uno", "Lija", "caja x 100", 10), ("1", "Uno", "Lija", "caja x 50", 6), ("1", "Uno", "Broca", "unidad", 0.5)]
        self.hoja("Pedido.xlsx", "Pedido", ("Producto", "Unidades"), ("Lija", 100), ("Broca", 50))
        buy = lambda *dos: (self.hoja("C.xlsx", "Productos", cab, *uno, *dos), self.hace(TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor"))[0])[1]
        out = buy(("2", "Dos", "Lija", "caja x 100", 11), ("2", "Dos", "Broca", "unidad", 0.6))
        self.assertEqual({"Uno": 35, "Dos": 41}, dict(out["Total por proveedor"]))      # la mejor de las dos cajas, no las dos
        out = buy(("2", "Dos", "Lija", "caja x 100", 11), ("2", "Dos", "Broca", "unidad", None))
        self.assertNotIn("Ahorro", out)                                      # Dos no da precio de la broca: no es más barato
        self.assertEqual({("Uno", 2, 35), ("Dos", 1, 11)}, set(map(tuple, out["Total por proveedor"])))

    def test_lo_que_queda_por_pagar_cuando_no_esta_claro(self):
        cab = ("Archivo", "Proveedor", "Número de factura", "Vencimiento", "Total")
        d = lambda s: ("d", s)
        owed = lambda pagos: (self.write("Pagos.csv", pagos), TB.unpaid([self.at("F.xlsx"), self.at("Pagos.csv")], "revision"))[1]
        self.hoja("F.xlsx", "Revisión", cab, ("a", "Dental", "F-10", d("2027-01-10"), 500), ("b", "Dental", "F-10", None, 500), ("c", "Gas", "G-7", d("2027-01-20"), 60), ("e", "Gas", None, d("2027-01-22"), 30), ("f", "Gas", None, d("2027-01-23"), 40))
        out, notes = self.hace(owed("Factura;Valor\nF-10;200\nG-7;10\n"))    # repetida: lo pagado no cuenta dos veces; y las que no traen número, cada una la suya
        self.assertEqual([("F-10", 300), ("G-7", 50), (None, 30), (None, 40)], [(x[1], x[-1]) for x in out["Pendientes"]])
        self.assertEqual({"Dental": 300, "Gas": 120}, dict(out["Total por proveedor"]))
        out, _ = self.hace(owed("Factura;Valor factura;Valor pagado\nF-10;500;200\nG-7;60;60\n"))
        self.assertEqual({"Dental": 300, "Gas": 70}, dict(out["Total por proveedor"]))
        for no in ("Factura;Valor;Estado\nF-10;500;Rechazado\nG-7;60;Pagado\n", "Factura;Valor\nF10;500\nG-7;60\n", "Factura;Valor;Comisión\nF-10;500;3\nG-7;60;2\n"):
            self.assertEqual(([], []), owed(no), no)
        self.hoja("F.xlsx", "Revisión", cab, ("a", "Dental", "F-10", d("2027-01-10"), 500), ("b", "Lavandería", "F-10", d("2027-01-11"), 90), ("c", "Gas", "G-7", d("2027-01-20"), 60))
        self.assertEqual(([], []), owed("Factura;Valor\nF-10;90\nG-7;60\n"))       # el mismo número en dos proveedores: ¿cuál se pagó?

    def test_sin_avisos_que_no_son_verdad(self):
        self.hoja("F.xlsx", "Revisión", ("Archivo", "Proveedor", "Número de factura", "Total"), *[(str(k), "Taller", "T-%d" % k, 100 * k) for k in range(1, 8)])
        self.write("Pagos.csv", "Factura;Valor\n" + "".join("T-%d;%d\n" % (k, 100 * k) for k in range(1, 6)))
        out, notes = self.hace(TB.unpaid([self.at("F.xlsx"), self.at("Pagos.csv")], "revision"))
        self.assertEqual(["T-6", "T-7"], [x[1] for x in out["Pendientes"]])
        self.assertNotIn("no entran", notes)                                  # las que no están en los pagos son justo las que se piden


class LosQueNoContestan(ConCarpeta):
    """«¿Es para mañana?» y un encargo que no lo dice: la cuenta lista pedía «= 'sí'» y se quedaba fuera sin que nadie lo supiera."""
    def test_se_cuentan_y_se_dicen(self):
        docs = {"1.txt": ("Ana", 2, "sí"), "2.txt": ("Luis", 3, "sí"), "3.txt": ("Eva", 4, "sí"), "4.txt": ("Raúl", 5, "no"), "5.txt": ("Mar", 6, "")}
        os.makedirs(self.at("Encargos"))
        office.write_sheets(self.at("Tarifas.xlsx"), [("Tarifas", [["Producto", "Precio"], ["Ramo de rosas", 20], ["Centro de mesa", 35]])])
        for n, (q, c, v) in docs.items():
            self.write("Encargos/" + n, "Soy %s. Quiero %d ramos de rosas y %d centros de mesa.%s\n" % (q, c, c, {"sí": " Es para mañana.", "no": " Es para otro día.", "": ""}[v]))

        def ask(msgs, schema=None):
            q, c, v = next(docs[k] for k in docs if k in msgs[1]["content"])
            out = {}
            for k, p in schema["properties"].items():
                if p.get("type") == "array":
                    out[k] = [{x: cita % c if x == "cita" else prod if x.startswith("prod") else c for x in p["items"]["properties"]}
                              for cita, prod in (("Quiero %d ramos de rosas", "Ramo de rosas"), ("%d centros de mesa", "Centro de mesa"))]
                elif "cliente" in k:
                    out[k] = {"cita": "Soy " + q, "valor": q}
                else:
                    out[k] = {"cita": {"sí": "Es para mañana", "no": "Es para otro día", "": ""}[v], "valor": v or "no consta"}
            return json.dumps(out)
        dicho = "Prepara los encargos de mañana de la floristería: cuánto hacer y lo que paga cada cliente según Tarifas.xlsx. Crea Mañana.xlsx"
        ctx = T.Ctx(self.ws, threading.Event(), self.ws, extras={"ask": {"fn": ask, "chars": lambda n: 9000, "model": "m", "workers": 1, "request": lambda: dicho}})
        r = T.review_files({"files": ["Encargos"], "path": "rev.xlsx", "fields": [{"name": "Cliente", "type": "texto", "ask": "¿Quién?"}, {"name": "Es para mañana", "type": "si_no", "ask": "¿El encargo es para mañana?"},
                            {"name": "Pedido", "type": "filas", "ask": "¿Qué quiere?", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}]}, ctx)
        self.assertIn("no los cuentes: 4.txt", r)
        self.assertIn("No lo dicen: 5.txt. Entran en la cuenta", r)
        self.assertIn("ya están hechas", r)
        llama = json.JSONDecoder().raw_decode(r[r.index('{"files"', r.index("ya están hechas")):])[0]
        T.query_tables(llama, ctx)
        self.assertEqual({"Ana": 110, "Luis": 165, "Eva": 220, "Mar": 330}, {a: b for a, b in self.rows("Mañana.xlsx")["Total por cliente"][1:]})
        dice = T.query_tables({"files": ["rev.xlsx"], "path": "otra.xlsx", "queries": [{"sheet": "T", "sql": "SELECT producto, SUM(cantidad) AS total FROM pedido WHERE es_para_manana = 'sí' GROUP BY producto"}]}, ctx)
        self.assertIn("no entran 5.txt, que no contestan a «Es para mañana»", dice)      # si escribe él la consulta, también se le dice


class LoQueNoSeDaPorHecho(ConCarpeta):
    """Lo que la tercera revisión encontró: cuentas que salían sin avisar, o que se llevaban por delante lo que había."""

    def libro(self, name, rows, sheet="Hoja"):
        office.write_sheets(self.at(name), [(sheet, rows)] + ([("Citas", [["Archivo", "Dato"], ["a", "b"]])] if rows[0][0] == "Archivo" else []))      # (como las deja la revisión)
        return self.at(name)

    def debe(self, cab, *pagos):
        """{proveedor: lo que se le debe} de tres facturas y ese extracto; None si no se propone nada."""
        f = self.libro("fac.xlsx", [["Archivo", "Proveedor", "Número de factura", "Total"], ["a.pdf", "Aceros", "F-101", 500], ["b.pdf", "Pinturas", "F-102", 300], ["c.pdf", "Maderas", "F-103", 250]], "Revisión")
        ready = TB.unpaid([f, self.libro("banco.xlsx", [cab] + list(pagos))], "revision", [])
        if not ready[0]:
            return None
        db, out, _ = TB.run(ready[1], ready[0])
        db.close()
        return {r[0]: r[-1] for r in out[1][2]}

    def test_cargo_y_abono(self):
        self.assertEqual({"Maderas": 250}, self.debe(["Referencia", "Cargo", "Abono", "Saldo"], ["F-101", 500, None, 4500], ["Venta", None, 900, 5400], ["F-102", 300, None, 5100]))
        self.assertEqual({"Maderas": 250}, self.debe(["Reference", "Withdrawn", "Paid in", "Balance"], ["F-101", 500, None, 4500], ["Sale", None, 900, 5400], ["F-102", 300, None, 5100]))

    def test_una_fecha_no_dice_que_factura_se_pago(self):
        """Sin el número de factura, se cruzaban los pagos por el día: salía una cuenta mal hecha y se daba por exacta."""
        f = self.libro("fac.xlsx", [["Archivo", "Proveedor", "Fecha factura", "Vencimiento", "Total"], ["a.pdf", "Aceros", "2026-12-01", "2026-12-31", 500], ["b.pdf", "Pinturas", "2026-12-04", "2027-01-05", 300]], "Revisión")
        self.assertEqual(([], []), TB.unpaid([f, self.libro("banco.xlsx", [["Fecha", "Descripción", "Referencia", "Valor"], ["2026-12-01", "Pago a proveedor", "F-1", 500], ["2026-12-04", "Arriendo", "ARR-12", 900]])], "revision", []))

    def test_el_mismo_precio_en_las_dos_columnas(self):
        """«Precio unitario» y «Precio» con la misma cifra: la lectura buena es la que da precios parecidos en todos los proveedores."""
        self.libro("Pedido.xlsx", [["Producto", "Unidades"], ["Tornillo", 1000], ["Chazo", 200]], "Pedido")
        def por_unidad(*filas):
            self.libro("C.xlsx", [["Archivo", "Proveedor", "Producto", "Precio unitario", "Presentación", "Precio"]] + [["%d.pdf" % i] + list(r) for i, r in enumerate(filas)], "Productos")
            ready = TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor")
            db, out, _ = TB.run(ready[1], ready[0])
            db.close()
            return {(r[0], r[1]): r[2] for r in out[0][2]}
        copiado = por_unidad(("A", "Tornillo", 38500, "caja x 1000", 38500), ("B", "Tornillo", 20100, "caja x 500", 20100), ("A", "Chazo", 21900, "bolsa x 500", 21900), ("B", "Chazo", 4150, "bolsa x 100", 4150))
        self.assertEqual((38.5, 40.2, 43.8, 41.5), tuple(round(copiado[k], 2) for k in (("A", "Tornillo"), ("B", "Tornillo"), ("A", "Chazo"), ("B", "Chazo"))))
        de_una = por_unidad(("A", "Tornillo", 38.5, "caja x 1000", 38.5), ("B", "Tornillo", 40.2, "caja x 500", 40.2), ("A", "Chazo", 43.8, "bolsa x 500", 43.8), ("B", "Chazo", 41.5, "bolsa x 100", 41.5))
        self.assertEqual((38.5, 40.2), (de_una["A", "Tornillo"], de_una["B", "Tornillo"]))
        solo_una = por_unidad(("A", "Tornillo", 30, "caja x 1000", None), ("B", "Tornillo", 40, "caja x 1000", 40000), ("C", "Tornillo", 45, "caja x 500", 22500), ("B", "Chazo", 12, "bolsa x 500", 6000), ("C", "Chazo", 13, "bolsa x 100", 1300))
        self.assertEqual((30, 40, 45), tuple(solo_una[k, "Tornillo"] for k in "ABC"))      # quien solo dice lo que cuesta una también compite

    def test_si_no_se_sabe_de_que_es_el_precio_no_se_calcula(self):
        """Todos venden la caja de 12 y traen el mismo precio en las dos columnas: dividir era inventárselo."""
        self.libro("Pedido.xlsx", [["Producto", "Unidades"], ["Tornillo", 1000], ["Chazo", 200]], "Pedido")
        self.libro("C.xlsx", [["Archivo", "Proveedor", "Producto", "Empaque", "Precio unitario", "Precio"], ["1.pdf", "A", "Tornillo", "caja x 12", 18000, 18000], ["2.pdf", "B", "Tornillo", "caja x 12", 17500, 17500],
                              ["1.pdf", "A", "Chazo", "caja x 12", 900, 900], ["2.pdf", "B", "Chazo", "caja x 12", 950, 950]], "Productos")
        say = []
        self.assertEqual(([], []), TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor", say=say))
        self.assertIn("no se sabe si es lo que cuesta una unidad", " ".join(say))

    def test_el_precio_de_la_caja_en_la_columna_de_la_unidad(self):
        """Quien solo da el unitario y pone el de la caja: salía 1.000 veces más caro, o un producto a 22.000 la unidad, sin decir nada."""
        self.libro("Pedido.xlsx", [["Producto", "Unidades"], ["Tornillo", 1000], ["Chazo", 200], ["Broca", 5]], "Pedido")

        def compara(*filas):
            self.libro("C.xlsx", [["Archivo", "Proveedor", "Producto", "Precio unitario", "Empaque", "Precio"]] + [["%d.pdf" % i] + list(f) for i, f in enumerate(filas)], "Productos")
            say = []
            good, used = TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor", say=say)
            if not good:
                return None, " ".join(say)
            db, out, _ = TB.run(used, good)
            db.close()
            return {tuple(r[:2]): r[2] for r in out[0][2]}, " ".join(say)
        base = [("A", "Tornillo", 38.5, "caja x 1000", 38500), ("A", "Chazo", 43, "bolsa x 500", 21500), ("B", "Chazo", 44, "bolsa x 500", 22000), ("A", "Broca", 900, "caja x 1", 900)]
        for empaque in ("caja x 1000", None):                       # el triple que los demás: o es el de la caja o hay que mirarlo
            nada, dice = compara(*base, ("B", "Tornillo", 39000, empaque, None), ("B", "Broca", 950, "caja x 1", 950))
            self.assertIsNone(nada)
            self.assertIn("puede ser el del empaque entero", dice)
        unidad, dice = compara(*base, ("B", "Tornillo", 40, None, None), ("B", "Broca", 950, "caja x 1", 950), ("B", "Tuerca", 22000, "bolsa x 500", None))
        self.assertEqual((40, 44), (unidad["B", "Tornillo"], unidad["B", "Chazo"]))
        self.assertIsNone(unidad.get(("B", "Tuerca")))              # solo B lo vende y no dice de qué es el precio
        self.assertIn("«Tuerca»", dice)

    def test_los_importes_de_una_carta_llevan_los_miles_separados(self):
        self.libro("Ventas.xlsx", [["Cliente", "Factura", "Importe"], ["Ana", 20260, 4466520], ["Luis", 20261, 15651.5], ["Eva", 20262, 7500]], "Ventas")
        with mock.patch.object(TB, "group_sign", return_value="."):
            T.query_tables({"files": ["Ventas.xlsx"], "queries": [{"sheet": "Todo", "sql": "SELECT * FROM ventas"}]}, self.ctx)
            T.create_document({"path": "Cartas.docx", "content": "# Cartas\n\nAna: su total es de 4466520.\n\nLuis: $15651.5 de la factura 20261.\n\nEva: 7500, en `4466520.xlsx` o https://a.co/4466520"}, self.ctx)
            dice = T.read_document({"path": "Cartas.docx"}, self.ctx)
            for x in ("total es de 4.466.520.", "$15.651,5 de la factura 20261", "7500", "4466520.xlsx"):
                self.assertIn(x, dice)
            T.edit_file({"path": "Cartas.docx", "old": "su total es de 4466520", "new": "debe 4466520"}, self.ctx)      # aunque él lo escriba como en la tabla
            self.assertIn("debe 4.466.520", T.read_document({"path": "Cartas.docx"}, self.ctx))
        self.assertEqual("5,000,000 y 4,466,520", TB.written("5,000,000 y 4466520", {4466520}))      # igual que el que ya lleva
        self.assertEqual("Tel. 3104466520, AN-4466520, 4466520-1", TB.written("Tel. 3104466520, AN-4466520, 4466520-1", {4466520}))
        fila = lambda cita, n: [("a.txt", {"data": {"pedido": {"items": [{"cells": {"cantidad": n}, "q": cita}]}}})]
        self.assertEqual(".", TB.marks_used(fila("2.500 tornillos", 2500)))                      # como lo escriben los documentos, aunque Windows diga otra cosa
        self.assertEqual(",", TB.marks_used(fila("total 1,416,000", 1416000)))
        self.assertIsNone(TB.marks_used(fila("2.500 kg", 2.5)))                                    # dos kilos y medio: ahí no separa miles
        self.assertIsNone(TB.marks_used(fila("2.500 y 3,500", 2500) + fila("3,500", 3500)))
        with mock.patch.object(TB, "group_sign", return_value=","):
            self.assertEqual("Son 4.466.520", TB.written("Son 4466520", {4466520}, "."))
        for quien, sign in (("Spanish_Colombia", "."), ("Spanish_Mexico", ","), ("es_MX", ","), ("es_ES", "."), (None, ".")):
            with mock.patch.object(TB.locale, "getlocale", return_value=(quien, None)), mock.patch.object(TB.i18n, "LANG", "es"):
                self.assertEqual(sign, TB.group_sign(), quien)

    def test_si_un_precio_es_de_la_caja_y_otro_de_la_unidad_no_se_comparan(self):
        filas = [["A", "Guante", 31500, 10], ["B", "Guante", 2980, 50], ["A", "Lija", 44500, 50], ["B", "Lija", 9300, 10], ["A", "Broca", 38900, 10], ["B", "Broca", 19800, 5]]
        self.libro("C.xlsx", [["Proveedor", "Producto", "Precio", "Unidades por empaque"]] + filas, "Precios")
        say = []
        self.assertEqual(([], []), TB.best_buy([os.path.join(self.ctx.workspace, "C.xlsx")], "c", "producto", "proveedor", say=say))
        self.assertIn("«Guante»", " ".join(say))
        self.assertNotIn("Lija", " ".join(say))
        filas[1][2] = 149000
        self.libro("C.xlsx", [["Proveedor", "Producto", "Precio", "Unidades por empaque"]] + filas, "Precios")
        say = []
        self.assertTrue(TB.best_buy([os.path.join(self.ctx.workspace, "C.xlsx")], "c", "producto", "proveedor", say=say)[0])
        self.assertEqual([], say)

    def test_el_precio_de_la_caja_no_es_el_de_cada_uno(self):
        """Tenía delante «precio / unidades_de(presentacion)» y escribió «precio / 1.0»."""
        self.libro("Precios.xlsx", [["Proveedor", "Producto", "Presentación", "Precio"], ["A", "Tornillo", "caja x 1000", 38000], ["B", "Tornillo", "caja x 500", 20000], ["A", "Broca 12", "unidad", 3900]], "Precios")
        self.libro("Lista.xlsx", [["Producto", "Precio"], ["Broca 12", 3900], ["Broca 10", 3500]], "Lista")

        def uno(sql, libro="Precios.xlsx", good=()):
            db, out, notes = TB.run([self.at(libro)], [("Precio por unidad", sql)], good=good)
            db.close()
            return [r[-1] for r in out[0][2]], " ".join(notes)
        for sql in ("SELECT proveedor, producto, precio / 1.0 AS precio_por_unidad FROM precios", "SELECT p.proveedor, p.producto, ROUND(p.precio, 2) AS precio_unitario FROM precios p"):
            sale, dice = uno(sql)
            self.assertEqual([38, 40, 3900], sale)
            self.assertIn("paquete entero", dice)
        for sql, libro, sale in (("SELECT proveedor, producto, precio / unidades_de(presentacion) AS precio_por_unidad FROM precios", "Precios.xlsx", [38, 40, 3900]), ("SELECT proveedor, producto, precio AS precio_de_la_caja FROM precios", "Precios.xlsx", [38000, 20000, 3900]),
                                 ("SELECT producto, precio AS precio_unitario FROM lista", "Lista.xlsx", [3900, 3500])):
            self.assertEqual((sale, ""), uno(sql, libro))

    def test_la_cuenta_probada_manda_si_la_reescribe_mal(self):
        self.libro("Ventas.xlsx", [["Cliente", "Producto", "Cantidad", "Precio"], ["Ana", "Pan", 2, 100], ["Ana", "Café", 1, 300], ["Luis", "Pan", 5, 100]], "Ventas")
        good = [("Total por cliente", "SELECT cliente, SUM(cantidad * precio) AS total FROM ventas GROUP BY cliente")]

        def sale(sql, hoja="Total por cliente"):
            db, out, notes = TB.run([self.at("Ventas.xlsx")], [(hoja, sql)], good=good)
            db.close()
            return {r[0]: r[-1] for r in out[0][2]}, any("la comprobada" in x for x in notes)
        self.assertEqual(({"Ana": 500, "Luis": 500}, True), sale("SELECT cliente, SUM(cantidad) + SUM(precio) AS total FROM ventas GROUP BY cliente"))
        self.assertEqual(({"Ana": 595, "Luis": 595}, False), sale("SELECT cliente, SUM(cantidad * precio) * 1.19 AS total FROM ventas GROUP BY cliente"))       # con el IVA que le han pedido
        self.assertEqual(({"Ana": 200, "Luis": 500}, False), sale("SELECT cliente, SUM(cantidad * precio) AS total FROM ventas WHERE producto = 'Pan' GROUP BY cliente"))
        self.assertEqual(({"Ana": 3, "Luis": 5}, False), sale("SELECT cliente, SUM(cantidad) AS total FROM ventas GROUP BY cliente", "Unidades"))

    def test_un_nombre_parecido_no_es_el_mismo(self):
        """De la octava revisión: un IVA calculado sin el descuento, quien lo pidió por quien lo recibe y el total de otra consulta, los tres sin avisar."""
        db = TB.Base()
        self.addCleanup(db.close)
        db.add("facturas", ["Cliente", "Total de factura", "Descuento"], [["Ana", 1000, 100], ["Luis", 2000, 0]])
        db.add("pedidos", ["Pedido por", "Producto"], [["Marta", "pan"]])
        db.add("ventas", ["Cliente", "Producto", "Importe"], [["Ana", "pan", 10], ["Ana", "queso", 20], ["Luis", "pan", 5]])
        self.assertEqual([171, 380], [r[-1] for r in db.ask("SELECT cliente, total_de_factura - descuento AS total_factura, total_factura * 0.19 AS iva FROM facturas")[1]])
        self.assertEqual([1000, 2000], [r[-1] for r in db.ask("SELECT cliente, total_factura AS total_factura FROM facturas")[1]])
        self.assertEqual([30, 5], [r[1] for r in db.ask("SELECT cliente, SUM(importe) AS total, ROUND(total * 0.19, 2) AS iva FROM ventas GROUP BY cliente")[1]])
        for sql in ("SELECT pedido_para, producto FROM pedidos",
                    "WITH t AS (SELECT cliente, SUM(importe) AS total FROM ventas GROUP BY cliente) SELECT v.cliente, v.producto, v.importe, total FROM ventas v",
                    "SELECT cliente, (SELECT MAX(importe) AS mayor FROM ventas) AS m, mayor FROM ventas"):
            with self.assertRaises(TB.Bad, msg=sql):
                db.ask(sql)

    def test_el_nombre_de_la_columna_sin_su_de(self):
        """«numero_factura» por «numero_de_factura»: con otro nombre igual en la otra parte de un UNION, se perdían ocho facturas de nueve sin decirlo."""
        db = TB.Base()
        self.addCleanup(db.close)
        db.add("revision", ["Archivo", "Número de factura", "Proveedor"], [["a", "F-1", "X"], ["b", "F-2", "Y"], ["c", "F-3", "Z"]])
        db.add("pagos", ["Fecha", "Referencia"], [["2026-12-01", "F-1"], ["2026-12-02", "F-9"]])
        for sql in ("SELECT Proveedor FROM Revision WHERE NOT EXISTS (SELECT 1 FROM pagos WHERE Referencia = Numero_Factura)",
                    "SELECT r.proveedor FROM revision r WHERE NOT EXISTS (SELECT 1 FROM pagos p WHERE p.referencia = r.numero_factura)",
                    "SELECT Proveedor, 'F-2' AS Numero_Factura FROM Revision WHERE Numero_Factura = 'F-2' UNION SELECT Proveedor, Numero_Factura FROM Revision WHERE Numero_Factura NOT IN ('F-2') "
                    "AND NOT EXISTS (SELECT 1 FROM pagos WHERE Referencia = Numero_Factura)"):
            self.assertEqual(["Y", "Z"], sorted(r[0] for r in db.ask(sql)[1]), sql)
        with self.assertRaises(TB.Bad):                         # el nombre de una parte no vale en la otra
            db.ask("SELECT 'F-2' AS codigo, proveedor FROM revision UNION SELECT codigo, proveedor FROM revision WHERE codigo <> 'F-2'")
        self.assertEqual([["X", 2], ["Y", 2], ["Z", 2]], db.ask("SELECT proveedor, 1 + 1 AS doble FROM revision WHERE doble > 1")[1])

    def test_un_solo_tramo_de_descuento_para_cada_uno(self):
        """Quien llega al tercer tramo salía tres veces, y su total, triplicado."""
        self.libro("Pedido.xlsx", [["Cliente", "Producto", "Cantidad"], ["Ana", "Teja", 10], ["Ana", "Tubo", 10], ["Luis", "Teja", 5], ["Eva", "Tubo", 1]], "Pedido")
        self.libro("Precios.xlsx", [["Producto", "Precio"], ["Teja", 300], ["Tubo", 100]], "Precios")
        self.libro("Descuentos.xlsx", [["Desde", "Descuento"], [1000, 0.05], [2000, 0.1], [4000, 0.2]], "Descuentos")
        files = [self.at(x + ".xlsx") for x in ("Pedido", "Precios", "Descuentos")]
        sub = "(SELECT SUM(q.cantidad * z.precio) FROM pedido q JOIN precios z ON q.producto = z.producto WHERE q.cliente = p.cliente)"
        s = "(SELECT p.cliente, SUM(p.cantidad * r.precio) AS subtotal FROM pedido p JOIN precios r ON r.producto = p.producto GROUP BY p.cliente)"
        for n, sql in enumerate((
                "SELECT p.cliente, SUM(p.cantidad * r.precio) * (1 - COALESCE(MAX(d.descuento), 0)) AS total FROM pedido p JOIN precios r ON p.producto = r.producto LEFT JOIN descuentos d ON d.desde <= %s GROUP BY p.cliente" % sub,
                "SELECT s.cliente, s.subtotal * (1 - COALESCE(d.descuento, 0)) AS total FROM %s s LEFT JOIN descuentos d ON (s.subtotal >= d.desde)" % s,
                "WITH s AS %s SELECT s.cliente, SUM(s.subtotal) * (1 - COALESCE(MAX(d.descuento), 0)) AS total FROM s LEFT JOIN descuentos d ON d.desde <= s.subtotal GROUP BY s.cliente" % s,
                "SELECT s.cliente, s.subtotal * (1 - COALESCE(MAX(d.descuento), 0)) AS total FROM %s s LEFT JOIN descuentos d ON d.desde <= s.subtotal GROUP BY s.cliente" % s)):
            db, out, notes = TB.run(files, [("Totales", sql)])
            db.close()
            self.assertEqual([["Ana", 3200], ["Eva", 100], ["Luis", 1425]], sorted([r[0], round(r[-1], 2)] for r in out[0][2]), sql)
            self.assertEqual(n < 3, any("todos los tramos" in x for x in notes), sql)      # (la última ya estaba bien: ni se toca ni se dice)

    def test_los_tramos_que_se_suman_a_proposito(self):
        db = TB.Base()
        db.add("tramos", ["Desde", "Hasta", "Tipo"], [[0, 1000, 0.1], [1000, 2000, 0.2], [2000, 9000, 0.3]])
        db.add("rentas", ["Persona", "Base"], [["Ana", 2500], ["Luis", 800], ["Eva", 1500]])
        db.add("empleados", ["Nombre", "Desde"], [["A", 2015], ["B", 2018], ["C", 2020]])
        db.add("anios", ["Anio"], [[2016], [2019], [2021]])
        for sql in ("SELECT r.persona, SUM((MIN(r.base, t.hasta) - t.desde) * t.tipo) AS cuota FROM rentas r JOIN tramos t ON r.base > t.desde GROUP BY r.persona",
                    "SELECT a.persona, COUNT(*) AS puesto FROM rentas a JOIN rentas b ON b.base >= a.base GROUP BY a.persona",
                    "SELECT a.anio, COUNT(*) AS personas FROM anios a JOIN empleados e ON e.desde <= a.anio GROUP BY a.anio",
                    "SELECT t.desde, COUNT(*) AS n FROM rentas r JOIN tramos t ON t.desde <= r.base GROUP BY t.desde",
                    "SELECT r.persona, r.base * t.tipo AS total FROM rentas r JOIN tramos t ON r.base > t.desde AND r.base <= t.hasta"):
            self.assertIsNone(db.tiered(sql), sql)
        db.close()

    def test_el_precio_total_copiado_en_el_unitario(self):
        self.libro("Pedido.xlsx", [["Producto", "Unidades"], ["Tornillo", 1000], ["Chazo", 200]], "Pedido")

        def unidad(*filas):
            self.libro("C.xlsx", [["Archivo", "Proveedor", "Producto", "Unidades por paquete", "Precio total", "Precio unitario"]] + [["%d.pdf" % i] + list(f) for i, f in enumerate(filas)], "Productos")
            good, used = TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor")
            db, out, _ = TB.run(used, good)
            db.close()
            return {tuple(r[:2]): r[2] for r in out[0][2]}
        mal = unidad(("A", "Tornillo", 1000, 38000, 38000), ("B", "Tornillo", 500, 20000, 20000), ("A", "Chazo", 500, 22000, 22000), ("B", "Chazo", 100, 4500, 4500))
        self.assertEqual((38, 40, 44, 45), tuple(mal[k] for k in (("A", "Tornillo"), ("B", "Tornillo"), ("A", "Chazo"), ("B", "Chazo"))))
        bien = unidad(("A", "Tornillo", 1000, 76000, 38), ("B", "Tornillo", 500, 60000, 40), ("A", "Chazo", 500, 88000, 44), ("B", "Chazo", 100, 9000, 45))      # (el total de varios paquetes: no se usa)
        self.assertEqual((38, 40), (bien["A", "Tornillo"], bien["B", "Tornillo"]))

    def test_el_precio_de_un_empaque_sin_saber_cuantas_trae(self):
        self.libro("Pedido.xlsx", [["Producto", "Unidades"], ["Tornillo", 1000]], "Pedido")
        self.libro("C.xlsx", [["Archivo", "Proveedor", "Producto", "Precio del empaque"], ["1.pdf", "A", "Tornillo", 38500], ["2.pdf", "B", "Tornillo", 20100]], "Productos")
        self.assertEqual(([], []), TB.best_buy([self.at("C.xlsx"), self.at("Pedido.xlsx")], "productos", "producto", "proveedor"))

    def test_un_pago_devuelto_no_es_un_pago(self):
        for texto in ("Devolución transferencia", "Rejet de virement", "Rücklastschrift", "Abono"):
            self.assertIsNone(self.debe(["Referencia", "Concepto", "Importe pagado"], ["F-101", "Transferencia", -500], ["F-101", texto, 500], ["F-102", "Transferencia", -300]), texto)

    def test_otra_vez_no_tira_las_hojas(self):
        self.libro("Ventas.xlsx", [["Producto", "Venta"], ["Pan", 10], ["Torta", 20]], "Ventas")
        q = lambda dice, h: T.query_tables({"files": ["Ventas.xlsx"], "path": "Caja.xlsx", "queries": [{"sheet": h, "sql": "SELECT producto, venta FROM ventas"}]}, T.Ctx(self.ws, threading.Event(), self.ws, extras={"ask": {"fn": None, "request": lambda: dice}}))
        q("Pon enero en Caja.xlsx", "Enero")
        hojas = ["Enero"]
        for k, dice in enumerate(("Suma otra vez las ventas de marzo y añádelas a Caja.xlsx", "Vuelve a calcular de nuevo marzo y ponlo en Caja.xlsx", "Add the March totals again to Caja.xlsx", "三月の合計を最初から計算して、Caja.xlsxに追加して", "Haz la caja de marzo", "Prepara la caja de marzo")):
            q(dice, "H%d" % k)
            hojas.append("H%d" % k)
            self.assertEqual(hojas, list(self.rows("Caja.xlsx")), dice)
        q("Vuelve a crear de nuevo Caja.xlsx", "Sola")
        self.assertEqual(["Sola"], list(self.rows("Caja.xlsx")))

    def test_cambiar_un_precio_no_es_perder_la_hoja(self):
        T.create_document({"path": "Precios.xlsx", "content": "## Precios\n| Producto | Precio |\n|---|---|\n| Aceite | 45 |\n| Frenos | 120 |\n| Filtro | 15 |"}, self.ctx)
        self.assertNotIn("se han perdido", T.edit_file({"path": "Precios.xlsx", "old": "| Frenos | 120 |", "new": "| Frenos | 130 |"}, self.ctx))
        self.assertEqual(["Frenos", 130], self.rows("Precios.xlsx")["Precios"][2])

    def test_cambiar_una_linea_del_word_que_lleva_negrita(self):
        """En el Word la negrita no se ve: copiaba la frase sin los asteriscos, no la encontraba y lo repetía igual tres veces."""
        T.create_document({"path": "Respuestas.docx", "content": "# Mensajes\n\n*   **Yuli:** falta la cantidad.\n*   **Oficina Quintero:** No está en la lista. ¿Me confirmas su precio?\n\nTotal **1.200** a pagar.\n"}, self.ctx)
        T.edit_file({"path": "Respuestas.docx", "old": "Oficina Quintero: No está en la lista. ¿Me confirmas su precio?", "new": "Oficina Quintero: No está en la lista. Te lo confirmamos en breve."}, self.ctx)
        T.edit_file({"path": "Respuestas.docx", "old": "Total 1.200 a pagar", "new": "Total 1.300 a pagar"}, self.ctx)
        dice = next(iter(self.ctx.extras["documentos"].values()))[1]
        self.assertIn("**Oficina Quintero:** No está en la lista. Te lo confirmamos en breve.", dice)
        self.assertIn("Total **1.300** a pagar", dice)
        self.write("f.py", "a = b ** c\n")
        with self.assertRaises(T.ToolError):                    # en un programa, los asteriscos cuentan
            T.edit_file({"path": "f.py", "old": "a = b  c", "new": "a = 1"}, self.ctx)

    def test_va_al_excel_que_pide_y_no_a_uno_temporal(self):
        """Guardaba en «Produccion_temp.xlsx» lo que se pedía en Produccion.xlsx, y pasarlo al bueno era repetir el paso entero."""
        ctx = lambda dice: T.Ctx(self.ws, threading.Event(), self.ws, extras={"ask": {"fn": None, "request": lambda: dice}})
        c = ctx("Crea Produccion.xlsx con lo que hay que hacer según Precios.xlsx")
        for malo in ("Produccion_temp.xlsx", "Producción_borrador.xlsx", "Produccion_1", "produccion (2).xlsx"):
            args, dice = T.as_asked("query_tables", {"path": malo, "queries": []}, c)
            self.assertEqual("Produccion.xlsx", args["path"], malo)
            self.assertIn("el usuario pide Produccion.xlsx", dice)
        self.write("Produccion.xlsx", "x")
        args, dice = T.as_asked("read_document", {"path": "Produccion_temp.xlsx"}, c)             # y si luego lo nombra como lo llamó él
        self.assertEqual(("Produccion.xlsx", ""), (args["path"], dice))
        self.assertEqual(["Produccion.xlsx", "Otro.xlsx"], T.as_asked("query_tables", {"files": ["Produccion_temp.xlsx", "Otro.xlsx"], "path": "Resumen.xlsx"}, c)[0]["files"])
        os.remove(self.at("Produccion.xlsx"))
        for dicho, suyo in (("Crea Produccion.xlsx", "Produccion_por_cliente.xlsx"), ("Crea Produccion.xlsx", "Ventas_temp.xlsx"), ("Crea Produccion.xlsx y Produccion_final.xlsx", "Produccion_final.xlsx"),
                            ("Lee Produccion.xlsx y dime cuántos", "Produccion_temp.xlsx"), ("Haz las cuentas", "Produccion_temp.xlsx")):
            self.assertEqual(({"path": suyo}, ""), T.as_asked("query_tables", {"path": suyo}, ctx(dicho)), dicho)

    def test_lo_que_pide_crear_y_no_esta(self):
        """Dijo «Archivos creados: Produccion.xlsx y Respuestas.docx», y el segundo no lo había hecho."""
        pide = "Crea Produccion.xlsx con lo que hay que hacer según Precios.xlsx. Crea también Respuestas.docx con un mensaje para cada cliente."
        self.assertEqual(["Produccion.xlsx", "Respuestas.docx"], T.asked_missing(pide, self.ctx))
        self.write("Produccion.xlsx", "x")
        self.assertEqual(["Respuestas.docx"], T.asked_missing(pide, self.ctx))
        os.makedirs(self.at("fuera"))
        self.write("fuera/Respuestas.docx", "x")
        self.assertEqual([], T.asked_missing(pide, self.ctx))                                    # en otra carpeta: está
        os.remove(self.at("fuera/Respuestas.docx"))
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "Respuestas.docx"), "w").close()
            self.assertEqual([], T.asked_missing(pide, self.ctx, "Creado documento Word %s (5 KB)" % os.path.join(d, "Respuestas.docx")))
        for dicho, falta in (("Create a Word document called Report.docx with the totals", ["Report.docx"]), ("Pon un resumen de Contrato.docx en Resumen.docx", ["Resumen.docx"]), ("Haz un Word llamado «Carta a clientes.docx»", ["Carta a clientes.docx"]),
                             ("Erstelle Bericht.docx aus Daten.csv", ["Bericht.docx"]), ("Sí, crea Informe.docx", ["Informe.docx"]), ("Haz un resumen de Contrato.docx", []), ("Lee el archivo llamado Notas.txt y dime qué pone", []), ("No crees Informe.docx todavía", []),
                             ("Si falta algo, crea Faltan.xlsx", []), ("Compara A.xlsx con B.xlsx", []), ("¿Qué hace main.html?", []), ("Convierte Informe.docx a PDF", [])):
            self.assertEqual(falta, T.asked_missing(dicho, self.ctx), dicho)
        for dicho in ("Explícame cómo crear un archivo llamado datos.csv", "Crea un script que genere salida.csv cuando yo lo ejecute", "Mi compañero va a crear presupuesto.xlsx", "Ayer pude crear informe.docx pero hoy no",
                      "How do I create a file called data.csv?", "Write a program that creates output.txt with the results", "Crea un botón para guardar informe.pdf"):
            self.assertEqual([], T.asked_missing(dicho, self.ctx), dicho)
        for dicho, falta in (("Quiero que crees Informe.docx con eso", ["Informe.docx"]), ("¿Puedes crear resumen.docx?", ["resumen.docx"]), ("Necesito que me hagas Balance.xlsx", ["Balance.xlsx"])):
            self.assertEqual(falta, T.asked_missing(dicho, self.ctx), dicho)

    def test_el_alias_que_se_llama_como_una_columna(self):
        """«MIN(precio) AS precio … WHERE precio > 0» habla de la columna: pasarlo a HAVING quitaba el producto entero."""
        f = self.libro("cot.xlsx", [["Proveedor", "Producto", "Precio"], ["Uno", "Guantes", 10], ["Dos", "Guantes", 0], ["Uno", "Gasas", 5], ["Dos", "Gasas", 4]], "Cot")
        db, out, _ = TB.run([f], [("x", "SELECT producto, MIN(precio) AS precio FROM cot WHERE precio > 0 GROUP BY producto ORDER BY 1")])
        db.close()
        self.assertEqual([["Gasas", 4], ["Guantes", 10]], [list(r) for r in out[0][2]])

    def test_lo_que_no_cruza_se_dice_aunque_salga_con_un_cero(self):
        self.libro("pedidos.xlsx", [["Cliente", "Producto", "Cantidad"], ["Ana", "Pan", 10], ["Luis", "Torta de queso", 2], ["Eva", "Pan", 5], ["Ana", "Galleta", 30]], "Pedidos")
        self.libro("precios.xlsx", [["Producto", "Precio"], ["Pan", 1000], ["Galleta", 200], ["Torta queso grande", 30000]], "Precios")
        for sql in ("SELECT p.cliente, p.producto, p.cantidad * COALESCE(r.precio, 0) AS importe FROM pedidos p LEFT JOIN precios r ON r.producto = p.producto", "SELECT p.producto, SUM(p.cantidad * COALESCE(r.precio, 0)) AS total FROM pedidos p LEFT JOIN precios r ON r.producto = p.producto GROUP BY p.producto"):
            db, _, notes = TB.run([self.at("pedidos.xlsx"), self.at("precios.xlsx")], [("x", sql)])
            db.close()
            self.assertIn("Torta de queso", " ".join(notes), sql)

    def test_empaques_y_precios_a_cero(self):
        def compra(*filas):
            f, dice = self.libro("cot.xlsx", [["Archivo", "Proveedor", "Producto", "Presentación", "Precio"]] + [["c%d.pdf" % i] + list(r) for i, r in enumerate(filas)], "Productos"), []
            p = self.libro("ped.xlsx", [["Producto", "Cantidad"], ["Guantes", 100], ["Gasas", 50]], "Pedido")
            ready = TB.best_buy([f, p], "productos", "producto", "proveedor", (), "", dice)
            if not ready[0]:
                return {}, dice
            db, out, _ = TB.run(ready[1], ready[0])
            db.close()
            return {r[0]: r[1] for n, _, rows in out if n == "Más barato" for r in rows}, dice
        uno = (("Uno", "Guantes", "caja de 100 guantes", 10), ("Uno", "Gasas", "paquete x 50", 5))
        self.assertEqual({"Guantes": "Uno", "Gasas": "Dos"}, compra(*uno, ("Dos", "Guantes", "caja de 50 guantes", 6), ("Dos", "Gasas", "paquete x 50", 4))[0])
        self.assertEqual({"Guantes": "Uno", "Gasas": "Dos"}, compra(*uno, ("Dos", "Guantes", "caja de 100 guantes", 0), ("Dos", "Gasas", "paquete x 50", 4))[0])      # un 0 es «no lo tengo»
        sale, dice = compra(*uno, ("Dos", "Guantes", "caja x 100 talla M", 12), ("Dos", "Gasas", "paquete x 50", 4))
        self.assertEqual({}, sale)
        self.assertIn("caja x 100 talla M", dice[0])
        for v, n in (("bote 250 comprimidos", 250), ("caja 20 ampollas", 20), ("caja de 1000 tornillos", 1000), ("entrega en 2 días", None), ("saco 25 kg", None), ("talla 40", None)):
            self.assertEqual(n, TB.pack_size(v), v)
        self.assertEqual(3, TB.in_unit(3, "sacos", "saco"))


def tr_hoja(hojas):
    """La hoja de los renglones: la que no es la de la revisión ni la de las citas."""
    return next(h for h in hojas if h not in ("Revisión", "Citas"))


class LasFacturasYSusPagos(ConCarpeta):
    def test_lo_que_vence_se_cruza_con_los_pagos(self):
        """La respuesta estaba bien, y Jayth le pidió añadir las facturas que vencían según los documentos: siete ya estaban pagadas."""
        facturas = {"AN-1": ("Aceros", "20/12/2026", 100), "AN-2": ("Aceros", "08/01/2027", 200), "PC-3": ("Pinturas", "09/01/2027", 300), "PC-9": ("Pinturas", "09/02/2027", 50)}
        os.makedirs(self.at("Facturas"))
        for n, (p, v, t) in facturas.items():
            self.write("Facturas/%s.txt" % n, "Factura %s de %s\nEmitida el 01/12/2026\nVence el %s\nTotal: %d" % (n, p, v, t))
        self.write("Pagos.csv", "Fecha;Referencia;Valor\n21/12/2026;AN-1;100\n")

        def ask(msgs, schema=None):
            n = re.search(r"Factura (\S+) de", msgs[1]["content"]).group(1)
            p, v, t = facturas[n]
            c = lambda cita, valor: {"cita": cita, "valor": valor}
            return json.dumps({"proveedor": c("Factura %s de %s" % (n, p), p), "numero": c("Factura %s de %s" % (n, p), n), "vencimiento": c("Vence el " + v, v), "total": c("Total: %d" % t, t)})
        self.ctx.extras["ask"] = {"fn": ask, "chars": lambda n: 9000, "model": "m", "workers": 1, "request": lambda: "Hoy es 28 de diciembre de 2026. En Facturas están las de los proveedores y en Pagos.csv lo que ya pagué. "
                                  "Crea Deudas.xlsx con lo que falta por pagar y lo que vence antes del 31 de enero de 2027"}
        dice = T.review_files({"files": ["Facturas"], "path": "r.xlsx", "fields": [{"name": n, "type": t, "ask": "¿%s?" % n} for n, t in (("Proveedor", "texto"), ("Número", "texto"), ("Vencimiento", "fecha"), ("Total", "numero"))],
                               "lists": [{"name": "Vencen", "field": "Vencimiento", "to": "2027-01-31"}]}, self.ctx)
        self.assertEqual([], self.ctx.extras["review_lists"])
        a = json.JSONDecoder().raw_decode(dice[dice.index("{", dice.index("Haz esta llamada")):])[0]
        vence = a["queries"][-1]["sql"]
        a["queries"][-1]["sql"] = vence[:-3] + vence[-3:].replace("_", "-")            # «…_2027_01-31»
        self.assertIn("ya son exactas", self.call(**a))
        hojas = self.rows("Deudas.xlsx")
        self.assertEqual([["AN-2", "PC-3", "PC-9"], ["AN-2", "PC-3"]], [[x for r in hojas[q["sheet"]][1:] for x in r if str(x) in facturas] for q in (a["queries"][0], a["queries"][-1])])
        self.assertIn("ya estaba hecho en Deudas.xlsx", self.call(**a))
        quien = facturas["AN-2"][0]                                              # quitar a un proveedor de lo que se debe, sin que nadie lo pida
        dice = self.call(files=a["files"], path="Otra.xlsx", queries=[{"sheet": "Por pagar", "sql": a["queries"][0]["sql"] + " WHERE proveedor NOT IN ('%s')" % quien}])
        self.assertIn("habías quitado a «%s»" % quien, dice)
        self.assertEqual(hojas[a["queries"][0]["sheet"]], self.rows("Otra.xlsx")["Por pagar"])


class QuitarAQuienSiCuenta(ConCarpeta):
    """«correo_01 no cuenta, lo corrige correo_05», y el modelo quitó de los cobros al hotel entero, a la cafetería que lo mandó dos veces y a la oficina que
    tenía una duda: 843.700 menos, sin que nadie lo dijera (panadería, 1-1-2027)."""
    TODO = ["r.xlsx", "Precios.xlsx", "Recetas.xlsx", "Inventario.xlsx"]
    PIDE = "Crea Produccion.xlsx con cuánto hacer de cada producto, lo que paga cada cliente según Precios.xlsx y lo que falta según Recetas.xlsx e Inventario.xlsx"

    def setUp(self):
        super().setUp()
        os.makedirs(self.at("Pedidos"))
        pedidos = {"1.txt": ("Hotel Mirador", "Quiero 100 panes franceses.", ("100 panes franceses", "Pan francés", 100)),
                   "2.txt": ("Hotel Mirador", "Corrección de nuestro pedido: en vez de 100 panes franceses, que sean 150.", ("en vez de 100 panes franceses, que sean 150", "Pan francés", 150)),
                   "3.txt": ("Oficina Quintero", "Quiero 25 empanadas de pollo y 25 empanadas de carne.", ("25 empanadas de pollo", "Empanada de pollo", 25), ("25 empanadas de carne", "Empanadas de carne", 25)),
                   "4.txt": ("Colegio Almendros", "Quiero 45 pandebonos.", ("45 pandebonos", "Pandebono", 45)),
                   "5.txt": ("Yuliana", "Quiero unos pandebonos.", ("unos pandebonos", "Pandebono", None))}
        for n, (quien, dice, *_) in pedidos.items():
            self.write("Pedidos/" + n, "Somos %s. %s" % (quien, dice))

        def ask(msgs, schema=None):
            n = re.search(r"(\d\.txt)", msgs[1]["content"]).group(1)
            quien, _, *filas = pedidos[n]
            return json.dumps({"cliente": {"cita": "Somos " + quien, "valor": quien}, "pedido": [{"cita": c, "producto": p, "cantidad": k} for c, p, k in filas]})
        self.pide = self.PIDE
        self.ctx.extras["ask"] = {"fn": ask, "chars": lambda n: 9000, "model": "m", "workers": 1, "request": lambda: self.pide}
        T.review_files({"files": ["Pedidos"], "fields": ElPedidoEnUnSoloTexto.CAMPOS, "path": "r.xlsx"}, self.ctx)
        self.sabe = self.ctx.extras["cuentas_listas"]["cuentan"]

    def hace(self, *qs, libro="Produccion.xlsx"):
        dice = T.query_tables({"files": self.TODO, "path": libro, "queries": [{"sheet": s, "sql": q} for s, q in qs]}, self.ctx)
        return dice, {s: {r[0]: r[-1] for r in rs[1:] if len(r) == len(rs[0])} for s, rs in self.rows(libro).items()}      # (quien no dijo cuántos sale con el hueco)

    def test_sabe_a_quien_es_facil_quitar(self):
        self.assertEqual({"hotel mirador", "oficina quintero"}, set(self.sabe["quien"]))
        self.assertEqual(({"pandebono"}, {"yuliana", "5.txt"}), (set(self.sabe["cosa"]), set(self.sabe["dudosos"])))
        self.assertEqual(({"3.txt": ("Oficina Quintero", ["Empanadas de carne"])}, {"2.txt": "Hotel Mirador"}, {"2.txt", "4.txt"}), (self.sabe["mezcla"], self.sabe["unico"], self.sabe["claros"]))

    def test_no_se_quita_al_cliente_por_un_archivo_suyo(self):
        mal = ("Total por cliente", "SELECT cliente, SUM(total) AS cobrar FROM total_por_cliente WHERE cliente NOT IN ('Hotel Mirador', 'Oficina Quintero', 'Yuliana') GROUP BY cliente")
        bien = {"Hotel Mirador": 135000, "Oficina Quintero": 87500, "Colegio Almendros": 99000}
        dice, hojas = self.hace(mal)
        self.assertEqual(bien, hojas["Total por cliente"])
        self.assertIn("habías quitado a «Hotel Mirador», «Oficina Quintero»", dice)
        self.assertIn("van sin «Yuliana»", dice)
        self.assertEqual({"Colegio Almendros": 99000}, self.hace(mal)[1]["Total por cliente"])      # lo sabe y lo repite: vale lo suyo

    def test_si_lo_dice_el_usuario_se_quita(self):
        self.pide = self.PIDE + ". No cuentes lo del hotel."
        dice, hojas = self.hace(("Total por cliente", "SELECT * FROM total_por_cliente WHERE cliente <> 'Hotel Mirador'"))
        self.assertEqual({"Oficina Quintero": 87500, "Colegio Almendros": 99000}, hojas["Total por cliente"])
        self.assertNotIn("habías quitado", dice)

    def test_de_un_pedido_con_una_duda_solo_sale_lo_dudoso(self):
        fuera = " WHERE archivo NOT IN ('1.txt', '3.txt')"
        dice, hojas = self.hace(("Total por producto", "SELECT producto, SUM(cantidad) AS total FROM detalle%s GROUP BY producto" % fuera), ("Detalle", "SELECT cliente, hora_entrega, producto, cantidad FROM detalle" + fuera))
        self.assertEqual({"Pan francés": 150, "Empanada de pollo": 25, "Pandebono": 45}, hojas["Total por producto"])
        self.assertEqual({"Hotel Mirador", "Oficina Quintero", "Colegio Almendros"}, set(hojas["Detalle"]))
        self.assertIn("de «3.txt» (Oficina Quintero) solo queda fuera lo dudoso: «Empanadas de carne»", dice)
        self.assertNotIn("NO HAN SALIDO", dice)
        _, hojas = self.hace(("Por producto", "SELECT producto, SUM(cantidad) AS n FROM pedido WHERE vigente = 'sí' AND archivo NOT IN ('3.txt') GROUP BY producto"), libro="Otro.xlsx")      # y leyendo los renglones
        self.assertEqual({"Pan francés": 150, "Empanada de pollo": 25, "Pandebono": 45}, hojas["Por producto"])

    def test_una_duda_de_uno_no_quita_ese_producto_a_los_demas(self):
        dice, hojas = self.hace(("Total por producto", "SELECT * FROM total_por_producto WHERE producto <> 'Pandebono'"))
        self.assertEqual(45, hojas["Total por producto"]["Pandebono"])
        self.assertIn("la duda es solo de uno", dice)
        _, hojas = self.hace(("Sin la duda", "SELECT producto, SUM(cantidad) AS n FROM pedido WHERE vigente = 'sí' AND NOT (archivo = '5.txt' AND producto = 'Pandebono') GROUP BY producto"), libro="Otro.xlsx")
        self.assertEqual(45, hojas["Sin la duda"]["Pandebono"])

    def test_el_que_falta_en_las_cartas(self):
        """«Un mensaje para cada cliente», y el modelo escribió nueve de diez: se dejó el pedido más grande (panadería, 1-1-2027)."""
        extras = self.ctx.extras["cuentas_listas"]["gente"]
        extras.update({"Marta (Tienda El Trébol)": "Total: 270000", "Supermercado Cumbres": "Detalle: 05:30 | Pan francés | 200; Total: 660800", "Inés": "Total: 68000"})
        carta = lambda *ns: "\n\n".join("**%s**\nHola, su pedido está listo." % n for n in ns)
        casi = carta("Hotel Mirador", "Oficina Quintero", "Colegio Almendros", "Yuliana", "Marta", "Inés")
        hace = lambda md, d="Cartas.docx": T.create_document({"path": d, "content": md}, self.ctx)
        self.pide = "Prepara Cartas.docx con lo de mañana."
        self.assertNotIn("pero falta", hace(casi))                                    # el usuario no ha pedido nada de «cada uno»
        self.pide = self.PIDE + ". Crea Cartas.docx con un mensaje para confirmar a cada cliente."
        dice = hace(casi)
        self.assertIn("pero falta «Supermercado Cumbres»", dice)
        self.assertIn("Pan francés | 200; Total: 660800", dice)
        self.assertNotIn("pero falta", hace(casi + "\n\n" + carta("Supermercado Cumbres"), "Otra.docx"))
        self.assertNotIn("pero falta", hace(carta("Hotel Mirador", "Inés"), "Dos.docx"))      # un documento que va de dos no va de todos
        self.pide += " Al supermercado no le escribas."
        self.assertNotIn("pero falta", hace(casi, "Menos.docx"))

    def test_el_que_corrige_es_el_que_vale(self):
        dice, hojas = self.hace(("Total por producto", "SELECT * FROM total_por_producto WHERE archivo NOT IN ('1.txt', '2.txt')"))
        self.assertEqual(150, hojas["Total por producto"]["Pan francés"])
        self.assertIn("«2.txt» es el que vale de Hotel Mirador", dice)
        dice, hojas = self.hace(("Total por producto", "SELECT * FROM total_por_producto WHERE archivo <> '4.txt'"), libro="Otro.xlsx")      # uno sin pegas: puede saber algo; se hace y se dice
        self.assertNotIn("Pandebono", hojas["Total por producto"])
        self.assertIn("has dejado fuera «4.txt», y Jayth no le ve ninguna pega", dice)


class ElPedidoEnUnSoloTexto(ConCarpeta):
    """Pidió «productos y cantidades» como un texto: no se podía sumar, y copió los pedidos a mano en un programa que no encontró que faltara nada."""
    CAMPOS = [{"name": "cliente", "type": "texto", "ask": "¿Quién es?", "columns": [{"name": "Cliente", "type": "texto"}]},
              {"name": "pedido", "type": "texto", "ask": "¿Qué productos y cuántas unidades quiere?", "columns": [{"name": "Productos y Cantidad", "type": "texto"}]}]
    A_MANO = "python -c \"import pandas as pd\nhacer = {'pan francés': 100, 'pandebono': 45, 'empanada de pollo': 90}\nprint(hacer)\""

    def setUp(self):
        super().setUp()
        os.makedirs(self.at("Pedidos"))
        self.write("Pedidos/1.txt", "Soy Ana. Quiero 90 empanadas de pollo y 45 pandebonos.")
        self.write("Pedidos/2.txt", "Soy Luis. Quiero 100 panes franceses.")

        def ask(msgs, schema=None):
            quien, *filas = ("Ana", ("90 empanadas de pollo", "Empanada de pollo", 90), ("45 pandebonos", "Pandebono", 45)) if "Ana" in msgs[1]["content"] else ("Luis", ("100 panes franceses", "Pan francés", 100))
            return json.dumps({"cliente": {"cita": "Soy " + quien, "valor": quien}, "pedido": [{"cita": c, "producto": p, "cantidad": n} for c, p, n in filas]})
        self.ctx.extras["ask"] = {"fn": ask, "chars": lambda n: 9000, "model": "m", "workers": 1, "request": lambda: "Crea Produccion.xlsx con cuánto hacer de cada producto, lo que paga cada cliente según Precios.xlsx y "
                                  "lo que falta según Recetas.xlsx e Inventario.xlsx"}
        self.dice = T.review_files({"files": ["Pedidos"], "fields": self.CAMPOS, "path": "r.xlsx"}, self.ctx)

    def test_sale_con_un_renglon_por_producto(self):
        self.assertIn("«pedido» va con un renglón por producto (Producto y Cantidad), en la hoja «pedido»", self.dice)
        self.assertEqual(self.rows("r.xlsx")["pedido"][1:], [["1.txt", "Ana", "Empanada de pollo", 90], ["1.txt", "Ana", "Pandebono", 45], ["2.txt", "Luis", "Pan francés", 100]])
        self.assertIn("ya están hechas y comprobadas", self.dice)

    def test_el_que_no_dice_su_dia_entra_y_se_dice(self):
        """El filtro del día dejaba fuera, sin decirlo, a quien no escribió para cuándo: dos clientes sin cobrar (panadería, 1-1-2027)."""
        dias = {"Ana": "2026-12-29", "Luis": None, "Eva": "2026-12-29", "Leo": "2026-12-29", "Sol": "2026-12-30", "Mar": None}
        os.makedirs(self.at("Dia"))
        for k, (quien, dia) in enumerate(dias.items()):
            self.write("Dia/%d.txt" % k, "Soy %s. %s 20 pandebonos y 5 panes franceses." % (quien, "Para el %s quiero" % dia if dia else "Quiero") if quien != "Mar" else "Soy Mar. Quiero pandebonos.")

        def ask(msgs, schema=None):
            quien = next(q for q in dias if q in msgs[1]["content"])
            n = None if quien == "Mar" else 20
            return json.dumps({"cliente": {"cita": "Soy " + quien, "valor": quien}, "para_cuando": {"cita": "Para el %s" % dias[quien] if dias[quien] else "", "valor": dias[quien] or "no consta"},
                               "pedido": [{"cita": "20 pandebonos" if n else "Quiero pandebonos", "producto": "Pandebono", "cantidad": n}] + [{"cita": "5 panes franceses", "producto": "Pan francés", "cantidad": 5}] * bool(n)})
        pide = self.ctx.extras["ask"]["request"]()
        self.ctx.extras["ask"].update(fn=ask, request=lambda: "Hoy es lunes 28 de diciembre de 2026. Prepara el trabajo de mañana, martes 29. " + pide)
        got = T.review_files({"files": ["Dia"], "fields": self.CAMPOS, "path": "d.xlsx"}, self.ctx)
        self.assertIn("Para otro día: 4.txt (2026-12-30)", got)
        self.assertIn("No dicen para qué día son: 1.txt. Entran en la cuenta; díselo al usuario", got)       # (Mar no dice cuántos: ya está por comprobar)
        self.call(**json.JSONDecoder().raw_decode(got[got.index("{", got.index("Haz esta llamada")):])[0])
        hojas = self.rows("Produccion.xlsx")
        self.assertEqual({"Pandebono": 80, "Pan francés": 20}, {r[0]: r[1] for r in hojas["Total por producto"][1:]})
        self.assertEqual({"Ana", "Luis", "Eva", "Leo"}, {r[0] for r in hojas["Total por cliente"][1:] if len(r) > 1 and r[1]})

    def test_sin_el_cliente_y_sin_las_fotos(self):
        """Nombró uno a uno los textos, se dejó la foto y no pidió de quién era cada pedido, y el encargo habla de clientes y de esa carpeta."""
        office.write_sheets(self.at("Pedidos/3.xlsx"), [("Hoja1", [["Soy Luis"], ["Quiero 100 panes franceses"]])])
        self.write("Pedidos/4.md", "Soy Ana. Quiero 90 empanadas de pollo y 45 pandebonos.")
        pide = self.ctx.extras["ask"]["request"]
        campos = [{"name": "Detalle", "type": "filas", "ask": "¿Qué pide?", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}, {"name": "Total_Cliente", "type": "numero"}]}]
        hace = lambda files, path: T.review_files({"files": files, "fields": campos, "path": path}, self.ctx)
        real = self.ctx.extras["ask"]["fn"]
        self.ctx.extras["ask"].update(request=lambda: pide() + ". Los pedidos están en la carpeta Pedidos.", fn=lambda m, s=None: json.dumps(dict(json.loads(real(m, s)), detalle=json.loads(real(m, s))["pedido"])))
        got = hace(["Pedidos/1.txt", "Pedidos/2.txt", "Pedidos/4.md"], "s.xlsx")
        self.assertIn("He incluido también 3.xlsx", got)
        self.assertNotIn("FALTAN", got)
        self.assertEqual({"Ana", "Luis"}, {r[1] for r in self.rows("s.xlsx")["Detalle"][1:]})
        self.ctx.extras["ask"]["request"] = pide                                # si no nombra la carpeta, se le dice y decide él
        self.assertIn("FALTAN 1 documentos", hace(["Pedidos/1.txt", "Pedidos/2.txt", "Pedidos/4.md"], "t.xlsx"))

    def test_la_tabla_en_una_subcarpeta(self):
        """La dejó junto a los pedidos: la llamada que se le da hecha tiene que decir la carpeta, o no encuentra el archivo."""
        got = T.review_files({"files": ["Pedidos"], "fields": self.CAMPOS, "path": "Pedidos/r.xlsx"}, self.ctx)
        a = json.JSONDecoder().raw_decode(got[got.index("{", got.index("Haz esta llamada")):])[0]
        self.assertEqual("Pedidos/r.xlsx", a["files"][0])
        self.assertIn("Produccion.xlsx", self.call(**a))

    def test_solo_hay_que_guardarlas(self):
        """Con la cuenta entera delante, el modelo la volvía a escribir a su manera y salía mal: ahora ya está hecha, y basta con «SELECT * FROM total_por_producto»."""
        got = T.review_files({"files": ["Pedidos"], "fields": self.CAMPOS, "path": "r.xlsx"}, self.ctx)
        self.assertNotIn("GROUP BY", got)
        a = json.JSONDecoder().raw_decode(got[got.index("{", got.index("Haz esta llamada")):])[0]
        self.assertEqual({"SELECT * FROM %s" % TB.ident(q["sheet"], (), "t") for q in a["queries"]}, {q["sql"] for q in a["queries"]})
        self.call(**a)
        hojas = self.rows("Produccion.xlsx")
        self.assertEqual([q["sheet"] for q in a["queries"]], list(hojas))
        suma = lambda libro, hoja: {r[0]: r[1] for r in self.rows(libro)[hoja][1:]}
        todo = suma("Produccion.xlsx", a["queries"][0]["sheet"])
        self.assertTrue(todo and all(todo.values()))
        # con otro nombre, o leyendo de una que no guarda, y sin decir los archivos
        tabla = a["queries"][0]["sql"].split()[-1]
        self.call(files=[], path="Otro.xlsx", queries=[{"sheet": "Lo que hay que hacer", "sql": a["queries"][0]["sql"]}, {"sheet": "Cuántos", "sql": "SELECT COUNT(*) AS n FROM %s" % tabla}])
        self.assertEqual(todo, suma("Otro.xlsx", "Lo que hay que hacer"))
        self.assertEqual(len(todo), self.rows("Otro.xlsx")["Cuántos"][1][0])
        # un archivo que no cuenta, fuera de todas
        fuera = self.rows("r.xlsx")[tr_hoja(self.rows("r.xlsx"))][1][0]
        self.call(files=a["files"], path="Sin uno.xlsx", queries=[{"sheet": q["sheet"], "sql": q["sql"] + " WHERE archivo NOT IN ('%s')" % fuera} for q in a["queries"]])
        self.assertLess(sum(suma("Sin uno.xlsx", a["queries"][0]["sheet"]).values()), sum(todo.values()))

    def test_lo_que_se_dejo_fuera_sigue_fuera(self):
        """De la octava revisión: el pedido cancelado volvía a entrar al pasar las hojas al Excel que pidió el usuario, o solo faltaba en una."""
        todo = ["r.xlsx", "Precios.xlsx", "Recetas.xlsx", "Inventario.xlsx"]
        pide = lambda libro, files, *qs: T.query_tables({"files": files, "path": libro, "queries": [{"sheet": s, "sql": q} for s, q in qs]}, self.ctx)
        sin = [["Producto", "Total"], ["Pan francés", 100]]
        pide("Hacer.xlsx", todo, ("Total por producto", "SELECT * FROM total_por_producto WHERE archivo NOT IN ('1.txt') ORDER BY total DESC"))
        pide("Produccion.xlsx", ["Hacer.xlsx"], ("Total por producto", "SELECT * FROM total_por_producto"))
        self.assertEqual(sin, self.rows("Produccion.xlsx")["Total por producto"])
        dice = pide("Produccion.xlsx", todo, ("Total por cliente", "SELECT * FROM total_por_cliente"))
        self.assertEqual(["Luis"], [r[0] for r in self.rows("Produccion.xlsx")["Total por cliente"][1:]])
        self.assertIn("van sin «1.txt»", dice)
        pide("Otra.xlsx", todo, ("Total por cliente", "SELECT * FROM total_por_cliente WHERE archivo NOT IN ('')"))      # y se puede volver a contar
        self.assertEqual(["Ana", "Luis"], sorted(r[0] for r in self.rows("Otra.xlsx")["Total por cliente"][1:]))
        pide("Otra.xlsx", todo, ("Solo el segundo", "SELECT * FROM total_por_producto WHERE archivo = '2.txt'"))
        self.assertEqual(sin, self.rows("Otra.xlsx")["Solo el segundo"])

    def test_el_archivo_del_usuario_manda_sobre_la_cuenta_hecha(self):
        office.write_sheets(self.at("Detalle.xlsx"), [("Hoja1", [["Empleado", "Horas"], ["Marta", 8], ["Luis", 6]])])
        T.query_tables({"files": ["Detalle.xlsx"], "path": "Horas.xlsx", "queries": [{"sheet": "Detalle", "sql": "SELECT * FROM detalle"}]}, self.ctx)
        self.assertEqual([["Empleado", "Horas"], ["Marta", 8], ["Luis", 6]], self.rows("Horas.xlsx")["Detalle"])

    def test_la_ya_hecha_a_su_gusto(self):
        """«Total por producto»: SELECT * FROM "Total por producto" ORDER BY total. La hoja se llama como la cuenta de la que lee: no es que no exista."""
        got = T.review_files({"files": ["Pedidos"], "fields": self.CAMPOS, "path": "r.xlsx"}, self.ctx)
        a = json.JSONDecoder().raw_decode(got[got.index("{", got.index("Haz esta llamada")):])[0]
        hoja, tabla = a["queries"][0]["sheet"], a["queries"][0]["sql"].split()[-1]
        self.call(**a)
        todo = self.rows("Produccion.xlsx")[hoja]
        for k, sql in enumerate(('SELECT * FROM "%s" ORDER BY 2 DESC' % hoja, "SELECT * FROM %s x ORDER BY 2 DESC" % tabla, "SELECT * FROM %s ORDER BY 2 DESC LIMIT 1" % tabla)):
            dice = self.call(files=a["files"], path="o%d.xlsx" % k, queries=[{"sheet": hoja, "sql": sql}])
            self.assertNotIn("Fíjate", dice)
            filas = self.rows("o%d.xlsx" % k)[hoja]
            self.assertEqual(sorted(todo[1:], key=lambda r: -r[1])[:1 if "LIMIT" in sql else None], sorted(filas[1:], key=lambda r: -r[1]))

    def test_copiarlo_a_mano_en_un_programa(self):
        for hacer in (lambda: T.run_command({"command": self.A_MANO}, self.ctx), lambda: T.run_python({"code": self.A_MANO}, self.ctx), lambda: T.write_file({"path": "p.py", "content": self.A_MANO}, self.ctx),
                      lambda: T.create_document({"path": "Produccion.xlsx", "content": "## Total\n\n| Producto | Hacer |\n|---|---|\n| Pan francés | 100 |\n| Pandebono | 45 |\n| Empanada de pollo | 90 |"}, self.ctx)):
            self.ctx.extras["cuentas_listas"]["dicho"] = False
            with self.assertRaisesRegex(T.ToolError, "copiadas a mano.*query_tables") as e:
                hacer()
        self.assertFalse(os.path.exists(self.at("p.py")) or os.path.exists(self.at("Produccion.xlsx")))
        T.by_hand(self.A_MANO, self.ctx)                                         # si insiste, adelante
        a = json.loads(str(e.exception)[str(e.exception).index("{"):])
        self.assertEqual("Produccion.xlsx", a["path"])
        self.call(**a)
        self.assertEqual([["Ana", 414000], ["Luis", 90000]], sorted([r[0], r[-1]] for r in self.rows("Produccion.xlsx")["Total por cliente"][1:]))

    def test_no_se_mete_en_lo_demas(self):
        for texto in ("python informe.py", "print('Pan francés, pandebono y empanada de pollo')", "precios = {'pan francés': 900}"):
            T.by_hand(texto, self.ctx)
        self.call(files=["r.xlsx"], queries=[{"sheet": "Pan", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto"}])
        T.by_hand(self.A_MANO, self.ctx)                                         # ya las ha leído con query_tables

    def test_lo_que_se_queda_en_un_excel_que_nadie_pidio(self):
        pedido = self.ctx.extras["ask"]["request"]()
        total = {"sheet": "Total", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto"}
        self.call(files=["r.xlsx"], path="Produccion.xlsx", queries=[total])
        self.assertEqual(("", []), T.left_apart(self.ctx, pedido))
        self.call(files=["Inventario.xlsx"], path="Compras.xlsx", queries=[{"sheet": "Falta", "sql": "SELECT ingrediente, cantidad FROM inventario WHERE cantidad < 2000"}])
        book, aparte = T.left_apart(self.ctx, pedido)
        self.assertEqual(("Produccion.xlsx", ["compras.xlsx"], [["falta"]]), (book, [os.path.basename(f).lower() for f, _ in aparte], [t for _, t in aparte]))
        self.call(files=["Compras.xlsx"], path="Produccion.xlsx", queries=[{"sheet": "Falta", "sql": "SELECT * FROM compras"}])
        self.assertEqual([["Ingrediente", "Cantidad"], ["queso", 1000], ["sal", 500]], self.rows("Produccion.xlsx")["Falta"])
        self.assertEqual(("", []), T.left_apart(self.ctx, pedido))
        # repetir mal una hoja que ya está hecha no la deja «sin salir»
        with self.assertRaises(T.ToolError):
            self.call(files=["r.xlsx"], path="Produccion.xlsx", queries=[{"sheet": "Total", "sql": "SELECT nada FROM pedido"}])
        self.assertEqual([], self.ctx.extras["cuentas_sin_salir"])


def pedido(cliente, cita_cliente, *filas, cuando=("", "no consta")):
    return json.dumps({"cliente": {"cita": cita_cliente, "valor": cliente}, "para_cuando": {"cita": cuando[0], "valor": cuando[1]},
                       "pedido": [{"cita": c, "producto": p, "cantidad": n} for c, p, n in filas]})


class ComoLoPideUnModeloPequeno(ConCarpeta):
    """Lo que hizo de verdad un modelo local con 17 pedidos: cada dato con su «columns», solo unos tipos de archivo y sin decir la lista de precios."""
    PIDE = [{"name": "Cliente", "type": "texto", "ask": "quién", "columns": [{"name": "Cliente", "type": "texto"}]},
            {"name": "Para cuándo", "type": "texto", "ask": "fecha y hora del pedido", "columns": [{"name": "Para cuándo", "type": "texto"}]},
            {"name": "Pedido", "type": "filas", "ask": "qué pide", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}]

    def setUp(self):
        super().setUp()
        os.makedirs(self.at("Pedidos"))
        self.write("Pedidos/1.txt", "[28/12/2026 9:10 a. m.] Cafetería Sol: Quiero 90 panes franceses para mañana 29/12/2026.")
        self.write("Pedidos/2.txt", "[28/12/2026 10:22 p. m.] Yuli: Me hacen un pedido de pandebonos?")
        self.write("Pedidos/3.txt", "Soy Pilar, de la Cafetería Sol. Repito: 90 panes franceses.")
        self.write("Pedidos/4.txt", "Hola")
        office.write_sheets(self.at("Pedidos/5.xlsx"), [("Pedido", [["Cliente", "Bar Luna"], ["Pandebono", 45]])])
        self.leidos = []

        def ask(msgs, schema=None):
            t = msgs[1]["content"]
            self.leidos.append(t)
            self.esquema = schema
            if "Yuli" in t:
                return pedido("Yuli", "Yuli: Me hacen un pedido", ("un pedido de pandebonos", "Pandebono", None), cuando=("28/12/2026 10:22 p. m. Yuli", "2026-12-28 22:22"))
            if "Pilar" in t:
                return pedido("Pilar de la Cafetería Sol", "Pilar, de la Cafetería Sol", ("90 panes franceses", "Pan francés", 90))
            if "Cafetería Sol" in t:
                return pedido("Cafetería Sol", "Cafetería Sol: Quiero", ("90 panes franceses", "Pan francés", 90), cuando=("para mañana 29/12/2026", "2026-12-29"))
            if "Luna" in t:
                return pedido("Bar Luna", "Bar Luna", ("Pandebono 45", "Pandebono", 45))
            return pedido("", "")
        self.ctx.extras["ask"] = {"fn": ask, "chars": lambda n: 9000, "model": "m", "workers": 1, "request": lambda: "Prepara los pedidos y cobra según Precios.xlsx"}

    def pide(self, files, **a):
        return T.review_files(dict({"files": files, "fields": self.PIDE, "path": "Pedidos/r.xlsx"}, **a), self.ctx)

    def test_un_dato_suelto_no_se_va_a_otra_hoja(self):
        self.assertEqual([f["type"] for f in R.fields(self.PIDE)], ["texto", "texto", "filas"])
        self.pide(["Pedidos/*.txt"])
        self.assertEqual(self.rows("Pedidos/r.xlsx")["Pedido"][0], ["Archivo", "Cliente", "Para cuándo", "Producto", "Cantidad", "Vigente", "Por comprobar"])

    def test_los_nombres_van_como_en_la_lista_que_nombra_el_usuario(self):
        got = self.pide(["Pedidos/*.txt"])
        self.assertIn("«Producto» va como en Precios.xlsx", got)
        self.assertIn("Pan francés", self.esquema["properties"]["pedido"]["items"]["properties"]["producto"]["enum"])
        self.ctx.extras["ask"]["request"] = lambda: "Haz una tabla"         # no la nombra: no se ata a nada
        self.pide(["Pedidos/*.txt"], path="otra.xlsx")
        self.assertNotIn("enum", self.esquema["properties"]["pedido"]["items"]["properties"]["producto"])

    def test_avisa_de_los_que_se_dejo_y_no_relee_los_hechos(self):
        got = self.pide(["Pedidos/*.txt"])
        self.assertIn("FALTAN 1 documentos", got)
        self.assertIn('files: ["Pedidos"]', got)
        self.assertNotIn("query_tables", got)                                 # primero, que estén todos
        self.leidos.clear()
        otra = [dict(self.PIDE[0], ask="¿quién lo pide?")] + self.PIDE[1:]      # lo mismo, dicho de otra manera
        got = self.pide(["Pedidos"], fields=otra, context="soy el dueño")
        self.assertEqual(len(self.leidos), 1, self.leidos)
        self.assertNotIn("FALTAN", got)
        self.assertIn("query_tables", got)
        self.assertIn(["5.xlsx", "Bar Luna", None, "Pandebono", 45], [r[:5] for r in self.rows("Pedidos/r.xlsx")["Pedido"]])

    def test_un_patron_con_nombre_ya_dice_cuales(self):
        self.assertNotIn("FALTAN", self.pide(["Pedidos/1*.txt"]))
        self.assertNotIn("FALTAN", self.pide(["Pedidos/1.txt"], path="uno.xlsx"))

    def test_dice_que_hay_que_preguntar(self):
        got = self.pide(["Pedidos"])
        self.assertRegex(got, r"- 2\.txt: .*no dice: Cantidad")
        self.assertIn("es la fecha en que se escribió el mensaje", got)
        self.assertNotIn("- 1.txt: ", got)                                    # «para mañana 29/12/2026» sí es para cuándo

    def test_la_cita_de_un_excel_es_su_fila(self):
        doc = R.Doc("--- Hoja 1 de 1: «Pedido» ---\nfila\tA\tB\n1\tCliente\tBar Luna\n2\tPandebono\t45\n3\tPan francés\t120")
        self.assertEqual(doc.sentence(doc.locate("Pandebono 45")), ("Pandebono | 45", None))
        d, bad = R.check_all(R.fields(self.PIDE)[2:], {"pedido": [{"cita": "Pandebono 45", "producto": "Pandebono", "cantidad": 45}]}, doc)
        self.assertEqual(bad, {})                                              # el número de la fila no es una cantidad que se haya dejado

    def test_el_mismo_cliente_en_dos_papeles(self):
        self.assertIn("- Cafetería Sol: 1.txt, 3.txt", self.pide(["Pedidos"]))
        filas = [("%d" % i, {"data": {"x": {"v": v}}}) for i, v in enumerate(["Abierto", "Cerrado", "Abierto", "Abierto", "Cerrado"])]
        self.assertEqual(R.repeated([{"key": "x", "type": "texto"}], filas), [])    # un estado se repite siempre


class ElClienteEnCadaRenglon(ConCarpeta):
    """El ensayo que salió mal: el modelo pidió el cliente, la hora y las notas dentro de cada renglón, y citó el producto de al lado. Con eso Jayth dudaba
    de renglones buenos y no veía qué pedidos se corregían, se repetían o se cancelaban."""
    PIDE = [{"name": "Pedidos_Martes_29", "type": "filas", "ask": "qué pide cada cliente", "columns": [
        {"name": "Cliente", "type": "texto"}, {"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}, {"name": "Hora_Entrega", "type": "texto"}, {"name": "Notas", "type": "texto"}]}]
    HOTEL, SOL = "Hotel Mirador del Río", "Cafetería La Terraza"

    def setUp(self):
        super().setUp()
        os.makedirs(self.at("Pedidos"))
        dia = "mañana martes 29 de diciembre de 2026"
        self.papeles = {
            "a.txt": ("Hotel Mirador del Río. Para %s, a las 06:30: 120 panes franceses y 60 pandebonos." % dia, [("120 panes franceses", "Pan francés", 120, ""), ("60 pandebonos", "Pandebono", 60, "")], self.HOTEL, "06:30"),
            "b.txt": ("Hotel Mirador del Río. Corrección a nuestro pedido para %s: en vez de 120 panes franceses, que sean 150. Los 60 pandebonos quedan igual, a las 06:30." % dia,
                      [("en vez de 120 panes franceses, que sean 150", "Pan francés", 150, "en vez de 120 panes franceses"), ("60 pandebonos", "Pandebono", 60, "quedan igual")], self.HOTEL, "06:30"),
            "c.txt": ("Cafetería La Terraza. Para %s, a las 07:00: 30 panes franceses, 24 empanadas de pollo y 40 pandebonos." % dia,
                      [("30 panes franceses", "Pan francés", 30, ""), ("panes franceses, 24 empanadas de pollo", "Empanada de pollo", 24, ""), ("panes franceses, 24 empanadas de pollo", "Pandebono", 40, "")], self.SOL, "07:00"),
            "d.txt": ("Soy Pilar de la Cafetería La Terraza. Por si acaso: 30 panes franceses, 24 empanadas de pollo y 40 pandebonos para %s a las 07:00. Es el mismo, no son dos." % dia,
                      [("30 panes franceses", "Pan francés", 30, "Es el mismo"), ("24 empanadas de pollo", "Empanada de pollo", 24, "Es el mismo"), ("40 pandebonos", "Pandebono", 40, "Es el mismo")], "Pilar de la " + self.SOL, "07:00"),
            "e.txt": ("Gimnasio Pulso. Para %s, a las 05:45: 50 pandebonos y 6 panes franceses." % dia, [("50 pandebonos", "Pandebono", 50, ""), ("6 panes franceses", "Pan francés", 6, "")], "Gimnasio Pulso", "05:45"),
            "f.txt": ("Hola, cancelen por favor el pedido del Gimnasio Pulso para %s, que cerramos." % dia, [], "", ""),
            "g.txt": ("Bar Luna. Para %s, a las 08:00: 10 pandebonos y 25 empanadas de carne." % dia, [("10 pandebonos", "Pandebono", 10, ""), ("25 empanadas de carne", R.OTHER, 25, "")], "Bar Luna", "08:00"),
            "h.txt": ("Tienda El Trébol. Para %s, a las 06:00: 100 panes franceses y 40 pandebonos." % dia, [("100 panes franceses", "Pan francés", 100, ""), ("40 pandebonos", "Pandebono", 40, "")], "Tienda El Trébol", "06:00")}
        for n, (t, *_) in self.papeles.items():
            self.write("Pedidos/" + n, t)
        self.veces = 0

        def ask(msgs, schema=None):
            self.veces += 1
            if len(msgs) < 2:                                                   # qué listas pide el usuario: dos nombres para lo mismo
                return json.dumps({"listas": [{"nombre": n, "columna": "Para cuándo", "desde": "2026-12-29", "hasta": "2026-12-29", "contiene": ""} for n in ("Faltas de ingredientes", "Preguntas pendientes")]})
            _, filas, quien, hora = next(p for p in self.papeles.values() if p[0] in msgs[1]["content"])
            return json.dumps({"pedidos_martes_29": [{"cita": c, "cliente": quien, "producto": p, "cantidad": n, "hora_entrega": hora, "notas": x} for c, p, n, x in filas],
                               "para_cuando": {"cita": "mañana martes 29 de diciembre de 2026", "valor": "2026-12-29"}})
        self.ctx.extras["ask"] = {"fn": ask, "chars": lambda n: 9000, "model": "m", "workers": 1,
                                  "request": lambda: "Hoy es lunes 28 de diciembre de 2026. Prepara el trabajo de mañana, martes 29, y cobra según Precios.xlsx. Al terminar, dime qué falta comprar y qué tengo que preguntar."}
        self.dice = T.review_files({"files": ["Pedidos"], "fields": self.PIDE, "path": "r.xlsx"}, self.ctx)

    def test_el_cliente_y_la_hora_son_del_documento(self):
        self.assertEqual(self.rows("r.xlsx")["Pedidos Martes 29"][0], ["Archivo", "Cliente", "Hora Entrega", "Para cuándo", "Producto", "Cantidad", "Notas", "Vigente", "Por comprobar"])
        self.assertIn("a.txt | Hotel Mirador del Río | 06:30 | 120 × Pan francés · 60 × Pandebono | 2026-12-29", self.dice)
        self.assertIn("columnas archivo, cliente, hora_entrega, para_cuando, producto, cantidad, notas, vigente", self.dice)

    def test_se_ve_cual_corrige_repite_o_cancela(self):
        for x in ("a.txt: lo corrige b.txt", "d.txt: repite c.txt", "e.txt: lo cancela f.txt"):
            self.assertIn(x, self.dice)
        self.call(files=["r.xlsx"], path="p.xlsx", queries=[{"sheet": "Pan", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedidos_martes_29 WHERE para_cuando = '2026-12-29' GROUP BY producto"}])
        self.assertEqual(sorted(self.rows("p.xlsx")["Pan"][1:]), [["Empanada de pollo", 24], ["Empanadas de carne", 25], ["Pan francés", 280], ["Pandebono", 150]])

    def test_no_duda_de_lo_que_dice_el_documento(self):
        self.assertNotIn("¿es ", self.dice)                                      # citó «24 empanadas de pollo» para los pandebonos, y el papel dice «40 pandebonos»
        self.assertIn("Por comprobar: 1 documentos", self.dice)
        self.assertIn("NOT (archivo = 'g.txt' AND producto = 'Empanadas de carne')", self.dice)

    def test_las_listas_que_no_dicen_nada_no_salen(self):
        for x in ("Faltas de ingredientes", "Preguntas pendientes", "ya pasó", "Con esto ya puedes contestar"):
            self.assertNotIn(x, self.dice)
        self.assertEqual(list(self.rows("r.xlsx")), ["Revisión", "Pedidos Martes 29", "Citas"])

    def test_una_lista_pedida_dice_solo_cuales(self):
        got = T.review_files({"files": [], "fields": [], "path": "r.xlsx", "lists": [{"name": "De mañana", "field": "Para cuándo", "from": "2026-12-29", "to": "2026-12-29"}]}, self.ctx)
        self.assertRegex(got, r"De mañana: 8 documentos: a\.txt, b\.txt")
        self.assertIn("a.txt | Hotel Mirador del Río | 06:30", got)              # y la tabla entera, una vez
        self.assertNotIn("ya pasó", got)                                         # para el usuario hoy es 28

    def test_un_excel_con_los_pedidos_de_varios(self):
        """Si un documento trae varios clientes, el cliente se queda en su renglón, y los demás papeles se siguen mirando juntos."""
        self.papeles["i.txt"] = ("Reparto de mañana martes 29 de diciembre de 2026: Ana 5 pandebonos, Luis 7 pandebonos.", [("5 pandebonos", "Pandebono", 5, ""), ("7 pandebonos", "Pandebono", 7, "")], "", "")
        self.write("Pedidos/i.txt", self.papeles["i.txt"][0])
        antes = self.ctx.extras["ask"]["fn"]

        def ask(msgs, schema=None):
            got = json.loads(antes(msgs, schema))
            if len(msgs) > 1 and "Ana 5" in msgs[1]["content"]:
                for f, quien in zip(got["pedidos_martes_29"], ("Ana", "Luis")):
                    f["cliente"] = quien
            return json.dumps(got)
        self.ctx.extras["ask"]["fn"] = ask
        got = T.review_files({"files": ["Pedidos"], "fields": self.PIDE, "path": "r.xlsx"}, self.ctx)
        self.assertEqual(self.rows("r.xlsx")["Pedidos Martes 29"][0][:6], ["Archivo", "Hora Entrega", "Para cuándo", "Cliente", "Producto", "Cantidad"])
        for x in ("a.txt: lo corrige b.txt", "d.txt: repite c.txt", "e.txt: lo cancela f.txt"):
            self.assertIn(x, got)

    def test_una_tabla_no_se_lee_con_el_modelo(self):
        antes = self.veces
        pide = [{"name": "Recetas_Detalle", "type": "filas", "ask": "qué lleva cada producto", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Ingrediente", "type": "texto"}, {"name": "Cantidad_Necesaria", "type": "numero"}]}]
        office.write_sheets(self.at("Recetas.xlsx"), [("Hoja1", [["Producto", "Harina (g)", "Queso (g)", "Leche (ml)", "Sal (g)"], ["Pan francés", 70, 0, 0, 1], ["Pandebono", 20, 40, 10, 1]])])
        with self.assertRaisesRegex(T.ToolError, "Recetas.xlsx ya es una tabla(.|\n)*query_tables(.|\n)*recetas_filas"):
            T.review_files({"files": ["Recetas.xlsx"], "fields": pide, "path": "x.xlsx"}, self.ctx)
        self.assertEqual(self.veces, antes)
        self.assertFalse(os.path.exists(self.at("x.xlsx")))
        office.write_sheets(self.at("Opiniones.xlsx"), [("Hoja1", [["Cliente", "Comentario"]] + [["C%d" % i, "Muy bueno %d" % i] for i in range(9)])])
        db = R.fields([{"name": "Opiniones", "type": "filas", "ask": "¿le gustó?", "columns": [{"name": "Cliente", "type": "texto"}, {"name": "Sentimiento", "type": "texto"}]}])
        self.assertEqual(T._already_table([self.at("Opiniones.xlsx")], db, self.ctx), "")       # eso no está en ninguna columna: hay que leerlo

    def test_la_tabla_de_antes_sin_decir_su_archivo(self):
        self.call(files=["r.xlsx"], path="p.xlsx", queries=[{"sheet": "Pan", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedidos_martes_29 GROUP BY producto"}])
        got = self.call(files=["Precios.xlsx"], path="q.xlsx", queries=[{"sheet": "Cobro", "sql": "SELECT cliente, SUM(cantidad * precio_por_unidad) AS total FROM pedidos_martes_29 p JOIN precios r ON p.producto = r.producto GROUP BY cliente"}])
        self.assertIn("«pedidos_martes_29» está en r.xlsx", got)
        self.assertIn("Tienda El Trébol", got)


class LoQueElModeloDejabaAMedias(ConCarpeta):
    """El ensayo de casi cuatro horas: un aviso equivocado, los totales sumados a ojo y las mismas tablas repetidas en cada intento."""
    FALTA = "SELECT rf.ingrediente, SUM(rf.valor) AS necesario FROM recetas_filas rf JOIN pedido p ON rf.producto = p.producto JOIN inventario i ON rf.ingrediente = i.ingrediente GROUP BY rf.ingrediente HAVING SUM(rf.valor) > i.cantidad"
    TODO = ["Pedido.xlsx", "Precios.xlsx", "Recetas.xlsx", "Inventario.xlsx"]

    def test_lo_que_falta_sale_a_la_primera(self):
        got = self.call(files=self.TODO, queries=[{"sheet": "Falta", "sql": self.FALTA}], path="f.xlsx")
        self.assertEqual(self.rows("f.xlsx")["Falta"], [["Ingrediente", "Necesario", "Falta", "Unidad"], ["harina", 7490, 2490, "g"], ["queso", 2475, 1475, "g"]])
        self.assertNotIn("LEFT JOIN", got)                      # la «cantidad» del inventario y la del pedido no tienen que ver
        self.assertEqual(self.ctx.extras["cuentas_sin_salir"], [])

    def test_en_el_excel_que_pidio(self):
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "Crea Produccion.xlsx con el pan y lo que va a faltar según Recetas.xlsx e Inventario.xlsx"}
        self.call(files=self.TODO, queries=[{"sheet": "Pan", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto"}], path="Produccion.xlsx")
        got = self.call(files=self.TODO, queries=[{"sheet": "Lo que falta", "sql": self.FALTA}], path="Falta.xlsx")
        self.assertIn('esto ha quedado aparte, en Falta.xlsx. Si es parte de lo que quiere ahí, pásalo sin copiarlo a mano: query_tables con path="Produccion.xlsx" y una consulta por hoja: SELECT * FROM lo_que_falta', got)
        self.call(files=["Falta.xlsx"], queries=[{"sheet": "Falta", "sql": "SELECT * FROM lo_que_falta"}], path="Produccion.xlsx")
        self.assertEqual((list(self.rows("Produccion.xlsx")), self.rows("Produccion.xlsx")["Falta"][1:]), (["Pan", "Falta"], [["harina", 7490, 2490, "g"], ["queso", 2475, 1475, "g"]]))

    def test_lo_que_falta_tambien_si_antes_hay_que_quitar_lo_que_no_vale(self):
        office.write_sheets(self.at("Pedido.xlsx"), [("Pedido", [["Archivo", "Producto", "Cantidad", "Para cuándo", "Vigente", "Por comprobar"]] + [
            ["a", "Pan francés", 100, ("d", "2026-12-29"), "sí", ""], ["b", "Pandebono", 45, ("d", "2026-12-29"), "sí", ""], ["c", "Pan francés", 900, ("d", "2026-12-30"), "sí", ""],
            ["d", "Pan francés", 7, ("d", "2026-12-29"), "sí", ""], ["e", "Pan francés", 800, ("d", "2026-12-29"), "no: lo corrige a", ""]])])
        self.ctx.extras["ask"] = {"fn": None, "request": lambda: "Prepara el trabajo de mañana"}
        got = self.call(files=self.TODO, queries=[{"sheet": "Falta", "sql": self.FALTA}], path="f.xlsx")
        self.assertEqual(self.rows("f.xlsx")["Falta"][1:], [["harina", 7490, 2490, "g"], ["queso", 2475, 1475, "g"]])
        self.assertIn("exactas", got)

    def test_la_resta_solo_donde_hace_falta(self):
        def heads(sql):
            self.call(files=self.TODO, queries=[{"sheet": "x", "sql": sql}], path="f.xlsx")
            return self.rows("f.xlsx")["x"][0]
        base = "FROM recetas_filas rf JOIN pedido p ON rf.producto = p.producto JOIN inventario i ON rf.ingrediente = i.ingrediente GROUP BY rf.ingrediente HAVING "
        self.assertEqual(heads("SELECT rf.ingrediente, SUM(rf.valor * p.cantidad) AS necesario, i.unidad " + base + "i.cantidad < necesario"), ["Ingrediente", "Necesario", "Unidad", "Falta"])
        self.assertEqual(heads("SELECT rf.ingrediente, SUM(rf.valor * p.cantidad) - i.cantidad AS compra " + base + "compra > 0"), ["Ingrediente", "Compra"])
        self.assertEqual(heads("SELECT ingrediente, cantidad FROM inventario WHERE cantidad > 900"), ["Ingrediente", "Cantidad"])
        self.assertEqual(heads("SELECT p.producto FROM pedido p JOIN precios r ON p.producto = r.producto WHERE r.precio_por_unidad > p.cantidad"), ["Producto"])

    def test_el_total_de_cada_uno(self):
        linea = "SELECT p.archivo AS cliente, p.producto, p.cantidad * r.precio_por_unidad AS total_cliente FROM pedido p JOIN precios r ON p.producto = r.producto"
        got = self.call(files=self.TODO, queries=[{"sheet": "Clientes", "sql": linea}], path="f.xlsx")
        self.assertEqual(self.rows("f.xlsx").get("Total por cliente"), [["Cliente", "Total cliente"], ["a.txt", 189000], ["b.txt", 87500], ["c.txt", 6300]])
        self.assertIn("copia ese, no sumes tú", got)
        # corregida la hoja, su total también cambia; y si ya va agrupada, sobra
        self.call(files=self.TODO, queries=[{"sheet": "Clientes", "sql": linea + " WHERE p.archivo <> 'c.txt'"}], path="f.xlsx")
        self.assertEqual(len(self.rows("f.xlsx")["Clientes"]), 4)
        self.assertNotIn(["c.txt", 6300], self.rows("f.xlsx").get("Total por cliente", []))
        self.call(files=self.TODO, queries=[{"sheet": "Clientes", "sql": "SELECT p.archivo AS cliente, SUM(p.cantidad * r.precio_por_unidad) AS total FROM pedido p JOIN precios r ON p.producto = r.producto GROUP BY p.archivo"}], path="f.xlsx")
        self.assertEqual(list(self.rows("f.xlsx")), ["Clientes"])

    def test_no_repite_un_total_que_ya_esta(self):
        linea = "SELECT p.archivo AS cliente, p.producto, p.cantidad * r.precio_por_unidad AS total FROM pedido p JOIN precios r ON p.producto = r.producto"
        junto = "SELECT p.archivo AS cliente, SUM(p.cantidad * r.precio_por_unidad) AS total FROM pedido p JOIN precios r ON p.producto = r.producto GROUP BY p.archivo"
        self.call(files=self.TODO, queries=[{"sheet": "A", "sql": linea}, {"sheet": "B", "sql": junto}], path="f.xlsx")
        self.assertEqual(list(self.rows("f.xlsx")), ["A", "B"])
        self.call(files=self.TODO, queries=[{"sheet": "A", "sql": linea.replace("p.archivo AS cliente", "p.archivo AS cliente, SUM(p.cantidad * r.precio_por_unidad) OVER (PARTITION BY p.archivo) AS total").replace("p.cantidad * r.precio_por_unidad AS total FROM", "p.cantidad FROM")}], path="g.xlsx")
        self.assertEqual(list(self.rows("g.xlsx")), ["A"])       # el mismo en todos los renglones de cada uno: ya es el suyo

    def test_al_corregir_una_hoja_se_rehacen_las_que_salen_de_ella(self):
        pan = "SELECT producto, SUM(cantidad) AS unidades FROM pedido%s GROUP BY producto"
        self.call(files=self.TODO, path="f.xlsx", queries=[{"sheet": "Pan", "sql": pan % ""}, {"sheet": "Cobro", "sql": "SELECT SUM(p.unidades * r.precio_por_unidad) AS total FROM pan p JOIN precios r ON p.producto = r.producto"}])
        self.assertEqual(self.rows("f.xlsx")["Cobro"][1], [282800])
        got = self.call(files=["Pedido.xlsx"], path="f.xlsx", queries=[{"sheet": "Pan", "sql": pan % " WHERE archivo <> 'c.txt'"}])
        self.assertIn("«Cobro» se ha vuelto a calcular", got)
        self.assertEqual(self.rows("f.xlsx")["Cobro"][1], [276500])

    def test_lo_que_ya_tiene_delante_no_se_repite(self):
        dicho = []
        self.ctx.extras["shown"] = lambda s: any(s in d for d in dicho)
        qs = [{"sheet": "Pan", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto"}, {"sheet": "x", "sql": "SELECT nada FROM pedido"}]
        dicho.append(self.call(files=self.TODO, queries=qs, path="f.xlsx"))
        self.assertIn("Pandebono | 45", dicho[0])
        got = self.call(files=self.TODO, queries=qs, path="f.xlsx")
        self.assertIn("Pan: 4 filas, igual que antes", got)
        self.assertIn("Las tablas son las de antes", got)
        self.assertIn("es la misma consulta que ya falló", got)
        self.assertLess(len(got), 0.4 * len(dicho[0]))
        self.assertEqual([s for s, _ in self.ctx.extras["cuentas_sin_salir"]], ["x"])
        dicho.clear()                                           # se resumió la conversación: ya no lo tiene
        self.assertIn("Pandebono | 45", self.call(files=self.TODO, queries=qs, path="f.xlsx"))

    def test_lo_que_quedo_mal_no_vale_en_la_llamada_siguiente(self):
        self.ctx.extras["tablas_mal"] = {"Pan": "ojo: cuenta los de otro día."}
        self.call(files=self.TODO, path="f.xlsx", queries=[{"sheet": "Uno", "sql": "SELECT producto, cantidad FROM pedido"}])
        got = self.call(files=["Pedido.xlsx"], path="f.xlsx", queries=[{"sheet": "Pan", "sql": "SELECT producto, cantidad FROM pedido"}, {"sheet": "Dos", "sql": "SELECT * FROM pan"}])
        self.assertNotIn("repetir", got)                        # la acaba de repetir bien
        self.ctx.extras["tablas_mal"] = {"Pan": "ojo: cuenta los de otro día."}
        got = self.call(files=["f.xlsx"], path="g.xlsx", queries=[{"sheet": "Tres", "sql": "SELECT * FROM pan"}])
        self.assertIn("En «Tres», ojo: sale de «Pan», que quedó por repetir (ojo: cuenta los de otro día)", got)
        self.assertNotIn("exactas", got)

    def test_un_word_no_se_escribe_como_texto(self):
        T.write_file({"path": "r.docx", "content": "# Hola\n\n- **uno**\n"}, self.ctx)
        from jayth import lectura
        self.assertIn("Hola", lectura.full_text(self.at("r.docx")))
        with self.assertRaisesRegex(T.ToolError, "create_document"):
            T.write_file({"path": "r.docx", "content": "más", "append": True}, self.ctx)

    def test_lo_cancelado_no_se_busca_en_la_lista_de_precios(self):
        office.write_sheets(self.at("P.xlsx"), [("P", [["Archivo", "Producto", "Cantidad", "Vigente", "Por comprobar"], ["a", "Pan francés", 5, "sí", ""], ["b", "Pandebono", 5, "sí", ""], ["c", "Galletas y pan", None, "no: es una cancelación", ""], ["d", "Yuca", 1, "sí", ""]])])
        got = self.call(files=["P.xlsx", "Precios.xlsx"], queries=[{"sheet": "x", "sql": "SELECT p.producto, p.cantidad * r.precio_por_unidad AS n FROM p JOIN precios r ON p.producto = r.producto WHERE vigente = 'sí'"}])
        self.assertIn("no están en precios: Yuca.", got)


class ConsultasQueNoDicenNada(ConCarpeta):
    def test_una_hoja_escrita_a_mano_no_es_una_cuenta(self):
        with self.assertRaisesRegex(T.ToolError, "no sale de ninguna tabla"):
            self.call(files=["Precios.xlsx"], path="f.xlsx", queries=[{"sheet": "Faltantes", "sql": "SELECT 'ERROR' AS Ingrediente, 'Debe revisar los pedidos' AS Observacion"}])
        self.assertFalse(os.path.exists(self.at("f.xlsx")))

    def test_la_columna_que_esta_en_las_dos_tablas_y_es_la_misma(self):
        q = "SELECT producto, precio_por_unidad AS precio FROM recetas JOIN precios ON recetas.producto = precios.producto WHERE producto <> 'nada' ORDER BY producto"
        self.call(files=["Precios.xlsx", "Recetas.xlsx"], path="f.xlsx", queries=[{"sheet": "A", "sql": q}])
        self.assertEqual(self.rows("f.xlsx")["A"][0], ["Producto", "Precio"])
        with self.assertRaisesRegex(T.ToolError, "ambiguous column name: producto"):       # sin unirlas por ella, no se sabe cuál quiere
            self.call(files=["Precios.xlsx", "Recetas.xlsx"], path="g.xlsx", queries=[{"sheet": "A", "sql": "SELECT producto FROM recetas JOIN precios ON 1 = 1"}])


class OtrosDialectos(ConCarpeta):
    def test_lo_que_se_escribe_en_otras_bases_de_datos(self):
        b = self.db()
        b.add("ventas", ["Cliente", "Fecha", "Total", "Pagado"], [["Ana", "2026-12-01", 1000, 1], ["Beto", "2026-12-30", 2500, None], ["Ana", "2027-01-09", 700, None]], "v")
        for q, sale in (("cliente FROM ventas WHERE cliente ILIKE '%AN%'", ["Ana", "Ana"]), ("NVL(pagado, 0) FROM ventas", [1, 0, 0]), ("ISNULL(pagado, 0) FROM ventas", [1, 0, 0]), ("total FROM ventas WHERE pagado ISNULL", [2500, 700]),
                        ("TOP 2 total FROM ventas ORDER BY total DESC", [2500, 1000]), ("total FROM ventas ORDER BY total DESC FETCH FIRST 1 ROWS ONLY", [2500]), ("total::numeric(10,2) / 4 FROM ventas", [250, 625, 175]),
                        ("GROUP_CONCAT(DISTINCT cliente, ' y ') FROM ventas", ["Ana y Beto"]), ("GROUP_CONCAT(cliente SEPARATOR '; ') FROM ventas", ["Ana; Beto; Ana"]), ("DATEDIFF(fecha, '2026-12-28') FROM ventas", [-27, 2, 12]),
                        ("DATE_FORMAT(fecha, '%Y-%m') FROM ventas", ["2026-12", "2026-12", "2027-01"]), ("TO_CHAR(fecha, 'DD/MM/YYYY') FROM ventas", ["01/12/2026", "30/12/2026", "09/01/2027"]), ("EXTRACT(YEAR FROM fecha) FROM ventas", [2026, 2026, 2027]),
                        ("cliente FROM ventas WHERE fecha BETWEEN DATE '2026-12-28' AND DATE '2027-01-05'", ["Beto"]), ("LEFT(cliente, 1) || RIGHT(cliente, 1) FROM ventas", ["Aa", "Bo", "Aa"]), ("'a ilike b::x' FROM ventas LIMIT 1", ["a ilike b::x"])):
            self.assertEqual([r[0] for r in b.ask("SELECT " + q)[1]], sale, q)
        # el SQLite de muchos Linux (3.37) no admite left( ni right( como funciones: aquí pasaba y allí no
        vistas = []
        b.db.set_trace_callback(vistas.append)
        b.ask("SELECT LEFT(cliente, 1) || RIGHT (cliente, 1) AS x FROM ventas")
        b.db.set_trace_callback(None)
        self.assertTrue(vistas)
        self.assertFalse([v for v in vistas if re.search(r"(?i)\b(?:left|right)\s*\(", v)])


class Divisiones(ConCarpeta):
    def test_el_precio_por_unidad_no_pierde_los_decimales(self):
        # 38.500 la caja de 1.000 son 38,5 cada uno; SQLite, con dos enteros, dice 38
        self.write("c.csv", "Producto;Unidades;Precio\nTornillo;1000;38500\nGuante;3;10\nTaco a/b;0;5\n")
        self.call(files=["c.csv"], path="r.xlsx", queries=[
            {"sheet": "Unidad", "sql": "SELECT producto, precio / unidades AS precio_unidad FROM c /* por / unidad */ WHERE producto <> 'a/b' -- a / b"},
            {"sheet": "Vuelta", "sql": "SELECT producto, precio_unidad, CEIL(7 / 2) AS cajas, 100 / 8 / 5 AS seguido, 'a/b' AS texto FROM unidad WHERE producto = 'Tornillo'"}])
        self.assertEqual(self.rows("r.xlsx")["Unidad"], [["Producto", "Precio unidad"], ["Tornillo", 38.5], ["Guante", 3.333333], ["Taco a/b"]])
        self.assertEqual(self.rows("r.xlsx")["Vuelta"], [["Producto", "Precio unidad", "Cajas", "Seguido", "Texto"], ["Tornillo", 38.5, 4, 2.5, "a/b"]])


class FechasDeUnCsv(ConCarpeta):
    def lee(self, *fechas):
        return [r[0] for r in TB.table_of([["Fecha", "Valor"]] + [[f, 5] for f in fechas])[1]]

    def test_se_pueden_ordenar_y_comparar(self):
        self.write("p.csv", "Fecha;Valor\n09/01/2027;1\n28/12/2026;2\n01/12/2026;3\n")
        self.call(files=["p.csv"], path="r.xlsx", queries=[{"sheet": "X", "sql": "SELECT valor FROM p WHERE fecha <= '2026-12-31' ORDER BY fecha"}])
        self.assertEqual(self.rows("r.xlsx")["X"], [["Valor"], [3], [2]])

    def test_el_dia_va_delante_salvo_que_la_columna_diga_otra_cosa(self):
        self.assertEqual(self.lee("01/02/2026", "13/02/2026"), ["2026-02-01", "2026-02-13"])
        self.assertEqual(self.lee("01/02/2026", "02/13/2026 9:30"), ["2026-01-02", "2026-02-13 09:30"])
        with mock.patch.object(TB.locale, "getlocale", return_value=("Spanish_Colombia", "1252")):
            self.assertEqual(self.lee("01/02/2026"), ["2026-02-01"])
        with mock.patch.object(TB.locale, "getlocale", return_value=("Spanish_United States", "1252")):        # Windows en español con la región sin cambiar
            self.assertEqual(self.lee("01/02/2026"), ["2026-02-01"])
        with mock.patch.object(TB.locale, "getlocale", return_value=("English_United States", "1252")), mock.patch("jayth.i18n.LANG", "en"):
            self.assertEqual(self.lee("01/02/2026"), ["2026-01-02"])
            self.assertEqual(self.lee("01.02.2026"), ["2026-02-01"])

    def test_lo_que_no_esta_claro_se_queda_como_esta(self):
        for fs in (["13/02/2026", "02/13/2026"], ["pagado", "no", "01/02/2026"], ["1.2.3", "10-20"], ["31/02/2026", "31/02/2026"]):
            self.assertEqual(self.lee(*fs), fs)


class Referencias(ConCarpeta):
    def test_el_numero_de_una_factura_no_es_un_importe(self):
        # «AN» no es una moneda: −1042 no casaba con la factura AN-1042 y salía sin pagar
        for t in ("AN-1042", "PC-330", "L14-8812", "MC-0229", "RUT 12.345.678", "NIT 900.123.456", "A-12", "USD-7", "3001234567", "ABC 1.234"):
            self.assertIsNone(TB._amount(t), t)
        for t, n in (("$ 45.000", 45000), ("1.234,50 €", 1234.5), ("USD 1,200.50", 1200.5), ("COP 38.500", 38500), ("12 EUR", 12), ("R$ 1.500", 1500), ("US$ 20", 20), ("-$ 45.000", -45000), ("(1.234,50)", -1234.5), ("1 234,50", 1234.5), ("1\u202f234,50 €", 1234.5), ("1'234.50", 1234.5), ("0,125", 0.125), ("15,5 %", 0.155), ("$ 1.250,00-", -1250), ("$ -45.000", -45000), ("S/ 35.50", 35.5)):
            self.assertEqual(TB._amount(t), n, t)
        self.write("pagos.csv", "Referencia;Valor\nAN-1042;100\nPC-330;$ 2.000\nMC-0229;$ 3.000\n")
        self.write("facturas.csv", "Número;Total\nAN-1042;100\nPC-331;200\nMC-0229;300\n")
        self.call(files=["pagos.csv", "facturas.csv"], path="r.xlsx", queries=[{"sheet": "Pendientes", "sql": "SELECT numero FROM facturas WHERE numero NOT IN (SELECT referencia FROM pagos)"}])
        self.assertEqual(self.rows("r.xlsx")["Pendientes"], [["Número"], ["PC-331"]])


class CifrasDeUnCsv(ConCarpeta):
    """Una cifra sola no dice si «45.000» son miles; la columna entera, casi siempre. Lo que no se entiende se dice: SUM lo cuenta como cero y calla."""
    def lee(self, *cifras, sep=";", nombre="Valor"):
        self.write("v.csv", "Mov%s%s\n" % (sep, nombre) + "".join("%s%s%s\n" % ("ABCDEFGHIJ"[i], sep, c) for i, c in enumerate(cifras)))
        self.b = self.db()
        self.b.load(self.at("v.csv"))
        return [r[1] for r in self.b.tables["v"]["rows"]]

    def test_los_miles_y_los_decimales_los_dice_la_columna(self):
        for escrito, vale in ((("45.000", "1.250.500", "980"), [45000, 1250500, 980]), (("45.000", "12.500"), [45000, 12500]), (("0,125", "1,5", "12,75"), [0.125, 1.5, 12.75]),
                              (("1 234,50", "2 000,00", "12,50"), [1234.5, 2000, 12.5]), (("1\u202f234,50", "2\u202f000,00"), [1234.5, 2000]), (("1'234.50", "2'000.00"), [1234.5, 2000]),
                              (("$ 45.000", "-$ 10.000", "$ 5.000"), [45000, -10000, 5000]), (("45.000,00", "(10.000,00)", "5.000,00"), [45000, -10000, 5000]), (("15%", "15,5%"), [0.15, 0.155]),
                              (("1.234,50", "850", "2.000"), [1234.5, 850, 2000])):
            self.assertEqual(self.lee(*escrito), vale)
            self.assertEqual(self.b.notes, [], escrito)

    def test_un_codigo_no_es_una_cantidad(self):
        for escrito in (("100000000000000001", "100000000000000002"), ("007", "012", "120"), ("612 345 678", "601 222 333")):
            self.assertEqual(self.lee(*escrito), list(escrito))
        self.assertEqual(self.lee("3001234567", "6012223344", nombre="Teléfono"), ["3001234567", "6012223344"])
        self.assertEqual(self.lee("12E3", "Pan", "38"), ["12E3", "Pan", 38])

    def test_lo_dudoso_y_lo_que_no_entra_en_la_suma_se_dice(self):
        self.assertEqual(self.lee("1.500", "2.750", sep="\t"), [1500, 2750])
        self.assertIn("«1.500» se ha leído como 1500", self.b.notes[0])
        self.assertEqual(self.lee("10", "pendiente", "30"), [10, "pendiente", 30])
        self.assertIn("«pendiente»", self.b.notes[0])

    def test_fechas_de_dos_cifras_y_mezcladas_con_las_buenas(self):
        f = lambda *x, **k: self.lee(*x, **dict({"nombre": "Fecha"}, **k))
        self.assertEqual(f("31/12/26", "15/01/27"), ["2026-12-31", "2027-01-15"])
        self.assertEqual(f("2026-01-01", "31/12/2026", "15/02/2027"), ["2026-01-01", "2026-12-31", "2027-02-15"])
        self.assertEqual(f("10-20-30", "11-12-13", nombre="Código"), ["10-20-30", "11-12-13"])
        self.assertEqual(f("01/02/2026", "03/04/2026"), ["2026-02-01", "2026-04-03"])
        self.assertIn("día 1 del mes 2", self.b.notes[0])

    def test_la_cabecera_puede_llevar_anos(self):
        self.write("v.csv", "Producto;2024;2025\nPan;100;200\nLeche;n/d;n/d\nQueso;50;60\n")
        b = self.db()
        b.load(self.at("v.csv"))
        self.assertEqual((b.tables["v"]["heads"], len(b.tables["v"]["rows"])), (["Producto", "2024", "2025"], 3))

    def test_los_totales_en_cualquier_idioma_no_se_suman_dos_veces(self):
        for t in ("Total geral", "Sous-total", "Sub-total", "Totale complessivo", "Gesamtergebnis", "Zwischensumme", "総計", "小计", "総合計", "TOTAL VENTAS", "Subtotal Bogotá", "Suma", "Total Enero"):
            self.assertEqual(TB.table_of([["Cliente", "Importe"], ["Ana", 10], ["Luis", 5], [t, 15]])[2], 1, t)
        self.assertEqual(TB.table_of([["Cliente", "Importe"], ["Ana", 10], ["Suma Seguros", 5], ["Total Fitness", 70]])[2], 0)       # se llaman así

    def test_otras_codificaciones_y_la_linea_de_excel(self):
        for texto, enc in (("a;b\n1;2\n", "utf-16"), ("sep=;\na;b\n1;2\n", "utf-8")):
            self.write("v.csv", texto, enc)
            b = self.db()
            b.load(self.at("v.csv"))
            self.assertEqual((b.tables["v"]["cols"], b.tables["v"]["rows"]), (["a", "b"], [[1, 2]]))

    def test_las_formulas_sin_calcular_se_dicen(self):
        office.write_xlsx(self.at("f.xlsx"), "| Producto | Cantidad | Precio | Total |\n|---|---|---|---|\n| Pan | 2 | 10 | =B2*C2 |\n| Sal | 1 | 7 | 7 |\n")
        self.assertIn("1 celdas son fórmulas que nadie ha calculado", self.call(files=["f.xlsx"], queries=[{"sheet": "T", "sql": "SELECT SUM(total) AS t FROM f"}]))


class NombresYHojas(ConCarpeta):
    def test_en_japones_pan_no_es_ban(self):
        b = self.db()
        b.add("v", ["商品", "数量"], [["パン", 10], ["バン", 5]], "v.csv")
        self.assertEqual(b.ask("SELECT SUM(数量) AS n FROM v WHERE 商品 = 'パン'")[1], [[10]])
        self.assertNotEqual(R.fold("パン"), R.fold("バン"))

    def test_a_una_persona_no_se_le_cambia_el_nombre_por_otra(self):
        b = self.db()
        b.add("ventas", ["Cliente", "Importe"], [["Ángeles Ruiz", 100], ["Ana Gil", 20]], "ventas.xlsx")
        b.add("clientes", ["Cliente", "Descuento"], [["Ángel Ruiz", 50], ["Ana Gil", 0]], "clientes.xlsx")
        b.level()
        self.assertEqual(b.tables["ventas"]["rows"][0][0], "Ángeles Ruiz")

    def test_igualar_miles_de_nombres_no_tarda(self):
        b = self.db()
        for t in "ab":
            b.add(t, ["Producto", "N"], [["%s%s %s" % (t, chr(97 + i % 26) * 3, chr(97 + i // 26 % 26) * 2 + str(i)), i] for i in range(3000)], t + ".csv")
        t0 = time.time()
        b.level()
        self.assertLess(time.time() - t0, 5)

    def test_la_hoja_es_la_del_libro_que_se_pide(self):
        for mes, x in (("enero", 10), ("febrero", 111)):
            self.write(mes + ".csv", "Cliente;Total\nAna;%d\n" % x)
            self.call(files=[mes + ".csv"], path=mes + ".xlsx", queries=[{"sheet": "Resumen", "sql": "SELECT SUM(total) AS t FROM " + mes}])
        for mes, x in (("enero", 10), ("febrero", 111)):
            self.assertIn("\nt\n%d\n" % x, self.call(files=[mes + ".xlsx"], queries=[{"sheet": "X", "sql": "SELECT t FROM resumen"}]))

    def test_una_hoja_que_se_llama_como_el_archivo_se_avisa(self):
        self.write("pedidos.csv", "Archivo;Estado;Cantidad\na;Cancelado;100\nb;Activo;5\n")
        qs = [{"sheet": "Pedidos", "sql": "SELECT * FROM pedidos WHERE estado <> 'Cancelado'"}, {"sheet": "Total", "sql": "SELECT SUM(cantidad) AS t FROM pedidos"}]
        self.assertIn("pedidos es el archivo entero", self.call(files=["pedidos.csv"], queries=qs))
        self.assertNotIn("archivo entero", self.call(files=["pedidos.csv"], queries=qs[:1]))

    def test_lo_que_sale_de_una_consulta_no_se_redondea_para_la_siguiente(self):
        self.write("c.csv", "Producto;Paquete;Precio;Pedidas\nTornillo;3000000;1000;3000000\n")
        self.call(files=["c.csv"], path="r.xlsx", queries=[{"sheet": "Unidad", "sql": "SELECT producto, precio/paquete AS unitario, pedidas FROM c"}, {"sheet": "Total", "sql": "SELECT unitario*pedidas AS total FROM unidad"}])
        self.assertEqual(self.rows("r.xlsx")["Total"], [["Total"], [1000]])

    def test_una_fecha_imposible_no_impide_escribir_el_excel(self):
        self.write("v.csv", "Cliente;Baja\nAna;0000-00-00\nLuis;2026-02-30\nEva;2026-02-05\n")
        self.call(files=["v.csv"], path="r.xlsx", queries=[{"sheet": "X", "sql": "SELECT * FROM v"}])
        self.assertEqual([r[1] for r in self.rows("r.xlsx")["X"]], ["Baja", "0000-00-00", "2026-02-30", "2026-02-05"])


class ComoLoEscribeElModelo(ConCarpeta):
    def setUp(self):
        super().setUp()
        self.b = self.db()
        self.b.add("ventas", ["Cliente", "Importe", "Precio por unidad", "Fecha"], [["Ana", 10, 3, "2025-01-05"], ["Beto", 20, 4, "2026-02-05"], ["Cata", 30, None, "2026-05-05"]], "ventas.xlsx")
        self.b.add("ciudades", ["Cliente", "Ciudad"], [["Ana", "Cali"], ["Ana", "Cali"], ["Beto", None]], "ciudades.xlsx")

    def pide(self, sql):
        return self.b.ask(sql)[1]

    def test_nombres_entre_comillas(self):
        self.assertEqual(self.pide('SELECT SUM("Precio por unidad") AS t FROM ventas'), [[7]])
        self.assertEqual(self.pide('SELECT CASE WHEN importe > 15 THEN "Alto" ELSE "Bajo" END AS n FROM ventas WHERE cliente IN ("Ana", "Beto")'), [["Bajo"], ["Alto"]])
        self.assertEqual(self.b.ask('SELECT SUM(importe) AS "Suma total" FROM ventas ORDER BY "Suma total"'), (["Suma total"], [[60]]))
        for sql in ('SELECT "Precio x" FROM ventas', 'SELECT SUM("Precio x") AS t FROM ventas'):       # para SQLite sería un texto, y la suma, 0
            with self.assertRaisesRegex(TB.Bad, "Precio x"):
                self.pide(sql)

    def test_un_nombre_nuevo_con_acento_vale_en_toda_la_consulta(self):
        self.assertEqual(self.b.ask("SELECT year(fecha) AS año, SUM(importe) AS t FROM ventas GROUP BY año ORDER BY año"), (["año", "t"], [[2025, 10], [2026, 50]]))
        self.assertEqual(self.pide("WITH r AS (SELECT year(fecha) AS año FROM ventas) SELECT COUNT(DISTINCT año) AS n FROM r"), [[2]])

    def test_partir_un_mes_da_el_trimestre(self):
        self.assertEqual(self.pide("SELECT (CAST(strftime('%m', fecha) AS INTEGER) + 2) / 3 AS trimestre FROM ventas"), [[1], [1], [2]])
        self.assertEqual(self.pide("SELECT importe::int / 4 AS x, importe / 4 AS y FROM ventas WHERE cliente = 'Ana'"), [[2, 2.5]])

    def test_un_formato_de_fecha_que_no_se_conoce_se_dice(self):
        self.assertEqual(self.pide("SELECT TO_CHAR(fecha, 'YYYY-MM') AS m, DATE_FORMAT(fecha, '%d/%m/%Y') AS d FROM ventas LIMIT 1"), [["2025-01", "05/01/2025"]])
        with self.assertRaisesRegex(TB.Bad, "Mon"):                 # en blanco, todos los meses se sumaban juntos
            self.pide("SELECT TO_CHAR(fecha, 'Mon YYYY') AS m, SUM(importe) AS t FROM ventas GROUP BY 1")

    def test_isnull_con_uno_o_con_dos(self):
        self.assertEqual(self.pide("SELECT cliente FROM ciudades WHERE ISNULL(ciudad)"), [["Beto"]])
        self.assertEqual(self.pide("SELECT ISNULL(ciudad, 'sin') AS c FROM ciudades WHERE cliente = 'Beto'"), [["sin"]])

    def test_like_con_escape(self):
        self.b.add("p", ["Ref", "N"], [["A_1", 1], ["AB1", 2]], "p.csv")
        self.assertEqual(self.pide("SELECT ref FROM p WHERE ref LIKE 'A\\_%' ESCAPE '\\'"), [["A_1"]])

    def test_sumar_dos_veces_lo_mismo_al_cruzar_se_avisa(self):
        self.assertIn("varias veces en ciudades.cliente", self.b.doubled("SELECT SUM(v.importe) AS t FROM ventas v JOIN ciudades c ON c.cliente = v.cliente")[0])
        self.assertEqual(self.b.doubled("SELECT SUM(c.importe) AS t FROM ciudades v JOIN ventas c ON c.cliente = v.cliente WHERE 1 = 1")[0][:5], "«ana»")
        for sql in ("SELECT v.cliente, COUNT(c.ciudad) AS n FROM ventas v JOIN ciudades c ON c.cliente = v.cliente GROUP BY 1", "SELECT SUM(importe) AS t FROM ventas"):
            self.assertEqual(self.b.doubled(sql), [], sql)


class CeldasEnBlanco(ConCarpeta):
    """«Los que no están cancelados» incluye a los que no dicen nada: en SQL no, y de 34 renglones no quedaba ninguno."""
    def setUp(self):
        super().setUp()
        self.b = self.db()
        self.b.add("pedidos", ["Archivo", "Estado", "Cliente"], [["a", None, "Ana"], ["b", "Cancelado", "Beto"], ["c", None, None], ["d", "Corrección", "Dora"]], "p.xlsx")

    def pide(self, where):
        return "".join(r[0] for r in self.b.ask("SELECT p.archivo FROM pedidos p WHERE %s ORDER BY 1" % where)[1])

    def test_lo_que_esta_en_blanco_no_esta_cancelado(self):
        for where, sale in (("estado != 'Cancelado' AND estado <> 'correccion'", "ac"), ("p.estado NOT IN ('Cancelado', 'Corrección')", "ac"), ('estado != "Cancelado"', "acd"),
                            ("p.\"estado\" NOT LIKE '%cancel%'", "acd"), ("LOWER(estado) <> 'cancelado'", "acd"), ("NOT (estado = 'Cancelado')", "acd"), ("NOT estado = 'Cancelado'", "acd"), ("NOT estado IN ('Cancelado')", "acd"),
                            ("LOWER(TRIM(estado)) <> 'cancelado'", "acd"), ("LOWER(TRIM(p.estado)) NOT IN ('cancelado')", "acd"), ("`estado` <> 'Cancelado'", "acd"), ("[estado] <> 'Cancelado'", "acd"), ("(estado) NOT IN ('Cancelado')", "acd"),
                            ("estado NOT LIKE '%can%' ESCAPE '!'", "acd"), ("archivo || ' ' || estado NOT LIKE '%cancel%'", "acd"), ("CASE WHEN cliente = 'Beto' THEN estado ELSE 'x' END NOT IN ('Cancelado')", "acd"),
                            ("(archivo, estado) NOT IN (SELECT archivo, estado FROM pedidos WHERE estado = 'Cancelado')", "acd"), ("estado NOT IN (SELECT estado FROM pedidos WHERE archivo IN ('b', 'c'))", "acd"),
                            ("archivo <> 'a' -- don't count it\n AND estado IS NULL", "c"), ("archivo <> 'a' /* l'anno */ AND estado IS NULL", "c"),
                            ("archivo NOT IN (SELECT archivo FROM pedidos WHERE estado = 'Cancelado')", "acd"), ("estado = 'Cancelado'", "b"), ("estado IN ('Cancelado','Corrección')", "bd")):
            self.assertEqual(self.pide(where), sale, where)

    def test_pedir_los_que_tienen_algo_sigue_igual(self):
        for where, sale in (("cliente <> ''", "abd"), ("cliente != '' AND estado NOT IN ('Cancelado', '')", "d"), ("estado = ''", "ac"), ("estado IS NULL OR estado = ''", "ac"), ("cliente IS NOT NULL", "abd")):
            self.assertEqual(self.pide(where), sale, where)

    def test_los_textos_y_los_nombres_no_se_tocan(self):
        self.assertEqual(self.b.ask("SELECT 'a != ''b'' NOT IN (1)' AS \"Mi texto\", COUNT(*) AS \"Cuántos hay\" FROM pedidos GROUP BY 1 ORDER BY \"Cuántos hay\""), (["Mi texto", "Cuántos hay"], [["a != 'b' NOT IN (1)", 4]]))
        self.assertEqual(len(self.b.ask('SELECT a.archivo FROM pedidos a JOIN pedidos "b c" ON a.archivo = "b c"."archivo"')[1]), 4)

    def test_si_no_sale_nada_se_dice_lo_que_hay(self):
        self.write("p.csv", "Archivo;Estado\na;\nb;Cancelado\nc;\n")
        got = self.call(files=["p.csv"], path="r.xlsx", queries=[{"sheet": "X", "sql": "SELECT archivo FROM p WHERE estado = 'Confirmado'"}])
        self.assertIn("p.estado: (en blanco) (2), Cancelado (1)", got)


class NombresQueNoCasan(ConCarpeta):
    SUYO = [["Archivo", "Producto", "Cantidad"], ["a.txt", "panes franceses", 100], ["a.txt", "pandebonos", 45], ["b.txt", "empanadas de pollo", 25], ["b.txt", "empanadas de carne", 25]]

    def test_singular_y_plural(self):
        for a, b in (("pan", "panes"), ("francés", "franceses"), ("lápiz", "lápices"), ("baby", "babies"), ("pão", "pães"), ("dolce", "dolci"), ("Brot", "Brote"), ("gâteau", "gateaux")):
            self.assertTrue(TB.plural(a, b) and TB.plural(b, a), (a, b))
        for a, b in (("Juan", "Juana"), ("pan", "panela"), ("carne", "pollo"), ("te", "tes")):
            self.assertFalse(TB.plural(a, b), (a, b))
        self.assertTrue(TB.same("galletas de avena", "Galleta de avena"))
        self.assertFalse(TB.same("Pan", "Pan integral"))

    def test_se_escriben_como_en_la_lista_y_se_dice(self):
        office.write_sheets(self.at("Suyo.xlsx"), [("Hoja1", self.SUYO)])
        got = self.call(files=["Suyo.xlsx", "Precios.xlsx"], path="c.xlsx", queries=[
            {"sheet": "Cobro", "sql": "SELECT s.archivo, SUM(s.cantidad * p.precio_por_unidad) AS total FROM suyo s LEFT JOIN precios p ON p.producto = s.producto GROUP BY s.archivo"}])
        self.assertEqual(self.rows("c.xlsx")["Cobro"][1:], [["a.txt", 100 * 900 + 45 * 2200], ["b.txt", 25 * 3500]])
        self.assertIn("panes franceses → Pan francés", got)
        self.assertIn("empanadas de carne", got)                              # no tiene precio: se dice
        self.assertEqual(self.rows("Suyo.xlsx")["Hoja1"][1][1], "panes franceses")   # el archivo no se toca

    def test_se_dice_por_donde_se_cruzan(self):
        office.write_sheets(self.at("Suyo.xlsx"), [("Hoja1", self.SUYO)])
        office.write_sheets(self.at("Inventario.xlsx"), [("Hoy", [["Ingrediente", "Cantidad", "Unidad"], ["harina", 5000, "g"], ["queso", 100, "g"], ["pollo", 900, "g"], ["sal", 50, "g"]])])
        got = self.call(files=["Suyo.xlsx", "Precios.xlsx", "Recetas.xlsx", "Inventario.xlsx"])
        self.assertIn("Se cruzan por: suyo.producto = precios.producto = recetas.producto = recetas_filas.producto; recetas_filas.ingrediente = inventario.ingrediente.", got)

    def test_dos_personas_parecidas_no_son_la_misma(self):
        b = TB.Base()
        self.addCleanup(b.close)
        b.add("ventas", ["Cliente", "Importe"], [["Juan Gil", 1], ["Ana Ruiz", 2], ["Luis Mora", 3]], "v")
        b.add("clientes", ["Cliente"], [["Juana Gil"], ["Ana Ruiz"], ["Luis Mora"]], "c")
        b.level()
        self.assertEqual([r[0] for r in b.tables["ventas"]["rows"]], ["Juan Gil", "Ana Ruiz", "Luis Mora"])

    def test_un_cruce_que_se_come_las_filas(self):
        office.write_sheets(self.at("Estado.xlsx"), [("Hoja1", [["Archivo", "Estado"], ["z.txt", "Cancelado"]])])
        with self.assertRaises(T.ToolError) as e:
            self.call(files=["Pedido.xlsx", "Estado.xlsx"], path="c.xlsx", queries=[{"sheet": "X", "sql": "SELECT p.producto FROM pedido p JOIN estado e ON e.archivo = p.archivo"}])
        self.assertIn("LEFT JOIN", str(e.exception))
        self.assertFalse(os.path.exists(self.at("c.xlsx")))                   # sin nada dentro, no se crea
        self.call(files=["Pedido.xlsx", "Estado.xlsx"], path="c.xlsx", queries=[{"sheet": "X", "sql": "SELECT p.producto FROM pedido p LEFT JOIN estado e ON e.archivo = p.archivo"}])

    def test_un_total_en_blanco_se_dice(self):
        got = self.call(files=["Pedido.xlsx", "Precios.xlsx"], path="c.xlsx", queries=[
            {"sheet": "X", "sql": "SELECT d.producto, d.cantidad * p.precio_por_unidad AS total FROM pedido d LEFT JOIN precios p ON p.producto = d.producto"}])
        self.assertIn("1 de 5 filas salen con «Total» vacío (Empanada de carne)", got)
        self.assertNotIn("ya son exactas", got)
        self.assertIn("ya son exactas", self.call(files=["Pedido.xlsx"], queries=[{"sheet": "X", "sql": "SELECT SUM(cantidad) AS n FROM pedido"}]))


class LoQueDejaUnPrograma(ConCarpeta):
    def test_dice_que_hay_en_los_documentos_y_si_no_valen(self):
        t0 = time.time() - 0.5
        for f in ("Recetas", "Inventario", "Pedido"):
            os.utime(self.at(f + ".xlsx"), (t0 - 60, t0 - 60))
        self.write("Respuestas.docx", "# Hola\n")
        got = T.made_note(self.ctx, self.ws, t0)
        self.assertIn("Respuestas.docx: NO VALE", got)
        self.assertIn("Pan francés | 900", got)
        self.assertNotIn("Recetas", got)                                      # ya estaba

    def test_los_nombres_de_verdad_cuando_falla_por_un_nombre(self):
        os.makedirs(self.at("Datos"))
        shutil.move(self.at("Precios.xlsx"), self.at("Datos/Precios.xlsx"))
        self.write("a.py", "import pandas as pd\nd = pd.read_excel('Precios.xlsx')\ni = pd.read_excel(\"Inventario.xlsx\")\n" + "# relleno\n" * 200)
        got = T.script_hint(self.ctx, self.ws, "python a.py", "Traceback (most recent call last):\n  File x\nKeyError: 'producto'")
        self.assertIn(os.path.join("Datos", "Precios.xlsx") + " → Hoja1: Producto, Precio por unidad (3 filas)", got)
        self.assertIn("query_tables", got)
        self.assertIn("edit_file", got)
        self.assertEqual(T.script_hint(self.ctx, self.ws, "python a.py", "todo bien"), "")
        self.assertNotIn("→", T.script_hint(self.ctx, self.ws, "python a.py", "Traceback (most recent call last):\nZeroDivisionError: x"))

    def test_una_ruta_entre_comillas_de_markdown(self):
        self.assertEqual(self.ctx.path("`Datos/`"), self.at("Datos"))
        self.assertEqual(self.ctx.path(" «Precios.xlsx» "), self.at("Precios.xlsx"))
        self.assertEqual(self.ctx.path("Precios.xlsx"), self.at("Precios.xlsx"))


class CifrasDeLaNada(unittest.TestCase):
    SABE = "Pan francés | 500\nharina | 3810 g\nTotal | 1.284.600\n0.1234 | 87500 | 45"

    def test_las_que_nadie_calculo(self):
        self.assertEqual(R.loose_figures("- Harina: 13125.0 g\n- Avena: 1100 g\n- Leche: 333 ml\n- Sal: 45 g", self.SABE), ["13125.0", "1100", "333"])

    def test_las_que_si_salen_aunque_se_escriban_de_otra_manera(self):
        for t in ("500 panes, 3.810 g de harina, $1.284.600 y 87,500 pesos", "Unos 3,8 kg de harina, el 12 % y 87.500", "Mañana 29/12/2026 a las 07:15, 14:30 y 16:45", "`a 111 222 333`, https://x.y/1234/5678/9999 y foto_2024_333.png"):
            self.assertEqual(R.loose_figures(t, self.SABE), [], t)

    def test_dos_sueltas_no_son_un_invento(self):
        self.assertEqual(R.loose_figures("En total 545 y 4310, de 500 y 3810", self.SABE), [])


class CodigoEnLaTerminal(unittest.TestCase):
    def code(self, cmd):
        got = T.inline_python(cmd)
        if got == cmd:
            return None
        with open(got.rsplit('"', 2)[1], encoding="utf-8") as f:
            return f.read()

    def test_varias_lineas_con_comillas_dentro(self):
        self.assertEqual(self.code('python -c "\nx = 1\nprint("hola")\n"'), 'x = 1\nprint("hola")')
        self.assertEqual(self.code('python -c "\nx = 1\nprint(\\"hola\\")\n"'), 'x = 1\nprint("hola")')
        self.assertEqual(self.code("python3 -X utf8 -c '\nx = 1\nprint(\"a\\n\")\n'"), 'x = 1\nprint("a\\n")')
        self.assertEqual(self.code('python -c "print("hola")"'), 'print("hola")')

    def test_las_variables_de_la_terminal(self):
        with mock.patch.dict(os.environ, {"JAYTH_PRUEBA": "C:\\datos\\mes"}):
            self.assertEqual(self.code('python -c "\nx = \'$env:JAYTH_PRUEBA/a.csv\'\nprint(x)\n"'), "x = 'C:/datos/mes/a.csv'\nprint(x)")
            # entre comillas sencillas la terminal no pone nada, y una que no existe se deja escrita: que se vea el fallo
            self.assertEqual(self.code("python -c '\nx = \"$env:JAYTH_PRUEBA\"\nprint(x)\n'"), 'x = "$env:JAYTH_PRUEBA"\nprint(x)')
            self.assertEqual(self.code('python -c "\nx = \'$env:JAYTH_NO_ESTA\'\nprint(x)\n"'), "x = '$env:JAYTH_NO_ESTA'\nprint(x)")

    def test_lo_demas_se_queda_igual(self):
        for c in ('python -c "print(1)"', "python a.py", 'echo "\n"', 'python -c "\nx\n"; dir', 'python -c "print(1)"; dir "x"', 'python -c "\nx = (\n"'):
            self.assertIsNone(self.code(c), c)

    def test_se_ejecuta(self):
        if not (shutil.which("python") if osys.WIN else shutil.which("python3")):
            self.skipTest("no hay Python en la terminal")
        ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ws, True)
        got = T.run_command({"command": '%s -c "\nimport os\nprint("a", {"b": 1}, __name__)\n"' % ("python" if osys.WIN else "python3")}, T.Ctx(ws, threading.Event(), ws))
        self.assertIn("a {'b': 1} __main__", got)


class OtrosTrabajos(ConCarpeta):
    """Lo que encontró una revisión independiente: cuentas de horas, alquileres, presupuestos y notas en las que una cifra salía mal sin decirlo."""
    def hoja(self, name, *rows):
        office.write_sheets(self.at(name + ".xlsx"), [("Hoja1", [list(r) for r in rows])])

    def out(self, sql, *files, **kw):
        db, out, notes = TB.run([self.at(f if "." in f else f + ".xlsx") for f in files], [("x", sql)], **kw)
        self.addCleanup(db.close)
        return out[0][2], " ".join(notes)

    def test_mayusculas_con_acentos(self):
        self.hoja("ventas", ["Cliente", "Importe"], ["Ángel Ruiz", 100], ["MARÍA", 50], ["IÑIGO", 25], ["Iñigo", 5])
        self.hoja("clientes", ["Cliente", "Ciudad"], ["ÁNGEL RUIZ", "Bogotá"], ["María", "Cali"], ["Iñigo", "Cali"])
        self.assertEqual(self.out("SELECT c.ciudad, SUM(v.importe) t FROM ventas v JOIN clientes c ON LOWER(v.cliente) = LOWER(c.cliente) GROUP BY c.ciudad", "ventas", "clientes")[0], [["Bogotá", 100], ["Cali", 80]])
        self.assertEqual(self.out("SELECT LOWER(TRIM(cliente)) AS c, SUM(importe) t FROM ventas GROUP BY LOWER(TRIM(cliente))", "ventas")[0], [["ángel ruiz", 100], ["iñigo", 30], ["maría", 50]])
        self.assertEqual(self.out("SELECT SUM(importe) t FROM ventas WHERE LOWER(cliente) = 'maria'", "ventas")[0], [[50]])

    def test_las_horas_se_suman_como_horas(self):
        self.write("horas.csv", "Empleado;Entrada;Salida;Extra\nAna;8:30;13:00;8:30\nAna;14:00;17:30;7:45\n")
        got, notes = self.out("SELECT empleado, SUM(extra) AS e, SUM(salida - entrada) AS t, MIN(entrada) AS desde FROM horas GROUP BY empleado", "horas.csv")
        self.assertEqual(got, [["Ana", 16.25, 8, "8:30"]])
        self.assertIn("8:30 son 8,5", notes)
        self.assertEqual(self.out("SELECT entrada FROM horas ORDER BY entrada DESC", "horas.csv")[0], [["14:00"], ["8:30"]])      # las 8:30 van antes que las 14:00
        self.assertEqual((TB.clock("2:30 pm"), TB.clock("12:15 a. m."), TB.clock("26:15"), TB.clock("8:75"), TB.clock("Juan 3:16")), (14.5, 0.25, 26.25, None, None))

    def test_cifras_con_su_unidad(self):
        self.write("peso.csv", "Caja;Peso;Largo;Plazo\nA;12,5 kg;1.200 m;12 meses\nB;7,5 kg;800 m;6 meses\nC;0,5 kg;1.500 m;3 meses\n")
        self.assertEqual(self.out("SELECT SUM(peso) p, SUM(largo) l, SUM(plazo) z FROM peso WHERE plazo > 3", "peso.csv")[0], [[20, 2000, 18]])
        self.assertEqual(self.out("SELECT plazo FROM peso WHERE plazo = '12 meses'", "peso.csv")[0], [["12 meses"]])
        self.write("mezcla.csv", "Caja;Peso\nA;12 kg\nB;500 g\n")
        with self.assertRaisesRegex(TB.Bad, "unidades distintas"):
            self.out("SELECT SUM(peso) p FROM mezcla", "mezcla.csv")
        self.write("notas.csv", "Alumno;Nota\nAna;7\nLuis;NP\nEva;9\n")
        self.assertEqual(self.out("SELECT AVG(nota) m FROM notas", "notas.csv")[0], [[8]])      # el no presentado no es un cero

    def test_la_unidad_no_estorba_al_cruzar(self):
        """Al quitarle la unidad a una columna, «1 L» pasó a ser 1 y ya no casaba con el «1 L» de la otra tabla: el cobro salía a cero sin decir nada."""
        self.write("productos.csv", "Producto;Tamaño;Precio\nLeche;1 L;1,2\nLeche;500 ml;0,8\nAceite;5 L;20\n")
        self.write("pedidos.csv", "Cliente;Producto;Tamaño;Cantidad\nAna;Leche;1 L;10\nLuis;Aceite;5 L;1\n")
        got = self.out("SELECT o.cliente, SUM(o.cantidad * COALESCE(p.precio, 0)) t FROM pedidos o LEFT JOIN productos p ON o.producto = p.producto AND o.tamano = p.tamano GROUP BY o.cliente", "productos.csv", "pedidos.csv")
        self.assertEqual(got[0], [["Ana", 12], ["Luis", 20]])
        self.hoja("cafe", ["Cliente", "Presentación", "Cantidad"], ["Ana", "500 g", 3], ["Luis", "250 g", 2], ["Ana", "250 g", 1])
        self.assertEqual(self.out("SELECT SUM(CASE WHEN presentacion = '500 g' THEN cantidad ELSE 0 END) a, SUM(cantidad) b FROM cafe WHERE presentacion <> '1 kg'", "cafe")[0], [[3, 6]])
        self.assertEqual(self.out("SELECT SUM(cantidad) n FROM cafe WHERE presentacion <> '250 g'", "cafe")[0], [[3]])
        self.assertEqual(self.out("SELECT cliente, presentacion FROM cafe WHERE presentacion > 300", "cafe")[0], [["Ana", "500 g"]])
        self.hoja("bultos", ["Bulto", "Peso"], ["A", "12 kg"], ["B", "7,5 kg"], ["C", "100 kg"])
        self.assertEqual(self.out("SELECT bulto, peso FROM bultos ORDER BY peso DESC", "bultos")[0], [["C", "100 kg"], ["A", "12 kg"], ["B", "7,5 kg"]])
        got = self.out("SELECT MAX(peso) a, SUM(peso) b, AVG(peso) FROM bultos", "bultos")
        self.assertEqual(got[0], [[100, 119.5, 39.833333]])
        self.assertIn("entra solo la cifra", got[1])

    def test_las_cabeceras_se_quedan_como_las_escribio(self):
        self.hoja("turnos", ["Empleado", "Horas", "Peso", "Inicio", "Fin"], ["Ana", "8:30", "2 kg", "2026-12-01", "2026-12-10"], ["Luis", "7:45", "3 kg", "2026-12-05", "2026-12-06"])
        db, out, _ = TB.run([self.at("turnos.xlsx")], [("a", "SELECT empleado, SUM(horas), SUM(peso), fin - inicio, inicio + 30 FROM turnos GROUP BY empleado"), ("b", 'SELECT empleado, "SUM(horas)" AS h FROM a')])
        self.addCleanup(db.close)
        self.assertEqual(out[0][1:], (["Empleado", "SUM(horas)", "SUM(peso)", "Fin - inicio", "Inicio + 30"], [["Ana", 8.5, 2, 9, "2026-12-31"], ["Luis", 7.75, 3, 1, "2027-01-04"]]))
        self.assertEqual(out[1][2], [["Ana", 8.5], ["Luis", 7.75]])

    def test_horas_comparadas_con_un_numero(self):
        self.hoja("jornada", ["Quien", "Horas"], ["Ana", "8:30"], ["Luis", "7:45"], ["Eva", "10:15"])
        self.assertEqual(self.out("SELECT quien FROM jornada WHERE horas > 8", "jornada")[0], [["Ana"], ["Eva"]])
        self.assertEqual(self.out("SELECT quien FROM jornada WHERE 8 > horas", "jornada")[0], [["Luis"]])
        self.assertEqual(self.out("SELECT quien, CASE WHEN horas < 9 THEN 'corta' ELSE 'larga' END t FROM jornada", "jornada")[0], [["Ana", "corta"], ["Luis", "corta"], ["Eva", "larga"]])
        self.assertEqual(self.out("SELECT quien FROM jornada WHERE horas BETWEEN 8 AND 9", "jornada")[0], [["Ana"]])

    def test_cantidades_con_alguna_palabra(self):
        """Entre las cantidades hay un «12 uds»: son 12. «2 docenas» no son 2, y «pendiente» no es una cifra: no entran, y se dice cuáles."""
        self.hoja("alb", ["Cliente", "Cantidad", "Precio"], ["Ana", 10, 1], ["Luis", "12 uds", 2], ["Luis", 1, 2], ["Eva", 5, 1])
        self.assertEqual(self.out("SELECT cliente, SUM(cantidad * precio) t FROM alb GROUP BY cliente", "alb")[0], [["Ana", 10], ["Eva", 5], ["Luis", 26]])
        self.hoja("doc", ["Cliente", "Cantidad"], ["Ana", 10], ["Luis", "2 docenas"], ["Eva", 5], ["Eva", 1])
        got = self.out("SELECT SUM(cantidad) t FROM doc", "doc")
        self.assertEqual(got[0], [[16]])
        self.assertIn("«2 docenas»", got[1])
        self.hoja("notas", ["Alumno", "Nota"], ["Ana", 7], ["Luis", "NP"], ["Eva", 4])
        self.assertEqual(self.out("SELECT alumno FROM notas WHERE nota >= 5", "notas")[0], [["Ana"]])       # para SQL, cualquier texto es mayor que 5

    def test_fechas_que_se_restan_y_se_suman(self):
        self.hoja("prestamos", ["Socio", "Prestado", "Devuelto", "Plazo"], ["Ana", "2026-11-01", "", "2 meses"], ["Luis", "2026-12-31", "2027-01-05", "2 meses"], ["Ana", "2026-12-01", "2026-12-02", "2 meses"])
        dia = datetime.date(2026, 12, 28)
        self.assertEqual(self.out("SELECT socio, COALESCE(devuelto, date('now')) - prestado AS d FROM prestamos", "prestamos", today=dia)[0], [["Ana", 57], ["Luis", 5], ["Ana", 1]])
        self.assertEqual(self.out("SELECT MAX(prestado) - MIN(prestado) AS d FROM prestamos", "prestamos")[0], [[60]])
        self.assertEqual(self.out("SELECT prestado + plazo AS vence FROM prestamos", "prestamos")[0], [["2027-01-01"], ["2027-02-28"], ["2027-02-01"]])
        with self.assertRaisesRegex(TB.Bad, "son fechas"):
            self.out("SELECT prestado + 2 * 7 AS f FROM prestamos", "prestamos")

    def test_lo_que_no_hay_que_rechazar(self):
        self.write("facturas.csv", "Numero;Vendedor;Producto\n0009;Ana;Pan\n0010;Luis;Torta\n0012;Ana;Queso\n")
        self.assertEqual(self.out("SELECT MAX(numero + 0) + 1 AS siguiente FROM facturas", "facturas.csv")[0], [[13]])
        self.assertEqual(self.out("SELECT SUM(producto) AS n FROM (SELECT vendedor, COUNT(DISTINCT producto) producto FROM facturas GROUP BY vendedor)", "facturas.csv")[0], [[3]])
        self.assertEqual(self.out("WITH t(vendedor, producto) AS (SELECT vendedor, COUNT(*) FROM facturas GROUP BY vendedor) SELECT SUM(producto) AS n FROM t", "facturas.csv")[0], [[3]])
        self.hoja("servicios", ["Servicio", "Duración", "Cuota"], ["Uno", "12 meses", 100], ["Dos", "2 años", 200])
        self.assertEqual(self.out("SELECT servicio, cuota * (CASE WHEN duracion LIKE '%año%' THEN duracion * 12 ELSE duracion END) t FROM servicios", "servicios")[0], [["Uno", 1200], ["Dos", 4800]])

    def test_un_importe_no_es_un_codigo(self):
        self.write("precios.csv", "Producto;Precio de referencia;Cantidad\nPan;12.50;1\nTorta;150.00;3\nCafé;8.30;5\n")
        self.assertEqual(self.out("SELECT producto FROM precios WHERE precio_de_referencia > 100", "precios.csv")[0], [["Torta"]])
        self.assertEqual(self.out("SELECT MAX(precio_de_referencia) a, SUM(precio_de_referencia * cantidad) b FROM precios", "precios.csv")[0], [[150, 504]])
        self.write("cables.csv", "Cable;Sección\nA;1.5\nB;2.5\nC;10.0\n")
        self.assertEqual(self.out("SELECT cable FROM cables WHERE seccion > 2", "cables.csv")[0], [["B"], ["C"]])

    def test_el_total_va_arriba_o_no_cuadra_por_el_redondeo(self):
        self.hoja("resumen", ["Producto", "Unidades", "Importe"], ["TOTAL", 30, 300], ["Pan", 10, 100], ["Torta", 15, 150], ["Queso", 5, 50])
        self.assertEqual(self.out("SELECT SUM(importe) i FROM resumen", "resumen")[0], [[300]])
        self.hoja("gastos", ["Mes", "Concepto", "Importe"], ["Enero", "Luz", 100], ["Enero", "Agua", 50], ["Total", "Enero", 149.5], ["Febrero", "Luz", 80])
        self.assertEqual(self.out("SELECT SUM(importe) i FROM gastos", "gastos")[0], [[230]])
        self.hoja("compras", ["Proveedor", "Importe"], ["Repsol", 100], ["Total", 70], ["Shell", 50])
        got = self.out("SELECT SUM(importe) i FROM compras", "compras")
        self.assertEqual(got[0], [[220]])                       # el proveedor, que no es la suma de nadie
        self.assertIn("no son la suma de las demás", got[1])

    def test_una_lista_llamada_precios(self):
        self.hoja("ventas", ["Vendedor", "Producto", "Cantidad"], ["Ana", "Pan", 3], ["Luis", "Torta", 2])
        self.hoja("precios", ["Producto", "Precio"], ["Pan", 50], ["Torta", 100])
        self.assertEqual(self.out("SELECT v.vendedor, SUM(p.precio) t FROM ventas v JOIN precios p ON v.producto = p.producto GROUP BY v.vendedor", "ventas", "precios")[0], [["Ana", 150], ["Luis", 200]])

    def test_las_partidas_no_son_decimales(self):
        self.write("medidas.csv", "Partida;Metros\n1.1;10\n1.2;5\n1.10;3\n")
        self.write("precios.csv", "Partida;Precio\n1.1;100\n1.2;50\n1.10;7\n")
        self.assertEqual(self.out("SELECT SUM(m.metros * p.precio) t FROM medidas m JOIN precios p ON m.partida = p.partida", "medidas.csv", "precios.csv")[0], [[1271]])
        self.write("caro.csv", "Cosa;Precio\nA;5.5\nB;5.50\nC;7.25\n")
        self.assertEqual(self.out("SELECT SUM(precio) t FROM caro", "caro.csv")[0], [[18.25]])

    def test_dos_cosas_parecidas(self):
        for a, b in (("Agua con gas", "Agua sin gas"), ("Vitamina E", "Vitamina D"), ("Piso A", "Piso B"), ("Stick", "Sticker"), ("Tornillo M6", "Tornillo M8")):
            self.assertFalse(TB.same(a, b), a)
        for a, b in (("Galletas de avena", "Galleta avena"), ("Panes franceses", "Pan francés"), ("AGUA CON GAS", "agua con gas"), ("Café y leche", "Cafés y leche"), ("Filete A La Plancha", "Filetes a la plancha"), ("Huevos Y Tocino", "huevo y tocino")):
            self.assertTrue(TB.same(a, b), a)

    def test_solo_se_multiplica_lo_de_una_unidad(self):
        self.hoja("horas", ["Empleado", "Web", "App", "Soporte", "Ventas"], ["Ana", 10, 5, 0, 2], ["Luis", 8, 0, 7, 1], ["Eva", 1, 2, 3, 4])
        self.hoja("empleados", ["Empleado", "Área", "Cantidad de equipos"], ["Ana", "IT", 2], ["Luis", "IT", 3], ["Eva", "RRHH", 1])
        self.assertEqual(self.out("SELECT e.area, SUM(h.valor) t FROM horas_filas h JOIN empleados e ON h.empleado = e.empleado GROUP BY e.area", "horas", "empleados"), ([["IT", 33], ["RRHH", 10]], ""))
        self.hoja("alquileres", ["Inmueble", "Inquilino", "Precio"], ["A1", "Ana", 700], ["A2", "Luis", 800], ["L1", "Marta", 1200])
        self.hoja("inmuebles", ["Inmueble", "Zona", "Unidades"], ["A1", "Centro", 2], ["A2", "Centro", 3], ["L1", "Norte", 1])
        got, notes = self.out("SELECT i.zona, SUM(a.precio) t FROM alquileres a JOIN inmuebles i ON a.inmueble = i.inmueble GROUP BY i.zona", "alquileres", "inmuebles")
        self.assertEqual(got, [["Centro", 1500], ["Norte", 1200]])
        self.assertIn("Si ya es el importe entero, está bien así", notes)

    def test_lo_que_falta_no_se_anade_donde_no_cabe(self):
        self.hoja("stock", ["Producto", "Proveedor", "Existencias", "Mínimo", "Caduca"], ["Clavo", "Acme", 2, 9, ("d", "2026-12-20")], ["Tuerca", "Acme", 5, 8, ("d", "2026-12-21")], ["Taco", "Beta", 1, 2, ("d", "2027-05-01")])
        for sql, want in (("SELECT COUNT(*) n FROM stock WHERE existencias < minimo", [[3]]), ("SELECT DISTINCT proveedor FROM stock WHERE existencias < minimo", [["Acme"], ["Beta"]]),
                          ("SELECT producto FROM stock WHERE caduca < '2026-12-31'", [["Clavo"], ["Tuerca"]]), ("SELECT proveedor, COUNT(*) n FROM stock WHERE existencias < minimo GROUP BY proveedor", [["Acme", 2], ["Beta", 1]])):
            self.assertEqual(self.out(sql, "stock")[0], want, sql)

    def test_un_total_que_no_se_suma(self):
        self.hoja("mov", ["Cliente", "Mes", "Importe"], ["Ana", "enero", 10], ["Ana", "febrero", 20], ["Luis", "enero", 5], ["Luis", "febrero", 6])
        for sql in ("SELECT cliente, mes, SUM(importe) OVER (PARTITION BY cliente ORDER BY mes DESC) AS total_cliente FROM mov", "SELECT cliente, mes, importe AS saldo_total FROM mov",
                    "SELECT cliente, mes, importe AS total FROM mov UNION ALL SELECT 'TOTAL', '', SUM(importe) FROM mov"):
            db, out, _ = TB.run([self.at("mov.xlsx")], [("x", sql)])
            db.close()
            self.assertEqual([s for s, _, _ in out], ["x"], sql)

    def test_fechas_con_hora_y_dias_entre_dos(self):
        self.write("tpv.csv", "Fecha;Vence;Importe\n2026-01-01 09:00;2026-01-11;10\n2026-01-31 10:30;2026-02-10;500\n2026-01-31 18:00;2026-02-02;40\n2026-02-01 08:00;2026-02-03;7\n")
        self.assertEqual(self.out("SELECT SUM(importe) t FROM tpv WHERE fecha BETWEEN '2026-01-01' AND '2026-01-31'", "tpv.csv")[0], [[550]])
        self.assertEqual(self.out("SELECT SUM(importe) t FROM tpv WHERE fecha = '2026-01-31'", "tpv.csv")[0], [[540]])
        hoy = datetime.date(2026, 2, 12)
        self.assertEqual(self.out("SELECT date('now') - vence AS d FROM tpv ORDER BY vence LIMIT 1", "tpv.csv", today=hoy)[0], [[32]])
        self.assertEqual(self.out("SELECT vence + 30 AS d, julianday('now', 'localtime') - julianday(vence) AS r FROM tpv ORDER BY vence LIMIT 1", "tpv.csv", today=hoy)[0], [["2026-02-10", 32]])
        self.assertEqual(self.out("SELECT COUNT(*) n FROM tpv WHERE vence < CURRENT_DATE", "tpv.csv", today=datetime.date(2026, 2, 3))[0], [[2]])
        with self.assertRaisesRegex(TB.Bad, "son fechas"):
            self.out("SELECT SUM(vence) n FROM tpv", "tpv.csv")

    def test_quien_se_llama_total(self):
        self.hoja("gasto", ["Proveedor", "Importe"], ["Shell", 100], ["Total", 250], ["Repsol", 30])
        self.assertEqual(self.out("SELECT SUM(importe) t FROM gasto", "gasto")[0], [[380]])
        self.hoja("gasto2", ["Proveedor", "Importe"], ["Shell", 100], ["Cepsa", 250], ["Total", 350], ["Repsol", 30], ["Total", 380])
        self.assertEqual(self.out("SELECT SUM(importe) t FROM gasto2", "gasto2")[0], [[380]])

    def test_columnas_que_solo_cambian_entre_parentesis(self):
        self.hoja("tarifas", ["Producto", "Precio (sin IVA)", "Precio (con IVA)"], ["Silla", 100, 121])
        self.assertEqual(self.out("SELECT precio_sin_iva a, precio_con_iva b FROM tarifas", "tarifas")[0], [[100, 121]])

    def revisado(self, *rows):
        self.hoja("pedidos", ["Archivo", "Producto", "Cantidad", "Vigente", "Por comprobar"], *rows)

    def test_lo_que_no_vale_con_nombres_traicioneros(self):
        self.revisado(["a.eml", "Azúcar granulada", 120, "no: lo corrige b.eml", ""], ["b.eml", "Azúcar granulada", 150, "sí", ""], ["c.eml", "Azúcar granulada", 30, "sí", ""])
        self.assertEqual(self.out("SELECT SUM(cantidad) n FROM pedidos WHERE producto = 'Azúcar granulada'", "pedidos")[0], [[180]])
        self.assertEqual(self.out("SELECT SUM(cantidad) n FROM pedidos WHERE archivo = 'a.eml'", "pedidos")[0], [[120]])       # pide ese a propósito
        self.assertEqual(self.out("SELECT COUNT(DISTINCT archivo) n FROM pedidos", "pedidos")[0], [[3]])

    def test_lo_que_no_vale_en_una_tabla_grande(self):
        self.revisado(*[["f%d.txt" % (i // 10), "Pan", 1, "no: repite f0.txt" if i // 10 == 5 else "sí", ""] for i in range(3200)])
        got, notes = self.out("SELECT SUM(cantidad) n FROM pedidos", "pedidos")
        self.assertEqual(got, [[3190]])
        self.assertIn("he quitado los que no valen", notes)


class HojasQueDependenDeOtras(ConCarpeta):
    def setUp(self):
        super().setUp()
        office.write_sheets(self.at("v.xlsx"), [("v", [["Cliente", "Producto", "Importe"], ["Ana", "x", 100], ["Ana", "y", 50], ["Luis", "x", 30], ["Eva", "z", 20]])])

    def haz(self, path="f.xlsx", **qs):
        return self.call(files=["v.xlsx"], path=path, queries=[{"sheet": k.replace("_", " "), "sql": v} for k, v in qs.items()])

    A, A2 = "SELECT cliente, SUM(importe) AS importe FROM v GROUP BY cliente", "SELECT cliente, SUM(importe) AS importe FROM v WHERE cliente <> 'Ana' GROUP BY cliente"

    def test_cada_una_despues_de_las_que_usa(self):
        self.haz(A=self.A, B="SELECT SUM(importe) AS suma FROM a")
        self.haz(A=self.A2, C="SELECT suma * 0.19 AS iva FROM b")
        got = self.rows("f.xlsx")
        self.assertEqual((got["B"], got["C"]), ([["Suma"], [50]], [["Iva"], [9.5]]))

    def test_con_un_nombre_larguisimo(self):
        self.haz(A=self.A, Importe_acumulado_de_todos_los_clientes="SELECT SUM(importe) AS suma FROM a")
        self.haz(A=self.A2)
        self.assertEqual(self.rows("f.xlsx")["Importe acumulado de todos los "], [["Suma"], [50]])

    def test_la_que_sale_del_total_que_anadio_jayth(self):
        self.haz(Detalle="SELECT cliente, producto, importe AS total FROM v")
        self.assertIn(["Ana", 150], self.rows("f.xlsx")["Total por cliente"])
        self.haz(Grandes="SELECT cliente, total FROM total_por_cliente WHERE total > 25")
        self.haz(Detalle="SELECT cliente, producto, importe * 2 AS total FROM v")
        got = self.rows("f.xlsx")
        self.assertEqual((got["Grandes"][1:], got["Total por cliente"][1:]), ([["Ana", 300], ["Eva", 40], ["Luis", 60]],) * 2)

    def test_una_suya_con_ese_nombre_se_respeta(self):
        self.haz(Detalle="SELECT cliente, producto, importe AS total FROM v")
        self.haz(Total_por_cliente="SELECT cliente, SUM(total) AS total, COUNT(*) AS compras FROM detalle GROUP BY cliente")
        self.haz(Detalle="SELECT cliente, producto, importe AS total FROM v WHERE cliente <> 'Eva'")
        self.assertEqual(self.rows("f.xlsx")["Total por cliente"], [["Cliente", "Total", "Compras"], ["Ana", 150, 2], ["Luis", 30, 1]])

    def test_en_otro_excel_se_avisa(self):
        self.haz(A=self.A)
        self.haz("g.xlsx", Resumen="SELECT SUM(importe) AS suma FROM a")
        self.assertIn("«Resumen» de g.xlsx", self.haz(A=self.A2))

    def test_una_cuenta_que_no_sale_no_se_olvida(self):
        with self.assertRaises(T.ToolError):
            self.haz(Deudas="SELECT cliente, SUM(debe) AS d FROM v GROUP BY cliente")
        self.assertEqual([s for s, _ in self.ctx.extras["cuentas_sin_salir"]], ["Deudas"])
        self.haz(Media="SELECT AVG(importe) AS m FROM v")
        self.assertEqual([s for s, _ in self.ctx.extras["cuentas_sin_salir"]], ["Deudas"])
        self.haz(Lo_que_deben="SELECT cliente, SUM(importe) AS d FROM v GROUP BY cliente")       # la misma cuenta, con otro nombre
        self.assertEqual(self.ctx.extras["cuentas_sin_salir"], [])


class LaSumaContraLoQueHay(unittest.TestCase):
    """«WHERE receta * unidades > lo que hay»: cada receta por separado siempre alcanza. Contestó «no hace falta comprar nada» y faltaban tres ingredientes."""
    HOJAS = [("Recetas", ["producto", "harina", "queso", "sal"], [["Pan", 70, 0, 1], ["Pandebono", 10, 60, 1], ["Torta", 300, 0, 2]]),
             ("Pedido", ["cliente", "producto", "unidades", "vigente"], [["Ana", "Pan", 500, "sí"], ["Luis", "Pan", 100, "sí"], ["Ana", "Pandebono", 200, "sí"], ["Eva", "Torta", 40, "sí"], ["Eva", "Pan", 900, "no"]]),
             ("Inventario", ["ingrediente", "cantidad", "unidad"], [["harina", 50000, "g"], ["queso", 12500, "g"], ["sal", 5000, "g"]]),
             ("Gastos", ["area", "concepto", "importe"], [["Ventas", "viaje", 50], ["Ventas", "hotel", 70], ["Taller", "broca", 30]]),
             ("Areas", ["area", "presupuesto"], [["Ventas", 100], ["Taller", 90]])]
    CRUCE = " FROM recetas_filas rf JOIN pedido p ON rf.producto = p.producto LEFT JOIN inventario i ON rf.columna = i.ingrediente "
    USO = "rf.valor * p.unidades"

    def out(self, sql):
        db, out, notes = TB.run([], [("x", sql)], before=[(n, h, [list(r) for r in rows]) for n, h, rows in self.HOJAS])
        self.addCleanup(db.close)
        return [dict(zip(out[0][1], r)) for r in out[0][2]], " ".join(notes)

    def falta(self, sql):
        rows, notes = self.out(sql)
        return {r.get("Ingrediente") or r.get("Columna"): r["Falta"] for r in rows}, notes

    def setUp(self):
        # las recetas de esta clase no vienen de un archivo: la puesta a lo largo se hace aquí
        largo = [[r[0], c, v] for r in self.HOJAS[0][2] for c, v in zip(("harina", "queso", "sal"), r[1:])]
        self.HOJAS = self.HOJAS + [("Recetas_filas", ["producto", "columna", "valor"], largo)]

    def test_da_igual_como_lo_pregunte(self):
        uso, cruce, fin = self.USO, self.CRUCE, " GROUP BY rf.columna"
        for sql in ("SELECT rf.columna, SUM(%s) AS total, i.cantidad%sWHERE (i.cantidad IS NULL OR (%s) > i.cantidad) AND p.vigente = 'sí'%s" % (uso, cruce, uso, fin),
                    "SELECT rf.columna, SUM(%s) AS total%sWHERE p.vigente = 'sí' AND %s > i.cantidad%s ORDER BY total DESC" % (uso, cruce, uso, fin),
                    "SELECT rf.columna, SUM(%s) AS total%sWHERE i.cantidad < rf.valor*p.unidades AND p.vigente = 'sí'%s" % (uso, cruce, fin),
                    "SELECT rf.columna, SUM(%s) AS total%sWHERE total > i.cantidad AND p.vigente = 'sí'%s" % (uso, cruce, fin),
                    "SELECT rf.columna, SUM(%s) AS total%sWHERE p.vigente = 'sí' AND SUM(%s) > i.cantidad%s" % (uso, cruce, uso, fin),
                    "SELECT rf.columna, %s AS total, i.cantidad%sWHERE p.vigente = 'sí' AND %s > i.cantidad" % (uso, cruce, uso),
                    "SELECT rf.columna, %s - i.cantidad AS falta%sWHERE p.vigente = 'sí'%s HAVING falta > 0" % (uso, cruce, fin),
                    "SELECT rf.columna, SUM(%s) AS total%sWHERE p.vigente = 'sí'%s HAVING i.cantidad IS NULL OR total > i.cantidad" % (uso, cruce, fin),
                    "SELECT rf.columna, SUM(%s) AS total%sWHERE p.vigente = 'sí'%s HAVING SUM(%s) > i.cantidad" % (uso, cruce, fin, uso)):
            with self.subTest(sql=sql):
                self.assertEqual(self.falta(sql)[0], {"harina": 6000})      # 42.000 + 2.000 + 12.000 y hay 50.000; con el pedido cancelado serían muchos más

    def test_se_dice_lo_que_se_ha_cambiado(self):
        self.assertIn("he comparado la suma de todos", self.out("SELECT rf.columna, SUM(%s) AS t%sWHERE %s > i.cantidad AND p.vigente = 'sí' GROUP BY rf.columna" % (self.USO, self.CRUCE, self.USO))[1])
        self.assertNotIn("he comparado", self.out("SELECT rf.columna, SUM(%s) AS t%sWHERE p.vigente = 'sí' GROUP BY rf.columna HAVING t > i.cantidad" % (self.USO, self.CRUCE))[1])

    def test_por_producto_se_avisa_con_las_cifras(self):
        for fin in ("", " GROUP BY rf.producto, rf.columna"):
            cond = "HAVING SUM(%s) > i.cantidad" if fin else "AND %s > i.cantidad"
            sql = "SELECT rf.producto, rf.columna, %s AS t%sWHERE p.vigente = 'sí' %s" % ("SUM(%s)" % self.USO if fin else self.USO, self.CRUCE, fin + " " + cond % self.USO)
            rows, notes = self.out(sql)
            self.assertEqual(rows, [], sql)
            self.assertIn("NO alcanza: harina (hacen falta 56000 y hay 50000)", notes)

    def test_un_presupuesto_gasto_a_gasto(self):
        sql = "SELECT g.area, SUM(g.importe) AS gastado, a.presupuesto FROM gastos g JOIN areas a ON g.area = a.area WHERE g.importe > a.presupuesto GROUP BY g.area"
        rows, notes = self.out(sql)
        self.assertEqual(rows, [])
        self.assertIn("sí pasan: Ventas (120, y el tope es 100)", notes)
        self.assertNotIn("tope", self.out(sql.replace("SUM(g.importe) AS gastado", "COUNT(*) AS n"))[1])        # quiere los gastos sueltos

    def test_lo_que_ya_estaba_bien_no_se_toca(self):
        rows, notes = self.out("SELECT n.columna, n.t - i.cantidad AS falta FROM (SELECT rf.columna, SUM(rf.valor * p.unidades) AS t FROM recetas_filas rf JOIN pedido p ON rf.producto = p.producto "
                               "WHERE p.vigente = 'sí' GROUP BY rf.columna) n JOIN inventario i ON n.columna = i.ingrediente WHERE n.t > i.cantidad")
        self.assertEqual((rows, "separado" in notes), ([{"Columna": "harina", "Falta": 6000}], False))
        self.assertEqual(self.out("SELECT ingrediente FROM inventario WHERE cantidad < 6000")[0], [{"Ingrediente": "sal"}])

    def test_uno_cualquiera_del_grupo(self):
        notes = self.out("SELECT area, importe, COUNT(*) AS n FROM gastos GROUP BY area")[1]
        self.assertIn("«Importe» no está sumado, y en «Ventas» hay varios valores (de 50 a 70)", notes)
        self.assertIn("«Concepto» tiene varios valores en «Ventas» (hotel, viaje…)", self.out("SELECT area, concepto, SUM(importe) AS t FROM gastos GROUP BY area")[1])
        for bien in ("SELECT area, concepto, MAX(importe) AS mayor FROM gastos GROUP BY area", "SELECT g.area, a.presupuesto, SUM(g.importe) AS t FROM gastos g JOIN areas a ON a.area = g.area GROUP BY g.area",
                     "SELECT CASE WHEN importe > 40 THEN 'grande' ELSE 'chico' END AS tipo, COUNT(*) AS n FROM gastos GROUP BY tipo", "SELECT area, SUM(importe) AS t FROM gastos GROUP BY 1 ORDER BY 2 DESC"):
            self.assertNotIn("varios valores", self.out(bien)[1], bien)

    def test_offset_sin_limit(self):
        self.assertEqual(len(self.out("SELECT area FROM gastos OFFSET 1")[0]), 2)
        self.assertEqual(len(self.out("SELECT area FROM gastos LIMIT 1 OFFSET 1")[0]), 1)


class ElTotalDeCadaCliente(ConCarpeta):
    """Una docena de formas de pedir lo que debe cada cliente: cinco daban una cifra falsa que parecía buena, y una lo multiplicaba todo por todo."""
    BIEN = [["Ana", 11000], ["Eva", 5000], ["Luis", 1700]]
    J = " FROM pedidos p JOIN precios r ON p.producto = r.producto "

    def setUp(self):
        super().setUp()
        for n, rows in {"Pedidos": [["cliente", "producto", "cantidad"], ["Ana", "Pan", 10], ["Ana", "Torta", 2], ["Luis", "Pan", 5], ["Luis", "Rollo", 4], ["Eva", "Torta", 1]],
                        "Precios": [["producto", "precio"], ["Pan", 100], ["Torta", 5000], ["Rollo", 300]],
                        "Descuentos": [["cliente", "descuento"], ["Ana", 0.1], ["Luis", 0], ["Eva", 0.05]],
                        "IVA": [["iva"], [0.19]],
                        "Facturas": [["numero", "vence", "pagada"], ["F1", ("d", "2026-12-30"), "no"], ["F2", ("d", "2027-01-15"), "no"], ["F3", ("d", "2026-12-01"), "sí"], ["F4", ("d", "2026-12-20"), ""]]}.items():
            office.write_sheets(self.at(n + ".xlsx"), [("Hoja1", rows)])

    def out(self, sql, *files):
        db, out, notes = TB.run([self.at(f + ".xlsx") for f in files or ("Pedidos", "Precios")], [("x", sql)])
        self.addCleanup(db.close)
        return out[0][2], " ".join(notes)

    def test_la_suma_por_un_precio_cualquiera(self):
        for x in ("SUM(p.cantidad) * r.precio", "r.precio * SUM(p.cantidad)", "SUM(p.cantidad) * SUM(r.precio)", "SUM(p.cantidad)*AVG(r.precio)", "SUM(p.cantidad * r.precio)", "SUM(r.precio)"):
            self.assertEqual(self.out("SELECT p.cliente, %s AS total%sGROUP BY p.cliente ORDER BY 1" % (x, self.J))[0], self.BIEN, x)
        got, notes = self.out("SELECT p.cliente, ROUND(SUM(p.cantidad) * r.precio * 0.9, 0) AS total%sGROUP BY 1 HAVING SUM(p.cantidad) * r.precio > 2000 ORDER BY 1" % self.J)
        self.assertEqual(got, [["Ana", 9900], ["Eva", 4500]])
        self.assertIn("he multiplicado cada renglón y luego he sumado", notes)

    def test_lo_que_es_igual_en_todo_el_grupo_no_se_toca(self):
        for sql, bien in (("SELECT p.producto, SUM(p.cantidad) * r.precio AS total%sGROUP BY p.producto ORDER BY 1" % self.J, [["Pan", 1500], ["Rollo", 1200], ["Torta", 15000]]),
                          ("SELECT p.cliente, SUM(p.cantidad * r.precio) * (1 - d.descuento) AS total%sJOIN descuentos d ON d.cliente = p.cliente GROUP BY p.cliente ORDER BY 1" % self.J, [["Ana", 9900], ["Eva", 4750], ["Luis", 1700]])):
            got, notes = self.out(sql, "Pedidos", "Precios", "Descuentos")
            self.assertEqual(got, bien)
            self.assertNotIn("«x»", notes)

    def test_lo_que_queda_fuera_de_la_suma(self):
        self.assertIn("«Precio» no está sumado, y en «Luis» hay varios valores (de 100 a 300)", self.out("SELECT p.cliente, SUM(p.cantidad) + r.precio AS t%sWHERE p.cliente <> 'Ana' GROUP BY p.cliente" % self.J)[1])

    def test_dos_tablas_sin_decir_como_se_cruzan(self):
        for frm in ("pedidos p, precios r", "pedidos p JOIN precios r"):
            got, notes = self.out("SELECT p.cliente, SUM(p.cantidad * r.precio) AS total FROM %s GROUP BY p.cliente ORDER BY 1" % frm)
            self.assertEqual(got, self.BIEN)
            self.assertIn("he añadido p.producto = r.producto", notes)
        self.assertEqual(self.out("SELECT p.cliente, SUM(p.cantidad * r.precio) AS total FROM pedidos p, precios r WHERE p.cliente = 'Ana' OR p.cliente = 'Eva' GROUP BY 1 ORDER BY 1")[0], self.BIEN[:2])
        self.assertIn("no dice cómo se cruzan", self.out("SELECT COUNT(*) AS n FROM precios r, facturas f", "Precios", "Facturas")[1])
        for bien in ("SELECT p.cliente, SUM(p.cantidad * r.precio) AS total FROM pedidos p, precios r WHERE r.producto = p.producto GROUP BY 1", "SELECT cliente, precio FROM pedidos p JOIN precios r ON p.producto LIKE r.producto || '%'",
                     "SELECT p.cliente, r.precio FROM pedidos p CROSS JOIN precios r", "SELECT p.cliente, r.precio FROM pedidos p JOIN precios r ON 1 = 1", "SELECT p.cliente, i.iva FROM pedidos p, iva i", "SELECT cliente, precio FROM pedidos JOIN precios USING (producto)"):
            self.assertNotIn("se cruzan", self.out(bien, "Pedidos", "Precios", "IVA")[1], bien)

    def test_una_fecha_escrita_en_la_consulta(self):
        for d in ("2027-01-05", "05/01/2027", "5/1/2027", "5 de enero de 2027", "05-01-2027"):
            self.assertEqual(self.out("SELECT numero FROM facturas WHERE vence < '%s' AND pagada = 'no'" % d, "Facturas")[0], [["F1"]], d)
        self.assertEqual(self.out("SELECT numero FROM facturas WHERE vence BETWEEN '15/12/2026' AND '31/12/2026'", "Facturas")[0], [["F1"], ["F4"]])
        self.assertEqual(self.out("SELECT numero FROM facturas WHERE vence IN ('30/12/2026', '1/12/2026')", "Facturas")[0], [["F1"], ["F3"]])

    def test_las_casillas_en_blanco_que_no_entran(self):
        self.assertIn("no entran 1 de facturas que tienen «pagada» en blanco (F4)", self.out("SELECT numero FROM facturas WHERE pagada = 'no'", "Facturas")[1])
        for bien in ("pagada = 'sí'", "pagada = 'no' OR pagada IS NULL", "pagada <> 'sí'", "COALESCE(pagada, 'no') = 'no'"):
            self.assertNotIn("en blanco", self.out("SELECT numero FROM facturas WHERE %s" % bien, "Facturas")[1], bien)


if __name__ == "__main__":
    unittest.main()
