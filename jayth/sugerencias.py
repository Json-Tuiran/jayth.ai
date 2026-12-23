# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Lo que se propone al empezar una conversación: encargos completos y reales, según lo que puedan hacer de verdad el modelo
elegido y lo que hay instalado en este equipo. Cada propuesta: (icono, lo que se lee, el encargo que se escribe)."""
import os
from . import core, osys
from .i18n import tr

# el encargo se escribe en el cuadro del mensaje (no se envía solo): se puede completar antes de mandarlo
INFORME = ("acc_nuevo", tr("Un informe con gráficos a partir de mis datos"),
           tr("Con el archivo que te adjunto (ventas, gastos, encuestas…), hazme un informe en Word: los datos que importan, los gráficos "
              "que ayuden a entenderlos, las conclusiones y qué harías tú en mi lugar."))
FACTURAS = ("act_carpeta_abierta", tr("Ordenar y analizar una carpeta de facturas"),
            tr("Revisa mi carpeta de facturas (pregúntame cuál es). Pasa a un Excel el proveedor, la fecha, el importe y los impuestos de "
               "cada una, propón nombres ordenados para los archivos y dime en qué se me va más dinero."))
HERRAMIENTA = ("cod_terminal", tr("Una herramienta para mi negocio"),
               tr("Créame una herramienta para mi negocio que funcione en este equipo: presupuestos, reservas, control de existencias… "
                  "Pregúntame qué necesito, hazla, pruébala y enséñamela funcionando."))
RIVALES = ("herr_espacio_mundo", tr("Comparar mi negocio con la competencia"),
           tr("Investiga en internet a mis competidores (pregúntame a qué me dedico y en qué zona): precios, servicios y opiniones. Hazme una "
              "tabla comparativa y una presentación con lo que puedo mejorar."))
CARTAS = ("acc_renombrar", tr("Cartas personalizadas para mis clientes"),
          tr("Con la lista de clientes que te adjunto, prepara una carta en Word para cada uno con su nombre y lo que le corresponda. "
             "Pregúntame qué quiero decirles."))
DESCARGAS = ("acc_descargar", tr("Poner orden en mi carpeta de Descargas"),
             tr("Mira mi carpeta de Descargas: dime qué ocupa más, qué está repetido y qué parece que ya no hace falta. Propón cómo ordenarla "
                "y espera a que te diga que sí."))
RESUMEN = ("acc_examinar", tr("Resumir un documento largo"),
           tr("Resume el documento que te adjunto en una página: lo importante, las fechas y cantidades, y lo que tengo que hacer."))
CORREO = ("mat_comentario", tr("Responder a un correo difícil"),
          tr("Ayúdame a responder a este correo con educación y firmeza. Te lo pego aquí:") + "\n\n")
MESES = ("uij_panel", tr("Una hoja de cálculo para mis gastos"),
         tr("Hazme un Excel para llevar mis gastos del mes, con categorías, totales y un aviso si me paso de lo que quiero gastar."))
IDEAS = ("ia_memoria", tr("Preparar una reunión o una entrevista"),
         tr("Ayúdame a preparar una reunión. Pregúntame con quién es y qué quiero conseguir, y dame un guion con lo que pueden preguntarme."))

CODE_NEW = [("herr_espacio_mundo", tr("Una web para un negocio, con reservas"),
             tr("Crea desde cero una web para un negocio con página de inicio, reservas y un panel para gestionarlas. Pregúntame qué negocio "
                "es, hazla, pruébala y ábrela para que la vea.")),
            ("cod_terminal", tr("Un programa con ventana para mi trabajo"),
             tr("Crea un programa con ventana que me ahorre trabajo repetitivo. Pregúntame qué hago a mano, propón cómo resolverlo, "
                "constrúyelo y déjalo listo para abrir con doble clic.")),
            ("med_reproducir", tr("Un juego que funcione de principio a fin"),
             tr("Crea un juego completo que se juegue en el navegador: menú, niveles, puntuación y sonido. Propón la idea, constrúyelo y pruébalo.")),
            ("act_layout_ui", tr("Un panel con los datos de un Excel o CSV"),
             tr("Crea un panel que lea un archivo de datos y enseñe los números importantes con gráficos y filtros. Pregúntame qué datos tengo."))]
CODE_HERE = [("acc_examinar", tr("Explicarme este proyecto"),
              tr("Lee este proyecto y explícame qué hace, cómo está organizado y por dónde empezarías a trabajar en él.")),
             ("acc_buscar", tr("Encontrar y arreglar errores"),
              tr("Revisa el código de este proyecto en busca de errores reales. Compruébalos, arréglalos y demuéstrame que quedan arreglados.")),
             ("ui_check", tr("Añadir pruebas automáticas"),
              tr("Añade pruebas automáticas a lo más importante de este proyecto, ejecútalas y arregla lo que falle.")),
             ("hub_lanzar", tr("Ponerlo en marcha y mejorarlo"),
              tr("Pon en marcha este proyecto, úsalo como lo haría una persona y mejora lo que más se note. Enséñame el antes y el después."))]


def _media(cfg):
    """(imágenes, música) que se pueden crear ya, sin descargar nada antes."""
    from . import imagegen as IG, musica as MU
    img = bool(cfg.get("image_gen", True)) and (IG.status(cfg)["ready"] or IG.native_image_output(cfg))
    return bool(img), bool(MU.installed(cfg))


def _video():
    from . import video as VD
    if VD._CAN is not None:                      # ya se comprobó montando uno de prueba
        return VD._CAN[0]
    return osys.WIN or osys.MAC                  # en Linux depende de los códecs instalados: no se promete


def anuncio(cfg):
    """El anuncio, con lo que de verdad se puede hacer aquí (sin música o sin imágenes propias si no están instaladas)."""
    img, music = _media(cfg)
    if not _video():
        return None
    if img and music:
        return ("med_reproducir", tr("Un anuncio en vídeo, con voz y música"),
                tr("Crea un anuncio de 30 segundos para mi negocio: escribe el guion, haz las imágenes, ponle voz y música y móntalo en un "
                   "vídeo. Pregúntame primero qué vendo y a quién."))
    if img:
        return ("med_reproducir", tr("Un anuncio en vídeo, con voz"),
                tr("Crea un anuncio de 30 segundos para mi negocio: escribe el guion, haz las imágenes, ponle voz y móntalo en un vídeo. "
                   "Pregúntame primero qué vendo y a quién."))
    return ("med_reproducir", tr("Un vídeo con mis fotos y voz"),
            tr("Con las fotos que te adjunto, monta un vídeo para presentar mi negocio: escribe el guion, ponle voz y ajusta cada foto a lo que "
               "se cuenta. Pregúntame primero qué quiero transmitir."))


def pequeno(cfg):
    """¿Es un modelo pequeño, para el que un encargo de muchos pasos sería demasiado?"""
    external = cfg.get("llm_mode") == "external"
    if external or core._HW:                     # (si no, habría que detectar el equipo antes de enseñar la ventana)
        try:
            from . import capacidad
            return bool(capacidad.perfil(cfg)["small"])
        except Exception:
            pass
    m = core.active_model(cfg) or {}             # por el tamaño del archivo
    return not external and 0 < int(m.get("size") or 0) < 4 * 1024 ** 3


def chat(cfg):
    m = core.active_model(cfg) if cfg.get("llm_mode") != "external" else None
    caps = core.model_caps(m, compute=False) if m else None
    if caps and not caps.get("tools"):           # solo sabe conversar: nada de archivos ni programas
        return [CORREO, IDEAS]
    if pequeno(cfg):
        return [RESUMEN, DESCARGAS, MESES, CORREO]
    out = [INFORME, anuncio(cfg), FACTURAS, HERRAMIENTA]
    if None in out:
        out[1] = RIVALES if cfg.get("web_access", True) else CARTAS
    return out


def code(path):
    """Según si la carpeta del proyecto ya tiene algo dentro."""
    try:
        with os.scandir(path) as it:
            empty = not any(not e.name.startswith(".") for e in it)
    except OSError:
        empty = False
    return CODE_NEW if empty else CODE_HERE
