"""El sitio de cada uno en el motor cuando varias personas comparten el modelo.

El motor tiene unas cuantas plazas, y en cada una guarda lo que ya leyó de una conversación. Él solo da a quien llega la que más se le parece o la que
lleva más tiempo quieta. Con todos usando las mismas instrucciones, «la que más se le parece» es la de cualquiera que esté pensando, y «la que lleva más
tiempo quieta», la de quien espera a que Jayth lea sus documentos: en una oficina de tres, los tres volvían a leer su conversación entera, más de veinte
minutos cada uno sin gráfica. Aquí cada Jayth mira las plazas y pide la suya:

- cada conversación vuelve siempre a la misma;
- lo que se pregunta aparte (un documento de una revisión, un resumen, un título, un ayudante) va a las que no son la conversación de nadie, y si están
  ocupadas espera, en vez de echar a alguien;
- quien llega nuevo se sienta en una sin estrenar, donde las instrucciones ya están leídas.

No hay nadie que reparta: el motor lo comparten equipos distintos. Cada petición lleva puesta de quién es, en dos números que el motor repite al preguntarle
por sus plazas y que no usa para nada más: son los del modo «mirostat» de elegir palabras, que va apagado. (Iban en los de recortar el contexto a mitad de una
respuesta, y con un motor propio abierto con --context-shift lo habrían cerrado.) Si alguien lo abre con ese modo puesto, no se le reparten las plazas."""
import hashlib, http.client, json, re, threading
from . import apis as API

TALK, ASIDE, BASE = 1, 2, 3          # una conversación; algo aparte; las instrucciones comunes, leídas para el primero que venga


def mark(who):
    """El número con el que se reconoce una conversación (el mismo al volver a abrir Jayth)."""
    return int.from_bytes(hashlib.blake2b(str(who).encode("utf-8", "replace"), digest_size=3).digest(), "big") or 1      # (el motor lo guarda como decimal corto: hasta 24 bits, exacto)


def tag(who, kind):
    return {"mirostat_eta": kind, "mirostat_tau": mark(who)}


_OWN_WAY = {}                       # {motor: ¿va con «mirostat»?}


def _mirostat(base, key):
    """¿Usa el motor esos dos números, porque su dueño lo abrió con «mirostat»? Se le pregunta una vez."""
    if base not in _OWN_WAY:
        try:
            conn, prefix, via = API.connection(re.sub(r"/v1/?$", "", (base or "").rstrip("/")) + "/props", 5)
            try:
                conn.request("GET", prefix + "/props", headers=dict({"Authorization": "Bearer " + (key or "local"), "Accept": "application/json"}, **via))
                r = conn.getresponse()
                got = json.loads(r.read(8_000_000)) if r.status == 200 else {}
            finally:
                conn.close()
            got = got.get("default_generation_settings") or {}
            _OWN_WAY[base] = bool((got.get("params") or got).get("mirostat"))
        except (OSError, http.client.HTTPException):
            return False                                        # ahora no contesta: se le vuelve a preguntar a la próxima
        except (ValueError, TypeError, AttributeError):
            _OWN_WAY[base] = False
    return _OWN_WAY[base]


def look(base, key="", holder=None, timeout=20):
    """Las plazas del motor: [{"id", "busy", "used": número de su última petición o None, "who", "kind", "wrote": tokens que lleva escritos}]; [] si no es de los que las tienen o no lo dice,
    y None si no ha contestado a tiempo (mirando una foto sin gráfica, el motor puede tardar más que eso en hacer caso)."""
    try:
        conn, prefix, via = API.connection(re.sub(r"/v1/?$", "", (base or "").rstrip("/")) + "/slots", timeout)
        if holder is not None:
            holder["conn"], holder["sock"] = conn, None         # «Parar» también corta esto
        try:
            conn.request("GET", prefix + "/slots", headers=dict({"Authorization": "Bearer " + (key or "local"), "Accept": "application/json"}, **via))
            r = conn.getresponse()
            got = json.loads(r.read(8_000_000)) if r.status == 200 else []
        finally:
            conn.close()
        out = []
        for s in got if isinstance(got, list) else []:
            p, used = s.get("params") or {}, s.get("id_task")
            used = None if used in (None, -1) else int(used)
            kind = int(p.get("mirostat_eta") or 0) if used is not None and not p.get("mirostat") else 0
            said = s.get("next_token") or {}
            said = (said[0] if said else {}) if isinstance(said, list) else said
            out.append({"wrote": int(said.get("n_decoded") or 0), "id": int(s["id"]), "busy": bool(s.get("is_processing")), "used": None if kind == BASE else used, "who": int(p.get("mirostat_tau") or 0) if kind else 0, "kind": kind})
        return out
    except (OSError, http.client.HTTPException):
        return None
    except (ValueError, TypeError, KeyError, AttributeError):
        return []


def written(base, key, who, kind):
    """Tokens que el motor lleva escritos en la respuesta en curso de `who` (0: aún lee; None: no se sabe o no es su turno)."""
    me = mark(who)
    return max((s["wrote"] for s in look(base, key) or () if s["busy"] and s["who"] == me and s["kind"] == kind), default=None)


def choose(seats, who, kind):
    """(la plaza que pedir, ¿está libre?). (None, False): que decida el motor, que es quien sabe si guardó la conversación en su memoria."""
    me = mark(who)
    free = [s for s in seats if not s["busy"]]
    mine = [s for s in seats if s["who"] == me and s["kind"] == kind and s["used"] is not None]
    if kind == TALK and any(s["busy"] for s in mine):           # «Responde ya»: el motor aún no ha soltado la de antes. Se espera: en otra habría que releerlo todo
        return max((s for s in mine if s["busy"]), key=lambda s: s["used"])["id"], False
    mine = [s for s in mine if not s["busy"]]
    if mine:
        return max(mine, key=lambda s: s["used"])["id"], True
    new = sorted(s["id"] for s in free if s["used"] is None)
    spare = sorted((s for s in free if s["used"] is not None and s["kind"] == ASIDE), key=lambda s: s["used"])
    if kind == TALK:
        ready = [i for i in new if i < (len(seats) + 1) // 2] or new[:1]         # (las instrucciones se reparten desde la primera)
        if ready:
            return ready[me % len(ready)], True          # (si llegan varios a la vez, que no vayan todos a la misma)
        return (spare[0]["id"], True) if spare else (None, False)
    if new:
        return new[-1], True
    if spare:
        return spare[0]["id"], True
    wait = sorted(s["id"] for s in seats if s["busy"] and s["kind"] == ASIDE)
    return (wait[me % len(wait)], False) if wait else (None, False)


def seated(base, key, payload, holder, who, kind, send, drop):
    """Hace la petición en su plaza. send(payload): la envía y devuelve la respuesta; drop(holder): la corta. Si otro equipo se sentó en la misma en ese mismo
    momento, el motor la dejaría esperando a que acabara él, y luego perdería lo suyo: se corta y se busca otra."""
    if _mirostat(base, key):
        return send(payload)
    for turn in range(5):
        seats = look(base, key, holder)
        stop = holder.get("stop")
        if seats is None and not (stop is not None and stop.is_set()):
            return send(dict(payload, **tag(who, kind)))         # sin pedir plaza, pero con su marca: si no, la próxima vez no reconocería la suya
        if not seats or len(seats) < 2 or stop is not None and stop.is_set():
            return send(payload)
        n, free = choose(seats, who, kind)
        sent = dict(payload, **tag(who, kind))
        if n is not None:
            sent["id_slot"] = n
        if not free or turn == 4:
            return send(sent)
        holder["rx"], over = None, threading.Event()
        threading.Thread(target=_guard, args=(base, key, holder, n, mark(who), over, drop), daemon=True).start()
        try:
            res = send(sent)
        except Exception:
            if holder.get("cut") != "seat":
                raise
            res = None
        finally:
            over.set()
        if holder.get("cut") != "seat":
            return res
        holder["cut"] = None


def _guard(base, key, holder, n, me, over, drop):
    """Mira si de verdad le han dado la plaza que pidió."""
    for wait in (1.0, 3.0, 8.0):
        if over.wait(wait):
            return
        s = next((s for s in look(base, key) or () if s["id"] == n), None)
        if s is None or over.is_set() or holder.get("rx") or holder.get("cut"):
            return
        if s["busy"]:
            if s["who"] != me:
                holder["cut"] = "seat"
                drop(holder)
            return
