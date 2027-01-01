# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Hasta dónde puede llegar el modelo que se está usando. Los modelos avanzan muy deprisa: los topes del agente (pasos,
tamaño de lo que devuelve una herramienta, imágenes, longitud de cada respuesta…) no son números fijos, se deducen aquí,
en un solo sitio, de lo que se sabe del modelo: contexto real, salida máxima, si es de este equipo o por API, su tamaño y
la velocidad medida. Un valor que el usuario puso a mano manda siempre (0 = automático)."""
import os
from . import apis as API

STEPS = 500                 # solo un seguro: el agente se detiene antes si deja de avanzar (agent.Progress)
STEPS_SUB = 200             # lo mismo para un ayudante
CHARS_PER_TOKEN = 3.2       # estimación del agente mientras el servidor no dice los reales
SMALL_B = 5.0               # miles de millones de parámetros activos: por debajo, un modelo pequeño (menos herramientas)
FAST_TPS = 40.0             # tokens por segundo: a partir de aquí releer todas las herramientas no se nota


def manual(cfg, key):
    """El valor puesto a mano en Ajustes, o 0 si está en automático."""
    try:
        return max(0, int(cfg.get(key) or 0))
    except (TypeError, ValueError):
        return 0


def _clamp(x, lo, hi):
    return int(max(lo, min(hi, x)))


def contexto(cfg):
    """Tokens de conversación con los que trabaja de verdad el modelo elegido. El agente ya lo trae calculado
    (`_ctx_real`); fuera de una tarea se calcula aquí."""
    if cfg.get("_ctx_real"):
        return int(cfg["_ctx_real"])
    if cfg.get("llm_mode") == "external":
        return API.context(cfg)
    if manual(cfg, "n_ctx"):
        return manual(cfg, "n_ctx")
    from . import core
    return core.effective_ctx(cfg)


def _modelo(cfg):
    """(miles de millones de parámetros activos, tokens por segundo medidos) del modelo local; 0 lo que no se sepa."""
    m = next((x for x in cfg.get("models") or [] if x.get("id") == cfg.get("active_model")), None) or {}
    c = m.get("caps") or {}
    # el tamaño que nota quien lo usa está entre los activos y el total: un MoE sabe más que un denso de sus activos
    total, active = float(c.get("params_b") or 0), float(c.get("active_b") or 0)
    return (total * active) ** 0.5 if total and active else total, float(m.get("tps") or 0)


def salida(cfg, ctx, alto=False):
    """Tokens que se piden en cada respuesta (el razonamiento también cuenta). alto: esfuerzo alto o máximo."""
    own = manual(cfg, "max_tokens")
    if cfg.get("llm_mode") == "external" and not API.is_local(cfg.get("external_url") or ""):
        cap = API.limits(cfg.get("external_url") or "", "", cfg.get("external_model") or "")["out"]
        if own:
            want = own * (2 if alto else 1)
        elif cap:                                 # se sabe cuánto admite: que no se quede corto en una tarea larga
            want = max(64000, ctx // 3) if alto else max(API.OUT_REMOTE, ctx // 4)
        else:
            want = API.OUT_REMOTE
        return min(want, cap) if cap else want
    cap = API.limits(cfg.get("external_url") or "", "", cfg.get("external_model") or "")["out"] if cfg.get("llm_mode") == "external" else 0
    out = own or _clamp(ctx // 4, 1024, 32768)
    out *= 2 if alto else 1
    return min(out, cap) if cap else out


def perfil(cfg):
    """Topes para el modelo en uso: {'ctx', 'steps', 'tool_output' (caracteres), 'images', 'per_action', 'max_tokens', 'max_tokens_high',
    'project' (caracteres de las instrucciones que trae el proyecto), 'map' (entradas de su mapa), 'parallel' (lecturas a la vez), 'tools' («todas» o «a demanda»), 'helpers' (ayudantes a la vez), 'small'}."""
    external = cfg.get("llm_mode") == "external"
    url = cfg.get("external_url") or ""
    own_server = external and API.is_local(url)
    ctx = max(2048, contexto(cfg))
    size, tps = (0.0, 0.0) if external else _modelo(cfg)
    small = ctx <= 8192 or (not external and 0 < size < SMALL_B and ctx <= 32768)
    # todas las herramientas ocupan unos 15 000 tokens: con poco contexto, o si releerlas se nota, se dan por grupos. Con un
    # servicio en la nube se dan todas (cambiar la lista a mitad anula su caché y se cobraría entera). El modelo de otro equipo de
    # la casa es como uno de este: por grupos, y así lee lo mismo que su dueño y que los demás, que ya está leído
    if cfg.get("tools_mode", "auto") == "all":
        tools = "todas"
    elif external:
        tools = "todas" if ctx >= 60000 and not own_server else "a demanda"
    else:
        tools = "todas" if ctx >= 120000 and tps >= FAST_TPS else "a demanda"
    # dentro de una conversación no cambia aunque cambie la velocidad medida: es lo primero que lee el modelo, y si varía lo
    # relee todo (lo fija agent.Run)
    fix = cfg.get("_prof_fix") or {}
    tools, small = fix.get("tools") or tools, fix.get("small", small)
    helpers = 4 if (external and not own_server) else API.slots(url, cfg.get("external_model") or "") if own_server else 1
    if own_server and cfg.get("_mate"):              # el modelo de otro equipo, con su memoria en común: no quedarse con todos los sitios
        helpers = helpers // 5
    return {
        "ctx": ctx,
        "steps": manual(cfg, "max_steps") or (STEPS_SUB if cfg.get("_sub") else STEPS),
        # 16k de contexto → 8 000 caracteres (una sexta parte); 200k → 100 000. Cada paso lo ajusta además a lo que queda libre
        "tool_output": manual(cfg, "max_tool_output") or _clamp(ctx // 2, 3000, 200000),
        "images": manual(cfg, "keep_images") or _clamp(ctx // 32000, 1, 10),
        "per_action": _clamp(ctx // 16000, 2, 8),              # imágenes de una misma acción que llegan al modelo (páginas de un PDF…)
        "project": _clamp(ctx // 8, 6000, 40000),
        "map": _clamp(ctx // 250, 160, 600),
        "max_tokens": salida(cfg, ctx),
        "max_tokens_high": salida(cfg, ctx, True),
        "parallel": _clamp((os.cpu_count() or 4), 2, 8),
        "tools": tools,
        "helpers": max(1, int(helpers)),
        "small": bool(small),
    }
