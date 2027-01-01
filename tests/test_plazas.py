"""El reparto de plazas del motor compartido, contra un motor de mentira que reparte como el de verdad: a quien no pide ninguna le da la que más se parece
a lo suyo o la que lleva más tiempo quieta, y a quien pide una ocupada lo deja esperando."""
import http.server, json, os, sys, tempfile, threading, time, types, unittest, unittest.mock, struct

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("JAYTH_HOME", tempfile.mkdtemp())
from jayth import agent as A, core, plazas as P  # noqa: E402

COMUN = ["instrucciones"] * 60


class Motor(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, n, tarda=0.05, calla=False):
        super().__init__(("127.0.0.1", 0), Pide)
        self.cv, self.n, self.tarda, self.calla = threading.Condition(), 0, tarda, calla
        self.seats = [{"id": i, "busy": False, "task": None, "params": {}, "has": list(COMUN), "t": -1} for i in range(n)]
        self.mirostat = 0
        self.gotea = 0                                           # cuánto tarda en acabar desde que empieza a contestar
        self.leido = []                                          # (lo que pide, plaza, palabras que tuvo que leer)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def url(self):
        return "http://127.0.0.1:%d/v1" % self.server_port

    def sit(self, body):
        text = " ".join(m["content"] for m in body["messages"]).split()
        same = lambda s: next((i for i, (a, b) in enumerate(zip(s["has"], text)) if a != b), min(len(s["has"]), len(text)))
        with self.cv:
            while True:
                free = [s for s in self.seats if not s["busy"]]
                if "id_slot" in body:
                    s = next((s for s in free if s["id"] == body["id_slot"]), None)
                else:
                    near = max(free, key=same, default=None)
                    s = near if near and same(near) > 0.1 * len(text) else min(free, key=lambda s: s["t"], default=None)
                if s:
                    break
                self.cv.wait(5)
            self.n += 1
            read = len(text) - same(s)
            s.update(busy=True, task=self.n, params={k: body[k] for k in ("mirostat_eta", "mirostat_tau") if k in body}, has=text)
            self.leido.append((text[-1], s["id"], read))
        return s

    def leave(self, s):
        with self.cv:
            self.n += 1
            s.update(busy=False, t=self.n)
            self.cv.notify_all()


class Pide(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def say(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        m = self.server
        if m.calla:
            return self.say(501, b"{}")
        if self.path.endswith("/props"):
            return self.say(200, json.dumps({"default_generation_settings": {"params": {"mirostat": m.mirostat}}}).encode())
        with m.cv:
            for s in m.seats:
                s["n"] = s.get("n", 0) + s.get("crece", 0)
            out = [dict({"id": s["id"], "is_processing": s["busy"], "next_token": [{"n_decoded": s["n"]}]}, **({"id_task": s["task"], "params": s["params"]} if s["task"] else {})) for s in m.seats]
        self.say(200, json.dumps(out).encode())

    def do_POST(self):
        m, body = self.server, json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        s = m.sit(body)
        try:
            time.sleep(m.tarda)
            ev = lambda d: ("data: %s\n\n" % json.dumps(d)).encode()
            uno, fin = ev({"choices": [{"delta": {"content": "plaza %d" % s["id"]}, "finish_reason": None}]}), ev({"choices": [{"delta": {}, "finish_reason": "stop"}]}) + b"data: [DONE]\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(uno + fin)))
            self.end_headers()
            self.wfile.write(uno)
            self.wfile.flush()
            time.sleep(m.gotea)
            self.wfile.write(fin)
        except OSError:
            pass
        finally:
            m.leave(s)


class Plazas(unittest.TestCase):
    def motor(self, *a, **k):
        m = Motor(*a, **k)
        self.addCleanup(m.server_close)
        self.addCleanup(m.shutdown)
        return m

    def habla(self, m, quien, dice, aparte=False):
        texto = " ".join(([] if aparte else COMUN) + dice.split())
        r = A.llm_stream(m.url, "", {"messages": [{"role": "user", "content": texto}]}, {"_who": ("aparte " if aparte else "") + quien, "_aside": aparte}, lambda k, t: None)
        return int(r["content"].split()[-1])

    def test_leer_documentos_no_echa_a_nadie(self):
        """La oficina de tres del 31-12: con cinco plazas, los documentos de unos echaban la conversación de los otros, y los tres la releían entera."""
        m = self.motor(5)
        sitio = {q: self.habla(m, q, "soy %s y pido lo mío" % q) for q in ("ventas", "compras", "contabilidad")}
        self.assertEqual(3, len(set(sitio.values())))
        hs = [threading.Thread(target=lambda q=q: [self.habla(m, q, "esquema de %s documento %d" % (q, i), True) for i in range(6)]) for q in sitio]
        [h.start() for h in hs]
        [h.join(60) for h in hs]
        m.leido.clear()
        for q, s in sitio.items():
            self.assertEqual(s, self.habla(m, q, "soy %s y pido lo mío ya están leídos" % q))
        self.assertEqual([3, 3, 3], [n for _, _, n in m.leido])

    def test_quien_llega_nuevo_no_quita_el_sitio(self):
        m = self.motor(4)
        uno = self.habla(m, "uno", "hola soy uno")
        self.assertNotEqual(uno, self.habla(m, "dos", "hola soy dos"))
        self.assertEqual(uno, self.habla(m, "uno", "hola soy uno otra vez"))
        self.assertEqual(2, m.leido[-1][2])

    def test_dos_a_la_vez_no_se_sientan_en_la_misma(self):
        m = self.motor(6, tarda=2.5)
        quien = [q for q in ("q%d" % i for i in range(99)) if P.mark(q) % 3 == 1][:2]       # los dos irían a la misma
        donde, t = {}, time.time()
        hs = [threading.Thread(target=lambda q=q: donde.update({q: self.habla(m, q, "hola")})) for q in quien]
        [h.start() for h in hs]
        [h.join(60) for h in hs]
        self.assertEqual(2, len(set(donde.values())), donde)
        self.assertLess(time.time() - t, 2 * 2.5 + 1.5)

    def test_elegir(self):
        s = lambda i, who="", kind=0, used=1, busy=False: {"id": i, "busy": busy, "used": used, "who": P.mark(who) if who else 0, "kind": kind}
        nueva = lambda i: s(i, used=None)
        todas = [s(0, "ana", P.TALK, 3), s(1, "luis", P.TALK, 2), s(2, "aparte ana", P.ASIDE, 9), s(3, "aparte luis", P.ASIDE, 7)]
        self.assertEqual((0, True), P.choose(todas, "ana", P.TALK))
        self.assertEqual((2, True), P.choose(todas, "aparte ana", P.ASIDE))
        self.assertEqual((3, True), P.choose(todas, "eva", P.TALK))                      # la de leer que lleva más tiempo quieta
        self.assertEqual((3, True), P.choose(todas, "aparte eva", P.ASIDE))
        self.assertEqual((None, False), P.choose(todas[:2], "eva", P.TALK))              # solo quedan conversaciones: que decida el motor
        self.assertEqual((None, False), P.choose(todas[:2], "aparte eva", P.ASIDE))
        ocupadas = [dict(x, busy=x["kind"] == P.ASIDE) for x in todas]
        n, libre = P.choose(ocupadas, "aparte eva", P.ASIDE)
        self.assertTrue(n in (2, 3) and not libre)                                       # espera a una de leer: no echa a Ana ni a Luis
        vacias = [nueva(i) for i in range(6)]
        self.assertLess(P.choose(vacias, "eva", P.TALK)[0], 3)
        self.assertEqual((5, True), P.choose(vacias, "aparte eva", P.ASIDE))
        self.assertEqual((None, False), P.choose([dict(x, busy=True) for x in vacias], "eva", P.TALK))
        self.assertEqual((None, False), P.choose([s(0), s(1)], "eva", P.TALK))           # de quien no lo dice (un Jayth anterior): no se toca

    def test_si_el_motor_no_dice_sus_plazas(self):
        m = self.motor(3, calla=True)
        self.assertEqual([], P.look(m.url))
        self.habla(m, "uno", "hola")
        self.assertEqual([{}], [s["params"] for s in m.seats if s["task"]])              # la petición va como siempre
        self.assertIsNone(P.look("http://127.0.0.1:9/v1", timeout=1))

    def test_con_mirostat_puesto_no_se_le_toca(self):
        """La marca va en los números de ese modo: si su dueño abrió el motor con él, cambiárselos estropearía lo que escribe."""
        m = self.motor(3)
        m.mirostat = 2
        self.habla(m, "uno", "hola")
        self.assertEqual([{}], [s["params"] for s in m.seats if s["task"]])
        for q in range(99):                                                              # tiene que volver exacto de un decimal corto, que es como lo guarda el motor
            self.assertEqual(P.mark(q), int(struct.unpack("f", struct.pack("f", P.mark(q)))[0]))

    def test_la_mia_aunque_aun_este_ocupada_o_el_motor_tarde_en_contestar(self):
        # «Responde ya»: el motor tarda una ficha en soltar la plaza; en otra habría que releer la conversación entera
        s = lambda i, who, kind, used, busy=False: {"id": i, "busy": busy, "used": used, "who": P.mark(who), "kind": kind}
        libre = {"id": 3, "busy": False, "used": None, "who": 0, "kind": 0}
        self.assertEqual((1, False), P.choose([s(0, "luis", P.TALK, 2), s(1, "ana", P.TALK, 5, True), libre], "ana", P.TALK))
        self.assertEqual((2, True), P.choose([s(0, "ana", P.TALK, 2), s(2, "ana", P.TALK, 9), libre], "ana", P.TALK))       # si dejó dos, la última
        self.assertEqual((3, True), P.choose([s(1, "aparte ana", P.ASIDE, 5, True), libre], "aparte ana", P.ASIDE))           # leer, a la vez, en otra
        # una mirada que no llega a tiempo no borra de quién es: la siguiente vuelve a su sitio
        m = self.motor(4)
        uno = self.habla(m, "uno", "hola soy uno")
        with unittest.mock.patch.object(P, "look", return_value=None):
            self.assertEqual(uno, self.habla(m, "uno", "hola soy uno y sigo"))
        self.assertEqual(uno, self.habla(m, "uno", "hola soy uno y sigo otra vez"))
        self.assertLessEqual(m.leido[-1][2], 2)

    def test_las_instrucciones_del_precalentamiento_no_son_de_nadie(self):
        m = self.motor(4)
        m.seats[0].update(task=1, params=P.tag("base", P.BASE))
        self.assertIsNone(P.look(m.url)[0]["used"])


class ElVigilante(unittest.TestCase):
    """Con el modelo compartido también se ve si escribe y escribe sin que llegue nada: antes se esperaba una hora antes de cortar."""

    def mira(self, crece_mio, crece_otro, external=True):
        m = Motor(3)
        self.addCleanup(m.shutdown)
        for s, who, kind, crece in ((m.seats[0], "otro", P.TALK, crece_otro), (m.seats[1], "yo", P.TALK, crece_mio), (m.seats[2], "aparte yo", P.ASIDE, crece_otro)):
            s.update(busy=True, task=s["id"] + 1, params=P.tag(who, kind), crece=crece)
        cortes, avisos = [], []
        h = {"_who": "yo", "_aside": False, "_at": (m.url, ""), "rx": time.time(), "rx_n": 3, "t_gen": time.time(), "t_req": time.time()}
        run = types.SimpleNamespace(holder=h, cfg={"external_url": m.url, "llm_port": 1}, s={}, stop=threading.Event(), emit=avisos.append, _cuts=0, **{
            k: getattr(A.Run, k) for k in ("QUIET_CUT_AGAIN", "API_QUIET_SHOW", "API_QUIET_CUT", "OWN_QUIET_CUT")}, QUIET_SHOW=(20, 0), QUIET_CUT=(250, 0.2), WATCH_EVERY=0.05, WATCH_SHARED=0.05)
        done = threading.Event()
        threading.Timer(1.5, done.set).start()
        with unittest.mock.patch.object(A, "drop_connection", cortes.append):
            A.Run._watch(run, external, done)
        return h.get("cut"), h.get("cut_tokens"), len(cortes), [a for a in avisos if a["t"] == "quiet"]

    def test_escribir_sin_que_llegue_nada_se_corta(self):
        for external in (True, False):                       # quien usa el modelo de otro equipo, y el dueño que lo comparte
            cut, n, cortes, avisos = self.mira(60, 0, external)
            self.assertEqual(("quiet", 1), (cut, cortes))
            self.assertGreaterEqual(n, 250)
            self.assertTrue(avisos)

    def test_mira_su_plaza_desde_la_primera_respuesta(self):
        # con un Run de verdad: arrancaba antes de saber de quién era la petición, y la primera respuesta se quedaba sin vigilar
        m, de = Motor(4), []
        m.gotea = 0.6
        self.addCleanup(m.shutdown)
        ws = tempfile.mkdtemp()
        cfg = dict(core.SET.snapshot(), mode="auto", workspace=ws, llm_mode="external", external_url=m.url, external_model="m", _sid="s1", web_access=False)
        with unittest.mock.patch.object(A.Run, "WATCH_SHARED", 0.05), unittest.mock.patch.object(A.Run, "WATCH_EVERY", 0.05), \
                unittest.mock.patch.object(A.API, "engine", lambda *a: {"split": False, "name": "m"}), \
                unittest.mock.patch.object(P, "written", lambda base, key, who, kind: de.append((who, kind))):
            A.Run({"messages": []}, cfg, lambda e: None, ws).run("hola")
        self.assertEqual({("s1", P.TALK)}, set(de[:3]))

    def test_lo_que_escribe_un_companero_no_cuenta(self):
        self.assertEqual((None, None, 0, []), self.mira(0, 60))


class ElEquipo(unittest.TestCase):
    def test_se_mira_una_sola_vez_aunque_lo_pidan_a_la_vez(self):
        """Lo pedía la ventana al pintarse y se congelaba; ahora lo mira un hilo al abrir, y quien llega antes espera."""
        from jayth import hardware
        veces = []
        def mira():
            veces.append(1); time.sleep(0.2)
            return {"ram": 5, "vram": 0}
        with unittest.mock.patch.object(core, "_HW", []), unittest.mock.patch.object(hardware, "detect", mira):
            t = time.perf_counter()
            core.look_at_hardware()
            self.assertLess(time.perf_counter() - t, 0.1)
            out = []
            ts = [threading.Thread(target=lambda: out.append(core._hardware()["ram"])) for _ in range(4)]
            [x.start() for x in ts]; [x.join() for x in ts]
            self.assertEqual(([5] * 4, [1]), (out, veces))


if __name__ == "__main__":
    unittest.main()
