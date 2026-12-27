# Magnitude como servidor conectable, contra un servidor de prueba con sus mismas reglas (las de su código: ficha de
# /models, y error 400 con dos controles de razonamiento a la vez, con un nivel que el modelo no admite o con una imagen
# para un modelo de solo texto). Sin internet, sin ventanas y sin instalar Magnitude.
import os, sys, json, tempfile, threading, unittest, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ.setdefault("JAYTH_HOME", tempfile.mkdtemp(prefix="jayth_magnitude_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
APP = QApplication.instance() or QApplication([])
from jayth import apis as API, agent as A, providers as PV, convert as CV

RAW = ("enable_thinking", "thinking", "thinking_mode", "reasoning_effort", "thinking_budget")


def ficha(mid, eff, vision, ctx=65536):
    """Como la escribe Magnitude (open_ai_model, en su inference/service/api)."""
    f = {"id": mid, "object": "model", "created": 0, "owned_by": "magnitude", "name": mid, "description": "", "context_length": ctx,
         "architecture": {"input_modalities": ["text"] + (["image"] if vision else []), "output_modalities": ["text"]},
         "supported_parameters": ["max_tokens", "tools", "tool_choice"],
         "top_provider": {"context_length": ctx, "max_completion_tokens": min(ctx // 4, 32768)}}
    if eff:
        f["supported_parameters"] += ["reasoning", "reasoning_effort"]
        f["reasoning"] = {"supported_efforts": eff, "default_effort": eff[-1], "default_enabled": True, "mandatory": "none" not in eff}
    return f


MODELOS = {m["id"]: m for m in (ficha("local/niveles", ["none", "low", "medium", "high"], True),
                                ficha("local/siempre-razona", ["high"], False, 32768),
                                ficha("local/sin-razonar", [], False))}


def rechazo(q):
    m = MODELOS.get(q.get("model"))
    if m is None:
        return "model not found"
    e, kw = q.get("reasoning_effort"), q.get("chat_template_kwargs") or {}
    if e and any(k in RAW for k in kw):
        return "reasoning_effort conflicts with reasoning controls in chat_template_kwargs"
    ok = (m.get("reasoning") or {}).get("supported_efforts") or []
    if e == "none" and "none" not in ok:
        return "reasoning cannot be disabled for this model; supported values: " + ", ".join(ok)
    if e and e not in ok:
        return "reasoning effort %s is unsupported for this model; supported values: %s" % (e, ", ".join(ok))
    imgs = any(p.get("type") == "image_url" for x in q["messages"] if isinstance(x.get("content"), list) for p in x["content"])
    if imgs and "image" not in m["architecture"]["input_modalities"]:
        return "this model does not accept image input"
    return ""


class Falso(BaseHTTPRequestHandler):
    pedidos = []

    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/inference/v1/models":
            return self._json(200, {"object": "list", "data": list(MODELOS.values())})
        self._json(404, {"error": {"message": "Not found"}})

    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Falso.pedidos.append(q)
        why = rechazo(q)
        if why:
            return self._json(400, {"error": {"message": why, "type": "invalid_request_error", "param": None, "code": None}})
        self._json(200, {"id": "x", "object": "chat.completion", "created": 0, "model": q["model"],
                         "choices": [{"index": 0, "message": {"role": "assistant", "content": "hola"}, "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 5, "completion_tokens": 1, "total_tokens": 6, "prompt_tokens_details": {"cached_tokens": 0}}})


class Magnitude(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Falso)          # otro puerto: se reconoce por su ruta
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/inference/v1" % cls.srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_se_reconoce(self):
        for u in ("http://127.0.0.1:10100/inference/v1", "http://192.168.1.20:10100/inference/v1", self.url):
            self.assertEqual(API.provider(u), "magnitude")
        self.assertEqual(API.provider("http://127.0.0.1:11434/v1"), "ollama")
        self.assertEqual(API.provider("http://127.0.0.1:1234/v1"), "lmstudio")
        self.assertEqual(API.provider("http://127.0.0.1:8080/v1"), "selfhosted")
        self.assertTrue(any(u == "http://127.0.0.1:10100/inference/v1" for _n, u, _w, _m in PV.TEMPLATES))

    def test_lee_la_ficha(self):
        lim = API.limits(self.url, "", "local/siempre-razona", ask=True)
        self.assertEqual((lim["ctx"], lim["out"]), (32768, 8192))
        self.assertEqual(API.card(self.url, "local/siempre-razona"), {"eff": ["high"], "vis": False})
        k = (self.url, "local/siempre-razona")
        API._CARDS.pop(k)                                                # al reiniciar Jayth: de lo guardado en disco
        self.assertEqual(API.card(*k), {"eff": ["high"], "vis": False})

    def test_ningun_esfuerzo_se_rechaza(self):
        for m in MODELOS:
            API.limits(self.url, "", m, ask=True)
            for e in ("low", "medium", "high"):
                q = dict({"model": m, "messages": [{"role": "user", "content": "hola"}]}, **API.effort_params(self.url, e, m))
                self.assertEqual(rechazo(q), "", (m, e, q))
        self.assertEqual(API.effort_params(self.url, "low", "local/niveles"), {"reasoning_effort": "none"})
        self.assertEqual(API.effort_params(self.url, "medium", "local/siempre-razona"), {"reasoning_effort": "high"})
        self.assertEqual(API.effort_params(self.url, "high", "local/sin-razonar"), {})
        self.assertTrue(API.effort_hint(self.url, "local/sin-razonar", "high"))      # sin ajuste: se pide en las instrucciones
        self.assertEqual(API.effort_support(self.url, "local/niveles")[0], "toggle")

    def test_lo_de_antes_si_se_rechazaba(self):
        q = {"model": "local/niveles", "messages": [], "reasoning_effort": "none", "chat_template_kwargs": {"enable_thinking": False}}
        self.assertIn("conflicts", rechazo(q))

    def test_solo_manda_imagenes_si_las_ve(self):
        for m, ve in (("local/niveles", True), ("local/siempre-razona", False), ("sin-ficha", True)):
            API.limits(self.url, "", m, ask=True)
            self.assertEqual(A.can_see({"llm_mode": "external", "external_url": self.url, "external_model": m}), ve, m)

    def test_lista_y_prueba(self):
        self.assertEqual(PV.list_models(self.url, ""), sorted(MODELOS))
        self.assertEqual(PV.test_chat(self.url, "", "local/niveles"), "hola")

    def test_nombre_para_ensenar(self):
        # los nombres de verdad de Magnitude 0.3.50 con modelos encontrados en el equipo y de Hugging Face
        for largo, corto in (("local:gemma-4-e4b-it-smart-q4-0-qat-lossless-q4_0:9ba64c3e0c41", "gemma-4-e4b-it-smart-q4-0-qat-lossless-q4_0"),
                             ("hf:unsloth/Qwen3.5-9B-GGUF/Qwen3.5-9B-Q4_K_M.gguf", "Qwen3.5-9B-Q4_K_M"), ("qwen3:8b", "qwen3:8b"),
                             ("anthropic/claude-opus-5-6", "claude-opus-5-6"), ("local", "local"), ("", ""), (None, "")):
            self.assertEqual(PV.short_model(largo), corto)

    def test_sin_modelos_todavia_no_es_un_exito(self):
        """Recién abierto, Magnitude da la lista vacía mientras valora los modelos del equipo."""
        d = PV.ProvidersDialog()
        self.addCleanup(d.deleteLater)
        orig, bg = PV.list_models, PV.run_bg
        self.addCleanup(lambda: (setattr(PV, "list_models", orig), setattr(PV, "run_bg", bg)))
        PV.run_bg = lambda f, done: done(f())
        PV.list_models = lambda url, key: []
        d.e_url.setText(self.url)
        d._fetch()
        self.assertNotIn("✓", d.msg.text())
        PV.list_models = lambda url, key: ["a", "b"]
        d._fetch()
        self.assertIn("✓ 2", d.msg.text())

    def test_a_un_servidor_propio_se_le_espera_mas(self):
        visto = []
        orig = PV._open
        self.addCleanup(setattr, PV, "_open", orig)

        def abre(req, timeout):
            visto.append(timeout)
            return b'{"choices": [{"message": {"content": "hola"}}]}'
        PV._open = abre
        PV.test_chat(self.url, "", "x")
        PV.test_chat("https://api.openai.com/v1", "k", "x")
        self.assertGreaterEqual(visto[0], 600)                       # la primera carga de Magnitude pasó de 280 s
        self.assertLessEqual(visto[1], 60)

    def test_detecta_los_que_estan_en_marcha(self):
        orig = PV.TEMPLATES
        PV.TEMPLATES = [("OpenAI", "https://api.openai.com/v1", "", []), ("Magnitude (x)", self.url, "", []),
                        ("Apagado (x)", "http://127.0.0.1:9/v1", "", []), ("Otra web (x)", self.url.replace("/v1", "/no"), "", [])]
        try:
            self.assertEqual(PV.running(), [self.url])
        finally:
            PV.TEMPLATES = orig

    def test_openrouter_y_otros_siguen_igual(self):
        self.assertEqual(API.effort_params("http://127.0.0.1:8080/v1", "low"),
                         {"reasoning_effort": "none", "chat_template_kwargs": {"enable_thinking": False}})
        self.assertEqual(API.effort_params("http://127.0.0.1:11434/v1", "high"), {"reasoning_effort": "high"})
        self.assertEqual(API.read_card({"id": "x"}), {"eff": None, "vis": None})


class ModelosDescargados(unittest.TestCase):
    def test_encuentra_los_de_magnitude(self):
        home = tempfile.mkdtemp(prefix="jayth_mag_home_")
        d = os.path.join(home, ".magnitude", "models", "hub", "models--unsloth--Qwen3.5-9B-GGUF", "snapshots", "abc123")
        os.makedirs(d)
        for n, k in (("Qwen3.5-9B-Q4_K_M.gguf", 50), ("mmproj-F16.gguf", 5), ("Qwen3.5-9B-DFlash-Q4.gguf", 3),
                     ("Grande-Q4-00001-of-00002.gguf", 40), ("Grande-Q4-00002-of-00002.gguf", 30)):
            with open(os.path.join(d, n), "wb") as f:
                f.write(b"x" * k)
        orig = CV.os.path.expanduser
        CV.os.path.expanduser = lambda p: home if p == "~" else orig(p)
        try:
            got = {os.path.basename(m["path"]): m for m in CV.magnitude_models()}
        finally:
            CV.os.path.expanduser = orig
        self.assertEqual(set(got), {"Qwen3.5-9B-Q4_K_M.gguf", "Grande-Q4-00001-of-00002.gguf"})
        self.assertEqual(got["Grande-Q4-00001-of-00002.gguf"]["size"], 70)
        self.assertTrue(got["Qwen3.5-9B-Q4_K_M.gguf"]["mmproj"].endswith("mmproj-F16.gguf"))


if __name__ == "__main__":
    unittest.main()
