// Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
// SPDX-License-Identifier: GPL-3.0-only
//
// Puente de comentarios de Jayth (Cloudflare Worker).
// Jayth envía aquí lo que el usuario escribió y revisó (sin cuenta de GitHub); el puente lo convierte en una incidencia
// del repositorio PRIVADO de reportes, donde el dueño lo ve todo. La clave de GitHub vive solo aquí, como secreto
// (GITHUB_TOKEN): nunca va dentro de Jayth, donde cualquiera podría sacarla.
//
//   POST /reporte  {kind, title, body, version, os, lang}  ->  {ok: true, number}
//   POST /visita   {que, ...}  ->  204   (contador anónimo de la web, ver más abajo)
//   GET  /         ->  {ok: true, servicio: "jayth-reportes"}   (para comprobar que está en marcha)
//
// Variables: REPO (p. ej. "Json-Tuiran/jayth-reportes"). Secreto: GITHUB_TOKEN (fine-grained, solo ese repositorio,
// permiso «Issues: Read and write»). Base de datos D1: DB (solo para el contador; esquema en contador.sql).

const KINDS = {
  error: { label: "bug", prefix: "Error" },
  idea: { label: "enhancement", prefix: "Idea" },
  pregunta: { label: "question", prefix: "Pregunta" },
  cierre: { label: "bug", prefix: "Cierre inesperado", extra: "cierre inesperado" },
};
const MAX_BYTES = 64 * 1024;
const PER_IP = 5;              // envíos por dirección…
const PER_IP_WINDOW = 600e3;   // …cada 10 minutos (por instancia del puente: es un freno, no una garantía)
const PER_HOUR = 60;           // y como mucho 60 por hora en total por instancia

function json(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8" } });
}

function clean(s, max) {
  return String(s ?? "")
    .replace(/\u0000/g, "")
    .replace(/@(?=[A-Za-z0-9-])/g, "@​")       // sin menciones: nadie recibe avisos por un texto pegado
    .slice(0, max);
}

// Freno por dirección y por hora. Las direcciones viven solo en la memoria del puente: no se guardan en ningún sitio.
function brake(perIp, perHour) {
  const seen = new Map();
  let hour = { start: 0, n: 0 };
  return (ip, now) => {
    if (now - hour.start > 3600e3) hour = { start: now, n: 0 };
    if (hour.n >= perHour) return true;
    const times = (seen.get(ip) || []).filter((t) => now - t < PER_IP_WINDOW);
    if (times.length >= perIp) {
      seen.set(ip, times);
      return true;
    }
    times.push(now);
    seen.set(ip, times);
    hour.n += 1;
    if (seen.size > 5000) seen.clear();
    return false;
  };
}
const throttled = brake(PER_IP, PER_HOUR);

export function issueFor(r, now = new Date()) {
  const k = KINDS[r.kind];
  const title = `[${k.prefix}] ${clean(r.title, 140).trim()}`;
  const meta = [
    "| | |", "|---|---|",
    `| Tipo | ${k.prefix} |`,
    `| Versión | ${clean(r.version, 20) || "—"} |`,
    `| Sistema | ${clean(r.os, 80) || "—"} |`,
    `| Idioma | ${clean(r.lang, 10) || "—"} |`,
    `| Recibido | ${now.toISOString().replace("T", " ").slice(0, 16)} UTC |`,
  ].join("\n");
  const body = `${meta}\n\n${clean(r.body, 20000)}\n\n---\n*Enviado desde Jayth a través del puente de comentarios.*`;
  const labels = [k.label, "desde Jayth"].concat(k.extra ? [k.extra] : []);
  return { title, body, labels };
}

// ---------------------------------------------------------------- contador anónimo de la web
// Solo suma: «hoy, una visita más», «hoy, una más desde YouTube», «hoy, una descarga más para Windows». Cada suma va en su
// propia fila, sin cruzarlas, así que ni juntándolas se puede seguir a nadie. No hay cookies, ni identificadores, ni se
// guardan la dirección IP, el navegador o la página de la que se viene (la web manda ya solo el nombre del sitio).
const SITE = "https://json-tuiran.github.io";
const COUNTED = {
  pagina: ["es", "en", "apoyar", "support"],
  origen: ["directo", "google", "bing", "buscador", "ia", "youtube", "tiktok", "instagram", "facebook", "x", "reddit",
    "github", "agensi", "otro"],
  sistema: ["windows", "mac", "linux", "movil", "otro"],
  archivo: ["windows", "windows-portable", "mac-apple", "mac-intel", "linux"],
};
// Robots: los que lo dicen («compatible;» incluye el inspector de Google) y lo que llega de los centros de datos de Google,
// Microsoft, Amazon, DigitalOcean, OVH o Hetzner, donde no hay personas navegando. Se mira y se olvida: no se guarda.
const ROBOT = /bot|crawl|spider|slurp|headless|lighthouse|preview|compatible;|externalhit|python|curl|wget/i;
const DATACENTERS = new Set([15169, 396982, 8075, 16509, 14618, 14061, 16276, 24940]);
const countBrake = brake(40, 3000);

// El día es el de Colombia (UTC-5, sin cambio de hora), que es donde se leen las cifras.
export function dayOf(now) {
  return new Date(now - 5 * 3600e3).toISOString().slice(0, 10);
}

export function tallies(r, country) {
  const ok = (field) => COUNTED[field].includes(r[field]);
  if (r.que === "descarga") return ok("archivo") ? [["descarga", r.archivo]] : null;
  if (r.que !== "visita" || !ok("pagina") || !ok("origen") || !ok("sistema")) return null;
  const pais = /^[A-Z]{2}$/.test(country || "") ? country : "??";
  return [["visita", r.pagina], ["origen", r.origen], ["sistema", r.sistema], ["pais", pais]];
}

async function count(request, env) {
  const done = new Response(null, { status: 204, headers: { "access-control-allow-origin": SITE } });
  if (request.headers.get("origin") !== SITE || !env.DB) return done;
  if (ROBOT.test(request.headers.get("user-agent") || "") || DATACENTERS.has(request.cf && request.cf.asn)) return done;
  const now = Date.now();
  if (countBrake(request.headers.get("cf-connecting-ip") || "?", now)) return done;
  let rows = null;
  try {
    const text = await request.text();
    rows = text.length <= 500 ? tallies(JSON.parse(text) || {}, request.cf && request.cf.country) : null;
  } catch {
    return done;
  }
  if (!rows) return done;
  const add = env.DB.prepare("INSERT INTO contador (dia, que, valor, n) VALUES (?1, ?2, ?3, 1) "
    + "ON CONFLICT (dia, que, valor) DO UPDATE SET n = n + 1");
  try {
    await env.DB.batch(rows.map(([que, valor]) => add.bind(dayOf(now), que, valor)));
  } catch (e) {
    console.log("contador:", String(e).slice(0, 300));        // nunca molesta a quien visita la web
  }
  return done;
}

// El resumen que lee el dueño: una incidencia del repositorio privado, siempre la misma, que se reescribe sola.
export function summary(rows, now) {
  const today = dayOf(now);
  const since = (days) => dayOf(now - (days - 1) * 86400e3);
  const sum = (que, from, valor) => rows.reduce((t, r) =>
    t + (r.que === que && r.dia >= from && (valor === undefined || r.valor === valor) ? r.n : 0), 0);
  const pct = (a, b) => (b ? `${Math.round((100 * a) / b)} %` : "—");
  const periods = [["Hoy", today], ["7 días", since(7)], ["28 días", since(28)], ["Desde el principio", "0"]];
  const out = ["| | Visitas | Descargas | De cada 100 visitas, descargan |", "|---|---:|---:|---:|"];
  for (const [name, from] of periods) {
    const v = sum("visita", from), d = sum("descarga", from);
    out.push(`| **${name}** | ${v} | ${d} | ${pct(d, v)} |`);
  }
  const names = { origen: "De dónde llegan", pais: "País", sistema: "Con qué equipo", visita: "Página", descarga: "Qué descargan" };
  for (const [que, name] of Object.entries(names)) {
    const from = since(28);
    const totals = {};
    for (const r of rows) if (r.que === que && r.dia >= from) totals[r.valor] = (totals[r.valor] || 0) + r.n;
    const top = Object.entries(totals).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).slice(0, 12);
    if (top.length) out.push("", `### ${name} (28 días)`, "| | |", "|---|---:|", ...top.map(([v, n]) => `| ${v} | ${n} |`));
  }
  out.push("", "### Día a día", "| Día | Visitas | Descargas |", "|---|---:|---:|");
  const first = rows.reduce((d, r) => (r.dia < d ? r.dia : d), today);      // antes no había contador: un 0 sería mentira
  for (let i = 0; i < 28; i += 1) {
    const day = dayOf(now - i * 86400e3);
    if (day < first) break;
    const of = (que) => rows.reduce((t, r) => t + (r.que === que && r.dia === day ? r.n : 0), 0);
    out.push(`| ${day} | ${of("visita")} | ${of("descarga")} |`);
  }
  out.push("", `*Actualizado el ${new Date(now - 5 * 3600e3).toISOString().replace("T", " ").slice(0, 16)} (hora de Colombia). `
    + "Son visitas, no personas: el contador no reconoce a nadie, y no suma a quien pide no ser contado.*");
  return out.join("\n");
}

async function publishSummary(env, now) {
  if (!env.DB || !env.GITHUB_TOKEN || !env.REPO) return;
  const { results } = await env.DB.prepare("SELECT dia, que, valor, n FROM contador").all();
  const api = (path, method, body) => fetch(`https://api.github.com/repos/${env.REPO}/issues${path}`, {
    method,
    headers: githubHeaders(env),
    body: body && JSON.stringify(body),
  });
  const label = "visitas de la web";
  const found = await api(`?state=all&per_page=1&labels=${encodeURIComponent(label)}`, "GET");
  if (!found.ok) throw new Error(`GitHub respondió ${found.status} al buscar el resumen`);
  const [issue] = await found.json();
  const body = summary(results, now);
  const res = issue
    ? await api(`/${issue.number}`, "PATCH", { body })
    : await api("", "POST", { title: "Visitas de la web", body, labels: [label] });
  if (!res.ok) throw new Error(`GitHub respondió ${res.status} al guardar el resumen`);
}

function githubHeaders(env) {
  return {
    authorization: `Bearer ${env.GITHUB_TOKEN}`,
    accept: "application/vnd.github+json",
    "x-github-api-version": "2022-11-28",
    "user-agent": "jayth-reportes",
    "content-type": "application/json",
  };
}

export default {
  async scheduled(event, env) {
    await publishSummary(env, Date.now());
  },

  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "POST" && url.pathname === "/visita") return count(request, env);
    if (request.method === "GET" && url.pathname === "/") return json({ ok: true, servicio: "jayth-reportes" });
    if (request.method !== "POST" || url.pathname !== "/reporte") return json({ ok: false, error: "no encontrado" }, 404);
    if (request.headers.get("x-jayth") !== "1") return json({ ok: false, error: "cliente no válido" }, 400);
    const len = Number(request.headers.get("content-length") || 0);
    if (len > MAX_BYTES) return json({ ok: false, error: "demasiado grande" }, 413);
    let text;
    try {
      text = await request.text();
    } catch {
      return json({ ok: false, error: "no se pudo leer" }, 400);
    }
    if (text.length > MAX_BYTES) return json({ ok: false, error: "demasiado grande" }, 413);
    let r;
    try {
      r = JSON.parse(text);
    } catch {
      return json({ ok: false, error: "JSON no válido" }, 400);
    }
    if (!r || typeof r !== "object" || !KINDS[r.kind]) return json({ ok: false, error: "tipo no válido" }, 400);
    if (r.website) return json({ ok: true, number: 0 });           // trampa para robots: se acepta y no se publica
    const title = String(r.title ?? "").trim();
    const body = String(r.body ?? "").trim();
    if (title.length < 3 || body.length < 1) return json({ ok: false, error: "falta el resumen o la descripción" }, 400);
    const ip = request.headers.get("cf-connecting-ip") || "?";
    if (throttled(ip, Date.now())) return json({ ok: false, error: "demasiados envíos seguidos; inténtalo más tarde" }, 429);
    if (!env.GITHUB_TOKEN || !env.REPO) return json({ ok: false, error: "el puente no está configurado" }, 503);
    const res = await fetch(`https://api.github.com/repos/${env.REPO}/issues`, {
      method: "POST",
      headers: githubHeaders(env),
      body: JSON.stringify(issueFor(r)),
    });
    if (!res.ok) {
      console.log("GitHub respondió", res.status, (await res.text()).slice(0, 300));
      return json({ ok: false, error: "no se pudo guardar el informe" }, 502);
    }
    const issue = await res.json();
    return json({ ok: true, number: issue.number });
  },
};
