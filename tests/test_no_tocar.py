"""Lo que Jayth completa o corrige por su cuenta en los datos que pide y contesta un modelo pequeño no puede estropear algo que estaba bien. Son casos de oficinas
distintas (floristería, clínica, abogados, ferretería, facturas…) que una revisión independiente encontró mal el 1-1-2027. Sin modelo, sin pantalla y sin internet."""
import atexit, datetime, json, os, re, shutil, sys, tempfile, threading, unittest

if not os.environ.get("JAYTH_HOME"):
    os.environ["JAYTH_HOME"] = tempfile.mkdtemp(prefix="jayth_notocar_")
    atexit.register(shutil.rmtree, os.environ["JAYTH_HOME"], True)
os.environ.setdefault("JAYTH_LANG", "es")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from jayth import i18n, office, revision as R, tablas as TB, tools as T      # noqa: E402

D = datetime.date
WS = ""
CASOS = []


def caso(nombre):
    return lambda fn: CASOS.append((nombre, fn)) or fn


def dato(n, t, a=""):
    return {"name": n, "type": t, "ask": a}


def filas(name, ask, *cols):
    return {"name": name, "type": "filas", "ask": ask, "columns": [{"name": c, "type": t} for c, t in cols]}


PEDIDO = filas("Pedido", "¿Qué pide?", ("Producto", "texto"), ("Cantidad", "numero"))
CLIENTE = dato("Cliente", "texto", "¿Quién es?")


def forma(pide, said=""):
    """Lo que se acaba pidiendo al modelo: [(dato, tipo, [columnas])]."""
    return [(f["name"], f["type"], ["%s:%s" % (c["name"], c["type"]) for c in f.get("columns") or []]) for f in R.fields(R.with_day(R.with_all(pide, said), said))]


def sale(pide, texto, valor, cita="", near=D(2026, 12, 28)):
    """(tipo, valor guardado, avisos) de un dato con lo que contesta el modelo."""
    fs, doc = R.fields([pide]), R.Doc(texto)
    doc.near = near
    out, bad = R.check_all(fs, {fs[0]["key"]: {"cita": cita, "valor": valor}}, doc)
    return fs[0]["type"], out[fs[0]["key"]]["v"], list(bad.values())


def renglones(cols, texto, *rows):
    f, doc = R.fields([filas("Pedido", "", *cols)])[0], R.Doc(texto)
    doc.near = D(2026, 12, 28)
    items, bad = R.check_rows(f, [dict(zip(["cita"] + [c["key"] for c in f["columns"]], r)) for r in rows], doc)
    return [list(i["cells"].values()) for i in items], bad


PRECIOS = [["Producto", "Precio por unidad"], ["Ramo de rosas", 20], ["Centro de mesa", 35], ["Corona", 60]]


def revisa(docs, pide, encargo, context=""):
    """review_files de verdad, con un modelo que contesta lo que se le diga. docs: {archivo: (texto, respuesta)} → (lo que dice, la primera cuenta hecha)."""
    d = tempfile.mkdtemp(dir=WS)
    os.makedirs(os.path.join(d, "Docs"))
    office.write_sheets(os.path.join(d, "Precios.xlsx"), [("Hoja1", PRECIOS)])
    for n, (t, _) in docs.items():
        with open(os.path.join(d, "Docs", n), "w", encoding="utf-8", newline="") as f:
            f.write(t)
    ctx = T.Ctx(d, threading.Event(), d)
    ctx.extras["ask"] = {"fn": lambda msgs, schema=None: json.dumps(docs[next(n for n in docs if n in msgs[1]["content"])][1]), "chars": lambda n: 9000, "model": "m", "workers": 1, "request": lambda: encargo}
    dice = T.review_files({"files": ["Docs"], "fields": pide, "path": "r.xlsx", "context": context}, ctx)
    cl = ctx.extras.get("cuentas_listas") or {}
    return dice, {r[0]: r[1] for r in TB.run(cl["archivos"], cl["cuentas"][:1])[1][0][2]} if cl else {}


def dos(n):
    return [{"cita": "%d coronas" % n, "producto": "Corona", "cantidad": n}, {"cita": "%d centros de mesa" % (n + 1), "producto": "Centro de mesa", "cantidad": n + 1}]


def cartas(gente, encargo, texto, aclarar=()):
    d = tempfile.mkdtemp(dir=WS)
    ctx = T.Ctx(d, threading.Event(), d)
    ctx.extras.update(ask={"fn": None, "request": lambda: encargo}, por_aclarar=list(aclarar),
                      cuentas_listas={"gente": {g: "Total: %d" % (k + 1) for k, g in enumerate(gente)}, "dicho": True, "cosas": []})
    return T.create_document({"path": "Cartas.docx", "content": texto}, ctx)


def parrafos(md):
    return [b[1].replace(office.BR, " ⏎ ") for b in office.parse(md) if b[0] == "p"]


# ---------------------------------------------------------------- 1. the_day + _DUE_LINE en check_all
@caso("01a la fecha de vencimiento buena se cambia por la de entrega, y sin aviso")
def _():
    r = sale(dato("Fecha de vencimiento", "fecha", "¿Cuándo vence?"), "Factura F-12\nVence el 20/01/2027\nEntrega: 29/12/2026", "2027-01-20", "vence en enero de 2027 sin falta")
    return r, r[1] == "2027-01-20"


@caso("01b la fecha de la factura (sin cita) se cambia por la de entrega")
def _():
    r = sale(dato("Fecha de la factura", "fecha", "¿Cuál es la fecha de la factura?"), "Factura F-12\nFecha: 20/12/2026\nFecha de entrega: 29/12/2026\nTotal 300", "2026-12-20")
    return r, r[1] == "2026-12-20"


@caso("01c no consta la fecha de nacimiento, la de firma ni la del pedido: se inventan con la de entrega")
def _():
    r = [sale(dato(n, "fecha", a), t, "no consta")[1] for n, a, t in (
        ("Fecha de nacimiento", "¿Cuándo nació el paciente?", "Paciente: Ana Ruiz\nRecogida: 29/12/2026\nAnalítica completa"), ("Fecha de firma", "¿Cuándo se firmó?", "Contrato de alquiler\nEntrega: 01/02/2027\nFirmado por las partes"),
        ("Fecha del pedido", "¿En qué fecha se hizo el pedido?", "Pedido 77\nFecha de entrega: 29/12/2026"), ("Fecha de vencimiento", "¿Cuándo vence?", "Factura F-12\nEntrega: 29/12/2026\nPago a 30 días"))]
    return r, r == [None] * 4


# ---------------------------------------------------------------- 2. other_day / straight / flagged
@caso("02a «¿Es para regalo el pedido de mañana?»: el sí y el no salen de la fecha")
def _():
    pide = dato("Para regalo", "si_no", "¿Es para regalo el pedido de mañana?")
    r = [sale(pide, t, "no consta")[1] for t in ("Martes 29\n2 ramos de rosas\nLola", "Miércoles 30\n2 ramos de rosas\nLola")]
    return r, r == [None, None]


@caso("02b lo mismo con «a domicilio», «cumpleaños» y «el seguro»")
def _():
    r = [sale(dato(n, "si_no", a), "Para mañana martes 29: 40 panes. Gracias", "no consta")[1] for n, a in (
        ("A domicilio", "¿Es para entregar a domicilio el martes 29?"), ("Cumpleaños", "¿El pedido de mañana es para un cumpleaños?"), ("Seguro", "¿Es para el seguro el trabajo de mañana?"))]
    return r, r == [None] * 3


@caso("02c floristería entera: los pedidos que no son para regalo salen de la cuenta (67 coronas → 17)")
def _():
    docs = {}
    for k, (quien, n, v, dia) in enumerate((("Ana", 20, "no", 1), ("Luis", 30, "no", 1), ("Eva", 1, "no consta", 1), ("Leo", 4, "no consta", 1), ("Sol", 5, "no consta", 1), ("Mar", 7, "no consta", 0))):
        docs["%d.txt" % k] = ("Soy %s. %squiero %d coronas y %d centros de mesa.%s" % (quien, "Para el martes 29, " * dia, n, n + 1, " No es un regalo." if v == "no" else ""),
                              {"cliente": {"cita": "Soy " + quien, "valor": quien}, "para_regalo": {"cita": "No es un regalo" if v == "no" else "", "valor": v}, "pedido": dos(n)})
    dice, suma = revisa(docs, [CLIENTE, dato("Para regalo", "si_no", "¿Es para regalo el pedido de mañana?"), PEDIDO],
                        "Hoy es lunes 28 de diciembre de 2026. Prepara el trabajo de mañana martes 29: cuántos hay que hacer de cada producto y cuáles son para regalo, según Precios.xlsx")
    return suma, suma.get("Corona") == 67


@caso("02d «los pedidos de hoy» (hechos hoy): los que son para el 30 y el 31 salen de la cuenta (60 coronas → 10)")
def _():
    docs = {}
    for k, (quien, n, dia) in enumerate((("Ana", 20, "el miércoles 30"), ("Luis", 30, "el jueves 31"), ("Eva", 1, ""), ("Leo", 4, ""), ("Sol", 5, ""))):
        docs["%d.txt" % k] = ("Soy %s. Quiero %d coronas y %d centros de mesa%s." % (quien, n, n + 1, " para " + dia if dia else ""),
                              {"cliente": {"cita": "Soy " + quien, "valor": quien}, "es_de_hoy": {"cita": "", "valor": "no consta"}, "pedido": dos(n)})
    dice, suma = revisa(docs, [CLIENTE, dato("Es de hoy", "si_no", "¿El pedido es de hoy, 28 de diciembre de 2026?"), PEDIDO], "Hoy es lunes 28 de diciembre de 2026. Suma los pedidos de hoy: cuántos hay de cada producto según Precios.xlsx")
    return suma, suma.get("Corona") == 60


@caso("02e la factura, el pago o la cita no son la entrega: «no» falso")
def _():
    r = [sale(dato(n, "si_no", a), t, "no consta")[1] for n, a, t in (
        ("Factura del 28", "¿La factura es del 28 de diciembre de 2026?", "Factura F-12\nTaller Ruiz\nFecha de entrega: 30/12/2026\nTotal 300"), ("Pago", "¿El pago es para el 29 de diciembre?", "Pedido 12\nFecha de entrega: 30/12/2026"),
        ("Cita el 29", "¿La cita es para el martes 29?", "Paciente: Ana\nRecogida: 30/12/2026\nCita pendiente de asignar"))]
    return r, r == [None] * 3


@caso("02f «no lo necesito para el martes 29», «cancelo lo del martes 29»: sale «sí»")
def _():
    r = [sale(dato("Para mañana", "si_no", "¿Es para mañana, martes 29 de diciembre?"), t, "no consta")[1] for t in ("Al final no lo necesito para el martes 29, ya os aviso.\nAna", "Hola, soy Ana. Cancelo lo que pedí para el martes 29. Gracias")]
    return r, "sí" not in r


@caso("02g si el contexto trae el día de la entrega, «mañana» se cuenta desde él y todos los del 29 salen «no»")
def _():
    near = R.said_today("Prepara el trabajo de mañana", "Panadería. Son los pedidos para mañana, martes 29 de diciembre de 2026")
    r = sale(dato("Para mañana", "si_no", "¿El pedido es para mañana?"), "Pedido de Ana\nFecha de entrega: 29/12/2026\n40 panes", "no consta", near=near)
    return (str(near),) + r, r[1] != "no"


# ---------------------------------------------------------------- 3. fields: fecha <-> si_no
@caso("03a una fecha explicada («Es el último día…», «Si es para mañana, pon…») pasa a ser un sí o un no")
def _():
    r = [R.fields([dato(n, t, a)])[0]["type"] for n, t, a in (
        ("Fecha de fin", "texto", "Es el último día de vigencia del contrato"), ("End date", "text", "It is the last day of the term"), ("Date de fin", "texte", "C'est le dernier jour du contrat"),
        ("Fecha de entrega", "texto", "Fecha de entrega del pedido; si es para mañana, pon la fecha de mañana"), ("Fecha de pago", "texto", "La fecha límite de pago. Si es el día 30, pon el 30 del mes de la factura"), ("Fecha_Cita", "", "Día de la cita (si es el lunes, pon la fecha del lunes)"))]
    return r, r == ["fecha"] * 6


@caso("03b …y la fecha que da el modelo se pierde")
def _():
    r = [sale(dato("Fecha", "texto", "La fecha del pedido. Si es para mañana martes 29, pon 2026-12-29"), "Para el miércoles 30 de diciembre, 40 panes", "2026-12-30", "Para el miércoles 30 de diciembre"),
         sale(dato("Fecha de fin", "texto", "Es el último día de vigencia del contrato"), "El contrato termina el 31 de marzo de 2027.", "2027-03-31", "termina el 31 de marzo de 2027")]
    return r, [x[1] for x in r] == ["2026-12-30", "2027-03-31"]


@caso("03c «¿Indica para cuándo lo quiere? (sí/no)», pedida como si_no, pasa a ser una fecha")
def _():
    r = [R.fields([dato(n, "si_no", a)])[0]["type"] for n, a in (("Dice cuándo", "¿Indica para cuándo lo quiere? (sí/no)"), ("Cita confirmada", "¿Está confirmado para qué día es la cita? (sí/no)"), ("States date", "Does it state for which date the booking is? (yes/no)"))]
    r.append(sale(dato("Dice cuándo", "si_no", "¿Indica para cuándo lo quiere? (sí/no)"), "Quiero 40 panes", "no"))
    return r, r[:3] == ["si_no"] * 3


# ---------------------------------------------------------------- 4. other_days / made_on
@caso("04a facturas: se filtra por el vencimiento de casi todas (46 coronas → 6)")
def _():
    docs = {}
    for k, (prov, em, ve, n) in enumerate((("Molinos", "2026-12-01", "2026-12-31", 1), ("Gas", "2026-12-02", "2026-12-31", 2), ("Luz", "2026-12-05", "2026-12-31", 3), ("Agua", "2026-12-15", "2027-01-15", 40))):
        docs["%d.txt" % k] = ("Proveedor: %s\nEmitida: %s\nVence: %s\n%d coronas, %d centros de mesa" % (prov, em, ve, n, n + 1),
                              {"proveedor": {"cita": "Proveedor: " + prov, "valor": prov}, "fecha_factura": {"cita": "Emitida: " + em, "valor": em}, "fecha_de_vencimiento": {"cita": "Vence: " + ve, "valor": ve}, "pedido": dos(n)})
    dice, suma = revisa(docs, [dato("Proveedor", "texto", "¿Quién cobra?"), dato("Fecha factura", "fecha", "¿En qué fecha se emitió?"), dato("Fecha de vencimiento", "fecha", "¿Cuándo vence?"), PEDIDO],
                        "Mañana tengo reunión con el contador. Resume estas facturas: cuánto hemos comprado de cada producto según Precios.xlsx")
    return suma, suma.get("Corona") == 46


@caso("04b la fecha de la boda, del envío o de la llegada se toma por la de cuándo se pidió")
def _():
    r = {n: R.made_on(R.fields([dato(n, "fecha", a)])[0]) for n, a in (("Fecha de la boda", "¿Qué día se realiza la boda?"), ("Fecha", "¿Qué día quiere recibirlo?"), ("Fecha de envío", "¿Qué día hay que enviarlo?"), ("Llegada", "¿Qué día llegan los huéspedes?"),
                                                                       ("Día de la cirugía", "¿En qué fecha se realizará?"), ("Date", "What day must it be sent?"))}
    return r, not any(r.values())


@caso("04c …y se pierde el aviso de que es la fecha en que se escribió el mensaje")
def _():
    r = sale(dato("Fecha de la boda", "fecha", "¿Qué día se realiza la boda?"), "[28/12/2026 10:22] Ana: quiero flores para mi boda", "2026-12-28", "28/12/2026 10:22")
    return r, bool(r[2])


@caso("04d facturas con su fecha de emisión: se añade «Para cuándo» porque el usuario dice «mañana»")
def _():
    r = [x[0] for x in forma([dato("Proveedor", "texto", "¿Quién cobra?"), dato("Fecha factura", "fecha", "¿En qué fecha se emitió?"), filas("Conceptos", "Cada renglón", ("Concepto", "texto"), ("Importe", "numero"))], "Mañana tengo reunión con el contador. Resume estas facturas")]
    return r, "Para cuándo" not in r


# ---------------------------------------------------------------- 5. _columns: la cantidad en texto pasa a número
@caso("05a «Cantidad» como texto con su unidad: «500 g» → 500, «1/2 kg» → 1, «media docena» → error")
def _():
    r = renglones((("Producto", "texto"), ("Cantidad", "texto")), "2 kg de tomate\n500 g de ajo\n1/2 kg de sal\nmedia docena de huevos",
                  ("2 kg de tomate", "tomate", "2 kg"), ("500 g de ajo", "ajo", "500 g"), ("1/2 kg de sal", "sal", "1/2 kg"), ("media docena de huevos", "huevos", "media docena"))
    return r, [x[1] for x in r[0]] == ["2 kg", "500 g", "1/2 kg", "media docena"]


@caso("05b «Unidades» (kg, sacos, m3) al lado de «Cantidad»: pasa a número")
def _():
    r = renglones((("Producto", "texto"), ("Cantidad", "numero"), ("Unidades", "texto")), "Cemento 12 sacos\nArena 3 m3", ("Cemento 12 sacos", "Cemento", 12, "sacos"), ("Arena 3 m3", "Arena", 3, "m3"))
    return r, r == ([["Cemento", 12, "sacos"], ["Arena", 3, "m3"]], "")


# ---------------------------------------------------------------- 6. with_amount
def pide_igual(pide, said=""):
    a = forma(pide, said)
    return a, a == [(f["name"], f["type"], ["%s:%s" % (c["name"], c["type"]) for c in f.get("columns") or []]) for f in R.fields(pide)]


@caso("06a se pierde un dato que pidió: «Cantidad a pagar»")
def _():
    r = [x[0] for x in forma([filas("Pedido", "¿Qué productos pide?", ("Producto", "texto")), dato("Cantidad a pagar", "numero", "¿Cuánto hay que pagar?"), CLIENTE])]
    return r, "Cantidad a pagar" in r


@caso("06b quejas")
def _():
    return pide_igual([CLIENTE, filas("Quejas", "¿De qué productos del pedido se queja y por qué?", ("Producto", "texto"), ("Motivo", "texto"))])


@caso("06c quejas, con la cantidad ya pedida en el pedido")
def _():
    return pide_igual([CLIENTE, PEDIDO, filas("Reclamaciones", "Productos con problemas", ("Producto", "texto"), ("Problema", "texto"))], "Dime cuántas unidades de cada producto hay que hacer y qué reclamaciones hay")


@caso("06d abogados: artículos de la ley")
def _():
    return pide_igual([filas("Artículos citados", "¿Qué artículos de la ley invoca la solicitud?", ("Artículo", "texto"), ("Resumen", "texto"))])


@caso("06e abogados, en inglés: court order")
def _():
    return pide_igual([filas("Articles", "Which articles of the code does the court order cite?", ("Article", "texto"), ("Summary", "texto"))])


@caso("06f ferretería: años de garantía")
def _():
    return pide_igual([filas("Productos", "¿Qué productos lleva y cuántos años de garantía tiene cada uno?", ("Producto", "texto"), ("Garantía", "texto"))])


@caso("06g clínica: cuántas veces al día")
def _():
    return pide_igual([dato("Paciente", "texto"), filas("Tratamiento", "¿Qué productos toma y cuántas veces al día?", ("Producto", "texto"), ("Pauta", "texto"))])


@caso("06h catálogo de un proveedor: plazo por pedido")
def _():
    return pide_igual([dato("Proveedor", "texto"), filas("Catálogo", "¿Qué productos ofrece y qué plazo de entrega da para cada pedido?", ("Producto", "texto"), ("Plazo", "texto"))])


@caso("06i …y cada queja queda «por comprobar: no dice: Cantidad»")
def _():
    fs = R.fields(R.with_all([CLIENTE, filas("Quejas", "¿De qué productos del pedido se queja y por qué?", ("Producto", "texto"), ("Motivo", "texto"))], ""))
    fila = lambda p, m, c: {"cita": c, "producto": p, "motivo": m, "cantidad": None}
    bad = R.check_all(fs, {"cliente": {"cita": "Soy Ana", "valor": "Ana"}, "quejas": [fila("pan", "duro", "El pan del pedido llegó duro"), fila("tarta", "aplastada", "la tarta, aplastada")]}, R.Doc("Soy Ana. El pan del pedido llegó duro y la tarta, aplastada."))[1]
    return bad, not bad


# ---------------------------------------------------------------- 7. same_hour
PAN = (("Producto", "texto"), ("Cantidad", "numero"), ("Hora", "texto"))


@caso("07a dos entregas en días distintos: la hora del jueves se pone a lo de mañana")
def _():
    r = renglones(PAN, "Hola. 20 panes para mañana. Las 2 tortas son para el jueves a las 10:00. Gracias", ("20 panes para mañana", "panes", 20, "mañana"), ("Las 2 tortas son para el jueves a las 10:00", "tortas", 2, "10:00"))
    return r, r[0][0][2] != "10:00"


@caso("07b agenda de una clínica: a Ana se le pone la hora de Luis")
def _():
    r = renglones((("Paciente", "texto"), ("Hora", "texto")), "Ana Ruiz, control, mañana\nLuis Gil, extracción, viernes 9:30", ("Ana Ruiz, control, mañana", "Ana Ruiz", "mañana"), ("Luis Gil, extracción, viernes 9:30", "Luis Gil", "9:30"))
    return r, r[0][0][1] != "09:30"


@caso("07c «Hora preferida: Mañana» (por la mañana) se señala como error")
def _():
    f = R.fields([dato("Hora preferida", "texto", "¿A qué hora prefiere que le llamemos?")])[0]
    r = R.check(f, {"valor": "Mañana", "cita": "Hora preferida: Mañana"}, R.Doc("Solicitud de cita\nHora preferida: Mañana\nÚltima visita a las 17:30"))
    return (r[0]["v"], r[1]), not r[1]


# ---------------------------------------------------------------- 8. tools.review_files: undated
@caso("08 dice «entran en la cuenta» y el filtro los deja fuera: una hora o un número en «Para cuándo»")
def _():
    docs = {}
    for k, (quien, dia) in enumerate((("Ana", "2026-12-29"), ("Luis", "2026-12-29"), ("Eva", "2026-12-29"), ("Leo", "2026-12-30"), ("Sol", "06:30"), ("Mar", "29"))):
        docs["%d.txt" % k] = ("Soy %s. Quiero 10 coronas y 11 centros de mesa%s." % (quien, {"06:30": " a las 06:30", "29": ", 29"}.get(dia, " para el " + dia)), {"cliente": {"cita": "Soy " + quien, "valor": quien}, "para_cuando": {"cita": "", "valor": dia}, "pedido": dos(10)})
    dice, suma = revisa(docs, [CLIENTE, dato("Para cuándo", "fecha", "¿Para qué día?"), PEDIDO], "Hoy es lunes 28 de diciembre de 2026. Prepara el trabajo de mañana martes 29: cuántos hay que hacer de cada producto según Precios.xlsx")
    told = re.search(r"No dicen para qué día son: [^.]*\.txt, [^.]*\.txt\. Entran en la cuenta", dice)
    return (told and told.group(0), suma), not told or suma.get("Corona") == 50


# ---------------------------------------------------------------- 9. tablas.only_counted
@caso("09 COUNT(*) AS cantidad, bien hecho, y Jayth manda repetirlo con SUM")
def _():
    d = tempfile.mkdtemp(dir=WS)
    office.write_sheets(os.path.join(d, "Pedidos.xlsx"), [("Hoja1", [["Pedido", "Estado", "Producto", "Cantidad"], [1, "Pendiente", "Corona", 10], [2, "Pendiente", "Corona", 5], [3, "Entregado", "Ramo", 7]])])
    office.write_sheets(os.path.join(d, "Productos.xlsx"), [("Hoja1", [["Producto", "Categoría", "Unidades"], ["Tornillo", "Ferretería", 100], ["Tuerca", "Ferretería", 50], ["Pala", "Jardín", 5]])])
    ctx = T.Ctx(d, threading.Event(), d)
    r = [re.findall(r"cuenta renglones[^\n]*", T.query_tables({"files": [f], "queries": [{"sheet": "Cuenta", "sql": q}]}, ctx)) for f, q in (
        ("Pedidos.xlsx", "SELECT estado, COUNT(*) AS cantidad FROM pedidos GROUP BY estado"), ("Productos.xlsx", "SELECT categoria, COUNT(*) AS cantidad FROM productos GROUP BY categoria"))]
    return r, not any(r)


# ---------------------------------------------------------------- 10. tools._unnamed y la línea por aclarar
GENTE = ["Ana Ruiz", "Hotel Mirador", "Colegio Almendros", "Bar Central", "Farmacia Gil", "Taller Soto"]


def carta(*ns):
    return "\n\n".join("**%s**\nHola, su pedido está listo." % n for n in ns)


@caso("10a cartas solo para algunos: «falta Farmacia Gil»")
def _():
    r = [re.findall(r"pero faltan? [^.]*", cartas(GENTE, x, carta(*GENTE[:4]))) for x in (
        "Calcula cuántas unidades hay que hacer de cada producto y crea Avisos.docx con un mensaje solo para los clientes que deben más de 100.000", "Suma lo de cada cliente y crea Cartas.docx con una carta para los clientes de Madrid",
        "Crea Cartas.docx con una carta para cada cliente, excepto los que ya pagaron")]
    return r, not any(r)


@caso("10b en japonés y en chino el nombre va pegado al tratamiento, y «falta»")
def _():
    J, Z = ["田中商店", "山本工業", "佐藤花店", "鈴木医院", "高橋太郎"], ["王小明", "李红", "花店", "宏达公司", "新华书店"]
    r = [re.findall(r"pero faltan? [^.]*", cartas(g, x, carta(*g[:4]) + y)) for g, x, y in ((J, "各顧客に手紙を書いて", "\n\n**高橋太郎様**\nご注文の準備ができました。"), (Z, "给每个客户写一封信", "\n\n尊敬的新华书店：\n您的订单已准备好。"))]
    return r, not any(r)


@caso("10c la línea que se manda cambiar es la de otro cliente")
def _():
    dice = cartas(GENTE[:2], "Crea Cartas.docx", "**Ana Ruiz**\nHola Ana, su pedido de 25 empanadas está listo.\n\n**Hotel Mirador**\nHola, confirmamos 30 empanadas de carne para mañana.",
                  [("Ana Ruiz", "el documento dice «empanadas de carne»: ¿es Empanada de pollo?")])
    r = re.findall(r"Ojo: [^\n]*?», en esta línea: «[^»]*»|en esta línea: «[^»]*»", dice)
    return r, not any("30 empanadas" in x for x in r)


# ---------------------------------------------------------------- 11. office.parse
@caso("11 Word: una frase partida a mano en varias líneas sale cortada por la mitad")
def _():
    r = parrafos("El contratista se obliga a entregar la obra en el plazo de seis meses,\ncontados desde la firma,\ny a responder de los defectos que aparezcan durante el primer año desde la recepción.")
    r += parrafos("El paciente refiere dolor en la rodilla derecha\ndesde hace dos semanas, sin fiebre ni\nhinchazón.")
    return r, not any("⏎" in x for x in r)


# ---------------------------------------------------------------- 12. tablas._total_of
@caso("12 el nombre de la hoja: «Total por y apellidos», «Total por completo»")
def _():
    r = [TB._total_of(x) for x in ("Nombre y apellidos", "Nombre completo", "Nombre comercial", "Nom complet", "Nome e cognome")]
    return r, r == ["Total por " + x for x in ("nombre y apellidos", "nombre completo", "nombre comercial", "nom complet", "nome e cognome")]


# ================================================================ segunda vuelta: lo que rompían los primeros arreglos
HOY = "Hoy es lunes 28 de diciembre de 2026. Prepara el trabajo de mañana martes 29: cuántos hay que hacer de cada producto según Precios.xlsx"
NOMBRES = ["Ana", "Luis", "Eva", "Leo", "Sol", "Mar"]
EN_TEXTO = filas("Pedido", "¿Qué pide?", ("Producto", "texto"), ("Cantidad", "texto"))


def coronas(n):
    return [{"cita": "%s coronas" % n, "producto": "Coronas", "cantidad": n}, {"cita": "4 centros de mesa", "producto": "Centro de mesa", "cantidad": 4}]


def por_dia(nombre, pregunta, tipo, valores, pide=PEDIDO, cuantos=None):
    """La cuenta de coronas (10 por documento) con una columna que dice para cuándo es cada uno, y los avisos sobre el día."""
    clave, docs = R.fields([dato(nombre, tipo, pregunta)])[0]["key"], {}
    for k, v in enumerate(valores):
        n = (cuantos or {}).get(k, 10)
        docs["%d.txt" % k] = ("Soy %s. Quiero %s coronas y 4 centros de mesa%s." % (NOMBRES[k], n, "" if v in ("sí", "no", "no consta") else " para el " + v),
                              {"cliente": {"cita": "Soy " + NOMBRES[k], "valor": NOMBRES[k]}, clave: {"cita": "", "valor": v}, "pedido": coronas(n) if isinstance(n, int) else [{"cita": "Quiero %s coronas" % n, "producto": "Coronas", "cantidad": n[:4]}]})
    dice, suma = revisa(docs, [CLIENTE, dato(nombre, tipo, pregunta), pide], HOY)
    return suma.get("Corona"), [l[:130] for l in dice.split("\n") if re.search(r"Casi todos|No dicen|No lo dicen", l)]


# ---------------------------------------------------------------- 1. is_flag: el nombre y la pregunta comparten otra palabra
@caso("01a «Reserva para mañana: ¿la reserva es para mañana, martes 29?»: el que dice «no» vuelve a la cuenta, y sin aviso")
def _():
    r = por_dia("Reserva para mañana", "¿La reserva es para mañana, martes 29?", "si_no", ["sí"] * 4 + ["no"])
    return r, r[0] == 40


@caso("01b lo mismo con cita, trabajo, servicio, visita y booking")
def _():
    def marca(n, a):
        fs = R.fields([PEDIDO, dato(n, "si_no", a)])
        r = R.flagged(fs, [("%d" % i, {"data": {fs[1]["key"]: {"v": "no" if i < 2 else "sí"}}}) for i in range(7)])
        return r and r[2]
    r = [marca(n, a) for n, a in (("Cita mañana", "¿La cita es para mañana?"), ("Trabajo de mañana", "¿El trabajo es para mañana?"), ("Servicio del martes", "¿El servicio es para el martes 29?"), ("Visita el 29", "¿La visita es para el 29?"), ("Booking tomorrow", "Is the booking for tomorrow?"))]
    return r, r == [["0", "1"]] * 5


@caso("01c al revés: «Regalo: ¿es para regalar…?» y «Domicilio: ¿es para llevar a casa…?» siguen siendo «del día» (ya pasaba antes)")
def _():
    r = []
    for n, a in (("Regalo", "¿Es para regalar el pedido de mañana?"), ("Domicilio", "¿Es para llevar a casa el pedido de mañana?")):
        fs = R.fields([PEDIDO, dato(n, "si_no", a)])
        r.append(R.flagged(fs, [("%d" % i, {"data": {fs[1]["key"]: {"v": "no" if i < 2 else "sí"}}}) for i in range(7)]))
    return [x and x[1:] for x in r], r == [None, None]


# ---------------------------------------------------------------- 2. la cantidad en texto y quien no dice su día
@caso("02 quien pide «2 kg» y no dice el día desaparece de las cuentas sin que nadie lo diga")
def _():
    r = por_dia("Para cuándo", "¿Para qué día?", "fecha", ["2026-12-29"] * 3 + ["2026-12-30", "no consta"], EN_TEXTO, {4: "2 kg de"})
    return r, any("No dicen" in x and "4.txt" in x for x in r[1]) or r[0] is None      # (antes no había cuentas hechas, así que no faltaba nadie)


# ---------------------------------------------------------------- 3. for_when / _NOT_THE_DAY
@caso("03a «Fecha de instalación»: el del 30 entra en la cuenta del 29")
def _():
    r = por_dia("Fecha de instalación", "¿Qué día es la instalación?", "fecha", ["2026-12-29"] * 4 + ["2026-12-30"])
    return r, r[0] == 40


@caso("03b otras fechas que ya no se ven: mudanza, excursión, examen, producción, salida, reunión, solicitada, Termin")
def _():
    r = {}
    for n, a in (("Fecha de la mudanza", "¿Qué día es?"), ("Fecha de la excursión", "¿Qué día es la excursión?"), ("Fecha del examen", ""), ("Fecha de producción", ""), ("Fecha de salida", "¿Qué día sale el tour?"), ("Fecha solicitada", ""), ("Requested date", ""), ("Termin", "Wann ist der Termin?")):
        fs = R.fields([PEDIDO, dato(n, "fecha", a)])
        r[n] = bool(R.other_days(fs, [("%d" % i, {"data": {fs[1]["key"]: {"v": "2026-12-30" if i == 0 else "2026-12-29"}}}) for i in range(5)]))
    return r, all(r.values())


@caso("03c «firm» está en «confirmada», «emit» en «remitente»: ni filtro ni aviso")
def _():
    a = por_dia("Fecha confirmada", "¿Qué día ha confirmado?", "fecha", ["2026-12-29"] * 4 + ["2026-12-30"])
    b = por_dia("Fecha", "¿Qué día indica el remitente?", "fecha", ["2026-12-29"] * 4 + ["2026-12-30"])
    return (a, b), a[0] == b[0] == 40


@caso("03d …y de la nota «Martes 29» ya no se saca la fecha de la instalación ni la de la reunión")
def _():
    r = [sale(dato(n, "fecha", a), t, "no consta")[1] for n, a, t in (("Fecha de instalación", "¿Qué día es la instalación?", "Martes 29\nInstalar lavadora\nAna"), ("Fecha de la reunión", "", "Martes 29, 10:00\nReunión de vecinos"))]
    return r, r == ["2026-12-29"] * 2


# ---------------------------------------------------------------- 4. with_rows: is_amount para decidir si hay renglones
@caso("04 «Pedido» (texto) y «Cantidad comprada», o «¿cuántas pide esta vez?»: ya no salen renglones")
def _():
    r = [[x[1] for x in forma([CLIENTE, dato("Pedido", "texto", "¿Qué productos pide?"), dato(n, "numero", a)])] for n, a in (("Cantidad comprada", "¿Cuántas?"), ("Unidades vendidas", "¿Cuántas?"), ("Cantidad", "¿Cuántas unidades pide esta vez?"))]
    return r, all("filas" in x for x in r)


# ---------------------------------------------------------------- 5. plain_count: unidades sueltas que no conoce
@caso("05a «100 pz» no entra en el total: 8 coronas en vez de 108")
def _():
    docs = {"0.txt": ("Somos el Hotel Mirador. Quiero 100 pz de coronas y 4 centros de mesa.", {"cliente": {"cita": "Somos el Hotel Mirador", "valor": "Hotel Mirador"}, "pedido": [{"cita": "100 pz de coronas", "producto": "Coronas", "cantidad": "100 pz"}, coronas(1)[1]]}),
            "1.txt": ("Soy Ana. Quiero 7 coronas y 4 centros de mesa.", {"cliente": {"cita": "Soy Ana", "valor": "Ana"}, "pedido": coronas(7)}), "2.txt": ("Soy Luis. Quiero 1 coronas y 4 centros de mesa.", {"cliente": {"cita": "Soy Luis", "valor": "Luis"}, "pedido": coronas(1)})}
    suma = revisa(docs, [CLIENTE, EN_TEXTO], "Cuántos hay que hacer de cada producto según Precios.xlsx")[1]
    return suma, suma.get("Corona") in (None, 108)


@caso("05b unidades sueltas: und, unds., un, pz, pzs, ea, 枚, 本, 台")
def _():
    r = {v: R.plain_count(v, ["Corona"]) for v in ("120 und", "120 unds.", "50 un", "30 pz", "30 pzs", "12 ea", "10枚", "3本", "2台")}
    return r, all(r.values())


@caso("05c al comparar proveedores se pierde «loose», y la cantidad vuelve a ser solo un número («2 kg» → 2)")
def _():
    f = R.fields(R.with_all([dato("Proveedor", "texto"), filas("Oferta", "Cada producto", ("Producto", "texto"), ("Cantidad", "texto"), ("Precio por unidad", "numero"))], "Compara los proveedores, que venden en cajas y paquetes distintos: ¿quién es más barato?"))[1]
    r = R.schema([f])["properties"]["oferta"]["items"]["properties"]["cantidad"]
    return r, "string" in str(r["type"])


# ---------------------------------------------------------------- 6. with_amount: _LAW y _BESIDE
def con_cantidad(pide, said=""):
    a = [x[2] for x in forma(pide, said) if x[1] == "filas"][0]
    return a, any("Cantidad" in x for x in a)


@caso("06a «¿Qué productos pide el cliente? (nombre o código)»: «código» es de la ley y la cantidad no se añade")
def _():
    return con_cantidad([CLIENTE, filas("Pedido", "¿Qué productos pide el cliente? (nombre o código)", ("Producto", "texto"))], "Dime cuántas unidades hay que hacer de cada producto")


@caso("06b «tal como los llama normalmente» («norma») y «product code»")
def _():
    r = [con_cantidad(p) for p in ([CLIENTE, filas("Pedido", "¿Qué productos pide, tal como los llama normalmente?", ("Producto", "texto"))], [CLIENTE, filas("Order", "Which products are ordered? Use the product code if there is one", ("Product", "texto"))])]
    return r, all(x[1] for x in r)


@caso("06c con «Descripción» o «Dedicatoria» al lado, aunque el usuario pida «cuántas unidades de cada producto»")
def _():
    r = [con_cantidad([CLIENTE, filas("Pedido", "¿Qué productos pide?", ("Producto", "texto"), (c, "texto"))], "Dime cuántas unidades hay que hacer de cada producto") for c in ("Descripción", "Dedicatoria")]
    return r, all(x[1] for x in r)


@caso("06d se sigue añadiendo donde no toca: «en qué unidades se venden», «qué cantidad cobra»")
def _():
    r = [con_cantidad(p) for p in ([filas("Catálogo", "¿Qué productos ofrece y en qué unidades se venden?", ("Producto", "texto"), ("Precio", "numero"))], [filas("Servicios", "¿Qué servicios presta y qué cantidad cobra por cada uno?", ("Servicio", "texto"), ("Precio", "numero"))])]
    return r, not any(x[1] for x in r)


# ---------------------------------------------------------------- 7. with_day
@caso("07 «¿cuándo se registró el pedido?» o «¿cuándo escribió el mensaje?»: ya no se pregunta para cuándo es")
def _():
    said = "Prepara el trabajo de mañana"
    r = [[x[0] for x in forma(p, said)] for p in ([PEDIDO, dato("Fecha del pedido", "fecha", "¿Cuándo se registró el pedido?")], [filas("Productos", "¿Qué quiere el cliente?", ("Producto", "texto"), ("Cantidad", "numero")), dato("Fecha", "fecha", "¿Cuándo escribió el mensaje?")])]
    return r, all("Para cuándo" in x for x in r)


# ---------------------------------------------------------------- 8. _to_each
GENTE = ["Ana Ruiz", "Hotel Mirador", "Colegio Almendros", "Bar Central", "Farmacia Gil"]


def avisa(encargo):
    return "pero falta" in cartas(GENTE, encargo, "\n\n".join("**%s**\nHola, su pedido está listo." % n for n in GENTE[:4]))


@caso("08a falta un cliente y ya no se dice: «en un solo documento», «solo lo de mañana», «a cada uno.»")
def _():
    r = {t: avisa(t) for t in ("Crea Cartas.docx con un mensaje para cada cliente, todo en un solo documento", "Prepara solo lo de mañana: cuánto hacer, y Cartas.docx con un mensaje para cada cliente", "Crea Cartas.docx con un mensaje para confirmar a cada uno.")}
    return r, all(r.values())


@caso("08b tampoco en inglés, francés ni italiano: «all our customers», «tous les clients», «tutti i clienti»")
def _():
    r = {t: avisa(t) for t in ("Write Cartas.docx with a letter to all our customers", "Écris Cartas.docx avec une lettre à tous les clients", "Scrivi Cartas.docx con una lettera a tutti i clienti")}
    return r, all(r.values())


@caso("08c y se sigue acusando: «lo que paga cada cliente, y una carta a los morosos»; en chino y japonés, «cada producto»")
def _():
    r = {t: avisa(t) for t in ("Cuánto debe cada cliente, y Cartas.docx con una carta a los morosos", "Suma lo de cada cliente y crea Cartas.docx con una carta para los que no han pagado", "What each customer owes, and a reminder letter for those who are late",
                               "计算每种产品的数量，并给欠款的客户写信", "各商品の数量を計算して、未払いのお客様に手紙を書いて")}
    return r, not any(r.values())


# ---------------------------------------------------------------- 9. fields: la pregunta con alternativa
@caso("09 «¿Es para el martes 29 o para otra fecha? Pon la fecha» pasa a ser un sí o un no")
def _():
    r = [R.fields([dato(n, "texto", a)])[0]["type"] for n, a in (("Fecha de entrega", "¿Es para el martes 29 o para otra fecha? Pon la fecha"), ("Fecha", "¿Es para mañana u otro día? Escribe la fecha"), ("Fecha límite", "¿Es el día 30? Escribe la fecha exacta"))]
    r.append(sale(dato("Fecha de entrega", "texto", "¿Es para el martes 29 o para otra fecha? Pon la fecha"), "Para el miércoles 30 de diciembre, 40 panes", "2026-12-30", "Para el miércoles 30 de diciembre"))
    return r, r[:3] == ["fecha"] * 3


# ---------------------------------------------------------------- 10. office.parse
@caso("10a Word en alemán: el sustantivo va en mayúscula y la frase sale cortada")
def _():
    r = parrafos("Der Mieter verpflichtet sich, die\nWohnung in gutem Zustand zu\nhalten und die Miete am Ersten des\nMonats zu zahlen.")
    return r, "⏎" not in r[0]


@caso("10b cortada tras una cifra, un paréntesis, o ante un nombre propio")
def _():
    r = parrafos("El pago se hará antes del 29\nde diciembre, por un importe de 300\neuros.") + parrafos("Se entregará la vivienda (con llaves)\ny el contrato firmado.") + parrafos("La reunión será con el señor Gil en la sede de\nMadrid.")
    return r, not any("⏎" in x for x in r)


@caso("10c «Estimada Ana,» y debajo la carta: se pegan («estimad» con \\b no reconoce «Estimada»)")
def _():
    r = [parrafos(x)[0] for x in ("Estimada Ana,\nle confirmamos su pedido de 40 panes.", "Querida Marta,\nte confirmamos el pedido.", "Sehr geehrter Herr Braun,\nwir bestätigen Ihre Bestellung.")]
    return r, all("⏎" in x for x in r)


# ================================================================ tercera vuelta
def quejas(encargo, otra, pregunta="¿De qué productos se queja y por qué?"):
    docs = {}
    for k, (p, m) in enumerate((("Corona", "llegó mustia"), ("Corona", "llegó tarde"), ("Centro de mesa", "roto"))):
        docs["%d.txt" % k] = ("Soy %s. La %s %s." % (NOMBRES[k], p.lower(), m), {"cliente": {"cita": "Soy " + NOMBRES[k], "valor": NOMBRES[k]}, "quejas": [{"cita": "La %s %s" % (p.lower(), m), "producto": p, R.fields([dato(otra, "texto")])[0]["key"]: m, "cantidad": None}]})
    dice, suma = revisa(docs, [CLIENTE, filas("Quejas", pregunta, ("Producto", "texto"), (otra, "texto"))], encargo)
    return dice, suma


@caso("01 «cuántas quejas hay de cada producto»: se pide la cantidad, todas quedan por comprobar y la cuenta sale vacía")
def _():
    dice, suma = quejas("Dime cuántas quejas hay de cada producto y el motivo, con los nombres de Precios.xlsx", "Motivo")
    return (suma, re.findall(r"no dice: Cantidad", dice), re.findall(r"(?:SUM|COUNT)\([^)]*\) AS \w+", dice)), "no dice: Cantidad" not in dice


@caso("02 quejas con «Descripción»")
def _():
    dice, suma = quejas("Resume las quejas de los clientes, con los nombres de Precios.xlsx", "Descripción", "¿De qué productos del pedido se queja y qué ha pasado?")
    return (suma, re.findall(r"no dice: Cantidad", dice)), "no dice: Cantidad" not in dice


def contratos(f1, a1, f2, a2, v1, v2):
    docs = {}
    k1, k2 = R.fields([dato(f1, "fecha", a1)])[0]["key"], R.fields([dato(f2, "fecha", a2)])[0]["key"]
    for k, (x, y) in enumerate(zip(v1, v2)):
        docs["%d.txt" % k] = ("Soy %s. %s: %s. %s: %s. Son 10 coronas y 4 centros de mesa." % (NOMBRES[k], f1, x, f2, y), {"cliente": {"cita": "Soy " + NOMBRES[k], "valor": NOMBRES[k]}, k1: {"cita": "%s: %s" % (f1, x), "valor": x}, k2: {"cita": "%s: %s" % (f2, y), "valor": y}, "pedido": coronas(10), "para_cuando": {"cita": "", "valor": "no consta"}})
    dice, suma = revisa(docs, [CLIENTE, dato(f1, "fecha", a1), dato(f2, "fecha", a2), PEDIDO], "Mañana tengo reunión con el contador. Dime cuánto hay de cada producto según Precios.xlsx")
    return suma.get("Corona"), [l[:130] for l in dice.split("\n") if "Casi todos" in l]


@caso("03a contratos con su fecha de inicio y de fin: se filtra por la de inicio")
def _():
    r = contratos("Fecha de inicio", "¿Cuándo empieza el contrato?", "Fecha de fin", "¿Cuándo termina?", ["2026-01-01"] * 4 + ["2026-03-01"], ["2026-12-31"] * 3 + ["2027-06-30"] * 2)
    return r, r[0] == 50


@caso("03b facturas con «Fecha» y «Vencimiento»: se filtra por la fecha de la factura")
def _():
    r = contratos("Fecha", "¿Qué fecha lleva el documento?", "Vencimiento", "¿Cuándo vence?", ["2026-11-30"] * 4 + ["2026-12-15"], ["2026-12-31", "2026-12-30", "2027-01-15", "2027-01-31", "2027-02-01"])
    return r, r[0] == 50


@caso("04a «Recoge en tienda: ¿es para recoger en tienda el pedido de mañana?»: el que va a domicilio sale de la cuenta")
def _():
    r = por_dia("Recoge en tienda", "¿Es para recoger en tienda el pedido de mañana?", "si_no", ["sí"] * 4 + ["no"])
    return r, r[0] == 50


@caso("04b «A domicilio: ¿es para entregar a domicilio el pedido de mañana?»")
def _():
    r = por_dia("A domicilio", "¿Es para entregar a domicilio el pedido de mañana?", "si_no", ["sí"] * 4 + ["no"])
    return r, r[0] == 50


@caso("04c «Grupo grande: ¿la reserva de mañana es para 10 personas o más?»")
def _():
    r = por_dia("Grupo grande", "¿La reserva de mañana es para 10 personas o más?", "si_no", ["sí"] * 4 + ["no"])
    return r, r[0] == 50


@caso("05a «2 kg» con «7»: dice que no entra en las sumas, y sí entra")
def _():
    r = []
    for ks in (("2 kg", "3 kg", "7"), ("2 kg", "3 kg", "4 kg")):
        docs = {"%d.txt" % k: ("Soy %s. Quiero %s coronas y 4 centros de mesa." % (NOMBRES[k], v), {"cliente": {"cita": "Soy " + NOMBRES[k], "valor": NOMBRES[k]}, "pedido": [{"cita": "%s coronas" % v, "producto": "Coronas", "cantidad": v}, coronas(1)[1]]}) for k, v in enumerate(ks)}
        dice, suma = revisa(docs, [CLIENTE, EN_TEXTO], "Cuántos hay que hacer de cada producto según Precios.xlsx")
        r.append((suma.get("Corona"), "no entran en las sumas" in dice))
    return r, not any(n not in (None, 7) and no for n, no in r)


@caso("05b «Cantidad» y «Unidades» como texto: «12» y «sacos» entra en la suma, y dice que no")
def _():
    docs = {"%d.txt" % k: ("Soy %s. Quiero %d cajas de coronas y 4 cajas de centros de mesa." % (NOMBRES[k], v), {"cliente": {"cita": "Soy " + NOMBRES[k], "valor": NOMBRES[k]}, "pedido": [{"cita": "%d cajas de coronas" % v, "producto": "Coronas", "cantidad": str(v), "unidades": "cajas"}, {"cita": "4 cajas de centros de mesa", "producto": "Centro de mesa", "cantidad": "4", "unidades": "cajas"}]}) for k, v in enumerate((2, 3, 7))}
    dice, suma = revisa(docs, [CLIENTE, filas("Pedido", "¿Qué pide?", ("Producto", "texto"), ("Cantidad", "texto"), ("Unidades", "texto"))], "Cuántos hay que hacer de cada producto según Precios.xlsx")
    return (suma, re.findall(r"Ojo: estas cantidades[^\n]{0,160}", dice)), not (suma and "no entran en las sumas" in dice)


@caso("06a falta un cliente y no se dice: «Cartas.docx para cada cliente», «una confirmación», «para confirmar a cada cliente», WhatsApp")
def _():
    r = {t: avisa(t) for t in ("Crea Cartas.docx para cada cliente, confirmando su pedido", "Crea Cartas.docx con una confirmación para cada cliente", "Crea Cartas.docx para confirmar a cada cliente su pedido", "Crea Cartas.docx con un WhatsApp para cada cliente", "Crea Cartas.docx con una página para cada cliente")}
    return r, all(r.values())


@caso("06b acusa en falso: los correos son los pedidos, no las cartas")
def _():
    r = {t: avisa(t) for t in ("Revisa los correos y calcula el total para cada cliente. Luego crea Informe.docx con los pedidos más grandes", "Te mando los pedidos de la semana, suma el importe para cada cliente y crea Informe.docx con los cuatro mayores")}
    return r, not any(r.values())


@caso("07 «¿Es para mañana, martes 29? Si indica otra fecha, no»: ya no se deduce el «no» de la nota del 30")
def _():
    r = [sale(dato("Para mañana", "si_no", a), "Miércoles 30\n70 panes\nLa Loma", "no consta")[1] for a in ("¿Es para mañana, martes 29 de diciembre? Si el documento indica otra fecha, responde no", "¿Es para mañana, martes 29 de diciembre? Si es para hoy o para otro día, responde no")]
    return r, r == ["no", "no"]


@caso("07b el mismo, en el flujo entero: un pedido escrito para el miércoles 30 entra en la cuenta del martes 29, sin aviso")
def _():
    r = []
    for p in ("¿Es para mañana, martes 29 de diciembre?", "¿Es para mañana, martes 29 de diciembre? Si el documento indica otra fecha, responde no", "¿Es para mañana, martes 29 de diciembre? Si es para hoy o para otro día, responde no"):
        k, docs = R.fields([dato("Para mañana", "si_no", p)])[0]["key"], {}
        for i in range(5):
            docs["%d.txt" % i] = (("Martes 29" if i < 4 else "Miércoles 30") + "\n10 coronas\n4 centros de mesa\n%s" % NOMBRES[i], {"cliente": {"cita": NOMBRES[i], "valor": NOMBRES[i]}, k: {"cita": "", "valor": "sí" if i < 4 else "no consta"}, "pedido": coronas(10)})
        dice, suma = revisa(docs, [CLIENTE, dato("Para mañana", "si_no", p), PEDIDO], HOY)
        r.append((suma.get("Corona"), "4.txt" in "".join(l for l in dice.split("\n") if re.search(r"Casi todos|No dicen|No lo dicen", l))))
    return r, r == [(40, True)] * 3


@caso("08 catálogo: «Cantidad mínima de pedido» desaparece")
def _():
    r = [x[0] for x in forma([dato("Proveedor", "texto"), filas("Productos", "¿Qué productos ofrece?", ("Producto", "texto")), dato("Cantidad mínima de pedido", "numero", "¿Cuál es el pedido mínimo?")])]
    return r, "Cantidad mínima de pedido" in r


@caso("09 y lo que sí es un olvido o sí es una cantidad sigue igual")
def _():
    r = {t: avisa(t) for t in ("Crea Cartas.docx con un mensaje con el total a pagar para cada cliente", "Calcula el total y escribe Cartas.docx con una respuesta para cada cliente con la suma de su pedido", "Suma cada pedido. Luego escribe a cada cliente en Cartas.docx")}
    hay = con_cantidad([CLIENTE, filas("Pedido", "¿Qué productos pide?", ("Producto", "texto"), ("Observaciones", "texto"))], "Dime cuántas unidades hay que hacer de cada producto")
    fecha = [R.fields([dato(n, "texto", a)])[0]["type"] for n, a in (("Fecha de entrega", "¿Es para el martes 29 o para otra fecha? Si no lo dice, no pongas nada"), ("Fecha válida", "¿Es para el martes 29? Responde sí o no"))]
    return (r, hay, fecha), all(r.values()) and hay[1] and fecha == ["fecha", "si_no"]


@caso("10 «¿se recoge mañana?», «¿es para el 29 de diciembre?» y «¿es para el 29?» sí son del día")
def _():
    r = [por_dia(n, a, "si_no", ["sí"] * 4 + ["no"])[0] for n, a in (("Se recoge mañana", "¿Se recoge mañana, martes 29?"), ("Del martes", "¿Es para el 29 de diciembre?"), ("Del martes", "¿Es para entregar mañana martes 29?"))]
    return r, r == [40] * 3


# ================================================================ cuarta vuelta
@caso("01 la pregunta es por el día, y el pedido de otro día entra en la cuenta sin aviso")
def _():
    r = {p: por_dia(n, p, "si_no", ["sí"] * 4 + ["no"])[0] for n, p in (("Para mañana", "¿La entrega es el martes 29 de diciembre?"), ("Para mañana", "¿La fecha de entrega es el 29 de diciembre?"), ("Para el 29", "¿Es para el 29 por la mañana?"), ("Para el 29", "¿El pedido es para el 29 a primera hora?"), ("For the 29", "Is the order for the 29 or another day?"))}
    return r, set(r.values()) == {40}


@caso("02 «Fecha del evento» con un vencimiento al lado: el evento de otro día entra en la cuenta sin aviso")
def _():
    r, (f1, a1) = {}, ("Fecha del evento", "¿Qué día es el evento?")
    for f2, a2 in (("Vencimiento del presupuesto", "¿Hasta cuándo vale el presupuesto?"), ("Fecha límite de pago", "¿Cuándo vence el pago?")):
        docs, (k1, k2) = {}, [R.fields([dato(f, "fecha", a)])[0]["key"] for f, a in ((f1, a1), (f2, a2))]
        for k in range(5):
            x, y = "2026-12-29" if k < 4 else "2027-01-09", "2027-01-%02d" % (10 + k)
            docs["%d.txt" % k] = ("Soy %s. Evento: %s. Vence: %s. Son 10 coronas y 4 centros de mesa." % (NOMBRES[k], x, y), {"cliente": {"cita": "Soy " + NOMBRES[k], "valor": NOMBRES[k]}, k1: {"cita": "Evento: " + x, "valor": x}, k2: {"cita": "Vence: " + y, "valor": y}, "pedido": coronas(10)})
        dice, suma = revisa(docs, [CLIENTE, dato(f1, "fecha", a1), dato(f2, "fecha", a2), PEDIDO], HOY)
        r[f2] = (suma.get("Corona"), "Para otro día: 4.txt" in dice)
    return r, set(r.values()) == {(40, True)}


@caso("03 «media docena» y «una docena» quedan fuera de la suma y ya no se dice")
def _():
    r = {}
    for x in ("media docena de", "una docena de", "2 docenas de"):
        docs = {"%d.txt" % k: ("Soy %s. Quiero %s coronas y 4 centros de mesa." % (NOMBRES[k], n), {"cliente": {"cita": "Soy " + NOMBRES[k], "valor": NOMBRES[k]}, "pedido": [{"cita": "%s coronas" % n, "producto": "Coronas", "cantidad": n}, coronas(1)[1]]}) for k, n in enumerate(("10", "10", "10", x))}
        dice, suma = revisa(docs, [CLIENTE, EN_TEXTO], "Cuántos hay que hacer de cada producto según Precios.xlsx")
        r[x] = (suma.get("Corona"), "no entran en las sumas" in dice)
    return r, set(r.values()) == {(30, True)}


@caso("04 falta un cliente en las cartas y no se dice: «con el resumen de su pedido», «how much they owe», «some details»")
def _():
    r = {t: avisa(t) for t in ("Crea Cartas.docx con un correo con el resumen de su pedido para cada cliente", "Crea Cartas.docx con un mensaje que resuma el pedido para cada cliente", "Create Letters.docx with an email saying how much they owe to each customer", "Create Letters.docx: write a message with some details of the order to each customer")}
    return r, all(r.values())


@caso("05 alquiler con «Fecha de devolución», «Averigua qué productos pide», «por defecto»: se pierden las cantidades")
def _():
    r = [forma([CLIENTE, filas("Pedido", p, *c)], "Dime cuántas unidades de cada producto hay que preparar")[1][2] for p, *c in (("Averigua qué productos pide el cliente", ("Producto", "texto")), ("¿Qué productos pide?", ("Producto", "texto"), ("Fecha de devolución", "fecha")), ("¿Qué productos pide en alquiler y cuándo los devuelve?", ("Producto", "texto"), ("Fecha de devolución", "fecha")), ("¿Qué productos pide? Color blanco por defecto", ("Producto", "texto"), ("Color", "texto")))]
    return r, all("Cantidad:numero" in x for x in r)


@caso("06 para qué es y para cuándo es, dichos de muchas maneras")
def _():
    def marca(a, n="Dato"):
        return R.is_flag(R.fields([dato(n, "si_no", a)])[0])
    si = ["¿Es para mañana?", "¿Es para el martes 29?", "¿Es para el 29?", "¿Es para el día 29?", "¿Es para el 29 temprano?", "¿Es para 29 de diciembre?", "¿Es para el 29/12?", "¿El pedido es para entregar mañana?", "¿Es para la producción de mañana?",
          "¿Es del martes 29?", "¿La entrega es mañana?", "¿Se entrega mañana martes 29?", "¿Es para otro día distinto de mañana?", "Is it for tomorrow?", "Is the order for Tuesday 29?", "Is the order for the 29th, tomorrow?", "C'est pour demain ? Est-ce que la commande est pour demain", "Ist die Bestellung für morgen?", "È per domani? L'ordine è per domani", "O pedido é para amanhã?"]
    no = ["¿Es para regalo el pedido de mañana?", "¿Es para regalar el pedido de mañana?", "¿Es para llevar a casa el pedido de mañana?", "¿Es para recoger en tienda el pedido de mañana?", "¿Es para entregar a domicilio el pedido de mañana?", "¿La reserva de mañana es para 10 personas o más?",
          "¿El pedido de mañana es para una empresa?", "¿El pedido de mañana es para celíacos?", "Is tomorrow's order for a company?", "Is the order of tomorrow for pickup in store?", "¿Lleva tarta el pedido de mañana?"]
    return ([a for a in si if not marca(a)], [a for a in no if marca(a)]), not [a for a in si if not marca(a)] and not [a for a in no if marca(a)]


@caso("07 cartas: el resumen y el total van en el mensaje; calcular es otra orden")
def _():
    si = ["Crea Cartas.docx con un mensaje con la suma de lo que debe para cada cliente", "Write an email with the total amount to each customer in Cartas.docx", "Calcula los totales y manda un mensaje a cada cliente en Cartas.docx", "Revisa los correos y luego escribe Cartas.docx con una respuesta para cada cliente"]
    no = ["Lee los mensajes, suma lo de cada uno y calcula el importe para cada cliente. Crea Informe.docx con los tres mayores", "Read the emails and calculate the total for each customer. Then create Report.docx with the top three"]
    r = ([t for t in si if not avisa(t)], [t for t in no if avisa(t)])
    return r, r == ([], [])


@caso("08 quejas sin cantidad; y si se piden unidades, con ella")
def _():
    q = [CLIENTE, filas("Quejas", "¿De qué productos se queja?", ("Producto", "texto"), ("Detalle", "texto"))]
    r = [any("Cantidad" in x for x in forma(q, s)[1][2]) for s in ("Resume las quejas de cada producto", "Dime cuántas quejas hay de cada producto")]
    return r, r == [False, False]


# ================================================================ quinta vuelta
@caso("01a «Para mañana: ¿lo necesita mañana martes 29 para su evento?»: el pedido de otro día entra en la cuenta sin aviso")
def _():
    r = {p: por_dia("Para mañana", p, "si_no", ["sí"] * 4 + ["no"])[0] for p in ("¿Lo necesita mañana martes 29 para su evento?", "¿Lo quiere para primera hora de mañana?", "¿Pide que se lo lleven mañana, martes 29, para su negocio?", "¿El cliente lo pide para consumir mañana?")}
    return r, set(r.values()) == {40}


@caso("01b «¿Es de regalo…?», «¿… es de un cliente nuevo?», «¿… es para 10 o más personas?»: el que dice que no sale de la cuenta")
def _():
    r = {p: por_dia(n, p, "si_no", ["sí"] * 4 + ["no"])[0] for n, p in (("De regalo", "¿Es de regalo el pedido de mañana?"), ("Cliente nuevo", "¿El pedido de mañana es de un cliente nuevo?"), ("Grupo grande", "¿La reserva de mañana es para 10 o más personas?"), ("Grupo", "¿La reserva de mañana es para 10 pax?"))}
    return r, set(r.values()) == {50}


@caso("02 «la cantidad de quejas por producto», «qué hay que hacer con cada una», devoluciones: se pide la cantidad y la cuenta sale vacía")
def _():
    r = {}
    for nombre, pregunta, encargo in (("Quejas", "¿De qué productos se queja y por qué?", "Dime la cantidad de quejas por producto y el motivo, con los nombres de Precios.xlsx"),
                                      ("Quejas", "¿De qué productos se queja y por qué?", "Dime cuántas quejas hay de cada producto y qué hay que hacer con cada una, con los nombres de Precios.xlsx"),
                                      ("Devoluciones", "¿Qué productos devuelve y por qué?", "Dime cuántas devoluciones hay de cada producto y el motivo, con los nombres de Precios.xlsx")):
        docs = {"%d.txt" % k: ("Soy %s. La %s %s." % (NOMBRES[k], p.lower(), m), {"cliente": {"cita": "Soy " + NOMBRES[k], "valor": NOMBRES[k]}, nombre.lower(): [{"cita": "La %s %s" % (p.lower(), m), "producto": p, "motivo": m, "cantidad": None}]}) for k, (p, m) in enumerate((("Corona", "llegó mustia"), ("Corona", "llegó tarde"), ("Centro de mesa", "roto")))}
        dice, suma = revisa(docs, [CLIENTE, filas(nombre, pregunta, ("Producto", "texto"), ("Motivo", "texto"))], encargo)
        r[encargo[:60]] = (suma, dice.count("no dice: Cantidad"))
    return r, not any(n for _, n in r.values())


@caso("03 falta un cliente en las cartas y no se dice: «saludo, resumen del pedido y total», «los productos y suma total»")
def _():
    r = {t: avisa(t) for t in ("Crea Cartas.docx con una carta con saludo, resumen del pedido y total para cada cliente", "Escribe un mensaje con los productos y suma total para cada cliente")}
    return r, all(r.values())


@caso("04 «¿Es para el día de la madre?» no pregunta por el día del encargo; «¿el pedido de Ana es para mañana?», sí")
def _():
    def marca(n, a):
        return R.is_flag(R.fields([dato(n, "si_no", a)])[0])
    r = ([marca(n, a) for n, a in (("Día de la madre", "¿Es para el día de la madre?"), ("Con dedicatoria", "¿Lleva dedicatoria para mañana?"), ("Urgente", "¿Es de los que corren prisa mañana?"))],
         [marca(n, a) for n, a in (("Para mañana", "¿El pedido es de Ana para mañana?"), ("Entrega mañana", "¿Hay que entregarlo mañana, martes 29?"), ("Mañana", "¿Lo recoge mañana para la comida?"))])
    return r, r == ([False] * 3, [True] * 3)


class NoTocar(unittest.TestCase):
    """Cada caso devuelve (lo que sale, ¿está bien?)."""
    @classmethod
    def setUpClass(cls):
        global WS
        cls.lang, i18n.LANG, WS = i18n.LANG, "es", tempfile.mkdtemp(prefix="jayth_notocar_")

    @classmethod
    def tearDownClass(cls):
        i18n.LANG = cls.lang
        shutil.rmtree(WS, ignore_errors=True)

    def test_cuantos_y_con_que_medida(self):
        """Lo pedido como texto es un número si solo es cuántos hay; «500 g» se queda como está."""
        r = renglones((("Producto", "texto"), ("Cantidades", "texto")), "120 panes franceses\n12 croissants\n2 kg de sal\n40", ("120 panes franceses", "Pan francés", "120 panes"), ("12 croissants", "Croissant", "12"),
                      ("2 kg de sal", "Sal", "2 kg"), ("40", "Galleta", "40 uds."))
        self.assertEqual([120, 12, "2 kg", 40], [x[1] for x in r[0]])

    def test_que_dia_es_hoy(self):
        for extra, hoy in (("Son los pedidos para mañana, martes 29 de diciembre de 2026", D(2026, 12, 28)), ("Orders for tomorrow, Tuesday December 29, 2026", D(2026, 12, 28)), ("Pedidos del 29/12/2026", D(2026, 12, 29)),
                           ("Entregas de pasado mañana, 30 de diciembre de 2026", D(2026, 12, 28)), ("Mañana reviso los pedidos que llegaron el 20 de diciembre de 2026", D(2026, 12, 20))):
            self.assertEqual(hoy, R.said_today("Prepara el trabajo", extra), extra)
        self.assertTrue(R.sure_today("Hoy es lunes 28 de diciembre de 2026"))
        self.assertFalse(R.sure_today("Los pedidos del 29 de diciembre de 2026"))

    def test_a_quien_van_las_cartas(self):
        for si in ("Crea Respuestas.docx con un mensaje corto para cada cliente: qué pidió, a qué hora se entrega y cuánto es", "Escribe a todos los clientes",
                   "Write a letter to each customer", "Une lettre pour chaque client", "una carta para cada uno de mis clientes", "各顧客に手紙を書いて"):
            self.assertTrue(T._to_each(si), si)
        for no in ("una carta para cada cliente que deba más de 100", "una carta para los clientes de Madrid y el total de cada cliente", "cartas para cada cliente, excepto los que pagaron", "cuántas unidades de cada producto", "los pedidos de cada cliente con su hora de entrega", "escribe solo a los clientes nuevos",
                   "a letter to the customers who owe money and the total of each customer"):
            self.assertFalse(T._to_each(no), no)

    def test_donde_sigue_la_frase(self):
        """Una carta con sus líneas se queda como está; una frase partida a mano se junta."""
        for junta in ("El paciente refiere dolor en la rodilla\ndesde hace dos semanas", "con un plazo de seis meses,\ncontados desde la firma"):
            self.assertNotIn("⏎", parrafos(junta)[0])
        for aparte in ("Hola, Marta,\nte confirmamos tu pedido", "pan francés: 40\ncroissant: 20", "**Hotel Sol**\nconfirmamos las 6:30", "Calle 10 # 4-20\nbarrio Centro", "40 panes\n12 almojábanas"):
            self.assertIn("⏎", parrafos(aparte)[0])


def _prueba(fn):
    def test(self):
        sale, bien = fn()
        self.assertTrue(bien, sale)
    return test


for _k, (_nombre, _fn) in enumerate(CASOS):
    _t = _prueba(_fn)
    _t.__doc__ = _nombre
    setattr(NoTocar, "test_%02d_%s" % (_k, re.sub(r"[^a-z]+", "_", R.fold(_nombre[3:]))[:40].strip("_")), _t)


if __name__ == "__main__":
    unittest.main()
