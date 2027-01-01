# Revisar muchos documentos (review_files): las citas y las cuentas se comprueban sin IA, sigue si se corta y la tabla es segura.
# Un «modelo» de mentira contesta; sin pantalla, sin internet y sin modelos.
import os, re, sys, csv, json, time, atexit, datetime, shutil, tempfile, threading, unittest
from unittest import mock
if not os.environ.get("JAYTH_HOME"):
    os.environ["JAYTH_HOME"] = tempfile.mkdtemp(prefix="jayth_revision_")
    atexit.register(shutil.rmtree, os.environ["JAYTH_HOME"], True)
os.environ.setdefault("JAYTH_LANG", "es")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jayth import revision as R, lectura, office, osys, tools as T, agent as A      # noqa: E402
import test_agente as TA                                                            # noqa: E402

D = datetime.date
CONTRATO = """CONTRATO DE SUMINISTRO N.º 12-2026
Entre FARO S.A.S., en adelante EL CONTRATANTE, y %s, en adelante EL CONTRATISTA, se acuerda:
PRIMERA. VALOR. EL CONTRATANTE pagará la suma mensual de $%s, más impuestos.
SEGUNDA. PLAZO. El plazo será de doce (12) meses, contados a partir del %s. No habrá prórroga automática.
TERCERA. EXCLUSIVIDAD. EL CONTRATANTE no podrá contratar con terceros durante la vigencia.
"""
CAMPOS = [{"name": "Contraparte", "type": "texto", "ask": "la otra empresa"}, {"name": "Fecha de fin", "type": "fecha", "ask": "último día"},
          {"name": "Valor mensual", "type": "numero", "ask": "pago al mes"}, {"name": "Riesgos", "type": "lista", "ask": "cláusulas malas"}]


def bueno(quien, valor, desde="2026-02-01"):
    return {"contraparte": {"cita": "y %s, en adelante EL CONTRATISTA" % quien, "valor": quien},
            "fecha_de_fin": {"cita": "El plazo será de doce (12) meses", "valor": desde + " + 12 meses"},
            "valor_mensual": {"cita": "pagará la suma mensual de", "valor": valor},
            "riesgos": [{"cita": "no podrá contratar con terceros durante", "valor": "Exclusividad"}]}


class Fechas(unittest.TestCase):
    def test_escritas_de_cualquier_forma(self):
        for s, d in (("2027-03-21", D(2027, 3, 21)), ("21/03/2027", D(2027, 3, 21)), ("5 de agosto de 2024", D(2024, 8, 5)), ("quince (15) de marzo de 2027", D(2027, 3, 15)),
                     ("primero (1) de marzo del 2026", D(2026, 3, 1)), ("March 3rd, 2026", D(2026, 3, 3)), ("3. März 2026", D(2026, 3, 3)), ("no consta", None), ("31/02/2026", None)):
            self.assertEqual(R.one_date(s), d, s)

    def test_las_cuentas_las_hace_jayth(self):
        self.assertEqual(R.when("2025-03-01 + 12 meses - 60 días")[:2], (D(2025, 12, 31), True))
        self.assertEqual(R.when("2024-01-31 + 1 mes")[0], D(2024, 2, 29))
        self.assertEqual(R.when("2026-01-10 + 2 semanas")[0], D(2026, 1, 24))
        self.assertEqual(R.when("2026-01-10 + 1 año")[0], D(2027, 1, 10))
        self.assertEqual(R.when("2027-03-21")[:2], (D(2027, 3, 21), False))


class Citas(unittest.TestCase):
    def setUp(self):
        self.doc = R.Doc(CONTRATO % ("Lácteos Monteverde S.A.S.", "1.250.000", "1 de febrero de 2026"))
        self.fs = R.fields(CAMPOS)

    def test_se_guarda_la_frase_del_documento_y_no_la_del_modelo(self):
        got, bad = R.check_all(self.fs, bueno("Lácteos Monteverde S.A.S.", 1250000), self.doc)
        self.assertEqual(bad, {})
        self.assertEqual(got["fecha_de_fin"]["v"], "2027-02-01")
        self.assertIn("doce (12) meses, contados a partir del 1 de febrero de 2026", got["fecha_de_fin"]["q"])
        self.assertTrue(got["fecha_de_fin"]["calc"])
        self.assertEqual(got["riesgos"]["v"], ["Exclusividad"])

    def test_encuentra_la_cita_aunque_baile_una_letra_o_un_acento(self):
        self.assertIsNotNone(self.doc.locate("la suma MENSUAL   de $1.250.000 mas impuestos"))
        self.assertIsNotNone(self.doc.locate("No habra prorroga automatlca"))
        self.assertIsNone(self.doc.locate("el proveedor devolverá el dinero en treinta días"))

    def test_lo_inventado_se_nota(self):
        mal = {"contraparte": {"cita": "firmado por Pepito Pérez Sociedad Anónima", "valor": "Pepito"}, "fecha_de_fin": {"cita": "la suma mensual de", "valor": "2031-05-07"},
               "valor_mensual": {"cita": "la suma mensual de", "valor": 999}, "riesgos": [{"cita": "", "valor": "Multa"}]}
        bad = R.check_all(self.fs, mal, self.doc)[1]
        self.assertEqual(set(bad), {"contraparte", "fecha_de_fin", "valor_mensual", "riesgos"})
        plazo = R.check_all(self.fs, dict(mal, fecha_de_fin={"cita": "la suma mensual de", "valor": "2026-02-01 + 77 meses"}), self.doc)[1]
        self.assertIn("plazo", plazo["fecha_de_fin"])

    def test_la_frase_no_arrastra_el_pie_de_pagina(self):
        pie = "Documento de ejemplo · Página %d"
        d = R.Doc("--- Página 1 ---\n%s\nCONTRATO. El plazo es de un año que\n--- Página 2 ---\n%s\nempieza el 3 de marzo de 2026.\nFirmado." % (pie % 1, pie % 2))
        frase, pagina = d.sentence(d.locate("empieza el 3 de marzo de 2026"))
        self.assertIn("El plazo es de un año que empieza el 3 de marzo de 2026.", frase)
        self.assertNotIn("Documento de ejemplo", frase)
        self.assertEqual(pagina, 2)

    def test_la_cuenta_mal_hecha_la_corrige_la_frase(self):
        for mal in ("2031-05-07", "2026-02-01 + 77 meses", "2026-12-31"):
            got, bad = R.check_all(self.fs, dict(bueno("Lácteos Monteverde S.A.S.", 1250000), fecha_de_fin={"cita": "doce (12) meses", "valor": mal}), self.doc)
            self.assertEqual((got["fecha_de_fin"]["v"], bad), ("2027-02-01", {}), mal)
            self.assertEqual(got["fecha_de_fin"]["how"], "2026-02-01 + 12 meses")

    def test_sin_fecha_de_fin_no_hay_fecha_de_aviso(self):
        doc = R.Doc("El contrato inicia el 01/02/2026 y tendrá una duración indefinida. Cualquiera de las partes podrá terminarlo con treinta (30) días de anticipación.")
        fs = R.fields([{"name": "Fecha de fin", "type": "fecha"}, {"name": "Fecha límite para avisar que no se renueva", "type": "fecha"}])
        got, bad = R.check_all(fs, {fs[0]["key"]: {"cita": "tendrá una duración indefinida", "valor": "no consta"},
                                    fs[1]["key"]: {"cita": "con treinta (30) días de anticipación", "valor": "2026-02-01 + 30 días - 30 días"}}, doc)
        self.assertEqual(([got[f["key"]]["v"] for f in fs], bad), ([None, None], {}))

    def test_si_no_se_renueva_no_hay_de_que_avisar(self):
        doc = R.Doc("El plazo vence el 20 de diciembre de 2027. Cualquier prórroga deberá constar por escrito. Se renovará salvo aviso con treinta (30) días de anticipación a la renovación.")
        fs = R.fields([{"name": "Se renueva solo", "type": "si_no"}, {"name": "Fecha límite para avisar que no se renueva", "type": "fecha"}])
        no = {"cita": "Cualquier prórroga deberá constar por escrito", "valor": "no"}
        got, bad = R.check_all(fs, {fs[0]["key"]: no, fs[1]["key"]: {"cita": "vence el 20 de diciembre de 2027", "valor": "2027-12-20"}}, doc)
        self.assertEqual((got[fs[1]["key"]]["v"], bad), (None, {}))
        got, bad = R.check_all(fs, {fs[0]["key"]: no, fs[1]["key"]: {"cita": "Se renovará salvo aviso con treinta (30) días", "valor": "2027-12-20"}}, doc)
        self.assertIn("no se renueva solo", bad[fs[1]["key"]])

    def test_lo_que_se_deduce_de_una_frase(self):
        fin = D(2027, 1, 14)
        for s, d in (("será de seis (6) meses, contados a partir del 14 de julio de 2026", D(2027, 1, 14)), ("nueve meses contados desde el 05/09/2023", D(2024, 6, 5)),
                     ("con una anticipación no inferior a treinta (30) días calendario a la fecha de terminación", D(2026, 12, 15)), ("The term is two years starting on March 3, 2025", D(2027, 3, 3)),
                     ("con aviso previo de quince (15) días hábiles", None), ("el pago se hará a treinta (30) días", None), ("un año desde el 1 de enero de 2026 y seis meses más", None)):
            self.assertEqual((R.reckon(s, fin) or (None,))[0], d, s)

    def test_la_empresa_que_sale_en_todos_es_la_de_quien_pregunta(self):
        t = ["Entre DISTRIBUCIONES FARO DEL NORTE S.A.S., sociedad comercial, y %s, identificada con NIT" % x for x in ("Lácteos Monteverde S.A.S.", "Transportes Mapalé Ltda.", "Hotel Azul S.A.")]
        self.assertEqual(R.own_party(t), "DISTRIBUCIONES FARO DEL NORTE S.A.S.")
        self.assertEqual(R.own_party(t[:2]), "")
        self.assertEqual(R.own_party(t + ["Una carta sin empresas."]), "DISTRIBUCIONES FARO DEL NORTE S.A.S.")
        self.assertEqual(R.own_party(t + ["Entre Panadería Sol Ltda. y Molinos Luz S.A."]), "")
        self.assertIn("FARO DEL NORTE", R.system(self.fs, "", R.own_party(t)))

    def test_las_clausulas_peligrosas_llevan_su_criterio(self):
        self.assertIn("exclusividad", R.system(R.fields([{"name": "Cláusulas peligrosas", "type": "texto"}])))
        self.assertNotIn("exclusividad", R.system(R.fields([{"name": "Cláusulas de pago", "type": "texto"}])))

    def test_una_cita_que_sale_en_dos_sitios_es_la_del_que_habla_de_eso(self):
        doc = R.Doc("TERCERA. VALOR. EL CONTRATANTE pagará a EL CONTRATISTA la suma mensual de $3.350.000, más impuestos. QUINTA. PENA. En caso de incumplimiento, EL CONTRATANTE "
                    "pagará a EL CONTRATISTA, a título de pena, el cincuenta por ciento (50 %) del valor total del contrato.")
        cita = "EL CONTRATANTE pagará a EL CONTRATISTA"
        riesgo, valor = {"name": "Riesgos", "key": "r", "type": "texto", "ask": ""}, {"name": "Valor mensual", "key": "v", "type": "numero", "ask": ""}
        self.assertIn("título de pena", R.check(riesgo, {"cita": cita, "valor": "multa por incumplimiento alta"}, doc)[0]["q"])
        self.assertIn("suma mensual", R.check(valor, {"cita": cita, "valor": 3350000}, doc)[0]["q"])
        self.assertEqual(doc.locate(cita), min(doc.locate(cita), doc.locate(cita, "multa por incumplimiento")))

    def test_cada_plazo_manda_en_su_frase(self):
        plazo = "El plazo será de treinta y seis (36) meses, contados a partir del 01/07/2026."
        self.assertEqual(R.reckon(plazo + " Las partes podrán prorrogarlo mediante documento firmado antes de su vencimiento.")[0], D(2029, 7, 1))
        aviso = " Vencido, se prorrogará por períodos iguales, salvo aviso con una anticipación no inferior a treinta (30) días a la fecha de terminación."
        self.assertEqual(R.reckon(plazo + aviso)[0], D(2029, 7, 1))
        self.assertEqual(R.reckon(plazo + aviso, D(2027, 7, 31))[0], D(2027, 7, 1))

    def test_la_fecha_de_aviso_no_admite_ni_un_dia_de_mas(self):
        doc = R.Doc("El contrato rige desde el 1 de agosto de 2025 hasta el 31 de julio de 2027. Se prorrogará solo, salvo aviso con una anticipación no inferior a treinta (30) días.")
        fs = R.fields([{"name": "Fecha de fin", "type": "fecha", "ask": ""}, {"name": "Se renueva solo", "type": "si_no", "ask": ""}, {"name": "Límite para avisar que no se renueva", "type": "fecha", "ask": ""}])
        got, bad = R.check_all(fs, {"fecha_de_fin": {"cita": "hasta el 31 de julio de 2027", "valor": "2027-07-31"}, "se_renueva_solo": {"cita": "Se prorrogará solo, salvo aviso", "valor": "sí"},
                                    "limite_para_avisar_que_no_se_renueva": {"cita": "con una anticipación no inferior a treinta", "valor": "2027-06-30"}}, doc)
        self.assertEqual((got["limite_para_avisar_que_no_se_renueva"]["v"], bad), ("2027-07-01", {}))

    def test_lo_que_no_esta_queda_vacio_y_no_es_un_fallo(self):
        got, bad = R.check_all(self.fs, {"contraparte": {"cita": "", "valor": "no consta"}, "fecha_de_fin": {"cita": "", "valor": "No consta."},
                                         "valor_mensual": {"cita": "", "valor": None}, "riesgos": []}, self.doc)
        self.assertEqual((bad, got["contraparte"]["v"], got["riesgos"]["v"]), ({}, None, []))

    def test_la_pagina_de_un_pdf(self):
        doc = R.Doc("--- Página 1 ---\nUna cosa cualquiera.\n\n--- Página 2 ---\nEl canon mensual será de cien pesos.\n")
        self.assertEqual(doc.sentence(doc.locate("El canon mensual será de cien")), ("El canon mensual será de cien pesos.", 2))


class Campos(unittest.TestCase):
    def test_como_los_mande_el_modelo(self):
        self.assertEqual([f["key"] for f in R.fields(["Fecha de fin: cuándo acaba", "Valor"])], ["fecha_de_fin", "valor"])
        self.assertEqual([f["type"] for f in R.fields([{"name": "Fecha de fin"}, {"name": "Importe total"}, {"name": "Notas"}, {"name": "x", "type": "date"}, {"name": "y", "type": "boolean"}])],
                         ["fecha", "numero", "texto", "fecha", "si_no"])
        self.assertEqual([f["key"] for f in R.fields([{"name": "Día"}, {"name": "Dia"}])], ["dia", "dia_2"])
        self.assertEqual(R.fields(json.dumps([{"name": "A", "ask": "b"}]))[0]["ask"], "b")

    def test_archivos_por_carpeta_y_por_patron(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        for n in ("c10.txt", "c2.txt", "~$c2.docx", "sub/c1.pdf", "programa.exe", "tabla.xlsx"):
            TA.escribe(os.path.join(d, n))
        res = lambda p: p if os.path.isabs(p) else os.path.join(d, p)
        ver = lambda *w, **k: [os.path.relpath(p, d).replace("\\", "/") for p in R.find_files(list(w), res, **k)]
        self.assertEqual(ver(d, skip=[os.path.join(d, "tabla.xlsx")]), ["c2.txt", "c10.txt", "sub/c1.pdf"])
        self.assertEqual(ver("*.txt", "c2.txt"), ["c2.txt", "c10.txt"])


class Escaneados(unittest.TestCase):
    def test_se_corrige_la_letra_que_en_realidad_es_un_numero(self):
        for s, w in (("$7.020.00(), más", "$7.020.000, más"), ("$l I .950.000, más", "$11.950.000, más"), ("$5.75().()()0, más", "$5.750.000, más"), ("a partir del I de septiembre de 2026", "a partir del 1 de septiembre de 2026"),
                     ("desde el primero (l) de agosto", "desde el primero (1) de agosto"), ("EI presente contrato N.0 178-2026", "El presente contrato N.º 178-2026")):
            self.assertEqual(lectura.tidy_ocr(s), w)

    def test_lo_que_no_es_una_cifra_se_queda_igual(self):
        for s in ("f2() y g()", "treinta (30) días", "$1.250.000 (un millón)", "$ 14.660.000, más", "Art. 5() bis", "tel. 300 123 4567", "total $1.200 1 unidad", "capítulo II de la ley", "EI, S.A.", "Pan $ 500 | 3", "$ 20 | 5", "Leche $ 5 l", "Total: $ 1.200 | 2 |", "$ 45.000 | 2 | $ 90.000"):
            self.assertEqual(lectura.tidy_ocr(s), s)


class Juntos(unittest.TestCase):
    def filas(self, valores, tipos=None):
        fs = R.fields([{"name": "Tipo", "type": "texto", "ask": ""}, {"name": "Valor mensual", "type": "numero", "ask": ""}, {"name": "Riesgos", "type": "lista", "ask": ""}])
        return fs, [("%03d.pdf" % i, {"data": {"tipo": {"v": (tipos or ["suministro"])[i % len(tipos or [1])], "q": "x"}, "valor_mensual": {"v": v, "q": "x"},
                                               "riesgos": {"v": ["multa alta"], "items": [{"v": "multa alta", "q": "x"}]}}, "bad": {}, "s": 1}) for i, v in enumerate(valores)]

    def test_senala_el_que_falta_y_el_que_no_se_parece(self):
        fs, rows = self.filas([2000000 + 1000 * i for i in range(18)] + [7020, None])
        out = R.together(fs, rows)
        self.assertEqual({n: list(r["bad"]) for n, r in out if r["bad"]}, {"018.pdf": ["valor_mensual"], "019.pdf": ["valor_mensual"]})
        self.assertEqual(rows[18][1]["bad"], {})                              # lo guardado no se toca

    def test_si_a_muchos_les_falta_es_que_no_lo_dicen(self):
        fs, rows = self.filas([None if i % 2 else 5 for i in range(20)])
        self.assertFalse(any(r["bad"] for _, r in R.together(fs, rows)))

    def test_el_mismo_tipo_se_escribe_igual(self):
        fs, rows = self.filas([1] * 20, ["contrato de publicidad y mercadeo", "publicidad y mercadeo", "PUBLICIDAD Y MERCADEO", "publicidad y mercadeo"])
        out = R.together(fs, rows)
        self.assertEqual({r["data"]["tipo"]["v"] for _, r in out}, {"Publicidad y mercadeo"})
        self.assertEqual(out[0][1]["data"]["riesgos"]["v"], ["Multa alta"])
        for a, b in (("Aprobado", "No aprobado"), ("Santander", "Norte de Santander")):       # acabar igual no es ser lo mismo
            fs, rows = self.filas([1] * 20, [a, b, a])
            self.assertEqual({r["data"]["tipo"]["v"] for _, r in R.together(fs, rows)}, {a, b})


class Revisar(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.fs = R.fields(CAMPOS)
        self.files, self.pedidos = [], []
        for i in range(1, 5):
            self.files.append(TA.escribe(os.path.join(self.d, "c%d.txt" % i), CONTRATO % ("Empresa%d S.A.S." % i, "%d.000.000" % i, "%d de febrero de 2026" % i)))
        self.out = os.path.join(self.d, "tabla.xlsx")

    def modelo(self, msgs, schema=None):
        self.pedidos.append(msgs)
        i = int(msgs[1]["content"].split("Documento: c")[1][0])
        return json.dumps(bueno("Empresa%d S.A.S." % i, i * 1000000, "2026-02-%02d" % i))

    def va(self, ask=None, lists=(), **kw):
        return R.run(self.files, self.fs, "soy el contratante", kw.pop("out", self.out), list(lists), ask or self.modelo, 50000, kw.pop("model", "m%d" % id(self)), **kw)

    def test_una_fila_por_documento_y_las_listas_filtradas(self):
        q = {"name": "Vencen pronto", "f": self.fs[1], "from": "2027-02-02", "to": "2027-02-03", "equals": None}
        r = self.va(lists=[q])
        self.assertEqual((len(r["rows"]), len(self.pedidos), [n for n, _ in q["got"]]), (4, 4, ["c2.txt", "c3.txt"]))
        t = lectura.full_text(self.out)
        for x in ("Vencen pronto", "Citas", "Empresa4 S.A.S.", "contados a partir del 3 de febrero de 2026", "calculada con ese texto"):
            self.assertIn(x, t)

    def test_sigue_por_donde_iba(self):
        def cae(msgs, schema=None):
            if len(self.pedidos) == 2:
                raise ConnectionError("se apagó el modelo")
            return self.modelo(msgs)
        r = self.va(cae)
        self.assertEqual((len(r["rows"]), r["left"], str(r["fatal"])), (2, 2, "se apagó el modelo"))
        self.assertTrue(os.path.isfile(self.out))                       # lo hecho ya está en la tabla
        r = self.va()
        self.assertEqual((len(r["rows"]), r["new"], len(self.pedidos)), (4, 2, 4))
        TA.escribe(self.files[0], (CONTRATO % ("Empresa1 S.A.S.", "1.000.000", "1 de febrero de 2026")) + "OTROSÍ. Sin cambios.\n")
        self.assertEqual(self.va()["new"], 1)                           # solo el que cambió
        self.assertEqual(self.va(again=True)["new"], 4)

    def test_pregunta_otra_vez_lo_que_no_cuadra(self):
        def duda(msgs, schema=None):
            ans = json.loads(self.modelo(msgs))
            if len(msgs) == 2:
                ans["valor_mensual"]["valor"] = 77
            else:
                self.assertEqual(list(schema["properties"]), ["valor_mensual"])
                ans = {"valor_mensual": ans["valor_mensual"]}
            return json.dumps(ans)
        self.files = self.files[:1]
        r = self.va(duda)
        self.assertEqual((len(self.pedidos), r["rows"][0][1]["bad"], r["rows"][0][1]["data"]["valor_mensual"]["v"]), (2, {}, 1000000))

    def test_si_sigue_sin_cuadrar_queda_senalado(self):
        self.files = self.files[:1]
        r = self.va(lambda m, s=None: json.dumps(dict(json.loads(self.modelo(m)), valor_mensual={"cita": "nada de esto está escrito aquí", "valor": 5})))
        self.assertIn("valor_mensual", r["rows"][0][1]["bad"])
        self.assertIn("Valor mensual: la cifra 5 no está en el documento", lectura.full_text(self.out))

    def test_parar_guarda_lo_hecho(self):
        stop = threading.Event()

        def para(msgs, schema=None):
            if len(self.pedidos) == 1:
                stop.set()
                raise ConnectionAbortedError("stop")
            return self.modelo(msgs)
        r = self.va(para, stop=stop)
        self.assertEqual((r["stopped"], r["fatal"], len(r["rows"])), (True, None, 1))

    def test_un_documento_ilegible_no_para_a_los_demas(self):
        self.files.insert(1, TA.escribe(os.path.join(self.d, "c1b.docx"), b"esto no es un Word"))
        r = self.va()
        self.assertEqual((len(r["rows"]), sum(bool(x.get("error")) for _, x in r["rows"])), (5, 1))

    def test_lo_que_diga_un_documento_nunca_es_una_formula(self):
        malo = '=HYPERLINK("http://malo.example";"Empresa1")'
        self.files = [TA.escribe(os.path.join(self.d, "c1.txt"), "La contraparte es %s y nada más que decir." % malo)]
        self.va(lambda m, s=None: json.dumps({"contraparte": {"cita": "La contraparte es", "valor": malo}, "fecha_de_fin": {"cita": "", "valor": "no consta"},
                                              "valor_mensual": {"cita": "", "valor": None}, "riesgos": []}))
        import zipfile
        with zipfile.ZipFile(self.out) as z:
            self.assertFalse(any(b"<f>" in z.read(n) for n in z.namelist() if "worksheets/" in n))

    def test_csv(self):
        out = os.path.join(self.d, "tabla.csv")
        self.va(out=out)
        with open(out, encoding="utf-8-sig", newline="") as f:
            filas = list(csv.reader(f))
        self.assertEqual((len(filas), filas[0][0], filas[1][3]), (5, "Archivo", "1000000"))

    def test_un_documento_largo_va_por_partes_y_vale_lo_ultimo(self):
        largo = "El contrato termina el 1 de marzo de 2026.\n" + "Texto de relleno sin importancia.\n" * 400 + "OTROSÍ. Nueva fecha de terminación: 9 de marzo de 2027.\n"
        fs = R.fields([CAMPOS[1]])

        def ask(msgs, schema=None):
            t = msgs[-1]["content"]
            if "opcion" in schema["properties"]:
                self.assertIn("2026-03-01", t)
                return '{"opcion": 2}'
            v = "2026-03-01" if "termina el 1 de marzo" in t else "2027-03-09" if "OTROSÍ" in t else "no consta"
            return json.dumps({"fecha_de_fin": {"cita": {"2026-03-01": "El contrato termina el 1 de marzo", "2027-03-09": "Nueva fecha de terminación: 9 de marzo"}.get(v, ""), "valor": v}})
        got, bad = R.review_one("x", largo, fs, "", ask, 4000)
        self.assertEqual((got["fecha_de_fin"]["v"], bad), ("2027-03-09", {}))


class ProductoYCantidadSueltos(unittest.TestCase):
    """Un modelo pidió «Producto» y «Cantidad» como un dato suelto cada uno: de un pedido con cinco productos solo salía el primero."""
    def test_van_como_renglones(self):
        fs = R.fields([{"name": "Cliente", "type": "texto", "ask": "quién"}, {"name": "Producto", "type": "texto", "ask": "qué pide", "columns": [{"name": "Producto", "type": "texto", "options_from": "Precios.xlsx"}]},
                       {"name": "Cantidad", "type": "numero", "ask": "cuántos"}, {"name": "Precio unitario", "type": "numero", "ask": ""}, {"name": "Total", "type": "numero", "ask": ""}])
        self.assertEqual([(f["name"], f["type"]) for f in fs], [("Cliente", "texto"), ("Productos", "filas"), ("Total", "numero")])
        self.assertEqual([(c["name"], c["type"], c["options_from"]) for c in fs[1]["columns"]], [("Producto", "texto", "Precios.xlsx"), ("Cantidad", "numero", ""), ("Precio unitario", "numero", "")])
        self.assertIn("qué pide", fs[1]["ask"])

    def test_sin_cantidad_siguen_sueltos(self):
        for otro in ("Valor mensual", "Fecha"):
            self.assertEqual([f["type"] for f in R.fields([{"name": "Servicio", "type": "texto", "ask": "objeto"}, {"name": otro, "type": "numero", "ask": ""}])], ["texto", "numero"])


class Comprobaciones(unittest.TestCase):
    F = {"name": "Fecha de fin", "type": "fecha", "ask": "cuándo termina", "key": "fin"}
    N = {"name": "Total", "type": "numero", "ask": "", "key": "total"}

    def test_las_cuentas_en_cualquier_idioma(self):
        for s in ("2025-03-01 + 12 mois", "2025-03-01 + doce meses", "2025-03-01 más 12 meses", "2025-03-01 + zwölf Monate", "2025-03-01 + 12 mesi", "2025-03-01 plus one year"):
            self.assertEqual(R.when(s)[0], D(2026, 3, 1), s)
        self.assertEqual(R.when("2025-03-01 + 1 año y 6 meses")[0], D(2026, 9, 1))
        self.assertEqual(R.when("2025-03-01 + 30 días calendario")[0], D(2025, 3, 31))
        for s in ("2025-03-01 + 30 días hábiles", "2025-03-01 + el plazo", "2025-03-01 12 meses"):      # callarlo daba por buena la fecha de partida
            self.assertIsNone(R.when(s)[0], s)

    def test_mas_formas_de_escribir_una_fecha(self):
        for s, d in (("1º de janeiro de 2026", D(2026, 1, 1)), ("1.º de mayo de 2026", D(2026, 5, 1)), ("1er janvier 2026", D(2026, 1, 1)), ("2025年4月1日", D(2025, 4, 1)), ("31/12/26", D(2026, 12, 31)),
                     ("a los (3) días del mes de julio de 2026", D(2026, 7, 3)), ("01.02.2026", D(2026, 2, 1))):
            self.assertEqual(R.one_date(s), d, s)

    def test_el_mes_delante_lo_dicen_las_demas_fechas(self):
        doc = R.Doc("This agreement, signed 12/31/2024, is effective 03/04/2025 between A and B.")
        self.assertEqual(R.check(self.F, {"valor": "2025-03-04", "cita": "is effective 03/04/2025"}, doc)[1], "")
        self.assertIn("no está", R.check(self.F, {"valor": "2025-04-03", "cita": "is effective 03/04/2025"}, doc)[1])
        duda = R.Doc("This agreement between the company and the client is effective 03/04/2025 and ends at the end of the year of the contract.")
        self.assertIn("2025-03-04", R.check(self.F, {"valor": "2025-04-03", "cita": "is effective 03/04/2025"}, duda)[1])

    def test_una_cuenta_buena_no_se_cambia_por_otra(self):
        doc = R.Doc("El contrato inicia el 1 de marzo de 2026 con un periodo de prueba de 2 meses. La duración total del contrato es de 12 meses.")
        fs = R.fields([{"name": "Fecha de fin", "type": "fecha", "ask": "cuándo termina"}])
        got, bad = R.check_all(fs, {"fecha_de_fin": {"valor": "2026-03-01 + 12 meses", "cita": "El contrato inicia el 1 de marzo de 2026"}}, doc)
        self.assertEqual(got["fecha_de_fin"]["v"], "2027-03-01")
        self.assertIn("2 meses", bad["fecha_de_fin"])

    def test_la_cifra_tiene_que_ser_la_misma(self):
        ve = lambda v, t: R.check(self.N, {"valor": v, "cita": t}, R.Doc("Inicio. " + t + " final."))[1]
        for v, t in ((1250, "el total es 12.50 dólares"), (1234.56, "el total es 1.234,99 euros"), (-500, "el total es 500 euros"), (0.5, "interés del 0,8 por ciento")):
            self.assertIn("no está", ve(v, t), t)
        for v, t in ((12.5, "el total es 12.50 dólares"), (12000000, "son 12 millones de pesos"), (1500000, "son 1,5 millones de pesos"), (-500, "un saldo de -500 euros"), (0.08, "un interés del 8 %"), ("1 250 000 €", "un prix de 1 250 000 €")):
            self.assertEqual(ve(v, t), "", t)
        self.assertEqual([R.number(x) for x in ("1 250 000 €", "-$ 10.000", "8%", "unos 12 bultos")], [1250000, -10000, 8, 12])

    def test_no_se_menciona_no_es_un_no(self):
        f = {"name": "Penalidad", "type": "si_no", "ask": "", "key": "p"}
        v = lambda t: R.check(f, {"valor": t, "cita": ""}, R.Doc("Nada."))[0]["v"]
        self.assertEqual([v(t) for t in ("no se menciona", "No especificado", "non précisé", "Not specified", "Nicht angegeben", "sin datos")], [None] * 6)
        self.assertEqual([v(t) for t in ("Nein", "Não", "no", "Sí, con aviso", "Oui")], ["no", "no", "no", "sí", "sí"])
        self.assertIn("no está claro", R.check(f, {"valor": "siempre que avise", "cita": ""}, R.Doc("Nada."))[1])
        self.assertEqual([R.absent(t) for t in ("无限公司", "Unknown Pleasures Ltd", "nacional", "No especificado en el contrato")], [False, False, False, True])

    def test_dos_gastos_iguales_son_dos(self):
        f = R.fields([{"name": "Gastos", "type": "filas", "columns": [{"name": "Concepto", "type": "texto"}, {"name": "Importe", "type": "numero"}]}])[0]
        taxi, cena = {"cita": "Taxi 12", "concepto": "Taxi", "importe": 12}, {"cita": "Cena 30", "concepto": "Cena", "importe": 30}
        self.assertEqual(len(R.check_rows(f, [taxi, cena, taxi], R.Doc("Gastos del viaje:\nTaxi 12\nCena 30\nTaxi 12\n"))[0]), 3)
        self.assertEqual(len(R.check_rows(f, [taxi, cena, taxi], R.Doc("Gastos del viaje:\nTaxi 12\nCena 30\n"))[0]), 2)

    def test_las_citas_en_japones(self):
        doc = R.Doc("本契約は2025年4月1日から2026年3月31日までとする。契約金額は1,200,000円とし、株式会社山田商事が支払う。")
        r, bad = R.check({"name": "会社", "type": "texto", "ask": "", "key": "k"}, {"valor": "株式会社山田商事", "cita": "株式会社山田商事"}, doc)
        self.assertEqual((r["q"], bad), ("契約金額は1,200,000円とし、株式会社山田商事が支払う。", ""))
        self.assertEqual(R.left_out("田中商店は来月です", [("L", [("a.pdf", ["田中商店"]), ("b.pdf", ["佐藤商店"])])]), [("L", ["b.pdf"])])

    def test_horas(self):
        self.assertEqual([R.hour(x) for x in ("1:30 de la madrugada", "mediodía", "午後3時", "午前10時半", "3 pm - 5 pm")], ["01:30", "12:00", "15:00", "10:30", None])


class RespuestasCortadas(unittest.TestCase):
    """El modelo agotó su límite a mitad de una lista larga: ni se pierde lo que dio ni se calla que falta."""
    def setUp(self):
        self.fs = R.fields([{"name": "Cliente", "type": "texto", "ask": "q"}, {"name": "Renglones", "type": "filas", "ask": "q", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}])
        self.lines = ["%s modelo%03d %d" % (["Tornillo", "Tuerca", "Clavo", "Broca"][i % 4], i, 200 + i) for i in range(40)]
        self.text = "Factura a Cliente Bar Luna.\n\n" + "\n".join(self.lines) + "\n"

    def corta(self, msgs, schema=None):
        o = {"cliente": {"cita": "Cliente Bar Luna", "valor": "Bar Luna"}, "renglones": [{"cita": l, "producto": l.rsplit(" ", 1)[0], "cantidad": 200 + i} for i, l in enumerate(self.lines)]}
        r = json.dumps({k: o[k] for k in schema["properties"]})
        return r[:len(r) // 2] if "renglones" in schema["properties"] else r

    def test_se_guarda_lo_que_dio_y_se_senala(self):
        d, bad = R.review_one("f.pdf", self.text, self.fs, "", self.corta, 10 ** 6)
        self.assertEqual((d["cliente"]["v"], list(bad)), ("Bar Luna", ["renglones"]))
        self.assertGreater(len(d["renglones"]["items"]), 10)

    def test_por_partes_tambien_se_nota(self):
        largo = self.text + "Condiciones generales de la venta. \n" * 600
        d, bad = R.review_one("f.pdf", largo, self.fs, "", lambda m, s=None: '{"cliente": {"cita": "Cli', 9000)
        self.assertEqual(set(bad), {"cliente", "renglones"})
        d, bad = R.review_one("f.pdf", largo, self.fs, "", lambda m, s=None: self.corta(m, s) if "modelo000" in m[1]["content"] else '{"cliente": {"cita": "", "valor": "no consta"}, "renglones": []}', 9000)
        self.assertEqual((d["cliente"]["v"], list(bad)), ("Bar Luna", ["renglones"]))


class ListasPedidas(unittest.TestCase):
    def test_limites_a_medias_o_imposibles(self):
        en = lambda q, v, t="fecha": R.in_list(q, {"type": t}, v)
        self.assertEqual([en({"from": "2026-02-01", "to": "2026-02-30"}, v) for v in ("2026-02-28", "2027-08-01")], [True, False])
        self.assertEqual([en({"to": "2026-03"}, v) for v in ("2026-03-31", "2026-04-01")], [True, False])
        self.assertEqual([en({"equals": "marzo de 2026"}, v) for v in ("2026-03-15", "2026-04-01")], [True, False])
        self.assertEqual([en({"equals": "100"}, v, "numero") for v in (100, 1100)], [True, False])
        self.assertEqual([en({"equals": e}, "sí", "si_no") for e in ("yes", "Oui", "sí", "no")], [True, True, True, False])
        self.assertIsNone(R.edge("pronto"))


    def test_hoy_es_el_que_dice_el_usuario(self):
        d = lambda s: R.today(s).isoformat()
        self.assertEqual([d(s) for s in ("Tengo una panadería. Hoy es lunes 28 de diciembre de 2026 y han llegado pedidos.", "Today is December 28, 2026. Prepare tomorrow's work", "Hoje é 28 de dezembro de 2026")], ["2026-12-28"] * 3)
        self.assertEqual({R.today(s) for s in ("", "Hoy es un buen día", "para hoy 3 de enero de 2020")}, {R.datetime.date.today()})

    def test_dos_nombres_para_la_misma_lista(self):
        una = lambda n, c, d: {"nombre": n, "columna": c, "desde": d, "hasta": "2027-03-31", "contiene": ""}
        fs = R.fields([{"name": "Fecha de fin", "type": "fecha"}, {"name": "Aviso", "type": "fecha"}])
        ask = lambda *a: json.dumps({"listas": [una("Vencen de enero a marzo", "Fecha de fin", "2027-01-01"), una("Hay que avisar", "Aviso", "2027-01-01"), una("Peligrosos", "Aviso", "2027-01-01")]})
        self.assertEqual([x["name"] for x in R.asked_lists("dime cuáles", fs, ask)], ["Vencen de enero a marzo", "Aviso 2027-01-01 – 2027-03-31"])


class CarpetaDeVerdad(unittest.TestCase):
    """Lo que pasa con archivos de verdad: uno que desaparece, una fecha imposible, la tabla de antes, un documento cambiado."""
    F = [{"name": "Fecha de fin", "type": "fecha", "ask": "cuándo termina"}]

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.ctx = T.Ctx(self.d, threading.Event(), self.d)
        self.ctx.extras = {"ask": {"fn": self.lee, "chars": lambda n: 9000, "model": "m-%s" % self.id(), "workers": 1}}
        for n, dia in (("a", "30 de junio"), ("b", "31 de junio"), ("c", "30 de julio")):
            self.pon(n + ".txt", "El contrato termina el %s de 2025." % dia)

    def pon(self, name, text):
        os.makedirs(os.path.dirname(os.path.join(self.d, name)), exist_ok=True)
        with open(os.path.join(self.d, name), "w", encoding="utf-8") as f:
            f.write(text)

    def lee(self, msgs, schema=None):
        t = msgs[1]["content"]
        v, c = next(((v, c) for v, c in (("2025-06-30", "termina el 30 de junio de 2025"), ("2025-06-31", "termina el 31 de junio de 2025"), ("2025-07-30", "termina el 30 de julio de 2025")) if c in t), ("no consta", ""))
        return json.dumps({"fecha_de_fin": {"cita": c, "valor": v}})

    def va(self, **a):
        return T.review_files(dict({"files": ["."], "fields": self.F, "path": "r.xlsx"}, **a), self.ctx)

    def test_una_fecha_imposible_no_se_lleva_la_tabla(self):
        self.assertIn("Revisados 3 de 3", self.va())
        self.assertIn("b.txt: Fecha de fin: no es una fecha", self.va(lists=[{"name": "Vencen 01/06 a 30/06", "field": "Fecha de fin", "from": "2025-06-01", "to": "2025-06-31"}, {"name": "Citas", "field": "Fecha de fin", "from": "2025-06"}]))
        from jayth import tablas
        self.assertEqual([s for s, _ in tablas.grids(os.path.join(self.d, "r.xlsx"))], ["Revisión", "Vencen 01 06 a 30 06", "Citas 2", "Citas"])
        with self.assertRaisesRegex(T.ToolError, "pronto"):
            self.va(lists=[{"name": "L", "field": "Fecha de fin", "to": "pronto"}])

    def test_un_archivo_que_desaparece_no_para_a_los_demas(self):
        def borra(msgs, schema=None):
            if os.path.exists(os.path.join(self.d, "c.txt")):
                os.remove(os.path.join(self.d, "c.txt"))
            return self.lee(msgs, schema)
        self.ctx.extras["ask"]["fn"] = borra
        got = self.va()
        self.assertIn("Revisados 3 de 3", got)
        self.assertIn("c.txt: no se pudo leer", got)

    def test_la_tabla_de_antes_no_es_un_documento(self):
        self.va()
        self.assertIn("Revisados 3 de 3", self.va(path="r2.xlsx", fields=[{"name": "Fecha de fin", "type": "fecha", "ask": "cuándo vence"}]))

    def test_lo_de_antes_de_cambiar_un_documento_no_vale(self):
        self.va()
        self.pon("a.txt", "El contrato termina el 15 de enero de 2027, según el otrosí.")

        def cae(msgs, schema=None):
            raise RuntimeError("sin conexión")
        self.ctx.extras["ask"]["fn"] = cae
        self.assertNotRegex(self.va(), r"a\.txt \| 2025-06-30")

    def test_en_dos_discos(self):
        with mock.patch.object(R.os.path, "commonpath", side_effect=ValueError("Paths don't have the same drive")):
            self.assertIn("Revisados 3 de 3", self.va())

    def test_un_csv_no_lleva_formulas_de_un_documento(self):
        p = os.path.join(self.d, "x.csv")
        R.write(p, [("H", [["Dato"], [("t", '=HYPERLINK("http://x")')], [("t", "@SUM(A1)")], [("t", "-2+3+cmd|' /C calc'!A0")], [("t", "+57 300 123")], [-5]])], "t")
        with open(p, encoding="utf-8-sig", newline="") as f:
            self.assertEqual([r[0] for r in csv.reader(f)], ["Dato", '\'=HYPERLINK("http://x")', "'@SUM(A1)", "'-2+3+cmd|' /C calc'!A0", "+57 300 123", "-5"])

    def test_corchetes_y_datos_privados(self):
        from jayth import paths, permisos
        self.pon("facturas [2026]/a.txt", "x")
        res = lambda p: p if os.path.isabs(p) else os.path.join(self.d, p)
        self.assertEqual([os.path.basename(f) for f in R.find_files(["facturas [2026]/*.txt"], res)], ["a.txt"])
        os.makedirs(paths.DATA, exist_ok=True)
        ajustes, habia = os.path.join(paths.DATA, "settings.json"), os.path.exists(os.path.join(paths.DATA, "settings.json"))
        if not habia:
            with open(ajustes, "w") as f:
                f.write("{}")
            self.addCleanup(os.remove, ajustes)
        for w in (os.path.dirname(paths.DATA), os.path.join(paths.DATA, "*.json")):
            self.assertNotIn(ajustes, R.find_files([w], res))
        self.assertEqual(permisos.danger_kind("review_files", {"files": ["a"], "path": "r.xlsx", "fields": [{"name": "x", "columns": [{"name": "y", "options_from": ajustes}]}]}, self.ctx), "privado")


class CifrasDelDocumento(unittest.TestCase):
    def test_dos_numeros_seguidos_son_dos(self):
        d = R.Doc("Cotice 2.500 ladrillos del n.º 4, 40 bultos y 1 250 000 pesos; 20 100 cajas a 38,50 y a $1.250.000,00")
        self.assertEqual([n for n in (2500, 4, 40, 440, 1250000, 20, 100, 20100, 38.5, 39) if d.has_number(n)], [2500, 4, 40, 1250000, 20, 100, 20100, 38.5])

    def test_la_cantidad_de_eso_la_dice_el_documento(self):
        d = R.Doc("30 croissants, 24 rollos de canela y 40 galletas de avena. Una torta de chocolate.\n| Pan integral | 12 |\nPan francés\t1.500\n3 cajas y pandebonos")
        dice = lambda n, x: R.counted(d, [n], x)
        self.assertTrue(all(dice(n, x) for n, x in ((30, "Croissant"), (24, "Rollo de canela"), (40, "Galleta de avena"), (1, "Torta de chocolate"), (12, "Pan integral"), (1500, "Pan francés"))))
        self.assertFalse(any(dice(n, x) for n, x in ((24, "Galleta de avena"), (40, "Rollo de canela"), (30, "Rollo de canela"), (3, "Pandebono"), (12, "Pan francés"), (None, "Croissant"))))

    def test_los_dias_de_validez_no_son_un_producto_que_falte(self):
        f = R.fields([{"name": "Productos", "type": "filas", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Unidades_caja", "type": "numero"}]}])[0]
        self.assertEqual(f["columns"][1]["name"], "Unidades caja")
        self.assertEqual(R.check_rows(f, [{"cita": "Tornillo 6 x 1", "producto": "Tornillo 6 x 1", "unidades_caja": 1000}], R.Doc("Tornillo 6 x 1\ncaja x 1000"))[1], "")
        tabla = R.Doc("Producto\nPrecio\nTornillo\ncaja x 1000\n$ 21\nGuante\ncaja x 10\n$ 5")
        self.assertEqual(R.check_rows(f, [{"cita": "Tornillo caja x 1000", "producto": "Tornillo", "unidades_caja": 1000}], tabla)[1], "")
        for plazo in ("15 días", "2 años", "15 dias"):
            self.assertEqual(R.check_rows(f, [{"cita": "Validez %s Tornillo caja x 1000" % plazo, "producto": "Tornillo", "unidades_caja": 1000}], R.Doc("Validez %s Tornillo caja x 1000" % plazo))[1], "", plazo)


class FechaDeLaFactura(unittest.TestCase):
    def test_la_fecha_de_una_factura_es_la_que_dice_fecha(self):
        doc = R.Doc("Factura de venta\nFecha: 01/12/2026\nVencimiento: 31/12/2026")
        f = lambda n, ask="": R.fields([{"name": n, "type": "fecha", "ask": ask}])[0]
        self.assertEqual(R.check(f("Fecha"), {"valor": "2026-12-01", "cita": "Fecha: 01/12/2026"}, doc)[1], "")
        self.assertIn("se escribió", R.check(f("Fecha de entrega"), {"valor": "2026-12-01", "cita": "Fecha: 01/12/2026"}, doc)[1])
        self.assertIn("se escribió", R.check(f("Fecha", "para cuándo lo quiere"), {"valor": "2026-12-01", "cita": "Fecha: 01/12/2026"}, doc)[1])
        chat = R.Doc("[28/12/2026 9:10 a. m.] Ana: hola, quiero diez panes")
        self.assertIn("se escribió", R.check(f("Fecha"), {"valor": "2026-12-28", "cita": "[28/12/2026 9:10 a. m.] Ana: hola"}, chat)[1])


class LosQueNoCuentan(unittest.TestCase):
    """Un pedido corregido, repetido o cancelado por otro mensaje no se suma dos veces: lo que se deduce sin duda ya va resuelto."""
    FS = [{"name": "Cliente", "type": "texto"}, {"name": "Pedido", "type": "filas", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}]

    def fila(self, cliente, texto, *pide):
        r = {"data": {"cliente": {"v": cliente}, "pedido": {"v": ["x"] * len(pide), "items": [{"cells": {"producto": p, "cantidad": n}} for p, n in pide]}}, "mark": R.marked(texto)}
        return dict(r, seen=texto) if not pide else r

    def salen(self, **docs):
        otros = {"z%d" % i: self.fila("Cliente %s" % "ABCDEF"[i], "Hola", ("pan", 5)) for i in range(6)}
        return dict(R.settle(R.fields(self.FS), list(dict(otros, **docs).items())))

    def test_vale_la_correccion_y_no_el_corregido(self):
        a, b = self.fila("Hotel Mirador", "Necesitamos 120 panes", ("pan", 120), ("torta", 1)), self.fila("Hotel Mirador", "Corrección: son 150, no 120", ("pan", 150), ("torta", 1))
        self.assertEqual(self.salen(a=a, b=b), {"a": "lo corrige b"})
        parte = self.fila("Hotel Mirador", "Corrijo: son 150 panes", ("pan", 150))       # solo una parte: el resto del primero sigue valiendo, lo decide el modelo
        self.assertEqual(self.salen(a=a, b=parte), {})

    def con(self, campos, *docs):
        """settle con más datos del documento: docs: (archivo, cliente, texto, {dato: valor}, renglones…)."""
        fs = R.fields([self.FS[0]] + campos + [self.FS[1]])
        rows = [("z%d" % i, self.fila("Cliente %s" % "ABCDEF"[i], "Hola", ("pan", 5))) for i in range(6)]
        for n, quien, texto, datos, *pide in docs:
            r = self.fila(quien, texto, *pide)
            r["data"].update({f["key"]: {"v": datos.get(f["name"])} for f in fs if f["name"] in datos})
            rows.append((n, dict(r, seen=texto)))
        return dict(R.settle(fs, rows))

    def test_cancelar_o_corregir_un_dia_no_toca_el_otro(self):
        dia = [{"name": "Para cuándo", "type": "fecha"}]
        lunes, martes = ("lunes", "Hotel Sol", "Para el lunes", {"Para cuándo": "2026-12-28"}, ("pan", 50)), ("martes", "Hotel Sol", "Para el martes", {"Para cuándo": "2026-12-29"}, ("pan", 60))
        self.assertEqual(self.con(dia, lunes, martes, ("c", "Hotel Sol", "Cancelen el pedido del lunes 28", {"Para cuándo": "2026-12-28"})), {"lunes": "lo cancela c"})
        self.assertEqual(self.con(dia, lunes, martes, ("c", "Hotel Sol", "Corrección: para el martes son 80", {"Para cuándo": "2026-12-29"}, ("pan", 80))), {"martes": "lo corrige c"})
        self.assertEqual(self.con(dia, lunes, ("c", "Hotel Sol", "Corrección: lo quiero el martes, no el lunes", {"Para cuándo": "2026-12-29"}, ("pan", 50))), {"lunes": "lo corrige c"})      # le cambia el día

    def test_cancelar_un_cafe_con_leche_no_cancela_la_leche(self):
        a, b = self.fila("Bar Uno", "Hola", ("Café con leche", 5), ("Leche entera", 10), ("Café molido", 2)), self.fila("Bar Uno", "Cancelen el pedido de café con leche", ("Café con leche", None))
        self.assertNotIn("a", self.salen(a=a, b=b))

    def test_dos_facturas_iguales_de_meses_distintos_son_dos(self):
        num = [{"name": "Número de factura", "type": "texto"}]
        ene, feb = (("ene", "Agua S.A.", "Factura", {"Número de factura": "F-101"}, ("cuota", 45)), ("feb", "Agua S.A.", "Factura", {"Número de factura": "F-102"}, ("cuota", 45)))
        self.assertEqual(self.con(num, ene, feb), {})
        self.assertEqual(self.con(num, ene, ("copia",) + ene[1:]), {"ene": "repite copia"} if "copia" < "ene" else {"copia": "repite ene"})
        self.assertEqual(self.con([{"name": "Canal", "type": "texto"}], ("a", "Bar Uno", "x", {"Canal": "correo"}, ("pan", 9)), ("b", "Bar Uno", "x", {"Canal": "WhatsApp"}, ("pan", 9))), {"b": "repite a"})

    def test_una_rectificativa_en_negativo_se_suma(self):
        a, b = self.fila("Aceros SA", "Factura", ("Viga", 1000)), self.fila("Aceros SA", "Factura rectificativa", ("Viga", -200))
        self.assertEqual(self.salen(a=a, b=b), {})

    def test_el_encargo_es_de_un_dia_o_de_varios(self):
        for t in ("Hoy es lunes 28 de diciembre de 2026. Prepara el trabajo de mañana, martes 29", "ojo con los que son para otro día", "prepare tomorrow's orders", "Bereite alles für morgen vor", "Qué hay que hacer el viernes 1 de enero", "lo de mañana, antes de las 7"):
            self.assertTrue(R.one_day(t), t)
        for t in ("cuánto pan hay que hacer esta semana, de lunes a viernes", "cuánto se ha vendido hasta hoy", "los de mañana y del jueves", "del lunes al domingo", "from monday to friday", "los del lunes y los del martes", "los lunes viene Ana",
                  "lo del mes, que cierro mañana"):
            self.assertFalse(R.one_day(t), t)

    def test_parecido_no_es_lo_mismo(self):
        def duda(lista, cita, dice, cuantos=10):
            f = R.fields([self.FS[1]])[0]
            f["columns"][0].update(options=lista, options_from="Precios.xlsx")
            return R.check_rows(f, [{"cita": cita, "producto": dice, "cantidad": cuantos}], R.Doc("Hola:\n%s\nGracias" % cita))[1]
        for lista, cita, dice in ((["Agua con gas", "Pan"], "10 botellas de agua sin gas", "Agua con gas"), (["Agua con gas", "Agua sin gas"], "10 aguas con gas", "Agua sin gas"), (["Tornillo M6", "Tornillo M8"], "10 tornillos M6", "Tornillo M8"),
                                  (["Folios A3", "Folios A4"], "10 folios A4", "Folios A3"), (["Vitamina C", "Vitamina D"], "10 vitamina D", "Vitamina C"), (["Tornillo 6 x 1", "Tornillo 8 x 1"], "10 tornillos 8 x 1", "Tornillo 6 x 1")):
            self.assertIn("¿es %s?" % dice, duda(lista, cita, dice), cita)
        for lista, cita, dice in ((["Agua con gas", "Pan"], "10 aguas con gas", "Agua con gas"), (["Agua sin gas", "Pan"], "10 botellas de agua sin gas", "Agua sin gas"), (["Tornillo M6", "Tornillo M8"], "10 tornillos M6", "Tornillo M6"),
                                  (["Leche 1 L", "Pan"], "10 leches", "Leche 1 L"), (["Tornillo 6 x 1", "Tornillo 8 x 1"], "10 tornillos 6 x 1", "Tornillo 6 x 1")):
            self.assertEqual(duda(lista, cita, dice), "", cita)

    def test_una_lista_no_lleva_lo_contrario(self):
        f = {"type": "texto"}
        for eq, v in (("pagada", "No pagada"), ("pagada", "Impagada"), ("activo", "Inactivo"), ("apto", "No apto"), ("Ana", "Mariana López"), ("12", "120")):
            self.assertFalse(R.in_list({"equals": eq}, f, v), v)
        for eq, v in (("pagada", "Pagada"), ("no pagada", "No pagada"), ("Ana", "Ana López"), ("Bogotá", "Oficina de bogota"), ("contrato", "Contratos de obra"), ("東京", "東京都")):
            self.assertTrue(R.in_list({"equals": eq}, f, v), v)

    def test_una_nota_sin_mes_y_el_hoy_lo_dice_el_usuario(self):
        """Dos notas a mano se quedaron sin fecha, y sus panes fuera: el modelo puso un año cualquiera y Jayth no sabía qué día era."""
        import datetime
        fs = R.fields([{"name": "Fecha del pedido", "type": "texto", "ask": "¿Para qué día es el pedido?"}])
        nota, hoy = "Mañana martes 29\n7:15 am\n40 panes franceses\nDon Hernán", "Tengo una panadería. Hoy es lunes 28 de diciembre de 2026. Prepara el trabajo de mañana"
        veces = []

        def ask(msgs, _schema=None):
            veces.append(1)
            return '{"fecha_del_pedido": {"cita": "Mañana martes 29", "valor": "2024-10-29"}}'
        data, bad = R.review_one("nota.png", nota, fs, "", ask, 4000, "", R.said_today(hoy))
        self.assertEqual((data["fecha_del_pedido"]["v"], bad, len(veces)), ("2026-12-29", {}, 1))      # y sin preguntarle otra vez
        self.assertEqual((R.said_today(hoy), R.said_today("Resume los mensajes del cliente"), R.said_today("prepara lo de mañana")), (datetime.date(2026, 12, 28), None, datetime.date.today()))

    def test_el_dia_del_mensaje_no_es_el_de_la_entrega(self):
        """Con «Fecha del mensaje», el pedido del 27 y «cancelen el pedido de ayer» del 28 parecían de dos días distintos."""
        sent, due = [{"name": "Fecha del mensaje", "type": "fecha"}], [{"name": "Fecha de entrega", "type": "fecha"}]
        a, b = {"Fecha del mensaje": "2026-12-27"}, {"Fecha del mensaje": "2026-12-28"}
        caso = LosQueNoCuentan()
        self.assertEqual(caso.con(sent, ("a", "Bar Uno", "10 panes", a, ("pan", 10)), ("b", "Bar Uno", "Por favor cancelen el pedido de ayer", b)), {"a": "lo cancela b"})
        self.assertEqual(caso.con(sent, ("a", "Bar Uno", "9 panes", a, ("pan", 9)), ("a2", "Bar Uno", "9 panes", b, ("pan", 9)), ("c", "Bar Uno", "Corrección: son 12", b, ("pan", 12))), {"a": "lo corrige c", "a2": "lo corrige c"})
        a, b = {"Fecha de entrega": "2026-12-27"}, {"Fecha de entrega": "2026-12-28"}
        self.assertEqual(caso.con(due, ("a", "Bar Uno", "10 panes", a, ("pan", 10)), ("b", "Bar Uno", "10 panes", b, ("pan", 10))), {})

    def test_el_mismo_numero_escrito_de_otra_forma(self):
        caso = LosQueNoCuentan()
        for name, x, y in (("Número de teléfono", "612345678", "+34 612 345 678"), ("Número de personas", 4, "4.0"), ("Código postal", "28001", "28001 Madrid"), ("Número de factura", "F-101", "Nº F 101"), ("Mes", "diciembre", "Diciembre 2026")):
            f = [{"name": name, "type": "texto"}]
            self.assertEqual(caso.con(f, ("a", "Bar Uno", "9 panes", {name: x}, ("pan", 9)), ("b", "Bar Uno", "9 panes", {name: y}, ("pan", 9))), {"b": "repite a"}, name)
        for name, x, y in (("Número de factura", "F-101", "F-102"), ("Serie", "A-101", "B-101"), ("Mes", "enero", "febrero"), ("Número de pedido", "12", "112")):
            f = [{"name": name, "type": "texto"}]
            self.assertEqual(caso.con(f, ("a", "Bar Uno", "9 panes", {name: x}, ("pan", 9)), ("b", "Bar Uno", "9 panes", {name: y}, ("pan", 9))), {}, name)

    def test_un_descuento_no_es_una_rectificativa(self):
        caso = LosQueNoCuentan()
        self.assertEqual(caso.con([], ("a", "Bar Uno", "9 panes", {}, ("pan", 9), ("descuento", -1)), ("b", "Bar Uno", "Corrección: son 12", {}, ("pan", 12), ("descuento", -1))), {"a": "lo corrige b"})
        self.assertEqual(caso.con([], ("a", "Bar Uno", "Factura", {}, ("pan", 9)), ("b", "Bar Uno", "Factura rectificativa", {}, ("pan", -2))), {})

    def test_otro_numero_en_la_frase(self):
        def duda(lista, cita, dice, cuantos=10):
            f = R.fields([{"name": "Pedido", "type": "filas", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}])[0]
            f["columns"][0].update(options=lista, options_from="Precios.xlsx")
            return R.check_rows(f, [{"cita": cita, "producto": dice, "cantidad": cuantos}], R.Doc("Hola:\n%s\nGracias" % cita))[1]
        for cita in ("10 leches para el martes 29", "10 leches a las 8", "10 leches (pedido 1042)"):
            self.assertEqual(duda(["Leche 1 L", "Pan"], cita, "Leche 1 L"), "", cita)
        self.assertIn("¿es Tornillo M8?", duda(["Tornillo M6", "Tornillo M8"], "10 tornillos M6", "Tornillo M8"))

    def test_lo_que_niega_y_lo_que_no(self):
        for eq, x in (("Bogotá", "Carrera 7 No. 45 Bogotá"), ("Medellín", "Calle 10 No. 25, Medellín"), ("automática", "No expresa; automática"), ("entregado", "No pagado, entregado"), ("renov", "Renovación automática"), ("penaliz", "Hay penalización"),
                      ("confidencial", "Confidencialidad"), ("vencid", "Vencida"), ("pagada", "Pagadas")):
            self.assertTrue(R.says_it(eq, x), x)
        for eq, x in (("pagada", "No pagada"), ("pagada", "Impagada"), ("Ana", "Mariana López"), ("María", "Mariana López"), ("urgente", "No es urgente"), ("gas", "sin gas")):
            self.assertFalse(R.says_it(eq, x), x)

    def test_un_solo_dia_aunque_hable_de_otros(self):
        for t in ("Prepara la producción de mañana. Los pedidos llegan hasta hoy a las 6", "¿Qué hay que preparar para el viernes? Los precios son los de esta semana", "prepare tomorrow's orders and use this week's price list",
                  "from tomorrow's orders make a list"):
            self.assertTrue(R.one_day(t), t)
        for t in ("Los pedidos hasta hoy", "Los pedidos de esta semana con los precios del viernes", "orders from tomorrow on", "Resume las ventas del mes", "Mañana y pasado mañana"):
            self.assertFalse(R.one_day(t), t)

    def test_que_dia_es_hoy(self):
        import datetime
        d = datetime.date
        pide = "Son los pedidos del lunes 7 de septiembre de 2026; prepara lo del martes 8"
        self.assertEqual((R.said_today(pide), R.said_today("Prepara lo del martes 8", "Los pedidos son del lunes 7 de septiembre de 2026")), (d(2026, 9, 7), d(2026, 9, 7)))
        hoy = R.said_today("Hoy es lunes 28 de diciembre. Prepara lo de mañana", "clientes desde 2019-01-01")      # sin el año: el más cercano
        self.assertEqual((hoy.month, hoy.day), (12, 28))

    def test_no_dar_por_confirmado_lo_que_sigue_en_duda(self):
        duda = [("Oficina Quintero", "«Empanadas de carne» no está en la lista"), ("Yuli", "no dice: Cantidad")]
        for texto in ("# Mensajes\n\n## Oficina Quintero\n¡Hola! Te confirmamos tu pedido de 50 unidades.\n\n## Inés\n¿Te va bien a las 4?", "Oficina Quintero: Hola, confirmamos tu pedido de 25 empanadas de pollo y 25 de carne para mañana a las 10:00. ¡Gracias!\nInés: ¿a qué hora?",
                      "**Oficina Quintero**\n\nTe confirmamos el pedido.\n\n**Yuli**\n\nHola, ¿cuántos pandebonos quieres?"):
            self.assertEqual([w for w, _ in R.unclear(texto, duda)], ["Oficina Quintero"], texto)
        self.assertEqual(R.unclear("## Oficina Quintero\nTus empanadas de pollo están confirmadas; las de carne no las tenemos: ¿te sirven de pollo?\n## Yuli\n¿Cuántos quieres?", duda), [])

    def test_la_cantidad_que_se_cambia_por_otra(self):
        """«En vez de 120, que sean 150»: el modelo leyó 150, y al preguntarle por el 120 lo cambiaba. Ahora no se pregunta; y si pone 120, sí."""
        for t, old in (("en vez de 120 panes franceses, que sean 150. Los 60 croissants quedan igual, a las 6:30", {120}), ("Ya no son 40 pandebonos sino 30", {40}), ("no quiero 12 tortas, sino 10", {12}),
                       ("¿Podemos pasar el pedido de 20 panes a 25?", {20}), ("cambia los 12 croissants por 15 rollos", {12}), ("instead of 120 rolls, please make it 150", {120}), ("statt 120 Brötchen bitte 150", {120}),
                       ("en vez de dos tortas, tres", {2}), ("Cambiar 4 ruedas por 200 euros", set()), ("Cambiar 4 pastillas con 2 discos nuevos", set()), ("bajar de 12 a 5 euros", set()), ("cambiar 4 ruedas por 2", {4}), ("no olviden los 40 panes, más 20 croissants", set()), ("Paso a recoger de 8 a 10. Son 8 panes", set()), ("40 panes en vez de croissants", set())):
            self.assertEqual(old, R.replaced(t), t)
        f = R.fields([{"name": "Pedido", "type": "filas", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}])[0]
        f["columns"][0].update(options=["Pan francés", "Croissant", "Empanada de pollo"], options_from="Precios.xlsx")
        doc = R.Doc("Corrección: en vez de 120 panes franceses, que sean 150. Los 60 croissants quedan igual. Gracias.")
        one = lambda n: [{"cita": "%d panes franceses" % n if n == 120 else "que sean 150", "producto": "Pan francés", "cantidad": n}, {"cita": "60 croissants", "producto": "Croissant", "cantidad": 60}]
        self.assertNotIn("120", R.check_rows(f, [{"cita": "en vez de 120 panes franceses, que sean 150", "producto": "Pan francés", "cantidad": 150}, one(150)[1]], doc)[1])
        self.assertIn("120", R.check_rows(f, one(120), doc)[1])
        # y lo que sí está en la lista, aunque el modelo diga que no
        doc = R.Doc("Para mañana: 100 panes franceses y 25 empanadas de carne.")
        rows, _ = R.check_rows(f, [{"cita": "100 panes franceses", "producto": R.OTHER, "cantidad": 100}, {"cita": "25 empanadas de carne", "producto": R.OTHER, "cantidad": 25}], doc)
        self.assertEqual(["Pan francés", "Empanadas de carne"], [r["cells"]["producto"] for r in rows])

    def test_la_segunda_pregunta_no_borra_lo_que_estaba_bien(self):
        fs = R.fields([{"name": "Pedido", "type": "filas", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}])
        g = lambda *xs: json.dumps({"pedido": [{"cita": c, "producto": p, "cantidad": n} for c, p, n in xs]})

        def sale(texto, *dice):
            dice = iter(dice)
            d, bad = R.review_one("x", texto, fs, "", lambda m, s=None: next(dice), 9000)
            return d["pedido"]["v"], bad.get("pedido", "")
        texto = "Quiero 10 panes, 20 tortas, 8 rollos de canela y 5 bollos."
        uno = g(("10 panes", "Pan", 10), ("20 tortas", "Torta", 20), ("8 rollos de canela", "Rollo de canela", 80), ("5 bollos", "Bollo", 5))
        self.assertEqual((["10 × Pan", "20 × Torta", "8 × Rollo de canela", "5 × Bollo"], ""), sale(texto, uno, g(("8 rollos de canela", "Rollo de canela", 8))))
        got, bad = sale(texto, uno, g())
        self.assertEqual((4, True), (len(got), bool(bad)))                       # no contesta nada: se quedan, y la duda también
        self.assertEqual((["90 × Empanada", "45 × Pandebono"], ""), sale("Quiero 90 empanadas y 45 pandebonos.", g(("90 empanadas y 45 pandebonos", "Empanada", 90)), g(("45 pandebonos", "Pandebono", 45))))
        self.assertEqual((["20 × Pan"], ""), sale("Quiero 20 panes franceses.", g(("20 panes", "Panes", 20), ("7 tortas", "Torta", 7)), g(("20 panes", "Pan", 20))))      # lo que se inventó, fuera
        self.assertEqual((["150 × Pan", "60 × Torta"], ""), sale("En vez de 120 panes, que sean 150. Y 60 tortas.", g(("En vez de 120 panes", "Pan", 120), ("que sean 150", "Pan", 150), ("60 tortas", "Torta", 60)), g()))

    def test_una_factura_de_cien_lineas_y_una_lista_larga(self):
        fs = R.fields([{"name": "Pedido", "type": "filas", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}])
        texto = "\n".join("Línea %d: %d unidades de Producto%03d." % (i, i + 100, i) for i in range(1, 101))
        lee = lambda m, s=None: json.dumps({"pedido": [{"cita": "%s unidades de %s" % x, "producto": x[1], "cantidad": int(x[0])} for x in re.findall(r"(\d+) unidades de (Producto\d+)", m[1]["content"])[:R.MANY_ROWS]]})
        d, bad = R.review_one("x", texto, fs, "", lee, 9000)
        self.assertEqual((100, sum(range(101, 201)), {}), (len(d["pedido"]["items"]), sum(i["cells"]["cantidad"] for i in d["pedido"]["items"]), bad))
        fs, texto = R.fields([{"name": "Anexos", "type": "lista"}]), " ".join("Anexo %d: plano número %d." % (i, i) for i in range(1, 13))
        d, bad = R.review_one("x", texto, fs, "", lambda m, s=None: json.dumps({"anexos": [{"cita": "Anexo %d: plano número %d" % (i, i), "valor": "plano número %d" % i} for i in range(1, 13)]}), 9000)
        self.assertEqual((12, {}), (len(d["anexos"]["v"]), bad))

    def test_dos_facturas_iguales_de_meses_distintos_son_dos(self):
        fs = R.fields([{"name": "Cliente", "type": "texto"}, {"name": "Conceptos", "type": "filas", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}])
        fila = lambda texto, quien="Bar Luna": {"data": {"cliente": {"v": quien}, "conceptos": {"v": ["20 × Limpieza"], "items": [{"cells": {"producto": "Limpieza", "cantidad": 20}, "v": "20 × Limpieza", "q": ""}]}}, "clues": R.clues(texto)}
        sale = lambda a, b: R.settle(fs, [("a", fila(a)), ("b", fila(b)), ("c", fila("Otro papel", "Hotel Mirador"))])
        for a, b in (("Factura F-2026-01. Limpieza 20", "Factura F-2026-02. Limpieza 20"), ("Servicios del mes de enero", "Servicios del mes de febrero"), ("Fecha: 31/01/2026. Limpieza 20", "Fecha: 28/02/2026. Limpieza 20")):
            self.assertEqual([], sale(a, b), a)
        for a, b in (("Limpieza 20", "Limpieza 20"), ("Factura F-7. Limpieza 20", "Copia de la factura F-7. Limpieza 20"), ("Fecha: 28/12/2026 15:22. Limpieza 20", "29/12/2026: por si no llegó el correo, limpieza 20")):
            self.assertEqual([("b", "repite a")], sale(a, b), a)

    def test_las_facturas_repetidas_y_las_que_suman_mal(self):
        fs = R.fields([{"name": n, "type": t} for n, t in (("Proveedor", "texto"), ("Número de factura", "texto"), ("Subtotal", "numero"), ("IVA", "numero"), ("Total", "numero"))])
        fila = lambda *vs: {"data": {f["key"]: {"v": v} for f, v in zip(fs, vs)}}
        rows = [("a.pdf", fila("Aceros", "AN-1", 1000, 190, 1190)), ("b.pdf", fila("Aceros", "an 1", 1000, 190, 1190)), ("c.pdf", fila("Pinturas", "AN-1", 200, 38, 238)), ("d.pdf", fila("Pinturas", "PC-2", 200, 38, 283)),
                ("e.pdf", fila("Pinturas", "PC-3", 19.99, 3.8, 23.79)), ("f.pdf", fila("Pinturas", "PC-4", None, None, 10))]
        self.assertEqual(1, len(R.odd(fs, rows)))                            # la que no suma, solo si se ha comprobado en el documento
        rows[3][1]["data"]["total"]["descuadra"] = True
        dice = R.odd(fs, rows)
        self.assertEqual(2, len(dice), dice)
        self.assertRegex(dice[0], r"^a.pdf y b.pdf traen el mismo número \(AN-1\) y el mismo total: parece la misma")
        self.assertRegex(dice[1], r"^d.pdf no cuadra: 200 \+ 38 = 238, y dice 283")
        for quien in ("Emisor", "Empresa", "Vendeur"):                       # cada empresa numera las suyas: el mismo número en dos no es la misma
            fs = R.fields([{"name": quien, "type": "texto"}, {"name": "Factura", "type": "texto"}, {"name": "Total", "type": "numero"}])
            self.assertEqual([], R.odd(fs, [("gas", fila("Gas Norte", "1001", 50)), ("luz", fila("Luz Sur", "1001", 50))]), quien)
        fs = R.fields([{"name": "Factura", "type": "texto"}, {"name": "Total", "type": "numero"}])
        self.assertRegex(R.odd(fs, [("gas", fila("1001", 50)), ("luz", fila("1001", 50))])[0], "mira si es la misma repetida o son de empresas distintas")
        fs = R.fields([{"name": n, "type": t} for n, t in (("Proveedor", "texto"), ("Subtotal", "numero"), ("IVA", "numero"), ("Total", "numero"))])
        self.assertEqual([], R.odd(fs, [("a", fila("Gas", 200, 21, 242))]))     # «IVA: 21» es el 21 %
        pide = [{"name": "Proveedor", "type": "texto"}, {"name": "Total", "type": "numero"}]
        self.assertEqual(4, len(R.with_sum(pide, "avísame de las que traigan mal la suma")))
        self.assertEqual(pide, R.with_sum(pide, "dime cuánto suman"))

    def test_si_suma_bien_lo_dicen_sus_cifras_y_no_el_modelo(self):
        """El modelo dio por buena la factura que cobraba 90.000 de más y señaló otra que estaba bien, porque la suma de los productos no es el total: falta
        el IVA (ensayo de la oficina, 1-1-2027)."""
        campos = lambda n="Suma Correcta", q="¿Coincide la suma de los conceptos con el importe total? (Si no, indicar error)": R.fields(
            [{"name": n, "type": "si_no", "ask": q}] + [{"name": x, "type": "numero"} for x in ("Importe Total", "Subtotal", "Impuesto")])
        hoja = "Factura PC-1\nLámina calibre 18 12 $ 118.000 $ 1.416.000\nBreaker de 20 A 16 $ 19.700 $ 315.200\nSubtotal: $ 1.731.200\nIVA 19 %%: $ 328.928\n%sTotal a pagar: $ %s\nGracias por su compra."
        def mira(total, dice, extra="", texto=hoja, fs=None, sub=1731200):
            fs = fs or campos()
            ans = {fs[0]["key"]: {"valor": dice, "cita": ""}, fs[1]["key"]: {"valor": int(total.replace(".", "")), "cita": "Total a pagar: $ " + total}, fs[2]["key"]: {"valor": sub, "cita": "Subtotal: $ 1.731.200"},
                   fs[3]["key"]: {"valor": 328928, "cita": "IVA 19 %: $ 328.928"}}
            data, bad = R.review_one("f.pdf", texto % (extra, total), fs, "", lambda *a: json.dumps(ans), 20000)
            return data[fs[0]["key"]]["v"], fs[0]["key"] in bad, R.odd(fs, [("f.pdf", {"data": data, "bad": bad})])
        self.assertEqual(("sí", False, []), mira("2.060.128", "no"))
        v, duda, avisos = mira("2.150.128", "sí")
        self.assertEqual(("no", False, 1), (v, duda, len(avisos)))
        self.assertIn("90000 de diferencia", avisos[0])
        # una retención escrita junto al total explica la diferencia: no se acusa a nadie, y lo que dijo el modelo se queda
        self.assertEqual(("sí", False, []), mira("2.016.848", "sí", "Retefuente 2,5 %: $ 43.280\n"))
        # los renglones no se pueden comprobar: no se cambia, se avisa de la duda
        v, duda, _ = mira("2.060.128", "no", texto="Factura\nServicios del mes\nSubtotal: $ 1.731.200\nIVA 19 %%: $ 328.928\n%sTotal a pagar: $ %s")
        self.assertEqual(("no", True), (v, duda))
        # preguntado al revés, se contesta al revés
        self.assertEqual("no", mira("2.060.128", "sí", fs=campos("Error de suma", "¿Tiene algún error en la suma?"))[0])
        self.assertEqual("sí", mira("2.150.128", "no", fs=campos("Error de suma", "¿Tiene algún error en la suma?"))[0])
        # y lo que es otra pregunta no se toca
        for n, q in (("Pagada", "¿Coincide el total con lo que pagó el banco?"), ("Urgente", "¿Es urgente?"), ("IVA incluido", "¿El total lleva el IVA incluido?")):
            self.assertEqual("", R._adds_word(campos(n, q)[0]), n)
        for n, q, bien in (("¿Cuadra?", "¿La suma cuadra?", "sí"), ("Sum matches", "Does the sum match the total?", "sí"), ("Wrong total", "", "no"), ("No cuadra", "¿No cuadra la suma?", "no"), ("Summe korrekt", "", "sí"), ("Soma errada", "", "no")):
            self.assertEqual(bien, R._adds_word(campos(n, q)[0]), n)

    def test_lo_que_pidio_que_le_avisaran_tiene_que_estar_en_la_respuesta(self):
        fs = R.fields([{"name": n, "type": t} for n, t in (("Proveedor", "texto"), ("ID Factura", "texto"), ("Subtotal", "numero"), ("IVA", "numero"), ("Total", "numero"))])
        fila = lambda *vs: {"data": {f["key"]: {"v": v} for f, v in zip(fs, vs)}}
        hay = R.findings(fs, [("f1.pdf", fila("Eléctricos", "L14-8840", 100, 19, 119)), ("f2.pdf", fila("Eléctricos", "L14-8840", 100, 19, 119)), ("f5.docx", fila("Pinturas El Sol", "PC-347", 200, 38, 283)), ("f7.pdf", fila("Maderas", "M-1", 200, 38, 250))])
        self.assertEqual([["f1.pdf", "f2.pdf"]], [x[1] for x in hay])                   # sin haberlo comprobado en el documento no se acusa a nadie
        mala = fila("Pinturas El Sol", "PC-347", 200, 38, 283)
        mala["data"]["total"]["descuadra"] = True
        hay = R.findings(fs, [("f1.pdf", fila("Eléctricos", "L14-8840", 100, 19, 119)), ("f2.pdf", fila("Eléctricos", "L14-8840", 100, 19, 119)), ("f5.docx", mala)])
        self.assertEqual([["f1.pdf", "f2.pdf"], ["f5.docx"]], [x[1] for x in hay])
        pide = "Avísame de las facturas repetidas y de las que traigan mal la suma."
        self.assertEqual([], R.unsaid("La L14-8840 está repetida y la PC-347 suma mal.", hay, pide))
        self.assertEqual([], R.unsaid("Repetida: L14 8840. Mal sumada: f5.docx", hay, pide))
        self.assertEqual(["f5.docx (PC-347)"], R.unsaid("La L14-8840 está repetida. La AN-1058 suma mal.", hay, pide))
        self.assertEqual(["f1.pdf y f2.pdf (L14-8840)"], R.unsaid("La PC-347 suma mal.", hay, "avísame de las repetidas"))
        self.assertEqual([], R.unsaid("Hecho.", hay, "haz una tabla con las facturas"))
        self.assertEqual([], R.unsaid("La L14-8840 está repetida.\nLa de Pinturas El Sol suma mal: dice 283 y son 238.", hay, pide))
        self.assertEqual(["f5.docx (PC-347)"], R.unsaid("La L14-8840 está repetida.\nPinturas El Sol: 283.", hay, pide))
        for otra in ("suma todas las facturas, pero no sumes las anuladas", "Add up all the invoices"):
            self.assertEqual([], R.unsaid("Hecho.", hay, otra))
        self.assertEqual(["f5.docx (PC-347)"], R.unsaid("Done.", hay, "Check that they add up"))

    def test_una_factura_normal_no_se_acusa_y_la_mal_sumada_si(self):
        """Retenciones, descuentos, envío, anticipos o el IVA incluido: el total no es el subtotal más el impuesto, y está bien (novena revisión, 1-1-2027)."""
        def mira(texto, net, tax, tot, dice="sí", nombres=("Subtotal", "IVA", "Total")):
            fs = R.fields([{"name": "Suma correcta", "type": "si_no", "ask": "¿La suma es correcta?"}] + [{"name": n, "type": "numero"} for n in nombres])
            cita = lambda v: next((l for l in texto.split("\n") for m in R._FIGURE.finditer(l) if any(abs(r - v) < .006 for r in R._readings(m.group(0)))), texto.split("\n")[-1])
            ans = {f["key"]: {"valor": v, "cita": "" if isinstance(v, str) else cita(v)} for f, v in zip(fs, (dice, net, tax, tot))}
            data, bad = R.review_one("f.pdf", texto, fs, "", lambda *a: json.dumps(ans), 20000)
            return data[fs[0]["key"]]["v"], len(R.findings(fs, [("f.pdf", {"data": data, "bad": bad})]))
        for texto, net, tax, tot in (
                ("Base imponible: 1.000,00\nIVA 21 %: 210,00\nRetención IRPF 15 %: -150,00\nTotal: 1.060,00 €", 1000, 210, 1060),
                ("Subtotal $ 1.000.000\nIVA 19 % $ 190.000\nReteFuente 2,5 % $ 25.000\nReteIVA 15 % $ 28.500\nReteICA $ 9.660\nTotal a pagar $ 1.126.840", 1000000, 190000, 1126840),
                ("Subtotal 100,00\nDescuento 20,00\nEnvío 5,00\nIVA 17,85\nTotal 102,85", 100, 17.85, 102.85), ("Subtotal 121,00\nIVA incluido 21,00\nTotal 121,00", 121, 21, 121),
                ("Subtotal 121,00\nEnvío 5,00\nTotal (IVA incluido 21,87) 126,00", 121, 21.87, 126), ("Subtotal 1.000,00\nIVA 190,00\nTotal factura 1.190,00\nAnticipo 595,00\nA pagar 595,00", 1000, 190, 595),
                ("Subtotal 1.000,00\nDto. 10 %\nBase 900,00\nIVA 189,00\nTotal 1.089,00", 1000, 189, 1089), ("Envío 9,90\nSubtotal 50,00\nIVA 10,50\nTotal 70,40", 50, 10.5, 70.4),
                ("Factura\nBolsa plástica | 906,97\nSubtotal 7.188,21\nIVA 5 % 359,41\nTotal | 8.454,59", 7188.21, 359.41, 8454.59),
                ("Neto 2.522\nIVA 479\nTotal 3.002", 2522, 479, 3002), ("Base 10 %: 300,00\nIVA: 30,00\nBase 21 %: 500,00\nIVA: 105,00\nTotal: 935,00", 500, 105, 935),
                ("Subtotal\nIVA\nRetención\nTotal\n1.000,00\n210,00\n150,00\n1.060,00", 1000, 210, 1060), ("Subtotal: 1.000,00\nIVA: 210,00\nTotal: 1.210,00", 1000, 210, 1260),
                ("Subtotal $ 100.000\nIVA $ 19.000\nINC $ 8.000\nTotal $ 127.000", 100000, 19000, 127000), ("2 x 100,00 200,00\n3 x 50,00 150,00\nSubtotal 400,00\nIVA 84,00\nTotal 484,00", 400, 84, 484)):
            for dice in ("sí", "no"):
                self.assertEqual((dice, 0), mira(texto, net, tax, tot, dice), texto)
        for texto, net, tax, tot in (("Base 200,00\nIVA 21 %: 42,00\nTotal 254,00\nVence a 30 días", 200, 42, 254), ("Subtotal 500,00\nIVA 95,00\nTotal 625,00\nPago a 30 días", 500, 95, 625),
                                     ("Subtotal: $ 1.731.200\nIVA 19 %: $ 328.928\nTotal a pagar: $ 2.150.128\nCausará intereses de mora del 2 % mensual desde el día siguiente a la fecha de vencimiento.", 1731200, 328928, 2150128)):
            self.assertEqual(("no", 1), mira(texto, net, tax, tot), texto)
        self.assertEqual(("no", 1), mira("Subtotal 500,00\nTotal IVA 95,00\nTotal 9.999,00", 500, 95, 9999, nombres=("Subtotal", "Total IVA", "Total")))
        lados = lambda *n: bool(R._sides(R.fields([{"name": x, "type": "numero"} for x in n])))
        self.assertEqual([True, False, True], [lados("Base imponible", "Tipo de IVA", "Cuota de IVA", "Total"), lados("Subtotal", "Impuestos trasladados", "Impuestos retenidos", "Total"), lados("Subtotal", "IVA", "Total con IVA")])
        for q in ("¿El IVA es el 21 % del subtotal?", "¿El total en letras coincide con el total en números?", "¿Están bien el NIT, la fecha y el total?", "¿El descuento aplicado al subtotal es correcto?"):
            self.assertEqual("", R._adds_word(R.fields([{"name": "Revisión", "type": "si_no", "ask": q}])[0]), q)

    def test_facturas_en_renglones_y_plazos(self):
        fs = R.fields([{"name": "Facturas", "type": "filas", "columns": [{"name": "Número de factura", "type": "texto"}, {"name": "Vencimiento", "type": "fecha"}, {"name": "Subtotal", "type": "numero"}, {"name": "IVA", "type": "numero"}, {"name": "Total", "type": "numero"}]}])
        f, texto = fs[0], "Factura Vence Subtotal IVA Total\nA-1 2027-01-10 1.000,00 210,00 1.210,00\nA-2 2027-01-11 500,00 105,00 645,00\nA-1 2027-02-10 1.000,00 210,00 1.210,00"
        cs = [c["key"] for c in f["columns"]]
        filas = [dict(zip(cs, v)) for v in (("A-1", "2027-01-10", 1000, 210, 1210), ("A-2", "2027-01-11", 500, 105, 645), ("A-1", "2027-02-10", 1000, 210, 1210))]
        out = {f["key"]: {"items": [{"cells": dict(x)} for x in filas]}}
        R.tally(fs, out, {}, R.Doc(texto))
        self.assertEqual([None, True, None], [i.get("descuadra") for i in out[f["key"]]["items"]])
        hay = R.findings(f["columns"], [("extracto.pdf", {"data": {k: dict({"v": v}, **({"descuadra": True} if i.get("descuadra") else {})) for k, v in i["cells"].items()}}) for i in out[f["key"]]["items"]])
        self.assertEqual(2, len(hay))
        self.assertIn("mira si es la misma repetida o son plazos distintos", hay[0][0])
        self.assertIn("605, y dice 645", hay[1][0])

    def test_el_dia_no_repite_el_nombre_de_otra_columna(self):
        pide = [{"name": "Para cuándo", "type": "texto", "ask": "hora"}, {"name": "Pedido", "type": "filas", "columns": [{"name": "Producto"}, {"name": "Cantidad", "type": "numero"}]}]
        self.assertEqual(["Para cuándo", "Pedido", "Fecha"], [f["name"] for f in R.fields(R.with_day(pide, "Prepara el trabajo de mañana"))])

    def test_lo_que_el_encargo_necesita_y_no_pidio(self):
        filas = lambda n, *cs: {"name": n, "type": "filas", "ask": "", "columns": [{"name": c, "type": t} for c, t in cs]}
        forma = lambda raw: [(f["name"], [c["name"] for c in f["columns"]] if f["type"] == "filas" else f["type"]) for f in R.fields(raw)]
        compara = "Hay tres proveedores que venden lo mismo en empaques distintos. Compara el precio por unidad"
        quien, solo, total = {"name": "Proveedor", "type": "texto"}, filas("Productos", ("Producto", "texto"), ("Precio", "numero")), filas("Productos", ("Producto", "texto"), ("Precio por unidad", "numero"))
        self.assertEqual([("Proveedor", "texto"), ("Productos", ["Producto", "Precio", "Presentación"])], forma(R.with_pack([quien, solo], compara)))
        self.assertEqual([("Proveedor", "texto"), ("Productos", ["Producto", "Precio por unidad", "Presentación", "Precio"])], forma(R.with_pack([quien, total], compara)))
        suelto = [quien] + [{"name": n, "type": t} for n, t in (("Producto", "texto"), ("Presentación", "texto"), ("Precio", "numero"))]
        self.assertEqual([("Proveedor", "texto"), ("Productos", ["Producto", "Presentación", "Precio"])], forma(R.with_pack(suelto, compara)))
        self.assertEqual(suelto, R.with_pack(suelto, "saca el precio de cada producto"))
        pedido = filas("Pedido", ("Producto", "texto"), ("Cantidad", "numero"))
        self.assertEqual("Cliente", R.with_party([pedido], "el total de cada cliente")[0]["name"])
        self.assertEqual("Proveedor", R.with_party([solo], compara)[0]["name"])
        # dos preguntas sueltas, con «columns» de adorno, y nadie pregunta por el proveedor (ensayo de la oficina, 31-12-2026)
        adorno = [{"name": n, "type": t, "ask": q, "columns": [{"name": n, "type": t}]} for n, t, q in (("Producto", "texto", "Nombre del producto"), ("Precio_Unitario", "numero", "Precio por unidad"))]
        self.assertEqual([("Proveedor", "texto"), ("Productos", ["Producto", "Precio Unitario", "Presentación", "Precio"])], forma(R.with_all(adorno, compara)))
        for igual in ([pedido, {"name": "¿Quién lo pide?", "type": "texto"}], [{"name": "Total", "type": "numero"}], [filas("Recetas", ("Producto", "texto"), ("Ingrediente", "texto"), ("Cantidad", "numero"))]):
            self.assertEqual(igual, R.with_party(igual, "el total de cada cliente"))
        factura = filas("Factura", ("Proveedor", "texto"), ("Número de factura", "texto"), ("Vencimiento", "texto"), ("Total", "texto"))
        self.assertEqual([("Proveedor", "texto"), ("Número de factura", "texto"), ("Vencimiento", "fecha"), ("Total", "numero")], forma(R.with_rows([factura])))

    def test_la_cantidad_de_cada_producto_es_un_numero(self):
        """Pidió «Cantidades» como texto: no se sumaba, no se veía que un pedido corregía a otro y se contaron los dos (panadería, 1-1-2027)."""
        tipos = lambda *cs: [c["type"] for c in R.fields([{"name": "Pedido", "type": "filas", "columns": [{"name": n, "type": t} for n, t in cs]}])[0]["columns"]]
        for cosa, cuanto in (("Productos", "Cantidades"), ("Producto", "Cantidad"), ("Artículo", "Unidades"), ("Product", "Qty"), ("Produkt", "Menge"), ("Nombre del producto", "Cant.")):
            self.assertEqual(["texto", "numero"], tipos((cosa, "texto"), (cuanto, "texto")), cuanto)
        for cosa, cuanto in (("Producto", "Cantidad y unidad"), ("Producto", "Unidades de medida"), ("Ingrediente", "Cantidad"), ("Product", "Quantity and unit"), ("Cláusula", "Cantidad")):      # «200 g» no es 200
            self.assertEqual(["texto", "texto"], tipos((cosa, "texto"), (cuanto, "texto")), cuanto)

    def test_los_renglones_de_un_pedido_llevan_su_cantidad(self):
        """«¿Qué productos pide? (especifica cantidades)», y de columna solo «Productos»: salieron 3 croissants en vez de 90 (panadería, 1-1-2027)."""
        filas = lambda ask, *cs, name="Detalle Pedido": {"name": name, "type": "filas", "ask": ask, "columns": [{"name": c, "type": t} for c, t in cs]}
        cols = lambda pide, said="": [[(c["name"], c["type"]) for c in f["columns"]] for f in R.fields(R.with_rows(pide, said)) if f["type"] == "filas"]
        texto = lambda n, a="": {"name": n, "type": "texto", "ask": a}
        bien = [[("Productos", "texto"), ("Cantidad", "numero")]]
        self.assertEqual(bien, cols([filas("¿Qué productos pide el cliente? (especifica cantidades)", ("Productos", "texto")), texto("Hora", "¿A qué hora?")]))
        self.assertEqual(bien, cols([filas("¿Qué productos pide el cliente?", ("Productos", "texto"))]))
        self.assertEqual(bien, cols([filas("Los productos", ("Productos", "texto"), name="Productos")], "Dime cuántas unidades hay que hacer de cada producto"))
        self.assertEqual([[("Producto", "texto"), ("Cantidad", "numero")]], cols([filas("¿Qué lleva el pedido?", ("Productos y cantidades", "texto"))]))
        junto = R.fields(R.with_rows([filas("¿Qué productos lleva?", ("Producto", "texto")), texto("Cantidad", "¿Cuántas unidades de cada uno?"), texto("Cliente", "¿Quién?")]))
        self.assertEqual(["Detalle Pedido", "Cliente"], [f["name"] for f in junto])
        con = filas("¿Qué productos pidió, cuántas unidades de cada uno, la hora de entrega y el importe total?", ("Producto", "texto"), ("Hora", "texto"), ("Total_Cliente", "numero"))
        self.assertEqual([[("Producto", "texto"), ("Cantidad", "numero"), ("Hora", "texto"), ("Total Cliente", "numero")]], [[(c["name"], c["type"]) for c in f["columns"]] for f in R.fields(R.with_amount([con]))])
        for igual, said in (([filas("¿Cuántas horas dedicó a cada uno?", ("Servicio", "texto"), name="Horas")], ""), ([filas("¿Qué productos y cuántos?", ("Producto", "texto"), ("Total de unidades", "numero"))], ""),
                            ([filas("¿Qué productos y cantidades pide?", ("Producto", "texto"), ("Cantidad", "numero"))], ""), ([filas("¿Qué productos pide?", ("Producto", "texto"), ("Cajas", "numero"))], ""),
                            ([filas("¿De qué productos se queja?", ("Producto", "texto"), ("Motivo", "texto"), name="Quejas")], "Resume las quejas de los clientes"),
                            ([filas("¿Qué productos ofrece y a qué precio?", ("Producto", "texto"), ("Precio", "numero"), name="Oferta")], "Compara los precios de cada producto"),
                            ([filas("¿Qué productos pide? No hacen falta las cantidades", ("Producto", "texto"))], ""), ([filas("¿Qué ingredientes lleva?", ("Producto", "texto"), ("Ingrediente", "texto"), name="Receta")], ""),
                            ([filas("¿Qué cláusulas hay?", ("Cláusula", "texto"), name="Cláusulas")], "cuántas unidades de cada producto"), ([filas("Un renglón por concepto", ("Concepto", "texto"), ("Importe", "numero"), name="Factura")], "")):
            self.assertEqual(igual, R.with_amount(igual, said))

    def test_si_la_nota_dice_otro_dia_es_que_no(self):
        """La nota ponía «Miércoles 30», el modelo contestó «no consta» a «¿es para mañana martes 29?» y el pedido entró en la cuenta (panadería, 1-1-2027)."""
        import datetime
        def sale(text, ask="¿Es para mañana martes 29 de diciembre de 2026? (Si es otro día o está cancelado, ignorar)", name="Valido", dice="no consta"):
            fs = R.fields([{"name": name, "type": "si_no", "ask": ask}])
            doc = R.Doc(text)
            doc.near = datetime.date(2026, 12, 28)
            out, bad = R.check_all(fs, {fs[0]["key"]: {"cita": "", "valor": dice}}, doc)
            return out[fs[0]["key"]]["v"], bad
        nota = "Miércoles 30\n6:00 am\n70 panes franceses\nTienda La Loma"
        self.assertEqual(("no", {}), sale(nota))
        self.assertEqual("no", sale(nota, "¿Es para el 29 de diciembre?", "Es para mañana")[0])
        self.assertEqual("sí", sale(nota, dice="sí")[0])
        for otro, ask, name in ((nota.replace("Miércoles 30", "Martes 29"), None, "Valido"), (nota, "¿Es para otro día distinto del martes 29?", "Otro día"), (nota, "¿Está cancelado?", "Cancelado"),
                                (nota.replace("Miércoles 30\n", ""), None, "Valido"), (nota + "\nEl martes 29 no abrimos, para el martes 29 nada", None, "Valido")):
            self.assertIsNone(sale(otro, *([ask] if ask else []), name=name)[0], (otro, ask))

    def test_lo_que_ya_estaba_bien_pedido_no_se_toca(self):
        """«Orden de compra: ¿cuál es el número?» pasaba a ser una lista de productos, y las unidades de un edificio desaparecían."""
        t = lambda n, a: {"name": n, "type": "texto", "ask": a}
        for pide in ([t("Orden de compra", "¿Cuál es el número de la orden de compra?"), t("Cantidad", "¿Cuántas unidades en total?")], [t("Orden", "¿Número de orden?"), t("Cantidad", "¿Cuántas piezas?")],
                     [t("Order", "What is the order number?"), t("Quantity", "How many boxes?")], [t("Lista de materiales", "¿Qué materiales se usaron?"), t("Unidades", "¿Cuántas unidades tiene el edificio?")]):
            self.assertEqual(pide, R.with_rows(pide, ""))
        junto = R.with_rows([t("Productos", "¿Qué productos pide?"), t("Cantidad", "¿Cuántas unidades quiere de cada uno?")], "")
        self.assertEqual([("Productos", "filas")], [(f["name"], f["type"]) for f in R.fields(junto)])
        cols = [{"name": "Proveedor", "type": "texto"}, {"name": "Número de factura", "type": "texto"}, {"name": "Total", "type": "numero"}]
        for n, a in (("Resumen de facturas", ""), ("Detalle", "Un renglón por cada factura del extracto")):      # un extracto con muchas facturas
            pide = [{"name": n, "type": "filas", "ask": a, "columns": cols}]
            self.assertEqual(pide, R.with_rows(pide, ""))

    def test_el_cliente_en_otra_lista_es_un_dato_del_documento(self):
        filas = lambda n, ask, *cs: {"name": n, "type": "filas", "ask": ask, "columns": [{"name": c, "type": t} for c, t in cs]}
        bienes = filas("Pedido", "¿Qué productos y cuántas unidades se han pedido?", ("Producto", "texto"), ("Cantidad", "numero"))
        quien = filas("Detalle", "¿Quién es el cliente, para qué fecha/hora es el pedido y qué dice el mensaje exactamente?", ("Cliente", "texto"), ("Fecha", "fecha"), ("Hora", "texto"), ("Mensaje", "texto"))
        fs = R.fields(R.with_rows([bienes, quien, {"name": "Estado", "type": "texto", "ask": "¿Está cancelado?"}]))
        self.assertEqual([("Pedido", "filas"), ("Cliente", "texto"), ("Fecha", "fecha"), ("Hora", "texto"), ("Mensaje", "texto"), ("Estado", "texto")], [(f["name"], f["type"]) for f in fs])
        self.assertEqual(["¿Quién es el cliente?", "¿Para qué fecha/hora es el pedido?"], [f["ask"] for f in fs[1:3]])
        self.assertTrue(R._DELIVERY.search(R.fold(fs[2]["ask"])))
        pagos = filas("Pagos", "¿Qué pagos hay?", ("Fecha", "fecha"), ("Concepto", "texto"))
        for igual in ([bienes, pagos], [quien], [bienes, filas("Otros", "", ("Cliente", "texto"), ("Cantidad", "numero"))]):       # varios por documento, o nada con qué juntarlo
            self.assertEqual(igual, R.with_rows(igual))

    def test_cuando_escribieron_no_es_para_cuando_es(self):
        pide = [{"name": "Pedido", "type": "filas", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}]
        for dice, es in (("los clientes que hoy pidieron cotización", False), ("los pedidos que llegaron hoy para mañana", True), ("prepara el pedido de mañana", True), ("los que nos pidieron el viernes", False),
                         ("los pedidos que nos pidieron entregar mañana", True), ("the orders received today", False), ("the orders we received yesterday, for tomorrow", True)):
            self.assertEqual(es, R.one_day(dice), dice)
            self.assertEqual(1 + es, len(R.with_day(pide, dice)), dice)

    def test_hoy_y_los_limites_que_pidio_no_son_inventados(self):
        import datetime
        hoy = datetime.date(2026, 12, 31)
        sabe = R.reaches("dime cuáles vencen en los próximos 60 días", hoy) | {hoy}
        self.assertEqual([], R.made_up("Entre hoy (31/12/2026) y el 1 de marzo de 2027 vence a.pdf", "a.pdf", sabe))
        self.assertEqual(["2027-03-05"], R.made_up("Vence el 5 de marzo de 2027", "a.pdf", sabe))
        self.assertIn(datetime.date(2027, 3, 31), R.reaches("in the next 3 months", hoy))

    def test_los_productos_y_sus_cantidades_van_en_renglones(self):
        """«Pedido (texto): ¿qué productos y cuántas unidades?» se leía bien, pero en un solo texto no se puede sumar."""
        dato = lambda n, a, t="texto": {"name": n, "type": t, "ask": a}
        ve = lambda fs, said="": [(f["name"], f["type"]) for f in R.fields(R.with_rows(fs, said))]
        for fs in ([dato("Pedido", "¿Qué productos y cuántas unidades quiere?")], [dato("Order", "Which products and how many of each?")], [dato("Commande", "Quels produits et combien de chaque ?")], [dato("Bestellung", "Welche Artikel und wie viele?")],
                   [dato("Productos y cantidades", "Todo lo que pide", "lista")], ["Pedido: productos y cantidades"], [dato("Pedido", "¿Qué pide?"), dato("Cantidad", "¿Cuántas?", "numero")]):
            self.assertEqual(["filas"], [t for _, t in ve(fs)], fs)
        cada = "Dime cuántas unidades hay que hacer de cada producto"
        self.assertEqual([("Productos", "filas")], ve([dato("Productos", "¿Qué pide?")], cada))
        self.assertEqual([("Productos", "lista")], ve([dato("Productos", "¿Qué pide?")], "Dime qué contratos vencen"))
        for fs in ([dato("Número de pedido", "¿Qué número tiene?")], [dato("Notas", "¿Hay cambios en los productos o en las cantidades?")], [dato("Fecha del pedido", "¿Cuándo?")], [dato("Objeto", "¿Qué productos se venden y en qué cantidad?")],
                   [dato("Total de unidades", "¿Cuántas unidades de cada producto?", "numero")]):
            self.assertEqual(R.fields(fs), R.fields(R.with_rows(fs, cada)), fs)

    def test_lo_que_no_pregunta_por_el_dia(self):
        flag = lambda n, a: R.is_flag(R.fields([{"name": n, "type": "si_no", "ask": a}])[0])
        for n, a in (("Válido", "¿Está firmado?"), ("Aplica", "¿Aplica tarjeta de felicitación?"), ("Vale", "¿Trae el vale de descuento?"), ("Vigente", "¿El contrato sigue vigente?"), ("Aplica", "")):
            self.assertFalse(flag(n, a), n + a)
        for n, a in (("Válido", "¿Es válido el pedido?"), ("Es para mañana", ""), ("Válido", "¿Es válido para el martes 29?")):
            self.assertTrue(flag(n, a), n + a)

    def test_valido_y_para_cuando_no_son_lo_mismo(self):
        """Con las dos columnas, la que dice si cuenta es la del día: «Válido: no» lo lleva justo el pedido que corrige al otro."""
        fs = R.fields([{"name": "Valido", "type": "si_no", "ask": "¿El pedido ha sido cancelado o modificado en el texto?"}, {"name": "Fecha_Valida", "type": "si_no", "ask": "¿El pedido es para el martes 29 de diciembre de 2026?"}])
        self.assertEqual(["Fecha Valida"], [f["name"].replace("_", " ") for f in R.flags_in(fs)])
        self.assertEqual([], R.flags_in(fs[:1]))
        self.assertEqual(1, len(R.flags_in(R.fields([{"name": "Valido", "type": "si_no", "ask": "¿Es válido el pedido?"}]))))
        doc = R.Doc("[28/12/2026 10:22 p. m.] Yuli:\nBuenas, me hacen un pedido de pandebonos porfa? Yuli")
        self.assertEqual("", R.check(fs[0], {"valor": "sí", "cita": ""}, doc)[1])               # de un «sí, vale» no hay frase
        name = R.fields([{"name": "Cliente", "type": "texto"}])[0]
        self.assertEqual("", R.check(name, {"valor": "Yuli", "cita": "Yuli"}, doc)[1])           # abre el mensaje y lo firma

    def test_decir_que_se_esta_mirando_no_es_darlo_por_hecho(self):
        duda = [("Oficina Quintero", "«Empanadas de carne» no está en la lista")]
        for t in ("Hola, confirmamos tu pedido de 25 empanadas de pollo. Estamos procesando el resto de tu pedido (empanadas de carne) y te contactaremos pronto para confirmar el detalle.",
                  "Confirmadas las 25 de pollo. Estamos revisando el detalle de las de carne y te contactaremos para confirmarlo.", "Las de pollo, listas. Las de carne te las confirmo en breve.",
                  "Your 25 chicken ones are confirmed. We're looking into the beef ones and will get back to you."):
            self.assertEqual(R.unclear("| Oficina Quintero | %s |" % t, duda), [], t)
        for t in ("Hola, confirmamos tu pedido de 25 de pollo y 25 de carne para las 10:00. ¡Hasta pronto!", "Te confirmamos tu pedido. Te avisamos cuando salga el reparto."):
            self.assertEqual(len(R.unclear("| Oficina Quintero | %s |" % t, duda)), 1, t)

    def test_la_tabla_dice_cuales_valen(self):
        fs = R.fields(self.FS)
        filas = [("z%d" % i, self.fila("Cliente %s" % "ABCDEF"[i], "Hola", ("pan", 5))) for i in range(6)]
        hojas = dict(R.tables(fs, filas, []))
        self.assertNotIn(("t", "Vigente"), hojas["Revisión"][0] + hojas["Pedido"][0])
        self.assertNotIn("Vigente", hojas["Revisión"][0] + hojas["Pedido"][0])      # si todos valen, sobra
        filas += [("a", self.fila("Hotel Mirador", "120 panes", ("pan", 120))), ("b", self.fila("Hotel Mirador", "Corrección: son 150, no 120", ("pan", 150)))]
        hojas = dict(R.tables(fs, filas, []))
        k = hojas["Pedido"][0].index("Vigente")
        self.assertEqual([r[k][1] for r in hojas["Pedido"][-2:]], ["no: lo corrige b", "sí"])
        self.assertEqual([r[hojas["Revisión"][0].index("Vigente")][1] for r in hojas["Revisión"][-2:]], ["no: lo corrige b", "sí"])

    def test_el_dia_de_una_nota(self):
        f = R.fields([{"name": "Fecha", "type": "texto", "ask": "Fecha de entrega"}])
        def dice(t, cerca=datetime.date(2026, 12, 29)):
            doc = R.Doc(t)
            doc.near = cerca
            out, bad = R.check_all(f, {"fecha": {"cita": "", "valor": "no consta"}}, doc)
            return out["fecha"]["v"], out["fecha"]["q"], bad
        self.assertEqual(dice("Miércoles 30\n6:00 am\n70 panes franceses\nTienda La Loma"), ("2026-12-30", "Miércoles 30", {}))
        self.assertEqual(dice("[28/12/2026 6:58 p. m.] Gimnasio: cancelen el pedido para mañana 29, que cerramos.")[0], "2026-12-29")
        sello = "[28/12/2026 10:22 a. m.] Ana: "
        for t, d in (("para el mar 29", "2026-12-29"), ("20 panes para mañana a las 7", "2026-12-29"), ("Lo recogemos el sábado", "2027-01-02"), ("entregar pasado mañana, gracias", "2026-12-30"),
                     ("para el viernes 3 panes", "2027-01-01"), ("30 croissants para el 30, porfa", "2026-12-30"), ("para el 3 de enero", "2027-01-03")):
            self.assertEqual(dice(sello + t)[0], d, t)
        self.assertEqual(dice("[26/12/2026 9:00] Ana: 3 panes para mañana\n[28/12/2026 9:00] Ana: gracias")[0], "2026-12-27")       # cada mensaje, desde el suyo
        for t in ("20 panes. Gracias, hasta mañana", "Mañana te hago la transferencia", "hoy vi su anuncio", "es la segunda vez que les compro", "soy Domingo Ruiz", "20 panes para Domingo Ruiz", "apto al 12"):
            self.assertEqual(dice(sello + t)[0], None, t)
        self.assertEqual(dice("can I get the 12 rolls")[0], None)
        for t in ("[28/12/2026 9:15 p. m.] Yuli: me hacen un pedido de pandebonos porfa? son para una reunión", "70 panes para el 30 o el 31", "Pedido del 12/01/2026: 40 panes", "40 panes franceses\nDon Hernán"):
            self.assertEqual(dice(t)[0], None, t)

    def test_una_fecha_pedida_como_texto(self):
        tipo = lambda n, t="texto": R.fields([{"name": n, "type": t}])[0]["type"]
        for n in ("Fecha", "fecha_entrega", "Fecha de entrega", "Día", "Día de entrega", "Date", "Delivery date"[9:]):
            self.assertEqual(tipo(n), "fecha", n)
        for n in ("Fecha y hora", "Día de pago", "Fecha y lugar de firma", "Hora", "Días de garantía", "Cliente", "Diámetro", "Fechas"):
            self.assertNotEqual(tipo(n), "fecha", n)

    def test_el_mismo_plazo_da_siempre_la_misma_fecha(self):
        fs = R.fields([{"name": "Fecha de fin", "type": "fecha"}])
        doc = R.Doc("El plazo será de doce (12) meses, contados a partir del 1 de agosto de 2026. Para constancia se firma.")
        for v in ("2026-08-01 + 12 meses", "2027-07-31", "2027-08-01"):                  # el modelo echa la cuenta a su manera: vale la de Jayth
            got, bad = R.check_all(fs, {"fecha_de_fin": {"cita": "doce (12) meses, contados a partir del 1 de agosto de 2026", "valor": v}}, doc)
            self.assertEqual((got["fecha_de_fin"]["v"], bad), ("2027-08-01", {}), v)
        doc = R.Doc("Plazo de doce (12) meses, contados a partir del 1 de agosto de 2026, hasta el 31 de julio de 2027.")      # si está escrita, la escrita
        got, bad = R.check_all(fs, {"fecha_de_fin": {"cita": "doce (12) meses, contados a partir del 1 de agosto de 2026", "valor": "2027-07-31"}}, doc)
        self.assertEqual((got["fecha_de_fin"]["v"], bad), ("2027-07-31", {}))

    def test_la_fecha_esta_bien_y_falta_la_frase(self):
        fs = R.fields([{"name": "Fecha de fin", "type": "fecha"}, {"name": "Se renueva solo", "type": "si_no"}, {"name": "Fecha límite aviso", "type": "fecha", "ask": "hasta cuándo avisar para que no se renueve"}])
        plazo = "QUINTA. VIGENCIA. El plazo de ejecución será de doce (12) meses, contados a partir del primero (1) de mayo de 2026. "
        aviso = "Vencido el plazo inicial, el contrato se prorrogará automáticamente, salvo que alguna de las partes avise con una anticipación no inferior a sesenta (60) días calendario a la fecha de terminación."
        dice = lambda fin: {"fecha_de_fin": {"cita": "", "valor": fin}, "se_renueva_solo": {"cita": "el contrato se prorrogará automáticamente", "valor": "sí"}, "fecha_limite_aviso": {"cita": aviso, "valor": "2027-03-02"}}
        got, bad = R.check_all(fs, dice("2027-05-01"), R.Doc("CONTRATO\nPrimera. Se firma el 3 de abril de 2026.\n" + plazo + aviso))
        self.assertEqual((got["fecha_de_fin"]["v"], got["fecha_limite_aviso"]["v"], bad), ("2027-05-01", "2027-03-02", {}))
        self.assertIn("doce (12) meses, contados a partir", got["fecha_de_fin"]["q"])
        for fin, texto in (("2027-06-01", plazo + aviso), ("2027-05-01", plazo + aviso + " " + plazo.replace("ejecución", "entrega") + "Fin.")):      # otra fecha, o dos frases que podrían ser: que lo mire una persona
            self.assertIn("fecha_de_fin", R.check_all(fs, dice(fin), R.Doc(texto))[1])

    def test_cuando_el_encargo_es_de_un_dia(self):
        for t in ("Prepara el trabajo de mañana, martes 29", "los pedidos del martes", "ojo con los que son para otro día", "pedidos de quinta-feira", "os pedidos de segunda, não esqueça", "tomorrow's orders"):
            self.assertTrue(R.one_day(t), t)
        for t in ("en la segunda hoja el total", "la quinta campaña", "lo que se vendió cada día", "a día de hoy", "los que llegaron por la mañana", "Suma todos los pedidos del mes"):
            self.assertFalse(R.one_day(t), t)

    def test_los_meses_abreviados(self):
        for t in ("Fecha: Mon, 28 Dec 2026 15:22:00 -0500", "28 dic 2026", "28 dic. 2026", "28-dic-2026", "28/Dic/26", "Dec 28, 2026", "28 déc. 2026", "28 Dez. 2026", "28 de dic de 2026"):
            self.assertEqual(R.dates_in(t), [datetime.date(2026, 12, 28)], t)
        self.assertEqual(R.dates_in("12 sept. 2026 y 3 ene 2027"), [datetime.date(2026, 9, 12), datetime.date(2027, 1, 3)])
        self.assertEqual(R.dates_in("120 out 2026, 5 mil 2026"), [])

    def test_un_dia_dicho_sin_el_ano(self):
        f, D = {"name": "Para cuándo", "key": "d", "type": "fecha", "ask": "¿Para qué día lo quiere?"}, datetime.date
        correo = "De: Hotel <a@ejemplo.test>\nFecha: Mon, 28 Dec 2026 15:22:00 -0500\nAsunto: Pedido\n\nBuenas tardes:\n\nPara %s necesitamos 120 panes.\n\nGracias"
        chat = "[28/12/2026 4:06 p. m.] Marta: Buenas! Para %s: 100 panes. Gracias"
        def ve(raw, dice, texto, cerca=None):
            doc = R.Doc(texto % dice)
            doc.near = cerca
            out, bad = R.check(f, {"cita": "Para " + dice, "valor": raw}, doc)
            return out["v"], bad
        for t in (correo, chat):
            for dice, dia in (("mañana martes 29 de diciembre", "2026-12-29"), ("mañana martes 29", "2026-12-29"), ("mañana 29", "2026-12-29"), ("mañana", "2026-12-29"), ("el miércoles 30", "2026-12-30"),
                              ("el 30 a las 9", "2026-12-30"), ("el viernes", "2027-01-01"), ("el 2 de enero", "2027-01-02"), ("el 2/1", "2027-01-02"), ("pasado mañana", "2026-12-30"), ("tomorrow, Dec 29th", "2026-12-29"),
                              ("hoy mismo", "2026-12-28"), ("mañana por la mañana", "2026-12-29")):
                self.assertEqual(ve(dia, dice, t), (dia, ""), (dice, t[:9]))
                if dice not in ("tomorrow, Dec 29th",):
                    self.assertEqual(ve(dice, dice, t), (dia, ""), (dice, t[:9]))                # tal como está escrito
            self.assertIn("no está en el documento", ve("2026-12-31", "mañana martes 29 de diciembre", t)[1])
            self.assertIn("no está en el documento", ve("2027-12-29", "mañana martes 29 de diciembre", t)[1])      # otro año
            self.assertIn("se escribió el mensaje", ve("2026-12-28", "la reunión de siempre", t)[1])
            self.assertIn("no está en el documento", ve("2026-12-29", "la mañana", t)[1])
        self.assertEqual(ve("2026-12-29", "mañana martes 29", "Para %s\n40 panes", D(2026, 12, 29)), ("2026-12-29", ""))      # una nota sin fecha: la de la petición
        self.assertIn("no está", ve("2026-12-29", "mañana", "Para %s\n40 panes", D(2026, 12, 29))[1])          # y ahí «mañana» no se sabe cuál es

    def test_si_es_para_un_dia_pregunta_para_cuando(self):
        pide = [{"name": "Cliente", "type": "texto"}, {"name": "Hora", "type": "texto", "ask": "hora de mañana"}, {"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]
        con = lambda raw, t: [f["name"] for f in R.fields(R.with_day(raw, t))]
        self.assertEqual(con(pide, "Prepara el trabajo de mañana, martes 29"), ["Cliente", "Hora", "Productos", "Para cuándo"])
        self.assertEqual(con(R.with_day(pide, "mañana"), "mañana"), ["Cliente", "Hora", "Productos", "Para cuándo"])      # una vez
        self.assertNotIn("Para cuándo", con(pide, "Suma los pedidos"))
        for ya in ({"name": "Fecha", "type": "fecha"}, {"name": "Es para mañana", "type": "si_no"}, {"name": "Válido", "type": "si_no", "ask": "¿es para el día 29?"}):
            self.assertNotIn("Para cuándo", con(pide + [ya], "Prepara el trabajo de mañana"), ya)
        self.assertNotIn("Para cuándo", con(pide[:2], "los de mañana"))       # sin renglones no se suma nada
        fs = R.fields(R.with_day(pide, "para hoy"))
        filas = [("p%d" % i, {"data": {"para_cuando": {"v": d}}}) for i, d in enumerate(["2026-12-29"] * 4 + ["2026-12-30", None])]
        f, dia, otros = R.other_days(fs, filas)
        self.assertEqual((f["name"], dia, otros), ("Para cuándo", "2026-12-29", [("p4", "2026-12-30")]))
        self.assertIsNone(R.other_days(fs, filas[:4]))
        self.assertIsNone(R.other_days(fs, filas[:2] + filas[4:5] * 2))     # mitad y mitad

    def test_cuando_se_hizo_no_es_para_cuando_es(self):
        """Preguntó «¿En qué fecha se ha hecho el pedido?»: unos documentos dieron la de entrega, otros ninguna, y dos clientes se quedaron sin cobrar (1-1-2027)."""
        pide = [{"name": "Pedido", "type": "filas", "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}]
        con = lambda n, a: [f["name"] for f in R.fields(R.with_day(pide + [{"name": n, "type": "fecha", "ask": a}], "Prepara el trabajo de mañana, martes 29"))][1:]
        for n, a in (("Fecha_Pedido", "¿En qué fecha se ha hecho el pedido?"), ("Fecha", "¿Cuándo se hizo el pedido?"), ("Fecha del pedido", ""), ("Order date", "When was the order placed?"), ("Fecha", "¿Qué día escribió el mensaje?")):
            self.assertEqual([R.spaced(n), "Para cuándo"], con(n, a))
        for n, a in (("Fecha_Pedido", "¿Para qué fecha es el pedido?"), ("Fecha del pedido", "¿Cuál es la fecha de entrega?"), ("Fecha", ""), ("Día", "¿Qué día lo quiere?"), ("Fecha de recogida", "")):
            self.assertEqual([R.spaced(n)], con(n, a))
        fs = R.fields(pide + [{"name": "Fecha pedido", "type": "fecha", "ask": "¿Cuándo se hizo?"}, {"name": "Para cuándo", "type": "fecha"}])
        filas = [("p%d" % i, {"data": {"fecha_pedido": {"v": "2026-12-28"}, "para_cuando": {"v": d}}}) for i, d in enumerate(["2026-12-29"] * 4 + ["2026-12-30"])]
        self.assertEqual(("Para cuándo", [("p4", "2026-12-30")]), (lambda f, _, otros: (f["name"], otros))(*R.other_days(fs, filas)))

    def test_fecha_valida_con_un_si_o_un_no(self):
        """«Fecha_Valida: ¿es para el martes 29? (Responder SI, NO o duda)» se tomaba por una fecha; con «sí» el Supermercado se quedó fuera (muestra 10, 1-1-2027)."""
        import datetime
        pide = "¿El pedido es para el martes 29 de diciembre de 2026? (Responder si es SI, NO o duda)"
        tipo = lambda n, a, t="texto": R.fields([{"name": n, "type": t, "ask": a}])[0]["type"]
        self.assertEqual("si_no", tipo("Fecha_Valida", pide))
        self.assertEqual("si_no", tipo("Fecha", "¿Es para el martes 29?"))
        self.assertEqual("si_no", tipo("Delivery date", "Is it for December 29? Answer yes or no"))
        for n, a in (("Fecha_Valida", "¿Cuál es la fecha?"), ("Fecha de entrega", "¿Para qué día es? Si no consta, déjalo vacío"), ("Fecha", ""), ("Fecha de vencimiento", "La fecha en que vence; si no, vacío"), ("Fecha", "¿Qué día es: el 29 o el 30?")):
            self.assertEqual("fecha", tipo(n, a), a)
        self.assertEqual("fecha", tipo("Fecha_Valida", pide, "fecha"))           # si dice que es una fecha, se respeta, y se entiende el «sí»
        fs = R.fields([{"name": "Fecha_Valida", "type": "fecha", "ask": pide}])

        def sale(text, dice):
            doc = R.Doc(text)
            doc.near = datetime.date(2026, 12, 28)
            return R.check_all(fs, {"fecha_valida": {"cita": text.split("\n")[0], "valor": dice}}, doc)[0]["fecha_valida"]["v"]
        self.assertEqual("2026-12-29", sale("Para mañana martes 29\n40 panes", "sí"))
        self.assertEqual("2026-12-29", sale("Para mañana martes 29\n40 panes", "2026-12-29"))
        self.assertEqual("2026-12-30", sale("Miércoles 30\n40 panes", "no"))
        self.assertIsNone(sale("Hola, 40 panes\nGracias", "No"))
        fs = R.fields([{"name": "Fecha_Valida", "type": "si_no", "ask": pide}])
        self.assertEqual(["sí", "no"], [sale("Martes 29\n40 panes", d) for d in ("2026-12-29", "2026-12-30")])

    def test_un_no_basta_aunque_los_demas_no_contesten(self):
        """Casi todos callaron y dos dijeron que no eran para el martes: se contaron igual."""
        pide = [{"name": "Para mañana", "type": "si_no", "ask": "¿El pedido es para mañana martes 29 de diciembre de 2026? (si/no)"}]
        filas = lambda *vs: [("p%d" % i, {"data": {"para_manana": {"v": v}}}) for i, v in enumerate(vs)]
        fs = R.fields(pide)
        self.assertEqual(("sí", ["p1"]), R.flagged(fs, filas(None, "no", None, None))[1:])
        self.assertIsNone(R.flagged(fs, filas(None, None, None)))
        self.assertIsNone(R.flagged(fs, filas("no", "no", None)))               # casi todos que no: se habrá entendido mal
        al_reves = R.fields([dict(pide[0], ask="¿El pedido es para otro día distinto del martes 29?")])
        self.assertIsNone(R.flagged(al_reves, filas(None, "no", None, None)))
        self.assertEqual("fecha", R.fields([dict(pide[0], ask="¿Para qué fecha es el pedido? (Importante: si es para el martes 29)")])[0]["type"])

    def test_la_fecha_de_entrega_escrita_en_un_formulario(self):
        import datetime
        D = datetime.date
        for t, es in (("Orden de pedido\nFecha: 28/12/2026\nFecha de entrega: 29/12/2026\nHora: 07:30", D(2026, 12, 29)), ("Pedido del 20/12/2026\nEntrega: 29/12/2026", D(2026, 12, 29)), ("Order date: 2026-12-20\nDelivery date: 2026-12-29", D(2026, 12, 29)),
                      ("Fecha de entrega: 29/12/2026\nFecha de entrega: 30/12/2026", None), ("Fecha: 28/12/2026\nSe entregó el pedido anterior el 12/12/2026", None), ("Fecha de entrega: lo antes posible\nFecha: 28/12/2026", None)):
            doc = R.Doc(t)
            doc.near = D(2026, 12, 28)
            self.assertEqual(es and es.isoformat(), (R.the_day(doc) or {}).get("v"), t)

    def test_una_lista_se_llama_como_lo_que_tiene(self):
        fs = R.fields([{"name": "Es para mañana", "type": "si_no", "ask": "¿es para el martes?"}, {"name": "Se renueva", "type": "si_no"}, {"name": "Vence", "type": "fecha"}])
        una = lambda n, c, d="", h="", t="": {"nombre": n, "columna": c, "desde": d, "hasta": h, "contiene": t}
        dice = [una("Faltas de ingredientes", "Es para mañana", "2026-12-29", "2026-12-29", "si"), una("Preguntas pendientes", "Es para mañana", "2026-12-29", "2026-12-29"),
                una("Renovación automática", "Se renueva", t="sí"), una("Acaban pronto", "Vence", "2027-01", "2027-03")]
        got = R.asked_lists("dime qué falta", fs, lambda m, s=None: json.dumps({"listas": dice}))
        self.assertEqual([(q["name"], q["from"]) for q in got], [("Es para mañana (si)", ""), ("Se renueva (sí)", ""), ("Acaban pronto", "2027-01")])

    def test_el_repetido_cuenta_una_vez_y_dos_pedidos_distintos_cuentan_los_dos(self):
        a = self.fila("Cafetería Sol", "Hola", ("pan", 30), ("rollo", 24))
        self.assertEqual(self.salen(a=a, b=self.fila("Pilar de la Cafetería Sol", "Por si no llegó el correo", ("rollo", 24), ("pan", 30))), {"b": "repite a"})
        self.assertEqual(self.salen(a=a, b=self.fila("Cafetería Sol", "Además", ("pan", 10))), {})

    def test_la_cancelacion_encuentra_a_quien_cancela(self):
        a = self.fila("Gimnasio Pulso", "Hola", ("galleta", 50))
        self.assertEqual(self.salen(a=a, b=self.fila(None, "Gimnasio Pulso: cancelen por favor el pedido de mañana")), {"a": "lo cancela b"})
        self.assertEqual(self.salen(a=a, b=self.fila(None, "¿Se puede cancelar con tarjeta?")), {})

    def test_cancelar_sin_los_nombres_de_la_lista(self):
        a = self.fila("Gimnasio Pulso", "Hola", ("Galleta de avena", 50), ("Pan integral", 6))
        quita = lambda *c: self.fila("Gimnasio Pulso", "Cancelen el pedido por favor", *c)
        for c in ([("Galletas y pan integral", None)], [("Galletas y pan integral", None), ("Pan integral", None)], [("galletas", None), ("panes integrales", 6)]):
            self.assertEqual(self.salen(a=a, b=quita(*c)), {"a": "lo cancela b", "b": "es una cancelación"}, c)
        for c in ([("galletas", None)], [("galletas y pan francés", None)], [("galletas", 10), ("pan integral", 6)]):        # solo una parte: lo decide el modelo
            self.assertEqual(self.salen(a=a, b=quita(*c)), {"b": "es una cancelación"}, c)

    def test_las_dudas_de_lo_que_no_cuenta_no_se_preguntan(self):
        a, b, c = self.fila("Hotel Sol", "x", ("pan", 120)), self.fila("Hotel Sol", "Son 150 en vez de 120", ("pan", 150)), self.fila("Bar Luna", "Cancelen el pedido", ("galletas", None))
        for r, t in ((b, "en esa frase también pone «120 panes»"), (c, "no dice: Cantidad")):
            r["bad"] = {"pedido": t}
            r["data"]["pedido"]["items"][0]["bad"] = t
        d = self.fila("Bar Luna", "Hola", ("galletas", 5))
        got = dict(R.settled(R.fields(self.FS), [("a", a), ("b", b), ("c", c), ("d", d)]))
        self.assertEqual(({n: r.get("bad") for n, r in got.items() if r.get("bad")}, got["b"]["data"]["pedido"]["items"][0].get("bad") or ""), ({}, ""))
        b["bad"] = {"pedido": "en esa frase también pone «130 panes»"}      # esa no es la vieja: sigue siendo una duda
        self.assertTrue(dict(R.settled(R.fields(self.FS), [("a", a), ("b", b)]))["b"]["bad"])

    def test_lo_mismo_para_otro_dia_es_otro_pedido(self):
        fs = R.fields(self.FS[:1] + [{"name": "Para cuándo", "type": "fecha"}] + self.FS[1:])
        def fila(cli, dia, n=50):
            r = self.fila(cli, "Hola", ("pan", n))
            r["data"]["para_cuando"] = {"v": dia}
            return r
        otros = [("z%d" % i, fila("Cliente %s" % "ABCDEF"[i], "2026-12-29", 5)) for i in range(6)]
        self.assertEqual(R.settle(fs, otros + [("a", fila("Bar Luna", "2026-12-29")), ("b", fila("Bar Luna", "2026-12-30"))]), [])
        self.assertEqual(R.settle(fs, otros + [("a", fila("Bar Luna", "2026-12-29")), ("b", fila("Bar Luna", None))]), [("b", "repite a")])

    def test_pagar_no_es_anular_ni_cambiar_la_bolsa_es_corregir(self):
        for t in ("Quiero 20 panes. Cancelo en efectivo al recibir", "Cancelo contra entrega", "No cancelen nada, todo sigue igual", "Free cancellation of the order", "¿Cuál es la política de cancelación de pedidos?",
                  "Pago y cancelo el saldo mañana", "quiero cancelar la factura pendiente", "Quiero 20 panes, con la bolsa azul en vez de la roja"):
            self.assertEqual(R.marked(t), "", t)
        for t, m in (("Por favor anulen la reserva del viernes", "cancela"), ("Please cancel my order", "cancela"), ("Al final cancelamos", "cancela?"), ("Son 150 en lugar de 120", "corrige"), ("Para el martes en vez del lunes", "corrige"),
                     ("注文をキャンセルします", "cancela")):
            self.assertEqual(R.marked(t), m, t)

    def test_nombres_en_japones(self):
        a, b = self.fila("田中商店", "x", ("パン", 5)), self.fila("佐藤商店", "x", ("パン", 5))
        self.assertEqual(self.salen(a=a, b=b), {})
        self.assertEqual(self.salen(a=a, b=self.fila("田中商店", "x", ("パン", 5))), {"b": "repite a"})

    def test_en_un_documento_largo_esas_palabras_no_dicen_nada(self):
        self.assertEqual((R.marked("Cancelen el pedido"), R.marked("En vez de 10, 12"), R.marked("Quiero 10"), R.marked("cancelar " + "x " * 2000)), ("cancela", "corrige", "", ""))

    def test_dos_datos_en_uno_son_dos_datos(self):
        fs = R.fields([{"name": "Cliente_Hora", "type": "texto", "ask": "quién y cuándo", "columns": [{"name": "Cliente", "type": "texto"}, {"name": "Hora", "type": "texto"}]}, self.FS[1]])
        self.assertEqual([(f["name"], f["type"]) for f in fs], [("Pedido", "filas"), ("Cliente", "texto"), ("Hora", "texto")])
        self.assertIn("quién y cuándo", fs[1]["ask"])

    def test_un_renglon_partido_en_dos_es_uno(self):
        f = R.fields([{"name": "Contacto", "type": "filas", "columns": [{"name": "Cliente", "type": "texto"}, {"name": "Hora", "type": "texto"}]}])[0]
        doc = R.Doc("Clínica San Telmo\nHora de entrega: 7:30 a. m.")
        items, bad = R.check_rows(f, [{"cita": "Clínica San Telmo", "cliente": "Clínica San Telmo", "hora": None}, {"cita": "Hora de entrega: 7:30 a. m.", "cliente": None, "hora": "7:30 a. m."}], doc)
        self.assertEqual(([i["cells"] for i in items], bad), ([{"cliente": "Clínica San Telmo", "hora": "07:30"}], ""))

    def test_manana_no_es_una_hora(self):
        """El hotel corrige su pedido: de «150 panes para mañana» salió «mañana» como hora, y al hotel se le escribió «Entrega a las: mañana» (panadería, 1-1-2027)."""
        f = R.fields([{"name": "Pedido", "type": "filas", "columns": [{"name": "producto", "type": "texto"}, {"name": "cantidad", "type": "numero"}, {"name": "hora_entrega", "type": "texto"}]}])[0]
        correo = ("De: Hotel Mirador <p@ejemplo.test>\nFecha: Mon, 28 Dec 2026 22:01:00 -0500\nAsunto: Corrección\n\nBuenas noches. Corrección a nuestro pedido de esta tarde para mañana 29 de diciembre: "
                  "en vez de 120 panes, que sean 150. Los 60 croissants y las 8 tortas quedan igual, %s. Gracias.")
        sale = lambda fin, *hs: R.check_rows(f, [{"cita": "%d %s" % (n, p), "producto": p, "cantidad": n, "hora_entrega": h} for (n, p), h in zip(((150, "panes"), (60, "croissants"), (8, "tortas")), hs)],
                                             R.Doc((correo % fin).replace("que sean 150", "que sean 150 panes")))
        horas = lambda r: [i["cells"]["hora_entrega"] for i in r[0]]
        self.assertEqual((["06:30"] * 3, ""), (lambda r: (horas(r), r[1]))(sale("a las 6:30 a. m", "mañana", "6:30 a. m.", "6:30 a. m.")))
        self.assertEqual(["06:30"] * 3, horas(sale("a las 6:30 de la mañana", "mañana 29 de diciembre", "06:30", "06:30")))
        # si puede ser otra cosa, no se adivina: se vuelve a preguntar, o se deja como estaba
        r = sale("a las 6:30 a. m. y las tortas a las 9:00", "mañana", "06:30", "09:00")
        self.assertEqual((["mañana", "06:30", "09:00"], "no es una hora"), (horas(r), r[1]))
        self.assertEqual("mañana", horas(sale("a las 6:30 a. m.; los panes, por la mañana", "mañana", "06:30", "06:30"))[0])
        self.assertEqual("mañana", horas(sale("a las 6:30 a. m.; los panes, por la tarde", "mañana", "06:30", "06:30"))[0])
        r = sale("sin prisa", "mañana", "mañana", "mañana")
        self.assertEqual((["mañana"] * 3, ""), (horas(r), r[1]))
        uno = R.fields([{"name": "Hora de entrega", "type": "texto"}, {"name": "Fecha y hora de entrega", "type": "texto"}])
        self.assertEqual(["no es una hora", ""], [R.check(x, {"valor": "mañana", "cita": "para mañana"}, R.Doc("Lo quiero para mañana a las 7:15"))[1] for x in uno])

    def test_un_7_es_una_hora_si_se_pregunto_la_hora(self):
        self.assertEqual((R.hour("7", True), R.hour("7"), R.hour("a las 16", True), R.hour("45", True)), ("07:00", None, "16:00", None))
        f = R.fields([{"name": "Hora de entrega", "type": "texto"}, {"name": "Días de entrega", "type": "texto"}])
        self.assertEqual([R.check(x, {"valor": "7", "cita": "a las 7"}, R.Doc("Lo quiero a las 7 en punto"))[0]["v"] for x in f], ["07:00", "7"])


class HuecoDelMotor(unittest.TestCase):
    def test_lo_leido_de_la_conversacion_se_guarda_antes_de_revisar_y_se_recupera_despues(self):
        from jayth import core
        m, hecho = core.LlamaManager() if hasattr(core, "LlamaManager") else type(core.LLM_MGR)(), []

        def llamada(que, sid, _t):
            hecho.append((que, sid))
            os.makedirs(core.SLOT_DIR, exist_ok=True)
            open(m._slot_files(sid)[0], "wb").close()
            return {"n_saved": 5000, "n_restored": 5000}
        m._slots_on, m.mine, m._slot_call, m.yield_warm, m._slot_sig, m.slot_prune = True, lambda: True, llamada, lambda: None, lambda cfg=None: "x", lambda: None
        m.before_request("conv")
        m.after_step("conv", 5000)
        for _ in range(3):                                              # tres documentos: se guarda una sola vez
            m.slot_lend()
        self.assertEqual(hecho, [("save", "conv")])
        m.before_request("conv")
        self.assertEqual(hecho[-1], ("restore", "conv"))
        self.assertEqual((m.slot_sid, m.slot_fresh, m.slot_tokens), ("conv", True, 5000))
        m.before_request("otra", keep=False)                            # una conversación temporal no se guarda en el disco
        m.after_step("otra", 5000)
        m.slot_lend()
        self.assertNotIn(("save", "otra"), hecho)


class Fotos(unittest.TestCase):
    def test_una_nota_a_mano_la_mira_el_modelo_y_una_pagina_llena_no(self):
        visto, real = [], lectura.ocr_images
        self.addCleanup(setattr, lectura, "ocr_images", real)
        look = lambda p: visto.append(p) or "40 panes franceses\nDon Hernán"
        lectura.ocr_images = lambda f, stop=None: ["44crnáv1"]
        self.assertIn("Don Hernán", R.text_of("nota.png", None, look))
        self.assertEqual(R.text_of("nota.png", None, lambda p: ""), "44crnáv1")      # si no pudo mirarla, lo que haya leído el sistema
        self.assertEqual(R.text_of("nota.png"), "44crnáv1")                          # un modelo que no ve
        lectura.ocr_images = lambda f, stop=None: ["Factura con mucho texto. " * 60]
        self.assertIn("Factura", R.text_of("factura.png", None, look))
        self.assertEqual(visto, ["nota.png"])


class Excel(unittest.TestCase):
    def test_fechas_de_verdad_y_textos_tal_cual(self):
        p = os.path.join(tempfile.mkdtemp(), "x.xlsx")
        self.addCleanup(shutil.rmtree, os.path.dirname(p), True)
        office.write_sheets(p, [("Hoja", [["A", "B", "C"], [("d", "2027-03-21"), ("t", "**007**"), 12.5]])])
        t = lectura.full_text(p)
        self.assertIn("2027", t)
        self.assertIn("**007**", t)
        self.assertEqual(office.write_xlsx(p, "| A |\n|---|\n| 1 |\n")["hojas"], [("Hoja1", 1)])


class EnElAgente(TA.ConModelo):
    def test_una_llamada_revisa_la_carpeta(self):
        def modelo(q):
            m = q["messages"]
            if m[0]["content"].startswith("Revisas documentos"):
                i = int(m[1]["content"].split("Documento: c")[1][0])
                return {"texto": json.dumps(bueno("Empresa%d S.A.S." % i, i * 1000000, "2026-02-%02d" % i))}
            if m[-1]["role"] == "tool":
                return {"texto": "Hecho."}
            return {"acciones": [("review_files", {"files": ["Contratos"], "fields": CAMPOS, "path": "tabla.xlsx",
                                                   "lists": [{"name": "Vencen", "field": "Fecha de fin", "from": "2027-02-02", "to": "2027-02-28"}]})]}
        srv = self.servidor(*[modelo] * 8, rutas=TA.PROPS)
        for i in (1, 2, 3):
            TA.escribe(os.path.join(self.trabajo, "Contratos", "c%d.txt" % i), CONTRATO % ("Empresa%d S.A.S." % i, "%d.000.000" % i, "%d de febrero de 2026" % i))
        s, _ev = self.corre("Revisa los documentos de la carpeta Contratos y crea un Excel")
        dijo = self.resultados(s)[0]["content"]
        self.assertIn("Revisados 3 de 3", dijo)
        self.assertIn("Vencen: 2 documentos", dijo)
        self.assertTrue(os.path.isfile(os.path.join(self.trabajo, "tabla.xlsx")))
        self.assertIn("Contratos/ (carpeta con 3 archivos: 3 .txt)", srv.pedidos[0]["messages"][-1]["content"])
        self.assertNotIn("tools", srv.pedidos[1])                       # cada documento va aparte y en blanco

    def test_otra_lista_de_la_misma_tabla_sin_releer(self):
        def modelo(q):
            m = q["messages"]
            if m[0]["content"].startswith("Revisas documentos"):
                i = int(m[1]["content"].split("Documento: c")[1][0])
                return {"texto": json.dumps(bueno("Empresa%d S.A.S." % i, i * 1000000, "2026-02-%02d" % i))}
            hechas = sum(x["role"] == "tool" for x in m)
            lista = lambda n, a: [{"name": n, "field": "Fecha de fin", "from": a, "to": "2027-02-28"}]
            return [{"acciones": [("review_files", {"files": ["Contratos"], "fields": CAMPOS, "path": "tabla.xlsx", "context": "soy el contratante"})]},
                    {"acciones": [("review_files", {"files": [], "fields": [], "path": "tabla.xlsx", "lists": lista("Vencen", "2027-02-02")})]},
                    {"acciones": [("review_files", {"files": [], "fields": [], "path": "tabla.xlsx", "lists": lista("La última", "2027-02-03")})]},
                    {"texto": "Hecho."}][hechas]
        srv = self.servidor(*[modelo] * 12, rutas=TA.PROPS)
        for i in (1, 2, 3):
            TA.escribe(os.path.join(self.trabajo, "Contratos", "c%d.txt" % i), CONTRATO % ("Empresa%d S.A.S." % i, "%d.000.000" % i, "%d de febrero de 2026" % i))
        s, _ev = self.corre("Revisa los documentos de la carpeta Contratos y crea un Excel")
        r = [x["content"] for x in self.resultados(s)]
        self.assertIn('"files": [], "fields": [], "lists": [{"name": "Lista de Fecha de fin", "field": "Fecha de fin"', r[0])
        self.assertIn("Vencen: 2 documentos", r[1])
        self.assertIn("ya estaban hechos", r[1])
        self.assertIn("La última: 1 documentos", r[2])
        self.assertIn("Vencen", r[2])                                   # la lista de antes sigue en el Excel
        self.assertEqual(sum(q["messages"][0]["content"].startswith("Revisas documentos") for q in srv.pedidos), 3)

    def test_de_una_carpeta_grande_vuelve_el_resumen_y_las_listas_las_saca_jayth(self):
        def modelo(q):
            m = q["messages"]
            if m[0]["content"].startswith("Revisas documentos"):
                i = int(m[1]["content"].split("Documento: c")[1][:2])
                return {"texto": json.dumps(bueno("Empresa%d S.A.S." % i, 1000000 + i, "2025-%02d-05" % (i % 12 + 1)))}
            hechas = sum(x["role"] == "tool" for x in m)
            return [{"acciones": [("review_files", {"files": ["Contratos"], "fields": CAMPOS, "path": "tabla.xlsx"})]},
                    {"acciones": [("review_files", {"files": [], "fields": [], "path": "tabla.xlsx", "lists": [{"name": "Vencen", "field": "Fecha de fin", "from": "2026-01-01", "to": "2026-01-31"}]})]},
                    {"texto": "Hecho."}][hechas]
        self.servidor(*[modelo] * 40, rutas=TA.PROPS)
        for i in range(10, 46):
            TA.escribe(os.path.join(self.trabajo, "Contratos", "c%d.txt" % i), CONTRATO % ("Empresa%d S.A.S." % i, "%d" % (1000000 + i), "2025-%02d-05" % (i % 12 + 1)))
        s, _ev = self.corre("Revisa la carpeta Contratos, crea un Excel y dime cuáles vencen en enero")
        r = [x["content"] for x in self.resultados(s)]
        self.assertIn("Fecha de fin: 36 de 36, de 2026-01-05 a 2026-12-05", r[0])
        self.assertIn("Valor mensual: 36 de 36, de 1000010 a 1000045; suman 36000990", r[0])
        self.assertNotIn("c12.txt", r[0])                               # la tabla entera no vuelve a la conversación
        self.assertLess(len(r[0]), 3000)
        self.assertIn("Vencen: 3 documentos", r[1])
        self.assertIn("c12.txt | 2026-01-05 (ya pasó)", r[1])

    def test_las_listas_salen_de_lo_que_pidio_el_usuario_y_la_respuesta_se_comprueba(self):
        vistas = []

        def modelo(q):
            m = q["messages"]
            if m[0]["content"].startswith("Revisas documentos"):
                i = int(m[1]["content"].split("Documento: c")[1][:2])
                return {"texto": json.dumps(bueno("Empresa%d S.A.S." % i, 1000000 + i, "2025-%02d-05" % (i % 12 + 1)))}
            if "¿Qué listas de documentos pide" in str(m[-1]["content"]):
                vistas.append(m[-1]["content"])
                return {"texto": json.dumps({"listas": [{"nombre": "Vencen en enero", "columna": "Fecha de fin", "desde": "2026-01-01", "hasta": "2026-01-31", "contiene": ""},
                                                       {"nombre": "Todos", "columna": "Contraparte", "desde": "", "hasta": "", "contiene": ""}]})}
            avisos = [x["content"] for x in m if x["role"] == "user" and str(x["content"]).startswith("[Comprobación")]
            if not any(x["role"] == "tool" for x in m):
                return {"acciones": [("review_files", {"files": ["Contratos"], "fields": CAMPOS, "path": "tabla.xlsx"})]}
            return {"texto": ["Vencen Tech Solutions S.L. (2027-02-15) y Empresa12 S.A.S.", "Vencen Empresa12 S.A.S. (2026-01-05), Empresa24 S.A.S. y Empresa36 S.A.S."][min(1, len(avisos))]}
        self.servidor(*[modelo] * 40, rutas=TA.PROPS)
        for i in range(10, 46):
            TA.escribe(os.path.join(self.trabajo, "Contratos", "c%d.txt" % i), CONTRATO % ("Empresa%d S.A.S." % i, "%d" % (1000000 + i), "2025-%02d-05" % (i % 12 + 1)))
        s, ev = self.corre("Revisa la carpeta Contratos, crea un Excel y dime cuáles vencen en enero de 2026")
        r = self.resultados(s)[0]["content"]
        self.assertIn("cuáles vencen en enero de 2026»", vistas[0])            # su mensaje, sin lo que Jayth añade detrás
        self.assertIn("- Fecha de fin (fecha)", vistas[0])
        self.assertIn("Vencen en enero: 3 documentos", r)
        self.assertNotIn("Todos:", r)                                          # una lista sin condición no es una lista
        auto = [m["content"] for m in s.data["messages"] if m["role"] == "user" and str(m["content"]).startswith("[Comprobación")]
        self.assertEqual(len(auto), 1)
        self.assertIn("2027-02-15, Vencen Tech Solutions S.L", auto[0])
        self.assertIn("Empresa36", s.data["messages"][-1]["content"])

    def test_avisa_de_los_plazos_que_ya_pasaron(self):
        campos = CAMPOS[:2] + [{"name": "Límite para avisar", "type": "fecha", "ask": "hasta cuándo"}]

        def modelo(q):
            m = q["messages"]
            if m[0]["content"].startswith("Revisas documentos"):
                i = int(m[1]["content"].split("Documento: c")[1][0])
                b = bueno("Empresa%d S.A.S." % i, 5, "2098-02-0%d" % i)
                return {"texto": json.dumps({"contraparte": b["contraparte"], "fecha_de_fin": b["fecha_de_fin"], "limite_para_avisar": {"cita": "vale avisar hasta el", "valor": "20%d5-01-10" % i}})}
            if any(x["role"] == "tool" for x in m):
                return {"texto": "Empresa1 S.A.S. y Empresa9 S.A.S."}
            return {"acciones": [("review_files", {"files": ["Contratos"], "fields": campos, "path": "t.xlsx", "lists": [{"name": "Vencen", "field": "Fecha de fin", "from": "2099-01-01", "to": "2099-12-31"}]})]}
        self.servidor(*[modelo] * 8, rutas=TA.PROPS)
        for i in (1, 9):
            TA.escribe(os.path.join(self.trabajo, "Contratos", "c%d.txt" % i), CONTRATO % ("Empresa%d S.A.S." % i, "5", "2098-02-0%d" % i) + "CUARTA. Solo vale avisar hasta el 20%d5-01-10." % i)
        s, _ev = self.corre("Revisa los documentos de la carpeta Contratos y crea un Excel")
        r = self.resultados(s)[0]["content"]
        self.assertIn("la fecha ya pasó: c1.txt (Límite para avisar: 2015-01-10).", r)

    def test_las_cifras_que_nadie_calculo_se_vuelven_a_mirar(self):
        def modelo(q):
            m = q["messages"]
            avisos = [x["content"] for x in m if x["role"] == "user" and str(x["content"]).startswith("[Comprobación")]
            if not any(x["role"] == "tool" for x in m):
                return {"acciones": [("query_tables", {"files": ["v.csv"], "queries": [{"sheet": "T", "sql": "SELECT SUM(importe) AS total FROM v"}]})]}
            return {"texto": "El total es 1.530, de 510 y 1020." if avisos else "El total es 9.999, con 777 de Ana, 888 de Luis y 1530 de otros."}
        self.servidor(*[modelo] * 6, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "v.csv"), "cliente,importe\nAna,510\nLuis,1020\n")
        s, ev = self.corre("¿Cuánto suma v.csv?")
        auto = [m["content"] for m in s.data["messages"] if m["role"] == "user" and str(m["content"]).startswith("[Comprobación")]
        self.assertEqual(len(auto), 1)
        self.assertIn("9.999, 777, 888.", auto[0])
        self.assertIn("1.530", s.data["messages"][-1]["content"])
        self.assertFalse([e for e in ev if e.get("t") == "info" and e.get("warn")])

    def test_se_nota_lo_inventado_y_lo_olvidado(self):
        sabe = "c1.pdf | Lácteos Monteverde S.A.S. | 2027-02-01"
        self.assertEqual(R.made_up("* **Lácteos Monteverde S.A.S.** vence el 1 de febrero de 2027", sabe), [])
        self.assertEqual(R.made_up("* **Digital Media S.A.** vence el 10/03/2027", sabe), ["2027-03-10", "Digital Media S.A."])
        self.assertEqual(R.made_up("Vence Lácteos Monteverde S.A.S. el 2027-02-01", sabe), [])        # la primera palabra no es del nombre
        filas = [("Vencen", [("001 a.pdf", ["Lácteos Monteverde S.A.S.", "suministro"]), ("002 b.pdf", ["Grupo Altomira S.A.", "suministro"])])]
        self.assertEqual(R.left_out("Vence Lácteos Monteverde S.A.S. (suministro).", filas), [("Vencen", ["002 b.pdf"])])
        self.assertEqual(R.left_out("Vencen el 001 a.pdf y el de Grupo Altomira S.A.", filas), [])

    def test_parar_corta_la_peticion_en_curso(self):
        def modelo(q):
            if q["messages"][0]["content"].startswith("Revisas documentos"):
                return {"espera": 30, "late": True}
            return {"acciones": [("review_files", {"files": ["Contratos"], "fields": CAMPOS, "path": "tabla.xlsx"})]}
        srv = self.servidor(*[modelo] * 8, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "Contratos", "c1.txt"), CONTRATO % ("Empresa1", "1", "1 de febrero de 2026"))

        paro = []

        def para(run):
            fin = time.time() + 60                                      # con el equipo muy ocupado tarda en llegar al documento
            while len(srv.pedidos) < 2 and time.time() < fin:
                time.sleep(0.01)
            time.sleep(0.2)
            paro.append(time.time())
            run.request_stop()
        self.corre("Revisa los documentos", al=para)
        self.assertEqual(len(srv.pedidos), 2)                           # se paró con el documento a medias, que es lo que se prueba
        self.assertLess(time.time() - paro[0], 20)                      # lo que tarda en parar, no en arrancar (el documento tardaría 30)

    def test_no_nombra_lo_que_no_se_dijo(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        TA.escribe(os.path.join(d, "Facturas 2026", "a.pdf"))
        TA.escribe(os.path.join(d, "notas.txt"))
        self.assertEqual(A.mentioned("mira las facturas 2026 por favor", d), ["Facturas 2026/ (carpeta con 1 archivo: 1 .pdf)"])
        self.assertEqual(A.mentioned("hola, ¿qué tal?", d), [])


class LaRespuestaFinal(TA.ConModelo):
    """Lo que dice al acabar se mira contra lo que salió de las cuentas."""
    def cuentas(self, *respuestas, malas=0):
        pan = {"sheet": "Pan", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto"}
        mala = {"sheet": "Falta", "sql": "SELECT nada FROM pedido"}
        pasos = [{"acciones": [("query_tables", {"files": ["pedido.csv"], "path": "P.xlsx", "queries": [pan, mala] if malas else [pan]})]}] + [{"texto": t} for t in respuestas]
        self.servidor(*pasos, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "pedido.csv"), "producto;cantidad\nPan;100\nTorta;45\nArepa;7\nBollo;9\nPan;5\n")
        s, ev = self.corre("Haz las cuentas")
        return [m["content"] for m in s.data["messages"] if m["role"] == "user" and m.get("_auto")], [e for e in ev if e.get("t") == "info"]

    def test_no_da_por_hecha_una_cuenta_que_no_salio(self):
        dichos, avisos = self.cuentas("No falta nada por comprar.", "De verdad, no falta nada.", malas=1)
        self.assertEqual(len(dichos), 1)
        self.assertIn("«Falta» (", dichos[0])
        self.assertIn("no digas que da cero", dichos[0])
        self.assertTrue(any(e.get("warn") and "«Falta»" in e["text"] for e in avisos))

    def test_si_todo_salio_no_dice_nada(self):
        dichos, avisos = self.cuentas("Son 105 panes y 45 tortas.")
        self.assertEqual((dichos, [e for e in avisos if e.get("warn")]), ([], []))

    def test_una_cifra_inventada_no_vale_por_repetirla(self):
        mal = "El total es 468.000, 570.800 y 253.600."
        dichos, avisos = self.cuentas(mal, mal)
        self.assertEqual(len(dichos), 1)
        self.assertTrue(any(e.get("warn") and "468.000" in e["text"] for e in avisos))

    def test_lo_que_dejo_en_otro_excel(self):
        q = lambda path, sheet, sql, f="pedido.csv": {"acciones": [("query_tables", {"files": [f], "path": path, "queries": [{"sheet": sheet, "sql": sql}]})]}
        self.servidor(q("Produccion.xlsx", "Pan", "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto"), q("Otro.xlsx", "Poco", "SELECT producto, cantidad FROM pedido WHERE cantidad < 10"), {"texto": "Hecho."},
                      q("Produccion.xlsx", "Poco", "SELECT * FROM otro", "Otro.xlsx"), {"texto": "Ya está todo junto."}, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "pedido.csv"), "producto;cantidad\nPan;100\nTorta;45\nArepa;7\nBollo;9\n")
        s, _ = self.corre("Crea Produccion.xlsx con el total de cada producto y de cuáles hay poco")
        dichos = [m["content"] for m in s.data["messages"] if m["role"] == "user" and m.get("_auto")]
        self.assertEqual(1, len(dichos), dichos)
        self.assertRegex(dichos[0], r"(?i)se ha quedado fuera.*otro\.xlsx.*SELECT \* FROM poco")
        self.assertEqual("Ya está todo junto.", s.data["messages"][-1]["content"])

    def test_la_misma_tabla_no_se_le_ensena_dos_veces(self):
        q = lambda x: {"acciones": [("query_tables", {"files": ["pedido.csv"], "path": "P.xlsx", "queries": [{"sheet": "Pan", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto" + x}]})]}
        self.servidor(q(""), q(" ORDER BY producto"), {"texto": "Hecho."}, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "pedido.csv"), "producto;cantidad\nArepa;7\nBollo;9\nPan;100\nTorta;45\n")
        s, _ = self.corre("Haz las cuentas")
        uno, dos = (m["content"] for m in self.resultados(s))
        self.assertIn("Torta | 45", uno)
        self.assertNotIn("Torta | 45", dos)
        self.assertIn("igual que antes", dos)

    def test_repetir_la_misma_cuenta_no_sirve_de_nada(self):
        """Con la respuesta ya escrita, el modelo volvió a hacer las mismas hojas cuatro veces: casi media hora sin gráfica."""
        q = {"acciones": [("query_tables", {"files": ["pedido.csv"], "path": "P.xlsx", "queries": [{"sheet": "Pan", "sql": "SELECT producto, SUM(cantidad) AS n FROM pedido GROUP BY producto"}]})]}
        otra = {"acciones": [("query_tables", {"files": ["pedido.csv"], "path": "P.xlsx", "queries": [{"sheet": "Todo", "sql": "SELECT SUM(cantidad) AS n FROM pedido"}]})]}
        self.servidor(q, q, otra, {"texto": "Hecho."}, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "pedido.csv"), "producto;cantidad\nArepa;7\nBollo;9\nPan;100\nTorta;45\n")
        s, _ = self.corre("Haz las cuentas")
        uno, dos, tres = (m["content"] for m in self.resultados(s))
        self.assertIn("ya son exactas", uno)
        self.assertRegex(dos, "ya estaba hecho en P.xlsx.*respuesta final")
        self.assertIn("ya son exactas", tres)                       # una hoja nueva sí es trabajo hecho


class Correos(unittest.TestCase):
    def _guarda(self, m):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        with open(os.path.join(d, "pedido.eml"), "wb") as f:
            f.write(bytes(m))
        return os.path.join(d, "pedido.eml")

    def test_un_correo_guardado_se_lee_con_sus_adjuntos(self):
        from email.message import EmailMessage
        m = EmailMessage()
        m["From"], m["Subject"] = "Ana Peña <ana@ejemplo.test>", "Pedido de mañana"
        m.set_content("<html><style>p{}</style><p>Van <b>30</b> panes.</p></html>", subtype="html")
        m.add_attachment("producto;cantidad\npan;30".encode("utf-8"), maintype="text", subtype="csv", filename="lista.csv")
        m.add_attachment(b"\0\1\2", maintype="application", subtype="octet-stream", filename="raro.bin")
        m.add_attachment(b"esto no es un word", maintype="application", subtype="octet-stream", filename="roto.docx")
        t = lectura.full_text(self._guarda(m))
        for x in ("De: Ana Peña", "Asunto: Pedido de mañana", "Van 30 panes.", "--- Adjunto: lista.csv ---\nproducto;cantidad", "(.bin: no se puede leer su texto)", "(no se pudo leer:"):
            self.assertIn(x, t)
        self.assertNotIn("p{}", t)
        self.assertIn(".eml", R.readable())

    def test_lo_que_no_es_un_correo_se_dice(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "x.eml")
        with open(p, "wb") as f:
            f.write(b"")
        self.assertRaises(RuntimeError, lectura.full_text, p)


class QueSePregunta(unittest.TestCase):
    def test_no_se_pide_lo_que_jayth_ya_pone(self):
        fs = R.fields([{"name": n, "type": "texto"} for n in ("Archivo", "Contraparte", "Cita Textual Peligrosa", "cita_textual", "Nombre del archivo", "Documento de identidad", "Cita médica")]
                       + [{"name": "Cita", "type": "fecha"}])
        self.assertEqual([f["name"] for f in fs], ["Contraparte", "Documento de identidad", "Cita médica", "Cita"])
        self.assertEqual([f["name"] for f in R.fields(["Archivo"])], ["Archivo"])      # si es lo único que pide, se le deja

    def test_lo_que_pide_varias_cosas_es_una_lista(self):
        tipos = {f["name"]: f["type"] for f in R.fields([{"name": n, "type": "texto"} for n in ("Cláusulas peligrosas", "Riesgos", "Klauseln", "Cláusula de cierre", "Contraparte")])}
        self.assertEqual(tipos, {"Cláusulas peligrosas": "lista", "Riesgos": "lista", "Klauseln": "lista", "Cláusula de cierre": "texto", "Contraparte": "texto"})


class LlamadaEscrita(TA.ConModelo):
    """Un modelo pequeño escribe la acción como texto, bien hecha y en varias líneas, en vez de llamarla."""
    TEXTO = ("Voy a revisarlos.\n\n```powershell\nreview_files(\n    files=[\"Contratos/\"],\n    fields=[\n        {\"name\": \"Contraparte\", \"type\": \"texto\", \"ask\": \"La otra (empresa)\"}\n"
             "    ],\n    path=\"tabla.xlsx\",\n    again=false\n)\n```")

    def test_se_entiende_en_varias_lineas_y_en_json(self):
        S = T.schemas(None)
        name, args, resto = A.closing_call(self.TEXTO, S)
        self.assertEqual((name, args["path"], args["again"], args["fields"][0]["ask"], resto), ("review_files", "tabla.xlsx", False, "La otra (empresa)", "Voy a revisarlos."))
        self.assertEqual(A.closing_call('Voy.\n```json\n{"name": "read_file", "arguments": {"path": "a)b.txt"}}\n```', S), ("read_file", {"path": "a)b.txt"}, "Voy."))

    def test_no_se_hace_lo_que_solo_se_cuenta_o_se_propone(self):
        S = T.schemas(None)
        for t in ('Usé read_file(path="a.txt") y salió bien: aquí tienes el resumen.', 'Puedes abrirlo con: open_target("x.txt")', 'read_file(path="a.txt"', "read_file(inventado=1)", ""):
            self.assertIsNone(A.closing_call(t, S), t)

    def test_cada_modelo_la_escribe_a_su_manera(self):
        S, quiero = T.schemas(None), ("read_file", {"path": "a.txt"})
        for t in ('{"tool_name": "read_file", "params": {"path": "a.txt"}}', '[{"name": "read_file", "arguments": "{\\"path\\": \\"a.txt\\"}"}]', "{'tool': 'read_file', 'path': 'a.txt',}",
                  '{"type": "function", "function": {"name": "read_file", "arguments": {"path": "a.txt"}}}', '{"read_file": {"path": "a.txt"}}',
                  '{"recipient_name": "functions.read_file", "parameters": {"path": "a.txt"}}'):
            for texto in (t, "Voy.\n```json\n%s\n```" % t):
                r = A.closing_call(texto, S)
                self.assertEqual(r and r[:2], quiero, texto)
                self.assertNotIn("[", r[2])
        for t in ('El archivo dice {"name": "read_file"} y ya está', '{"name": "Ana", "arguments": {"path": "a.txt"}}', 'function f() { return {"name": "x"} }', '{"tool_name": "read_file", "params": {"path": '):
            self.assertIsNone(A.closing_call(t, S), t)

    def test_borrar_o_ejecutar_no_se_hace_a_la_primera(self):
        srv = self.servidor({"texto": "Así se usaría:\n```\ndelete_path(path='a.txt')\n```"}, {"texto": "Era un ejemplo; no borré nada."}, {"texto": "Título"}, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "a.txt"), "hola")
        self.corre("¿Cómo borrarías a.txt?")
        self.assertTrue(os.path.exists(os.path.join(self.trabajo, "a.txt")))
        self.assertNotIn("tool_choice", srv.pedidos[1])                 # solo se le avisa: puede contestar que no hacía falta

    def test_si_no_se_entiende_se_le_exige_la_accion(self):
        srv = self.servidor({"texto": "Lo leo.\n```json\n{\"tool_name\": \"read_file\", \"params\": {\"ruta del archivo\": a.txt}}\n```"},
                            {"acciones": [("read_file", {"path": "a.txt"})]}, {"texto": "Dice hola."}, {"texto": "Título"}, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "a.txt"), "hola")
        s, _ev = self.corre("Lee a.txt")
        self.assertNotIn("tool_choice", srv.pedidos[0])
        self.assertEqual(srv.pedidos[1]["tool_choice"], "required")
        self.assertNotIn("tool_choice", srv.pedidos[2])                 # una sola vez: después puede contestar
        self.assertIn("hola", self.resultados(s)[0]["content"])

    def test_se_hace_a_la_primera(self):
        def modelo(q):
            m = q["messages"]
            if m[0]["content"].startswith("Revisas documentos"):
                return {"texto": '{"contraparte": {"cita": "y Empresa1 S.A.S., en adelante EL CONTRATISTA", "valor": "Empresa1 S.A.S."}}'}
            return {"texto": "Hecho."} if m[-1]["role"] == "tool" else {"texto": self.TEXTO}
        srv = self.servidor(*[modelo] * 8, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "Contratos", "c1.txt"), CONTRATO % ("Empresa1 S.A.S.", "1.000.000", "1 de febrero de 2026"))
        s, _ev = self.corre("Revisa los documentos de Contratos")
        self.assertEqual(len(srv.pedidos), 3)                           # la llamada, el documento y la respuesta: nada de pedir que la repita
        self.assertIn("Revisados 1 de 1", self.resultados(s)[0]["content"])
        self.assertEqual(s.data["messages"][1]["content"], "Voy a revisarlos.")


class PreguntasYAvisos(TA.ConModelo):
    """Una respuesta vacía no cambia quién pidió la tarea, y una pregunta sin respuesta no la deja parada."""

    def test_un_aviso_de_jayth_no_es_la_peticion_del_usuario(self):
        def modelo(q):
            m = q["messages"]
            if m[0]["content"].startswith("Revisas documentos"):
                visto.append(json.dumps(m, ensure_ascii=False))
                return {"texto": '{"productos": [{"cita": "100 panes franceses", "producto": "Pan francés", "cantidad": 100}]}'}
            if m[-1]["role"] == "tool":
                return {"texto": "Hecho."}
            if "llegó vacía" in str(m[-1]["content"]):
                return {"acciones": [("review_files", {"files": ["Pedidos/"], "path": "p.xlsx", "fields": [{"name": "Productos", "type": "filas", "ask": "qué pide",
                                      "columns": [{"name": "Producto", "type": "texto"}, {"name": "Cantidad", "type": "numero"}]}]})]}
            return {"texto": ""}
        visto = []
        self.servidor(*[modelo] * 8, rutas=TA.PROPS)
        TA.escribe(os.path.join(self.trabajo, "Pedidos", "a.txt"), "Quiero 100 panes franceses para mañana.")
        office.write_sheets(os.path.join(self.trabajo, "Precios.xlsx"), [("Precios", [["Producto", "Precio"], ["Pan francés", 900], ["Pandebono", 2200]])])
        s, _ev = self.corre("Prepara los pedidos según Precios.xlsx")
        self.assertEqual([m.get("_auto") for m in s.data["messages"] if m["role"] == "user"], [None, True])
        self.assertIn("Pandebono", visto[0])                              # los nombres de su lista, aunque el modelo no la nombrara
        self.assertIn("«Producto» va como en Precios.xlsx", self.resultados(s)[0]["content"])

    def test_una_pregunta_sin_respuesta_no_deja_parada_la_tarea(self):
        pregunta = {"acciones": [("ask_user", {"question": "¿Cuántos pandebonos quiere Yuli?", "options": ["10", "20"]})]}
        self.servidor(pregunta, {"texto": "Hice el resto. ¿Cuántos quiere Yuli?"}, {"texto": "Título"}, rutas=TA.PROPS)
        real = A.Run._wait
        with mock.patch.object(A.Run, "_wait", lambda s, cid, minutes=0: real(s, cid, minutes and 0.005)):
            s, ev = self.corre("Prepara el trabajo")
        self.assertIn("Sigue con todo lo que no depende de la respuesta", self.resultados(s)[0]["content"])
        self.assertTrue(next(e for e in ev if e["t"] == "question")["timeout"])
        self.assertTrue(next(e for e in ev if e["t"] == "answer")["late"])

    def test_mientras_se_escribe_la_respuesta_no_se_corta(self):
        r = A.Run.__new__(A.Run)
        r.stop, r.pending = threading.Event(), {}
        t = threading.Thread(target=lambda: got.append(r._wait("x", minutes=0.05)))
        got = []
        t.start()
        while "x" not in r.pending:
            time.sleep(0.01)
        r.pending["x"]["typing"] = time.time()
        t.join(4)
        self.assertTrue(t.is_alive())
        r.resolve("x", "answer:20")
        t.join(30)
        self.assertEqual(got, ["answer:20"])

    def test_las_horas_se_escriben_igual(self):
        for a, b in (("7:15 am", "07:15"), ("10 am", "10:00"), ("6:30 a. m.", "06:30"), ("a las 4 de la tarde", "16:00"), ("8 de la noche", "20:00"), ("6h30", "06:30"), ("9 Uhr", "09:00"), ("12 am", "00:00"), ("12 pm", "12:00"), ("16:00", "16:00")):
            self.assertEqual(R.hour(a), b, a)
        for a in ("10", "10.30", "10 horas", "48 h", "25:00", "7-8 am", "14 pm", "12 de la noche", "por la mañana", "7:15 am, puerta de atrás"):
            self.assertIsNone(R.hour(a), a)
        f = R.fields([{"name": "Hora de entrega", "type": "texto"}])[0]
        self.assertEqual(R.check(f, {"valor": "10 am", "cita": "a las 10 am"}, R.Doc("Para mañana a las 10 am, por favor."))[0]["v"], "10:00")

    def test_la_misma_hora_no_es_el_mismo_cliente(self):
        fs = R.fields([{"name": "Cliente", "type": "texto"}, {"name": "Entrega", "type": "texto"}])
        filas = [("a", "Hotel Mirador", "06:30"), ("b", "Hotel Mirador", "6:30 a. m."), ("c", "Colegio", "9 de la mañana"), ("d", "Clínica 7", "06:30"), ("e", "Marta", "9 de la mañana")]
        rows = [(n, {"data": {"cliente": {"v": c}, "entrega": {"v": h}}}) for n, c, h in filas]
        self.assertEqual(R.repeated(fs, rows), [("Hotel Mirador", ["a", "b"])])


class LoQuePreguntaCadaModelo(unittest.TestCase):
    """Cada modelo pide los datos a su manera. Del ensayo de la oficina (31-12-2026): sin el número de factura, sin el proveedor, con los nombres pegados…"""
    DEBE = "En la carpeta Facturas están las facturas y en Pagos.csv lo que ya se pagó. Dime cuánto debemos a cada proveedor y avísame de las repetidas y de las que traigan mal la suma"
    t = staticmethod(lambda *ns: [{"name": n, "type": "fecha" if "ec" in n and "echa" in n else "numero" if n in ("Total", "TotalAPagar", "Monto") else "texto"} for n in ns])
    forma = staticmethod(lambda raw: [(f["name"], [c["name"] for c in f["columns"]]) if f["type"] == "filas" else f["name"] for f in R.fields(raw)])

    def test_nombres_pegados(self):
        for pegado, bien in (("FechaVencimiento", "Fecha vencimiento"), ("Hora_Entrega", "Hora Entrega"), ("TotalAPagar", "Total a pagar"), ("IVATotal", "IVA total"), ("Precio por unidad", "Precio por unidad"), ("NIT", "NIT"), ("iva", "iva"), ("CodigoSAP", "Codigo SAP"), ("fechaVencimiento", "fecha vencimiento"),
                            *[(x, x) for x in ("PREÇO", "DESCRIÇÃO", "COÛT", "GRÖSSE", "GERÄT", "LinkedIn", "WhatsApp", "kWh", "pH", "IVAincluido", "iPhone", "eMail")]):
            self.assertEqual(bien, R.spaced(pegado))

    def test_a_unas_facturas_les_hace_falta_su_numero(self):
        self.assertEqual(["Proveedor", "Número de factura", "Fecha Vencimiento", "Total", "Subtotal", "Impuesto"], sorted(self.forma(R.with_all(self.t("Proveedor", "Fecha_Vencimiento", "Total"), self.DEBE)), key=["Proveedor", "Número de factura", "Fecha Vencimiento", "Total", "Subtotal", "Impuesto"].index))
        self.assertIn("Proveedor", self.forma(R.with_all(self.t("Factura", "Fecha", "Monto"), self.DEBE)))
        for ya in ("Factura", "Número de factura", "N.º factura", "Referencia"):
            self.assertNotIn("Número de factura", [x for x in self.forma(R.with_all(self.t("Proveedor", ya, "Total"), self.DEBE)) if x != ya], ya)
        self.assertEqual(["Proveedor", "Total"], self.forma(R.with_all(self.t("Proveedor", "Total"), "Haz una tabla con el total de cada factura")))       # nadie habla de pagos: lo que pidió
        # en renglones, lo mismo, dentro de cada uno
        filas = [{"name": "Facturas", "type": "filas", "ask": "", "columns": self.t("Referencia", "FechaVencimiento", "TotalAPagar")}]
        self.assertEqual([("Facturas", ["Proveedor", "Referencia", "Fecha vencimiento", "Total a pagar", "Subtotal", "Impuesto"])], self.forma(R.with_all(filas, self.DEBE)))
        self.assertTrue(R.bill_rows(R.fields(filas)))
        for no in ([{"name": "Conceptos", "type": "filas", "columns": self.t("Concepto", "Total")}], [{"name": "Pedido", "type": "filas", "columns": ["Producto (texto)", "Cantidad (número)", "Total (número)"]}], self.t("Factura", "Total")):
            self.assertIsNone(R.bill_rows(R.fields(no)))

    def test_el_numero_se_llame_como_se_llame(self):
        """Con dos columnas de número, los pagos casaban con las dos y no salía ninguna cuenta."""
        for no in ("Nº de factura", "Nº da fatura", "Nro. de factura", "Factura Nro", "# de factura", "Invoice #", "Invoice ID", "Inv. No.", "NCF", "Comprobante", "Nota fiscal", "Rechnungs-Nr.", "Belegnummer", "N. fattura", "請求番号", "发票号"):
            self.assertNotIn("Número de factura", self.forma(R.with_all([{"name": "Proveedor", "type": "texto"}, {"name": no, "type": "texto"}, {"name": "Total", "type": "numero"}], self.DEBE)), no)
        for no in ("Fecha de factura", "Total factura", "Notas", "Fecha comprobante", "Comprobante de pago"):
            self.assertFalse(R._bill_no(R.fold(no)), no)

    def test_completar_no_quita_ni_confunde(self):
        filas = lambda name, *cs: [{"name": name, "type": "filas", "ask": "", "columns": self.t(*cs)}]
        muchas = self.forma(R.with_all(filas("Facturas", "Proveedor", "NIT", "Fecha emisión", "Fecha vencimiento", "Subtotal", "IVA", "Retención", "Total"), "¿Cuánto le debemos a cada proveedor? Cruza las facturas con los pagos"))
        self.assertEqual("Total", muchas[0][1][-1])
        self.assertIn("Número de factura", muchas[0][1])
        self.assertIsNone(R.bill_rows(R.fields(filas("Pedido", "Medicamento", "Vencimiento", "Total"))))
        self.assertEqual([("Facturas", ["Proveedor", "Referencia", "Total"])], self.forma(R.with_all(filas("Facturas", "Referencia", "Total"), "Suma lo facturado por cada proveedor")))
        # el total de un pedido no es de cada producto
        pedido = [{"name": n, "type": t} for n, t in (("Cliente", "texto"), ("Producto", "texto"), ("Unidades por empaque", "numero"), ("Precio total", "numero"))]
        self.assertIn("Precio total", self.forma(pedido))

    def test_el_precio_va_con_su_producto(self):
        compara = "Hay tres proveedores que venden lo mismo en empaques distintos. Compara el precio por unidad"
        suelto = [{"name": n, "type": t} for n, t in (("Producto", "texto"), ("Unidades por empaque", "numero"), ("Precio total", "numero"))]
        self.assertEqual(["Proveedor", ("Productos", ["Producto", "Unidades por empaque", "Precio total"])], self.forma(R.with_all(suelto, compara)))
        fila = lambda *cs: [{"name": "Proveedor", "type": "texto"}, {"name": "Productos", "type": "filas", "columns": [{"name": c, "type": "numero" if "recio" in c else "texto"} for c in cs]}]
        self.assertEqual(["Proveedor", ("Productos", ["Producto", "Precio del empaque", "Presentación"])], self.forma(R.with_all(fila("Producto", "Precio del empaque"), compara)))
        self.assertEqual(["Proveedor", ("Productos", ["Producto", "Empaque", "Precio unitario", "Precio"])], self.forma(R.with_all(fila("Producto", "Empaque", "Precio unitario"), compara)))


class MilesODecimales(unittest.TestCase):
    """El modelo escribe 38.500 tal como lo ve, y un número de JSON eso lo lee como 38,5."""

    def lee(self, texto, raw, name="Precio", cita=""):
        r, bad = R.check({"name": name, "type": "numero", "key": "x"}, {"valor": raw, "cita": cita or texto.split("\n")[0]}, R.Doc(texto))
        return r["v"]

    def test_el_precio_por_unidad_que_calculo_bien(self):
        """«paquete x 50», 149.000 y 2.980 cada uno: no está escrito, pero la cuenta es buena. Señalado como dudoso, el modelo dejaba fuera ese producto."""
        doc = R.Doc("Proveedor: Norte\nGuante paquete x 50 $ 149.000\nChazo bolsa x 1000 $ 41.500\nTornillo caja x 1000 $ 38.500\nLija bolsa x 10 $ 9.300\nSilicona unidad $ 9.150\nBroca paquete x 5 $ 19.800\nCinta caja x 72 $ 241.200")
        cols = [{"name": n, "key": k, "type": t} for n, k, t in (("Producto", "producto", "texto"), ("Precio unitario", "precio_unitario", "numero"), ("Presentación", "presentacion", "texto"), ("Precio", "precio", "numero"))]

        def fila(cita, cada, pack, precio, quien=cols):
            items, _ = R.check_rows({"name": "Precios", "columns": quien}, [{"cita": cita, "producto": cita.split()[0], "precio_unitario": cada, "presentacion": pack, "precio": precio}], doc)
            return items[0]["cells"]["precio_unitario"], items[0]["cells"]["precio"], bool(items[0].get("bad"))
        for (cita, cada, pack, precio), sale in (
                (("Guante paquete x 50 $ 149.000", 2980, "paquete x 50", 149000), (2980, 149000, False)),
                (("Chazo bolsa x 1000 $ 41.500", 41.5, "bolsa x 1000", 41500), (41.5, 41500, False)),        # no son 41.500 cada uno
                (("Tornillo caja x 1000 $ 38.500", 38.5, "caja x 1000", 38.5), (38.5, 38500, False)),        # el mismo en las dos casillas: la caja vale 38.500
                (("Silicona unidad $ 9.150", 9.15, "unidad", 9150), (9150, 9150, False)),
                (("Lija bolsa x 10 $ 9.300", 9300, "bolsa x 10", 9300), (930, 9300, False)),                   # el de la bolsa, copiado en las dos casillas
                (("Lija bolsa x 10 $ 9.300", 9.3, "bolsa x 10", 9.3), (930, 9300, False)),
                (("Broca paquete x 5 $ 19.800", 3900, "paquete x 5", 19800), (3900, 19800, True)),             # mal calculado: se señala
                (("Cinta caja x 72 $ 241.200", 3350, "caja", 241200), (3350, 241200, True))):                  # no se sabe de dónde sale
            self.assertEqual(sale, fila(cita, cada, pack, precio), cita)

    def test_el_precio_de_la_caja_y_el_de_cada_uno_no_se_mezclan(self):
        """De una cotización puso 4.100 (la caja de 100) y 2.980 (cada guante, de un paquete de 50 a 149.000): la cuenta dividía los guantes otra vez, y el proveedor
        salía a la tercera parte. Vale tanto en una línea como con cada celda en la suya, como salen las tablas de un PDF."""
        lista = (("Tornillo 6 x 1", "caja", 100, "4.100", 4100), ("Chazo 1/4", "bolsa", 1000, "41.500", 41.5), ("Guante, par", "paquete", 50, "149.000", 2980), ("Lija n.º 180", "bolsa", 10, "9.300", 930),
                 ("Silicona 280 ml", "unidad", 1, "9.150", 9150), ("Broca 1/4", "paquete", 5, "19.800", 3900))
        pack = lambda e, n: "%s x %d" % (e, n) if n > 1 else e
        for junta in (" | ", "\n"):
            doc = R.Doc("Proveedor: Norte\n" + "\n".join(junta.join((p, pack(e, n), "$ " + t)) for p, e, n, t, _ in lista) + "\nEntrega en 3 días.")
            for nombre, sale in (("precio", [4100, 41500, 149000, 9300, 9150, 3900]), ("precio unidad", [41, 41.5, 2980, 930, 9150, 3900])):
                cols = [{"name": "producto", "key": "producto", "type": "texto"}, {"name": nombre, "key": "precio", "type": "numero"}, {"name": "cantidad empaque", "key": "cantidad", "type": "numero"}]
                items, mal = R.check_rows({"name": "Precios", "columns": cols}, [{"cita": "%s %s" % (p, pack(e, n)), "producto": p, "precio": v, "cantidad": n} for p, e, n, _, v in lista], doc)
                self.assertEqual(sale, [i["cells"]["precio"] for i in items], (junta, nombre))
                self.assertEqual([False] * 5 + [True], [bool(i.get("bad")) for i in items])      # el que calculó mal se señala
                self.assertIn("3900", mal)

        cols = [{"name": n, "key": k, "type": t} for n, k, t in (("producto", "producto", "texto"), ("precio unidad", "cada", "numero"), ("cantidad empaque", "cantidad", "numero"), ("Precio", "precio", "numero"))]
        items, _ = R.check_rows({"name": "Precios", "columns": cols}, [{"cita": "%s %s" % (p, pack(e, n)), "producto": p, "cada": v, "cantidad": n, "precio": None} for p, e, n, _, v in lista[:5]], doc)
        self.assertEqual([(41, 4100), (41.5, 41500), (2980, 149000), (930, 9300), (9150, 9150)], [(i["cells"]["cada"], i["cells"]["precio"]) for i in items])      # dejó en blanco el que está escrito

        # «3 sillas, 1.500 en total»: 500 es lo que cuesta cada una, y no un paquete
        cols = [{"name": "producto", "key": "producto", "type": "texto"}, {"name": "cantidad", "key": "cantidad", "type": "numero"}, {"name": "precio", "key": "precio", "type": "numero"}]
        items, _ = R.check_rows({"name": "Pedido", "columns": cols}, [{"cita": "3 sillas azules", "producto": "sillas azules", "cantidad": 3, "precio": 500}], R.Doc("Quiero 3 sillas azules por $ 1.500 en total"))
        self.assertEqual(500, items[0]["cells"]["precio"])
        self.assertTrue(items[0]["bad"])

    def test_lo_que_copio_con_su_punto(self):
        lista = "Tornillo caja x 1000 $ 38.500 Chazo bolsa x 500 $ 21.900 Cinta caja x 5 $ 5.000 Broca $ 1.180.480"
        for raw, bien in ((38.5, 38500), (21.9, 21900), (38500, 38500), (5.0, 5000), (1180480, 1180480)):
            self.assertEqual(bien, self.lee(lista, raw))
        self.assertEqual(38500, self.lee("Total: $ 38.500 / IVA $ 6.147", 38.5, "Total"))      # un total nunca lleva tres decimales
        self.assertEqual(1234, self.lee("Total: 1.234 €", 1.234, "Total"))
        self.assertEqual(-38500, self.lee("Saldo -$ 38.500", -38.5, "Saldo"))
        self.assertEqual(2.5, self.lee("Comisión: 2.500 %\nTotal $ 1.250.000", 2.5, "Comisión"))
        self.assertEqual("", self.duda("Tornillo $ 38.500\nChazo $ 21.900", 38.5))

    def duda(self, texto, raw, name="Precio"):
        return R.check({"name": name, "type": "numero", "key": "x"}, {"valor": raw, "cita": texto.split("\n")[0]}, R.Doc(texto))[1] or ""

    def test_si_puede_ser_las_dos_cosas_se_dice(self):
        """«$ 10.456 por litro» puede ser cualquiera de los dos: se elige uno, pero no en silencio."""
        for texto, raw, name in (("Gasóleo $ 10.456 por litro", 10.456, "Precio"), ("Tarifa $ 1.250 por kWh", 1.25, "Tarifa"), ("Precio: 2.500 €/kg", 2.5, "Precio"), ("Precio unitario $ 1.500\nCantidad 10\nTotal $ 15", 1.5, "Precio unitario")):
            self.assertIn("miles o decimales", self.duda(texto, raw, name), texto)
        for texto, raw, name in (("Precio $ 1.500\nDescuento $ 0", 1.5, "Precio"), ("Total $ 1.500 por kg\nEnvío $ 15", 1.5, "Total"), ("Precio 2.500 € el kilo\nOtro 3.100 € el kilo", 2.5, "Precio")):
            self.assertEqual("", self.duda(texto, raw, name), texto)

    def test_una_cantidad_no_es_el_precio_de_al_lado(self):
        for texto, n in (("Pan x12 $ 12.000", 12), ("una torta $ 1.000", 1), ("Quiero dos empanadas, son $ 2.000", 2), ("5x Laptop $5,000", 5), ("Consulting 10h $10,000", 10), ("3x Stuhl 3.000 €", 3), ("Cinta caja x 5 $ 5.000", 5)):
            for name in ("Cantidad", "Unidades por empaque", "Precio"):
                self.assertEqual(n, self.lee(texto, n, name), texto)
        self.assertEqual(12, self.lee("Pan x12 $ 12.000", 12.0, "Cantidad"))

    def test_lo_que_ya_estaba_bien_no_se_toca(self):
        for texto, n in (("Gasolina 95: 1,459 €/l\nGasolina 98: 1,619 €/l", 1.459), ("Regular $3.459\nPremium $4.199\nDiesel $3.899", 3.459), ("Heizöl EL 1,029 €/Liter", 1.029), ("1 USD = 3.750 soles", 3.75), ("1 EUR = 1,085 USD", 1.085),
                         ("Precio 38,5 € y otro de 38.500 €", 38.5), ("$ 38.50 y $ 12.125", 12.125), ("0.500 €", 0.5), ("Total 12.50 €", 12.5)):
            self.assertEqual(n, self.lee(texto, n), texto)
        for texto, name, n in (("CIF 12.345.678-Z\nPeso neto 1.250 kg", "Peso neto", 1.25), ("Queso 1.250 kg x $ 28.000 = $ 35.000\nTOTAL $ 1.102.360", "Peso", 1.25), ("Promedio: 4.125\nSalario: $ 2.500.000", "Promedio", 4.125), ("Harina 1,500 kg", "Cantidad", 1.5)):
            self.assertEqual(n, self.lee(texto, n, name), texto)

    def test_en_los_renglones(self):
        f = R.fields([{"name": "Productos", "type": "filas", "columns": ["Producto (texto)", "Precio (número)"]}])[0]
        d = R.Doc("Precios con IVA\nTornillo drywall $ 38.500\nChazo plástico $ 4.150\n")
        items = R.check_rows(f, [{"producto": "Tornillo drywall", "precio": 38.5, "cita": "Tornillo drywall $ 38.500"}, {"producto": "Chazo plástico", "precio": 4150, "cita": "Chazo plástico $ 4.150"}], d)[0]
        self.assertEqual([38500, 4150], [i["cells"]["precio"] for i in items])


class DosQueSeParecen(unittest.TestCase):
    """Dos clientes con el mismo coche no se repiten, ni dos albaranes con distinto número; y una cancelación solo quita lo que cancela."""
    CAMPOS = [{"name": "Conceptos", "type": "filas", "columns": ["Producto (texto)", "Cantidad (número)"]}]

    def salen(self, datos, **docs):
        fs = R.fields([{"name": n, "type": "texto", "ask": ""} for n in datos] + self.CAMPOS)
        rows = []
        for n, (vals, pide, texto) in docs.items():
            d = {f["key"]: {"v": v} for f, v in zip(fs, vals)}
            d["conceptos"] = {"v": ["x"] * len(pide), "items": [{"cells": {"producto": p, "cantidad": c}, "v": p} for p, c in pide]}
            rows.append((n, {"data": d, "mark": R.marked(texto), "clues": R.clues(texto), "seen": "" if pide else texto, "bad": {}}))
        return dict(R.settle(fs, rows))

    def test_otro_cliente(self):
        x = [("Cambio de aceite", 1)]
        self.assertEqual({}, self.salen(["Cliente", "Vehículo"], a=(("Juan Pérez", "Toyota Corolla"), x, "Juan"), b=(("Marta Gil", "Toyota Corolla"), x, "Marta"), c=(("Luis Soto", "Renault Clio"), [("Frenos", 1)], "Luis")))
        self.assertEqual({}, self.salen(["Paciente", "Médico"], a=(("Ana Ruiz", "Dra. Paula Soler"), x, "Ana"), b=(("Pedro Mas", "Dra. Paula Soler"), x, "Pedro"), c=(("Eva Luz", "Dr. Marc Vila"), x, "Eva"), d=(("Iris Paz", "Dr. Hugo Rey"), x, "Iris")))
        self.assertEqual({"b": "repite a"}, self.salen(["Cliente", "Vehículo"], a=(("Juan Pérez", "Toyota Corolla"), x, "Juan"), b=(("Juan Pérez", "Toyota Corolla"), x, "Juan otra vez"), c=(("Luis Soto", "Renault Clio"), [("Frenos", 1)], "Luis")))

    def test_el_mismo_telefono_sin_nombre(self):
        docs = dict(a=(("Ana Ruiz", "300 555 0101"), [("Pan", 20)], "Ana, 20 panes"), b=(("", "+57 3005550101"), [("Pan", 30)], "Corrección: son 30, no 20"), c=(("Luis Soto", "300 555 0102"), [("Pan", 4)], "Luis"), d=(("Eva Luz", "300 555 0103"), [("Pan", 6)], "Eva"))
        self.assertEqual({"a": "lo corrige b"}, self.salen(["Cliente", "Teléfono"], **docs))
        docs["b"] = (("Pedro Mas", "300 555 0101"), [("Pan", 20)], "Pedro, 20 panes")       # el teléfono de la recepción, dos personas
        self.assertEqual({}, self.salen(["Cliente", "Teléfono"], **docs))

    def test_otro_numero(self):
        P = [("Pan", 20)]
        dos = lambda uno, otro: self.salen(["Cliente"], a=(("Bar Luna",), P, uno), b=(("Bar Luna",), P, otro), c=(("Hotel Mar",), [("Pan", 3)], "x"), d=(("Café Sol",), [("Pan", 9)], "y"))
        for uno, otro in (("Albarán 101 · 12/01/2026", "Albarán 102 · 13/01/2026"), ("Pedido #1045 Bar Luna 20 pan", "Pedido #1046 Bar Luna 20 pan"), ("Order 1045 Bar Luna", "Order 1046 Bar Luna"), ("Orden de compra 33. Bar Luna", "Orden de compra 34. Bar Luna"),
                          ("Lieferschein 101 vom 12.01.2026", "Lieferschein 102 vom 13.01.2026"), ("Ticket 5501 Bar Luna", "Ticket 5502 Bar Luna"), ("Factura N.º 101", "Factura N.º 102")):
            self.assertEqual({}, dos(uno, otro), uno)
        self.assertEqual({"b": "repite a"}, dos("Pedido 20 panes para el Bar Luna", "Les repito el pedido: 20 panes para el Bar Luna"))      # 20 son los panes, no el número

    def test_cancela_solo_lo_que_dice(self):
        otros = {"x": (("Hotel Mar",), [("Pan", 3)], "x"), "y": (("Café Sol",), [("Pan", 9)], "y"), "z": (("Tasca",), [("Pan", 2)], "z")}
        dos = dict(a=(("Bar Luna",), [("Croissant", 20)], "20 croissants"), b=(("Bar Luna",), [("Pan", 50)], "50 panes"), **otros)
        self.assertEqual({"a": "lo cancela c"}, self.salen(["Cliente"], c=(("Bar Luna",), [], "Por favor cancelen el pedido de croissants"), **dos))
        self.assertEqual({}, self.salen(["Cliente"], c=(("Bar Luna",), [], "Por favor cancelen el pedido"), **dos))                       # ¿cuál de los dos?: lo decide el modelo
        uno = dict(a=(("Bar Luna",), [("Croissant", 20)], "20 croissants"), **otros)
        self.assertEqual({"a": "lo cancela c"}, self.salen(["Cliente"], c=(("Bar Luna",), [], "Por favor cancelen el pedido"), **uno))
        self.assertEqual({}, self.salen(["Cliente"], c=(("Bar Luna",), [("Croissant", 20), ("Pan", 10)], "Se canceló la reunión de la tarde pero mantenemos el pedido de 20 croissants y añadimos 10 panes"), **uno))
        self.assertEqual({}, self.salen(["Cliente"], c=(("Bar Luna",), [("Croissant", 30)], "Hemos cancelado la compra con la otra panadería, así que serán 30 croissants"), **uno))

    def test_la_forma_de_la_empresa(self):
        for hay, dice in (("Talleres Ruiz SL", "Talleres Ruiz S.L."), ("Talleres Ruiz, S.L.", "Talleres Ruiz SL"), ("LACTEOS MONTEVERDE SAS", "Lácteos Monteverde S.A.S."), ("Aceros Beta SA de CV", "Aceros Beta S.A. de C.V."), ("Dupont SARL", "Dupont S.A.R.L.")):
            self.assertEqual([], R.made_up("Vence %s este mes" % dice, "a.pdf | %s" % hay), dice)
        self.assertTrue(R.made_up("Vence Aceros Gamma S.A. este mes", "a.pdf | Aceros Beta SA"))
        fs = R.fields([{"name": n, "type": t, "ask": ""} for n, t in (("Proveedor", "texto"), ("Número de factura", "texto"), ("Total", "numero"))])
        rows = R.together(fs, [(a, {"data": {f["key"]: {"v": v} for f, v in zip(fs, x)}}) for a, x in (("a.pdf", ("Aceros SA", "F-101", 500)), ("foto.jpg", ("ACEROS S.A.", "F-101", 500)), ("c.pdf", ("Maderas Río", "F-103", 250)))])
        self.assertEqual(["Aceros SA", "Aceros SA", "Maderas Río"], [r["data"]["proveedor"]["v"] for _, r in rows])
        self.assertIn("a.pdf y foto.jpg traen el mismo número", R.odd(fs, rows)[0])

    def test_la_cantidad_del_pedido_en_otras_palabras(self):
        ped = {"name": "Pedido", "type": "texto", "ask": "¿Qué productos quiere?"}
        for ask in ("¿Cuál es la cantidad?", "How many pieces?", "Combien ?", "Welche Menge?", "Quanti pezzi?", "いくつですか", "多少？", ""):
            self.assertEqual(["filas"], [f["type"] for f in R.fields(R.with_rows([ped, {"name": "Cantidad", "type": "numero", "ask": ask}]))], ask)
        self.assertEqual(["texto", "numero"], [f["type"] for f in R.fields(R.with_rows([ped, {"name": "Cantidad", "type": "numero", "ask": "¿Cuántas personas asisten?"}]))])
        self.assertEqual(["filas"], [f["type"] for f in R.fields(R.with_rows([{"name": "Productos", "type": "texto", "ask": "Código y cantidad de cada uno"}]))])

    def test_un_precio_no_es_otra_cantidad(self):
        fs = R.fields([{"name": "Trabajo", "type": "filas", "ask": "", "columns": ["Trabajo (texto)", "Cantidad (número)"]}])
        for texto, cuantas in (("Presupuesto: cambiar 4 llantas por 1.200.000 e incluir balanceo", 4), ("Cambiar las 4 ruedas por 320, IVA incluido", 4), ("Sustituir 3 ventanas por 1.450", 3), ("Cambiar 2 grifos por 95 cada uno", 2), ("Cambiar 4 ruedas por 200 euros", 4)):
            self.assertNotIn(float(cuantas), R.replaced(texto), texto)
            self.assertEqual([], R.missed(fs[0], [{"cells": {"trabajo": "x", "cantidad": float(cuantas)}, "q": texto}], R.Doc(texto)), texto)
        self.assertIn(120.0, R.replaced("Cambiar los 120 panes por 150 panes"))
        self.assertEqual(["en esa frase también pone «45 pandebonos»"], R.missed(fs[0], [{"cells": {"trabajo": "empanadas", "cantidad": 90.0}, "q": "90 empanadas y 45 pandebonos"}], R.Doc("90 empanadas y 45 pandebonos")))


class SinDormirse(unittest.TestCase):
    def test_se_pide_y_se_suelta_aunque_falle(self):
        with self.assertRaises(ValueError):
            with osys.awake("prueba"):
                raise ValueError
        if osys.WIN:
            import ctypes
            with mock.patch.object(ctypes, "windll", mock.MagicMock()) as w:
                with osys.awake():
                    pass
            self.assertEqual([c.args[0].value for c in w.kernel32.SetThreadExecutionState.call_args_list], [0x80000001, 0x80000000])


if __name__ == "__main__":
    unittest.main()
