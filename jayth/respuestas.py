# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Las otras respuestas a tu último mensaje. «Regenerar» borraba la anterior, aunque fuese mejor que la nueva; ahora se
guarda con la conversación y se puede pasar de una a otra («‹ 1/2 ›»). Cada una conserva lo que se ve en el chat, lo que
el modelo recuerda de ella y su plan, así que al volver a una la conversación sigue desde esa.

Solo del último mensaje: al escribir otro, la que esté a la vista es la buena (si vuelves a ese punto, siguen ahí)."""
from .i18n import tr

MAX = 6                                   # respuestas que se guardan por mensaje


def _slim(events):
    """Los eventos de una respuesta, sin el goteo: los trozos seguidos del mismo texto, en uno (ocupan muchísimo menos)."""
    out = []
    for e in events:
        last = out[-1] if out else None
        if e.get("t") == "delta" and last is not None and last.get("t") == "delta" and last.get("kind") == e.get("kind"):
            last["text"] = (last.get("text") or "") + (e.get("text") or "")
        elif e.get("t") not in ("reading", "quiet", "tool_prep"):       # (avisos en directo: ya no dicen nada)
            out.append(dict(e))
    return out


def _tail(s):
    """Dónde empieza el último turno: (evento, posición en lo que recuerda el modelo) o (None, None)."""
    ev = s.last_user()
    idx = s._user_msg_index(ev["i"]) if ev else None
    return (ev["i"], idx) if idx is not None else (None, None)


def _question(ev):
    return {"text": ev.get("text") or "", "images": list(ev.get("images") or [])}


def _state(s):
    ev, st = s.last_user(), s.data.get("answers")
    return st if ev and st and st.get("q") == _question(ev) and len(st.get("items") or []) > 1 else None


def _snap(s, at, idx):
    return {"events": _slim(s.events[at:]), "messages": list(s.data["messages"][idx:]), "plan": list(s.data.get("plan") or [])}


def count(s):
    """(cuál se ve, cuántas hay) para el último mensaje, o None si solo hay una."""
    st = _state(s)
    return (st["cur"] + 1, len(st["items"])) if st else None


def keep(s):
    """Antes de regenerar: guarda la respuesta que se va a sustituir."""
    at, idx = _tail(s)
    if at is None:
        return False
    st = _state(s) or {"q": _question(s.events[at]), "items": [None], "cur": 0}
    st["items"][st["cur"]] = _snap(s, at, idx)
    st["items"] = [x for x in st["items"] if x][-(MAX - 1):] + [None]      # None: el sitio de la que está a la vista
    st["cur"] = len(st["items"]) - 1
    s.data["answers"] = st
    return True


def switch(s, n):
    """Pone a la vista la respuesta n (desde 0). Devuelve desde qué evento hay que volver a pintar. ValueError si no se puede."""
    if s.run is not None:
        raise ValueError(tr("El agente sigue trabajando en esta conversación."))
    st = _state(s)
    if st is None or not (0 <= n < len(st["items"])) or n == st["cur"]:
        return None
    at, idx = _tail(s)
    if at is None:
        raise ValueError(tr("Ese mensaje ya forma parte del resumen de la conversación: no puedo volver a ese punto."))
    it = st["items"][n]
    st["items"][st["cur"]] = _snap(s, at, idx)
    st["items"][n], st["cur"] = None, n
    s.data["messages"][idx:] = it["messages"]
    s.data["plan"] = it["plan"]
    s._forget_turn_state()
    with s.cond:
        del s.events[at:]
        s.events.extend(dict(e, i=at + k) for k, e in enumerate(it["events"]))
        s._rewrite_events()
    s.save()
    return at
