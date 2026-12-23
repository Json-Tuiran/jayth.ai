# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Tareas programadas: encargos que Jayth ejecuta solo a su hora («cada mañana resúmeme las noticias», «el viernes
revisa esta carpeta») y avisa al terminar. Funcionan mientras Jayth esté abierto (también en la bandeja del sistema);
si a la hora prevista estaba cerrado, la tarea se ejecuta al abrirlo.
"""
import time, uuid, datetime, functools, threading
from . import core
from .i18n import tr

KINDS = [("once", tr("Una vez")), ("daily", tr("Cada día")), ("weekdays", tr("De lunes a viernes")), ("weekly", tr("Cada semana")), ("interval", tr("Cada cierto tiempo"))]
DAYS = [tr("lunes"), tr("martes"), tr("miércoles"), tr("jueves"), tr("viernes"), tr("sábado"), tr("domingo")]
CATCH_UP = 24 * 3600          # una tarea que tocaba con Jayth cerrado se recupera si no han pasado más de 24 h
RETRY_MIN = (2, 10, 30, 120)  # minutos hasta cada reintento de una tarea que no pudo empezar o falló
_LOCK = threading.RLock()


def _whole(f):
    """Leer la lista, cambiarla y guardarla, de una vez: el agente puede programar una tarea justo cuando la ventana
    apunta que otra se ejecutó, y el último en guardar borraba lo del otro."""
    @functools.wraps(f)
    def g(*a, **k):
        with _LOCK:
            return f(*a, **k)
    return g


def all_tasks(cfg=None):
    return [dict(t) for t in (cfg or core.SET.snapshot()).get("tasks") or []]


def save_tasks(tasks):
    core.SET.update({"tasks": tasks})


def _hm(t):
    try:
        h, m = str(t.get("time") or "09:00").split(":")[:2]
        return max(0, min(23, int(h))), max(0, min(59, int(m)))
    except ValueError:
        return 9, 0


def _every(t):
    try:
        return max(5, int(float(t.get("every_min") or 60)))
    except (TypeError, ValueError):
        return 60


def _days(t):
    """Los días de la semana de la tarea; lo que no sea un día se ignora (un dato raro no puede parar las demás)."""
    out = [int(x) for x in t.get("days") or [] if str(x).strip().isdigit() and int(x) < 7]
    return sorted(set(out))


def next_run(t, after=None):
    """Próxima ejecución (marca de tiempo) estrictamente posterior a `after`, o None si ya no toca más."""
    now = datetime.datetime.fromtimestamp(after if after is not None else time.time())
    h, m = _hm(t)
    kind = t.get("kind", "daily")
    if kind == "interval":
        every = _every(t) * 60
        base = t.get("last_run") or t.get("created") or now.timestamp()
        return base + every * max(1, int((now.timestamp() - base) // every) + 1)
    if kind == "once":
        try:
            d = datetime.date.fromisoformat(str(t.get("date")))
        except ValueError:
            d = now.date()
        at = datetime.datetime.combine(d, datetime.time(h, m))
        return at.timestamp() if at > now and not t.get("last_run") else None
    days = {"daily": set(range(7)), "weekdays": {0, 1, 2, 3, 4}}.get(kind) or set(_days(t) or [now.weekday()])
    for add in range(0, 8):
        d = now.date() + datetime.timedelta(days=add)
        at = datetime.datetime.combine(d, datetime.time(h, m))
        if d.weekday() in days and at > now:
            return at.timestamp()
    return None


def describe(t):
    h, m = _hm(t)
    hm = "%02d:%02d" % (h, m)
    kind = t.get("kind", "daily")
    if kind == "once":
        return tr("Una vez, el %s a las %s") % (t.get("date", ""), hm)
    if kind == "daily":
        return tr("Cada día a las %s") % hm
    if kind == "weekdays":
        return tr("De lunes a viernes a las %s") % hm
    if kind == "weekly":
        ds = [DAYS[x] for x in _days(t)] or ["?"]
        names = ds[0]
        for d in ds[1:-1]:
            names = tr("%s, %s") % (names, d)
        if len(ds) > 1:
            names = tr("%s y %s") % (names, ds[-1])
        return tr("Cada %s a las %s") % (names, hm)
    n = _every(t)
    if n == 60:
        return tr("Cada hora")
    return tr("Cada %s") % (tr("%d minutos") % n if n < 60 or n % 60 else tr("%d horas") % (n // 60))


def when_text(ts):
    if not ts:
        return "—"
    d = datetime.datetime.fromtimestamp(ts)
    today = datetime.date.today()
    day = tr("hoy") if d.date() == today else tr("mañana") if d.date() == today + datetime.timedelta(days=1) else \
        tr("ayer") if d.date() == today - datetime.timedelta(days=1) else \
        tr("%(dia)s %(d)d/%(m)d") % {"dia": DAYS[d.weekday()], "d": d.day, "m": d.month}
    return tr("%s a las %02d:%02d") % (day, d.hour, d.minute)


def new_task(name, prompt, kind="daily", time_="09:00", date="", days=(), every_min=60, mode="auto"):
    t = {"id": uuid.uuid4().hex[:8], "name": name.strip()[:80] or tr("Tarea"), "prompt": prompt.strip(), "kind": kind, "time": time_,
         "date": date, "days": [int(x) for x in days], "every_min": int(every_min or 60), "mode": mode, "enabled": True,
         "created": time.time(), "last_run": 0, "last_session": ""}
    t["next"] = next_run(t)
    return t


@_whole
def add(t):
    tasks = all_tasks()
    tasks.append(t)
    save_tasks(tasks)
    return t


@_whole
def update(tid, **changes):
    tasks = all_tasks()
    for t in tasks:
        if t["id"] == tid:
            t.update(changes)
            if "next" not in changes and any(k in changes for k in ("kind", "time", "date", "days", "every_min", "enabled")):
                t["next"] = next_run(t) if t.get("enabled", True) else None
    save_tasks(tasks)


@_whole
def remove(tid):
    save_tasks([t for t in all_tasks() if t["id"] != tid])


@_whole
def retry(tid, error="", now=None):
    """La tarea no pudo empezar o falló: en vez de perderla (una de «una vez» ya no volvería a tocar), se vuelve a probar
    al rato, cada vez más espaciado. Devuelve la hora del reintento, o None si ya se agotaron: entonces las que se repiten
    siguen con su próxima vez y la de «una vez» queda en pausa, con el motivo en `last_error`."""
    t = next((t for t in all_tasks() if t["id"] == tid), None)
    once = t is not None and t.get("kind") == "once"
    if t is None or not (once or t.get("enabled", True)):      # borrada o en pausa mientras se ejecutaba: se respeta
        return None
    now = now or time.time()
    n = int(t.get("tries") or 0)
    if n < len(RETRY_MIN):
        at = now + RETRY_MIN[n] * 60
        update(tid, tries=n + 1, last_error=str(error)[:500], enabled=True, next=at, retry_at=at)
        return at
    update(tid, tries=0, last_error=str(error)[:500], enabled=not once, next=None if once else next_run(t, now))
    return None


@_whole
def due(now=None):
    """Tareas que toca ejecutar ahora (activas, con hora cumplida; las muy atrasadas se saltan a su próxima vez)."""
    now = now or time.time()
    out, tasks, changed = [], all_tasks(), False
    for t in tasks:
        if not t.get("enabled", True):
            continue
        if not t.get("next"):
            n = next_run(t, now - 1)
            if n != t.get("next"):
                t["next"], changed = n, True
            continue
        if t["next"] <= now:
            if now - t["next"] <= CATCH_UP or t.get("kind") == "once":
                out.append(t)
            else:
                t["next"], changed = next_run(t, now), True
    if changed:
        save_tasks(tasks)
    return out


def start(t):
    """Lanza la tarea en una conversación propia. Devuelve (sesión, error)."""
    s = core.new_session()
    s.title = "⏱ " + t["name"]
    s.data["task"] = t["id"]
    s.data["title_auto"] = None
    note = ("\n\n(Tarea programada «%s», %s. Puede que yo no esté delante: trabaja por tu cuenta, no hagas preguntas "
            "salvo que sea imprescindible y termina con un resumen claro del resultado.)" % (t["name"], describe(t).lower()))
    err = s.send(t["prompt"] + note, mode=t.get("mode") or None)
    if err:
        s.delete()
        return None, err
    now = time.time()
    done = {"last_run": now, "last_session": s.id}
    if not t.get("retry_at") or t.get("next") != t["retry_at"]:       # no es un reintento: la cuenta empieza de cero
        done.update(tries=0, last_error="", retry_at=0)
    if t.get("kind") == "once":
        update(t["id"], enabled=False, next=None, **done)
    else:                                     # la siguiente vez se calcula a partir de ahora
        update(t["id"], next=next_run(dict(t, last_run=now), now), **done)
    return s, None
