# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Revisar muchos documentos con las mismas preguntas (contratos, facturas, hojas de vida, informes…) y dejar una tabla.

El agente no los lee en su conversación: cada documento va en una petición aparte, corta y en blanco, así que da igual que
sean cinco o quinientos y un modelo pequeño no se pierde ni mezcla unos con otros. Lo que devuelve se comprueba sin IA:

- cada dato lleva su cita, y la cita se busca en el documento: lo que se guarda es la frase del documento, no la del modelo;
- las cuentas con fechas («1 de marzo + 12 meses») las hace Jayth, no el modelo;
- los renglones de un pedido o una factura (qué y cuánto) salen uno por fila, con los nombres de la lista de productos que se diga;
- lo que no cuadra se pregunta otra vez y, si sigue sin cuadrar, queda señalado en la columna «Por comprobar».

Lo revisado se guarda documento a documento: si se corta, al pedir lo mismo sigue por donde iba."""
import os, re, json, time, glob, bisect, hashlib, difflib, itertools, datetime, calendar, unicodedata, threading
from . import paths
from .i18n import tr

TYPES = ("texto", "fecha", "numero", "si_no", "lista", "filas")
MANY_ROWS = 60                  # renglones que se piden de una vez; un documento con más va por partes
MANY_ITEMS = 24                 # y elementos de una lista (los anexos, las cláusulas)
EXTRA = 24                      # cuánto más puede ocupar la respuesta de un dato con renglones, contado en datos corrientes
OTHER = "(no está en la lista)"
NONE = "no consta"
KEEP_DAYS = 60                  # lo guardado de una revisión que no se ha vuelto a tocar se borra pasado este tiempo
IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")
MONTHS = {}
for _names in ("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
               "january february march april may june july august september october november december",
               "janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro",
               "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre",
               "januar februar marz april mai juni juli august september oktober november dezember",
               "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre"):
    for _i, _n in enumerate(_names.split(), 1):
        MONTHS[_n] = _i
for _i, _names in enumerate(("ene jan janv gen genn", "feb fev fevr febb", "mar", "abr apr avr", "may mag magg", "jun giu", "jul juil lug", "ago aug", "sep sept set sett", "oct out okt ott", "nov", "dic dec dez"), 1):
    for _n in _names.split():                                   # «28 dic 2026», «Mon, 28 Dec 2026»
        MONTHS[_n] = _i


def fold(s):
    """Sin mayúsculas ni acentos, para comparar. En japonés «パン» y «バン» no son la misma palabra: esas dos marcas no son acentos."""
    return unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", str(s or "").casefold()) if c in "\u3099\u309a" or unicodedata.category(c) != "Mn"))


# ---------------------------------------------------------------- qué documentos y qué datos
def readable():
    from . import lectura, conocimiento
    return set(lectura.EXTS) | set(conocimiento.TEXT_EXT) | set(IMAGES)


def find_files(want, resolve, skip=()):
    """Archivos de esas rutas (carpetas enteras, patrones como facturas/*.pdf o archivos sueltos), en orden natural."""
    from . import permisos
    ok, out, seen = readable(), [], {os.path.normcase(os.path.abspath(p)) for p in skip}
    for w in [want] if isinstance(want, str) else list(want or []):
        p = resolve(str(w).strip())
        if os.path.isdir(p):
            got, hide = [], permisos.private_filter(p) or (lambda x: False)          # ni los ajustes ni las claves de Jayth son documentos
            for d, ds, fs in os.walk(p):
                ds[:] = [x for x in ds if not x.startswith((".", "__")) and x != "node_modules" and not hide(os.path.join(d, x))]
                got += [os.path.join(d, f) for f in fs if os.path.splitext(f)[1].lower() in ok and not hide(os.path.join(d, f))]
        elif os.path.isfile(p):
            got = [p]
        else:
            got = glob.glob(p, recursive=True) or ("[" in p and glob.glob(re.sub(r"\[", "[[]", p), recursive=True)) or []      # «facturas [2026]/*.pdf»: son corchetes de verdad
            got = [g for g in got if os.path.isfile(g) and os.path.splitext(g)[1].lower() in ok and not permisos.is_private(g)]
        for g in got:
            k = os.path.normcase(os.path.abspath(g))
            if k not in seen and not os.path.basename(g).startswith(("~$", ".")):
                seen.add(k)
                out.append(os.path.abspath(g))
    return sorted(out, key=lambda f: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", fold(f))])


# «Fecha» pedida como «texto»: es una fecha. Sin tratarla como tal no se comprueba, ni se ve cuáles son para otro día
_DATE_NAME = re.compile(r"(?:la |el |the |die |das |la date |le )?(?:(?:fecha|date|datum|(?:delivery|due|pick-?up|start|end|order|issue) date)(?![^\W_])(?!.* (?:y|e|o|u|and|or|et|ou|und|oder) ).*|(?:dia|day|tag|jour|giorno)(?: (?:de|del|of|der|di|du) (?:la )?(?:entrega|recogida|envio|cita|visita|delivery|pickup|livraison|lieferung|consegna))?)")


_DUE_NAME = re.compile(r"(?:(?:fecha de |data de |data di |date d'|date de )?(?:vencimiento|vencimento|echeance|scadenza)|vence|due(?: date)?|falligkeit(?:sdatum)?|fallig(?: am)?)")
_SUM_NAME = re.compile(r"(?:sub ?total|total|importe total|monto total|valor total|total a pagar|total (?:de la |da |de |della )?(?:factura|fatura|facture|fattura)|total general|total amount|grand total|invoice total|amount due|gesamt(?:betrag|summe)?|rechnungsbetrag|endsumme|"
                       r"(?:montant |total )?ttc|montant (?:total|ttc)|total ht|totale|importo totale|totale (?:fattura|generale)|iva|igv|itbis|vat|tva|mwst)(?: \d+ ?%?)?")


def _type(t, name):
    t = fold(t)
    if t.startswith(("text", "string", "str", "cadena")) and _DUE_NAME.fullmatch(fold(name).strip()):      # escritos como texto no se pueden comparar ni sumar
        return "fecha"
    if t.startswith(("text", "string", "str", "cadena")) and _SUM_NAME.fullmatch(fold(name).strip()):
        return "numero"
    if _DATE_NAME.fullmatch(fold(name).strip()) and t.startswith(("text", "string", "str", "cadena")) and not re.search(r"hora|hour|time|uhr|heure|\bora\b", fold(name)):
        return "fecha"
    for kind, words in (("fecha", ("fecha", "date", "data", "datum")), ("numero", ("num", "importe", "valor", "entero", "decimal", "int", "float", "currency", "moneda")),
                        ("si_no", ("si_no", "si/no", "si no", "bool", "yes")), ("filas", ("filas", "renglon", "rows", "lineas", "tabla", "table", "linhas", "lignes", "zeilen", "righe")), ("lista", ("lista", "list", "array", "varios"))):
        if t.startswith(words):
            return kind
    if t:
        return "texto"
    n = fold(name)                                              # no lo dijo: por el nombre
    if re.match(r"(fecha|vence|vencimiento|date|deadline)\b", n):
        return "fecha"
    if re.match(r"(valor|importe|precio|total|monto|canon|amount|price)\b", n):
        return "numero"
    return "texto"


# Columnas que Jayth ya pone solo (el archivo y la hoja de citas): pedírselas al modelo alarga cada documento para nada
_AUTO = re.compile(r"(?:(?:nombre (?:del?|de) )?(?:archivo|fichero)|documento|file ?name|file|document|(?:nome do )?arquivo|(?:nom du )?fichier|datei(?:name)?|"
                   r"(?:nome del )?file|citas?(?: (?:textual|literal|exacta|de donde)\b.*)?|quotes?|(?:exact|verbatim|literal) quote.*|citations?(?: (?:exacte|textuelle).*)?|"
                   r"cita(?:cao|coes)(?: (?:textual|literal|exata).*)?|(?:wortliches? )?zitate?|citazion[ei](?: (?:testual|letteral|esatt).*)?|引用|引文|原文)")
# Preguntas que piden varias cosas aunque digan «texto»: con un solo hueco, el modelo daba una y callaba las demás
_MANY = set("clausulas riesgos obligaciones penalidades multas sanciones productos articulos conceptos firmantes requisitos garantias anexos incumplimientos alertas "
            "clauses risks obligations penalties products items signers requirements warranties attachments riscos multas obrigacoes produtos itens requisitos "
            "risques produits sanctions exigences annexes klauseln risiken pflichten produkte anlagen clausole rischi obblighi prodotti requisiti".split())


_ITEM = re.compile(r"(?:nombre del? )?(?:productos?|articulos?|items?|conceptos?|servicios?|referencias?|materiale?s?|platos?|piezas?|products?|articles?|goods|produtos?|artigos?|produits?|artikeln?|produkte?|waren?|prodott[oi]|articol[oi])(?: (?:pedid|solicitad|comprad|vendid|order|bestellt|command|ordinat|encomendad)\w*)?|商品名?|品名|品目|产品|製品|货品")
_QTY = re.compile(r"(?:cantidad(?:es)?|cant|unidades|qty|quantit(?:y|ies)|units|quantidades?|qtde?|quantites?|qte|mengen?|anzahl|stuckzahl|quantita)\b.*|数量|個数|件数")
_QTY_AND_UNIT = re.compile(r"(?<![^\W_])(?:medida|measure\w*|medicao|mesure|mass\w*|misura|y|e|and|et|und|con|with|com|avec|mit)(?![^\W_])|[/+]|単位|单位")      # «cantidad y unidad»: ahí va más que el número
_EACH = re.compile(r"(?:unidad(?: de medida)?|medida|presentacion|unit|einheit|unite|unita|unidade)|(?:precio|valor|importe|price|preco|prix|prezzo|preis)\b.* (?:unit\w*|por unidad|per unit|a l'unite)|(?:unit|einzel|stuck) ?(?:price|preis)|単価|单价|単位|单位")


_ORDER_ITSELF = re.compile(r"(?<![^\W_])(?:pedidos?|orders?|commandes?|bestellung(?:en)?|ordin[ei]|encomendas?)(?![^\W_])|注文|订单")


def _joined(out):
    """«Producto» y «Cantidad» pedidos como un dato suelto cada uno: un pedido trae varios productos y solo salía el primero. Van como renglones."""
    if any(f["type"] == "filas" for f in out):
        return out
    item, qty = ([f for f in out if f["type"] in kinds and rx.fullmatch(fold(f["name"]))] for rx, kinds in ((_ITEM, ("texto", "lista")), (_QTY, ("numero", "texto", "lista"))))
    if len(item) != 1 or len(qty) != 1:
        return out
    from . import i18n
    from .tablas import _COST, _PACK
    boxed = _PACK.search(fold(qty[0]["name"])) and not any(_BUYER.search(fold(f["name"])) or _ORDER_ITSELF.search(fold(f["name"])) and not _COST.search(fold(f["name"])) for f in out)      # «Unidades por empaque»: el precio que va al lado también es de cada producto
    group = [f for f in out if f in item or f in qty or f["type"] in ("texto", "numero") and _EACH.fullmatch(fold(f["name"])) or boxed and f["type"] == "numero" and _COST.search(fold(f["name"])) and not _ORDER_ITSELF.search(fold(f["name"]))]
    name = item[0]["name"]
    one = {"name": name + "s" if i18n.LANG in ("es", "en", "pt", "fr") and name[-1:] in tuple("aeoumt") else name, "key": item[0]["key"], "type": "filas", "joined": [f["name"] for f in group],
           "ask": re.sub(r"\s+", " ", " ".join(["Un renglón por cada uno que aparezca."] + ["%s: %s" % (f["name"], f["ask"]) for f in group if f["ask"]]))[:600],
           "columns": [{"name": f["name"][:40], "key": f["key"], "type": "numero" if f in qty else "texto" if f in item else f["type"], "options_from": f.get("options_from") or ""} for f in group][:8]}
    return [one if f is item[0] else f for f in out if f is item[0] or f not in group]


# «Pedido: ¿qué productos y cuántas unidades?» en un solo texto: se lee bien, pero no se puede sumar ni cruzar, y luego se copiaba a mano
_THINGS = r"(?:productos?|articulos?|items?|materiale?s?|platos?|piezas?|mercancias?|products?|articles?|goods|produtos?|artigos?|produits?|artikeln?|produkten?|produkte|waren?|prodott[oi]|articol[oi])"
_ORDERED = r"(?:pedid[oa]s?|encargos?|solicitud(?:es)?|solicitad[oa]s?|ordenes|orden(?: de compra)?|orders?|ordered|encomendas?|commandes?|commandee?s|bestellung(?:en)?|bestellte?n?|ordin[ei]|ordinat[oi])"
_AMOUNT = r"(?:cantidad(?:es)?|unidades|cuant[oa]s|how many|quantit(?:y|ies)|units|quantidades?|quant[oa]s|quantites?|combien d(?=\W)|combien de|mengen?|anzahl|wie viele?|quantita|quant[ie])"
_GOODS_IN, _AMOUNT_IN = (re.compile(r"(?<![^\W_])%s(?![^\W_])|%s" % x) for x in (("(?:%s|%s)" % (_THINGS, _ORDERED), "商品|品物|注文|产品|订单|订购"), (_AMOUNT, "数量|個数|件数|いくつ|多少|几个")))
_ONLY_GOODS = re.compile(r"(?<![^\W_])(?:%s|%s|%s|y|e|o|u|con|sus?|cada|uno|de|del|la|las|los|el|que|lo|por|lista|listado|detalles?|contenido|resumen|renglones|lineas|and|with|of|the|their|list|details?|content|what|et|avec|des?|les?|du|leurs?|"
                         r"und|mit|der|die|das|den|com|os?|as?|dos?|das|e|con|i|gli|il|dei|delle|lista|liste|elenco|客户|内容|の|と|和)(?![^\W_])|商品|注文|数量|产品|订单" % (_THINGS, _ORDERED, _AMOUNT))
_EACH_GOOD = re.compile(r"(?<![^\W_])%s(?![^\W_])(?:\W+\w+){0,6}?\W+%s(?![^\W_])|(?:数量|個数|多少).{0,12}(?:商品|产品)|(?:商品|产品).{0,12}(?:数量|個数|多少)" % (_AMOUNT, _THINGS))


_PARTY = re.compile(r"(?:(?:nombre|name|nome|nom)(?: (?:del?|of|do|da|du|the))* )?(?:clientes?|customers?|clients?|kunden?|kundenname|proveedor(?:es)?|suppliers?|vendors?|fornecedor(?:es)?|fournisseurs?|lieferant(?:en)?|fornitor[ei]|compradore?s?|buyers?|destinatari[oa]s?|顧客|得意先|取引先|客户|供应商)")


_ONE_EACH = re.compile(r"(?:datos?|informacion|info|ficha|resumen|detalles?|details?|data|summary|factura|invoice|fatura|facture|rechnung|fattura|recibo|receipt|contrato|contract|documento?|document)(?: (?:del?|de la|of|the|da|do|du|der) .*| \w+)?")


_SEVERAL = re.compile(r"(?<![^\W_])(?:extracto|relacion|listado|estado de cuenta|resumen|varias|muchas|varios|muchos|statement|several|multiple|many|listing|extrato|relacao|listagem|diversas|releve|plusieurs|bordereau|kontoauszug|aufstellung|"
                      r"mehrere|liste|estratto|elenco|diverse|piu)(?![^\W_])|一覧|明細|复数|複数|多张|对账单")


def _per_document(raw, said=""):
    """«Detalle», con una columna para el cliente, otra para la fecha y otra para la hora, además de los renglones de productos: eso es uno por documento, y
    en otra hoja no se sabría de quién es cada producto. Cada columna pasa a ser un dato del documento."""
    fs = fields(raw)
    rows = [f for f in fs if f["type"] == "filas"]
    goods = [f for f in rows if any(c.get("options_from") or _ITEM.fullmatch(fold(c["name"])) for c in f["columns"])]
    apart = [f for f in rows if f not in goods and any(_PARTY.fullmatch(fold(c["name"])) for c in f["columns"]) and not any(c["type"] == "numero" or _QTY.fullmatch(fold(c["name"])) for c in f["columns"])]
    # («Resumen de facturas: un renglón por cada factura del extracto» son varias en un documento)
    several = lambda f: re.search(r"(?<![^\W_])(?:facturas|recibos|contratos|documentos|invoices|receipts|contracts|documents|faturas|factures|rechnungen|fatture)(?![^\W_])", fold(f["name"])) or _SEVERAL.search(fold(f["ask"])) or re.search(r"(?<![^\W_])(?:varias|muchas|several|many|multiple|plusieurs|mehrere|diverse|diversas)\s+(?:factur|invoice|fatur|rechnung|fattur|recibo|receipt)", fold(said))
    if not goods and len(rows) == 1 and _ONE_EACH.fullmatch(fold(rows[0]["name"])) and not several(rows[0]) and any(_PARTY.fullmatch(fold(c["name"])) for c in rows[0]["columns"]) \
            and any(_IS_NO.search(fold(c["name"])) or _GRAND.search(fold(c["name"])) for c in rows[0]["columns"]) and not any(re.match(r"concept|descrip|detail|ligne|zeile|linea", fold(c["name"])) for c in rows[0]["columns"]):
        goods, apart = [None], rows                             # «Factura», con su proveedor, su número y su total: una por documento
    if not goods or not apart or len(fs) + sum(len(f["columns"]) for f in apart) > 20:
        return raw
    out, names = [], {fold(f["name"]) for f in fs if f not in apart}
    for f in fs:
        if f not in apart:
            out.append({k: f[k] for k in ("name", "type", "ask", "columns", "options_from") if f.get(k)})
            continue
        for c in f["columns"]:
            if fold(c["name"]) not in names:
                names.add(fold(c["name"]))
                word = fold(c["name"]).split()[0]
                piece = next((x.strip(" ¿?.") for x in re.split(r"[,;?]\s| (?:y|e|and|et|und) ", f["ask"]) if re.search(r"(?<![^\W_])%s" % re.escape(word), fold(x))), "")      # «¿Quién es el cliente, para qué fecha es y qué dice?»
                out.append({"name": c["name"], "type": c["type"], "ask": "¿%s?" % (piece[:1].upper() + piece[1:]) if piece else ("%s Aquí, solo «%s»." % (f["ask"], c["name"])).strip()})
    return out


_BUYER = re.compile(r"(?<![^\W_])(?:clientes?|customers?|clients?|kunden?|clienti)(?![^\W_])|顧客|得意先|客户")
_SELLER = re.compile(r"(?<![^\W_])(?:proveedor(?:es)?|suppliers?|vendors?|fornecedor(?:es)?|fournisseurs?|lieferant(?:en)?|fornitor[ei])(?![^\W_])|仕入先|供应商")
_WHO = re.compile(r"(?<![^\W_])(?:quien|who|qui|wer|chi|quem|remitente|sender|solicitante|nombre|name|nome|nom|empresa|company|firma|negocio|contacto|contact)(?![^\W_])|氏名|姓名|公司|会社")


def with_party(raw, said):
    """Unos renglones de productos y nadie pregunta de quién son: si el encargo habla de clientes o de proveedores, ese dato también."""
    fs = fields(raw)
    names = [fold(f["name"]) for f in fs] + [fold(c["name"]) for f in fs for c in f.get("columns") or []]
    buyer, seller = _BUYER.search(fold(said)), _SELLER.search(fold(said))
    if bill_rows(fs) or not any(f["type"] == "filas" and any(_ITEM.fullmatch(fold(c["name"])) or c.get("options_from") for c in f["columns"]) for f in fs) or not (buyer or seller) or len(fs) > 20 \
            or any((_BUYER.search(n) or _SELLER.search(n) or _WHO.search(n)) and not _GRAND.search(n) and not _ITEM.fullmatch(n) or re.search(r"ingredient|recet|recip|rezept|zutat|ricett", n) for n in names):
        return raw
    keep = raw if isinstance(raw, list) else [{k: f[k] for k in ("name", "type", "ask", "columns", "options_from") if f.get(k)} for f in fs]
    return [{"name": tr("Cliente"), "type": "texto", "ask": "¿Quién lo pide? El nombre de la persona o del negocio, como aparece."} if buyer else
            {"name": tr("Proveedor"), "type": "texto", "ask": "¿Qué proveedor lo manda? El nombre, como aparece."}] + keep


_BOXES = re.compile(r"(?<![^\W_])(?:empaques?|empaquetad\w*|presentacion(?:es)?|paquetes?|cajas?|envases?|(?:por|per|par|pro|a l'|cada) ?(?:unidad|unit|unite|stuck|unita|unidade)|packag\w*|pack(?:s| sizes?)?|box(?:es)?|embalage[mn]s?|emballages?|verpackung\w*|packung\w*|confezion\w*)(?![^\W_])|包装|梱包|単価|单价")


def with_pack(raw, said):
    """Al comparar proveedores que venden en empaques distintos, hace falta lo que trae cada uno y su precio tal como está escrito: el precio por unidad lo
    saca Jayth. Sin ese dato se comparaba una caja con una pieza."""
    from .tablas import _COMPARE, _PACK, _COST, _BY_UNIT
    fs = fields(raw)
    if not _COMPARE.search(fold(said)) or not _BOXES.search(fold(said)):
        return raw
    out, done = [], False
    loose = [f for f in fs if f["type"] in ("texto", "lista", "numero")] if not any(f["type"] == "filas" for f in fs) else []
    item, cost = [f for f in loose if _ITEM.fullmatch(fold(f["name"]))], [f for f in loose if _COST.search(fold(f["name"]))]
    if len(item) == 1 and cost:                                 # «Producto», «Presentación» y «Precio», sueltos: cada proveedor trae varios
        group = item + [f for f in loose if f in cost or f is not item[0] and (_PACK.search(fold(f["name"])) or _QTY.fullmatch(fold(f["name"])) or _EACH.fullmatch(fold(f["name"])))]
        one = {"name": tr("Productos"), "type": "filas", "ask": "Un renglón por cada producto que ofrece.", "columns": [
            dict({"name": f["name"], "type": "texto" if f is item[0] else f["type"]}, **({"options_from": f["options_from"]} if f.get("options_from") else {})) for f in group]}
        return with_pack([{k: f[k] for k in ("name", "type", "ask", "options_from") if f.get(k)} for f in fs if f not in group] + [one], said)
    for f in fs:
        one = {k: f[k] for k in ("name", "type", "ask", "columns", "options_from") if f.get(k)}
        cols = f.get("columns") or []
        names = [fold(c["name"]) for c in cols]
        if f["type"] == "filas" and any(_ITEM.fullmatch(n) or c.get("options_from") for n, c in zip(names, cols)) and any(_COST.search(n) for n in names):
            # («Precio del empaque» no dice cuántas trae)
            more = [] if any((_PACK.search(n) or _QTY.fullmatch(n)) and not _COST.search(n) for n in names) else [{"name": tr("Presentación"), "type": "texto"}]
            if all(_BY_UNIT.search(n) for n in names if _COST.search(n)):      # el precio por unidad lo calcularía el modelo, a ojo: hace falta también el que está escrito
                more.append({"name": tr("Precio"), "type": "numero"})
            if not more:
                out.append(one)
                continue
            one["columns"], done = [{k: c[k] for k in ("name", "type", "options_from", "loose") if c.get(k)} for c in cols] + more, True
            one["ask"] = (f["ask"] + " La presentación (caja x 12, unidad…) y el precio, como están escritos, sin calcular nada.").strip()
        out.append(one)
    return out if done else raw


def with_all(raw, said):
    """Lo que el encargo necesita y el modelo no ha pedido. El orden importa: al comparar proveedores, el producto, el empaque y el precio sueltos van juntos en
    cada renglón (si primero se juntaban solo el producto y la cantidad, el precio se quedaba fuera), y de quién es se mira con los renglones ya hechos."""
    for more in (with_pack, with_rows, with_pack, with_party, with_number, with_sum):
        raw = more(raw, said)
    return raw


# «Orden de compra: ¿cuál es el número?» no pregunta por productos, y «Unidades: ¿cuántas tiene el edificio?» no es la cantidad de lo pedido
_ASKS_NO = re.compile(r"(?<![^\W_])(?:numeros?|number|nummer|numero|num|n\.?º|nro|ref(?:erencia|erence|erenz)?|folio|codigo|code|identificador|id)(?![^\W_])(?!\s+(?:de|of|d')\s*%s)|番号|号码|编号" % (r"(?:%s|%s)" % (_THINGS, _AMOUNT)))
_OTHER_COUNT_ = (r"(?<![^\W_])(?:edifici\w*|inmueble\w*|vivienda\w*|piso\w*|planta\w*|habitacion\w*|cuarto\w*|banos?|local(?:es)?|persona\w*|gente|asistente\w*|invitado\w*|comensal\w*|operari\w*|emplead\w*|trabajador\w*|"
                          r"alumn\w*|paciente\w*|bultos?|palets?|dias?|horas?|meses|semanas?|paginas?|vehiculo\w*|cuotas?|plazos?|building\w*|apartment\w*|flats?|rooms?|floors?|people|persons?|guests?|workers?|employees?|staff|students?|patients?|"
                          r"days?|hours?|months?|weeks?|pages?|vehicles?|installments?|predios?|imove\w*|apartamento\w*|quartos?|pessoas?|convidado\w*|funcionari\w*|immeuble\w*|batiment\w*|appartement\w*|chambres?|personnes?|invites?|"
                          r"employes?|salaries?|jours?|heures?|mois|gebaude\w*|wohnung\w*|zimmer|personen|gaste|mitarbeiter\w*|tage?|stunden?|monate?|appartament\w*|stanze|camere|persone|ospiti|dipendenti|giorni|ore|mesi)(?![^\W_])|"
                          r"何人|何名|人数|何日|何時間|部屋|建物|几个人|多少人|几天|小时|房间|楼")
_OTHER_COUNT = re.compile(_OTHER_COUNT_)


_ORDERING = re.compile(r"(?<![^\W_])(?:pedid[oa]s?|pid(?:e|en|io|ieron)|encarg(?:o|os|a|an|ado|ados|aron)|solicit(?:a|an|o|aron|ad[oa]s?|ud|udes)|orders?|ordered|ordering|encomend\w*|pediu|pediram|pede[m]?|command(?:e|es|ent|ee?s?)|bestell\w*|ordin(?:e|i|a|ano|at[oi]))(?![^\W_])|注文|订单|订购")
_NO_AMOUNT = re.compile(r"(?<![^\W_])(?:sin|no|without|not|don't|ohne|sans|senza|sem|nicht|keine?)\s+(?:[^\W_]+\s+){0,3}%s(?![^\W_])" % _AMOUNT)
# «¿cuántas horas?», «¿cuántos años de garantía?», «¿en qué unidades se venden?» y «¿qué cantidad cobra?» no preguntan cuántos se piden
_COUNTS_OTHER = re.compile(r"(?<![^\W_])(?:(?:cuant[oa]s|how many|quant[oa]s|quant[ie]|combien (?:de |d')|wie viele?|(?:cantidad|numero|quantity|number|quantite|quantidade|quantita) (?:de|of|di)|anzahl(?: der)?)\s*"
                           r"(?:%s|(?:anos?|years?|annees?|ans|jahre?n?|anni|veces|times|fois|vezes|volte|male?)(?![^\W_]))|(?:en|in|em) (?:que|cuales|which|what|quelles?|welchen|quali?|quais) (?:unidad|unit|unite|einheit)\w*|"
                           r"(?:cantidad|quantity|quantidade|quantite|quantita)(?: que)? (?:se )?(?:cobr|cuest|cost|factur|pag|adeud|deb|charg|paid|pay)\w*)" % _OTHER_COUNT_)
_MONEY_QTY = re.compile(r"\bpag[aou]|adeud|\bdeb[ei]|factur|fatur|cobr|import|abon|\bpay|\bpaid|\bowe|\bdue\b|dinero|money|preci|price|preco|prezz|\bprix|preis|saldo|euro|peso|dollar|dolar|\bcost|\bvalor|betrag|zahlung|dovut|devid|\biva\b|impuest|\btax")
_LAW = re.compile(r"(?<![^\W_])(?:ley(?:es)?|codigo (?:civil|penal|laboral|de)|normas?|decretos?|reglamento|constitucion|juzgado|juez\w*|demanda|recurso|law|statute|act|court|lei|loi|code (?:civil|penal|du|de)|tribunal\w*|gesetz\w*|gericht\w*|legge|codice)(?![^\W_])")
# columnas que acompañan a un producto en un pedido; con otra cualquiera («Motivo», «Garantía», «Resumen») no se sabe si lo es
# «Cantidad mínima de pedido» y «Cantidad en existencia» son otro dato, no lo que se pide
_LIMIT = re.compile(r"minim|maxim|stock|exist|dispon|availab|mindest|hochst|inventar|almacen|bodega")
_BESIDE = re.compile(r"descri|dedicat|mensaje|message|personaliz|hora|hour|\btime\b|heure|uhr|\bora\b|fecha|\bdate|\bdia\b|\bday\b|data\b|datum|entrega|deliver|livrais|liefer|consegna|client|customer|kunde|\bnota|\bnotes?\b|observ|coment|comment|direcc|address|adress|lugar|talla|size|taille|taglia|grosse|color|colour|couleur|farbe|\bcor\b|modelo|model|sabor|flavou?r|marca|brand|codigo|\bcode|\bsku\b|referenc|unidad|unit|medida|precio|price|preco|prix|preis|prezzo|顧客|客户|時間|时间")


# «¿de qué producto se queja, y el motivo?»: son quejas, no pedidos; ahí nadie dice una cantidad
_NOT_ORDER = re.compile(r"(?<![^\W_])(?:quej|reclam|(?<!fecha de )devoluci|complain|beschwer|reklamation|plainte|lamentel|queix|incidenc|averia|defectuos|defective)|クレーム|投诉")
_UNITS_ASKED = re.compile(r"unidad|\bunits?\b|(?:cantidad|quantit\w*)(?! (?:total )?(?:de|of|di)\s+(?:l[oa]s |sus )?(?:quej|reclam|complain|lamentel|queix|incidenc|averi|devol))|"
                          r"cuant[oa]s (?:\w+ ){0,2}?(?:hay|tengo|tenemos) que (?:hacer|prepar|horne|llev|compr|entreg|produc)")


def is_amount(name, ask=""):
    """¿Es la cantidad de lo pedido? «Cantidad», «Unidades vendidas»; no «Cantidad a pagar» ni «Unidades del edificio»."""
    n = fold(name)
    return bool(_QTY.fullmatch(n)) and not _MONEY_QTY.search(n) and not _OTHER_COUNT.search(n + " " + fold(ask))


_MADE_OF = re.compile(r"(?<![^\W_])(?:ingredient\w*|recet\w*|recip\w*|rezept\w*|zutat\w*|ricett\w*|componente?s?|components?)(?![^\W_])|材料|配料")


def with_amount(raw, said=""):
    """Unos renglones con el producto y sin cuántos: «¿Qué productos pide? (especifica cantidades)», y de columna solo «Productos». El nombre se pone como en
    la lista de precios, así que el «120» de «120 panes franceses» se perdía, y el trabajo salía con 3 croissants en vez de 90 (panadería, 1-1-2027)."""
    from .tablas import _COST, _PACK
    fs, out, done = fields(raw), [], False
    if any(f["type"] == "filas" and any(c["type"] == "numero" and is_amount(c["name"]) for c in f["columns"]) for f in fs):
        return raw                                              # las cantidades ya van en otros renglones
    loose = [f for f in fs if f["type"] in ("numero", "texto", "lista") and is_amount(f["name"], f["ask"]) and not _LIMIT.search(fold(f["name"]))]
    for f in fs:
        one = {k: f[k] for k in ("name", "type", "ask", "columns", "options_from") if f.get(k)}
        out.append((f, one))
        cols = f.get("columns") or []
        names = [fold(c["name"]) for c in cols]
        nums = [n for n, c in zip(names, cols) if c["type"] == "numero"]
        if f["type"] != "filas" or any(not _COST.search(n) and not _GRAND.search(n) for n in nums) or any(_QTY.match(n) or _PACK.search(n) for n in names) or any(_AMOUNT_IN.search(n) for n in nums) or _MADE_OF.search(" ".join(names + [fold(f["name"])])):
            continue
        both = lambda n: _GOODS_IN.search(n) and not re.search(r"[^\W_]", _ONLY_GOODS.sub(" ", n))      # «Productos y cantidades», en una sola columna
        at = [k for k, (n, c) in enumerate(zip(names, cols)) if c["type"] == "texto" and (_ITEM.fullmatch(n) or c.get("options_from"))] or [k for k, (n, c) in enumerate(zip(names, cols)) if c["type"] == "texto" and both(n)]
        if len(at) != 1:
            continue
        mine, goods = fold("%s %s" % (f["name"], f["ask"])), names[at[0]]
        asked = bool(_AMOUNT_IN.search(_COUNTS_OTHER.sub(" ", mine) + " " + goods)) and not _NO_AMOUNT.search(mine)      # («¿cuántas unidades y a qué hora?», sí; «¿cuántas horas?», no)
        things = not nums and bool(re.search(r"(?<![^\W_])%s(?![^\W_])|商品|产品" % _THINGS, goods + " " + mine))      # (de «Concepto, Importe» no se sabe)
        plain = all(k == at[0] or c["type"] != "texto" or _BESIDE.search(n) for k, (n, c) in enumerate(zip(names, cols))) or bool(_EACH_GOOD.search(fold(said))) and sum(x["type"] == "filas" for x in fs) == 1
        if _LAW.search(mine) and re.match(r"arti[ck]", goods):      # «¿qué artículos de la ley invoca la solicitud?»
            continue
        if not (asked or things and plain and not _NO_AMOUNT.search(mine) and (not _NOT_ORDER.search(" ".join([mine] + names)) or _UNITS_ASKED.search(fold(said))) and (loose or _EACH_GOOD.search(fold(said)) or _ORDERING.search(mine))):
            continue
        new = [{k: c[k] for k in ("name", "type", "options_from", "loose") if c.get(k)} for c in cols]
        if not _ITEM.fullmatch(goods) and not new[at[0]].get("options_from"):
            new[at[0]]["name"] = tr("Producto")
        new.insert(at[0] + 1, {"name": tr("Cantidad"), "type": "numero"})
        one.update(columns=new, ask=(f["ask"][:500] + " Un renglón por cada producto que aparezca, con su cantidad.").strip())
        done = True
    return [one for f, one in out if f not in loose] if done else raw


def with_rows(raw, said=""):
    """Los datos que pide el modelo, con los productos y sus cantidades en renglones aunque los pida juntos en un texto. said: el encargo; si pide «cuántas
    unidades de cada producto», también cuando la pregunta solo dice «¿qué productos?»."""
    fs = fields(raw)
    if any(f["type"] == "filas" for f in fs):
        return _per_document(with_amount(raw, said), said)
    keep, hits = raw if isinstance(raw, list) else [{k: f[k] for k in ("name", "type", "ask", "options_from") if f.get(k)} for f in fs], []
    keep = [f if isinstance(f, dict) else dict(zip(("name", "ask"), str(f).partition(":")[::2])) for f in keep]
    named = lambda f: fold(spaced(f.get("name") or f.get("nombre")))
    asks = lambda f: fold(f.get("ask") or f.get("question") or f.get("description") or f.get("pregunta") or "")
    amount = lambda f: is_amount(named(f), asks(f))
    for k, f in enumerate(keep):
        name, inside = named(f), [c["name"] for c in _columns(f.get("columns") or f.get("columnas"))]
        kind = _type(f.get("type") or f.get("tipo") or "", name)
        title, ask = " ".join([name] + [fold(x) for x in inside]), fold(f.get("ask") or f.get("question") or f.get("description") or f.get("pregunta") or "")
        if kind not in ("texto", "lista") or len(inside) > 1 or _QTY.fullmatch(name) or re.search(r"[^\W_]", _ONLY_GOODS.sub(" ", title)) or not _GOODS_IN.search(title + " " + ask):
            continue
        own = bool(_AMOUNT_IN.search(title + " " + ask))
        if _ASKS_NO.search(title + " " + ask) and not (own and re.search(r"(?<![^\W_])%s(?![^\W_])" % _THINGS, title + " " + ask)):
            continue
        if own or _EACH_GOOD.search(fold(said)) or any(map(amount, keep)):
            hits.append((not own, k))
    if not hits:
        return raw
    at = min(hits)[1]                                           # si hay dos («Pedido» y «Productos»), la que pregunta cuántos
    f = keep[at]
    ask = str(f.get("ask") or f.get("question") or f.get("description") or f.get("pregunta") or "").strip()
    keep[at] = {"name": f.get("name") or f.get("nombre"), "type": "filas", "ask": (ask + " Un renglón por cada producto que aparezca, con su cantidad.").strip(),
                "columns": [{"name": tr("Producto"), "type": "texto"}, {"name": tr("Cantidad"), "type": "numero"}]}
    return [f for k, f in enumerate(keep) if k == at or not amount(f)]


_ACRONYMS = set("iva nit cif nif rut rfc ruc vat tva sku sap ean gtin id dni nie url iban cuit cuil cnpj cpf igv itbis isr irpf ncf cufe cfdi pvp usd eur cop mxn gps erp crm".split())
_TINY = set("a al de del la el los las y e o u por en con sin to of by no da do dos das di du des et le les am zu von und per nr num".split())
_ONE_WORD = re.compile(r"e(?:mail|commerce|book|sim)s?|(?:whats|linked|you|face|tik|pay|git|java|power|share|one|drop|snap|word|mercado|open|auto|quick|sales|hub)(?:app|in|tube|book|tok|pal|hub|lab|script|point|drive|box|chat|press|libre|pago|ai|cad|force|spot)s?", re.I)


def spaced(name):
    """«FechaVencimiento» y «Hora_Entrega», como se escriben: «Fecha vencimiento», «Hora Entrega». Pegadas, ni se entendían ni se cruzaban, y las va a leer una
    persona. Si al partirla queda un trozo que no es una palabra («kWh», «LinkedIn», «IVAincluido»), se deja como está."""
    n = re.sub(r"[\s_]+", " ", str(name or "")).strip(" -•*")
    if " " in n or n.isupper() or n.islower() or _ONE_WORD.fullmatch(n):
        return n
    cuts = [i for i in range(1, len(n)) if n[i].isupper() and (n[i - 1].islower() or n[i - 1].isupper() and n[i + 1:i + 2].islower())]
    ws = [n[a:b] for a, b in zip([0] + cuts, cuts + [len(n)])]
    if len(ws) < 2 or not all(fold(w) in _ACRONYMS if w.isupper() and len(w) > 1 else len(w) > 2 or fold(w) in _TINY for w in ws):
        return n
    return " ".join([ws[0]] + [w if len(w) > 1 and w.isupper() else w.lower() for w in ws[1:]])


# «Fecha válida: ¿es para el martes 29? (responde sí, no o duda)» se llama fecha y no lo es. Con «si no consta…» no basta: ahí «si» es otra palabra
_YES_OR_NO = re.compile(r"(?<![^\W_])(?:si|yes|sim|oui|ja)[\"'»]?\s*(?:[/,|]|(?<![^\W_])(?:o|or|ou|oder|y|and|e|et|und)(?![^\W_]))\s*[\"'«]?(?:no|nao|non|nein)(?![^\W_])|是/否|はい/いいえ|是或否")
_WHICH = re.compile(r"(?<![^\W_])(?:que|cual(?:es)?|cuando|what|which|when|quand|quel(?:le)?s?|qual|quais|quando|welche\w*|wann|wie|quale|quali)(?![^\W_])")


def only_day(t):
    """¿No habla de nada más que del día? «¿el pedido es para el martes 29?», sí; «¿es para regalo el pedido de mañana?» y «es el último día del contrato», no."""
    return not re.search(r"[^\W_]", re.sub(r"(?<![^\W_])(?:%s|%s|%s)(?![^\W_])" % (_DAY[:_DAY.rindex("(?!")], _COUNTS, _SMALL_WORDS), " ", fold(t)))


_GIVE_DATE = re.compile(r"(?<![^\W_])(?:pon\w*|escrib\w*|indic\w*|anot\w*|di(?:me)?|da(?:me)?|cual|give|write|put|state|enter|schreib\w*|gib|ecri\w*|donn\w*|mets|scriv\w*|escrev\w*|coloque)\s+(?:[^\W_]+\s+){0,2}?(?:fecha|date|datum|data|dia|day|jour|tag|giorno)(?![^\W_])|"
                        r"(?<![^\W_])(?:o|u|or|ou|oder)\s+(?:(?:para|for|pour|fur|per|es|is|en|el|la)\s+){0,2}(?:otr[oa]|another|other|autre|ander\w+|altr[oa]|outr[oa])(?![^\W_])")


# «…si el documento indica otra fecha, responde no»: nombra otra fecha, pero lo que pide es un no
_SAY_NO = re.compile(r"(?<![^\W_])(?:respond\w*|contest\w*|pon\w*|marca\w*|escrib\w*|di|es|answer|say|write|put|antwort\w*|repond\w*|rispond\w*|escrev\w*)\s+(?:que\s+|with\s+|mit\s+|par\s+|un\s+)?[\"'«“]?(?:no|nao|non|nein)(?=\W*(?:$|[.,;»”\"']))")


def asks_yes_no(ask):
    """¿La pregunta se contesta con un sí o un no, y es por el día?"""
    t = fold(ask)
    first = t.split("?")[0]
    if not _YES_OR_NO.search(t) and not _SAY_NO.search(t) and _GIVE_DATE.search(t):       # «¿Es para el martes 29 o para otra fecha? Pon la fecha»
        return False
    return not _WHICH.search(first) and bool(_YES_OR_NO.search(t) or names_day(first) and _ASKS_DAY.search(first) and ("?" in t or only_day(first)))


def asked_day(f, doc):
    """El día por el que pregunta («¿es para mañana, martes 29?»), si es uno solo. Con «mañana» a secas hay que saber de verdad qué día es hoy."""
    ask = fold(f.get("ask") or "").split("?")[0]
    days = set(dates_in(ask, doc.us)) or near_days(ask, doc.near, doc.sure, doc.us) if doc.near else set(dates_in(ask, doc.us))
    return next(iter(days)) if len(days) == 1 else None


def fields(raw):
    """[{name, type, ask, key}] de lo que mande el modelo: objetos, «nombre: pregunta» o un diccionario."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = [x for x in re.split(r"[\n;]", raw) if x.strip()]
    if isinstance(raw, dict):
        raw = [dict(v, name=k) if isinstance(v, dict) else {"name": k, "ask": v} for k, v in raw.items()]
    out, keys, raw = [], set(), list(raw or [])
    for f in raw:                                               # (la lista puede crecer mientras se recorre)
        if not isinstance(f, dict):
            n, _, q = str(f).partition(":")
            f = {"name": n, "ask": q}
        name = spaced(f.get("name") or f.get("nombre"))[:60]
        if not name:
            continue
        cols = f.get("columns") or f.get("columnas")
        kind = _type(f.get("type") or f.get("tipo") or "", name) if f.get("type") or f.get("tipo") else ""
        if cols and kind not in ("", "filas", "lista") and (re.findall(r"[^\W_]+", fold(name)) or [""])[0] not in _MANY:
            cs = _columns(cols)                                 # «Cliente y hora (texto)» con dos columnas de texto son dos datos sueltos, no renglones:
            if len(cs) > 1 and all(c["type"] != "numero" for c in cs):        # aparte habría que cruzarlos, y salían partidos en dos filas
                ask_ = str(f.get("ask") or f.get("question") or f.get("description") or f.get("pregunta") or "")
                raw += [{"name": c["name"], "type": c["type"], "ask": (ask_ + " " if ask_ else "") + "(Aquí solo: %s.)" % c["name"]} for c in cs]
                continue
        key = re.sub(r"[^a-z0-9]+", "_", fold(name)).strip("_") or "dato"
        base, k = key, 2
        while key in keys:
            key, k = "%s_%d" % (base, k), k + 1
        keys.add(key)
        out.append({"name": name, "key": key, "type": _type(f.get("type") or f.get("tipo") or "", name),
                    "ask": re.sub(r"\s+", " ", str(f.get("ask") or f.get("question") or f.get("description") or f.get("pregunta") or "")).strip()[:600]})
        if out[-1]["type"] == "fecha" and not fold(f.get("type") or f.get("tipo") or "").startswith(("fecha", "date", "data", "datum")) and asks_yes_no(out[-1]["ask"]):
            out[-1]["type"] = "si_no"
        elif out[-1]["type"] == "si_no" and not _YES_OR_NO.search(fold(out[-1]["ask"])) and re.match(r"[\W_]*(?:para|for|pour|fur|per) (?:que|cual|which|what|quel(?:le)?|welche\w*|qual|quale) (?:fecha|dia|date|day|data|jour|tag|datum|giorno)(?![^\W_])|[\W_]*para cuando(?![^\W_])", fold(out[-1]["ask"])):
            out[-1]["type"] = "fecha"                           # «¿Para qué fecha es el pedido?» no se contesta con un sí
        if f.get("options_from"):
            out[-1]["options_from"] = str(f["options_from"]).strip()
        words = re.findall(r"[^\W_]+", fold(name))
        cols = f.get("columns") or f.get("columnas")
        if cols and (f.get("type") or f.get("tipo")) and out[-1]["type"] != "filas" and len(_columns(cols)) < 2:
            out[-1].setdefault("options_from", next((c["options_from"] for c in _columns(cols)), ""))
            cols = None                                         # «Cliente (texto)» con una columna «Cliente»: es un dato suelto, no renglones aparte
        if cols or out[-1]["type"] == "filas":
            out[-1].update(type="filas" if cols else "lista", **({"columns": _columns(cols)} if cols else {}))
            if not out[-1].get("columns"):
                out[-1]["type"] = "lista"
        if out[-1]["type"] == "texto" and words and words[0] in _MANY:
            out[-1]["type"] = "lista"
    out = _joined(out)
    useful = [f for f in out if f["type"] not in ("texto", "lista") or not _AUTO.fullmatch(" ".join(re.findall(r"[^\W_]+", fold(f["name"]))))]
    return useful or out


# «prepara el trabajo de mañana», «los pedidos del martes», «ojo con los que son para otro día»
_ONE_DAY = re.compile(r"(?<![^\W_])(?:(?<!la )(?<!cada )(?<!una )manana|(?<!dia de )hoy|otros? dias?|tomorrow|today|(?:an)?other days?|amanha|hoje|outros? dias?|demain|aujourd'hui|autres? jours?|(?<!guten )(?<!am )(?<!jeden )morgen|heute|ander\w+ tag\w*|domani|oggi|altri? giorn\w+|"
                      r"lunes|martes|miercoles|jueves|viernes|sabado|domingo|(?:mon|tues|wednes|thurs|fri|satur|sun)day|(?:segunda|terca|quarta|quinta|sexta)(?: |-)feira|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|"
                      r"montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|lunedi|martedi|mercoledi|giovedi|venerdi|sabato|domenica)(?![^\W_])|明日|今日|明天|今天|曜日|星期|别的日期|別の日")
_DAY_NAMED = re.compile(r"(?<![^\W_])(?:dias?|fecha|cuando|manana|days?|date|when|tomorrow|quando|amanha|jours?|quand|demain|tag|datum|wann|morgen|giorn[oi]|domani)(?![^\W_])|日|天")


# «¿En qué fecha se ha hecho el pedido?» no es para cuándo es: unos documentos dicen una, otros la otra, y el modelo las mezclaba
_MADE_ON = re.compile(r"(?<![^\W_])(?:fecha|dia|date|day|data|dia|jour|datum|tag|giorno|cuando|when|quando|quand|wann)(?![^\W_])[^?]*?(?<![^\W_])(?:hecho|hizo|hicieron|realiz\w*|registr\w*|cread[oa]|creo|creacion|emiti\w*|emision|envi\w*|recib\w*|recepcion|recibo|"
                      r"escri\w*|mensaje|correo|lleg\w*|solicitud|solicito|placed|made|created|creation|received|receipt|sent|written|ordered|submitted|feito|recebid\w*|enviad\w*|passee?|recue?|envoye\w*|aufgegeben|erstellt|eingegangen|gesendet|fatto|ricevut\w*|inviat\w*)(?![^\W_])|"
                      r"(?<![^\W_])(?:fecha (?:del? )?(?:pedido|orden|encargo)|order date|date of (?:the )?order|data (?:do )?pedido|date (?:de )?(?:la )?commande|bestelldatum|data (?:dell')?ordine)(?![^\W_])|注文日|受注日|下单日期|订单日期")


# «¿Qué día se realiza la boda?», «¿qué día quiere recibirlo?», «¿cuándo hay que enviarlo?»: eso está por venir
_TO_COME = re.compile(r"(?<![^\W_])(?:hay que|deb\w+|tiene\w* que|quier\w+|necesit\w+|dese\w+|llegan?|recibir\w*|realizan?|realizara\w*|(?:de|del) (?:envio|llegada)|must|should|needs?|wants?|will|shall|arrives?|doi(?:t|vent)|veu(?:t|lent)|souhait\w+|dev(?:e|em|ono)|quer(?:em)?|precis\w+|"
                      r"vuole|vogliono|muss|mussen|soll|sollen|mocht\w+|will)(?![^\W_])")
# otras fechas de un documento, que no dicen para cuándo es lo que pide
_NOT_THE_DAY = re.compile(r"venc|expir|caduc|scaden|echeanc|fallig|ablauf|\bnac(?:imiento|io|eu)\b|birth|born|naissance|gebur|nascita|\bfirm|sign(?:ed|ature)|assinad|unterschr|factur|fatur|invoice|rechnung|\bemi[ts]|issue|\bfin\b|final|termin(?:a|o|acion)\b|\bend\b|\bende\b|\bpag[oa]|payment|paid|zahlung|compra|purchase")


def for_when(f):
    """¿Esta fecha dice para cuándo es? «Para cuándo», «Fecha de entrega», «Fecha» a secas o «Fecha de la instalación»; no el vencimiento, ni cuándo nació, se firmó o se pidió."""
    name, ask = fold(f["name"].replace("_", " ")), fold(f.get("ask") or "")
    both = "%s %s" % (name, ask)
    return f["type"] == "fecha" and bool(_DELIVERY.search(both)) or f["type"] == "fecha" and not _NOT_THE_DAY.search(both) and not _WHEN_SENT.search(name) and (not _MADE_ON.search(both) or bool(_TO_COME.search(both)))


def made_on(f):
    """¿Esta fecha es la de cuándo se hizo el pedido, y no para cuándo es?"""
    name, ask = fold(f["name"].replace("_", " ")), fold(f.get("ask") or "")
    return f["type"] == "fecha" and not _TO_COME.search("%s %s" % (name, ask)) and not _DELIVERY.search("%s %s" % (name, ask)) and bool(_MADE_ON.search(name) or _MADE_ON.search(ask))


def with_day(raw, said, again=False):
    """Los datos que pide el modelo y, si el encargo es de un día concreto y ninguno dice para cuándo es cada pedido, ese también: sin él se suman los
    de otro día y no hay forma de saberlo."""
    fs = fields(raw)
    if not any(f["type"] == "filas" for f in fs) or bill_rows(fs) or any(f["type"] == "fecha" and not made_on(f) or f["type"] == "si_no" and _DAY_NAMED.search(fold(f["name"] + " " + f["ask"])) for f in fs) \
            or any(made_on(f) and _NOT_THE_DAY.search(fold(f["name"] + " " + f["ask"])) for f in fs) \
            or not (again or some_day(_SENT_ON.sub(" ", re.sub(r"[ \t]+", " ", fold(said))))):
        return raw
    keep = raw if isinstance(raw, list) else [{k: f[k] for k in ("name", "type", "ask", "columns", "options_from") if f.get(k)} for f in fs]
    name = next((n for n in (tr("Para cuándo"), tr("Fecha")) if fold(n) not in {fold(f["name"]) for f in fs}), "")      # (dos columnas con el mismo nombre, no)
    return keep + [{"name": name or tr("Para cuándo") + " 2", "type": "fecha", "ask": "¿Para qué día lo quiere (el de la entrega, la cita o el servicio)? No el día en que se escribió."}]


# «de lunes a viernes», «hasta hoy», «mañana y el jueves», «esta semana»: ahí hay más de un día
_DAY = r"(?:pasado manana|manana|hoy|tomorrow|today|amanha|hoje|demain|aujourd'hui|morgen|heute|domani|oggi|lunes|martes|miercoles|jueves|viernes|sabado|domingo|(?:mon|tues|wednes|thurs|fri|satur|sun)day|(?:segunda|terca|quarta|quinta|sexta)(?:(?: |-)feira)?|" \
       r"lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|lunedi|martedi|mercoledi|giovedi|venerdi|sabato|domenica)(?![^\W_])"
_DAY_LINK = r"(?:(?:para|por|de|del|el|los?|las?|the|of|on|for|do|da|no|na|pour|du|le|fur|von|am|den|per|di|il|dia|day|mismo|lo|que|son|es|ya|tambien|also|auch|aussi|anche)\s+){0,4}"
_DAYS = re.compile(r"(?<![^\W_])(?:(?:hasta|until|till|through|up to|ate|jusqu'(?:a|au)|bis|fino a|desde|since|from|a partir)(?= (?:(?:el|la|le|the|o|a|de|del|den|zum|al|il)\s+)?(?:%s|fecha|ahora|now|date|agora|jetzt|adesso|maintenant))|(?:cada|todos los|los|every|each|jeden|chaque|tous les|ogni|tutti i|todas? as?)\s+(?=%s)|" % (_DAY, _DAY)
                   + r"(?:est[ae]|la|toda la|proxima|por|this|next|whole|per|esta|cette|diese[rn]?|questa|nesta)\s+(?:proxima\s+|que viene\s+)?(?:semana|week|semaine|woche|settimana)|(?:semanal|mensual|weekly|monthly)\w*|"
                   + r"(?:est?e|del|al|todo el|por|this|per|ce|diesen|questo)\s+(?:mes|month|mois|monat|mese|ano|year)(?![^\W_]))"
                   + r"|%s(?:\s+\d{1,2})?\s*(?:y|e|o|u|a|al|and|or|to|und|oder|et|ou|au|bis|[-–/+])\s+%s%s" % (_DAY, _DAY_LINK, _DAY))
_HE_SAYS = re.compile(r"(?<![^\W_])(?:hoy es|today is|today's|hoje e|aujourd'hui,? (?:c'est|nous sommes)|heute ist|oggi e)(?![^\W_])[^.;!?\n]*?(?:\d{4}|[.;!?\n]|,|$| (?:y|and|e|et|und) )")


# «los precios de esta semana» y «los pedidos que han llegado hasta hoy» no dicen para qué días es el encargo
_NOT_FOR = re.compile(r"(?<![^\W_])(?:precios?|tarifas?|ofertas?|cartas?|menus?|listas? de precios|prices?|price list|rates?|precos?|prix|tarifs?|preise?n?|preisliste|prezz[io]|listino)(?![^\W_])[^.;!?\n]{0,20}?(?:semana|mes|week|month|semaine|mois|woche|monat|settimana|mese)(?![^\W_])|"
                      r"(?<![^\W_])(?:this week|this month|diese woche)'?s?\s+(?:prices?|rates?|menu)")
_UNTIL_NOW = re.compile(r"(?<![^\W_])(?:hasta|until|till|up to|ate|jusqu'a|bis|fino a)\s+(?:hoy|ahora|today|now|hoje|agora|aujourd'hui|maintenant|heute|jetzt|oggi|adesso)(?![^\W_])")


# «los clientes que hoy pidieron cotización», «lo que llegó ayer»: es cuándo escribieron, no para cuándo es
_LINK_WORDS = r"(?:(?!(?:para|for|pour|fur|per|entreg\w*|deliver\w*)(?![^\W_]))[^\W_]+\s+){0,3}"
_WROTE = r"(?:(?:han|ha|he|hemos) (?:pedido|escrito)|(?:(?:han|ha|he|hemos|have|has|foram|ont|haben|hanno)\s+)?(?:pid(?:io|ieron)|solicit(?:o|aron|ad[oa]s?)|envi(?:o|aron|ad[oa]s?)|mand(?:o|aron|ad[oa]s?)|escrib(?:io|ieron)|lleg(?:o|aron|ad[oa]s?)|recib(?:i|imos|ieron|id[oa]s?)|entr(?:o|aron)|" \
         r"ordered|requested|asked|sent|received|arrived|came in|wrote|pediram|enviaram|mandaram|chegaram|recebemos|demande\w*|envoye\w*|recus?|bestellt|geschickt|erhalten|angefragt|eingegangen|chiesto|mandato|arrivat[ei]|ricevut[ei]|inviato))"
_THEN = "(?:%s|(?:ayer|yesterday|ontem|hier|gestern|ieri)(?![^\\W_]))" % _DAY
_SENT_ON = re.compile(r"(?<![^\W_])(?:%s\s+%s%s(?![^\W_])|%s\s+%s%s(?:\s+(?:y|e|o|and|or|und|et|ou)\s+%s)?)" % (_THEN, _LINK_WORDS, _WROTE, _WROTE, _LINK_WORDS, _THEN, _THEN))


def one_day(said):
    """¿El encargo es de un día concreto, y de uno solo? Con esto se dejan fuera los demás, así que ante la duda, no."""
    t = _NOT_FOR.sub(" ", _HE_SAYS.sub(" ", _SENT_ON.sub(" ", re.sub(r"[ \t]+", " ", fold(said)))))
    t = re.sub(r"(from tomorrow|from today)(?='s)", "for one day tomorrow", t)
    left = _UNTIL_NOW.sub(" ", t)
    t = left if some_day(left) else t
    return some_day(t) and not _DAYS.search(re.sub(r"\s+", " ", t))


def some_day(said):
    """¿Nombra algún día?"""
    t = re.sub(r"\s+", " ", fold(said))
    return bool(_ONE_DAY.search(t) or _portuguese(t) and re.search(r"(?<![^\W_])(?:n?a|d[ae]|para) (?:segunda|terca|quarta|quinta|sexta)(?! \w*(?:vez|folha|parte|coluna))(?![^\W_])", t))


def _portuguese(t):
    """¿Está escrito en portugués? «segunda» es el lunes allí; en español, «la segunda hoja»."""
    return bool(re.search(r"(?<![^\W_])(?:voces?|nao|amanha|obrigad[oa]|feira|paes|hoje|manha|ate|sao|entao|tambem)(?![^\W_])", t))


def due_columns(path):
    """Las columnas de una tabla hecha aquí que dicen para cuándo es cada cosa."""
    return {f["name"] for f in fields((recall(path) or {}).get("fields") or []) if f["type"] == "fecha" and _DELIVERY.search(fold("%s %s" % (f["name"], f["ask"])))}


# «Válido», «Es para mañana», «Otro día», «Para el 29»: de lo que se conteste ahí depende que cuente. «Dudas para mañana» o «Vale de descuento», no
_COUNTS = r"(?:in)?(?:valid[oae]?s?|valable|gultig|vale|aplica|incluir(?:lo)?|include|cuenta|counts?|corresponde\w*|procede|vigente)"
_SMALL_WORDS = r"(?:es|son|e|sao|is|are|it|est|ist|para|for|pour|fur|per|por|del?|do|da|di|du|of|vom|al?|as|el|la|lo|los|las|le|the|den|o|en|on|am|solo|only|si|no|y|or|u|pedidos?|orders?|encargos?|encomenda|commande|bestellung|ordine|entregar?|delivery|correct[oa]?|otros?|otras?|another|other|outros?|autres?|ander\w+|altr[oi]|"\
               r"dias?|days?|jours?|tage?|giorn[oi]|fecha|date|datum|data|\d{1,4}|(?:ene|jan|feb|fev|mar|abr|apr|avr|may|mai|mag|maio|jun|jui|giu|jul|lug|ago|aug|aou|sep|set|oct|out|ott|okt|nov|dic|dec|dez|gen)(?:[a-z]*(?:o|e|er|y|il|t|l|z|re|ry|ril|bre|ber|bro))?)"
_COUNTED = re.compile(r"(?<![^\W_])%s(?![^\W_])" % _COUNTS)
_ASKS_DAY = re.compile(r"(?<![^\W_])(?:es|son|sera|sea|is|are|e|sao|est|sont|ist|sind)\s+(?:(?:un|una|este|el|solo|pedido|order|encargo|entrega|%s)\s+){0,3}(?:para|for|pour|fur|per|del?|of|da|do|di|du|vom|el|the|le|am)(?![^\W_])|"
                       r"(?<![^\W_])(?:is|are|ist)\s+(?:the|this|der|die|das)\s+\w+\s+(?:for|fur)(?![^\W_])|corresponde|(?<![^\W_])se (?:entrega|recoge|prepara)(?![^\W_])|(?:entregar|recoger|preparar)se|"
                       r"(?<![^\W_])(?:(?:es|sera|e|est|ist)\s+(?=%s)|is it (?:for )?(?=%s))" % (_COUNTS, _DAY, _DAY))


def day_flags(path):
    """Las columnas de sí o no de una tabla hecha aquí que contestan si cada cosa es del día del encargo."""
    return {f["name"] for f in flags_in(fields((recall(path) or {}).get("fields") or []))}


def flags_in(fs):
    """Las que contestan si es del día. Con «Válido» (¿ha sido cancelado o modificado?) y «Fecha válida» (¿es para el martes 29?), solo la segunda: la primera
    dice «no» del pedido corregido, que es justo el que vale."""
    got = [f for f in fs if is_flag(f)]
    sure = [f for f in got if names_day(fold(f["name"].replace("_", " "))) or names_day(fold(f["ask"]))]
    return sure or [f for f in got if not re.search(r"(?<!\w)(?:cancel|anul|annul|storn|modific|corrig|correg|correc|korrig|repet|repeat|duplic|dopp|doubl)", fold(f["ask"]))]


def names_day(t):
    return bool(some_day(t) or _DAY_NAMED.search(t) or re.search(r"(?<![^\W_])(?:para|for|pour|fur|per|es|is|del|of)\s+(?:(?:el|the|o|le|den|il|dia|day)\s+){0,2}\d{1,2}(?![\d%:])", t))


_MONTHS_IN = r"(?:ene|jan|feb|fev|mar|abr|apr|avr|may|mai|mag|jun|jui|giu|jul|lug|ago|aug|aou|sep|set|oct|out|ott|okt|nov|dic|dec|dez|gen)"
# a qué día va un «para»: «para (el) martes», «para el 29», «para 29 de diciembre», «para entregar mañana», «para la producción de mañana»; «para 10 personas», no
_TO_A_DAY = re.compile(r"(?:(?:entreg|recog|prepar|retir|despach|deliver|pick)\w*\s+(?:up\s+|it\s+)?)?(?:(?:el|la|los|las|the)\s+[a-z]+\s+(?:del?|of)\s+(?:el\s+)?)?(?:(?:el|la|the|le|den|il|o|a|otr[oa]s?|another|other|ander\w+|autre|altro|outro|este|esta|this|ese|that|mismo|proximo|next|dia|day|tag|jour|giorno)\s+){0,3}"
                        r"(?:%s|(?:dias?|days?|fecha|date|datum|tag|jour|giorno|data)(?![^\W_]| del? (?:l[oa]s? )?(?:madre|padre|nin|amor|muert|mujer|trabaj|maestr|amig|reyes|boda|fiesta|cumple|event))|(?:(?<=el )|(?<=dia )|(?<=day )|(?<=the )|(?<=den )|(?<=le )|(?<=il ))\d|"
                        r"\d[\d/.-]*(?![\d/.-])(?:(?:st|nd|rd|th)?\s*(?:$|[?,;:.)])|\s+(?:(?:de|of)\s+)?%s))" % (_DAY, _MONTHS_IN))      # («para 10 o más personas», «para 10 pax», no)
_AIMS = re.compile(r"(?<![^\W_])(?:para|for|pour|fur|per)\s+")


_IS_FOR = re.compile(r"(?<![^\W_])(?:es|son|sera|is|are|e|sao|est|sont|ist|sind)\s+(?:para|for|pour|fur|per|del?|of|vom|von|du|da|do|di)\s+")


def other_aim(ask, by_name=False):
    """«¿Es para regalo el pedido de mañana?», «¿es para recoger en tienda?», «¿la reserva es para 10 personas?»: dice para qué es, no para cuándo.
    Manda lo que va detrás de «es para / es de». by_name: la columna se llama como el día («Para mañana»: «¿lo necesita mañana para su evento?»)."""
    first, aims = _IS_FOR.search(ask), [bool(_TO_A_DAY.match(ask, m.end())) for m in _AIMS.finditer(ask)]
    if first:
        return not _TO_A_DAY.match(ask, first.end()) and not (by_name and any(aims))
    return bool(aims) and not any(aims) and not by_name and not _COUNTED.search(ask)


def is_flag(f):
    """¿Esta columna contesta si es del día del encargo? Por el nombre entero, o por la pregunta: «¿lleva tarta el pedido de mañana?» nombra el día y no es eso."""
    if f["type"] not in ("si_no", "texto"):
        return False
    name, ask = fold(f["name"].replace("_", " ")), fold(f["ask"]).split("?")[0]
    rest = re.sub(r"(?<![^\W_])(?:%s|%s|%s)(?![^\W_])" % (_DAY[:_DAY.rindex("(?!")], _COUNTS, _SMALL_WORDS), " ", name)
    if other_aim(ask, names_day(name) and not re.search(r"[^\W_]", rest)):
        return False
    if re.search(r"[^\W_]", rest) or names_day(name):
        return names_day(name) and not re.search(r"[^\W_]", rest) or names_day(ask) and bool(_ASKS_DAY.search(ask))
    alone = re.sub(r"(?<![^\W_])(?:%s|%s|%s)(?![^\W_])" % (_DAY[:_DAY.rindex("(?!")], _COUNTS, _SMALL_WORDS), " ", ask)      # «¿Es válido el pedido?», sí; «¿Aplica el IVA reducido?» o «¿Está firmado?», no
    return names_day(ask) and bool(_ASKS_DAY.search(ask)) or bool(re.search(r"(?<![^\W_])%s(?![^\W_])" % _COUNTS, ask)) and not re.search(r"[^\W_]", alone)


_OTHER_WAY = re.compile(r"(?<![^\W_])(?:otr[oa]s?|distint[oa]s?|diferentes?|other|another|different|outr[oa]s?|autres?|ander\w*|altr[oaie]|divers[oa]?|no|not|nicht|pas|non|nao|antes|despues|before|after|hasta|until)(?![^\W_])|別|其他|不")


def straight(f):
    """¿Un «no» quiere decir, seguro, que no es del día? «¿Es para el 29?», sí; «¿es para otro día?» se contesta al revés; «¿es de hoy?» es cuándo se pidió, y de
    «¿la factura es del 28?» o «¿es para regalo el de mañana?» la fecha de entrega no dice nada."""
    ask = fold(f.get("ask") or "").split("?")[0]
    return is_flag(dict(f, type="si_no")) and only_day(ask) and bool(re.search(r"(?<![^\W_])(?:para|for|pour|fur|per|entreg\w*|deliver\w*)(?![^\W_])", ask)) and asks_yes_no(f.get("ask") or "") and names_day(ask) and not _OTHER_WAY.search("%s %s" % (fold(f["name"].replace("_", " ")), ask))


def flagged(fs, rows):
    """(columna, lo que contestan casi todos, [archivos de los demás]) con la columna de sí o no que dice si es del día del encargo, o None."""
    said = lambda f: [(n, ((r.get("data") or {}).get(f["key"]) or {}).get("v")) for n, r in rows]
    f = [f for f in flags_in(fs) if all(v in (None, "") or yes_no(v) for _, v in said(f))]
    got = [(n, yes_no(v)) for n, v in said(f[0]) if v not in (None, "")] if len(f) == 1 else []
    out = [n for n, v in got if v == "no"]
    if f and len(f) == 1 and straight(f[0]) and out and len(out) <= 0.5 * len(rows):      # (aunque los demás no contesten: un «no» ya lo dice)
        return f[0], tr("sí"), out
    top = max(("sí", "no"), key=[v for _, v in got].count)
    rest = [n for n, v in got if v != top]
    return (f[0], tr(top), rest) if len(got) > 2 and rest and len(rest) <= 0.4 * len(got) else None


_ENDS = re.compile(r"venc|expir|caduc|scaden|echeanc|fallig|ablauf|\bfin\b|final|termin(?:a|o|acion)\b|\bend\b|\bende\b|\bdue\b")


_VAGUE = re.compile(r"(?:la )?(?:fecha|date|data|datum|dia|day)|.*(?:日付|日期|inici|comienz|empie?z|start|begin|debut|contrat|contract|vertrag|document|vigen|factur|invoice).*")


def other_days(fs, rows):
    """(columna, el día de casi todos, [(archivo, día)] de los que son para otro) o None."""
    f = [f for f in fs if f["type"] == "fecha" and not _WHEN_SENT.search(fold(f["name"]))]
    f = [x for x in f if x["name"] == tr("Para cuándo")] or [x for x in f if for_when(x) and not made_on(x) and (_DELIVERY.search(fold("%s %s" % (x["name"], x["ask"]))) or not _VAGUE.fullmatch(fold(spaced(x["name"])).strip()) or not any(_ENDS.search(fold("%s %s" % (y["name"], y["ask"]))) for y in f))] or [x for x in f if len(f) == 1 and made_on(x) and not _NOT_THE_DAY.search(fold(x["name"] + " " + x["ask"]))]
    got = [(n, ((r.get("data") or {}).get(f[0]["key"]) or {}).get("v")) for n, r in rows] if len(f) == 1 else []
    got = [(n, v) for n, v in got if re.fullmatch(r"\d{4}-\d\d-\d\d", str(v))]
    days = [v for _, v in got]
    top = max(set(days), key=days.count) if days else ""
    rest = [(n, v) for n, v in got if v != top]
    return (f[0], top, rest) if len(got) > 2 and rest and days.count(top) >= 0.6 * len(got) else None


def _columns(raw):
    """Los datos de cada renglón: [{name, key, type, options_from}]. El modelo los manda como objetos o como «Cantidad (número)»."""
    out = []
    for c in [raw] if isinstance(raw, (str, dict)) else raw or []:
        if not isinstance(c, dict):
            m = re.match(r"([^(:]+)[(:]?\s*([^)]*)", str(c))
            c = {"name": m.group(1), "type": m.group(2)} if m else {}
        name = spaced(c.get("name") or c.get("nombre"))[:40]
        key = re.sub(r"[^a-z0-9]+", "_", fold(name)).strip("_") or "col_%d" % (len(out) + 1)
        if not name or key in ("cita", *[x["key"] for x in out]):
            continue
        t = _type(c.get("type") or c.get("tipo") or "", name)
        if not c.get("type") and re.match(r"(cantidad|unidades|cant|quantity|qty|units|quantidade|quantite|menge|quantita)\b", fold(name)):
            t = "numero"
        out.append({"name": name, "key": key, "type": t if t in ("fecha", "numero") else "texto", "options_from": str(c.get("options_from") or "").strip()})
        if c.get("loose"):
            out[-1]["loose"] = True
    # «Cantidades (texto)» junto al producto: como texto no se suma, ni se ve que un pedido corrige a otro, y se contaban los dos (panadería, 1-1-2027)
    # (loose: «2 kg» y «media docena» se quedan como están; en número, 2 kg y 500 g sumarían 502)
    if any(_ITEM.fullmatch(fold(c["name"])) for c in out) and not any(c["type"] == "numero" and _QTY.fullmatch(fold(c["name"])) for c in out):
        for c in out:
            if c["type"] == "texto" and not c["options_from"] and is_amount(c["name"]) and not _QTY_AND_UNIT.search(fold(c["name"])):
                c.update(type="numero", loose=True)
    return out[:12]


def options(path, name, same=False):
    """Los nombres buenos de una lista (productos, clientes…) para una columna: los de la que se llama igual o, si no hay, la primera de textos sin
    repetir. same: solo vale la que se llama igual (la busca Jayth por su cuenta: no puede ser cualquiera)."""
    from . import tablas as TB
    best = None
    for _, rows in TB.grids(path):
        heads, body, _ = TB.table_of(rows)
        for k, h in enumerate(heads):
            vals = [r[k].strip() for r in body if isinstance(r[k], str) and r[k].strip()]
            if len(vals) < 2 or len(vals) < 0.8 * len(body) or len({fold(v) for v in vals}) < len(vals):
                continue
            a, b = fold(spaced(h)), fold(spaced(name))
            if same and not TB.plural(a, b) and not (re.fullmatch(_THINGS, a) and re.fullmatch(_THINGS, b)):      # («Artículo» en su lista y «Producto» aquí)
                continue
            score = 2 if a and (a == b or a.startswith(b[:5]) or b.startswith(a[:5])) else 1 if best is None else 0
            if best is None or score > best[0]:
                best = (score, vals)
    if best is None:
        raise ValueError("En %s no hay ninguna columna con nombres sin repetir para usarla como lista." % os.path.basename(path))
    if len(best[1]) > 400:                                      # atar la respuesta a miles de nombres dejaría al motor pensando
        raise ValueError("%s tiene %d nombres: son demasiados para options_from (hasta 400). Quítalo y cruza después con query_tables." % (os.path.basename(path), len(best[1])))
    return best[1]


def schema(fs):
    """Esquema de la respuesta: el motor local obliga a cumplirlo. La cita va primero: buscarla antes de contestar ayuda."""
    quote = {"type": "string", "maxLength": 90}            # basta para encontrar la frase, que luego se copia entera del documento
    val = {"texto": {"type": "string", "maxLength": 400}, "fecha": {"type": "string", "maxLength": 80}, "numero": {"type": ["number", "null"]},
           "si_no": {"type": "string", "enum": ["sí", "no", NONE]}}
    props = {}
    for f in fs:
        one = {"type": "object", "properties": {"cita": quote, "valor": {"type": "string", "maxLength": 90} if f["type"] == "lista" else val.get(f["type"], val["texto"])}, "required": ["cita", "valor"], "additionalProperties": False}
        if f["type"] == "filas":
            cols = {c["key"]: {"type": "string", "enum": c["options"] + [OTHER]} if c.get("options") else {"type": "string", "maxLength": 90} if c["type"] == "texto" else {"type": "string", "maxLength": 40} if c.get("loose") else val[c["type"]] for c in f["columns"]}
            one = {"type": "object", "properties": dict({"cita": quote}, **cols), "required": ["cita"] + list(cols), "additionalProperties": False}
        props[f["key"]] = {"type": "array", "items": one, "maxItems": MANY_ITEMS if f["type"] == "lista" else MANY_ROWS} if f["type"] in ("lista", "filas") else one
    return {"type": "object", "properties": props, "required": [f["key"] for f in fs], "additionalProperties": False}


_HOW = {"texto": "texto corto", "fecha": "fecha", "numero": "número", "si_no": "sí, no o no consta", "lista": "lista: recorre el documento punto por punto y pon todos los que haya, uno por elemento, cada uno con su cita y en «valor» de qué se trata en 2 a 8 palabras; vacía si no hay",
        "filas": "un elemento por renglón, todos los que haya sin saltarse ninguno; vacía si no hay. En «cita», las palabras del documento que piden ese renglón, por ejemplo «45 pandebonos»"}


# Qué hace peligrosa una cláusula: sin esto, un modelo pequeño señala la primera que le suena y se deja las que de verdad hacen daño.
_RISK = re.compile(r"(claus|condicion|clause|termo|terms?\b|condizion|klausel)[^|]*(peligro|riesg|abusiv|desfavor|danger|risk|unfair|perig|risc|rischi|pericol|dangere|risq|gefahr|risik)"
                   r"|(peligro|riesg|abusiv|desfavor|danger|risky|unfair|perig|risc|pericol|risq|gefahr|risik)[^|]*(claus|condicion|clause|termo|terms?\b|condizion|klausel)")
_RISKS = ("las que solo cargan o castigan a quien pregunta, o dejan a la otra parte hacer lo que quiera: penas o multas altas, subir el precio sin acuerdo, exclusividad o no poder contratar con otros, "
          "que la otra parte pueda terminar cuando quiera, que no responda por daños, permanencia mínima, ceder el contrato sin permiso. No pongas las corrientes que valen igual para las dos partes "
          "(garantías, confidencialidad, intereses de mora legales, pena recíproca moderada)")


def own_party(texts):
    """El nombre de empresa que figura en todos los documentos: la de quien pregunta. '' si no hay uno solo (o son pocos documentos)."""
    common, seen, n = None, {}, 0
    for t in texts:
        got = set()
        for m in _FIRM.finditer(re.sub(r"\s+", " ", t)):
            name = re.sub(r"^(?:(?:El|La|Los|Las|The|De|Del|Entre|Y)\s+)+", "", m.group(0)).strip()
            k = re.sub(r"[^a-z0-9]+", " ", fold(name)).strip()
            got.add(k)
            seen.setdefault(k, name)
        if not got:                                             # una página escaneada aún sin leer, una carta sin membrete: no dice nada
            continue
        n += 1
        common = got if common is None else common & got
        if not common:
            return ""
    return seen[next(iter(common))] if n >= 3 and len(common) == 1 else ""


_FORM = (r"(?:S\.\s?A\.\s?S\.?|SAS\b|S\.\s?A\.(?:\s+de\s+C\.\s?V\.)?|S\.\s?R\.\s?L\.?|S\.\s?p\.\s?A\.?|S\.\s?L\.(?:\s?U\.)?|SARL\b|E\.\s?I\.\s?R\.\s?L\.?|L(?:TDA|tda|TD|td)\b\.?|Lda\b\.?|GmbH\b|AG\b|I(?:nc|NC)\b\.?|LLC\b)")  # la forma legal: S.A.S., Ltda., GmbH…
_FIRM = re.compile(r"(?:[A-ZÁÉÍÓÚÑÜÇ][\w&'’-]*\s+(?:(?:de|del|la|las|los|el|y|e|do|da|dos|of|and|und|et|di|&)\s+)*){1,7}" + _FORM)


def listed(fs):
    """Los nombres de las listas, escritos en la petición: sin verlos, el modelo solo puede adivinar cuál es el de cada cosa."""
    return "".join("\nNombres de la lista de «%s»: %s.\n" % (c["key"], "; ".join(re.sub(r"\s+", " ", o)[:90] for o in c["options"]))
                   for f in fs for c in f.get("columns") or [] if c.get("options"))


def system(fs, extra="", own=""):
    return ("Revisas documentos y sacas de cada uno los mismos datos. Contestas solo con un objeto JSON en una sola línea, sin espacios de más ni nada alrededor.\n"
            "- Usa solo lo que dice el documento. Si un dato no está, valor «%s» (o null si es un número) y cita vacía: no supongas.\n"
            "- cita: copia exacta de 4 a 9 palabras seguidas del documento, del sitio donde se lee ese dato.\n"
            "- Lee hasta el final: un otrosí, un anexo o una nota posterior cambia lo anterior, y vale lo último.\n"
            "- Fechas: AAAA-MM-DD. Si hay que calcularla, no hagas la cuenta: escribe la operación, por ejemplo «2025-03-01 + 12 meses» "
            "o «2025-03-01 + 12 meses - 60 días».\n"
            "- La fecha en que se escribió un mensaje o un correo no es la de lo que pide: si no dice para cuándo, no consta. «Mañana» o «el viernes» se cuentan desde ella, "
            "y un día sin año es el más cercano.\n"
            "- Números: solo la cifra, sin símbolos ni puntos de miles.\n%s\nDatos:\n%s"
            % (NONE, ("\nQué necesita el usuario: %s\n" % extra.strip()[:2000] if (extra or "").strip() else "")
               + ("\n«%s» figura en todos los documentos: es la empresa de quien pregunta. La otra parte es siempre la distinta de ella.\n" % own if own else ""),
               "\n".join("- %s (%s%s)%s" % (f["key"], _HOW[f["type"]], ". Cada uno con " + ", ".join("%s (%s)" % (c["key"], "el nombre de la lista que sea lo mismo, o «%s»" % OTHER if c.get("options") else "la cifra; con su medida si la lleva, «2 kg»" if c.get("loose") else _HOW[c["type"]])
                                                                                                    for c in f["columns"]) if f["type"] == "filas" else "", ": " + (f["ask"] or f["name"]) + (". Cuentan " + _RISKS if f["type"] in ("lista", "texto") and _RISK.search(
                   fold(f["name"] + " " + f["ask"])) else "")) for f in fs) + listed(fs)))


# ---------------------------------------------------------------- comprobar sin IA
# «+ 12 meses», «más 1 año y 6 meses», «+ zwölf Monate», «− 60 days»: con signo y en cualquiera de los idiomas
_SIGNS = r"(?:[+\-−–]|(?<![^\W_])(?:mas|menos|plus|minus|moins|mais|piu|meno|less)(?![^\W_]))"


def add_months(d, n):
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return datetime.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


_THE_MONTH = r"([a-z]+)\.?(?:\s+(?:del?|of|di|du|do)(?:\s+(?:ano|year))?|,)?\s+(\d{4})\b"
_FORMS = [re.compile(x) for x in (
    r"(?<!\d)(?P<y>\d{4})[-/.](?P<m>\d{1,2})[-/.](?P<d>\d{1,2})(?!\d)", r"(?P<y>\d{4})\s*年\s*(?P<m>\d{1,2})\s*月\s*(?P<d>\d{1,2})\s*[日号]",
    r"(?<![\d/.-])(?P<a>\d{1,2})(?P<s>[-/.])(?P<b>\d{1,2})(?P=s)(?P<y>\d{4})(?!\d)",
    # «5 de agosto de 2024», «quince (15) de marzo de 2027», «1.º de mayo de 2026», «1er janvier 2026», «a los (3) días del mes de julio de 2026»
    r"(?<!\d)(?P<d>\d{1,2})\)?(?:\s?(?:\.?[ºª°]|\.|(?:er|ro|do|o|st|nd|rd|th|e)(?![^\W_])))?(?:\s+(?:dias?\s+del\s+mes\s+)?(?:de|of|di|du))?\s+" + _THE_MONTH.replace("([a-z]+)", "(?P<n>[a-z]+)").replace(r"(\d{4})", r"(?P<y>\d{4})"),
    r"(?<![^\W_])(?P<n>[a-z]+)\s+(?P<d>\d{1,2})(?:st|nd|rd|th)?,?\s+(?P<y>\d{4})(?!\d)",
    r"(?<![\d/])(?P<a>\d{1,2})(?P<s>/)(?P<b>\d{1,2})/(?P<y>\d\d)(?![\d/])",
    r"(?<![\d/.-])(?P<d>\d{1,2})[-/](?P<n>[a-z]{3,10})\.?[-/](?P<y>\d{4}|\d\d)(?!\d)")]


def _written(s, us=False):
    """[(sitio, fin, fecha, ¿puede ser otra si el mes va delante?)] de las fechas escritas en un texto. us: con barras, el mes va delante."""
    s, out = fold(s), []
    for i, rx in enumerate(_FORMS):
        for m in rx.finditer(s):
            g, either = m.groupdict(), False
            if g.get("n") and g["n"] not in MONTHS or any(m.start() < b and a < m.end() for a, b, _, _ in out):
                continue
            y = int(g["y"]) + (0 if len(g["y"]) == 4 else 2000)
            if g.get("a"):
                d, mo = int(g["a"]), int(g["b"])
                either = d <= 12 and mo <= 12 and d != mo and g["s"] != "."
                if mo > 12 or us and d <= 12 and g["s"] != ".":
                    d, mo = mo, d
            else:
                d, mo = int(g["d"]), MONTHS[g["n"]] if g.get("n") else int(g["m"])
            try:
                out.append((m.start(), m.end(), datetime.date(y, mo, d), either))
            except ValueError:
                pass
    return sorted(out, key=lambda x: x[0])


def one_date(s, us=False):
    """Una fecha escrita de cualquier forma usual, o None."""
    got = _written(s, us)
    return got[0][2] if got else None


def when(v, us=False):
    """(fecha o None, ¿hubo que calcularla?, [fecha de partida, cantidades]) de «2025-03-01 + 12 meses - 60 días». Si en la cuenta hay algo que no se
    entiende («+ 30 días hábiles»), None: callarlo daba por buena la fecha de partida."""
    s = re.sub(r"\s+", " ", fold(v))
    got = _written(s, us)
    if not got:
        return None, False, []
    a, b, d, _ = got[0]
    start, used, rest, ops = d, [d], s[b:], []
    m = re.match(r"\W*?\s*(?=%s\s*[^\W_])" % _SIGNS, rest)
    if not m:
        return (None, False, []) if spans(rest) or _BUSINESS.search(rest) else (d, False, used)
    rest, sign = rest[m.end():], 0
    while rest.strip(" .;,()"):
        m = re.match(r"\s*(%s)?\s*(?:(?:y|e|and|et|und|,)\s+)?(?=[^\W_])" % _SIGNS, rest)
        sign = (-1 if re.match(r"[-−–]|men|min|moi|les", m.group(1)) else 1) if m and m.group(1) else sign
        one = _SPAN.match(rest, m.end()) if m and sign else None
        got = one and _span(one)
        if not got:
            return None, False, []
        ops.append((sign * got[0], got[1]))
        used.append(got[0])
        rest = re.sub(r"^\s*(?:de )?(?:calendario|corridos|naturales|calendar)(?![^\W_])", "", rest[one.end():])
    try:
        for n, kind in ops:
            d = shift(d, n, kind)
    except (ValueError, OverflowError):
        return None, False, []
    return d, True, used


# Plazos escritos dentro de una frase: «seis (6) meses», «30 días», «two years». La cuenta la hace Jayth, no el modelo.
_NUMS = {w: n for n, ws in {1: "un uno una one a um uma ein eine einem einen", 2: "dos two dois duas deux zwei due", 3: "tres three trois drei tre", 4: "cuatro four quatro quatre vier quattro",
                            5: "cinco five cinq funf cinque", 6: "seis six sechs sei", 7: "siete seven sete sept sieben sette", 8: "ocho eight oito huit acht otto", 9: "nueve nine nove neuf neun",
                            10: "diez ten dez dix zehn dieci", 12: "doce twelve doze douze zwolf dodici", 15: "quince fifteen quinze funfzehn quindici", 18: "dieciocho eighteen dezoito achtzehn diciotto",
                            20: "veinte twenty vinte vingt zwanzig venti", 24: "veinticuatro vierundzwanzig ventiquattro", 30: "treinta thirty trinta trente dreissig trenta", 36: "sechsunddreissig trentasei",
                            45: "quarantacinque", 60: "sesenta sixty sessenta soixante sechzig sessanta", 90: "noventa ninety neunzig novanta"}.items() for w in ws.split()}
_SPAN = re.compile(r"(?:\b(\d{1,4})\)?|\b([a-z]+))\s+(?:calendario |corridos |natural(?:es)? )?(dias?|days?|jours?|tagen?|tage?|giorni|giorno|semanas?|weeks?|semaines?|wochen?|settiman[ae]|"
                   r"mes(?:es)?|months?|mois|monat(?:en?)?|mes[ei]|anos?|years?|ans?|annees?|jahr(?:en?)?|ann[io])\b(?!\s+(?:habiles|laborables|uteis|ouvres|ouvrables|lavorativi))")
_NOTICE = re.compile(r"antel|anticip|anteced|preavis|aviso previo|previo aviso|antes de|\bnotice\b|\bprior\b|\bbefore\b|in advance|\bavant\b|\bvor\b|kundigungsfrist|\bprima d")
_FROM = re.compile(r"partir de|desde|contad|contar|inici|empez|comienz|\bfrom\b|start|commenc|\bsince\b|beginn|\bab d|\bcompter\b|debut|decorr|decorrenza|\bdal(?:la)?\b")
_BUSINESS = re.compile(r"(?:dias?|jours?|giorni)\s+(?:habiles|laborables|uteis|ouvres|ouvrables|lavorativi)|(?:business|working) days?|(?:werk|arbeits)tagen?")
_RENEW = re.compile(r"renov|renuev|prorrog|renew|extension|verlanger|rinnov|reconduc")
_END = re.compile(r"\bfin(?:al|aliza|alizacion)?\b|termin|\bvenc|expir|\bend\b|\bends\b|cierre|\bhasta\b|echeance|\bfine\b|scaden|ablauf|\bende\b|enddatum")


def spans(s):
    """Los plazos escritos en una frase: [(cantidad, 'd'|'s'|'m'|'a')], sin repetir y sin los de días hábiles."""
    got = [_span(m) for m in _SPAN.finditer(re.sub(r"\s+", " ", fold(s)))]
    return list(dict.fromkeys(x for x in got if x))


def _span(m):
    n, u = int(m.group(1)) if m.group(1) else _NUMS.get(m.group(2)), m.group(3)
    return (n, "s" if u.startswith(("sem", "wee", "woc", "set")) else "a" if u.startswith(("an", "yea", "jah")) else "m" if u.startswith("m") else "d") if n else None


def shift(d, n, kind):
    return add_months(d, n) if kind == "m" else add_months(d, 12 * n) if kind == "a" else d + datetime.timedelta(days=n * (7 if kind == "s" else 1))


def dates_in(s, us=False):
    """Las fechas escritas en un texto, sin repetir y en orden."""
    return list(dict.fromkeys(d for _, _, d, _ in _written(s, us)))


# Días dichos sin el año, que es como se piden las cosas: «mañana martes 29», «el viernes», «30 de diciembre», «12/30»
_WEEKDAY = {w: i for i, ws in enumerate(("lunes monday segunda lundi montag lunedi", "martes tuesday terca mardi dienstag martedi", "miercoles wednesday quarta mercredi mittwoch mercoledi",
                                         "jueves thursday quinta jeudi donnerstag giovedi", "viernes friday sexta vendredi freitag venerdi", "sabado saturday samedi samstag sabato",
                                         "domingo sunday dimanche sonntag domenica")) for w in ws.split()}
_ORDINAL = ("segunda", "terca", "quarta", "quinta", "sexta")      # (días en portugués; en español, otra cosa)
_SHORT_DAY = {w: i for i, ws in enumerate(("lun mon", "mar tue tues", "mie wed mer", "jue thu thur thurs jeu", "vie fri ven", "sab sat sam", "dom sun dim")) for w in ws.split()}      # (solo con su número: «mar 29»)
_DAY_ALONE = re.compile(r"(?<![^\W_])(?:el|al|dia|manana|the|tomorrow|le|jour|demain|il|giorno|domani|am|den|morgen|amanha)\s+(\d{1,2})(?:st|nd|rd|th|er|[.]?[ºª°])?(?!\d|[:/.,]\d|\s?%|\s?(?:am|pm|[ap]\.|h(?![^\W_])))")
_SOON = [(re.compile(x), n) for x, n in (
    (r"(?<![^\W_])(?:hoy|today|hoje|aujourd'hui|heute|oggi)(?![^\W_])|今日|今天|本日", 0),
    (r"(?<![^\W_])(?<!la )(?<!esta )(?<!cada )(?<!una )(?<!pasado )(?<!after )(?<!depois de )(?<!apres-)(?<!guten )(?<!am )(?<!jeden )(?:manana|tomorrow|amanha|demain|domani|morgen)(?![^\W_])|明日|明天", 1),
    (r"(?<![^\W_])(?:pasado manana|(?:the )?day after tomorrow|depois de amanha|apres-demain|ubermorgen|dopodomani)(?![^\W_])|明後日|后天", 2))]


def near_days(s, ref, told=False, us=None):
    """Los días que dice una frase sin poner el año, contados desde ref. told: ref es cuándo se escribió, y entonces «mañana» o «el viernes» se sabe cuál es.
    us: en «2/1», ¿va delante el mes? (None: valen las dos)."""
    t, out = re.sub(r"\s+", " ", fold(s)), set()

    def on(mo, d):
        got = []
        for y in (ref.year, ref.year + 1, ref.year - 1):
            try:
                got.append(datetime.date(y, mo, d))
            except ValueError:
                pass
        if got:
            out.add(min(got, key=lambda x: abs((x - ref).days)))
    for m in re.finditer(r"(?<![\d/.,-])(\d{1,2})\)?(?:\s?(?:\.?[ºª°]|\.|(?:er|ro|st|nd|rd|th)(?![^\W_])))?\s+(?:(?:de|of|di|du)\s+)?([a-z]+)", t):
        if m.group(2) in MONTHS:
            on(MONTHS[m.group(2)], int(m.group(1)))
    for m in re.finditer(r"(?<![^\W_])([a-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?!\d|:\d)", t):
        if m.group(1) in MONTHS:
            on(MONTHS[m.group(1)], int(m.group(2)))
        w = _WEEKDAY.get(m.group(1), _SHORT_DAY.get(m.group(1)))
        if w is not None:
            got = {d for d in (ref + datetime.timedelta(days=n) for n in range(-3, 46)) if d.day == int(m.group(2)) and d.weekday() == w}
            out |= got or ({ref + datetime.timedelta(days=(w - ref.weekday() - 1) % 7 + 1)} if told and m.group(1) in _WEEKDAY and m.group(1) not in _ORDINAL else set())     # «el viernes 3 panes»
    for m in re.finditer(r"(?<![\d/.,-])(\d{1,2})/(\d{1,2})(?![\d/])", t):
        a, b = int(m.group(1)), int(m.group(2))
        for mo, d in {(b, a), (a, b)} if us is None else [(b, a)] if b <= 12 and (a > 12 or not us) else [(a, b)]:
            if 1 <= mo <= 12:
                on(mo, d)
    for m in re.finditer(r"(\d{1,2})\s*月\s*(\d{1,2})\s*[日号]", t):
        if 1 <= int(m.group(1)) <= 12:
            on(int(m.group(1)), int(m.group(2)))
    for m in _DAY_ALONE.finditer(t):
        after = re.match(r"\s+(?:(?:de|of|di|du)\s+)?([a-z]+)", t[m.end():])
        if after and after.group(1) in MONTHS or told and _SOON[1][0].match(m.group(0)):      # «mañana 29» ya se sabe qué día es; en «mañana 12 panes» el 12 no es un día
            continue
        out |= set([d for d in (ref + datetime.timedelta(days=n) for n in range(32)) if d.day == int(m.group(1))][:1])
    if told:
        out |= {ref + datetime.timedelta(days=n) for rx, n in _SOON if rx.search(t)}
        out |= {ref + datetime.timedelta(days=(_WEEKDAY[m.group(1)] - ref.weekday() - 1) % 7 + 1) for m in re.finditer(r"(?<![^\W_])(%s)(?![^\W_]|,? \d)" % "|".join(_WEEKDAY), t)
                if m.group(1) not in _ORDINAL or t.startswith("-feira", m.end()) or _portuguese(t)}
    return out


def reckon(s, end=None, us=False):
    """(fecha, cómo sale) que se deduce de una sola frase: «seis (6) meses, contados a partir del 14 de julio de 2026» o, sabiendo cuándo
    termina, «con una anticipación no inferior a treinta (30) días». None si la frase no lo deja claro."""
    apart = [x for x in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ¿¡«\"])", s) if spans(x)]      # si la cita trae varias frases, cuenta la que dice este plazo
    if len(apart) > 1:
        apart = [x for x in apart if _NOTICE.search(fold(x))] if end else [x for x in apart if dates_in(x, us) and _FROM.search(fold(x))]
    s = apart[0] if len(apart) == 1 and (dates_in(apart[0], us) or end) else s
    t, ds, ps = fold(s), dates_in(s, us), spans(s)
    if len(ps) != 1 or _BUSINESS.search(t):
        return None
    (n, kind), names = ps[0], {"d": tr("días"), "s": tr("semanas"), "m": tr("meses"), "a": tr("años")}
    try:
        if _NOTICE.search(t):
            base = ds[0] if len(ds) == 1 else None if ds else end
            return (shift(base, -n, kind), "%s − %d %s" % (base.isoformat(), n, names[kind])) if base else None
        if len(ds) == 1 and _FROM.search(t):
            return shift(ds[0], n, kind), "%s + %d %s" % (ds[0].isoformat(), n, names[kind])
    except (ValueError, OverflowError):
        pass
    return None


_CJK = "\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff"
_WORD = re.compile(r"[%s]|[^\W_%s]+" % (_CJK, _CJK))           # en chino y japonés no hay espacios: cada signo es una palabra


def initials(t):
    """Las siglas, sin sus puntos: «Aceros S.A. de C.V.» y «Aceros SA de CV» son la misma empresa."""
    return re.sub(r"(?<![^\W_])(?:[^\W\d_]\.\s?)+(?:[^\W\d_](?![^\W_])\.?)?", lambda m: re.sub(r"[.\s]", "", m.group(0)) + " ", t)


def _flat(s):
    """Las palabras de un texto, separadas por un espacio y con uno a cada lado, para buscar un nombre dentro de otro."""
    return " %s " % " ".join(_WORD.findall(fold(s)))


_COUNT = {}
for _names in ("un uno una dos tres cuatro cinco seis siete ocho nueve diez once doce", "a an one two three four five six seven eight nine ten eleven twelve", "um uma dois duas tres quatro cinco seis sete oito nove dez onze doze",
               "un une deux trois quatre cinq six sept huit neuf dix onze douze", "ein eine einen zwei drei vier funf sechs sieben acht neun zehn elf zwolf", "un uno una due tre quattro cinque sei sette otto nove dieci undici dodici"):
    _n = 0
    for _w in _names.split():
        _n += _w not in ("uno", "una", "an", "one", "uma", "duas", "une", "eine", "einen")
        _COUNT[_w] = _n
_COUNT.update({w: 12 for w in ("docena", "docenas", "dozen", "duzia", "duzias", "douzaine", "douzaines", "dutzend", "dozzina", "dozzine")})


class Doc:
    """El texto de un documento, preparado para buscar citas aunque cambien los espacios, los acentos o alguna letra."""

    def __init__(self, text):
        self.text = text
        self.spans = [m.span() for m in _WORD.finditer(text)]
        self.words = [fold(text[a:b]) for a, b in self.spans]
        self.at = {}
        for i, w in enumerate(self.words):
            self.at.setdefault(w, []).append(i)
        self._furniture, self._numbers, self._figs = None, None, None
        self.sure = True                                        # ¿near es de verdad el día de hoy?
        self.dates, self.near = None, None                      # near: una fecha de la petición, por si el documento no trae ninguna
        # con barras, ¿va delante el mes (12/31/2024)? Lo dicen las demás fechas del documento; si ninguna lo aclara, solo se duda si está en inglés
        ab = [(int(m.group(1)), int(m.group(3))) for m in re.finditer(r"(?<![\d/.-])(\d{1,2})([-/])(\d{1,2})\2\d{4}(?!\d)", text)]
        self.us = any(b > 12 for _, b in ab) and not any(a > 12 for a, _ in ab)
        self.unsure = bool(ab) and all(a <= 12 and b <= 12 for a, b in ab) and len(re.findall(r"(?<![^\W_])(?:the|of|and)(?![^\W_])", text[:20_000], re.I)) > 5

    def locate(self, quote, about=""):
        """(inicio, fin) en palabras del trozo que mejor encaja con la cita, o None si no está en el documento. Si está en varios sitios
        («EL CONTRATANTE pagará a EL CONTRATISTA» sale en el precio y en la multa), vale aquel cuya frase habla de `about`."""
        q = [fold(w) for w in _WORD.findall(quote or "")]
        n = len(q)
        if n < 2:                                               # una palabra suelta no demuestra nada (salvo que sea única)
            hit = self.at.get(q[0], []) if q else []
            if 1 < len(hit) <= 4 and len(q[0]) > 2 and len(self.words) <= 400 and fold(about).startswith(q[0]) and all(self.text[self.spans[i][0]].isupper() for i in hit):
                return hit[0], hit[0] + 1                       # «Yuli», que abre el mensaje y lo firma: es su nombre
            return (hit[0], hit[0] + 1) if len(hit) == 1 and len(q[0]) > 3 else None
        best, where, tried, same = 0.0, None, set(), []
        for off, w in sorted(enumerate(q), key=lambda x: len(self.at.get(x[1], ())) or 10 ** 9)[:4]:       # por las más raras
            for i in self.at.get(w, ())[:300]:
                a = max(0, i - off)
                if a in tried:
                    continue
                tried.add(a)
                part = self.words[a:a + n]
                if part == q:
                    same.append((a, a + n))
                    continue
                if same:
                    continue
                r = difflib.SequenceMatcher(None, " ".join(q), " ".join(part), autojunk=False).ratio()
                if r > best:
                    best, where = r, (a, min(len(self.words), a + n))
            if same and not about:
                return min(same)
        if same:
            return max(sorted(same), key=lambda x: self._about(x, about)) if len(same) > 1 else same[0]
        return where if best >= 0.84 else None

    def _about(self, where, about):
        """Cuántas palabras de `about` (o su cifra) salen en la frase que hay en ese sitio."""
        s = fold(self.sentence(where)[0])
        stems = {w[:6] for w in re.findall(r"[^\W\d_]{4,}", fold(about))}
        nums = {re.sub(r"\D", "", x) for x in re.findall(r"\d[\d.,]*", s)}
        return sum(bool(re.search(r"\b" + re.escape(w), s)) for w in stems) + 2 * sum(x in nums for x in set(re.findall(r"\d+", about)))

    def sentence(self, where, most=420):
        """La frase entera del documento donde está la cita, tal cual está escrita, y su página si se sabe."""
        a, b = self.spans[where[0]][0], self.spans[where[1] - 1][1]
        if "\t" in self.line(where):                            # una fila de Excel: la frase es la fila, sin su número ni las de al lado
            s, e = self.text.rfind("\n", 0, a) + 1, self.text.find("\n", b)
            got = " · ".join(re.sub(r"\s*\t\s*", " | ", re.sub(r"^\d+\t", "", l)).strip(" |") for l in self.text[s:e if e >= 0 else len(self.text)].split("\n") if l.strip())
            return got if len(got) <= most else self.clip(got, quote=self.text[a:b], most=most), None
        lo, hi = max(0, a - most), min(len(self.text), b + most)
        cut = [m.end() for m in re.finditer(r"[.;:]\s+(?=[A-ZÁÉÍÓÚÑ¿¡«\"\d])|[。！？]|\n\s*\n", self.text[lo:a])]
        s = lo + cut[-1] if cut else (lo if lo == 0 else self.text.find(" ", lo, a) + 1 or a)
        m = re.search(r"[.;](?=\s+[A-ZÁÉÍÓÚÑ¿¡«\"]|\s*$)|[。！？]|\n\s*\n", self.text[b:hi])
        e = b + m.end() if m else hi
        page = None
        for m in re.finditer(r"^--- P[^\d\n]{0,12}(\d+) ---", self.text[:a], re.M):
            page = int(m.group(1))
        got = "\n".join(l for l in re.sub(r"^--- .* ---$", " ", self.text[s:e], flags=re.M).split("\n") if self._line(l) not in self.furniture())
        got = re.sub(r"\s+", " ", got).strip() or re.sub(r"\s+", " ", self.text[a:b])
        return (got if len(got) <= most else self.clip(got, quote=self.text[a:b], most=most)), page

    @staticmethod
    def _line(s):
        return re.sub(r"[\W\d_]+", " ", fold(s)).strip()

    def furniture(self):
        """Las líneas que se repiten en varias páginas (encabezados y pies): no son parte de ninguna frase."""
        if self._furniture is None:
            seen = {}
            for page in re.split(r"^--- P[^\d\n]{0,12}\d+ ---$", self.text, flags=re.M):
                for l in {self._line(x) for x in page.split("\n")}:
                    seen[l] = seen.get(l, 0) + 1
            self._furniture = {l for l, n in seen.items() if n > 1 and len(l) > 3}
        return self._furniture

    @staticmethod
    def clip(s, quote, most):
        i = max(0, s.find(re.sub(r"\s+", " ", quote)))
        a = max(0, i - most // 3)
        return ("…" if a else "") + s[a:a + most].strip() + ("…" if a + most < len(s) else "")

    def line(self, where):
        """La línea del documento donde está la cita."""
        a = self.spans[where[0]][0]
        s = self.text.rfind("\n", 0, a) + 1
        e = self.text.find("\n", a)
        return self.text[s:e if e >= 0 else len(self.text)]

    def has_date(self, d):
        """¿Está escrita esa fecha en el documento, de la forma que sea?"""
        if self.dates is None:
            self.dates = set(dates_in(self.text, self.us)) | (set(dates_in(self.text, True)) if self.unsure else set())
        return d in self.dates

    def term(self, d):
        """(frase, página) de donde sale una fecha que se cuenta con un plazo, si el modelo la dio bien pero no copió la frase. Solo si hay una nada más."""
        hits = {}
        for a, _, _, _ in _written(self.text, self.us):
            i = bisect.bisect_right([x for x, _ in self.spans], a) - 1
            if i >= 0:
                s, page = self.sentence((i, i + 1), 700)
                got = None if _NOTICE.search(fold(s)) else reckon(s, None, self.us)
                if got and abs((got[0] - d).days) <= 1:
                    hits[s] = page
        return next(iter(hits.items())) if len(hits) == 1 else None

    def written(self, where):
        """(fecha desde la que se cuentan «mañana» o «el 29», ¿es la de cuando se escribió?)"""
        end = self.text.find("\n", self.spans[where[0]][0]) if where else -1
        for l in reversed((self.text if end < 0 else self.text[:end]).split("\n")):
            m = _STAMP.match(l)
            got = m and dates_in(m.group(0), self.us)
            if got:
                return got[0], True
        got = dates_in(self.text, self.us)
        return (got[0] if got else self.near or datetime.date.today()), False

    def says_day(self, d, where, quote=""):
        """¿Dice ese día sin poner el año? Se mira en la frase citada y, si es un mensaje corto, en todo él."""
        ref, told = self.written(where)
        return d in near_days(quote, ref, told) or len(self.text) < 3000 and d in near_days(self.text, ref)

    def either(self, d):
        """La otra fecha que puede ser la que está escrita con cifras («03/04/2025» en inglés), si el documento no lo aclara y no la dice de otra forma."""
        ways = [(x[2], y[2], x[3]) for x, y in zip(_written(self.text), _written(self.text, True)) if d in (x[2], y[2])] if self.unsure else []
        return next((b if a == d else a for a, b, _ in ways), None) if ways and all(e for _, _, e in ways) else None

    def times(self, quote):
        """Cuántas veces está escrita, tal cual, una cita: dos taxis de 12 son dos gastos."""
        q = [fold(w) for w in _WORD.findall(quote or "")]
        return max(1, sum(self.words[i:i + len(q)] == q for i in self.at.get(q[0], ())) if q else 1)

    def has_number(self, n):
        try:
            n = float(n)
        except (TypeError, ValueError):
            return False
        if n == int(n) and 0 < n <= 144 and any(_COUNT.get(w) == n or _COUNT.get(w) == 12 and n % 6 == 0 for w in self.at if w in _COUNT):
            return True                                         # «una torta», «dos docenas»
        if self._numbers is None:
            pos, neg = set(), set()
            # un espacio solo separa miles («1 250 000»): en «del n.º 4, 40 bultos» hay un 4 y un 40
            for m in re.finditer(r"\d+(?:(?:[.,]|['’ \u00a0\u202f](?=\d{3}(?!\d)))\d+)*", self.text):
                t, after = m.group(0), fold(self.text[m.end():m.end() + 14])
                ways = _readings(re.sub(r"['’ ]", "", t)) | {float(p) for p in re.split(r"\s", t) if p.isdigit()}
                big = _SCALE.match(after)
                ways |= {v * _SCALES[big.group(1)] for v in ways} if big else {v / 100 for v in ways} if re.match(r"\s*(?:%|％|por ?ciento|per ?cent|prozent|pour ?cent|per cento|por cento)", after) else set()
                pos |= ways
                if re.search(r"(?:^|[\s:|(])[-−–(]\s*(?:[^\W\d_]{0,3}[$€£¥]|[A-Z]{3})?\s*$|(?:menos|minus|moins|meno|negativ\w*|a favor|credit\w*)\W+(?:[^\W\d_]+\W+){0,3}$", self.text[max(0, m.start() - 40):m.start()], re.I) or after[:1] == "-":
                    neg |= ways
            self._numbers = sorted(pos), sorted(neg)
        have = self._numbers[n < 0]
        i = bisect.bisect_left(have, abs(n) - 0.0051)
        return i < len(have) and have[i] <= abs(n) + (0.0051 if abs(n) >= 1 else 0.00051)


    def figures(self):
        """[(cifra como está escrita, ¿con moneda?, dónde)]."""
        if self._figs is None:
            self._figs = [(m.group(0), bool(_COIN_L.search(self.text[max(0, m.start() - 8):m.start()]) or _COIN_R.match(self.text[m.end():m.end() + 10])), m.start())
                          for m in re.finditer(r"(?:(?<![\w.,/:-])|(?<=[\s:(|$€][-−]))(?:\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)(?!\s?[%％]|[\w/:]|[.,]\d)", self.text)]
        return self._figs

    def meant(self, n, raw, name="", where=None):
        """«$ 38.500» son treinta y ocho mil quinientos, pero el modelo lo copia tal cual y en JSON eso es 38,5. Solo se mira lo que escribió con punto (si puso
        12, es 12 aunque al lado diga «$ 12.000»), en un dato que es dinero y si el documento lo escribe justo así. Manda cómo separa los decimales el resto del
        documento; si no lo aclara nadie, hace falta que no pueda ser otra cosa: «$3.459» el galón son tres dólares y pico. Con cualquier duda se deja como lo dio."""
        from .tablas import _mark
        from . import i18n
        if not isinstance(raw, float) or not _MONEY_COL.search(fold(name)):
            return n
        like = lambda t: any(abs(v - abs(n)) < 1e-9 for v in _readings(t))
        a, b = (self.spans[where[0]][0], self.spans[max(where[0], where[1] - 1)][1]) if where else (0, len(self.text))
        for lo, hi in ((a, b), (0, len(self.text))):            # en la frase citada; si ahí no está, en todo el documento
            near = [x for x in self.figures() if lo <= x[2] < hi and like(x[0])]
            near = [x for x in near if x[1]] or near            # («caja x 5 a $ 5.000»: el precio es el que lleva el signo)
            if near:
                break
        if not near or not all(re.fullmatch(r"\d{1,3}\.\d{3}", t) and abs(float(t) - abs(n)) < 1e-9 for t, _, _ in near) or near[0][0].startswith("0"):
            return n
        self.hazy, coin = None, all(c for _, c, _ in near)
        figs = [t for t, c, _ in self.figures() if c or not coin]
        mark, sure = _mark(figs)
        if not sure and coin and not any(re.search(r"[.,]\d{1,2}$|[.,]\d{4,}$", t) for t in figs) and not any(re.search(r"=\s*\D{0,4}$", self.text[max(0, i - 6):i]) for _, _, i in near):
            alike_, dots = {t for t in figs if re.fullmatch(r"\d{1,3}\.\d{3}", t)}, i18n.LANG not in ("en", "ja", "zh")
            # un total nunca lleva tres decimales; un precio sí («$3.459» el galón), pero no uno de dos cifras o más donde el punto separa los miles
            whole = re.search(r"total|importe|importo|monto|montant|betrag|amount|saldo|balance|deuda|\biva\b|impuesto|\btax\b|salario|sueldo|金額", fold(name))
            if whole or dots and abs(n) >= 10 \
                    or all(t.endswith("0") for t in alike_) and (len(alike_) > 1 or near[0][0].endswith("00") or dots):
                mark, sure = ",", True
                # el precio de un litro o de un kWh sí puede llevar tres decimales, y «$ 1.500» al lado de «$ 15» también: se dice, para que lo miren
                if not whole and len(alike_) == 1 and (any(_PER_MEASURE.match(self.text[i + len(t):i + len(t) + 24]) for t, _, i in near) or any(re.fullmatch(r"[1-9]\d{0,2}", t) for t in figs)):
                    self.hazy = near[0][0], near[0][0].replace(".", "")
        return int(near[0][0].replace(".", "")) * (1 if n >= 0 else -1) if sure and mark == "," else n


_PER_MEASURE = re.compile(r"\s*(?:[$€£¥]|[A-Za-z]{3}(?![A-Za-z]))?\s*(?:/|por|per|al?|el|the|le|pro|je|cada)\s*(?:lit[rt]|l\b|gal|k?g\b|kilo|gram|kwh|m[23³²]|metr|min|km\b|barril|barrel)", re.I)
_COIN_L = re.compile(r"(?:[$€£¥₡₲₵₱]|(?<![^\W_])(?:usd|eur|cop|mxn|ars|clp|pen|brl|uyu|gtq|dop|hnl|nio|crc|bob|pyg|ves|gbp|jpy|cny|rs|s/))\.?\s*$", re.I)
_COIN_R = re.compile(r"\s*(?:[$€£¥円元](?!\s*\d)|(?:euros?|eur|usd|cop|mxn|ars|clp|pesos?|soles|reais|reales|dolares|dollars?|pounds?|libras)(?![^\W_]))", re.I)
_MONEY_COL = re.compile(r"saldo|\bbalance\b|deuda|\bpagos?\b|abono|anticipo|retencion|comision|canon|alquiler|\brent\b|loyer|miete|affitto|aluguel|precio|\bprices?\b|preco|\bprix\b|preis|prezz|\b(?:sub)?total|importe|importo|monto|amount|montant|betrag|valor|coste?|\biva\b|impuesto|\btax\b|tarifa|cuota|salario|sueldo|renta|金額|价格|価格")
_SCALES = dict({w: 1e3 for w in ("mil", "thousand", "mille", "tausend", "mila", "k")}, **{w: 1e6 for w in ("millon", "millones", "million", "millions", "milhao", "milhoes", "millionen", "mio", "milione", "milioni", "m")}, **{"万": 1e4, "萬": 1e4, "億": 1e8, "亿": 1e8})
_SCALE = re.compile(r"\s*(%s)(?![a-z\d])" % "|".join(sorted(_SCALES, key=len, reverse=True)))


# «[28/12/2026 10:22 p. m.] Yuli:» y «Fecha: Mon, 28 Dec 2026…» dicen cuándo se escribió, no para cuándo es lo que pide
_STAMP = re.compile(r"\s*(?:\[?\s*\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4},?\s+\d{1,2}:\d\d[^\]\n]{0,14}(?:\]|\s[-–]\s)|(?:fecha|enviado(?: el)?|date|sent|data|datum|gesendet|envoye|inviato)\s*:[^\n]{6,60})", re.I)
_WHEN = re.compile(r"fecha|hora|\bdia\b|entrega|cuando|\bdate|\bwhen|\bdata\b|datum|deliver|\bday\b|livr|liefer|consegna")
_DELIVERY = re.compile(r"entrega|entreg|para cuando|para que (?:dia|fecha|hora)|para cual dia|for (?:which|what) (?:day|date|time)|para quando|para que data|pour (?:quand|quel(?:le)?) |fur wann|fur welche|per quando|per quale |deliver|(?<![^\W_])due(?![^\W_])|livr|liefer|consegna|recog|retir|pick")
_WHEN_SENT = re.compile(r"envi|recib|escrib|mensaje|correo|emision|expedi|\bsent\b|receiv|messag|e-?mail|issued|recebi|recu|gesendet|inviat|ricevut")


_HOUR = re.compile(r"(a las? |at |as |um |alle (?:ore )?|a )?(\d{1,2})(?:\s?[:.h]\s?([0-5]\d))?\s?(h|hs|hrs?|horas?|hours?|heures?|ore|uhr)?\.?\s?"
                   r"(a\s?\.?\s?m\.?|p\s?\.?\s?m\.?|(?:de|por|da) (?:la )?(?:manana|madrugada|tarde|noche|manha|noite)|in the (?:morning|afternoon|evening)|du (?:matin|soir)|de l'apres-midi)?")


def hour(v, sure=False):
    """«7:15 am», «10 am», «6h30» o «a las 4 de la tarde» → «07:15», «10:00», «06:30», «16:00». None si no es solo una hora: así se pueden ordenar."""
    if re.fullmatch(r"(?:al? |at |um )?(?:12 del? )?(?:medio ?dia|noon|midday|midi|mezzogiorno|mittags?|meio[ -]dia|正午)", fold(v).strip()):
        return "12:00"
    m = re.fullmatch(r"(午前|上午|早上|午後|下午|晚上)?\s*(\d{1,2})\s*(?:[時时点點]\s*(?:(\d{1,2})分?|(半))?|:(\d\d))", fold(v).strip())
    if m and int(m.group(2)) < 24 and (m.group(1) or not m.group(5)):
        return "%02d:%02d" % (int(m.group(2)) % 12 + 12 if m.group(1) in ("午後", "下午", "晚上") else int(m.group(2)), int(m.group(3) or m.group(5) or (30 if m.group(4) else 0)))
    m = _HOUR.fullmatch(fold(v).strip())
    if sure and re.fullmatch(r"(?:a las? )?(?:[01]?\d|2[0-3])", fold(v).strip()):
        return "%02d:00" % int(re.sub(r"\D", "", str(v)))        # se preguntó la hora y contesta «7»
    if not m or not (m.group(5) or re.search(r"\d\s?[:h]\s?\d|uhr", m.group(0)) or m.group(1) and m.group(4)):
        return None                                         # «10 horas» a secas puede ser un plazo, no una hora
    h, half = int(m.group(2)), re.sub(r"[\s.]", "", m.group(5) or "")
    if h > 23 or half and (h > 12 or h == 0 or h == 12 and half not in ("am", "pm")):
        return None                                         # «12 de la noche»: se deja como está
    if half == "am":
        h %= 12
    elif half == "pm" or re.search(r"tarde|afternoon|midi", half):
        h = h % 12 + 12
    elif re.search(r"noche|noite|evening|soir", half):
        if h < 5:
            return None
        h += 12
    return "%02d:%s" % (h, m.group(3) or "00")


_HOUR_NAME = re.compile(r"(?<![^\W_])(?:hora|hour|heure|uhrzeit|ora)(?![^\W_])")
_DAY_NAME = re.compile(r"(?<![^\W_])(?:fecha|dias?|cuando|date|days?|when|data|datum|tag|jour|giorno|quando|quand)(?![^\W_])")
_SOON_WORDS = {"hoy", "manana", "pasado", "today", "tomorrow", "hoje", "amanha", "demain", "heute", "morgen", "ubermorgen", "oggi", "domani", "dopodomani", "明日", "明天", "今日", "今天"}
_BETWEEN = {"el", "dia", "de", "del", "para", "the", "for", "of", "on", "den", "fur", "il", "per", "do", "pour", "proximo", "next"}
_PART_OF_DAY = re.compile(r"(?<![^\W_])(?:las? mananas?|temprano|tardes?|noches?|madrugada|medio ?dia|a las? [a-z]{2,}|(?:primera|ultima|cualquier|primeira|premiere|derniere|prima|ultima|any) (?:hora|heure|ora|time)|first thing|abr\w+|abiert\w+|apertura|cierr\w+|cerr\w+|desayun\w*|almuerzo|comida|merienda|cena|cuanto antes|lo antes|hora que|open\w*|clos\w+|breakfast|lunch\w*|dinner|asap|antes de|despues de|before|after|morning|afternoon|evening|noon|early|manha|noite|cedo|matin|soir|midi|morgens|am morgen|abends?|mittags?|mattin[ao]|sera|presto)(?![^\W_])|[朝晚昼早]")


# «Buenas tardes», «nuestro pedido de esta tarde»: no dicen a qué hora se entrega
_NOT_WHEN = re.compile(r"(?<![^\W_])(?:buen[oa]s?|good|bo[am]|guten?|buon[oa]?|(?:de|del|from|desta|d[ae]s?) (?:esta|este|this|hoy|ayer|yesterday)(?: por)?(?: la| en la)?) (?:dias?|mananas?|tardes?|noches?|morning|afternoon|evening|night|dia|noite|manha|morgen|abend|tag|giorno|sera)(?![^\W_])")


def _day_only(v):
    """¿Es un día y nada más? «mañana», «martes 29», «para mañana 29 de diciembre»; no «mañana temprano» ni «7»."""
    ws = re.findall(r"[^\W_]+", fold(v))
    named = [w for w in ws if w in _SOON_WORDS or w in _WEEKDAY and w not in _ORDINAL or w in MONTHS]
    return bool(named) and len(v) < 60 and all(w in named or w in _BETWEEN or re.fullmatch(r"\d{1,2}|20\d\d", w) for w in ws) and not re.search(r"\d\s?[:h]\s?\d", str(v))


def _clocks(doc):
    """(las horas que dice el documento, ¿dice algo más que pueda serlo?), sin la de la cabecera de cada mensaje."""
    t = fold(_no_stamps(doc.text))
    hits = [m for m in re.finditer(r"(?<![\w:.,/-])(?:%s)(?![\w:])" % _HOUR.pattern, t) if m.group(1) or m.group(3) or m.group(5)]
    sure = {h for h in (hour(m.group(0), bool(re.match(r"a las? ", m.group(0)))) for m in hits) if h}
    rest = re.sub(r"\x00+", " ", "".join("\x00" if any(m.start() <= i < m.end() for m in hits) else c for i, c in enumerate(t))) if len(t) < 20000 else t
    return sure, len(hits) > sum(bool(hour(m.group(0), bool(re.match(r"a las? ", m.group(0))))) for m in hits) or bool(_PART_OF_DAY.search(_NOT_WHEN.sub(" ", rest)))


def several_days(doc):
    """¿Nombra más de un día? «20 panes para mañana; las tortas, el jueves a las 10»: las 10 son las del jueves."""
    t = re.sub(r"\d{1,2}\s?[:.h]\s?\d\d", " , ", fold(_no_stamps(doc.text)))
    return len(near_days(t, doc.written(None)[0], True, doc.us) | set(dates_in(t, doc.us))) > 1


def same_hour(cols, got, doc):
    """Los renglones con su hora: si a uno el modelo le puso «mañana» y los demás dicen la única hora que trae el documento, es esa. El hotel pedía «150 panes para
    mañana…, los croissants quedan igual, a las 6:30», y a los panes les puso de hora «mañana» (panadería, 1-1-2027)."""
    for c in cols:
        n = fold(c["name"])
        if c["type"] != "texto" or c.get("options") or not _HOUR_NAME.search(n) or _DAY_NAME.search(n):
            continue
        odd_ = [g for g in got if isinstance(g.get(c["key"]), str) and _day_only(g[c["key"]])]
        said = {hour(g[c["key"]], True) for g in got if g.get(c["key"]) and g not in odd_}
        if odd_ and len(said) == 1 and None not in said and _clocks(doc) == (said, False) and not several_days(doc):
            got = [dict(g, **{c["key"]: next(iter(said))}) if g in odd_ else g for g in got]
    return got


def number(v):
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v) if float(v).is_integer() else float(v)
    from . import office, tablas as TB
    got = TB._figure(str(v).strip())
    if got:                                                     # «1 250 000 €», «-$ 10.000», «(1.234,50)»
        n = TB._value(got[:2] + (False, got[3]), TB._mark([got[0]], coin=got[3])[0])
    else:
        m = re.search(r"-?\d{1,3}(?:[ \u00a0\u202f'’]\d{3})+(?!\d)(?:[.,]\d+)?|-?\d[\d.,]*", str(v))
        n = office._num(re.sub(r"[ \u00a0\u202f'’]", "", m.group(0)).rstrip(".,"))[0] if m else None
    return (int(n) if float(n).is_integer() else n) if isinstance(n, (int, float)) else None


# lo que contesta un modelo que no lo encuentra, aunque se le pida «no consta»: guardado como «no», parecía que el documento dijera que no
_ABSENT = re.compile(r"(?:no|not|non|nao|ne|n')\s*(?:se |es |est |e |is |foi )?(?:menciona|especific|indica|indiqu|consta|aplica|precis|figura|aparece|establece|dice nada|stated|specified|mentioned|applicable|indicated|provided|found|given|menzion|specificat|"
                     r"informad|mencion|disponible|available|encontrad)\w*|nicht (?:angegeben|erwahnt|genannt|festgelegt|zutreffend|vorhanden)|keine angabe|sin (?:datos?|informacion|especificar|indicar)|(?:unspecified|unknown|desconocid[oa]|n/?a)(?![^\W_])|記載なし|未記載|不明|未提及|未说明|該当なし")
_IN_IT = re.compile(r"(?:\W+(?:en|in|on|el|la|the|this|este|esta|no|na|nel|nella|dans|le|ce|im|dem|do|da|document\w*|contrat\w*|contract|text\w*|correo|mensaje|factura|claramente|expl?ici\w*|expres\w*|clearly))*")
_YES = set("si s yes y true oui ja sim verdadero verdadeiro vrai wahr vero 是 有 はい あり".split())
_NO = set("no n non nein nao false falso faux falsch 否 没有 いいえ".split())


def yes_no(v):
    """'sí', 'no' o None de la primera palabra de una respuesta («Sí, con 30 días de aviso»). «Siempre que avise» no es un sí."""
    w = (re.findall(r"[^\W_]+", fold(v)) or [""])[0]
    return "sí" if w in _YES else "no" if w in _NO else None


def absent(v, kind="texto"):
    """¿Es una forma de decir que el documento no lo dice?"""
    t = re.sub(r"\s+", " ", fold(v)).strip(" .()[]-—–")
    m = _ABSENT.match(t)
    return t in ("", NONE, "null", "none", "n/a", "no aplica", "ninguna", "ninguno", "not stated", "无", "無", "なし") or bool(m) and (kind != "texto" or bool(_IN_IT.fullmatch(t[m.end():])))


def check(f, got, doc):
    """Un dato tal como lo dio el modelo → ({"v": valor, "q": frase del documento, "p": página, "calc": bool}, '' o qué no cuadra)."""
    got = got if isinstance(got, dict) else {"valor": got, "cita": ""}
    raw, quote = got.get("valor"), str(got.get("cita") or "")
    kind = f["type"]
    if raw is None or absent(raw, kind):
        return {"v": None, "q": "", "p": None}, ""
    out, bad = {"v": raw, "q": "", "p": None}, ""
    where = doc.locate(quote, "%s %s" % (raw, f["name"]))
    if where:
        out["q"], out["p"] = doc.sentence(where)
    if kind == "fecha":
        said = re.sub(r"[^\w]+", "", fold(raw))
        if said in _YES | _NO and straight(f):      # «¿es para el martes 29?», y contesta «sí» en vez de la fecha
            day = asked_day(f, doc) if said in _YES else None
            if not day:
                return (the_day(doc) or {"v": None, "q": "", "p": None}), ""
            raw = day.isoformat()
        d, calc, used = when(raw, doc.us)
        if d is None and len(str(raw)) < 60:                    # «mañana martes 29», tal como está escrito
            soon = near_days(raw, *doc.written(where), doc.us)
            d, calc, used = (next(iter(soon)), False, list(soon)) if len(soon) == 1 else (None, False, [])
        if d is None:
            out["v"] = re.sub(r"\s+", " ", str(raw)).strip()[:80]
            bad = tr("no es una fecha")
        else:
            out.update(v=d.isoformat(), calc=calc)
            if not doc.has_date(used[0]) and not doc.says_day(used[0], where, out["q"]):
                bad = tr("la fecha %s no está en el documento") % used[0].isoformat()
            elif calc and any(not doc.has_number(n) for n in used[1:]):
                bad = tr("el plazo usado en la cuenta no está en el documento")
            elif doc.either(used[0]):
                bad = tr("según vaya delante el día o el mes, también puede ser %s") % doc.either(used[0]).isoformat()
            if calc:
                out["spans"] = [list(x) for x in spans(re.sub(r"[+\-−–]", " ", str(raw)[8:]))]
    elif kind == "numero":
        n = number(raw)
        doc.hazy = None
        n = n if n is None else doc.meant(n, raw, f["name"], where)
        out["v"] = n if n is not None else str(raw)[:80]
        if n is None:
            bad = tr("no es un número")
        elif not doc.has_number(n):
            bad = tr("la cifra %s no está en el documento") % n
        elif doc.hazy:
            bad = tr("el punto puede separar miles o decimales: %s o %s") % (doc.hazy[1], doc.hazy[0].replace(".", ","))
    elif kind == "si_no":
        d = one_date(str(raw).strip()) if not yes_no(raw) and straight(f) else None
        day = asked_day(f, doc) if d else None
        if day:                                                 # «¿es para el martes 29?», y un modelo por API contesta con la fecha
            raw = "sí" if d == day else "no"
        out["v"] = yes_no(raw) or str(raw)[:80]
        if not yes_no(raw):
            bad = tr("no está claro si es sí o no")
    else:
        out["v"] = re.sub(r"\s+", " ", str(raw)).strip()
        if _WHEN.search(fold("%s %s" % (f["name"], f.get("ask") or ""))):
            out["v"] = hour(out["v"], bool(re.search(r"(?<![^\W_])(?:hora|hour|heure|uhrzeit|ora|orario|time)(?![^\W_])", fold(f["name"])))) or out["v"]
            if _HOUR_NAME.search(fold(f["name"])) and not _DAY_NAME.search(fold("%s %s" % (f["name"], f.get("ask") or ""))) and _day_only(out["v"]) and _clocks(doc)[0] \
                    and not re.search(r"(?:hora|hour|heure|uhrzeit|\bora\b)[^:|\n]{0,40}[:|]\s*%s" % re.escape(fold(out["v"])), fold(doc.text)):      # («Hora preferida: Mañana», por la mañana)
                bad = tr("no es una hora")                      # («mañana», y el documento sí dice alguna)
    if not bad and where and _WHEN.search(fold(f["name"])) and not made_on(f) and not _WHEN_SENT.search(fold("%s %s" % (f["name"], f.get("ask") or ""))):
        d, m = one_date(str(out["v"])[:10]), _STAMP.match(doc.line(where))
        asks = _DELIVERY.search(fold("%s %s" % (f["name"], f.get("ask") or "")))        # la «Fecha: 01/12/2026» de una factura sí es la que se pide
        if d and m and (asks or re.search(r"\d:\d\d", m.group(0))) and not _SOON[0][0].search(fold(out["q"])) and d in dates_in(re.sub(r"(\d[-/.]\d{1,2}[-/.])(\d\d)(?!\d)", r"\g<1>20\2", m.group(0))):
            bad = tr("es la fecha en que se escribió el mensaje, no para cuándo es")
        elif d and asks and not m:                              # cita otra frase, que no dice ningún día: es la del mensaje igual
            ref, told = doc.written(where)
            if told and d == ref and d not in dates_in(out["q"], doc.us) and d not in near_days(out["q"], ref, True):
                bad = tr("es la fecha en que se escribió el mensaje, no para cuándo es")
    # de un «no» no siempre hay una frase que citar, ni de un «sí, es válido»
    if not bad and not where and not (kind == "si_no" and (out["v"] == "no" or re.search(r"(?<![^\W_])(?:%s|activ[oa]s?|confirmad[oa]s?|correct[oa]s?|active|confirmed)(?![^\W_])" % _COUNTS, fold(f["name"])))):
        bad = tr("la cita no aparece en el documento") if quote.strip() else tr("falta la cita")
    return out, bad


def alike(a, b):
    """¿Son la misma palabra en singular y en plural (francés, franceses; lápiz, lápices)?"""
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n >= 3 and n >= min(len(a), len(b)) - 1 and abs(len(a) - len(b)) <= 3


_SMALL = set("de del la las el los con para por y e o a en of the and with in da do das dos com di du des le les der die das mit und il lo gli per".split())
_BARE = re.compile(r"(?<![^\W_])(?:sin|sem|without|sans|ohne|senza)\s+(?:[^\W_]{1,3}\s+)?([^\W\d_]{2,})")
_words = lambda s: [w for w in re.findall(r"[^\W\d_]+", fold(s)) if w not in _SMALL and len(w) > 2]
# «120 panes», pero no «29 de diciembre», «7:15 am» ni «30 días»
_AMOUNTS = re.compile(r"(?<![\d:/.,$€-])(\d{1,5})\s+(?!(?:de|del|am|pm|a\.|p\.|h|hs|hrs|horas?|minutos?|min|d[ií]as?|semanas?|mes|meses|a[ñn]os?|hours?|days?|weeks?|months?|years?|jours?|tage?n?|giorni|mois|wochen?|%)(?!\w))([^\W\d_]{3,}(?:\s+[^\W\d_]{3,})?)")


def unlike(name, text, skip=(), others=None):
    """¿Dice el texto que es otra cosa parecida: el agua «sin gas» y no con gas, el tornillo «M6» y no el M8, la vitamina «D» y no la C? Las palabras
    son las mismas y solo cambia eso. skip: las cantidades, que no son parte del nombre. others: los demás nombres de la lista; «10 leches para el martes 29»
    no es otra leche que la de 1 L si no hay ninguna de 29."""
    a, b = ([m.group(1) for m in _BARE.finditer(fold(x))] for x in (name, text))
    if any(not any(alike(w, x) for x in b) and any(alike(w, x) for x in _words(text)) for w in a) or any(not any(alike(w, x) for x in a) and any(alike(w, x) for x in _words(name)) for w in b):
        return True
    from .tablas import _words as every
    shape = lambda w: re.sub(r"\d+", "9", re.sub(r"[^\W\d_]", "a", w))
    codes = lambda s: [w for w in every(s) if re.search(r"\d", w) or len(w) == 1 and w.isalpha() and w.isascii()]
    mine, there = codes(name), [w for w in codes(text) if w not in {str(int(n)) if float(n).is_integer() else str(n) for n in skip if isinstance(n, (int, float))}]
    if others is not None:
        have = {w for o in others for w in codes(o)}
        there = [w for w in there if w in have or w in mine]
    return any(w not in there and any(shape(x) == shape(w) and x not in mine for x in there) for w in mine)


def counted(doc, ns, name, others=None):
    """¿Dice el documento esa cantidad de eso («40 galletas de avena», «Pan integral | 12»)? El modelo acierta el renglón y a veces cita el de al lado."""
    text, want, joins = fold(doc.text), _words(name), re.compile(r"\s(?:y|e|and|und|et)\s")
    for n in {int(n) if float(n).is_integer() else n for n in ns if isinstance(n, (int, float))} if want else ():
        ways = {str(n), str(n).replace(".", ",")} | ({"{:,}".format(n), "{:,}".format(n).replace(",", ".")} if isinstance(n, int) else set()) | {w for w, k in _COUNT.items() if k == n}
        for m in re.finditer(r"(?<![\w.,:/-])(?:%s)(?![\w:/]|[.,]\d)" % "|".join(map(re.escape, ways)), text):       # «una torta de chocolate»
            after = re.split(r"[\d.,;:\n|]", text[m.end():m.end() + 90])[0]
            before = re.search(r"([^\d.,;:\n|]{3,80})(?:[|:=×\t]|\bx|\s[-–])\s*$", text[max(0, m.start() - 90):m.start()])
            for near in (after, before.group(1) if before else ""):
                near = near if joins.search(fold(name)) else joins.split(near)[0] if near is after else joins.split(near)[-1]
                got = _words(near)
                line = re.split(r"[,;\n|]", text[m.end():m.end() + 90])[0] if near is after or not before else before.group(1)
                if got and all(any(alike(w, x) for x in got) for w in want) and not unlike(name, line, [n], others):
                    return True
    return False


_PRICED = re.compile(r"\d[\d.,]*\s*(?:€|\$|£|¥|%|円|元|(?:euros?|eur|usd|cop|mxn|dolar\w*|dollars?|pesos?|soles|reais|reales|libras|pounds?|mil(?:es)?|millon\w*|cents?|centimos)(?![^\W_]))")
# «a 95 cada uno», «por 200 euros», «320 TTC»: un precio, no otra cantidad que se haya quedado sin sacar
_MONEY_NEXT = re.compile(r"(?:euros?|eur|usd|cop|mxn|dolar\w*|dollars?|pesos?|reais|cents?|centimos|ttc|ht|mwst|iva|igv|itbis|vat|tva|cada un[oa]|c/u|each|apiece|plus (?:tax|vat)|mas iva|con iva|inkl\w*|zzgl\w*|chacune?|je stuck|pro stuck)(?![^\W_])")


def replaced(text):
    """Las cantidades que el documento deja sin valor: «en vez de 120 panes, que sean 150», «ya no son 40 sino 30», «pasar de 20 a 25», «cambia los 12 por 15».
    Solo las que no pone en ningún otro sitio. Al preguntarle por el 120, el modelo cambiaba el 150, que había leído bien."""
    s, n = fold(text), r"(\d{1,6}(?:[.,]\d+)?|%s)(?![\w:/]|[.,]\d)" % "|".join(sorted((w for w in _COUNT if len(w) > 2), key=len, reverse=True))
    the, few = r"(?:(?:las?|los|el|the|os|as|les|der|die|den|i|gli|le|a)\s+)?", r"(?:[^\W\d_]+\s+){0,4}?"
    ways = (r"(?<!\w)(?:en (?:vez|lugar) del?|instead of|em vez de|au lieu de|(?:an)?statt|invece di)\s+" + the + n,
            r"(?<!\w)(?:no|not|nao|non|nicht|ne)\s+(?:(?:son|sean|seran|eran|es|era|quier\w+|quer\w+|necesit\w+|want|need|are|is|sont|sono|sind|sao|vogli\w+|brauch\w+|veux|voulons)\s+)?" + the + n + r"(?:\s+[^\W\d_]+){0,4}?\s*,?\s*(?:sino|but|sondern|mais|ma|mas sim|bensi)(?!\w)",
            r"(?<!\w)(?:pas|sub|baj|aument|reduc|cambi|chang|rais|increas|lower|mud|alter|passe|erhoh|ander|modific)\w*\s+(?:[^\W\d_]+\s+){0,5}?(?:de|from|von|da)\s+" + the + n + r"\s+" + few + r"(?:a|to|para|auf|à)\s+" + the + r"\d",
            r"(?<!\w)(?:cambi|sustitu|reemplaz|chang|replac|swap|troc|remplac|ersetz|sostitu)\w*\s+" + the + n + r"\s+" + few + r"(?:por|with|to|for|durch|con|par)\s+" + the + r"\d")
    size = lambda w: float(_COUNT[w]) if w in _COUNT else float(w.replace(",", ".")) if re.fullmatch(r"\d+(?:[.,]\d{1,2})?", w) else float(re.sub(r"\D", "", w))
    spots = {}
    for k, w in enumerate(ways):
        for m in re.finditer(w, s):
            to = s[m.end() - 1:] if k > 1 else ""
            if to and _PRICED.match(to):                        # «cambiar 4 ruedas por 200 euros»: 200 no son ruedas
                continue
            fig = re.match(r"(\d[\d.,]*)\s*([^\W\d_]*)", to) if to else None      # «…por 1.200.000», «…por 320, IVA incluido»: tampoco
            if fig and (not re.fullmatch(r"[^\W\d_]{3,}", fig.group(2)) and (re.search(r"[.,]\d{3}(?!\d)", fig.group(1)) or size(fig.group(1).rstrip(".,")) >= 20 * max(size(m.group(1)), 1))
                        or re.match(r"[\d.,\s]*(?:mas |\+ ?|con |con el |plus |inkl\w* |zzgl\w* |hors |piu )?(?:iva|igv|itbis|vat|tax|tva|ttc|ht|mwst|c/u|cada un|each|apiece|la unidad|pro stuck|l'un|cad)(?![^\W_])", to)):
                continue
            if k == len(ways) - 1:                              # «cambiar 4 pastillas con 2 discos»: son dos cosas, no una en lugar de otra
                a, b = ([x[:4] for x in re.findall(r"[^\W\d_]{3,}", t)] for t in (s[m.end(1):m.end() - 1], (re.match(r"[\d.,]+\s*([^\W\d_]*)", to) or [0, ""])[1]))
                art = re.search(r"(?<!\w)(?:las?|los|the|os|as|les|die|i|gli|le)\s+$", s[:m.start(1)])      # («cambia los 12 croissants por 15 rollos»: los que ya había pedido)
                if b and not art and a[:1] not in ([], ["por"], ["with"], ["para"], ["durc"], ["con"], ["par"]) and b[0] not in a:
                    continue
            spots[m.span(1)] = m.group(1)
    other = {size(m.group(1)) for m in re.finditer(r"(?<![\w.,:/$-])" + n, s) if m.span(1) not in spots}
    return {x for x in map(size, spots.values()) if x not in other}


_BY_ONE = re.compile(r"\b(?:precio|valor|price|prix|preis|prezzo|preco) (?:(?:de|of|da|do|di) )?(?:(?:la|the|una?|a|l') ?)?(?:unidad|unit|unidade|unite|stuck|unita|pieza|piece)\b|\bunit\w*|\beinzel\w*|\b(?:por|per|pro|a l'|cada|each) ?(?:unidad|unit|unite|stuck|unita|unidade|pieza|piece|un[oa])\b|\bpar (?:unite|piece)\b|\beach\b|\bc/u\b|単価|单价")


def worked_out(cols, given, cells, off, text=""):
    """{columna: valor} de los importes que el modelo ha calculado bien con otros dos del mismo renglón: «paquete x 50», 149.000 y 2.980 cada uno. Esa cifra no
    está escrita en el documento y quedaba señalada como dudosa: el modelo dejó de contar ese producto «por si acaso»."""
    from . import tablas as TB
    num = [c for c in cols if c["type"] == "numero"]
    money = [c["key"] for c in num if _MONEY_COL.search(fold(c["name"]))]
    fine = lambda k: k not in off and isinstance(cells.get(k), (int, float)) and cells[k] > 0
    many = [cells[c["key"]] for c in num if c["key"] not in money and fine(c["key"])] + [TB.pack_size(cells[c["key"]]) for c in cols if c["type"] == "texto" and isinstance(cells.get(c["key"]), str)]
    boxes = {n for c in cols if c["key"] not in money and (TB._BOXED.search(fold(c["name"])) or TB._PACK.search(fold(c["name"]))) for n in [TB.pack_size(cells.get(c["key"]))] if n and n > 1}
    many, out, each = {n for n in many if n and n > 1}, {}, {c["key"] for c in num if _BY_ONE.search(fold(c["name"]).replace("_", " "))}
    for k in money:
        v = number(given.get(k))
        # el precio de la caja, copiado en «Precio unitario»: el de cada uno es ese entre los que trae (si el documento no habla ya de precios por unidad)
        if k in each and fine(k) and len(boxes) == 1 and not _BY_ONE.search(text) and any(o not in each and fine(o) and cells[o] == cells[k] for o in money):
            out[k] = number(round(cells[k] / next(iter(boxes)), 4))
            continue
        if not many | boxes or not v or v <= 0 or k not in off and cells.get(k) == v or not isinstance(cells.get(k), (int, float)) or k in off and off[k] != tr("la cifra %s no está en el documento") % cells[k]:
            continue
        # (si dio 38,5 en las dos casillas, el del paquete son 38.500: solo puede ser calculado el que se llama «por unidad»)
        if any(abs(v * n - cells[o]) <= 0.005 * n and (k in off or k in each and o not in each) or k in off and abs(cells[o] * n - v) <= 0.005 * n for o in money if o != k and fine(o) for n in many | boxes):
            out[k] = v
    return out


def as_written(cols, items, quotes, doc):
    """Con una sola columna de precio, el modelo pone en unos renglones el de la caja, como está escrito, y en otros el de cada uno, que ha calculado: «caja x 100, 4.100»
    y «paquete x 50, 2.980» (149.000 entre 50). Mezclados, la cuenta dividía dos veces. Se queda en todos lo que dice el documento; si la columna es la del precio
    de cada uno, en todos el de cada uno."""
    from . import tablas as TB
    prices = [c for c in cols if c["type"] == "numero" and _MONEY_COL.search(fold(c["name"]))]
    money = [c for c in prices if any(i["cells"].get(c["key"]) is not None for i in items)]
    boxed = [c["key"] for c in cols if c not in prices and (TB._BOXED.search(fold(c["name"])) or TB._PACK.search(fold(c["name"])))]
    if len(money) != 1 or not boxed:
        return
    k, each = money[0]["key"], bool(_BY_ONE.search(fold(money[0]["name"]).replace("_", " ")))
    why, rows = tr("la cifra %s no está en el documento"), []
    for i, quote in zip(items, quotes):
        n, v, r = {TB.pack_size(i["cells"].get(b)) for b in boxed} - {None}, i["cells"].get(k), doc.locate(quote)
        if len(n) != 1 or not isinstance(v, (int, float)) or v <= 0 or not r:
            continue
        a, b = doc.spans[r[0]][0], doc.spans[r[1] - 1][1]       # lo que pone a continuación de la cita, hasta su precio
        near = [x for x in doc.figures() if a <= x[2] < b + 60 and x[1]][:1] or [x for x in doc.figures() if b <= x[2] < b + 40][:1]
        rows.append((i, n.pop(), v, near[0][0] if near else "", i.get("bad") == why % v))
    empty = [c["key"] for c in prices if c not in money and not _BY_ONE.search(fold(c["name"]).replace("_", " "))]
    made = {id(i): min((w for w in _readings(t) if abs(w - v * n) <= 0.005 * n), default=None) for i, n, v, t, off in rows if n > 1 and off and t}
    made = {x: w for x, w in made.items() if w}
    for i, n, v, t, off in rows if made else ():
        if each and len(empty) == 1:                            # dejó en blanco la del precio escrito
            i["cells"][empty[0]] = number(made.get(id(i), v if v in _readings(t) else None))
        if id(i) in made:
            i["cells"][k] = v if each else number(made[id(i)])
            i.pop("bad")
        elif each and n > 1 and not off and not i.get("bad") and v in _readings(t) and not _BY_ONE.search(fold(doc.text)):
            i["cells"][k] = number(round(v / n, 4))
        i["v"] = in_a_line(cols, i["cells"])


_PIECES = re.compile(r"(?:x|×|uds?|unds?|un|ea|pzs?|枚|本|台|st|szt|unid|unidad(?:es)?|u|units?|pcs?|piezas?|pzas?|pieces?|unidades?|pecas?|unites?|stuck|stk|pezz[oi]|unita|個|つ|个|件)\.?")


def plain_count(v, others=()):
    """¿Es cuántos hay, y nada más? «120», «120 uds.» o «120 panes» si el producto es pan francés; «2 kg», «3 cajas» y «media docena», no."""
    if v is None or absent(v) or isinstance(v, (int, float)) and not isinstance(v, bool):
        return True
    m = re.fullmatch(r"\s*(?:[x×]\s*)?(\d[\d.,\u00a0 ]*)\s*([^\d]*)", str(v))
    if not m:
        return False
    rest = fold(m.group(2)).strip(" .()")
    return not rest or bool(_PIECES.fullmatch(rest)) or len(rest) > 3 and all(any(alike(w, x) for o in others if isinstance(o, str) for x in _words(o)) for w in _words(rest)) and bool(_words(rest))


def check_rows(f, got, doc):
    """Los renglones de un documento, comprobados uno a uno → ([{v, cells, q, p, bad}], '' o qué no cuadra)."""
    from . import tablas as TB
    items, probs, quotes = [], [], []
    num = [c for c in f["columns"] if c["type"] == "numero"]
    got = [g for g in (got if isinstance(got, list) else [got] if got else [])[:MANY_ROWS] if isinstance(g, dict)]
    got = same_hour(f["columns"], got, doc)
    unsure = set()
    same = lambda g: [fold(g.get(c["key"])) for c in f["columns"] if c.get("options") or c["type"] == "numero"]
    olds = replaced(doc.text) if num else set()
    told = fold(doc.text)
    for g in got:
        quote, cells, bad, q, p, doubt, off = str(g.get("cita") or ""), {}, [], "", None, False, {}
        for c in f["columns"]:
            raw = g.get(c["key"])
            if c.get("options"):
                near = next((o for o in c["options"] if fold(o) == fold(raw)), None)
                r = doc.locate(quote, quote)
                q, p = (q, p) if q or not r else doc.sentence(r)
                said = re.sub(r"^[\W\d_]+|[\W_]+$", "", quote).strip()
                if near is None and raw:                        # «panes franceses» por «Pan francés» (los modelos por API no están atados a la lista), o dice que no está y sí está
                    what = [str(raw)] if fold(raw) != fold(OTHER) else [said, re.split(r"[,;:.(\n]| (?:para|for|pour|fur|per)(?= )", said)[0]] if r else []
                    alike_ = next((x for x in ([o for o in c["options"] if TB.same(o, w)] for w in what) if x), [])
                    near = alike_[0] if len(alike_) == 1 else None
                if near is None:                                # no está en la lista: se apunta como lo dice el documento
                    v = said if fold(raw) in ("", fold(OTHER), NONE) else str(raw).strip()
                    v = v if _ADDRESS.search(v) else v[:1].upper() + v[1:]
                    bad.append(tr("«%s» no está en la lista de %s") % (v, os.path.basename(c.get("options_from") or "")))
                else:
                    v = near
                    if not r:
                        bad.append(tr("la cita no aparece en el documento"))
                    elif said and (not all(any(alike(w, x) for x in _words(quote)) for w in _words(near)) or unlike(near, quote, [number(g.get(x["key"])) for x in num], c["options"])) \
                            and (sum(same(x) == same(g) for x in got) > 1 or not counted(doc, [number(g.get(x["key"])) for x in num], near, c["options"])):
                        doubt = True                            # («25 de pollo y 25 de carne», y pone pollo dos veces: la segunda es la de carne)
                        bad.append(tr("el documento dice «%s»: ¿es %s?") % (said[:60], near))
                cells[c["key"]] = v
                continue
            r, b = check(dict(c, type="texto") if c.get("loose") and not plain_count(raw, [v for k, v in g.items() if k not in ("cita", c["key"])]) else c, {"valor": raw, "cita": quote}, doc)
            cells[c["key"]] = r["v"]
            q, p = (q, p) if q else (r["q"], r["p"])
            if b:
                off[c["key"]] = b
        for k, v in worked_out(f["columns"], g, cells, off, told).items():
            cells[k] = v
            off.pop(k, None)
        bad += [b for b in dict.fromkeys(off.values()) if b not in bad]
        if all(v in (None, "") for v in cells.values()):
            continue
        blank = [c["name"] for c in num if cells[c["key"]] is None]
        if blank and len(num) == len(blank):                    # «un pedido de pandebonos»: hay que preguntar cuántos
            bad.append(tr("no dice: %s") % ", ".join(blank))
        was = next((cells[c["key"]] for c in num if cells[c["key"]] in olds), None)
        if was is not None:
            bad.append(tr("%s es la cantidad de antes: el documento la cambia") % was)
        one = {"v": in_a_line(f["columns"], cells), "cells": cells, "q": q, "p": p}
        if not doubt and sum(one["cells"] == i["cells"] and one["q"] == i["q"] and k not in unsure for k, i in enumerate(items)) >= doc.times(quote):      # (si está escrito dos veces, son dos)
            continue
        if bad:
            one["bad"] = "; ".join(bad)
        unsure |= {len(items)} if doubt else set()
        items.append(one)
        quotes.append(quote)
    as_written(f["columns"], items, quotes, doc)
    probs = [i["bad"] for i in items if i.get("bad")]
    full = [{k for k, v in i["cells"].items() if v not in (None, "")} for i in items]
    if 1 < len(items) <= len(f["columns"]) and sum(map(len, full)) == len(set().union(*full)):      # el cliente en un renglón y su hora en otro: son el mismo
        cells = {k: v for i in items for k, v in i["cells"].items() if v not in (None, "")}
        one = dict(items[0], cells={c["key"]: cells.get(c["key"]) for c in f["columns"]}, v=", ".join(str(cells[c["key"]]) for c in f["columns"] if c["key"] in cells))
        wrong = [i["bad"] for i in items if i.get("bad") and not (num and all(n["key"] in cells for n in num) and i["bad"].startswith(tr("no dice: %s") % ""))]
        one.pop("bad", None)
        if wrong:
            one["bad"] = wrong[0]
        items, probs = [one], wrong
    if not probs:
        probs = missed(f, items, doc)
    if len(items) >= MANY_ROWS:
        probs.append(tr("puede haber más renglones"))
    return items, probs[0] if probs else ""


_ADDRESS = re.compile(r"\S@\S|^\s*(?:www\.|https?:)|^\S+\.(?:com|net|org|co|es|mx|ar|cl|pe|br|pt|fr|de|it|jp|cn|io|ai|app|dev|info)(?:/\S*)?$", re.I)      # ana@ejemplo.com no empieza por mayúscula


def missed(f, items, doc):
    """[qué cantidad de esas mismas frases no ha salido]. El fallo típico es dejarse uno: la frase dice «90 empanadas y 45 pandebonos» y solo sale el primero."""
    if items and any(c["type"] == "numero" for c in f["columns"]):
        olds = replaced(doc.text)
        have = {float(v) for i in items for v in i["cells"].values() if isinstance(v, (int, float))}
        have |= {float(x) for i in items for v in i["cells"].values() if isinstance(v, str) for x in re.findall(r"\d+", v)}       # «Tornillo 6 x 1» no son 6 tornillos
        left = [m.group(0) for s in dict.fromkeys(i["q"] for i in items) for m in _AMOUNTS.finditer(s) if float(m.group(1)) not in have | olds and fold(m.group(2)).split()[0] not in MONTHS       # («28 Dec»)
                and not _MONEY_NEXT.match(fold(s[m.start(2):m.end(2) + 12]))
                and re.search(r"(?<![\d:/.,$€-])" + r"[^\S\n]+".join(map(re.escape, m.group(0).split())), doc.text)]       # (en la tabla de un PDF cada celda va en su línea: «$ 21.900», «Guante»)
        if left:
            return [tr("en esa frase también pone «%s»") % left[0]]
    return []


def rejoin(f, old, new, why, doc):
    """(dato, qué no cuadra) con lo que contestó la primera vez y lo que corrige la segunda, que a veces trae solo el renglón corregido: los que ya estaban bien
    se quedan, y los dudosos de los que no dice nada, también, señalados (si el documento los nombra)."""
    from .tablas import _words, plural
    a, b = old["items"], new["items"]
    texts = [c["key"] for c in f.get("columns") or [] if c["type"] != "numero"]
    name = lambda i: tuple(fold(i["cells"].get(k) or "") for k in texts) if "cells" in i else fold(i["v"])
    if len(b) > len(a) or len(b) == len(a) and {name(i) for i in a if not i.get("bad")} <= {name(i) for i in b}:
        return new, why
    many = lambda i: [v for v in i.get("cells", {}).values() if isinstance(v, (int, float))]
    again = lambda i: any(many(i) == many(x) and any(plural(p, q) for p in _words(" ".join(name(i))) for q in _words(" ".join(name(x)))) for x in b) if texts else False      # «panes» y «pan francés», los mismos 20
    have, good, olds = {name(i) for i in b}, {name(i) for i in a if not i.get("bad")}, replaced(doc.text) if "columns" in f else ()
    void = lambda i: name(i) in good and any(v in olds for v in many(i))      # «en vez de 120, 150»: el de 120 sobra
    bad = [i for i in a if i.get("bad") and i.get("q") and not void(i)]
    fresh = [i for i in b if name(i) not in good]
    keep = [i for i in a if name(i) not in have and not again(i) and (not i.get("bad") or len(fresh) < len(bad) and i in bad)]
    at = {name(i): k for k, i in reversed(list(enumerate(a)))}
    first = next((k for k, i in enumerate(a) if i.get("bad")), len(a))
    items = [i for _, i in sorted([(at[name(i)], i) for i in keep] + [(at.get(name(i), first), i) for i in b], key=lambda x: x[0])]
    left = [i["bad"] for i in items if i.get("bad")] or (missed(f, items, doc) if f["type"] == "filas" else [])
    return {"v": [i["v"] for i in items], "items": items}, left[0] if left else ""


def in_a_line(cols, cells):
    """Un renglón escrito: «120 × Pan francés»."""
    a = [str(cells[c["key"]]) for c in cols if c["type"] == "numero" and cells.get(c["key"]) is not None]
    b = [str(cells[c["key"]]) for c in cols if c["type"] != "numero" and cells.get(c["key"]) not in (None, "")]
    return " × ".join([a[0], ", ".join(b)]) if len(a) == 1 and b else ", ".join(b + a)


_WD = "(?:%s|lun|mar|mie|jue|vie|sab|dom|mon|tues?|wed|thu(?:rs?)?|fri|sat|sun|mer|jeu|ven|sam|dim)" % "|".join(w for w in _WEEKDAY if w not in _ORDINAL)
_AT = r"(?=\s*(?:$|[,.;:!)]|\d|(?:a|as|at|by|um|h|las?|por|en|antes|before|gegen|vers|alle|de la|in the)(?![^\W_])))"
_FOR_DAY = [re.compile(x + _AT) for x in (
    # la línea empieza por el día y su número: «Miércoles 30, 6:00 am»; o dice que es para entonces: «para el miércoles», «entregar mañana», «for the 30th»
    r"^\W*(?:(?:el|the|le|am|il) )?(?P<d>(?:manana )?%s,? \d{1,2})(?![:/.,]?\d)" % _WD,
    r"(?<![^\W_])(?:para|entreg\w*|recog\w*|retir\w*|for|deliver\w*|pick ?up|pour|livr\w*|fur|liefer\w*|per|consegn\w*|ritir\w*)\s*:?\s+(?:(?:el|la|o|a|the|le|den|am|il|este|proximo|next|dia) )*"
    r"(?P<d>(?:manana )?%s(?:,? \d{1,2}(?![:/.,]?\d))?|pasado manana|manana|hoy|tomorrow|today|amanha|hoje|demain|aujourd'hui|morgen|heute|domani|oggi"
    r"|(?:el |the |le |am |il |dia )\d{1,2}(?:st|nd|rd|th)?(?!\d)|\d{1,2} (?:de |of )?(?:%s)(?![^\W_]))" % (_WD, "|".join(MONTHS)))]


_DUE_LINE = re.compile(r"(?i)\W*(?:(?:fecha|d[ií]a|date|day|data|jour|datum|tag|giorno)\s+)?(?:(?:de|del|para|of|for|di|da|do|der|prevista|requested)\s+){0,2}(?:la\s+)?(?:entrega|recogida|retiro|delivery|pick-?\s?up|livraison|retrait|lieferung|lieferdatum|liefertermin|abholung|consegna|ritiro|retirada)"
                       r"(?:\s+(?:date|day|solicitada|prevista|deseada|requested|souhait[ée]e|desejada|richiesta))?\s*[:：|]\s*")


def the_day(doc, form=True):
    """Una nota que solo pone «Miércoles 30»: el modelo no se atreve a decir de qué mes. Si un mensaje corto dice para qué día es, y solo nombra uno, es ese.
    Lo demás («hasta mañana», «mañana te pago», «la segunda vez») no dice para cuándo es el pedido."""
    said = [(l, dates_in(l[m.end():], doc.us)) for l in doc.text.split("\n") for m in [_DUE_LINE.match(l)] if m] if form and len(doc.text) <= 3000 else []      # (form: lo que se pregunta es la entrega)
    if said and len({tuple(ds) for _, ds in said}) == 1 and len(said[0][1]) == 1:       # «Fecha de entrega: 29/12/2026», en un formulario
        return {"v": said[0][1][0].isoformat(), "q": re.sub(r"\s+", " ", said[0][0]).strip()[:420], "p": None, "calc": False}
    if len(doc.text) > 3000 or dates_in(_no_stamps(doc.text), doc.us):
        return None
    ref, told, days, first = doc.near, False, set(), ""
    for l in doc.text.split("\n"):
        m = _STAMP.match(l)
        sent = dates_in(m.group(0), doc.us) if m else None
        if sent:                                                # en un chat de varios días, cada mensaje cuenta desde el suyo
            ref, told = sent[0], True
        t = re.sub(r"\s+", " ", fold(l[m.end():] if m else l)).strip()
        for rx in _FOR_DAY if ref else ():
            for g in rx.finditer(t):
                got = near_days(g.group("d"), ref, told, doc.us)
                got = {d for d in got if abs((d - ref).days) <= 46} if len(got) > 1 else got        # «mar 29»: el martes que viene, no el 29 de marzo
                days |= got
                first = first or l if got else first
    return {"v": next(iter(days)).isoformat(), "q": re.sub(r"\s+", " ", first).strip()[:420], "p": None, "calc": False} if len(days) == 1 else None


def other_day(f, doc):
    """«¿Es para mañana martes 29? (Si es otro día, ignorar)», y la nota pone «Miércoles 30»: el modelo lo ignoró, contestó «no consta» y el pedido entró en la
    cuenta. Si el documento dice su día y es otro, es que no. Que sea el mismo no basta para un sí: puede estar cancelado."""
    if not straight(f):
        return None
    mine = the_day(doc)
    if not mine or not doc.near:
        return None
    asked = {asked_day(f, doc)} - {None}
    # (si además nombra el día que se pregunta, «el 29 no, mejor el 30», que lo diga el modelo)
    return {"v": "no", "q": mine["q"], "p": None} if len(asked) == 1 and next(iter(asked)).isoformat() != mine["v"] and not asked & near_days(_no_stamps(doc.text), doc.near, True, doc.us) else None


def _no_stamps(text):
    return "\n".join(l[m.end():] if m else l for l in text.split("\n") for m in (_STAMP.match(l),))


def check_all(fs, ans, doc):
    """(datos comprobados, {clave: qué no cuadra})."""
    out, bad = {}, {}
    alone = sum(f["type"] == "fecha" for f in fs) == 1          # («Fecha del pedido»: si es la única que se pide y la nota pone «Mañana martes 29», es esa)
    # sin su clave, la respuesta se cortó antes de llegar; en la última que hay, quizá a mitad de los renglones
    lack = lambda k: tr("no contestó") if not isinstance(ans, dict) or k not in ans else tr("puede haber más renglones") if ans.get(CUT) == k else ""
    for f in fs:
        got = ans.get(f["key"]) if isinstance(ans, dict) else None
        if f["type"] == "filas":
            items, b = check_rows(f, got, doc)
            out[f["key"]] = {"v": [i["v"] for i in items], "items": items}
            b = b or lack(f["key"])
            if b:
                bad[f["key"]] = b
        elif f["type"] == "lista":
            items, probs = [], []
            for g in (got if isinstance(got, list) else [got] if got else [])[:MANY_ITEMS]:
                r, b = check(dict(f, type="texto"), g, doc)
                if r["v"] and not any(r["v"] == i["v"] and r["q"] == i["q"] for i in items):
                    items.append(r)
                    if b:
                        r["bad"] = b
                        probs.append(b)
            out[f["key"]] = {"v": [i["v"] for i in items], "items": items}
            probs = probs or [lack(f["key"]) or (tr("puede haber más renglones") if len(items) >= MANY_ITEMS else "")]
            if probs[0]:
                bad[f["key"]] = probs[0]
        else:
            out[f["key"]], b = check(f, got, doc)
            if f["type"] == "fecha" and (out[f["key"]]["v"] is None or b) and (_DELIVERY.search(fold("%s %s" % (f["name"], f["ask"]))) or alone and for_when(f) and not _MADE_ON.search(fold(f["ask"]))):
                mine = the_day(doc, bool(_DELIVERY.search(fold("%s %s" % (f["name"], f["ask"])))))                           # («Mañana martes 29», y el modelo pone el 29 de octubre de 2024)
                out[f["key"]], b = (mine, "") if mine else (out[f["key"]], b)
            if f["type"] == "si_no" and out[f["key"]]["v"] is None:
                mine = other_day(f, doc)
                out[f["key"]], b = (mine, "") if mine else (out[f["key"]], b)
            b = tr("no contestó") if not isinstance(ans, dict) or f["key"] not in ans else b
            if b:
                bad[f["key"]] = b
    return renewal(fs, *sums(fs, out, bad, doc))


def sums(fs, out, bad, doc):
    """Las fechas que no están escritas en el documento, sino que salen de un plazo, las calcula Jayth con la frase citada."""
    names = {f["key"]: fold("%s %s" % (f["name"], f["ask"])) for f in fs if f["type"] == "fecha"}
    ends = [k for k in names if _END.search(names[k]) and not _NOTICE.search(names[k]) and not re.search(r"avis|limite|notif|deadline", names[k])]
    for k in ends + [k for k in names if k not in ends]:                                   # primero cuándo termina: de ahí sale hasta cuándo avisar
        d = out[k]
        if k not in ends and ends and d.get("calc") and _RENEW.search(names[k]) and all(out[e]["v"] is None and e not in bad for e in ends):
            out[k] = {"v": None, "q": "", "p": None}                                       # sin fecha de fin no hay renovación de la que avisar
            bad.pop(k, None)
            continue
        old = one_date(d["v"]) if d["v"] else None
        found = doc.term(old) if k in ends and old and not d["q"] and not doc.has_date(old) else None
        if found:                                                                          # la fecha está bien y el documento lo dice, aunque el modelo no copiara la frase
            d["q"], d["p"] = found
        if not d["q"] or (old and doc.has_date(old)):
            continue
        end = next((one_date(out[e]["v"]) for e in ends if e != k and out[e]["v"] and e not in bad), None)
        got = reckon(d["q"], end, doc.us)
        if got and old and k not in bad and abs((got[0] - old).days) > 1 and not _NOTICE.search(fold(d["q"])) and d.get("spans") and all(tuple(x) in spans(doc.text) for x in d["spans"]):
            bad[k] = tr("de la frase citada sale %s") % got[1]                             # el plazo que usó también está en el documento («dos meses de prueba»,
            continue                                                                       # «doce de duración»): no se cambia una cuenta buena por otra, se mira
        if got:
            d.update(calc=True, how=got[1], v=got[0].isoformat())             # doce meses desde el 1 de agosto: valdría el 31 de julio, pero en todos igual
            bad.pop(k, None)
    return out, bad


def renewal(fs, out, bad):
    """Si no se renueva solo, no hay hasta cuándo avisar para que no se renueve; y si la frase citada dice lo contrario, que lo mire una persona."""
    yes = next((f["key"] for f in fs if f["type"] == "si_no" and _RENEW.search(fold(f["name"] + " " + f["ask"]))), None)
    if not yes or out[yes]["v"] != "no" or yes in bad:
        return out, bad
    for f in fs:
        k = f["key"]
        if f["type"] == "fecha" and out[k]["v"] and _RENEW.search(fold(f["name"] + " " + f["ask"])) and re.search(r"avis|limite|notif|deadline|preavis", fold(f["name"] + " " + f["ask"])):
            if _NOTICE.search(fold(out[k]["q"])) and _RENEW.search(fold(out[k]["q"])) and (spans(out[k]["q"]) or _BUSINESS.search(fold(out[k]["q"]))):
                bad[k] = tr("dice que no se renueva solo, pero hay un plazo para avisar")
            else:
                out[k] = {"v": None, "q": "", "p": None}
                bad.pop(k, None)
    return out, bad


def parse(text):
    """El objeto JSON de una respuesta, aunque venga entre ``` o con algo de texto alrededor. None si no hay."""
    t = (text or "").strip()
    a, b = t.find("{"), t.rfind("}")
    if a < 0:
        return None
    for s in (t[a:b + 1], t[a:]):
        try:
            v = json.loads(s)
            return v if isinstance(v, dict) else None
        except ValueError:
            pass
    return mend(t[a:])


CUT = "\0cortado"


def mend(t):
    """Lo que se entiende de un JSON que se cortó a la mitad: hasta el último elemento completo. En CUT, la clave donde se cortó."""
    ends, open_, text, skip = [], [], False, False
    for i, c in enumerate(t):
        if skip:
            skip = False
        elif text:
            skip, text = c == "\\", c != '"'
        elif c == '"':
            text = True
        elif c in "{[":
            open_.append("}" if c == "{" else "]")
        elif c in "}]":
            if not open_ or open_.pop() != c:
                return None
            ends.append((i + 1, "".join(reversed(open_))))
    for i, close in reversed(ends[-3:]):
        try:
            v = json.loads(t[:i] + close)
        except ValueError:
            continue
        return dict(v, **{CUT: list(v)[-1]}) if isinstance(v, dict) and v else None
    return None


# ---------------------------------------------------------------- un documento
def pieces(text, most):
    """Trozos de como mucho `most` caracteres, cortados entre párrafos y con un poco de lo anterior."""
    if len(text) <= most:
        return [text]
    out, a, lap = [], 0, min(1500, most // 10)
    while a < len(text):
        b = min(len(text), a + most)
        if b < len(text):
            c = max(text.rfind("\n", a + most // 2, b), text.rfind(". ", a + most // 2, b))
            b = c + 1 if c > 0 else b
        out.append(text[a:b])
        if b >= len(text):
            break
        a = max(a + 1, b - lap)
    return out


def review_one(name, text, fs, extra, ask, most, own="", now=None, sure=False):
    """Revisa un documento. `ask(mensajes, esquema)` devuelve el texto del modelo. → (datos, {clave: qué no cuadra})."""
    doc, sys_ = Doc(text), {"role": "system", "content": system(fs, extra, own)}
    doc.near, doc.sure = now or said_today("", extra), sure     # («hoy es…», y no «clientes desde 2019»)
    parts, found, i = pieces(text, most), [], 0
    while i < len(parts):
        part = parts[i]
        head = "Documento: %s%s\n\n" % (name, " (parte %d de %d)" % (i + 1, len(parts)) if len(parts) > 1 else "")
        msgs = [sys_, {"role": "user", "content": head + part}]
        reply = ask(msgs, schema(fs))
        ans = parse(reply)
        if isinstance(ans, dict) and len(part) > 1500 and len(parts) < 40 and any(f["type"] == "filas" and (ans.get(CUT) == f["key"] or isinstance(ans.get(f["key"]), list) and len(ans[f["key"]]) >= MANY_ROWS) for f in fs):
            parts[i:i + 1] = pieces(part, len(part) // 2 + 1)      # una factura de cien líneas: en dos mitades
            continue
        i += 1
        data, bad = check_all(fs, ans or {}, doc)
        if bad:                                                 # el documento ya está leído: preguntar otra vez cuesta poco
            again = [f for f in fs if f["key"] in bad]
            # (de los renglones, todo lo que no cuadra: diciéndole solo lo primero, corregía ese renglón y los demás se quedaban igual)
            whys = lambda k: "; ".join(list(dict.fromkeys([bad[k]] + [i["bad"] for i in data[k].get("items") or () if i.get("bad")]))[:8])
            msgs += [{"role": "assistant", "content": reply or "{}"},
                     {"role": "user", "content": "Al comprobarlo con el documento, esto no cuadra:\n%s\nVuelve a mirarlo y contesta otra vez solo esos datos. Copia la cita letra por letra; si el dato no "
                      "está, dilo con «%s»." % ("\n".join("- %s: %s" % (f["key"], whys(f["key"])) for f in again), NONE)}]
            d2, b2 = check_all(again, parse(ask(msgs, schema(again))) or {}, doc)
            for f in again:
                k = f["key"]
                doubts = lambda d: sum(bool(x.get("bad")) for x in d.get("items") or ())
                if f["type"] in ("lista", "filas"):
                    d2[k], b = rejoin(f, data[k], d2[k], b2.pop(k, None), doc)
                    if b:
                        b2[k] = b
                if k not in b2 or d2[k]["v"] and (not data[k]["v"] or len(d2[k].get("items") or ()) > len(data[k].get("items") or ()) or doubts(d2[k]) < doubts(data[k]) and len(d2[k]["items"]) == len(data[k]["items"])):
                    data[k] = d2[k]
                    bad.pop(k, None)
                    if k in b2:
                        bad[k] = b2[k]
            data, bad = renewal(fs, *sums(fs, data, bad, doc))     # unos datos dependen de otros: con lo corregido, se vuelve a mirar todo junto
        found.append((data, bad))
    return tally(fs, *(found[0] if len(found) == 1 else merge(fs, found, ask, sys_)), doc)


def merge(fs, found, ask, sys_):
    """Une lo que salió de cada parte de un documento largo; si dos partes dicen cosas distintas, decide el modelo con las dos frases."""
    out, bad, doubt = {}, {}, []
    for f in fs:
        k = f["key"]
        if f["type"] in ("lista", "filas"):
            items = []
            for d, _ in found:                                  # (las partes se pisan un poco: lo que sale en dos es lo mismo, salvo que una lo traiga más veces)
                have, times = [(i["q"], i["v"]) for i in items], {}
                for i in d[k]["items"]:
                    one = (i["q"], i["v"])
                    times[one] = times.get(one, 0) + 1
                    if times[one] > have.count(one):
                        items.append(i)
            out[k] = {"v": [i["v"] for i in items], "items": items}
            b = next((i["bad"] for i in items if i.get("bad")), None) or next((b[k] for _, b in found if b.get(k)), None)
            if b:
                bad[k] = b
            continue
        got = [(d[k], b.get(k)) for d, b in found if d[k]["v"] not in (None, "")]
        mute = next((b[k] for d, b in found if d[k]["v"] in (None, "") and b.get(k)), None)        # de una parte no contestó: puede que ahí lo cambie
        if mute:
            bad[k] = mute
        good = [g for g in got if not g[1]] or got
        if not good:
            out[k] = found[0][0][k]
            continue
        out[k], b = good[-1]                                    # sin más datos, lo último del documento
        if b:
            bad[k] = b
        if len({str(g[0]["v"]) for g in good}) > 1:
            doubt.append((f, [g[0] for g in good]))
    for f, opts in doubt:
        q = "De partes distintas del mismo documento salen valores distintos para «%s» (%s). ¿Cuál vale para el documento entero?\n%s\nContesta con el número." % (
            f["name"], f["ask"] or f["name"], "\n".join("%d. %s — «%s»" % (i + 1, o["v"], o["q"]) for i, o in enumerate(opts)))
        r = parse(ask([sys_, {"role": "user", "content": q}], {"type": "object", "properties": {"opcion": {"type": "integer", "minimum": 1, "maximum": len(opts)}},
                                                               "required": ["opcion"], "additionalProperties": False})) or {}
        n = r.get("opcion")
        if isinstance(n, int) and 1 <= n <= len(opts):
            out[f["key"]] = opts[n - 1]
    return out, bad


# ---------------------------------------------------------------- lo ya revisado, en disco
class Store:
    def __init__(self, fs, extra, model):
        self.dir = os.path.join(paths.DATA, "revisiones")
        key = json.dumps([[f["key"], f["type"], f["ask"]] + ([[[c["key"], c["type"], c.get("options")] for c in f["columns"]]] if f.get("columns") else []) for f in fs] + [extra or "", model or ""], ensure_ascii=False)
        self.path = os.path.join(self.dir, hashlib.sha1(key.encode("utf-8")).hexdigest()[:16] + ".jsonl")
        self.lock, self.done = threading.Lock(), {}
        try:
            with open(self.path, encoding="utf-8") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                        self.done[r["f"]] = r
                    except (ValueError, KeyError):              # una línea a medias (se cortó la luz al escribirla)
                        pass
        except OSError:
            pass

    @staticmethod
    def sig(p):
        try:
            st = os.stat(p)
            return "%d-%d" % (st.st_size, int(st.st_mtime))
        except OSError:                                         # lo han borrado o movido mientras tanto
            return ""

    def get(self, p):
        r = self.done.get(os.path.normcase(p))
        return r if r and r.get("sig") == self.sig(p) and not r.get("error") else None

    def put(self, p, data, bad, secs, error="", seen="", mark="", clue=None):
        r = {"f": os.path.normcase(p), "sig": self.sig(p), "data": data, "bad": bad, "s": round(secs, 1)}
        if seen:                                                # no salió ningún dato: lo que dice, para que se vea por qué
            r["seen"] = seen
        if mark:                                                # cancela o corrige a otro
            r["mark"] = mark
        if clue and any(clue.values()):
            r["clues"] = clue
        if error:
            r["error"] = error
        with self.lock:
            self.done[r["f"]] = r
            os.makedirs(self.dir, exist_ok=True)
            with open(self.path, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        return r

    def forget(self):
        self.done = {}
        try:
            os.remove(self.path)
        except OSError:
            pass

    def tidy(self):
        try:
            for f in os.listdir(self.dir):
                p = os.path.join(self.dir, f)
                if time.time() - os.path.getmtime(p) > KEEP_DAYS * 86400:
                    os.remove(p)
        except OSError:
            pass


# ---------------------------------------------------------------- la tabla
def text_of(path, stop=None, look=None):
    """El texto de un documento. `look(ruta)` es mirar la imagen con el modelo, si sabe ver: en una nota escrita a mano o una foto con pocas
    palabras acierta mucho más que el reconocimiento de texto, que está hecho para letra impresa (y en una página llena es más rápido)."""
    from . import lectura
    ext = os.path.splitext(path)[1].lower()
    if ext in lectura.EXTS:
        return lectura.full_text(path, True, stop)
    if ext in IMAGES:
        got = lectura.ocr_images([path], stop)
        text = (got[0] if got else "") or ""
        return look and len(text) < 600 and not (stop is not None and stop.is_set()) and look(path) or text
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1")


def sheet_of(f):
    from .tablas import sheet_name
    return sheet_name(re.sub(r"[\[\]:*?/\\]", " ", f["name"]).strip() or "Filas", {tr("Revisión").lower(), tr("Citas").lower()})


def show(f, d):
    v = d.get("v") if d else None
    if f["type"] in ("lista", "filas"):
        return " · ".join(v or [])
    if f["type"] == "si_no" and v in ("sí", "no"):
        return tr("sí") if v == "sí" else tr("no")
    return "" if v is None else v


_KIND = re.compile(r"(?:(?:contrato|acuerdo|convenio|contract|agreement|contrat|accord|acordo|contratto|accordo|vertrag)(?: marco)? (?:de prestacion )?(?:de|del|para|of|for|du|da|do|di|pour|fur|uber)(?: (?:la|el|los|las))? )(?=\S{4})")


def kindred(v):
    """Con qué se compara un texto con los demás de su columna: «Contrato de publicidad» y «PUBLICIDAD.» son lo mismo; «No aprobado» y «Aprobado», no."""
    t = re.sub(r"\s+", " ", re.sub(r",(?=\s)", "", initials(fold(v)))).strip(" .")
    return _KIND.sub("", t) if _KIND.match(t) else re.sub(r" (?:agreement|contract)$", "", t)


_NOTES = re.compile(r"(?:notas?|observac\w*|observaco\w*|osservazion\w*|comentari\w*|comment\w*|detalles?|details?|aclaraci\w*|notes?|remar(?:k|que)s?|bemerkung\w*|anmerkung\w*|hinweis\w*)(?![^\W_]).*|備考|备注|メモ")


def lift(fs, rows, some=False):
    """(datos, documentos) con lo que el modelo pidió dentro de cada renglón y es del documento entero (el cliente, la hora) puesto como un dato suyo. Sin
    eso no se veía qué pedidos eran del mismo cliente ni cuál corrige, repite o cancela a otro, y se sumaban todos. Solo lo que en cada documento vale
    igual en todos sus renglones. some: que no importe si alguno trae varios (un Excel con los pedidos de varios clientes); ese se queda sin el dato."""
    if not any(f["type"] == "filas" for f in fs):
        return fs, rows
    names, keys, out, moved = {fold(f["name"]) for f in fs}, {f["key"] for f in fs}, [], {}
    rows = [(n, dict(r, data=dict(r.get("data") or {}))) for n, r in rows]
    for f in fs:
        items = {n: got for n, r in rows for got in [(r["data"].get(f["key"]) or {}).get("items")] if got} if f["type"] == "filas" else {}
        mine = {c["key"] for c in f.get("columns") or [] if c.get("options") or _ITEM.fullmatch(fold(c["name"]))}
        for c in f["columns"] if items and mine else ():
            name = fold(c["name"])
            if c["key"] in mine or c["type"] == "numero" or name in names or any(rx.fullmatch(name) for rx in (_QTY, _EACH, _NOTES)):
                continue
            vals = {n: [i["cells"].get(c["key"]) for i in got] for n, got in items.items()}
            same = {n: v[0] for n, v in vals.items() if len({fold(x) for x in v}) == 1}
            if len(same) < len(vals) and not some or not any(v not in (None, "") and len(vals[n]) > 1 for n, v in same.items()):
                continue
            key = c["key"] if c["key"] not in keys else c["key"] + "_doc"
            keys.add(key)
            names.add(name)
            moved.setdefault(f["key"], set()).add(c["key"])
            out.append({"name": c["name"], "key": key, "type": c["type"], "ask": ""})
            for n, r in rows:
                if n in same:
                    r["data"][key] = {"v": same[n] if same[n] != "" else None, "q": "", "p": None, "lifted": True}
        out.append(f)
        if moved.get(f["key"]) and not some:
            cols = [c for c in f["columns"] if c["key"] not in moved[f["key"]]]
            out[-1] = dict(f, columns=cols)
            for n in items:
                got = [dict(i, cells={c["key"]: i["cells"].get(c["key"]) for c in cols}, v=in_a_line(cols, i["cells"])) for i in items[n]]
                r = next(r for m, r in rows if m == n)
                r["data"][f["key"]] = dict(r["data"][f["key"]], items=got, v=[i["v"] for i in got])
    return out, rows


def together(fs, rows):
    """Los documentos, mirados juntos: el mismo dato escrito igual en todos («PUBLICIDAD», «contrato de publicidad» y «publicidad» son uno para
    filtrar la tabla) y señalado lo que se sale de lo normal: el dato que tienen casi todos menos este, o la cifra a la que parece faltarle un cero."""
    rows = [(n, dict(r, data={k: dict(v, items=[dict(i) for i in v["items"]]) if v.get("items") else dict(v) for k, v in (r.get("data") or {}).items()}, bad=dict(r.get("bad") or {}))) for n, r in rows]
    fine = [r for _, r in rows if not r.get("error") and r["data"]]

    def up(s):
        return s[:1].upper() + s[1:] if isinstance(s, str) and s[1:2].islower() and not _ADDRESS.search(s) else s
    for f in fs:
        k = f["key"]
        cells = [r["data"][k] for r in fine if k in r["data"]]
        if f["type"] == "filas":
            continue
        if f["type"] == "lista":
            for d in cells:
                for i in d.get("items") or []:
                    i["v"] = up(i["v"])
                d["v"] = [i["v"] for i in d.get("items") or []] or d["v"]
            continue
        got = [d["v"] for d in cells if d["v"] not in (None, "")]
        if f["type"] == "texto":
            ways = {}
            for v in got:
                c = ways.setdefault(kindred(v), {})
                c[v] = c.get(v, 0) + 1
            for d in cells:
                if d["v"] not in (None, ""):
                    c = ways[kindred(d["v"])]
                    d["v"] = up(max(sorted(c), key=lambda w: (c[w], not w.isupper(), -len(w))))
        if len(cells) < 12:
            continue
        if len(got) < len(cells) <= len(got) + max(1, len(cells) // 10):
            for r in fine:
                if k in r["data"] and r["data"][k]["v"] in (None, ""):
                    r["bad"].setdefault(k, tr("casi todos los demás lo tienen y aquí no se encontró"))
        nums = sorted(abs(v) for v in got if isinstance(v, (int, float)) and v)
        if f["type"] == "numero" and len(nums) >= 12:
            lo, hi = nums[len(nums) // 10] / 100, nums[-1 - len(nums) // 10] * 100
            for r in fine:
                v = (r["data"].get(k) or {}).get("v")
                if isinstance(v, (int, float)) and v and not lo <= abs(v) <= hi:
                    r["bad"].setdefault(k, tr("muy distinto del de los demás: ¿falta o sobra algún cero?"))
    return rows


def settled(fs, rows):
    """Sin las dudas que ya no importan: las de un documento que no cuenta («cancelen las galletas» no dice cuántas), y la cifra vieja en el que la corrige
    («150 en vez de 120»). Con ellas el modelo le preguntaba al usuario el precio de un pedido cancelado. Cambia las filas, que ya son una copia."""
    drop = dict(settle(fs, rows)) if len(rows) <= 200 else {}
    if not drop:
        return rows
    info, was = dict(rows), tr("en esa frase también pone «%s»").split("%s")[0]
    olds = {}                                                   # {el que corrige: las cantidades del corregido}
    for n, why in drop.items():
        by = next((m for m in info if why == tr("lo corrige %s") % os.path.basename(m)), None)
        if by:
            olds.setdefault(by, set()).update(v for d in info[n]["data"].values() for i in d.get("items") or [] for v in i["cells"].values() if isinstance(v, (int, float)))
    for n, r in rows:
        if n in drop:
            r["bad"] = {}
            for d in r["data"].values():
                for i in d.get("items") or []:
                    i.pop("bad", None)
        elif n in olds:
            def left(s):
                return "; ".join(x for x in s.split("; ") if not (x.startswith(was) and (m := re.match(r"\d[\d.,]*", x[len(was):])) and _readings(m.group(0)) & olds[n]))
            r["bad"] = {k: v for k, s in r["bad"].items() for v in [left(s)] if v}
            for d in r["data"].values():
                for i in d.get("items") or []:
                    if i.get("bad"):
                        i["bad"] = left(i["bad"])
    return rows


_TODAY = re.compile(r"(?<![^\W_])(?:hoy es|today is|hoje e|oggi e|heute ist|aujourd'hui,? (?:c'est|nous sommes)(?: le)?)\s+([^.;\n]{4,60})")


def said_today(said, extra=""):
    """Desde qué día se cuentan «mañana» y «el martes 29»: el que el usuario dice que es hoy; si no lo dice, el que venga en el contexto o en su mensaje («son
    los pedidos del lunes 7 de septiembre de 2026»), y si solo habla de «mañana», el del equipo. None si no nombra ninguno: los mensajes pueden ser de hace años."""
    if _TODAY.search(fold(said or "")):
        return today(said)

    def near(t):
        d = min(dates_in(t or ""), key=lambda d: abs((d - datetime.date.today()).days), default=None)       # (y no «clientes desde 2019»)
        for rx, n in _SOON[1:] if d else ():                    # «los pedidos para mañana, martes 29 de diciembre»: hoy es 28
            if any(re.match(r"(?:'s)?[,:(\s]+(?:(?:el|dia|the|le|den|il|of|del?|pedidos?|orders?|commandes?|%s|%s)[,.]?\s+){0,4}(?:%d-0?%d-|%d/)?0?%d(?!\d)" % ("|".join(_WEEKDAY), "|".join(MONTHS), d.year, d.month, d.month, d.day), fold(t)[m.end():]) for m in rx.finditer(fold(t))):
                return d - datetime.timedelta(days=n)
        return d
    return near(extra) or ((near(said) or datetime.date.today()) if some_day(said or "") else None)


def sure_today(said, extra=""):
    """¿Se sabe de verdad qué día es hoy? Si lo dice el usuario, o si no hay más fecha que la del equipo; no si sale de una fecha cualquiera que haya nombrado."""
    return bool(_TODAY.search(fold(said or ""))) or not dates_in(extra or "") and not dates_in(said or "")


# ya dice que hay algo que aclarar
_TO_CLEAR = re.compile(r"[?？]|pendient|consult|aclar|comproba(?:ndo|r)\b|verifica(?:ndo|r)\b|\bduda|\bfalta|no (?:dice|indica|sabemos|pone)|doubt|missing|unclear|por confirmar|no (?:tenemos|esta|aparece|hacemos|vendemos|disponemos)|pending|clarif|let us know|not (?:available|on our)|we do(?:n't| not)|esclare|nao (?:temos|esta)|a precis|n'avons pas|"
                       r"offen|klar(?:en|ung)|nicht (?:im|verfugbar)|haben wir nicht|chiari|non (?:abbiamo|e )|確認|未定|确认|待定|"
                       r"revisando(?! tu pedido)|averigu|mirando|contactaremos|nos pondremos en contacto|checking|look(?:ing)? into|get back to|entraremos em contato|nous verifions|reviendrons|contacterons|prufen|melden uns|verifichiamo|contatteremo|ricontatt|"
                       r"(?:confirm|avis|dir|escrib|respond|let you|bestatig|diciamo|informar)\w*(?: \w+){0,4} (?:luego|pronto|despues|mas tarde|en breve|enseguida|later|soon|shortly|em breve|logo|bientot|plus tard|spater|bald|presto|piu tardi)\b")


def unclear(text, doubts):
    """Los que un documento da por hechos y siguen por comprobar: doubts [(nombre, qué pasa)]. Se mira lo que dice de cada uno, hasta el siguiente nombre."""
    lines, out = [fold(l) for l in text.split("\n") if l.strip()], []
    for who, why in doubts:
        k = next((k for k, l in enumerate(lines) if len(fold(who)) > 2 and re.search(r"(?<![^\W_])%s(?![^\W_])" % re.escape(fold(who)), l)), None)
        if k is not None:
            said = [lines[k]] + (lines[k - 1:k] if k and re.match(r"[-*•]|\d+[.)]", lines[k]) else [])      # («Por aclarar:», y debajo la lista)
            for l in lines[k + 1:k + 6] if len(lines[k]) < 80 else ():       # el nombre era un título: su mensaje va debajo
                if re.match(r"#|\*\*|[-_*]{3}|\|", l):
                    break
                said.append(l)
            if not _TO_CLEAR.search(" ".join(said)):
                out.append((who, why))
    return out


def today(said=""):
    """El día de hoy: el que dice el usuario («Hoy es lunes 28 de diciembre de 2026, prepara lo de mañana») o el del equipo."""
    m = _TODAY.search(fold(said))
    now = datetime.date.today()
    ds = dates_in(m.group(1)) or sorted(near_days(re.split(r",? (?:y|and|e|et|und|prepar\w*) ", m.group(1))[0], now)) if m else []      # («hoy es lunes 28 de diciembre», sin el año)
    return ds[0] if ds else now


def asked_lists(request, fs, ask):
    """Las listas que pide el usuario («dime cuáles vencen entre enero y marzo»), sacadas de su mensaje. Se le pregunta aparte al modelo, con la
    respuesta atada a las columnas que hay: si se deja en sus manos pedirlas al llamar a la herramienta, un modelo pequeño lo olvida y contesta a ojo."""
    if not (request or "").strip():
        return []
    text = {"type": "string", "maxLength": 40}
    item = {"type": "object", "properties": {"nombre": {"type": "string", "maxLength": 31}, "columna": {"type": "string", "enum": [f["name"] for f in fs]}, "desde": text, "hasta": text, "contiene": text},
            "required": ["nombre", "columna", "desde", "hasta", "contiene"], "additionalProperties": False}
    q = ("Hoy es %s. Un usuario pidió esto sobre muchos documentos:\n«%s»\n\nDe cada documento ya se saca una tabla con estas columnas:\n%s\n\n¿Qué listas de documentos pide que se le digan? "
         "Una por cada «cuáles…» de su mensaje. En cada una: «nombre», un título corto con espacios (como «Vencen de enero a marzo»); «columna», la que decide si un documento entra (si pregunta en cuáles hay que avisar entre dos fechas, la de la fecha de aviso; "
         "si pregunta cuáles vencen, la de la fecha de fin); «desde» y «hasta», los límites, los dos incluidos (fechas AAAA-MM-DD; en números, solo la cifra), o vacíos; «contiene», el texto que debe tener, "
         "o vacío. Si no pide ninguna lista, déjalo vacío. Contesta solo con JSON: {\"listas\": […]}"
         % (today(request).isoformat(), request.strip()[:3000], "\n".join("- %s (%s)" % (f["name"], f["type"]) for f in fs)))
    got = (parse(ask([{"role": "user", "content": q}], {"type": "object", "properties": {"listas": {"type": "array", "items": item, "maxItems": 5}}, "required": ["listas"], "additionalProperties": False})) or {}).get("listas")
    out, names = [], {f["name"] for f in fs}
    for g in got if isinstance(got, list) else []:
        if isinstance(g, dict) and g.get("columna") in names - {tr("Para cuándo")}:       # (qué es para otro día ya lo dice Jayth: ver other_days)
            title = re.sub(r"[_\s]+", " ", str(g.get("nombre") or g["columna"])).strip()
            one = {"name": title[:1].upper() + title[1:], "field": g["columna"], "from": g.get("desde"), "to": g.get("hasta"), "equals": g.get("contiene")}
            f = next(f for f in fs if f["name"] == g["columna"])
            if f["type"] in ("si_no", "texto", "lista", "filas"):   # entre dos fechas no hay nada en una columna de sí o no
                one["from"] = one["to"] = ""
                if one["equals"] and not _stems(one["name"]) & _stems("%s %s %s" % (f["name"], f.get("ask") or "", one["equals"])):
                    one["name"] = ("%s (%s)" % (f["name"], one["equals"]))[:31]       # «Faltas de ingredientes» para los que son de mañana: el nombre engaña
            twin = next((x for x in out if all((x[k] or "") == (one[k] or "") for k in ("field", "from", "to", "equals"))), None)
            if twin:                                            # la misma lista con dos nombres: ninguno de los dos dice lo que es
                twin["name"] = re.sub(r"\s+", " ", "%s %s" % (f["name"], one["equals"] or " – ".join(dict.fromkeys(str(x) for x in (one["from"], one["to"]) if x))))[:31].strip()
            elif one["from"] or one["to"] or one["equals"]:     # sin ninguna condición serían todos
                out.append(one)
    return out


def _stems(s):
    return {w[:5] for w in re.findall(r"\w{4,}|[^\x00-\u02ff]", fold(s))}


_BILL_NO = re.compile(r"(?<![^\W_])(?:factur[ae]s?|invoices?|faturas?|rechnung\w*|fattur[ae]|recibos?|receipts?)(?![^\W_])|請求書|发票|發票")
_IS_NO = re.compile(r"(?<![^\W_])(?:numeros?|number|nummer|n|no|nr|num|ref(?:erencia|erence|erenz)?|folio|codigo|code)(?![^\W_])|番号|号码|编号")
_NET = re.compile(r"(?<![^\W_])(?:subtotal|sub total|base(?: imponible| gravable)?|neto|valor neto|net(?: amount)?|netto\w*|hors taxes?|ht|imponibile|importe sin iva|total sin iva)(?![^\W_])|小計|小计|税抜|不含税")
_TAX = re.compile(r"(?<![^\W_])(?:iva|igv|itbis|itbms|impuestos?|tax(?:es)?|vat|gst|tva|mwst|ust|umsatzsteuer|imposta|impostos?|icms)(?![^\W_])|消費税|税额|増値税|增值税")
_GRAND = re.compile(r"(?<![^\W_])(?:total(?:es|e)?|importe total|total a pagar|gesamt\w*|totale)(?![^\W_])|合計|合计|总计")
_MISSUM = re.compile(r"(?<![^\W_])(?:mal (?:sumad\w*|la suma|las sumas|hech\w* la suma)|sum(?:a|an|as|en) mal|mal suma\w*|no (?:me |les? )?(?:cuadr\w*|sum(?:a|an)(?! a))|que cuadren|error(?:es)? (?:de|en la) suma|wrong (?:total|sum)\w*|(?:not|n.t) add(?:s|ed)? up|(?:check|verify|make sure|whether|if) (?:\w+ ){0,6}add(?:s|ed)? up|(?:erros?|errado) (?:de|na) soma|somme fausse|falsch (?:summiert|addiert)|somma sbagliata)")


_BY_EACH = re.compile(r"(?<![^\W_])(?:a|de|por|to|by|from|per|para|von|an|pro|di|da)?\s*(?:cada|each|every|chaque|jede\w*|ogni|por|by|per|par|pro)\s+(\w+)")


def bill_rows(fs):
    """El dato que son facturas puestas en renglones («Facturas», con su número, cuándo vence y su total), o None. Un documento puede traer una o varias."""
    from .tablas import _DUE
    rows = [f for f in fs if f["type"] == "filas"]
    if len(rows) != 1 or _grand([f for f in fs if f["type"] == "numero"]):
        return None
    cs, ns = rows[0]["columns"], [fold(c["name"]) for c in rows[0]["columns"]]
    goods = any(c.get("options_from") or c.get("options") or _ITEM.fullmatch(n) and not _IS_NO.fullmatch(n) or _QTY.fullmatch(n) or re.match(r"concept|descrip|detail|ligne|zeile|linea", n) for c, n in zip(cs, ns))
    if goods or not _grand([c for c in cs if c["type"] == "numero"]):
        return None
    if any(_BILL_NO.search(n) for n in ns + [fold(rows[0]["name"])]):
        return rows[0]
    # sin la palabra «factura», solo si no hay ningún texto que no se sepa qué es («Medicamento», con su vencimiento y su total, es lo que se pide)
    known = lambda n: _bill_no(n) or any(rx.search(n) for rx in (_BUYER, _SELLER, _WHO, _ISSUER, _DUE, _NOTES)) or re.search(r"(?<![^\W_])(?:nit|cif|nif|rut|rfc|ruc|estado|status|moneda|currency)(?![^\W_])", n)
    return rows[0] if any(_DUE.search(n) for n in ns) and all(known(n) for c, n in zip(cs, ns) if c["type"] == "texto") else None


def _no_of(n):
    """«Nº de factura», «Factura Nro.» o «Invoice #» → con «numero», para reconocerlos todos igual. n: ya sin tildes."""
    return re.sub(r"\s+", " ", re.sub(r"(?<![^\W_])(?:nros?|num|no?)\s*[.ºª°]+|(?<![^\W_])nros?(?![^\W_])|n[ºª°]|[#№]", " numero ", n)).strip(" .:")


_VOUCHER = re.compile(r"(?<![^\W_])(?:ncf|e-?ncf|cufe|cfdi|folio fiscal|comprobantes?(?: fiscal)?|nota fiscal|nfs?-?e?|inv|fact|belegn(?:umme)?r|numero (?:da|de la) nota|albaran|cuenta de cobro)(?![^\W_])|請求番号|请求书|発票|发票号|發票號|发票代码|伝票")


def _bill_no(n):
    """¿Es el número de la factura? n: el nombre del dato, ya sin tildes."""
    n = _no_of(n)
    is_no = _IS_NO.search(n) or re.search(r"(?<![^\W_])id(?![^\W_])", n)
    return bool(_BILL_NO.search(n) and (is_no or _BILL_NO.fullmatch(n)) or _IS_NO.fullmatch(n) or _VOUCHER.search(n) and not _GRAND.search(n) and not re.search(r"fecha|date|data|datum|emisor|tipo|type|de pago|payment|vencid", n))


def _with_more(raw, fs, more, first=False):
    """raw con los datos `more` que faltan: sueltos o, si las facturas van en renglones, en cada renglón."""
    keep = raw if isinstance(raw, list) else [{k: f[k] for k in ("name", "type", "ask", "columns", "options_from") if f.get(k)} for f in fs]
    rows = bill_rows(fs)
    if not rows:
        return more + keep if first else keep + more
    cs = [{k: c[k] for k in ("name", "type", "options_from", "loose") if c.get(k)} for c in rows["columns"]]
    new = [{"name": m["name"], "type": m["type"]} for m in more]
    one = {"name": rows["name"], "type": "filas", "ask": ("%s %s" % (rows["ask"], " ".join("%s: %s" % (m["name"], m["ask"]) for m in more))).strip()[:600], "columns": new + cs if first else cs + new}
    return [one if f is rows else {k: f[k] for k in ("name", "type", "ask", "columns", "options_from") if f.get(k)} for f in fs]


_SETTLE = re.compile(r"(?<![^\W_])(?:pagad\w*|pagos?|pagamentos?|pagat\w*|pagamenti|pendientes?|pendentes?|debemos|debo|adeud\w*|cobrad\w*|repetid\w*|duplicad\w*|(?:un)?paid|payments?|owe[ds]?|outstanding|duplicate\w*|em aberto|paye\w*|"
                     r"impaye\w*|paiements?|doublons?|(?:un)?bezahlt\w*|zahlung\w*|doppelt\w*|doppi\w*|duplicat\w*)(?![^\W_])|未払|支払|重複|二重|未付|付款|重复")


def with_number(raw, said):
    """Para saber qué facturas están pagadas, o cuál viene dos veces, hace falta su número: sin él no hay por dónde cruzarlas con los pagos."""
    fs, say = fields(raw), fold(said)
    rows = bill_rows(fs)
    mine = fs + ((rows or {}).get("columns") or [])
    settle = _BILL_NO.search(say) and _SETTLE.search(say)
    if not (settle or rows) or not _grand([f for f in mine if f["type"] == "numero"]) or len(mine) > 20:
        return raw
    more, names = [], [fold(f["name"]) for f in mine if f["type"] in ("texto", "numero")]
    if settle and not any(_bill_no(n) for n in names):
        more.append({"name": tr("Número de factura"), "type": "texto", "ask": "¿Cuál es el número o el código de la factura? Cópialo como está."})
    # de quién es, si nadie lo pregunta y lo quiere por proveedor o por cliente
    each = [m.group(1) for m in _BY_EACH.finditer(say)]
    seller, buyer = (any(rx.fullmatch(w) for w in each) for rx in (_SELLER, _BUYER))
    seller, buyer = (seller, buyer) if seller or buyer else (bool(_SELLER.search(say)), bool(_BUYER.search(say)))
    if seller != buyer and not any((_BUYER.search(n) or _SELLER.search(n) or _WHO.search(n) or _ISSUER.search(n)) and not _GRAND.search(n) for n in names):
        more.append({"name": tr("Proveedor"), "type": "texto", "ask": "¿Quién cobra la factura? El nombre, como aparece."} if seller else {"name": tr("Cliente"), "type": "texto", "ask": "¿A quién se le cobra la factura? El nombre, como aparece."})
    return _with_more(raw, fs, more[::-1], True) if more else raw


def with_sum(raw, said):
    """Si pide que se le avise de las que suman mal, hacen falta el subtotal y el impuesto, y no solo el total."""
    fs = fields(raw)
    nums = [f for f in fs + ((bill_rows(fs) or {}).get("columns") or []) if f["type"] == "numero"]
    names = [fold(f["name"]) for f in nums]
    if not _MISSUM.search(re.sub(r"\s+", " ", fold(said))) or not _grand(nums) or len(fs) > 20:
        return raw
    more = []
    if not any(_NET.search(n) for n in names):
        more.append({"name": tr("Subtotal"), "type": "numero", "ask": "¿Cuál es el subtotal, antes de impuestos? Cópialo como está, no lo calcules."})
    if not any(_TAX.search(n) for n in names):
        more.append({"name": tr("Impuesto"), "type": "numero", "ask": "¿Cuánto suman los impuestos (IVA u otro), en dinero y no en porcentaje? Cópialo como está, no lo calcules."})
    return _with_more(raw, fs, more) if more else raw


def _grand(nums):
    """El dato que es el total de la factura, aunque se llame «Monto» o «Importe»."""
    got = [f for f in nums if _GRAND.search(fold(f["name"])) and not _NET.search(fold(f["name"]))]
    # «Total IVA» es un impuesto; «Total con IVA» es el total
    return [f for f in got if not _TAX.search(fold(f["name"])) or re.search(r"(?<![^\W_])(?:con|mas|inclu\w*|with|incl|inkl|mit|ttc|compris\w*|com|avec)(?![^\W_])|\+", fold(f["name"]))] or got or [f for f in nums if re.fullmatch(r"(?:monto|importe|valor|amount|montant|betrag|importo)", fold(f["name"]))]


_ISSUER = re.compile(r"(?<![^\W_])(?:emisor|empresa|compania|company|firma|razon social|vende(?:dor|ur)|venditore|verkaufer|seller|issuer|emitente|emetteur|aussteller|emittente|societe|negocio|taller|nombre|name|nome|nom)(?![^\W_])|会社|公司|発行者")


# el tanto por ciento («Tipo de IVA») no es dinero, y lo retenido se resta
_RATE = re.compile(r"(?<![^\W_])(?:tipo|tasa|porcentaje|percent\w*|pct|rate|aliquota|taux|steuersatz|prozent\w*)(?![^\W_])|%|税率")
_HELD = re.compile(r"(?<![^\W_])(?:reten\w*|rete(?:iva|ica|fuente)|withh\w*|ritenut\w*|einbehalt\w*)(?![^\W_])|源泉")


def _sides(fs):
    """(subtotal, [impuestos], total) de una factura, o None si falta alguno. Con un descuento o una retención de por medio, la cuenta es otra."""
    nums = [f for f in fs if f["type"] == "numero" and not _RATE.search(fold(f["name"]))]
    grand, net = _grand(nums), [f for f in nums if _NET.search(fold(f["name"]))]
    tax = [f for f in nums if _TAX.search(fold(f["name"])) and not _NET.search(fold(f["name"])) and f not in grand]
    return (net[0], tax, grand[0]) if len(net) == 1 and tax and len(grand) == 1 and len(nums) == 2 + len(tax) and not any(_HELD.search(fold(f["name"])) for f in nums) else None


def _near(a, b):
    return abs(a - b) <= (1.01 if abs(b) >= 10000 else 0.05)


def _by_rate(vs, total):
    """«IVA: 21» es el tanto por ciento."""
    return len(vs) == 2 and 0 < vs[1] <= 30 and _near(vs[0] * (1 + vs[1] / 100), total)


def _gap(vs, total):
    """Cuánto se separa el total de lo que suman el subtotal y los impuestos: 0 si cuadra, None si falta algún dato."""
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vs + [total]) or not any(vs):
        return None
    return 0 if _near(sum(vs), total) or _by_rate(vs, total) else sum(vs) - total


# lo que hace que el total no sea el subtotal más los impuestos: retenciones, descuentos, envío, anticipos, propina, suplidos, redondeo…
_ADJUST = re.compile(r"(?<![^\W_])(?:reten\w*|rete(?:iva|ica|fuente|fte|nc)?|rte|irpf|isr|withh\w*|ritenut\w*|retenue\w*|einbehalt\w*|descuentos?|dsctos?|dctos?|dtos?|rebajas?|bonificacion\w*|discounts?|remises?|rabatt\w*|skonto|sconti?|descontos?|"
                     r"promocion\w*|envios?|fletes?|transportes?|domicilio|acarreos?|shipping|freight|delivery|portes?|frais|versand\w*|fracht\w*|spedizion\w*|trasporto|frete|anticip\w*|abonos?|abonad\w*|depositos?|deposit|advance|acompte\w*|"
                     r"anzahlung\w*|acconto|adiantament\w*|senal|a cuenta|prepaid|suplidos?|propinas?|tips?|gratuity|pourboire|trinkgeld|servicio|service|servizio|coperto|recargos?|surcharges?|(?:otros|other) \w+|otros|cargos? \w+|charges?|"
                     r"interes(?:es)?|interest|mora|saldo \w+|balance \w+|previous balance|redonde\w*|rounding|ajustes?|adjustments?|notas? (?:de )?credito|credit (?:note|memo)|seguros?|insurance|gastos|fees?|estampillas?|"
                     r"impoconsumo|percepcion\w*|timbre|arancel\w*|dut(?:y|ies)|customs|exent\w*|exempt\w*|no gravad\w*|pagad[oa]|paid|pagos? (?:parcial\w*|a cuenta|recibid\w*|previos?|realizad\w*|inicial\w*)|importe pendiente|amount due|restante|cuota)(?![^\W_])|割引|送料|源泉|折扣|运费")
_TAXED = r"(?:iva|igv|itbis|impuestos?|tax(?:es)?|vat|gst|tva|mwst|ust|imposta|impostos?)"
_INSIDE = re.compile(r"(?<![^\W_])(?:%s\W+(?:\w+\W+){0,2}(?:inclu\w*|compris\w*|enthalten\w*)|(?:inclu\w*|inkl\w*|incl|compris\w*|enthalt\w*)\W+(?:\w+\W+){0,3}%s|ttc)(?![^\W_])|税込|含税" % (_TAXED, _TAXED))


def _adjusted(text):
    """¿Trae el documento algo más que el subtotal, los impuestos y el total? Una retención, un descuento, el envío… con su cifra (o solo el rótulo, si las
    cifras van en otra columna). Una frase larga («causará intereses de mora del 2 %») no cuenta."""
    lines = [l for l in re.split(r"\n", fold(text)) if l.strip()]
    for k, l in enumerate(lines):
        if _INSIDE.search(l):
            return True
        if len(l.split()) > 12 or not _ADJUST.search(l):
            continue
        figs = re.findall(r"\d[\d.,]*", l)
        if not figs:
            nxt = re.findall(r"\d[\d.,]*", lines[k + 1]) if k + 1 < len(lines) else []
            if len(l.split()) <= 4 and not (nxt and not any(re.search(r"[1-9]", x) for x in nxt)):
                return True
        elif re.search(r"[1-9][\d.,]*\s*%", l) or any(re.search(r"[1-9]", x) and (re.search(r"[.,]\d\d", x) or float(re.sub(r"\D", "", x)) >= 5) for x in figs):
            return True
    return False


def _misadds(vs, doc):
    """¿Está mal sumada esta factura, sin ninguna duda? Hacen falta las tres cifras escritas en el documento y que nada explique la diferencia. Acusar a una
    factura que está bien es peor que callarse: con la menor duda, no."""
    figs = [(_readings(t), i, t, c) for t, c, i in doc.figures()]
    at = lambda v: [x for x in figs if any(_near(r, v) for r in x[0])]
    spots, right = [at(v) for v in vs], sum(vs[:-1])
    if not all(spots) or at(right) or _near(vs[0], vs[-1]) or _adjusted(doc.text):      # (la suma buena, escrita en otro sitio: el total de la factura, antes de un anticipo)
        return False
    gap = abs(right - vs[-1])
    if gap <= 1.01 and not any(re.search(r"[.,]\d{1,2}$", x[2]) for s in spots for x in s):          # sin decimales: el redondeo de cada impuesto
        return False
    # otra cifra de dinero junto al total (o dos o tres, sumadas o restadas) que dé justo la diferencia
    money = lambda x: x[3] or re.search(r"\d[.,]\d\d", x[2]) or len(x[2]) >= 4 and not re.fullmatch(r"(?:19|20)\d\d", x[2])
    lo, here = min(s[0][1] for s in spots), 0
    for l in doc.text.split("\n"):                              # desde el primer subtotal o impuesto: puede haber varias bases
        if here < lo and re.search(r"\d", l) and (_NET.search(fold(l)) or _TAX.search(fold(l))):
            lo = here
        here += len(l) + 1
    for l in list(reversed(doc.text[:lo].split("\n")[:-1]))[:4]:      # y los cargos sueltos de justo encima («Bolsa plástica: 906,97»); un producto trae más cifras
        if len(re.findall(r"\d[\d.,]*", l)) > 1 and not re.search(r"\d\s?%", l):
            break
        lo -= len(l) + 1
    rest = [x[0] for x in figs if x[1] >= lo and money(x) and not any(_near(r, v) for r in x[0] for v in vs)][:14]
    if rest and any(_near(sum(map(f, rest)), gap) for f in (min, max)):      # todos los cargos juntos, sean cuatro o diez
        return False
    for n in (1, 2, 3):
        for some in itertools.combinations(rest, n):
            for ways in itertools.product(*some):
                if any(_near(abs(ways[0] + sum(v * g for v, g in zip(ways[1:], signs))), gap) for signs in itertools.product((1, -1), repeat=n - 1)):
                    return False
    return True


# la suma misma, no cualquier pregunta sobre el total («¿el total en letras coincide…?», «¿el IVA es el 21 % del subtotal?»)
_SUMS = re.compile(r"(?<![^\W_])(?:sumas?|suman|sumad\w*|sumar|sum(?:s|med)?|sumatoria|soma\w*|somme\w*|summe\w*|somma\w*|add(?:s|ed)?|cuadr\w*|descuadr\w*|(?:correct|wrong) (?:sub)?totals?|(?:sub)?total (?:correct\w*|incorrect\w*|errone\w*|equivocad\w*|mal)|"
                   r"mas (?:el |los |la )?(?:iva|impuestos?)|plus (?:the )?(?:tax(?:es)?|vat))(?![^\W_])|合計|合计|总和|总计|総額")
# («¿coincide el total con lo que pagó el banco?» es otra pregunta)
_SUMS_ELSE = re.compile(r"(?<![^\W_])(?:pag(?:o|os|ad\w*|amento\w*|ament\w*)|banc\w*|bank\w*|paid|payments?|pedidos?|orden(?:es)?|orders?|contrat\w*|contracts?|cotiza\w*|presupuest\w*|quotes?|albaran\w*|remision\w*|anterior\w*|"
                        r"previous|bestell\w*|vertrag\w*|zahlung\w*|bezahlt\w*|commandes?|paye\w*|paiements?|devis|ordin[ei]|contratt\w*|preventiv\w*|encomend\w*|orcament\w*|letras?|palabras|words|nit|nif|cif|rut|rfc|ruc|fechas?|dates?|"
                        r"descuent\w*|discounts?|remises?|rabatt\w*|sconto|descontos?|tasas?|porcentajes?|percent\w*|rates?|tipo)(?![^\W_])|%|支払|支付|付款|注文|订单|契約|合同")
_SUMS_OFF = re.compile(r"(?<![^\W_])(?:mal|errone?\w*|error\w*|incorrect\w*|inexact\w*|wrong\w*|descuadr\w*|diferen\w*|no (?:se )?(?:coincid\w*|cuadr\w*|suma\w*|correspond\w*)|(?:does not|doesn.t|do not|don.t|not) (?:match|add|equal)\w*|"
                       r"mismatch\w*|falsch\w*|fehler\w*|stimmt nicht|erreurs?|fauss?e?s?|erros?|errad\w*|nao (?:bate|confere|coincide)|sbagliat\w*|errat\w*|non (?:torna|coincide|corrisponde))(?![^\W_])|間違|错误|不一致")
_SUMS_OK = re.compile(r"(?<![^\W_])(?:correct\w*|bien|coincid\w*|cuadra\w*|match\w*|adds? up|equals?|right|ok|exact\w*|corrisponde\w*|corrett\w*|korrekt\w*|richtig\w*|stimmt|uberein\w*|juste|correspond\w*|bate|confere|corret\w*|torna)(?![^\W_])|"
                      r"正しい|一致|正确")


def _adds_word(f):
    """Lo que contesta una columna de sí o no cuando la factura suma bien («Suma correcta» → «sí»; «Error de suma» → «no»). '' si pregunta otra cosa o no está claro."""
    said = fold("%s %s" % (f["name"], f["ask"]))
    if f["type"] != "si_no" or not _SUMS.search(said) or _SUMS_ELSE.search(said):
        return ""
    for t in (fold(f["name"]), re.split(r"[?？]", fold(f["ask"]))[0]):
        off, ok = _SUMS_OFF.search(t), _SUMS_OK.search(_SUMS_OFF.sub(" ", t))
        if bool(off) != bool(ok):
            return "no" if off else "sí"
    return ""


def tally(fs, out, bad, doc):
    """¿Suma bien esta factura? Lo dicen sus cifras, no el modelo: a ojo dio por buena la que cobraba noventa mil de más y señaló una que estaba bien
    (la suma de los productos no es el total, porque falta el impuesto). La que está mal sumada sin ninguna duda queda con «descuadra»."""
    num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    rows = bill_rows(fs)
    if rows:                                                    # un extracto con varias facturas: cada renglón, la suya
        parts = _sides(rows["columns"])
        for i in (out.get(rows["key"]) or {}).get("items") or () if parts else ():
            vs = [num((i.get("cells") or {}).get(f["key"])) for f in [parts[0]] + parts[1] + [parts[2]]]
            if not i.get("bad") and _gap(vs[:-1], vs[-1]) and _misadds(vs, doc):
                i["descuadra"] = True
        return out, bad
    parts = _sides(fs)
    if not parts:
        return out, bad
    net, taxes, grand = parts
    vs = [None if f["key"] in bad else num((out.get(f["key"]) or {}).get("v")) for f in [net] + taxes + [grand]]
    gap = _gap(vs[:-1], vs[-1])
    if gap is None:
        return out, bad
    figs = [(_readings(t), i, i + len(t)) for t, _, i in doc.figures()]
    spot = lambda v: [x for x in figs if any(_near(r, v) for r in x[0])][-1:]
    a, b = spot(vs[0]), spot(vs[-1])
    if not a or not b:                                          # lo calculó el modelo: no está escrito así
        return out, bad
    if gap:
        if not _misadds(vs, doc):
            return out, bad
        out[grand["key"]]["descuadra"] = True
    lines, k = [], 0                                            # cantidad × precio = importe, renglón por renglón, hasta el subtotal
    before = [x[0] for x in figs if x[1] < a[0][1]]
    while k + 2 < len(before):
        hit = [z for x in before[k] for y in before[k + 1] for z in before[k + 2] if x and y and _near(x * y, z)]      # («19.700» puede ser 19,7: valen las dos lecturas)
        lines += [(min(hit), max(hit))] if hit else []
        k += 3 if hit else 1
    whole = bool(lines) and any(_near(sum(x), vs[0]) for x in zip(*lines))
    for f in fs:
        good, key = _adds_word(f), f["key"]
        if not good:
            continue
        right = good if not gap else "no" if good == "sí" else "sí"
        if gap or whole:
            lo, hi = min(a[0][1], b[0][1]), max(a[0][2], b[0][2])
            lo = doc.text.rfind("\n", 0, lo) + 1
            pct = not gap and not _near(sum(vs[:-1]), vs[-1])
            how = "%s + %s %% = %s" % tuple(map(_plain, vs)) if pct else "%s = %s%s" % (" + ".join(map(_plain, vs[:-1])), _plain(round(sum(vs[:-1]), 2)), " ≠ %s" % _plain(vs[-1]) if gap else "")
            out[key] = dict(out.get(key) or {}, v=right, q=re.sub(r"\s+", " ", doc.text[max(lo, hi - 420):hi]).strip(), calc=True, how=how)
            bad.pop(key, None)
        elif not lines and (out.get(key) or {}).get("v") not in (None, right):      # (con renglones que no dan el subtotal, el modelo puede tener razón)
            bad.setdefault(key, tr("el subtotal más los impuestos sí da el total"))
    return out, bad


def odd(fs, rows):
    """Lo que a ojo no se ve en unas facturas: la misma dos veces, y la que no suma lo que dice."""
    return [x[0] for x in findings(fs, rows)]


_TWICE = re.compile(r"(?<![^\W_])(?:repetid\w*|repite\w*|duplicad\w*|dos veces|duplicate\w*|twice|repeated|doublons?|en double|doppelt\w*|doppi\w*|duplicat\w*)(?![^\W_])|重複|二重|重复")


def unsaid(answer, found, said):
    """De las facturas repetidas y las mal sumadas que el usuario pidió saber, las que la respuesta no nombra: ni por su archivo, ni por su número, ni
    diciendo lo que le pasa a la de ese proveedor o a la de ese total."""
    said = re.sub(r"\s+", " ", fold(said))
    flat, tight = _flat(answer), re.sub(r"[\W_]+", "", fold(answer))
    named = lambda v: bool(v) and (_flat(v) in flat or len(re.sub(r"[\W_]+", "", v)) >= 5 and re.sub(r"[\W_]+", "", fold(v)) in tight)
    lines, miss = [re.sub(r"\s+", " ", fold(l)) for l in answer.split("\n") if l.strip()], []
    for x in found:
        files, no, who, sums = x[1], x[2], x[3] if len(x) > 3 else "", x[4] if len(x) > 4 else ()
        about = _TWICE if len(files) > 1 else _MISSUM
        if not about.search(said) or named(no) or any(named(os.path.splitext(f)[0]) for f in files):
            continue
        tells = [l for l in lines if about.search(l) or len(files) == 1 and _SUMS.search(l) and _SUMS_OFF.search(l)]
        if any(who and _flat(who) in _flat(l) or any(r == v for m in _FIGURE.finditer(l) for r in _readings(m.group(0)) for v in sums) for l in tells):
            continue
        miss.append((files, no))
    return [" y ".join(files) + (" (%s)" % no if no else "") for files, no in miss] if len(found) <= 12 else []      # (de treinta basta con decir cuántas son)


def findings(fs, rows):
    """[(frase, [archivos], número de la factura, de quién es, [cifras])] de lo que hay que avisar: las repetidas y las que están mal sumadas sin ninguna duda."""
    out, val = [], lambda r, f: ((r.get("data") or {}).get(f["key"]) or {}).get("v")
    texts, nums = [f for f in fs if f["type"] == "texto"], [f for f in fs if f["type"] == "numero"]
    called = {f["key"]: _no_of(fold(f["name"])) for f in texts}
    no = [f for f in texts if (_IS_NO.search(called[f["key"]]) or re.search(r"(?<![^\W_])id(?:entificador|entifiant|entifier)?(?![^\W_])", called[f["key"]])) and _BILL_NO.search(called[f["key"]])] or [f for f in texts if _IS_NO.fullmatch(called[f["key"]]) or _BILL_NO.fullmatch(called[f["key"]])]
    grand = _grand(nums)
    if len(no) == 1:
        from .tablas import _PEOPLE
        others = [f for f in texts if f is not no[0]]
        days = lambda r: tuple(val(r, f) for f in fs if f["type"] == "fecha")
        # (de quién es la factura: el proveedor antes que el cliente, que suele ser siempre el mismo)
        who, same = next((f for r in (_SELLER, _ISSUER, _PEOPLE) for f in others if r.search(fold(f["name"]))), None), {}
        words = lambda v: {w for w in re.findall(r"[^\W_]{3,}", fold(str(v or "")))}
        apart = lambda a, b: any(words(val(a, f)) and words(val(b, f)) and not words(val(a, f)) & words(val(b, f)) for f in others if not _NOTES.fullmatch(fold(f["name"])))
        data = {os.path.basename(n): r for n, r in rows}
        for n, r in rows:
            v = str(val(r, no[0]) or "").strip()
            if re.search(r"\d", v):
                same.setdefault((re.sub(r"\W+", "", fold(v)), kindred(str(val(r, who) or "")) if who else ""), []).append((os.path.basename(n), v, val(r, grand[0]) if len(grand) == 1 else None, days(r)))
        for got in same.values():
            if len(got) > 1:
                sums = {x[2] for x in got}
                files = list(dict.fromkeys(x[0] for x in got))
                add = lambda t: out.append((t, files if len(files) > 1 else files * 2, got[0][1], str(val(data[got[0][0]], who) or "") if who else "", [x[2] for x in got if x[2] is not None]))
                if len(files) == 1 or len({x[3] for x in got}) > 1:       # en un mismo extracto, o con otra fecha: pueden ser los plazos de una sola
                    add("%s (%s) sale %d veces%s: mira si es la misma repetida o son plazos distintos." % (got[0][1], " y ".join(files), len(got), " con fechas distintas" if len({x[3] for x in got}) > 1 else ""))
                    continue
                if not who or any(apart(data[a[0]], data[b[0]]) for a, b in itertools.combinations(got[:6], 2)):      # dos empresas pueden usar el mismo número
                    add("%s traen el mismo número (%s)%s: mira si es la misma repetida o son de empresas distintas." % (
                        " y ".join(x[0] for x in got), got[0][1], " y totales distintos (%s)" % " y ".join(_plain(x[2]) for x in got) if len(sums) > 1 else ""))
                    continue
                add("%s traen el mismo número (%s)%s." % (" y ".join(x[0] for x in got), got[0][1], ", pero con totales distintos (%s): mira si una corrige a la otra" % " y ".join(_plain(x[2]) for x in got) if len(sums) > 1 else
                                                               " y el mismo total: parece la misma repetida, cuéntala una sola vez" if sums != {None} else ": mira si es la misma repetida"))
    parts = _sides(fs)
    who = next((f for rx in (_SELLER, _ISSUER) for f in texts if f not in no and rx.search(fold(f["name"]))), None)
    for n, r in rows if parts else ():
        if not ((r.get("data") or {}).get(parts[2]["key"]) or {}).get("descuadra"):      # (solo la que `tally` comprobó en el documento)
            continue
        vs, total = [val(r, f) for f in [parts[0]] + parts[1]], val(r, parts[2])
        out.append(("%s no cuadra: %s = %s, y dice %s (%s de diferencia). Está mal sumada." % (
            os.path.basename(n), " + ".join(map(_plain, vs)), _plain(round(sum(vs), 2)), _plain(total), _plain(round(abs(sum(vs) - total), 2))),
            [os.path.basename(n)], str(val(r, no[0]) or "").strip() if len(no) == 1 else "", str(val(r, who) or "") if who else "", [total, round(sum(vs), 2)]))
    return out


def _plain(v):
    return str(int(v)) if isinstance(v, float) and v == int(v) else str(v)


_REACH = re.compile(r"(?<![\w.,])(\d{1,3}) (dias?|days?|jours?|tage?n?|giorn[oi]|semanas?|weeks?|semaines?|wochen?|settiman[ae]|meses|mes|months?|mois|monate?n?|mes[ei])(?![^\W_])")


def reaches(text, day):
    """Las fechas a las que lleva «los próximos 60 días» o «hace 3 meses», contando desde ese día."""
    out = set()
    for n, unit in _REACH.findall(fold(text)):
        for k in (int(n), -int(n)):
            if unit[0] in "djtg":
                out.add(day + datetime.timedelta(days=k))
            elif unit[0] in "sw":
                out.add(day + datetime.timedelta(weeks=k))
            else:
                y, m = divmod(day.year * 12 + day.month - 1 + k, 12)
                out.add(datetime.date(y, m + 1, min(day.day, calendar.monthrange(y, m + 1)[1])))
    return out


def made_up(answer, known, also=()):
    """Las fechas y los nombres de empresa de una respuesta que no salen en ninguna parte de lo que se sabe: se los ha inventado el modelo."""
    here = set(dates_in(known)) | set(also)
    out = [d.isoformat() for d in dates_in(answer) if d not in here]
    flat = " ".join(re.findall(r"[a-z0-9]+", fold(known)) + re.findall(r"[a-z0-9]+", initials(fold(known))))
    for line in re.split(r"[\n*|·:]+", answer):
        for m in _FIRM.finditer(line):
            name = re.sub(r"^(?:(?:El|La|Los|Las|The|De|Del|Entre|Y|Con)\s+)+", "", re.sub(r"\s+", " ", m.group(0)).strip())
            words = re.findall(r"[a-z0-9]+", fold(name))
            form = len(re.findall(r"[a-z0-9]+", fold(re.search(_FORM + r"$", name).group(0))))
            # «Vencen Empresa S.A.»: la primera palabra puede no ser del nombre
            alike = re.findall(r"[a-z0-9]+", initials(fold(name)))      # («S.L.» en la respuesta y «SL» en el documento)
            if not any(" ".join(ws[i:]) in flat for ws, n in ((words, form), (alike, 1)) for i in range(max(1, len(ws) - n))) and name not in out:
                out.append(name)
    return out


_FIGURE = re.compile(r"(?<![\w.,:/\\-])\d[\d.,\u00a0\u202f]*(?![\w:/\\-])")
_NOT_FIGURES = re.compile(r"```.*?```|`[^`\n]*`|https?://\S+|\S+\.(?:xlsx|xlsm|csv|docx|pdf|pptx|txt|png|jpe?g|py|eml)\b|\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\b\d{1,2}[:h]\d\d\b|\b\d{1,2}\.\d\d\s*(?:h|am|pm|a\.\s?m\.|p\.\s?m\.)", re.S | re.I)
_BIGGER = re.compile(r"\s*(?:%|por ciento|percent|kg|kilos?|l\b|litros?|lit(?:er|re)s?|mil\b|millon|million|k\b|m\b|km|horas?|hours?|h\b)", re.I)


def _readings(t):
    """Lo que puede valer una cifra escrita: «13.125» es 13125 o 13,125 según el país."""
    t = re.sub(r"[\u00a0\u202f]", "", t).rstrip(".,")
    out = set()
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", t) or "." not in t and "," not in t:
        out.add(float(re.sub(r"\D", "", t)))
    m = re.fullmatch(r"([\d.,]*?)[.,](\d+)", t)
    if m:
        out.add(float((re.sub(r"\D", "", m.group(1)) or "0") + "." + m.group(2)))
    return out


def loose_figures(answer, known, least=3):
    """Las cifras de una respuesta que no salen en nada de lo leído o calculado con herramientas. Un modelo pequeño al que un programa solo le dijo
    «Proceso completado» se inventa lo que calculó. [] si son pocas: puede haber sumado dos números él."""
    have = set()
    for m in _FIGURE.finditer(re.sub(r"(?<=\d)[-–/](?=\d)", " ", known)):
        have |= _readings(m.group(0))
    text, out, total = _NOT_FIGURES.sub(" ", answer), [], set()
    for m in _FIGURE.finditer(text):
        ways = {v for v in _readings(m.group(0)) if v >= 10}
        if not ways or m.group(0) in total:
            continue
        total.add(m.group(0))
        dec = len(re.sub(r".*[.,]", "", m.group(0))) if re.search(r"[.,]", m.group(0)) else 0
        near = ways & have or any(abs(round(k, d) - v) < 1e-6 for v in ways for k in have for d in {0, min(dec, 6)} if abs(k - v) < 1)
        if not near and _BIGGER.match(text, m.end()):           # 3,8 kg de 3810 g; 12 % de 0,12
            near = any(v and abs(k / s - v) <= 0.06 * max(1, v / 20) for v in _readings(m.group(0)) for k in have for s in (1000, 0.01, 1e6, 60, 3600))
        if not near:
            out.append(m.group(0).rstrip(".,"))
    return out if len(out) >= least and len(out) >= 0.25 * len(total) else []


def left_out(answer, lists):
    """[(lista, [documentos])] que la respuesta deja sin nombrar. lists: [(nombre, [(archivo, [textos de su fila])])]. Un documento está nombrado
    si sale su archivo o un texto que solo tiene él (la otra empresa, el título…). Las listas de más de 40 no se cuentan enteras en un chat."""
    flat = _flat(answer)
    has = lambda s: _flat(s) in flat
    out = []
    for name, rows in lists:
        if not 0 < len(rows) <= 40:
            continue
        times = {}
        for _, vals in rows:
            for v in set(map(fold, vals)):
                times[v] = times.get(v, 0) + 1
        miss = [f for f, vals in rows if not has(os.path.splitext(f)[0]) and not any(len(_flat(v)) > 5 and times[fold(v)] == 1 and has(v) for v in vals)]
        if miss:
            out.append((name, miss))
    return out


# «06:30», «7:15 am», «a las 10 h», «29/12/2026», «120»: que dos pedidos coincidan en esto no dice que sean del mismo cliente
_NOT_NAME = re.compile(r"(?=.*\d)(?:(?:[\d\W_]|(?<![^\W\d_])(?:[ap]\s?\.?\s?m|h|hs|hrs?|horas?|hours?|heures?|ore|uhr|o'?clock|a|at|as|las?|de|da|du|del|the|um|por|in|tarde|noche|manana|mediodia|morning|"
                       r"afternoon|evening|noon|matin|soir|midi|manha|noite|meio|dia|mattina|sera|pomeriggio|morgens?|abends?|nachmittags?|mittags?)(?![^\W\d_]))+|[\d\W_]*(?:上午|下午|午前|午後|早上|晚上|时|時|点|點|分|半|[\d\W_])+)")


def repeated(fs, rows):
    """[(dato, [archivos])] del mismo cliente (o empresa, persona…) en varios documentos: uno puede corregir, repetir o cancelar a otro."""
    out, (fs, rows) = [], lift(fs, rows, True)
    for f in fs:
        if f["type"] != "texto" or re.match(r"%s|(?:dudas?|doubts?|duvidas?|doutes?)(?![^\W_])" % _NOTES.pattern, fold(f.get("name") or "")):      # (cuatro correos que acaban con la misma frase no son del mismo cliente)
            continue
        got = [(n, str(((r.get("data") or {}).get(f["key"]) or {}).get("v") or "")) for n, r in rows]
        if re.search(r"telef|(?<![^\W_])tel(?![^\W_])|movil|celular|phone|whatsapp|電話|电话", fold(f.get("name") or "")):      # «+57 300 555 0101» y «3005550101»
            got = [(n, v, " %s " % d[-9:]) for n, v in got for d in [re.sub(r"\D", "", v)] if len(d) >= 7]
        else:
            got = [(n, v, _flat(v)) for n, v in got if len(v) > 1 and _flat(v).strip() and not _NOT_NAME.fullmatch(fold(v))]
        if len(got) < 3 or len({k for _, _, k in got}) < 0.5 * len(got):    # una columna de clases (estado, ciudad…): repetirse es lo normal
            continue
        groups = []
        for n, v, k in sorted(got, key=lambda x: len(x[2])):     # «Cafetería La Terraza» y «Pilar de la Cafetería La Terraza» son el mismo
            g = next((g for g in groups if k == g[1] or len(g[1].split()) > 1 and g[1] in k), None)
            if g:
                g[2].append(n)
            else:
                groups.append((v, k, [n]))
        out += [(v, sorted(ns)) for v, _, ns in groups if 1 < len(ns) <= 6 and (v, sorted(ns)) not in out]
    return out[:12]


# «cancelen el pedido»; no «cancelo en efectivo» (en América, pagar), «no cancelen nada», «cancelación gratuita» ni «¿cuál es la política de cancelación?»
_CANCELS = re.compile(r"(?<!\w)(?:cancel|anul|annul|stornier|storno|abbestell|disdi|disdett|desist)\w*|キャンセル|取り消|取消")
_ORDER = re.compile(r"(?<!\w)(?:pedid|encargo|orden(?!ador)|order|reserv|compra|booking|purchase|commande|bestellung|auftrag|ordin[ei]|encomenda|entrega|evento|solicitud|cita(?!\w))|予約|注文|订单|預約|预订")
_PAYS = re.compile(r"efectivo|transferenc|tarjeta|contra ?entrega|al (?:recibir|recoger|retirar|momento)|saldo|factura|deuda|cuota|nequi|daviplata|\bcash\b|invoice|gratu|\bfree\b|politic|policy|condicion|penal|\bcostos?\b|\bfee\b")
# «se canceló la reunión, pero mantenemos el pedido» y «hemos cancelado la compra con la otra panadería»: no cancelan este
_YET = re.compile(r"(?<!\w)(?:pero|sin embargo|aunque|asi que|por lo que|por eso|entonces|but|however|so|therefore|mas|porem|entao|mais|donc|aber|also|daher|deshalb|sondern|ma|pero|quindi|percio)(?!\w)|けど|ですが|但是|所以")
_ELSEWHERE = re.compile(r"(?<!\w)(?:con|with|a|to|com|avec|bei|mit|dem|der|al|alla|chez|from|do|da|au)\s+(?:(?:la|el|los|las|the|o|a|an|le|un|una|einem|einer|dem|der|il|uno)\s+)?(?:otr[oa]s?|another|other|outr[oa]s?|autres?|ander\w+|altr[oaie])(?!\w)")
_NOT = re.compile(r"(?<!\w)(?:no|not|sin|nunca|don'?t|never|nicht|pas|nao|non|ne)(?!\w)[^.;,\n]{0,12}$")
_CORRECTS = re.compile(r"(?<!\w)(?:corrig|corrij|correccion|correction|correcao|correzion|corregg|rectific|korrig|korrektur)|修正|訂正|更正|改为")
# «150 en vez de 120», «el martes en lugar del lunes»: corrige; «con la bolsa azul en vez de la roja», no
_INSTEAD = re.compile(r"(?<!\w)(?:en (?:vez|lugar) del?|instead of|em vez de|au lieu de|(?:an)?statt|invece di)\s+(?:(?:las?|los|el|the|os|as|les|der|die|den|i|le|a)\s+)?(?:\d|(?:%s)(?!\w)|(?:lun|mar|mie|jue|vie|sab|dom|mon|tue|wed|thu|fri|sat|sun|seg|ter|qua|qui|sex)\w*)" % "|".join(sorted(_COUNT, key=len, reverse=True)))


def marked(text):
    """'cancela' o 'corrige' si un mensaje corto habla de cancelar o corregir algo; 'cancela?' si no dice qué: solo cuenta si no pide nada. En un
    documento largo esas palabras no dicen nada."""
    t = re.sub(r"[ \t]+", " ", fold(text)) if len(text) < 2000 else ""
    weak = ""
    for m in _CANCELS.finditer(t):
        a, b = max(t.rfind(c, 0, m.start()) for c in ".;\n!?。") + 1, min([i for i in (t.find(c, m.end()) for c in ".;\n!?。") if i >= 0] or [len(t)])
        around = t[a:b + 1]
        if _NOT.search(t[a:m.start()]) or _PAYS.search(around) or "¿" in around or around.endswith("?"):
            continue
        what = _YET.split(t[m.start():b])[0]                    # (lo que se cancela va detrás del verbo; o delante: «el pedido queda cancelado»)
        if (_ORDER.search(what) or not _YET.search(t[a:m.start()]) and _ORDER.search(t[a:m.start()])) and not _ELSEWHERE.search(what):
            return "cancela"
        weak = "cancela?"
    return weak or ("corrige" if _CORRECTS.search(t) or _INSTEAD.search(t) else "")


# lo que distingue a un documento de otro igual: su número, el mes o la semana de que habla
_SETS_APART = re.compile(r"(?<![^\W_])(?:n(?:um(?:ero)?|ro|o|[º°])?\.?(?= |$)|numer|number|nummer|folio|serie|codigo|code|id|ref|referencia|reference|factura|invoice|fattura|rechnung|facture|fatura|mes|month|mois|monat|mese|"
                         r"semana|week|semaine|woche|settimana|periodo|period|periode|quincena|trimestre|quarter|ano|year|annee|jahr|anno)(?![^\W_])|番号|编号|号码|月")


# «Albarán 101», «Order #1045», «Lieferschein 7 vom 3.1.»: su número; «pedido 30 croissants», no
_PAPER_NAMES = r"(?:albaran(?:es)?|remit[oi]s?|remision(?:es)?|tickets?|presupuestos?|cotizacion(?:es)?|delivery notes?|work orders?|purchase orders?|quotes?|estimates?|lieferscheine?|auftrage?|angebote?|bons? de (?:commande|livraison)|devis|preventiv[oi]|bolle?|ddt|orcamentos?|" \
               r"guias? de remis\w+|orden(?:es)?(?: de (?:compra|trabajo|servicio))?|ordem de (?:compra|servico)|partes?(?: de trabajo)?)"
_PAPER = re.compile(r"(?<![^\W_])(?:%s|pedidos?|encargos?|orders?|comman?des?|bestellung(?:en)?|ordin[ei]|encomendas?|reservas?|bookings?)(?![^\W_])\s*(?:"
                    r"(?:#|n(?:um(?:ero)?|ro|r|o)?(?:\s?[.º°])+|n(?:um(?:ero)?|ro|r|o)\s)[\s:.º°]*([a-z]{0,4}[-/]?\d[\w/-]*)|[:.]?\s*(\d{4,})(?![\d.,]*\d)|(?<=\s)(\d{1,3})(?=\s*(?:$|[\n.;·|)(–-]|(?:vom|del?|of|from|du|dated|fecha)\s+\d)))|"
                    r"(?:注文|納品書|見積|订单|送货单|报价)\S{0,4}?[\s:：#]*(\d{2,})" % _PAPER_NAMES)


_NOT_APART = re.compile(r"telef|tel\b|movil|celular|phone|whatsapp|contact|person|invitad|comensal|asistent|guest|postal|\bcp\b|\bzip\b|cuenta|\bnif\b|\bcif\b|\bnit\b|\brut\b|\bruc\b|cliente|customer")


def clues(text):
    """Lo que distingue a un papel de otro igual aunque nadie lo haya preguntado: su número o su mes, y las fechas que trae."""
    t = fold(text[:20000])
    ids = {m.group(1) for s in _SETS_APART.finditer(t) for m in [re.match(r"[\s:#.º°]{0,4}(?:(?:n(?:o|um|ro)?|de|del|of|di|du|the|da|do)[\s.:º°]+)?([a-z]{0,6}[-/ ]?\d[\w/-]*|(?:%s)(?![^\W_])(?:,? (?:de |del |of )?\d{4})?)" % "|".join(MONTHS), t[s.end():s.end() + 40])] if m}
    ids |= {next(g for g in m.groups() if g) for m in _PAPER.finditer(t)}
    return {"ids": sorted(ids)[:12], "dates": [d.isoformat() for d in dates_in(text[:20000])[:12]]}


def not_the_same(a, b):
    """¿Dicen sus papeles que son dos? Otro número o mes, o fechas separadas por más de tres días: la factura de enero y la de febrero, el pedido de cada semana."""
    a, b = a or {}, b or {}
    x, y = ([datetime.date.fromisoformat(d) for d in c.get("dates") or []] for c in (a, b))
    return bool(a.get("ids") and b.get("ids") and not set(a["ids"]) & set(b["ids"]) or x and y and min(abs((p - q).days) for p in x for q in y) > 3)


def differ(a, b):
    """¿Son dos números, códigos o periodos distintos? «F-101» y «Nº F 101», «diciembre» y «Diciembre 2026» o 4 y «4.0», no."""
    if a in (None, "") or b in (None, ""):
        return False
    x, y = (None if re.search(r"[^\W\d_]", str(v)) else number(v) for v in (a, b))
    if x is not None and x == y:
        return False
    a, b = fold(a), fold(b)
    apart = lambda x, y: not (x <= y or y <= x)
    return apart({int(n) for n in re.findall(r"\d+", a)}, {int(n) for n in re.findall(r"\d+", b)}) or apart(set(re.findall(r"[^\W\d_]+", a)), set(re.findall(r"[^\W\d_]+", b)))


# de quién es cada papel: dos clientes con el mismo coche, el mismo médico o la misma dirección no se repiten
_WHOSE = re.compile(r"(?<![^\W_])(?:client|customer|kund|cliente|pacient|patient|propietari|proprietari|owner|eigentum|inquilin|tenant|locatair|mieter|titular|holder|solicitante|comprador|buyer|acheteur|kaufer|acquirent|destinatari|recipient|"
                    r"alumn|student|eleve|schuler|huesped|guest|soci[oa]|member|proveedor|supplier|vendor|fornecedor|fourniss|lieferant|fornitor|empresa|company|societe|firma|azienda|compania|negocio|tienda|remitente|sender|quien|who|nombre|name|nome|nom)\w*|"
                    r"顧客|得意先|取引先|お客|氏名|会社|客户|姓名|公司|供应商|患者")


_SAME_LINE_OF = re.compile(r"telef|(?<![^\W_])tel(?![^\W_])|movil|celular|phone|whatsapp|mail|correo|contact|kontakt|電話|メール|电话|邮箱")      # el mismo teléfono también dice que es la misma persona


def settle(fs, rows):
    """[(archivo que no cuenta, por qué)]: el pedido corregido por otro, el repetido y el cancelado, para no sumarlos dos veces. Solo lo que se deduce
    sin duda (mismo cliente y mismos productos, o lo dice el mensaje); lo demás lo decide el modelo. Un modelo pequeño quitaba la corrección y
    dejaba el corregido."""
    f = next((f for f in fs if f["type"] == "filas"), None)
    if not f:
        return []
    had = {g["key"] for g in fs}
    fs, rows = lift(fs, rows, True)
    info, out = dict(rows), {}
    aside = {g["key"] for g in fs} - had | {c["key"] for c in f["columns"] if _NOTES.fullmatch(fold(c["name"]))}      # «quedan igual», «es el mismo, no son dos»: no es otro producto
    text = [c["key"] for c in f["columns"] if c["type"] == "texto" and c["key"] not in aside]
    items = lambda n: [i["cells"] for i in ((info[n].get("data") or {}).get(f["key"]) or {}).get("items") or []]
    what = lambda n: {tuple(fold(c.get(k) or "") for k in text) for c in items(n)}
    whole = lambda n: sorted(tuple(fold(v if v is not None else "") for k, v in c.items() if k not in aside) for c in items(n))
    mark = lambda n: {"cancela?": "" if items(n) else "cancela"}.get(info[n].get("mark"), info[n].get("mark") or "")
    dates = {g["key"]: bool(_DELIVERY.search(fold("%s %s" % (g["name"], g.get("ask") or "")))) for g in fs if g["type"] == "fecha" and not _WHEN_SENT.search(fold(g["name"]))}
    day = lambda n, k: ((info[n].get("data") or {}).get(k) or {}).get("v")
    # lo mismo para el lunes y para el martes son dos pedidos; pero el día en que se escribió («cancelen el de ayer») no dice nada
    other_day = lambda a, b, sure=True: any(day(a, k) and day(b, k) and day(a, k) != day(b, k) for k, due in dates.items() if due or not sure)
    apart = [g["key"] for g in fs if g["type"] in ("texto", "numero") and (_SETS_APART.search(fold(g["name"])) or re.fullmatch(_PAPER_NAMES, fold(g["name"]))) and not _NOT_APART.search(fold(g["name"]))]
    data = lambda n, k: ((info[n].get("data") or {}).get(k) or {}).get("v")
    other_one = lambda a, b: any(differ(data(a, k), data(b, k)) for k in apart)       # ni la factura 101 y la 102 son la misma
    nums = [c["key"] for c in f["columns"] if c["type"] == "numero"]

    def takes_off(a, b):
        """Una rectificativa de −200 se suma a la factura, no la sustituye. Un descuento de −1 que ya estaba en el pedido no la hace rectificativa."""
        minus = lambda n: [tuple(fold(c.get(k) or "") for k in text) for c in items(n) if any(isinstance(c.get(k), (int, float)) and c[k] < 0 for k in nums)]
        mine = minus(a)
        return bool(mine) and (len(mine) == len(items(a)) or not set(mine) <= set(minus(b)))

    def covers(a, b):
        """¿Cancela a todo lo de b? «el pedido de galletas y pan integral»: ni escribe los nombres como la lista de precios ni dice cuántas."""
        from .tablas import _words, plural
        bits = [(ws, c) for c in items(a) for k in text for t in re.split(r"\s*(?:[,;·+&/]|(?<!\w)(?:y|e|and|et|und)(?!\w))\s*", str(c.get(k) or "")) for ws in [_words(t)] if ws]
        inside = lambda x, y: all(any(plural(p, q) for q in y) for p in x)
        less = lambda c, i: any(isinstance(c.get(k), (int, float)) and isinstance(i.get(k), (int, float)) and c[k] < i[k] for k in nums)
        return all(any((inside(ws, mine) or inside(mine, ws)) and not less(c, i) for ws, c in bits) for i in items(b) for mine in [_words(" ".join(str(i.get(k) or "") for k in text))])
    whose = [g for g in fs if g["type"] == "texto" and _WHOSE.search(fold(g["name"])) and not _NOT_APART.search(re.sub(r"client\w*|customer\w*|guest\w*|person\w*", "", fold(g["name"])))]
    first_ = [g for g in whose if _PARTY.fullmatch(fold(g["name"])) or re.search(r"pacient|patient|propiet|propriet|owner|inquilin|tenant|titular|患者", fold(g["name"]))] or whose
    called = lambda n, g: _flat(str(data(n, g["key"]) or "")).strip()

    def stranger(a, b):
        """¿Son de clientes distintos? «Pilar, de la Cafetería La Terraza» y «Cafetería La Terraza», no."""
        both = [(x, y) for g in first_ for x, y in [(called(a, g), called(b, g))] if x and y]
        return bool(both) and not any(x in y or y in x for x, y in both)
    groups = [list(ns) for _, ns in repeated([g for g in fs if g["type"] != "texto" or g in whose or _SAME_LINE_OF.search(fold(g["name"]))] if whose else fs, rows)]
    names = {}
    for g in fs:                                                # «cancelen el pedido del Gimnasio Pulso»: a quién, en su texto
        if g["type"] == "texto":
            for n, r in rows:
                v = str(((r.get("data") or {}).get(g["key"]) or {}).get("v") or "")
                k = _flat(v).strip()
                if len(k) > 5 and not _NOT_NAME.fullmatch(fold(v)):
                    names.setdefault(k, set()).add(n)
    for n, r in rows:
        if mark(n) == "cancela" and r.get("seen") and not any(n in g for g in groups):
            t = _flat(r["seen"])
            near = {m for k, ms in names.items() if len(ms) <= 3 and " %s " % k in t for m in ms if m != n}
            if near:
                groups.append([n] + sorted(near))
    for ns in groups:
        quit_ = next((n for n in ns if mark(n) == "cancela"), None)
        if quit_:
            theirs = [n for n in ns if n != quit_ and items(n) and not other_day(n, quit_) and not other_one(n, quit_) and not stranger(n, quit_)]
            if items(quit_):
                gone = [n for n in theirs if covers(quit_, n)]      # (si solo cancela una parte, lo decide el modelo)
                part = [n for n in theirs if covers(n, quit_)]      # (todo lo que nombra estaba en el pedido, y no pide más)
                if gone or part or not theirs or not any(isinstance(c.get(k), (int, float)) for c in items(quit_) for k in nums):      # pide otras cosas u otra cantidad: «…así que serán 30» no es una cancelación
                    out.setdefault(quit_, tr("es una cancelación"))
            else:
                from .tablas import _words, plural
                seen = _words(info[quit_].get("seen") or "")
                said = lambda n: any(all(any(plural(w, q) for q in seen) for w in ws) for i in items(n) for ws in [_words(" ".join(str(i.get(k) or "") for k in text))] if ws)
                fixed = [n for n in theirs if mark(n) == "corrige"]
                gone = theirs if len(theirs) == 1 or len(fixed) == 1 and all(what(n) <= what(fixed[0]) for n in theirs) else [n for n in theirs if said(n)]
                gone = gone if len(gone) == 1 or gone == theirs and len(fixed) == 1 else []      # tiene dos pedidos y no dice cuál: lo decide el modelo
            for n in gone:
                out.setdefault(n, tr("lo cancela %s") % os.path.basename(quit_))
            continue
        fix = [n for n in ns if mark(n) == "corrige" and items(n)]
        if len(fix) == 1:
            rest = [n for n in ns if n != fix[0] and items(n) and not stranger(n, fix[0])]
            for n in rest:
                if not takes_off(fix[0], n) and what(n) <= what(fix[0]) and (len(rest) == 1 or not other_day(n, fix[0])):      # la corrección trae el pedido entero (y si solo hay uno, puede cambiarle el día)
                    out.setdefault(n, tr("lo corrige %s") % os.path.basename(fix[0]))
        left = [n for n in ns if items(n) and n not in out]
        for i, n in enumerate(left):
            first = next((m for m in left[:i] if m not in out and whole(m) == whole(n) and not other_day(m, n, False) and not other_one(m, n) and not stranger(m, n)
                          and not not_the_same(info[m].get("clues"), info[n].get("clues"))), None)
            if first:
                out[n] = tr("repite %s") % os.path.basename(first)
    return sorted(out.items())


def edge(x, last=False):
    """El límite de una lista, como fecha: «2026-03» o «marzo de 2026» es el mes entero, y el 31 de junio es el 30. None si no se entiende."""
    t = fold(x).strip()
    m = re.fullmatch(r"(\d{4})(?:[-/.年]\s*(\d{1,2})月?)?(?:[-/.]?\s*(\d{1,2})日?)?(?:t.*)?", t)
    y, mo, d = (int(m.group(1)), m.group(2), m.group(3)) if m else (0, None, None)
    if not m:
        m = re.fullmatch(r"([a-z]+)(?: del?| of)?,? (\d{4})", t)
        if not m or m.group(1) not in MONTHS:
            got = one_date(t)
            return got.isoformat() if got else None
        y, mo = int(m.group(2)), MONTHS[m.group(1)]
    mo = int(mo) if mo else 12 if last else 1
    if not (1 <= y <= 9999 and 1 <= mo <= 12):
        return None
    top = calendar.monthrange(y, mo)[1]
    return datetime.date(y, mo, min(int(d) or 1, top) if d else top if last else 1).isoformat()


_DENIES = set("no not non nao nicht kein keine keinen nunca never sin sem without sans ohne senza pas ni nem impago".split())


def says_it(eq, x):
    """¿Dice eso, con palabras enteras y sin negarlo? «pagada» no está en «No pagada» ni en «Impagada», ni «Ana» en «Mariana López»."""
    from .tablas import plural
    if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", str(eq)):   # (sin espacios entre palabras no hay forma de verlo)
        return fold(eq) in fold(x)
    a, t = re.findall(r"[^\W_]+", fold(eq)), fold(x)
    if not a:
        return fold(eq) in t
    b = list(re.finditer(r"[^\W_]+", t))
    one = lambda p, q: p == q or not p.isdigit() and (len(p) > 3 and plural(p, q) or len(p) > 4 and q.startswith(p) and (len(q) > len(p) + 2 or p[-1] in "dtzvc"))      # («renov» en «renovación»; «María» en «Mariana», no)

    def denied(i):                                              # «no pagada»; pero no «No pagado, entregado» ni «Carrera 7 No. 45 Bogotá»
        near = re.split(r"[.,;:()|/\n]", t[:b[i].start()])[-1].split()[-2:]
        return any(w in _DENIES and not (near[k + 1:] and near[k + 1][0].isdigit()) for k, w in enumerate(near))
    return any(all(one(p, q.group(0)) for p, q in zip(a, b[i:])) and (a[0] in _DENIES or not denied(i)) for i in range(len(b) - len(a) + 1))


def in_list(q, f, v):
    """¿Entra este valor en la lista pedida? q: {from, to, equals}; las fechas ISO se comparan como texto y los números como números."""
    if v in (None, "", []):
        return False
    eq, lo, hi = q.get("equals"), q.get("from"), q.get("to")
    if eq not in (None, ""):
        if f["type"] == "si_no" and yes_no(eq):
            return v == yes_no(eq)
        if f["type"] == "numero" and number(eq) is not None:
            return isinstance(v, (int, float)) and abs(v - number(eq)) < 1e-6
        if f["type"] != "fecha" or not edge(eq):
            return any(says_it(eq, x) for x in (v if isinstance(v, list) else [v]))
        lo, hi = eq, eq
    if f["type"] == "fecha":
        lo, hi = edge(lo) if lo else "", edge(hi, True) if hi else ""
        return bool(re.fullmatch(r"\d{4}-\d\d-\d\d", str(v))) and (not lo or v >= lo) and (not hi or v <= hi)
    if f["type"] == "numero":
        lo, hi = number(lo), number(hi)
        return isinstance(v, (int, float)) and (lo is None or v >= lo) and (hi is None or v <= hi)
    return bool(v) and lo in (None, "") and hi in (None, "")


def tables(fs, rows, lists):
    """Las hojas: [(nombre, filas)]. rows: [(nombre del archivo, registro)]. Los textos de los documentos nunca son fórmulas."""
    from .tablas import is_date
    T = lambda s: ("t", str(s))

    def cell(f, d):
        v = show(f, d)
        if v == "":
            return T("")
        return v if f["type"] == "numero" and isinstance(v, (int, float)) else ("d", v) if f["type"] == "fecha" and is_date(v) else T(v)

    def doubts(r):
        if r.get("error"):
            return tr("No se pudo leer: %s") % r["error"]
        return "; ".join("%s: %s" % (f["name"], r["bad"][f["key"]]) for f in fs if f["key"] in (r.get("bad") or {}))

    drop = dict(settle(fs, rows)) if len(rows) <= 200 and not any(fold(f["name"]) == fold(tr("Vigente")) for f in fs) else {}
    tail = [tr("Vigente")] * bool(drop) + [tr("Por comprobar")]     # el corregido, el repetido y el cancelado, a la vista y fáciles de quitar de una cuenta

    def stands(name):
        return [T("%s: %s" % (tr("no"), drop[name]) if name in drop else tr("sí"))] if drop else []

    def line(name, r):
        return [T(name)] + [cell(f, (r.get("data") or {}).get(f["key"])) for f in fs] + stands(name) + [T(doubts(r))]
    head = [tr("Archivo")] + [f["name"] for f in fs] + tail
    out = [(tr("Revisión"), [head] + [line(n, r) for n, r in rows])]
    plain = [f for f in fs if f["type"] not in ("lista", "filas")]
    for f in fs:                                                # un renglón por fila, con los datos de su documento al lado: así se puede sumar y cruzar
        if f["type"] == "filas":
            body = [[T(n)] + [cell(x, r["data"].get(x["key"])) for x in plain] + [cell(c, {"v": i["cells"].get(c["key"])}) for c in f["columns"]] + stands(n) + [T(i.get("bad") or "")]
                    for n, r in rows for i in ((r.get("data") or {}).get(f["key"]) or {}).get("items") or []]
            out.append((sheet_of(f), [[tr("Archivo")] + [x["name"] for x in plain] + [c["name"] for c in f["columns"]] + tail] + body))
    for q in lists:
        f = q["f"]
        got = [(n, r) for n, r in rows if in_list(q, f, ((r.get("data") or {}).get(f["key"]) or {}).get("v"))]
        if f["type"] in ("fecha", "numero"):
            got.sort(key=lambda x: x[1]["data"][f["key"]]["v"])
        q["got"] = got
        out.append((q["name"], [head] + [line(n, r) for n, r in got]))
    cites = []
    for n, r in rows:
        for f in fs:
            d = (r.get("data") or {}).get(f["key"]) or {}
            for i in d.get("items") or ([d] if d.get("v") not in (None, "", []) and not d.get("lifted") else []):
                cites.append([T(n), T(f["name"]), T(show(dict(f, type="texto"), i)) if f["type"] in ("lista", "filas") else cell(f, i), T(i.get("q") or tr("(sin cita comprobada)")),
                              i.get("p") if i.get("p") else T(""), T((tr("calculada con ese texto") + (": " + i["how"] if i.get("how") else "")) if i.get("calc") else "")])
    out.append((tr("Citas"), [[tr("Archivo"), tr("Dato"), tr("Valor"), tr("Lo que dice el documento"), tr("Página"), tr("Nota")]] + cites))
    return out


def write(path, sheets, title):
    if path.lower().endswith(".csv"):
        import csv
        # «=HYPERLINK(…)» copiado de un documento ajeno sería una fórmula al abrir el CSV en Excel; un teléfono (+57 300…) o un −5, no
        safe = lambda t: "'" + t if t[:1] in ("=", "@", "\t", "\r") or t[:1] in ("+", "-") and not re.fullmatch(r"[+-][\d\s().,/-]*", t) else t
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            for r in sheets[0][1]:
                csv.writer(f).writerow([safe(c[1]) if isinstance(c, tuple) else c for c in r])
        return
    from . import office
    office.write_sheets(path, sheets, title)


def clock(s):
    """Un tiempo en corto. («h», «min» y «s» son iguales en todos los idiomas de Jayth.)"""
    s = int(max(0, s))
    return "%d h %02d min" % (s // 3600, s % 3600 // 60) if s >= 3600 else "%d min" % (s // 60) if s >= 60 else "%d s" % s


def _index():
    try:
        with open(os.path.join(paths.DATA, "revisiones", "indice.json"), encoding="utf-8") as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(path, asked):
    """Qué se pidió para hacer esta tabla, para poder sacar después otra lista de ella sin volver a leer los documentos."""
    d = {k: v for k, v in _index().items() if time.time() - v.get("ts", 0) < KEEP_DAYS * 86400}
    d[os.path.normcase(os.path.abspath(path))] = dict(asked, ts=time.time())
    folder = os.path.join(paths.DATA, "revisiones")
    os.makedirs(folder, exist_ok=True)
    tmp = os.path.join(folder, "indice.%d.tmp" % threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(folder, "indice.json"))


def made():
    """Las tablas que han salido de una revisión, para no leerlas después como si fueran otro documento."""
    return set(_index())


def recall(path):
    return _index().get(os.path.normcase(os.path.abspath(path)))


def sample(files, stop=None, most=6, secs=8):
    """El texto de unos cuantos documentos que se leen al momento (sin reconocer páginas escaneadas), para saber qué tienen en común."""
    from . import lectura
    out, t0 = [], time.time()
    for p in files[:40]:
        if len(out) >= most or time.time() - t0 > secs or (stop is not None and stop.is_set()):
            break
        try:
            if p.lower().endswith(IMAGES) or os.path.getsize(p) > 5_000_000:
                continue
            if p.lower().endswith(lectura.EXTS):
                t = lectura.full_text(p)
            else:
                with open(p, encoding="utf-8", errors="replace") as f:
                    t = f.read(200_000)
        except Exception:                                       # si no se deja leer, ya se dirá al llegar a él
            continue
        if len(t) > 200:
            out.append(t[:200_000])
    return out


def run(files, fs, extra, path, lists, ask, most, model="", workers=1, stop=None, progress=None, again=False, title="", look=None, now=None, sure=False):
    """Revisa los documentos y escribe la tabla. Devuelve {rows, new, secs, stopped, path}. `ask` puede llamarse desde varios hilos."""
    st = Store(fs, extra, model)
    st.tidy()
    if again:
        st.forget()
    names = {}
    try:
        base = os.path.commonpath([os.path.dirname(p) for p in files]) if len(files) > 1 else os.path.dirname(files[0])
    except ValueError:                                          # unos en C: y otros en D:
        base = ""
    for p in files:
        names[p] = (os.path.relpath(p, base) if base else p).replace("\\", "/")
    todo = [p for p in files if not st.get(p)]
    old = set(todo)                                             # de estos, lo que hubiera guardado era de antes de cambiarlos: hasta que se lean, no valen
    T0, state, lock = time.time(), {"n": len(files) - len(todo), "new": 0, "w": time.time(), "fatal": None, "doing": {}}, threading.Lock()

    seen = {"fs": fs}

    def rows():
        seen["fs"], got = lift(fs, [(names[p], st.done[os.path.normcase(p)]) for p in files if os.path.normcase(p) in st.done and p not in old])
        return settled(seen["fs"], together(seen["fs"], got))

    def save(last=False):
        """La tabla se va escribiendo: si de madrugada se corta la luz, por la mañana está lo hecho hasta ahí."""
        got = rows()
        try:
            write(path, tables(seen["fs"], got, lists), title)
        except PermissionError:                                 # la tiene abierta en Excel: a mitad da igual; al final, con otro nombre
            if last:
                b, e = os.path.splitext(path)
                alt = "%s (%s)%s" % (b, time.strftime("%H-%M"), e)
                write(alt, tables(seen["fs"], got, lists), title)
                return alt
        return path

    def tell(p=""):
        if progress:
            left = len(files) - state["n"]
            rate = (time.time() - T0) / state["new"] if state["new"] else 0
            progress(state["n"], len(files), names.get(p, ""), rate * left)

    own = own_party(sample(files, stop)) if todo else ""

    def work():
        while not (stop is not None and stop.is_set()) and not state["fatal"]:
            with lock:
                if not todo:
                    return
                p = todo.pop(0)
            tell(p)
            t0 = time.time()
            try:
                text = text_of(p, stop, look)
                if not re.search(r"\w", text or ""):
                    raise RuntimeError(tr("no tiene texto que se pueda leer"))
            except Exception as e:
                if not (stop is not None and stop.is_set()):
                    st.put(p, {}, {}, time.time() - t0, str(e)[:200] or type(e).__name__)
            else:
                try:
                    data, bad = review_one(names[p], text, fs, extra, ask, most, own, now, sure)
                except Exception as e:                          # el modelo dejó de contestar: no tiene sentido seguir con los demás
                    if not (stop is not None and stop.is_set()):
                        state["fatal"] = e
                    return
                if stop is not None and stop.is_set():
                    return
                nothing = all(d.get("v") in (None, "", [], "no") for d in data.values()) or \
                    len(text) < 2000 and any(f["type"] == "filas" and not data[f["key"]]["v"] for f in fs)       # (el que cancela no trae productos)
                st.put(p, data, bad, time.time() - t0, seen=re.sub(r"\s+", " ", text).strip()[:600] if nothing else "", mark=marked(text), clue=clues(text) if any(f["type"] == "filas" for f in fs) else None)
            with lock:
                old.discard(p)
                state["n"] += 1
                state["new"] += 1
                due = time.time() - state["w"] > 120
                if due:
                    state["w"] = time.time()
                    save()
            tell()
    tell()
    ths = [threading.Thread(target=work, daemon=True) for _ in range(max(1, min(int(workers or 1), len(todo) or 1)))]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    r = rows()
    out = save(True) if r else path
    return {"rows": r, "fields": seen["fs"], "new": state["new"], "secs": time.time() - T0, "stopped": bool(stop is not None and stop.is_set()), "fatal": state["fatal"], "path": out,
            "left": len(files) - len(r)}
