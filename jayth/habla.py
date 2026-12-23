# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Cómo se dice en voz alta lo que se escribe con cifras, símbolos y abreviaturas, en los ocho idiomas de la lectura:
fechas, horas, monedas, porcentajes, unidades, fracciones, comparaciones, siglas con puntos… (lo usa voice.spoken()).

Dos reglas valen para todo el módulo:
- El contexto manda. «No.» es «number» delante de un número («No. 5») y si no, es la palabra «No»; «min.» son minutos
  detrás de un número y «mínimo» delante; el punto de «etc.» se conserva si ahí termina la frase.
- Nada se pierde. Lo que no se reconoce con seguridad se deja como está: es mejor leer un signo raro que callarse una
  palabra o cambiarla por otra."""
import re
from . import osys

# letra o cifra de una palabra latina. No se usa \\w: en japonés y chino el texto va pegado («価格は$35です») y para \\w eso
# también son letras
W = r"0-9A-Za-z_À-ɏ"
NUM = r"\d{1,3}(?:[  ']\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)*"
B, E = "(?<![%s])" % W, "(?![%s])" % W                       # principio y fin de palabra
CJK = ("ja", "zh")

SYM = {  # lo que se dice de cada signo
    "es": dict(pct="{} por ciento", mil="{} por mil", and_="y", plus="más", minus="menos", deg="grado,grados", fahr=" Fahrenheit", cels="",
               by="por", about="unos", num="número", to="a", times="veces", eq="igual a", ne="distinto de", lt="menor que",
               gt="mayor que", le="menor o igual que", ge="mayor o igual que", pm="más menos", at="arroba", sec="sección", per="por",
               of="de", over="sobre", sq="al cuadrado", cu="al cubo", ver="versión", yes="sí", no="no", done="hecho", todo="pendiente",
               dot="punto",
               root="raíz de"),
    "en": dict(pct="{} percent", mil="{} per thousand", and_="and", plus="plus", minus="minus", deg="degree,degrees",
               fahr=" Fahrenheit", cels=" Celsius", by="by", about="about", num="number", to="to", times="times", eq="equals",
               ne="not equal to", lt="less than", gt="greater than", le="less than or equal to", ge="greater than or equal to",
               pm="plus or minus", at="at", sec="section", per="per", of="of", over="over", sq="squared", cu="cubed", ver="version",
               yes="yes", no="no", done="done", todo="to do", dot="dot",
               root="square root of"),
    "pt": dict(pct="{} por cento", mil="{} por mil", and_="e", plus="mais", minus="menos", deg="grau,graus", fahr=" Fahrenheit", cels="",
               by="por", about="cerca de", num="número", to="a", times="vezes", eq="igual a", ne="diferente de", lt="menor que",
               gt="maior que", le="menor ou igual a", ge="maior ou igual a", pm="mais ou menos", at="arroba", sec="seção", per="por",
               of="de", over="sobre", sq="ao quadrado", cu="ao cubo", ver="versão", yes="sim", no="não", done="feito", todo="pendente",
               dot="ponto",
               root="raiz de"),
    "fr": dict(pct="{} pour cent", mil="{} pour mille", and_="et", plus="plus", minus="moins", deg="degré,degrés", fahr=" Fahrenheit",
               cels="", by="par", about="environ", num="numéro", to="à", times="fois", eq="égale", ne="différent de", lt="inférieur à",
               gt="supérieur à", le="inférieur ou égal à", ge="supérieur ou égal à", pm="plus ou moins", at="arobase", sec="section",
               per="par", of="sur", over="sur", sq="au carré", cu="au cube", ver="version", yes="oui", no="non", done="fait",
               todo="à faire", dot="point",
               root="racine de"),
    "de": dict(pct="{} Prozent", mil="{} Promille", and_="und", plus="plus", minus="minus", deg="Grad", fahr=" Fahrenheit", cels="",
               by="mal", about="etwa", num="Nummer", to="bis", times="mal", eq="gleich", ne="ungleich", lt="kleiner als",
               gt="größer als", le="kleiner oder gleich", ge="größer oder gleich", pm="plus minus", at="at", sec="Paragraf", per="pro",
               of="von", over="durch", sq="hoch zwei", cu="hoch drei", ver="Version", yes="ja", no="nein", done="erledigt", todo="offen",
               dot="Punkt",
               root="Wurzel aus"),
    "it": dict(pct="{} per cento", mil="{} per mille", and_="e", plus="più", minus="meno", deg="grado,gradi", fahr=" Fahrenheit", cels="",
               by="per", about="circa", num="numero", to="a", times="volte", eq="uguale a", ne="diverso da", lt="minore di",
               gt="maggiore di", le="minore o uguale a", ge="maggiore o uguale a", pm="più o meno", at="chiocciola", sec="paragrafo",
               per="per", of="su", over="su", sq="al quadrato", cu="al cubo", ver="versione", yes="sì", no="no", done="fatto",
               todo="da fare", dot="punto",
               root="radice di"),
    "ja": dict(pct="{}パーセント", mil="{}パーミル", and_="と", plus="プラス", minus="マイナス", deg="度", fahr="（華氏）", cels="",
               by="かける", about="約", num="番号", to="から", times="倍", eq="イコール", ne="ノットイコール", lt="小なり",
               gt="大なり", le="以下", ge="以上", pm="プラスマイナス", at="アットマーク", sec="セクション", per="毎", of="", over="",
               sq="の二乗", cu="の三乗", ver="バージョン", yes="はい", no="いいえ", done="完了", todo="未完了", dot="ドット",
               root="ルート"),
    "zh": dict(pct="百分之{}", mil="千分之{}", and_="和", plus="加", minus="负", deg="度", fahr="（华氏）", cels="", by="乘", about="约",
               num="编号", to="到", times="倍", eq="等于", ne="不等于", lt="小于", gt="大于", le="小于等于", ge="大于等于", pm="正负",
               at="at", sec="章节", per="每", of="", over="", sq="的平方", cu="的立方", ver="版本", yes="是", no="否", done="已完成",
               todo="未完成", dot="点",
               root="根号"),
}

# unidad=singular,plural (una sola forma si no cambia; «*»: palabra femenina, para «una hora»)
_UNITS = {
    "es": "TB=tera,teras GB=giga,gigas MB=mega,megas KB=kilobyte,kilobytes Tbps=terabit_por_segundo,terabits_por_segundo "
          "Gbps=gigabit_por_segundo,gigabits_por_segundo Mbps=megabit_por_segundo,megabits_por_segundo "
          "kbps=kilobit_por_segundo,kilobits_por_segundo GHz=gigahercio,gigahercios MHz=megahercio,megahercios kHz=kilohercio,kilohercios "
          "Hz=hercio,hercios ms=milisegundo,milisegundos µs=microsegundo,microsegundos ns=nanosegundo,nanosegundos km=kilómetro,kilómetros "
          "m=metro,metros cm=centímetro,centímetros mm=milímetro,milímetros kg=kilo,kilos g=gramo,gramos mg=miligramo,miligramos "
          "L=litro,litros ml=mililitro,mililitros kWh=kilovatio_hora,kilovatios_hora Wh=vatio_hora,vatios_hora MW=megavatio,megavatios "
          "kW=kilovatio,kilovatios W=vatio,vatios V=voltio,voltios mAh=miliamperio_hora,miliamperios_hora dB=decibelio,decibelios "
          "fps=fotograma_por_segundo,fotogramas_por_segundo rpm=*revolución_por_minuto,revoluciones_por_minuto px=píxel,píxeles "
          "MP=megapíxel,megapíxeles min=minuto,minutos h=*hora,horas s=segundo,segundos ″=*pulgada,pulgadas "
          "m²=metro_cuadrado,metros_cuadrados km²=kilómetro_cuadrado,kilómetros_cuadrados cm²=centímetro_cuadrado,centímetros_cuadrados "
          "m³=metro_cúbico,metros_cúbicos cm³=centímetro_cúbico,centímetros_cúbicos",
    "en": "TB=terabyte,terabytes GB=gigabyte,gigabytes MB=megabyte,megabytes KB=kilobyte,kilobytes "
          "Tbps=terabit_per_second,terabits_per_second Gbps=gigabit_per_second,gigabits_per_second "
          "Mbps=megabit_per_second,megabits_per_second kbps=kilobit_per_second,kilobits_per_second GHz=gigahertz MHz=megahertz "
          "kHz=kilohertz Hz=hertz ms=millisecond,milliseconds µs=microsecond,microseconds ns=nanosecond,nanoseconds "
          "km=kilometer,kilometers m=meter,meters cm=centimeter,centimeters mm=millimeter,millimeters kg=kilogram,kilograms g=gram,grams "
          "mg=milligram,milligrams L=liter,liters ml=milliliter,milliliters kWh=kilowatt_hour,kilowatt_hours Wh=watt_hour,watt_hours "
          "MW=megawatt,megawatts kW=kilowatt,kilowatts W=watt,watts V=volt,volts mAh=milliamp_hour,milliamp_hours dB=decibel,decibels "
          "fps=frame_per_second,frames_per_second rpm=revolution_per_minute,revolutions_per_minute px=pixel,pixels "
          "MP=megapixel,megapixels min=minute,minutes h=hour,hours s=second,seconds ″=inch,inches ft=foot,feet lb=pound,pounds "
          "lbs=pound,pounds oz=ounce,ounces mph=mile_per_hour,miles_per_hour mi=mile,miles m²=square_meter,square_meters "
          "km²=square_kilometer,square_kilometers cm²=square_centimeter,square_centimeters m³=cubic_meter,cubic_meters "
          "cm³=cubic_centimeter,cubic_centimeters",
    "pt": "TB=terabyte,terabytes GB=gigabyte,gigabytes MB=megabyte,megabytes KB=kilobyte,kilobytes "
          "Tbps=terabit_por_segundo,terabits_por_segundo Gbps=gigabit_por_segundo,gigabits_por_segundo "
          "Mbps=megabit_por_segundo,megabits_por_segundo kbps=quilobit_por_segundo,quilobits_por_segundo GHz=gigahertz MHz=megahertz "
          "kHz=quilohertz Hz=hertz ms=milissegundo,milissegundos µs=microssegundo,microssegundos ns=nanossegundo,nanossegundos "
          "km=quilômetro,quilômetros m=metro,metros cm=centímetro,centímetros mm=milímetro,milímetros kg=quilo,quilos g=grama,gramas "
          "mg=miligrama,miligramas L=litro,litros ml=mililitro,mililitros kWh=quilowatt_hora,quilowatts_hora Wh=watt_hora,watts_hora "
          "MW=megawatt,megawatts kW=quilowatt,quilowatts W=watt,watts V=volt,volts mAh=miliampere_hora,miliamperes_hora "
          "dB=decibel,decibéis fps=quadro_por_segundo,quadros_por_segundo rpm=*rotação_por_minuto,rotações_por_minuto px=pixel,pixels "
          "MP=megapixel,megapixels min=minuto,minutos h=*hora,horas s=segundo,segundos ″=*polegada,polegadas "
          "m²=metro_quadrado,metros_quadrados km²=quilômetro_quadrado,quilômetros_quadrados cm²=centímetro_quadrado,centímetros_quadrados "
          "m³=metro_cúbico,metros_cúbicos cm³=centímetro_cúbico,centímetros_cúbicos",
    "fr": "TB=téraoctet,téraoctets To=téraoctet,téraoctets GB=gigaoctet,gigaoctets Go=gigaoctet,gigaoctets MB=mégaoctet,mégaoctets "
          "Mo=mégaoctet,mégaoctets KB=kilooctet,kilooctets Ko=kilooctet,kilooctets ko=kilooctet,kilooctets "
          "Tbps=térabit_par_seconde,térabits_par_seconde Gbps=gigabit_par_seconde,gigabits_par_seconde "
          "Mbps=mégabit_par_seconde,mégabits_par_seconde kbps=kilobit_par_seconde,kilobits_par_seconde GHz=gigahertz MHz=mégahertz "
          "kHz=kilohertz Hz=hertz ms=*milliseconde,millisecondes µs=*microseconde,microsecondes ns=*nanoseconde,nanosecondes "
          "km=kilomètre,kilomètres m=mètre,mètres cm=centimètre,centimètres mm=millimètre,millimètres kg=kilo,kilos g=gramme,grammes "
          "mg=milligramme,milligrammes L=litre,litres ml=millilitre,millilitres kWh=kilowattheure,kilowattheures Wh=wattheure,wattheures "
          "MW=mégawatt,mégawatts kW=kilowatt,kilowatts W=watt,watts V=volt,volts mAh=milliampère_heure,milliampères_heure "
          "dB=décibel,décibels fps=*image_par_seconde,images_par_seconde rpm=tour_par_minute,tours_par_minute px=pixel,pixels "
          "MP=mégapixel,mégapixels min=*minute,minutes h=*heure,heures s=*seconde,secondes ″=pouce,pouces m²=mètre_carré,mètres_carrés "
          "km²=kilomètre_carré,kilomètres_carrés cm²=centimètre_carré,centimètres_carrés m³=mètre_cube,mètres_cubes "
          "cm³=centimètre_cube,centimètres_cubes",
    "de": "TB=Terabyte GB=Gigabyte MB=Megabyte KB=Kilobyte Tbps=Terabit_pro_Sekunde Gbps=Gigabit_pro_Sekunde Mbps=Megabit_pro_Sekunde "
          "kbps=Kilobit_pro_Sekunde GHz=Gigahertz MHz=Megahertz kHz=Kilohertz Hz=Hertz ms=*Millisekunde,Millisekunden "
          "µs=*Mikrosekunde,Mikrosekunden ns=*Nanosekunde,Nanosekunden km=Kilometer m=Meter cm=Zentimeter mm=Millimeter kg=Kilo g=Gramm "
          "mg=Milligramm L=Liter ml=Milliliter kWh=*Kilowattstunde,Kilowattstunden Wh=*Wattstunde,Wattstunden MW=Megawatt kW=Kilowatt "
          "W=Watt V=Volt mAh=*Milliamperestunde,Milliamperestunden dB=Dezibel fps=Bild_pro_Sekunde,Bilder_pro_Sekunde "
          "rpm=*Umdrehung_pro_Minute,Umdrehungen_pro_Minute px=Pixel MP=Megapixel min=*Minute,Minuten h=*Stunde,Stunden Std=*Stunde,Stunden "
          "s=*Sekunde,Sekunden Sek=*Sekunde,Sekunden ″=Zoll m²=Quadratmeter km²=Quadratkilometer cm²=Quadratzentimeter m³=Kubikmeter "
          "cm³=Kubikzentimeter",
    "it": "TB=terabyte GB=gigabyte MB=megabyte KB=kilobyte Tbps=terabit_al_secondo Gbps=gigabit_al_secondo Mbps=megabit_al_secondo "
          "kbps=kilobit_al_secondo GHz=gigahertz MHz=megahertz kHz=kilohertz Hz=hertz ms=millisecondo,millisecondi "
          "µs=microsecondo,microsecondi ns=nanosecondo,nanosecondi km=chilometro,chilometri m=metro,metri cm=centimetro,centimetri "
          "mm=millimetro,millimetri kg=chilo,chili g=grammo,grammi mg=milligrammo,milligrammi L=litro,litri ml=millilitro,millilitri "
          "kWh=chilowattora Wh=wattora MW=megawatt kW=chilowatt W=watt V=volt mAh=milliamperora dB=decibel "
          "fps=fotogramma_al_secondo,fotogrammi_al_secondo rpm=giro_al_minuto,giri_al_minuto px=pixel MP=megapixel min=minuto,minuti "
          "h=*ora,ore s=secondo,secondi ″=pollice,pollici m²=metro_quadrato,metri_quadrati km²=chilometro_quadrato,chilometri_quadrati "
          "cm²=centimetro_quadrato,centimetri_quadrati m³=metro_cubo,metri_cubi cm³=centimetro_cubo,centimetri_cubi",
    "ja": "TB=テラバイト GB=ギガバイト MB=メガバイト KB=キロバイト Gbps=ギガビット毎秒 Mbps=メガビット毎秒 kbps=キロビット毎秒 "
          "GHz=ギガヘルツ MHz=メガヘルツ kHz=キロヘルツ Hz=ヘルツ ms=ミリ秒 µs=マイクロ秒 ns=ナノ秒 km=キロメートル m=メートル "
          "cm=センチメートル mm=ミリメートル kg=キログラム g=グラム mg=ミリグラム L=リットル ml=ミリリットル kWh=キロワット時 Wh=ワット時 "
          "MW=メガワット kW=キロワット W=ワット V=ボルト mAh=ミリアンペア時 dB=デシベル fps=フレーム毎秒 rpm=回転毎分 px=ピクセル "
          "MP=メガピクセル min=分 h=時間 s=秒 ″=インチ m²=平方メートル km²=平方キロメートル cm²=平方センチメートル m³=立方メートル "
          "cm³=立方センチメートル",
    "zh": "TB=TB GB=GB MB=MB KB=KB Gbps=Gbps Mbps=Mbps kbps=kbps GHz=吉赫兹 MHz=兆赫兹 kHz=千赫兹 Hz=赫兹 ms=毫秒 µs=微秒 ns=纳秒 "
          "km=公里 m=米 cm=厘米 mm=毫米 kg=公斤 g=克 mg=毫克 L=升 ml=毫升 kWh=千瓦时 Wh=瓦时 MW=兆瓦 kW=千瓦 W=瓦 V=伏 mAh=毫安时 "
          "dB=分贝 fps=帧每秒 rpm=转每分钟 px=像素 MP=百万像素 min=分钟 h=小时 s=秒 ″=英寸 m²=平方米 km²=平方公里 cm²=平方厘米 m³=立方米 "
          "cm³=立方厘米",
}


def _forms(s):
    fem = s.startswith("*")
    f = s.lstrip("*").replace("_", " ").split(",")
    return f[0], f[-1], fem


UNITS = {l: {k: _forms(v) for k, v in (x.split("=", 1) for x in s.split())} for l, s in _UNITS.items()}
_ALIAS = {"kB": "KB", "TiB": "TB", "GiB": "GB", "MiB": "MB", "KiB": "KB", "gb": "GB", "mb": "MB", "tb": "TB", "Gb": "GB", "Mb": "MB",
          "Kg": "kg", "KG": "kg", "Km": "km", "KM": "km", "kph": "km/h", "l": "L", "mL": "ml", "μs": "µs", "us": "µs", "hr": "h", "hrs": "h",
          "hs": "h", "Hs": "h", "mins": "min", "seg": "s", "segs": "s", "sec": "s", "secs": "s", "FPS": "fps", "RPM": "rpm", "KW": "kW",
          "KWh": "kWh", "kwh": "kWh", "Mbit/s": "Mbps", "Gbit/s": "Gbps", "Mb/s": "Mbps", "Gb/s": "Gbps", "m2": "m²", "km2": "km²",
          "cm2": "cm²", "m3": "m³", "cm3": "cm³", "dBA": "dB"}
_ONE = {"es": ("un", "una"), "pt": ("um", "uma"), "fr": ("un", "une"), "de": ("ein", "eine"), "it": ("un", "una")}

# «/s», «/mes»…: cómo se dice «por»; los que no están, con la palabra general (SYM: per)
_PER = {"es": {"mes": "al mes", "año": "al año", "día": "al día", "dia": "al día", "semana": "a la semana"},
        "pt": {}, "en": {}, "fr": {}, "de": {},
        "it": {"mese": "al mese", "anno": "all'anno", "giorno": "al giorno", "settimana": "alla settimana", "h": "all'ora", "ora": "all'ora",
               "s": "al secondo", "min": "al minuto"},
        "ja": {"s": "毎秒", "min": "毎分", "h": "毎時", "日": "毎日", "月": "毎月", "年": "毎年"},        # va delante del número
        "zh": {"s": "每秒", "min": "每分钟", "h": "每小时", "天": "每天", "日": "每日", "月": "每月", "年": "每年", "人": "每人"}}
# palabras que, tras un número y otra palabra, se dicen «por…»: «30 tokens/s», «8 horas/día» (las demás barras son listas)
_PER_WORDS = set("mes año día dia semana hora segundo minuto persona usuario noche month year day week hour second minute person user "
                 "night mês ano semana pessoa usuário noite mois an jour semaine heure seconde personne utilisateur nuit Monat Jahr Tag "
                 "Woche Stunde Sekunde Minute Person Nutzer Nacht mese anno giorno settimana ora secondo minuto persona utente notte".split())

_MONEY = {  # moneda: (singular, plural) en cada idioma; lo que falte se deja con su código
    "USD": {"es": "dólar,dólares", "en": "dollar,dollars", "pt": "dólar,dólares", "fr": "dollar,dollars", "de": "Dollar", "it": "dollaro,dollari",
            "ja": "ドル", "zh": "美元"},
    "EUR": {"es": "euro,euros", "en": "euro,euros", "pt": "euro,euros", "fr": "euro,euros", "de": "Euro", "it": "euro", "ja": "ユーロ", "zh": "欧元"},
    "GBP": {"es": "*libra,libras", "en": "pound,pounds", "pt": "*libra,libras", "fr": "*livre,livres", "de": "Pfund", "it": "*sterlina,sterline",
            "ja": "ポンド", "zh": "英镑"},
    "JPY": {"es": "yen,yenes", "en": "yen", "pt": "iene,ienes", "fr": "yen,yens", "de": "Yen", "it": "yen", "ja": "円", "zh": "日元"},
    "CNY": {"es": "yuan,yuanes", "en": "yuan", "pt": "yuan,yuans", "fr": "yuan,yuans", "de": "Yuan", "it": "yuan", "ja": "元", "zh": "元"},
    "BRL": {"es": "real,reales", "en": "real,reais", "pt": "real,reais", "fr": "real,reais", "de": "Real", "it": "real", "ja": "レアル", "zh": "雷亚尔"},
    "INR": {"es": "*rupia,rupias", "en": "rupee,rupees", "pt": "*rupia,rupias", "fr": "*roupie,roupies", "de": "*Rupie,Rupien", "it": "*rupia,rupie",
            "ja": "ルピー", "zh": "卢比"},
    "COP": {"es": "peso_colombiano,pesos_colombianos", "en": "Colombian_peso,Colombian_pesos", "pt": "peso_colombiano,pesos_colombianos"},
    "MXN": {"es": "peso_mexicano,pesos_mexicanos", "en": "Mexican_peso,Mexican_pesos", "pt": "peso_mexicano,pesos_mexicanos"},
    "ARS": {"es": "peso_argentino,pesos_argentinos", "en": "Argentine_peso,Argentine_pesos", "pt": "peso_argentino,pesos_argentinos"},
    "CLP": {"es": "peso_chileno,pesos_chilenos", "en": "Chilean_peso,Chilean_pesos", "pt": "peso_chileno,pesos_chilenos"},
    "PEN": {"es": "sol,soles", "en": "sol,soles", "pt": "sol,sóis"},
    "CHF": {"es": "franco_suizo,francos_suizos", "en": "Swiss_franc,Swiss_francs", "fr": "franc_suisse,francs_suisses",
            "de": "Schweizer_Franken", "it": "franco_svizzero,franchi_svizzeri", "pt": "franco_suíço,francos_suíços"},
}
_SIGN = {"US$": "USD", "R$": "BRL", "MX$": "MXN", "COL$": "COP", "AR$": "ARS", "CLP$": "CLP", "S/": "PEN", "$": "USD", "€": "EUR", "£": "GBP",
         "¥": "JPY", "￥": "JPY", "₹": "INR"}
# en estos países «$» es su peso. Donde un dólar son cientos o miles de pesos, una cifra pequeña («$35 al mes») sigue siendo en dólares
_PESO = {"MX": 0, "UY": 0, "DO": 0, "CU": 0, "CO": 500, "CL": 500, "AR": 500}


def peso(num, mult, lang):
    """¿«$» son pesos? Solo en español y según el país que tenga puesto el equipo."""
    least = _PESO.get(osys.region()) if lang == "es" else None
    return least is not None and (bool(mult) or value(num) >= least)


# si detrás ya se dice la moneda («$20.000 pesos», «$35 dólares»), el signo sobra
_COIN_WORD = re.compile(r"\s?(?:de\s+)?(?:d[oó]lar|dollar|dollaro|dollari|peso|euro|sol(?:es)?\b|real|reais|yen|yuan|libra|pound|pfund|bol[ií]var|"
                        r"col[oó]n|quetzal|lempira|guaran)", re.I)

# múltiplos escritos con letra o abreviados junto a una cantidad: abreviatura → palabra (en plural)
_SCALE = {
    "es": {"k": "mil", "K": "mil", "M": "millones", "MM": "millones", "B": "mil millones", "mil millones": "", "mil": "", "millones": "",
           "millón": "", "billones": "", "billón": ""},
    "en": {"k": "thousand", "K": "thousand", "M": "million", "B": "billion", "bn": "billion", "T": "trillion", "thousand": "", "million": "",
           "billion": "", "trillion": ""},
    "pt": {"k": "mil", "K": "mil", "M": "milhões", "mi": "milhões", "bi": "bilhões", "B": "bilhões", "mil": "", "milhões": "", "milhão": "",
           "bilhões": "", "bilhão": "", "mil milhões": ""},
    "fr": {"k": "mille", "K": "mille", "M": "millions", "Mds": "milliards", "Md": "milliards", "mille": "", "millions": "", "million": "",
           "milliards": "", "milliard": ""},
    "de": {"k": "Tausend", "Tsd.": "Tausend", "Tsd": "Tausend", "Mio.": "Millionen", "Mio": "Millionen", "Mrd.": "Milliarden",
           "Mrd": "Milliarden", "Millionen": "", "Million": "", "Milliarden": "", "Milliarde": "", "Tausend": ""},
    "it": {"k": "mila", "K": "mila", "M": "milioni", "mln": "milioni", "mld": "miliardi", "mila": "", "milioni": "", "milione": "",
           "miliardi": "", "miliardo": ""},
    "ja": {"千": "", "万": "", "億": "", "兆": ""}, "zh": {"千": "", "万": "", "亿": ""},
}
_SCALE1 = {"millones": "millón", "milhões": "milhão", "bilhões": "bilhão", "millions": "million", "milliards": "milliard", "Millionen": "Million",
           "Milliarden": "Milliarde", "milioni": "milione", "miliardi": "miliardo"}
_SCALE_OF = {"es": "de ", "pt": "de ", "fr": "de ", "it": "di "}        # «5 millones de dólares»

MONTHS = {"es": ("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre", "{d} de {m} de {y}"),
          "pt": ("janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro", "{d} de {m} de {y}"),
          "fr": ("janvier février mars avril mai juin juillet août septembre octobre novembre décembre", "{d} {m} {y}"),
          "it": ("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre", "{d} {m} {y}"),
          "de": ("Januar Februar März April Mai Juni Juli August September Oktober November Dezember", "{d}. {m} {y}"),
          "en": ("January February March April May June July August September October November December", "{m} {d}, {y}"),
          "ja": (" ".join("%d月" % i for i in range(1, 13)), "{y}年{m}{d}日"), "zh": (" ".join("%d月" % i for i in range(1, 13)), "{y}年{m}{d}日")}
# delante de un «15/12» sin año, dicen que es una fecha y no una fracción
_DAY_WORD = {"es": r"el|del|al|d[ií]a", "pt": r"dia|em|at[eé]|no", "fr": r"le|du|au", "it": r"il|del|dal|al", "de": r"am|vom|bis|zum|den",
             "en": r"on|by|until|since|before|after"}
_SHORT = {"es": "{d} de {m}", "pt": "{d} de {m}", "fr": "{d} {m}", "it": "{d} {m}", "de": "{d}. {m}", "en": "{m} {d}"}

# Abreviaturas: «lo escrito»: «lo que se dice|cuándo». Cuándo: n, delante de un número; N, delante de un nombre propio; p, detrás
# de un número; x, nunca detrás de un número («5 min.» son minutos); e, puede cerrar la frase (entonces conserva el punto). Sin nada, siempre.
_ABBR = {
    "es": {"p. ej.": "por ejemplo", "etc.": "etcétera|e", "aprox.": "aproximadamente", "Sr.": "señor|N", "Sra.": "señora|N",
           "Srta.": "señorita|N", "Dr.": "doctor|N", "Dra.": "doctora|N", "Prof.": "profesor|N", "Ing.": "ingeniero|N", "Lic.": "licenciado|N",
           "núm.": "número|n", "n.º": "número|n", "nº": "número|n", "n°": "número|n", "n.": "número|n", "pág.": "página|n", "págs.": "páginas|n",
           "No.": "número|nm", "Nro.": "número|n",
           "cap.": "capítulo|n", "fig.": "figura|n", "art.": "artículo|n", "vol.": "volumen|n", "tel.": "teléfono", "máx.": "máximo",
           "max.": "máximo", "mín.": "mínimo", "min.": "mínimo|x", "vs.": "contra", "EE. UU.": "Estados Unidos|e", "Ud.": "usted", "Uds.": "ustedes",
           "Vd.": "usted", "a. C.": "antes de Cristo|pe", "d. C.": "después de Cristo|pe", "a. m.": "a eme|pe", "p. m.": "pe eme|pe",
           "Avda.": "avenida", "Av.": "avenida|N", "dpto.": "departamento", "ref.": "referencia", "incl.": "incluido", "c/u": "cada uno|e",
           "s/n": "sin número|e"},
    "en": {"e.g.": "for example", "i.e.": "that is", "etc.": "et cetera|e", "vs.": "versus", "approx.": "approximately", "Mr.": "Mister|N",
           "Mrs.": "Missus|N", "Ms.": "Miss|N", "Dr.": "Doctor|N", "Prof.": "Professor|N", "Jr.": "Junior|e", "No.": "number|n", "Nos.": "numbers|n",
           "no.": "number|n", "min.": "minimum|x", "max.": "maximum", "p.": "page|n", "pp.": "pages|n", "Fig.": "figure|n", "vol.": "volume|n",
           "sec.": "section|n", "a.k.a.": "also known as", "w/o": "without", "w/": "with", "dept.": "department", "a.m.": "A M|pe", "p.m.": "P M|pe",
           "am": "A M|p", "pm": "P M|p"},
    "pt": {"p. ex.": "por exemplo", "etc.": "etcétera|e", "aprox.": "aproximadamente", "Sr.": "senhor|N", "Sra.": "senhora|N", "Dr.": "doutor|N",
           "Dra.": "doutora|N", "Prof.": "professor|N", "n.º": "número|n", "nº": "número|n", "n°": "número|n", "núm.": "número|n", "pág.": "página|n",
           "ex.": "por exemplo", "cap.": "capítulo|n", "fig.": "figura|n",
           "tel.": "telefone", "máx.": "máximo", "mín.": "mínimo", "min.": "mínimo|x", "vs.": "contra",
           "a. C.": "antes de Cristo|pe", "d. C.": "depois de Cristo|pe"},
    "fr": {"p. ex.": "par exemple", "ex.": "par exemple", "etc.": "et cetera|e", "env.": "environ", "M.": "Monsieur|N", "MM.": "Messieurs|N", "Mme": "Madame",
           "Mlle": "Mademoiselle", "Dr": "Docteur|N", "Pr": "Professeur|N", "n°": "numéro|n", "nº": "numéro|n", "c.-à-d.": "c'est-à-dire",
           "p.": "page|n", "chap.": "chapitre|n", "fig.": "figure|n", "tél.": "téléphone", "max.": "maximum", "min.": "minimum|x", "vs.": "contre",
           "av. J.-C.": "avant Jésus-Christ|pe", "apr. J.-C.": "après Jésus-Christ|pe"},
    "de": {"z. B.": "zum Beispiel", "usw.": "und so weiter|e", "etc.": "et cetera|e", "bzw.": "beziehungsweise", "ca.": "circa", "d. h.": "das heißt",
           "Nr.": "Nummer|n", "u. a.": "unter anderem", "inkl.": "inklusive", "ggf.": "gegebenenfalls", "evtl.": "eventuell", "Hr.": "Herr|N",
           "Fr.": "Frau|N", "Dr.": "Doktor|N", "Prof.": "Professor|N", "S.": "Seite|n", "Kap.": "Kapitel|n", "Abb.": "Abbildung|n",
           "max.": "maximal", "min.": "mindestens|x", "vgl.": "vergleiche", "Tel.": "Telefon", "Jh.": "Jahrhundert|e", "v. Chr.": "vor Christus|pe",
           "n. Chr.": "nach Christus|pe", "vs.": "gegen", "Mio.": "Millionen|p", "Mrd.": "Milliarden|p", "Tsd.": "Tausend|p"},
    "it": {"ad es.": "ad esempio", "p. es.": "per esempio", "es.": "per esempio", "ecc.": "eccetera|e", "etc.": "eccetera|e", "ca.": "circa",
           "Sig.": "signor|N", "Sig.ra": "signora|N", "Dott.": "dottor|N", "Dott.ssa": "dottoressa|N", "Prof.": "professor|N", "Ing.": "ingegner|N",
           "Avv.": "avvocato|N", "n.": "numero|n", "n°": "numero|n", "nº": "numero|n", "pag.": "pagina|n", "cap.": "capitolo|n", "fig.": "figura|n",
           "tel.": "telefono", "max.": "massimo", "min.": "minimo|x", "vs.": "contro", "a. C.": "avanti Cristo|pe", "d. C.": "dopo Cristo|pe"},
}
# tras «M.» o «Dr.», estas palabras no son un apellido sino el principio de otra frase («Plan M. Ensuite, …»)
_STARTS = set("""Ensuite Puis Le La Les Il Elle Ils Elles On Nous Vous Je Tu Ce Cet Cette Ces Si Pour Mais Et Ou Donc Un Une Des Dans En Au Aux
    Après Avant Voici Voilà Avec Sans Sur Sous Quand Comme Cela Ça Notre Votre Mon Ma Mes Son Sa Ses Alors Ainsi Enfin Oui Non Merci Que Qui
    El Los Las Una Uno Luego Después Entonces Pero También Este Esta Esto Es Hay No Sí Así Con Sin Cuando Porque The Then It This That He She
    We They You And But So If In On At For A An Der Die Das Dann Und Aber Es Wir Sie Ich Wenn O Os As Um Uma Depois Mas E Gli Poi Ma""".split())

_ORD = {"es": ("primero segundo tercero cuarto quinto sexto séptimo octavo noveno décimo", "oa"),
        "pt": ("primeiro segundo terceiro quarto quinto sexto sétimo oitavo nono décimo", "oa"),
        "it": ("primo secondo terzo quarto quinto sesto settimo ottavo nono decimo", "oa")}
_FRAC = {"es": {(1, 2): "un medio", (1, 3): "un tercio", (2, 3): "dos tercios", (1, 4): "un cuarto", (3, 4): "tres cuartos"},
         "en": {(1, 2): "one half", (1, 3): "one third", (2, 3): "two thirds", (1, 4): "one quarter", (3, 4): "three quarters"},
         "pt": {(1, 2): "um meio", (1, 3): "um terço", (2, 3): "dois terços", (1, 4): "um quarto", (3, 4): "três quartos"},
         "fr": {(1, 2): "un demi", (1, 3): "un tiers", (2, 3): "deux tiers", (1, 4): "un quart", (3, 4): "trois quarts"},
         "de": {(1, 2): "ein halb", (1, 3): "ein Drittel", (2, 3): "zwei Drittel", (1, 4): "ein Viertel", (3, 4): "drei Viertel"},
         "it": {(1, 2): "un mezzo", (1, 3): "un terzo", (2, 3): "due terzi", (1, 4): "un quarto", (3, 4): "tre quarti"}}
_HALF = {"es": ("medio", "media"), "pt": ("meio", "meia"), "it": ("mezzo", "mezza")}      # «1/2 taza» → «media taza»
_AND_HALF = {"es": "y medio", "en": "and a half", "pt": "e meio", "fr": "et demi", "it": "e mezzo", "de": "einhalb"}
# delante de «1/3»: es la parte 1 de 3, no un tercio
_STEP = re.compile(r"(?:paso|parte|cap[ií]tulo|fase|p[aá]gina|secci[oó]n|tarea|archivo|nivel|episodio|diapositiva|lecci[oó]n|intento|prueba|"
                   r"ronda|step|part|chapter|phase|page|section|task|file|level|episode|slide|lesson|attempt|test|round|passo|etapa|tentativa|"
                   r"étape|partie|tâche|fichier|niveau|schritt|teil|kapitel|seite|aufgabe|datei|versuch|pagina|passaggio|capitolo)\s*:?\s*$", re.I)
_VULGAR = {"½": "1/2", "⅓": "1/3", "⅔": "2/3", "¼": "1/4", "¾": "3/4", "⅛": "1/8", "⅜": "3/8", "⅝": "5/8", "⅞": "7/8", "⅕": "1/5"}


def _pre(m, n=60):
    """Lo que hay justo antes de una coincidencia. Solo un trozo: mirar cada vez desde el principio se atascaba en
    textos largos (varios segundos con la ventana parada)."""
    return m.string[max(0, m.start() - n):m.start()]


def _post(m, n=60):
    return m.string[m.end():m.end() + n]


def value(num):
    """El valor aproximado de un número escrito con cualquier separador (solo para saber si es 1, o cuál es mayor)."""
    n = re.sub(r"[\s  ']", "", num)
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", n) and not n.startswith("0"):
        return float(re.sub(r"[.,]", "", n))
    head, _, tail = n.replace(",", ".").rpartition(".")
    try:
        return float(head.replace(".", "") + "." + tail) if head else float(tail)
    except ValueError:
        return 0.0


def _count(num, forms, lang):
    """«1», (hora, horas) → «una hora»; «2» → «2 horas»."""
    v = value(num)
    if lang in CJK:
        return num + forms[0]
    one = v == 1 if lang != "fr" else v < 2
    if v == 1 and num.strip() == "1" and lang in _ONE:
        num = _ONE[lang][forms[2]]
        if num == "una" and lang == "it" and forms[0][0] in "aeiou":
            return "un'" + forms[0]
    return "%s %s" % (num, forms[0] if one else forms[1])


def _unit(u, lang):
    return UNITS[lang].get(u) or UNITS[lang].get(_ALIAS.get(u, ""))


def _per(w, lang):
    """«/s» → «por segundo»; «/mes» → «al mes»."""
    known = _PER[lang].get(w) or _PER[lang].get(_ALIAS.get(w, ""))
    f = _unit(w, lang)
    return known or "%s %s" % (SYM[lang]["per"], f[0] if f else w)


def _with_per(num, forms, w, lang):
    if lang in CJK:
        p = _PER[lang].get(w) or _PER[lang].get(_ALIAS.get(w, ""))
        return p + _count(num, forms, lang) if p else _count(num, forms, lang) + SYM[lang]["per"] + ((_unit(w, lang) or (w,))[0])
    return "%s %s" % (_count(num, forms, lang), _per(w, lang))


# ---------------------------------------------------------------- reglas (en el orden en que se aplican)
def _date(y, mo, d, lang, short=False):
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return None
    names, fmt = MONTHS[lang]
    y = y if y > 99 else 1900 + y if y >= 70 else 2000 + y
    return (_SHORT[lang] if short else fmt).format(d=d, m=names.split()[mo - 1], y=y)


def dates(t, lang):
    def iso(m):
        s = _date(int(m.group(1)), int(m.group(2)), int(m.group(3)), lang)
        if s is None:
            return m.group(0)
        hour = m.group(4)
        return s + (("" if lang in CJK else ", ") + hour if hour else "") + (" UTC" if m.group(5) == "Z" else "")
    t = re.sub(r"(?<![\d/.-])(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T ](\d{2}:\d{2}(?::\d{2})?)(?:\.\d+)?(Z)?)?(?![\d/-])(?!\.\d)", iso, t)

    def dmy(m):
        a, b, y = int(m.group(1)), int(m.group(3)), int(m.group(4))
        month_first = lang == "en" and m.group(2) != "."
        if month_first and a > 12 >= b or not month_first and b > 12 >= a:
            month_first = not month_first                              # «12/25/2026» en español: solo puede ser así
        s = _date(y, a, b, lang) if month_first else _date(y, b, a, lang)
        return s or m.group(0)
    t = re.sub(r"(?<![\d/.,-])(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d{2})(?![\d/-])(?!\.\d)", dmy, t)
    if lang not in _SHORT:
        return re.sub(r"(?<![\d/.-])(\d{4})-(0[1-9]|1[0-2])(?![\d/-])", r"\1年\2月", t).replace("年0", "年")

    def short(m):
        a, b = int(m.group(2)), int(m.group(4))
        if (a, b) == (24, 7):
            return m.group(0)
        mo, d = (a, b) if lang == "en" and a <= 12 else (b, a)
        s = _date(2000, mo, d, lang, short=True)
        return m.group(1) + s if s else m.group(0)
    sep = r"([/.])" if lang == "de" else r"(/)"
    end = r"\.?(?![\d/%])" if lang == "de" else r"(?![\d/%])"
    t = re.sub(r"(?i)(%s(?:%s)\s+)(\d{1,2})%s(\d{1,2})%s" % (B, _DAY_WORD[lang], sep, end), short, t)
    names = MONTHS[lang][0].split()

    def ym(m):
        n = names[int(m.group(2)) - 1]
        return "%s %s%s" % (n, "de " if lang in ("es", "pt") else "", m.group(1))
    t = re.sub(r"(?<![\d/.-])((?:19|20)\d{2})-(0[1-9]|1[0-2])(?![\d/-])", ym, t)
    abbr = {}                                                                     # «15 dic. 2026», «Dec. 15»
    for n in names:
        for k in {n[:3], n[:4]}:
            if len(n) > 4 and k not in names:
                abbr[k] = n
    alt = "|".join(sorted(abbr, key=len, reverse=True))
    if lang == "en":
        return re.sub(r"%s(%s)\.?(?=\s\d{1,2}(?:%s|,))" % (B, alt, E), lambda m: abbr[m.group(1)], t)
    return re.sub(r"(?<=\d)(\.?\s(?:de\s)?)(%s)\.?(?=\s(?:de\s)?\d{4}%s)" % (alt, E), lambda m: m.group(1) + abbr[m.group(2)], t)


def times(t, lang):
    to = SYM[lang]["to"]
    t = re.sub(r"(?<![\d:])(\d{1,2}:\d{2})\s?[–—-]\s?(\d{1,2}:\d{2})(?![\d:])",
               (r"\1%s\2" if lang in CJK else r"\1 %s \2") % to, t)
    if lang in CJK:
        h, mi = ("時", "分") if lang == "ja" else ("点", "分")
        t = re.sub(r"(?<![\d:.])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])",
                   lambda m: m.group(1) + h + ("" if m.group(2) == "00" else m.group(2).lstrip("0") + mi), t)
        return t

    def hm(m):                                                                    # 1h30, 2 h 15 min
        a = _count(m.group(1), _unit("h", lang), lang)
        return "%s %s%s" % (a, "" if lang in ("fr", "en", "de") else SYM[lang]["and_"] + " ", _count(m.group(2).lstrip("0") or "0", _unit("min", lang), lang)
                            if lang != "fr" or m.group(3) else m.group(2))
    t = re.sub(r"%s(\d{1,3})\s?h\s?(\d{2})(\s?min)?%s(?![:.,]\d)(\.(?=\s[a-zà-ÿ]|[,;)]))?" % (B, E), hm, t)
    return re.sub(r"(?<=\d:\d{2})\s?h(?:s|rs)?%s" % E, " " + UNITS[lang]["h"][1], t)                        # «14:30 h»


_ABBR_RE = {}


def _abbr_rules(lang):
    """[(expresión, lo que se dice, cuándo)] de las abreviaturas del idioma, las más largas primero."""
    if lang not in _ABBR_RE:
        rules = []
        for a, v in sorted(_ABBR.get(lang, {}).items(), key=lambda kv: -len(kv[0])):
            say, _, when = v.partition("|")
            pat = re.escape(a).replace(r"\.\ ", r"\.[ \u00a0]?").replace(r"\.\-", r"\.-?")
            if a[0].islower() or lang != "de" and len(a) > 3:                      # «dr. Gómez» también vale
                pat = "[%s%s]" % (a[0].lower(), a[0].upper()) + pat[len(re.escape(a[0])):]
            rules.append((re.compile(r"(?<![%s.])%s%s" % (W, pat, "" if a[-1] == "/" else E)), say, when))
        _ABBR_RE[lang] = rules
    return _ABBR_RE[lang]


def abbreviations(t, lang):
    for rx, say, when in _abbr_rules(lang):
        def f(m):
            before, after = _pre(m), _post(m)
            nxt = after.lstrip()
            ends = not nxt or after[:1] == "\n" or nxt[0] in "\x02)" and not nxt[1:].strip()
            if "n" in when and not re.match(r"[ \u00a0]?#?\d", after):
                return m.group(0)
            if "m" in when and not re.search(r"[^\s.:;!?…]\s?$", before):      # «el Decreto No. 5» es un número; «¿Va bien? No. 5 pruebas fallan», no
                return m.group(0)
            if "N" in when:
                name = re.match(r"\s?([A-ZÀ-ÞĀ-Ž][%s'’-]*)" % W, after)
                if not name or name.group(1) in _STARTS:
                    return m.group(0)
            if ("p" in when or "x" in when) and bool(re.search(r"\d\s?$", before)) != ("p" in when):
                return m.group(0)
            out = (" " if "p" in when and before[-1:].isdigit() else "") + say
            if m.group(0)[0].isupper() and say[0].islower() and re.search(r"(?:^|[.!?…]\s|\n)$", before):
                out = out[0].upper() + out[1:]
            # el punto era también el de la frase: se conserva para que la lectura haga su pausa
            if m.group(0)[-1] == "." and (ends or "e" in when and re.match(r"\s+[^\sa-zà-ÿ\d(]", after)):
                out += "."
            elif m.group(0)[-1] == "/" and after[:1].strip():
                out += " "
            return out
        t = rx.sub(f, t)
    # siglas con puntos (S.A., EE.UU. en otro idioma, U.S.): sin ellos, para que no parezcan el final de una frase
    return re.sub(r"(?<![%s.])((?:[A-ZÑ]\.[ \u00a0]?){1,5}[A-ZÑ])\.(?![%s])" % (W, W),
                  lambda m: re.sub(r"[. \u00a0]+", " ", m.group(1)) + ("." if re.match(r"\s*(?:$|\n)", _post(m)) else ""), t)


def ranges(t, lang):
    """«10-20» → «10 a 20» (no los teléfonos, las fechas ni los marcadores)."""
    to = SYM[lang]["to"]

    def f(m):
        a, b = value(m.group(1)), value(m.group(3))
        # «555-1234» es un teléfono: grupos largos y de distinto largo, sin unidad detrás
        phone = a >= 100 and len(m.group(1)) != len(m.group(3)) and not re.match(r"\s?[%€$£A-Za-z°]", _post(m))
        if a >= b or phone:
            return m.group(0)
        return ("%s%s%s%s" if lang in CJK else "%s%s %s %s") % (m.group(1), m.group(2), to, m.group(3))
    sign = "|".join(re.escape(s) for s in sorted(_SIGN, key=len, reverse=True))
    t = re.sub(r"%s(%s)\s?(%s)\s?[–-]\s?\1?\s?(%s)(?![%s/-])" % (B, sign, NUM, NUM, W),                  # «$5-$10» → «$5 a $10»
               lambda m: "%s%s %s %s%s" % (m.group(1), m.group(2), to, m.group(1), m.group(3)), t)
    return re.sub(r"(?<![%s.,/$€£:-])(%s)(\s?[%%°€]?[CF]?)\s?[–-]\s?(%s)(?![/:-]?\d)(?![/:-][%s])" % (W, NUM, NUM, W), f, t)


def negatives(t, lang):
    s = SYM[lang]["minus"] + ("" if lang in CJK else " ")
    return re.sub(r"(?<![%s)\]%%°€$.,/:+*-])[-−](?=[$€£]?\d)" % W, s, t)


def money(t, lang):
    scale = _SCALE[lang]
    sc = "|".join(re.escape(s) for s in sorted(scale, key=len, reverse=True))
    codes = [c for c in _MONEY if lang in _MONEY[c]]
    names = "|".join(re.escape(s) for s in sorted(_SIGN, key=len, reverse=True)) + "|" + "|".join(codes)

    def say(cur, num, mult, tail, per):
        code = _SIGN.get(cur, cur)
        if cur in "¥￥" and lang == "zh":
            code = "CNY"
        forms = _MONEY[code].get(lang)
        if not forms:
            return None
        forms = _forms("peso,pesos" if cur == "$" and peso(num, mult, lang) else forms)
        mult = scale.get(mult or "", "") or mult or ""
        if mult:
            if value(num) == 1:
                mult = _SCALE1.get(mult, mult)
                num = _ONE[lang][0] if num == "1" and lang in _ONE and mult != "mil" else num
            num = "%s%s%s" % (num, "" if lang in CJK else " ", mult)
        if tail:                                                                  # la moneda ya va escrita detrás
            return num
        of = _SCALE_OF.get(lang, "") if re.search(r"(?:ill|ilh|mili)", mult) else ""
        if of == "de " and lang == "fr" and forms[1][0] in "aeiou":
            of = "d'"
        per = re.findall(r"[^\s/]+", per or "")                                    # «20 €/usuario/mes»
        if per and lang in CJK:
            return _with_per(num, forms, per[-1], lang)
        s = num + forms[0] if lang in CJK else "%s %s%s" % (num, of, forms[1]) if mult else _count(num, forms, lang)
        return " ".join([s] + [_per(x, lang) for x in per])
    per = r"((?:\s?/\s?(?:[A-Za-zÀ-ɏ²³]+|[日月年天人]))*)"

    def before(m):
        tail = _COIN_WORD.match(_post(m)) or re.match(r"\s?(?:%s)%s" % ("|".join(codes), E), _post(m))
        if tail and not m.group(4):
            return say(m.group(1), m.group(2), m.group(3), True, None) or m.group(0)
        return say(m.group(1), m.group(2), m.group(3), False, m.group(4)) or m.group(0)
    t = re.sub(r"(?<![%s$])(%s)\s?(%s)(?:\s?(%s)(?![%s]))?%s" % (W, names, NUM, sc, W, per), before, t)
    after = lambda m: say(m.group(3), m.group(1), m.group(2), False, m.group(4)) or m.group(0)
    return re.sub(r"(?<![%s.,])(%s)(?:\s?(%s))?\s?(%s)(?![%s$])%s" % (W, NUM, sc, names, W, per), after, t)


def measures(t, lang):
    """Porcentajes, temperaturas, unidades («1 h» → «una hora», «60 km/h», «30 tokens/s») y múltiplos («5M», «10k»)."""
    s, units = SYM[lang], UNITS[lang]
    num = r"(?<![%s.,])(%s)" % (W, NUM)
    t = re.sub(num + r"\s?%(?!%)" + E, lambda m: s["pct"].format(m.group(1)), t)
    t = re.sub(num + r"\s?‰", lambda m: s["mil"].format(m.group(1)), t)
    deg = _forms(s["deg"])
    t = re.sub(num + r"\s?[°º]\s?([CF])%s" % E,
               lambda m: _count(m.group(1), deg, lang) + (s["fahr"] if m.group(2) == "F" else s["cels"]), t)
    if lang in ("es", "pt", "it"):                                                 # «1° de mayo»: es un ordinal, no grados
        t = re.sub(r"(?<!\d)(\d{1,2})°(?=\s(?:de\s)?(?:%s))" % MONTHS[lang][0].replace(" ", "|"), r"\1º", t)
    t = re.sub(num + r"\s?°(?![%s])" % W, lambda m: _count(m.group(1), deg, lang), t)
    t = re.sub(r"(?<=[A-Za-z])/(?=100\s?km)", " " + s["per"] + " ", t)                # «5 L/100 km»
    keys = "|".join(re.escape(u) for u in sorted(set(units) | set(_ALIAS), key=len, reverse=True) if _unit(u, lang) or u == "kph")

    def f(m):
        n, u, per = m.group(1), m.group(3), m.group(4)
        u, per = ("km", "h") if u == "kph" else (u, per)
        # «los años 80s», «the 1990s»: una década, no segundos
        if u == "s" and not m.group(2) and n.endswith("0") and "." not in n and "," not in n and \
                (len(n) == 4 or re.search(r"(?i)\b(?:los|años|the|early|late|mid|anni|anos|années)[\s-]+$", _pre(m)) or
                 re.match(r"\s(?:music|style|era|fashion|movie|pop|rock|hits|vibe)", _post(m))):
            return m.group(0)
        forms = _unit(u, lang)
        return _with_per(n, forms, per, lang) if per else _count(n, forms, lang)
    t = re.sub(num + r"(\s?)(%s)(?:/(%s|%s))?(?![%s/])(\.(?=\s[a-zà-ÿ(]|[,;)]))?"
               % (keys, keys, "|".join(sorted(_PER_WORDS, key=len, reverse=True)), W), f, t)
    if lang not in CJK:                                                            # «30 tokens/s», y «en km/h» sin número
        t = re.sub(r"(?<=\d )([A-Za-zÀ-ɏ]{3,})/(%s|%s)(?![%s/])" % (keys, "|".join(_PER_WORDS), W),
                   lambda m: "%s %s" % (m.group(1), _per(m.group(2), lang)), t)
        t = re.sub(r"%s(?:(%s)|(%s)/(s|min|h))%s" % (B, r"Mbit/s|Gbit/s", r"km|m|kB|KB|MB|GB|TB|L|l|kg", E),
                   lambda m: _unit(m.group(1), lang)[1] if m.group(1) else "%s %s" % (_unit(m.group(2), lang)[1], _per(m.group(3), lang)), t)
        sc = _SCALE[lang]

        def mult(m):
            w = sc.get(m.group(2)) or m.group(2)
            n = m.group(1)
            if value(n) == 1:
                w = _SCALE1.get(w, w)
                n = _ONE[lang][0] if n == "1" and lang in _ONE and w != sc.get("k") else n
            return "%s %s" % (n, w)
        t = re.sub(num + r"(k|M)%s" % E, mult, t)                                   # pegados: «10k», «5M» («4K» y «8B» son otra cosa)
    return t


def fractions(t, lang):
    for ch, fr in _VULGAR.items():
        t = re.sub(r"(?<=\d)\s?%s" % ch, " " + fr, t).replace(ch, fr)
    s = SYM[lang]

    def f(m):
        whole, a, b = m.group(1), int(m.group(2)), int(m.group(3))
        if lang in CJK and re.search(r"第\s?$", _pre(m)):                    # «第 3/7 部分»: la parte 3 de 7
            return "%d（%s%d）" % (a, "全" if lang == "ja" else "共", b)
        if lang in CJK:
            fr = "%d分%s%d" % (b, "の" if lang == "ja" else "之", a)
            return (whole or "") + fr if b else m.group(0)
        if (a, b) in ((24, 7), (9, 11)) or a == b:                                 # «24/7», «50/50»: se dicen así
            return "%s%d %d" % (whole or "", a, b)
        words = _FRAC[lang].get((a, b))
        if words and not _STEP.search(_pre(m)):
            nxt = re.match(r"\s([A-Za-zÀ-ɏ]{3,})", _post(m))
            if whole:
                half = _AND_HALF[lang]
                if lang in _HALF and nxt and nxt.group(1).rstrip("s")[-1:] == "a":
                    half = half[:-1] + "a"                                         # «1 1/2 taza» → «1 y media taza»
                return whole.rstrip() + " " + (half if (a, b) == (1, 2) else "%s %s" % (s["and_"], words))
            if (a, b) == (1, 2) and lang in _HALF and nxt:
                return _HALF[lang][nxt.group(1).rstrip("s")[-1:] == "a"]
            return words
        return "%s%d %s %d" % (whole or "", a, s["of"] if a <= b else s["over"], b)
    return re.sub(r"(?<![%s./,-])(\d+\s)?(\d{1,4})/(\d{1,4})(?![%s/-])(?![.,]\d)" % (W, W), f, t)


def _side(m, step):
    """La palabra (o el número) que hay a un lado de un signo, para saber si es una cuenta o texto normal."""
    m = re.search(r"([%s.,$€-]+)\s*$" % W, _pre(m)) if step < 0 else re.match(r"\s*([%s.,$€-]+)" % W, _post(m))
    return m.group(1) if m else ""


def maths(t, lang):
    s = SYM[lang]
    sp = "" if lang in CJK else " "

    def cmp_(m):
        a, b = _side(m, -1), _side(m, 1)
        k = {"<": "lt", ">": "gt", "<=": "le", "≤": "le", ">=": "ge", "≥": "ge", "!=": "ne", "≠": "ne", "=": "eq", "==": "eq", "===": "eq"}[m.group(1)]
        numeric = lambda x: bool(re.search(r"\d", x)) or len(x.strip(".,")) == 1
        if k in ("lt", "gt") and not (numeric(a) or numeric(b)):
            return ", " if a and b else " "                                        # «Ajustes > Voz»: un camino por los menús
        if not b:
            return " "
        return "%s%s%s" % (sp if a else "", s[k], sp)
    t = re.sub(r"\s*(<=|>=|!=|={1,3}|[<>≤≥≠])\s*", cmp_, t)
    t = re.sub(r"\s?±\s?(?=\d)", "%s%s%s" % (sp, s["pm"], sp), t)
    t = re.sub(r"(?<=\d)\s?\*\s?(?=\d)", "%s%s%s" % (sp, s["times"] if lang in ("en", "fr", "pt") else s["by"], sp), t)
    t = re.sub(r"(?<=\d)\s?[×✕x]\s?(?=\d)", "%s%s%s" % (sp, s["by"], sp), t)
    t = re.sub(r"(?<=\d)\s?[x×]%s(?=\s|[.,;:)]|$)" % E, "%s%s" % (sp, s["times"]), t)                      # «2x más rápido»
    t = re.sub(r"√\s?(?=[%s(])" % W, s["root"] + sp, t)
    t = re.sub(r"\s?²", sp + s["sq"], t)
    t = re.sub(r"\s?³", sp + s["cu"], t)
    t = re.sub(r"(?<=[%s)])\s\+\s(?=[%s(])" % (W, W), " %s " % s["plus"], t)
    t = re.sub(r"(?<![%s+])\+(?=[\d$€])" % W, s["plus"] + sp, t)
    return re.sub(r"(?<=\d)\s[-−]\s(?=\d)", "%s%s%s" % (sp, s["minus"], sp), t)


def signs(t, lang):
    s = SYM[lang]
    sp = "" if lang in CJK else " "
    t = re.sub(r"%s([A-Za-z])\+\+" % B, r"\1%s%s%s%s" % (sp, s["plus"], sp, s["plus"]), t)                 # C++
    t = re.sub(r"\s?&{1,2}\s?(?=[%s(])" % W, " %s " % s["and_"], t)
    t = re.sub(r"[~≈∼]\s?(?=[$€£]?\d)", s["about"] + sp, t)
    t = re.sub(r"(?<![%s&])#\s?(?=\d)" % W, s["num"] + sp, t)
    t = re.sub(r"(?<![%s&])#(?=[A-Za-zÀ-ɏ])" % W, "", t)                              # una etiqueta (#viaje): su palabra
    t = re.sub(r"(?<=[%s.-])@(?=[A-Za-z0-9-]+\.)" % W, " %s " % s["at"], t)             # ana@correo.com
    t = re.sub(r"(?<![%s])@(?=[%s])" % (W, W), "%s " % s["at"], t)
    t = re.sub(r"§§?\s?(?=\d)", s["sec"] + sp, t)
    t = re.sub(r"[©®™]", "", t)
    t = re.sub(r"\$(?=[A-Za-z_])", "", t)
    t = re.sub(r"%s(?<!/)v(?=\d+(?:\.\d+)*%s)" % (B, E), s["ver"] + sp, t)                 # v2.3
    if lang == "fr":                                                              # «moins de une seconde» → «d'une»
        t = re.sub(r"\b([Dd]|[Qq]u)e (?=une?\b)", r"\1'", t)
    if lang == "es":
        t = re.sub(r"%sC/\s?(?=[A-ZÁÉÍÓÚÑ])" % B, "calle ", t)

    def dotted(m):                                                                 # 2.3.1, 192.168.1.1 (no 1.234.567)
        n = m.group(1)
        return n if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", n) else n.replace(".", "%s%s%s" % (sp, s["dot"], sp))
    return re.sub(r"(?<![%s.,])(\d+(?:\.\d+){2,})(?![%s])(?!\.\d)" % (W, W), dotted, t)


def _roman(x):
    v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    n = 0
    for a, b in zip(x, x[1:] + " "):
        n += -v[a] if v.get(b, 0) > v[a] else v[a]
    return n


def ordinals(t, lang):
    if lang in ("es", "pt"):
        full = {"es": "siglo ", "pt": "século "}[lang]
        t = re.sub(r"(?i:(%ss(?:iglos?|éculos?|\.)\s))([IVXLC]{1,6})%s" % (B, E),
                   lambda m: (m.group(1) if len(m.group(1)) > 3 else m.group(1)[0] + full[1:]) + str(_roman(m.group(2))), t)
        if lang == "es":
            t = re.sub(r"%s([13])er%s" % (B, E), lambda m: "primer" if m.group(1) == "1" else "tercer", t)
    elif lang == "fr":
        t = re.sub(r"%s([IVXLC]{1,6})e(?=\ssi[èe]cle)" % B, lambda m: "%de" % _roman(m.group(1)), t)
    if lang in _ORD:
        names = _ORD[lang][0].split()

        def f(m):
            n = int(m.group(1))
            if not 1 <= n <= 10:
                return "%d%s" % (n, m.group(2))                                    # sin el punto: no cierra la frase
            w = names[n - 1]
            if m.group(2) == "ª":
                return w[:-1] + "a"
            noun = re.match(r"\s(?!de%s|y%s|en%s)[a-zà-ÿ]+" % (E, E, E), _post(m))
            return w[:-1] if lang == "es" and n in (1, 3) and noun else w            # «primer piso»
        t = re.sub(r"(?<![%s.,])(\d{1,3})\.?([ºª])(?![%s])" % (W, W), f, t)
    return t


def slashes(t, lang):
    """Las barras que quedan separan palabras: «y/o» → «y o»; «inglés/francés» → «inglés, francés» (con su pausa)."""
    def f(m):
        a, b = m.group(1), m.group(2)
        return a + (" " if len(a) <= 3 and len(b) <= 3 or a.isdigit() or b.isdigit() else ", ")
    return re.sub(r"(?<![%s])([%s]+)/(?=([%s]+))" % (W, W, W), f, t)


def say(t, lang):
    """El texto con las cifras, los símbolos y las abreviaturas como se dicen en ese idioma."""
    if lang not in SYM:
        return t
    s = SYM[lang]
    for ch, k in (("\x06", "yes"), ("\x07", "no"), ("\x0e", "done"), ("\x0f", "todo")):       # marcas de voice.speakable()
        t = t.replace(ch, s[k])
    for f in (dates, times, abbreviations, ranges, negatives, money, measures, fractions, signs, maths, ordinals, slashes):
        t = f(t, lang)
    return t
