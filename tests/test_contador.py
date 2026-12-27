# Contador anónimo de la web y puente de comentarios (packaging/reportes/worker.js), ejecutados con Node contra una base de
# datos SQLite en memoria que hace de D1 y un GitHub de mentira. Sin internet. Se salta si no hay un Node con SQLite.
import json, os, shutil, subprocess, tempfile, unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")

GUION = r"""
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
const { default: worker, tallies, dayOf, summary } = await import("./worker.mjs");
const db = new DatabaseSync(":memory:");
db.exec(readFileSync("./contador.sql", "utf8"));
const DB = {
  prepare: (sql) => ({
    bind: (...v) => ({ sql, v }),
    all: async () => ({ results: db.prepare(sql).all() }),
  }),
  batch: async (xs) => { for (const { sql, v } of xs) db.prepare(sql).run(Object.fromEntries(v.map((x, i) => [i + 1, x]))); },
};
const llamadas = [];
let incidencias = [];
globalThis.fetch = async (url, o = {}) => {
  const body = o.body ? JSON.parse(o.body) : null;
  llamadas.push({ url: String(url), method: o.method, body });
  if (o.method === "POST") { incidencias = [{ number: 7 }]; return new Response(JSON.stringify({ number: 7 }), { status: 201 }); }
  if (o.method === "PATCH") return new Response("{}", { status: 200 });
  return new Response(JSON.stringify(incidencias), { status: 200 });
};
const env = { DB, REPO: "yo/privado", GITHUB_TOKEN: "de-prueba" };
const WEB = "https://json-tuiran.github.io";
let ip = 0;
async function envia(datos, { origin = WEB, ua = "Mozilla/5.0 Chrome/140", pais = "CO", red = 3816, dir, e = env } = {}) {
  const r = new Request("https://p.workers.dev/visita", { method: "POST", body: typeof datos === "string" ? datos : JSON.stringify(datos),
    headers: { origin, "user-agent": ua, "cf-connecting-ip": dir || `10.0.0.${ip++}` } });
  Object.defineProperty(r, "cf", { value: { country: pais, asn: red } });
  return (await worker.fetch(r, e)).status;
}
const filas = () => Object.fromEntries(db.prepare("SELECT que || ':' || valor AS k, n FROM contador").all().map((f) => [f.k, f.n]));
const visita = { que: "visita", pagina: "es", origen: "youtube", sistema: "windows" };
const out = {};

out.estados = [await envia(visita), await envia({ ...visita, origen: "google" }, { pais: "MX" }), await envia({ que: "descarga", archivo: "mac-apple" })];
out.contado = filas();
// nada de esto puede sumar
out.rechazos = [
  await envia(visita, { origin: "https://otra.web" }), await envia(visita, { ua: "Mozilla/5.0 (compatible; Googlebot/2.1)" }),
  await envia(visita, { ua: "Mozilla/5.0 (Linux; Android 6.0.1) Chrome/140 (compatible; Google-InspectionTool/1.0;)" }), await envia(visita, { red: 15169 }),
  await envia("esto no es JSON"), await envia("null"), await envia({ ...visita, origen: "<script>" }), await envia({ ...visita, pagina: "constructor" }),
  await envia({ que: "descarga", archivo: "virus.exe" }), await envia({ que: "otra cosa" }), await envia({ ...visita, relleno: "x".repeat(600) }),
];
out.igual = JSON.stringify(filas()) === JSON.stringify(out.contado);
out.sinBase = await envia(visita, { e: { REPO: "yo/privado" } });
out.baseRota = await envia(visita, { e: { ...env, DB: { prepare() { return { bind() {} }; }, batch: async () => { throw new Error("rota"); } } } });
for (let i = 0; i < 60; i++) await envia(visita, { dir: "9.9.9.9" });
out.freno = filas()["visita:es"];
out.columnas = db.prepare("SELECT name FROM pragma_table_info('contador')").all().map((c) => c.name);
out.dia = [dayOf(Date.parse("2026-12-27T04:59:00Z")), dayOf(Date.parse("2026-12-27T05:00:00Z"))];
out.paisRaro = tallies(visita, "T1")[3][1];

await worker.scheduled({}, env);
await worker.scheduled({}, env);
out.llamadas = llamadas.splice(0).map((l) => [l.method, l.url.replace("https://api.github.com/repos/yo/privado/issues", ""), l.body && l.body.title]);
const ahora = Date.parse("2026-12-27T15:00:00Z");
out.resumen = summary([
  { dia: "2026-12-27", que: "visita", valor: "es", n: 10 }, { dia: "2026-12-27", que: "descarga", valor: "windows", n: 2 },
  { dia: "2026-12-21", que: "visita", valor: "en", n: 5 }, { dia: "2026-12-20", que: "visita", valor: "en", n: 100 },
  { dia: "2026-12-27", que: "origen", valor: "youtube", n: 9 }, { dia: "2026-10-01", que: "origen", valor: "tiktok", n: 9 },
], ahora);
out.vacio = summary([], ahora);

// el puente de comentarios sigue igual que antes
const informe = (dir) => worker.fetch(new Request("https://p.workers.dev/reporte", { method: "POST", headers: { "x-jayth": "1", "cf-connecting-ip": dir },
  body: JSON.stringify({ kind: "error", title: "No abre", body: "Se cierra. Avisa a @alguien", version: "0.14.0" }) }), env);
const r1 = await informe("1.1.1.1");
out.informe = [r1.status, await r1.json(), llamadas[0].body.title, llamadas[0].body.body.includes("@alguien")];
const varios = [];
for (let i = 0; i < 6; i++) varios.push((await informe("2.2.2.2")).status);
out.frenoInforme = varios;
out.vivo = await (await worker.fetch(new Request("https://p.workers.dev/"), env)).json();
out.noExiste = (await worker.fetch(new Request("https://p.workers.dev/visita"), env)).status;
console.log(JSON.stringify(out));
"""


def _con_sqlite():
    return bool(NODE) and subprocess.run([NODE, "-e", "require('node:sqlite')"], capture_output=True, timeout=60).returncode == 0


@unittest.skipUnless(_con_sqlite(), "hace falta un Node con SQLite")
class Contador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory(prefix="jayth_contador_") as d:
            src = os.path.join(RAIZ, "packaging", "reportes")
            shutil.copy(os.path.join(src, "worker.js"), os.path.join(d, "worker.mjs"))
            shutil.copy(os.path.join(src, "contador.sql"), d)
            with open(os.path.join(d, "guion.mjs"), "w", encoding="utf-8") as f:
                f.write(GUION)
            r = subprocess.run([NODE, "guion.mjs"], cwd=d, capture_output=True, text=True, encoding="utf-8", timeout=120)
        assert r.returncode == 0, r.stderr
        cls.r = json.loads(r.stdout.strip().splitlines()[-1])

    def test_suma_por_separado(self):
        self.assertEqual(self.r["estados"], [204, 204, 204])
        self.assertEqual(self.r["contado"], {"visita:es": 2, "origen:youtube": 1, "origen:google": 1, "sistema:windows": 2, "pais:CO": 1,
                                             "pais:MX": 1, "descarga:mac-apple": 1})
        self.assertEqual(self.r["columnas"], ["dia", "que", "valor", "n"])       # ni dirección, ni navegador, ni identificador
        self.assertEqual(self.r["paisRaro"], "??")

    def test_lo_ajeno_no_suma_ni_da_error(self):
        self.assertEqual(set(self.r["rechazos"]), {204})
        self.assertTrue(self.r["igual"])
        self.assertEqual([self.r["sinBase"], self.r["baseRota"]], [204, 204])
        self.assertEqual(self.r["freno"], 2 + 40)                                # 60 seguidas desde el mismo sitio: cuentan 40

    def test_el_dia_es_el_de_colombia(self):
        self.assertEqual(self.r["dia"], ["2026-12-26", "2026-12-27"])

    def test_una_sola_incidencia_que_se_reescribe(self):
        metodos = [l[0] for l in self.r["llamadas"]]
        self.assertEqual(metodos, ["GET", "POST", "GET", "PATCH"])
        self.assertEqual(self.r["llamadas"][1][2], "Visitas de la web")
        self.assertEqual(self.r["llamadas"][3][1], "/7")

    def test_resumen(self):
        s = self.r["resumen"]
        for linea in ("| **Hoy** | 10 | 2 | 20 % |", "| **7 días** | 15 | 2 | 13 % |", "| **28 días** | 115 | 2 | 2 % |", "| youtube | 9 |",
                      "| 2026-12-21 | 5 | 0 |"):
            self.assertIn(linea, s)
        self.assertIn("| 2026-12-22 | 0 | 0 |", s)
        self.assertNotIn("2026-11-29", self.r["vacio"])                          # días sin contador: no se enseñan
        self.assertIn("| 2026-12-27 | 0 | 0 |", self.r["vacio"])
        self.assertNotIn("tiktok", s)                                            # fuera de los 28 días

    def test_el_puente_de_comentarios_sigue_igual(self):
        estado, cuerpo, titulo, menciona = self.r["informe"]
        self.assertEqual((estado, cuerpo, titulo, menciona), (200, {"ok": True, "number": 7}, "[Error] No abre", False))
        self.assertEqual(self.r["frenoInforme"], [200] * 5 + [429])
        self.assertEqual((self.r["vivo"], self.r["noExiste"]), ({"ok": True, "servicio": "jayth-reportes"}, 404))


if __name__ == "__main__":
    unittest.main()
