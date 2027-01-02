# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Descargas de llama.cpp (GitHub oficial) y de modelos GGUF (Hugging Face).
Reanudables (.part + HTTP Range), con reintentos y verificacion SHA-256 cuando la fuente la publica."""
import os, re, json, time, shutil, hashlib, zipfile, platform, threading, subprocess, http.client, urllib.request, urllib.error, urllib.parse
from . import osys, paths
from .i18n import tr

UA = {"User-Agent": "Jayth (+python-urllib)"}
CHUNK = 1 << 20

class Cancelled(Exception):
    pass


def get_json(url, timeout=30):
    req = urllib.request.Request(url, headers=dict(UA, Accept="application/json"))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# ---------------------------------------------------------------- catalogo de modelos abiertos (todos los laboratorios)
# Se construye solo a partir de Hugging Face (repositorios GGUF publicados) y se guarda en cache para usarlo sin internet.
# El resto de los autores sale al buscar (search_models); tambien sirve escribir el repositorio a mano.
CATALOG_SOURCES = ("unsloth", "ggml-org")
LABS = [(r"^(qwen|qwq)", "Alibaba (Qwen)"), (r"^(gemma|medgemma|codegemma|shieldgemma|t5gemma)", "Google"),
        (r"nemotron|^nvidia", "NVIDIA"), (r"(^|-)llama|^codellama", "Meta"),
        (r"^(mistral|magistral|devstral|ministral|mixtral|codestral|pixtral|voxtral)", "Mistral AI"), (r"^deepseek", "DeepSeek"),
        (r"^phi", "Microsoft"), (r"^gpt-oss", "OpenAI"), (r"^granite", "IBM"), (r"^(glm|chatglm|codegeex)", "Zhipu AI (Z.ai)"),
        (r"^(kimi|moonlight)", "Moonshot AI"), (r"^minimax", "MiniMax"), (r"^smollm", "Hugging Face"), (r"^(olmo|tulu|molmo)", "Ai2"),
        (r"^ernie", "Baidu"), (r"^hunyuan", "Tencent"), (r"^seed", "ByteDance"), (r"^lfm", "Liquid AI"), (r"^falcon", "TII"),
        (r"^exaone", "LG AI Research"), (r"^(command|aya|c4ai|north)", "Cohere"), (r"^apriel", "ServiceNow"), (r"^jamba", "AI21 Labs"),
        (r"^intern", "Shanghai AI Lab"), (r"^yi-", "01.AI"), (r"^(ling|ring)-", "inclusionAI"), (r"^step", "StepFun"),
        (r"^(arcee|afm|trinity)", "Arcee AI"), (r"^(baichuan)", "Baichuan"), (r"^(openchat|openhermes|hermes)", "Nous Research"),
        (r"^mimo", "Xiaomi"), (r"^longcat", "Meituan"), (r"^dots", "rednote"), (r"^minicpm", "OpenBMB"), (r"^hy-", "Tencent"),
        (r"^smol", "Hugging Face"), (r"^moondream", "Moondream"), (r"gemma", "Google"), (r"^autoglm", "Zhipu AI (Z.ai)")]
# parametros activos de MoE conocidos cuyo nombre no los indica (para estimar bien la velocidad)
KNOWN_ACTIVE = [(r"(?i)deepseek-(v3|r1|v4)", 37e9), (r"(?i)kimi-k3", 104e9), (r"(?i)kimi-k", 32e9), (r"(?i)^glm-4\.[5-9](?!.*(air|flash))", 32e9),
                (r"(?i)^glm-5[\d.]*-flash", 25e9), (r"(?i)^glm-5", 40e9), (r"(?i)glm-4\.\d-air", 12e9), (r"(?i)minimax-m", 10e9), (r"(?i)llama-4-(maverick|scout)", 17e9),
                (r"(?i)longcat-flash", 27e9), (r"(?i)mimo-v2[\d.]*-flash", 15e9), (r"(?i)step-?3", 11e9), (r"(?i)mistral-large-3", 41e9),
                (r"(?i)qwen3-coder-next|qwen3-next", 3e9), (r"(?i)glm-4\.7-flash", 3e9),
                # (calculados con el config.json de cada uno: capas × expertos activos + lo que no son expertos)
                (r"(?i)inkling-2-mini", 3.2e9), (r"(?i)ornith-1\.\d-35b", 3e9), (r"(?i)ornith-1\.\d-122b", 12e9),
                (r"(?i)qwen3\.8-flash-next", 7e9)]
_JUNK_REPO = re.compile(r"(?i)(test|tiny|stories\d|models-moved|spec-for|^vllm-|ocr|diffusion|for-testing|router-download)")
_NOT_CHAT_PIPE = {"text-to-image", "image-to-image", "image-to-video", "text-to-video", "image-text-to-video", "text-to-speech",
                  "text-to-audio", "automatic-speech-recognition", "audio-to-audio", "feature-extraction", "sentence-similarity",
                  "image-classification", "object-detection", "depth-estimation", "image-segmentation"}
_NOT_CHAT_ARCH = re.compile(r"^(flux|lumina|wan|ltx|qwen_image|moss_image|sd|sdxl|hunyuan_video|cogvideo|bert|nomic|jina|clip|whisper)", re.I)
_NOT_CHAT_NAME = re.compile(r"(?i)(embed|rerank|[-_]tts|whisper|-image-|image-?\d|-video|z-image|flux|ltx-|wan\d|-MTP-|-MTP$|guard|safety)")
# Lista corta de modelos recomendados, uno o dos por tamaño: de aquí sale el «★ recomendado» del asistente. Se publica en
# catalogo/modelos.json para ponerla al día sin sacar una versión de Jayth; esta copia es la que se usa hasta leer esa y
# cuando no hay internet. Tamaños de la variante Q4 y parámetros comprobados en Hugging Face el 23-12-2026.
SHORT_LIST = {"v": 1, "fecha": "2026-12-23", "modelos": [
    {"repo": "unsloth/gemma-4-E2B-it-GGUF", "params": 4.6e9, "active": 2e9, "q4": 3.1e9, "vision": True, "audio": True, "ctx": 131072, "created": "2026-04-01"},
    {"repo": "unsloth/gemma-4-E4B-it-GGUF", "params": 7.5e9, "active": 4e9, "q4": 5.0e9, "vision": True, "audio": True, "ctx": 131072, "created": "2026-04-01"},
    {"repo": "unsloth/Qwen3.5-9B-GGUF", "params": 9.0e9, "q4": 5.7e9, "vision": True, "ctx": 262144, "created": "2026-02-28"},
    {"repo": "unsloth/LFM2.5-24B-A2B-GGUF", "params": 24.0e9, "active": 2e9, "q4": 14.9e9, "ctx": 131072, "created": "2026-10-13"},
    {"repo": "unsloth/Inkling-2-Mini-GGUF", "params": 26.1e9, "active": 3.2e9, "q4": 16.6e9, "vision": True, "ctx": 1048576, "created": "2026-11-20"},
    {"repo": "unsloth/Muse-Glimmer-1.5-30B-GGUF", "params": 27.9e9, "q4": 15.7e9, "vision": True, "ctx": 1048576, "created": "2026-12-18"},
    {"repo": "unsloth/Qwen4-35B-A3B-GGUF", "params": 56.4e9, "active": 3e9, "q4": 35.2e9, "vision": True, "ctx": 1048576, "created": "2026-12-03"},
    {"repo": "unsloth/Ornith-1.5-122B-GGUF", "params": 124.6e9, "active": 12e9, "q4": 79.7e9, "vision": True, "ctx": 262144, "created": "2026-10-20"},
    {"repo": "unsloth/Qwen3.8-Flash-Next-GGUF", "params": 176.9e9, "active": 7e9, "q4": 111.3e9, "vision": True, "ctx": 262144, "created": "2026-08-26"},
    {"repo": "unsloth/GLM-5.3-Flash-GGUF", "params": 320.8e9, "active": 25e9, "q4": 199.7e9, "vision": True, "ctx": 1048576, "created": "2026-08-26"},
    {"repo": "unsloth/GLM-5.3-GGUF", "params": 753.9e9, "active": 40e9, "q4": 467.3e9, "ctx": 1048576, "created": "2026-08-28"},
    {"repo": "unsloth/DeepSeek-V4.1-Flash-1214-GGUF", "params": 748.5e9, "active": 37e9, "q4": 506.9e9, "vision": True, "ctx": 1048576, "created": "2026-12-14"},
    {"repo": "unsloth/Kimi-K3-GGUF", "params": 2779.5e9, "active": 104e9, "q4": 1508.7e9, "vision": True, "ctx": 1048576, "created": "2026-07-27"},
]}
SHORT_LIST_URL = "https://raw.githubusercontent.com/Json-Tuiran/jayth.ai/main/catalogo/modelos.json"
SHORT_LIST_FILE = os.path.join(paths.DATA, "modelos.json")
_REPO_OK = re.compile(r"^[A-Za-z0-9][\w.-]{0,95}/[A-Za-z0-9][\w.-]{0,95}$")


def check_short_list(d):
    """La lista corta con solo lo que tiene sentido (viene de internet), o None si no sirve."""
    if not isinstance(d, dict) or d.get("v") != 1 or not re.fullmatch(r"\d{4}-\d\d-\d\d", str(d.get("fecha") or "")):
        return None
    out = []
    for m in d.get("modelos") if isinstance(d.get("modelos"), list) else []:
        try:
            repo, params, q4 = str(m["repo"]), float(m["params"]), float(m["q4"])
            act, created = float(m.get("active") or params), str(m.get("created") or "")
            if not _REPO_OK.match(repo) or not 1e8 < params < 1e14 or not 5e7 < q4 < 1e14 or not 0 < act <= params:
                continue
            out.append({"repo": repo, "params": params, "active": act, "q4": q4, "vision": bool(m.get("vision")), "audio": bool(m.get("audio")),
                        "ctx": int(m.get("ctx") or 0), "created": created if re.fullmatch(r"\d{4}-\d\d-\d\d", created) else d["fecha"]})
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    return {"v": 1, "fecha": d["fecha"], "modelos": out} if out else None


def short_list(refresh=False):
    """La lista corta más nueva: la publicada (la última leída o, con refresh, la de ahora) o la que trae esta versión."""
    best = check_short_list(SHORT_LIST)
    try:
        with open(SHORT_LIST_FILE, encoding="utf-8") as f:
            saved = check_short_list(json.load(f))
    except (OSError, ValueError):
        saved = None
    if refresh:
        try:
            new = check_short_list(get_json(SHORT_LIST_URL, timeout=10))
            if new and new["fecha"] >= (saved or best)["fecha"]:
                saved = new
                with open(SHORT_LIST_FILE + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(new, f, ensure_ascii=False)
                os.replace(SHORT_LIST_FILE + ".tmp", SHORT_LIST_FILE)
        except Exception:
            pass
    return saved if saved and saved["fecha"] >= best["fecha"] else best


def _with_short_list(entries, refresh=False):
    """Marca con «pick» los modelos de la lista corta (con su tamaño real) y añade los que falten."""
    have = {e["repo"].lower(): e for e in entries}
    for m in short_list(refresh)["modelos"]:
        e = have.get(m["repo"].lower())
        if e is None:
            e = _entry(m["repo"], m["params"], m["active"], m["vision"], ctx=m["ctx"], created=m["created"], pipeline="any-to-any" if m["audio"] else "")
            e["tools"] = True                          # (si no supiera usar herramientas no estaría en la lista)
            if "agente" not in e["tags"]:
                e["tags"].insert(0, "agente")
            entries.append(e)
        e.update(pick=True, q4=m["q4"], active=m["active"], created=m["created"])
    return entries


def lab_of(name):
    low = name.lower().split("/")[-1]
    for pat, lab in LABS:
        if re.search(pat, low):
            return lab
    return "Otros"


def active_params(name, total):
    """Parametros activos por palabra: en los MoE ('35B-A3B') o en los 'E4B' de Gemma son muchos menos que el total."""
    m = re.search(r"(?i)(?:^|[-_ ])[AE](\d+(?:\.\d+)?)B(?:$|[-_ ])", name.split("/")[-1])
    if m:
        return min(total, float(m.group(1)) * 1e9)
    if re.search(r"(?i)gpt-oss-20b", name):
        return 3.6e9
    if re.search(r"(?i)gpt-oss-120b", name):
        return 5.1e9
    base = name.split("/")[-1]
    for pat, act in KNOWN_ACTIVE:
        if re.search(pat, base):
            return min(total, act)
    return total


# Lo que el modelo sabe hacer se lee de su plantilla de conversación (la publica Hugging Face con el GGUF):
# si admite herramientas es «agéntico» (lo que necesita el agente de Jayth) y si tiene modo de pensar, razona.
_TOOLS_TPL = re.compile(r"\btools\b|tool_calls?|\[AVAILABLE_TOOLS\]|<tools>|<\|tool")
_THINK_TPL = re.compile(r"enable_thinking|<think>|reasoning_content|reasoning_effort|<\|channel\|>|thinking")
# sin plantilla (catálogo sin conexión): familias conocidas por usar herramientas
_TOOLS_NAME = re.compile(r"(?i)qwen[2-9]|qwq|gpt-oss|gemma-?4|llama-?3\.[1-9]|llama-?4|mistral|ministral|devstral|magistral|granite|glm-?4|"
                         r"glm-?5|kimi|hermes|nemotron|command-r|deepseek-v3|deepseek-r1|minimax|phi-?4|lfm2|seed-oss|hunyuan")
_CODE_ONLY = re.compile(r"(?i)coder|codestral|devstral|codegemma|codellama|starcoder|deepseek-coder")


def _entry(repo, total, active=None, vision=False, ctx=0, downloads=0, created="", pipeline="", template=None, arch=""):
    name = pretty_name(repo)
    act = active or active_params(repo, total)
    if act >= total and re.search(r"(?i)moe", arch):
        act = total * 0.1                          # por expertos, sin decir cuántos activos: suelen ser del 5 al 12 %
    tools = bool(_TOOLS_TPL.search(template)) if template else bool(_TOOLS_NAME.search(repo))
    think = bool(_THINK_TPL.search(template)) if template else False
    think = think or bool(re.search(r"(?i)thinking|reason|-r1|magistral|qwq", repo))
    audio = pipeline == "any-to-any"
    tags = []
    if tools:
        tags.append("agente")
    if vision:
        tags.append("visión")
    if audio:
        tags.append("audio")
    if _CODE_ONLY.search(repo) or re.search(r"(?i)\bcode\b", name):
        tags.append("código")
    if think:
        tags.append("razonamiento")
    if act < total * 0.6:
        tags.append("MoE")
    return {"repo": repo, "name": name, "lab": lab_of(repo), "params": total, "active": act, "vision": bool(vision),
            "tools": tools, "audio": audio, "ctx": ctx, "downloads": downloads, "created": created, "tags": tags}


def kind_text(e):
    """Etiqueta corta del tipo de modelo para la tabla del catálogo."""
    parts = []
    if e.get("tools"):
        parts.append(tr("Agente"))
    if e.get("vision"):
        parts.append(tr("Visión y audio") if e.get("audio") else tr("Visión"))
    if "código" in e.get("tags", []):
        parts.append(tr("Código"))
    if "razonamiento" in e.get("tags", []):
        parts.append(tr("Razona"))
    return " · ".join(parts) or tr("Texto")


def matches_kind(e, kind):
    """Filtro «Tipo» del catálogo."""
    tags = e.get("tags", [])
    return {"all": True, "agent": bool(e.get("tools")), "multi": bool(e.get("vision") or e.get("audio")),
            "general": "código" not in tags, "code": "código" in tags, "reason": "razonamiento" in tags}.get(kind, True)


_HF_FIELDS = "&expand[]=gguf&expand[]=downloads&expand[]=createdAt&expand[]=pipeline_tag"


def _chat_repo(rid, pipe, arch):
    """¿Parece un modelo para conversar? (no un generador de imágenes, una voz, un buscador…)"""
    return bool(rid) and pipe not in _NOT_CHAT_PIPE and not _NOT_CHAT_ARCH.search(arch) and not _NOT_CHAT_NAME.search(rid)


def discover_models(limit=150):
    """Modelos de chat GGUF publicados en Hugging Face (los mas descargados y los mas nuevos), sin generadores de
    imagen/video ni embeddings. Devuelve [{repo, name, lab, params, active, vision, ctx, downloads, created, tags}]."""
    seen, out = set(), []
    for author in CATALOG_SOURCES:
        for sort in ("downloads", "createdAt"):
            url = "https://huggingface.co/api/models?author=%s&filter=gguf&sort=%s&direction=-1&limit=%d%s" % (author, sort, limit, _HF_FIELDS)
            try:
                items = get_json(url, timeout=20)
            except Exception:
                continue
            for it in items:
                rid = it.get("id") or ""
                g = it.get("gguf") or {}
                total = g.get("total") or 0
                pipe = it.get("pipeline_tag") or ""
                arch = g.get("architecture") or ""
                if total < _MIN_PARAMS or rid.lower() in seen or not _chat_repo(rid, pipe, arch) or _JUNK_REPO.search(rid.split("/")[-1]):
                    continue
                key = pretty_name(rid).lower()
                if key in seen:                # el mismo modelo publicado por dos fuentes: se queda el primero (unsloth)
                    continue
                seen.update({rid.lower(), key})
                out.append(_entry(rid, float(total), vision=pipe in ("image-text-to-text", "any-to-any"), ctx=g.get("context_length") or 0,
                                  downloads=it.get("downloads") or 0, created=str(it.get("createdAt") or "")[:10], pipeline=pipe,
                                  template=str(g.get("chat_template") or "") or None, arch=arch))
    return out


_MIN_PARAMS = 2.5e8
_HF_PAGE = re.compile(r"(?i)^(?:https?://)?(?:www\.)?(?:huggingface\.co|hf\.co)/(?:models/)?")


def repo_of(text):
    """«autor/Modelo» de lo que se escribe o se pega: el nombre o la dirección de su página, aunque sea la de un archivo."""
    t = str(text or "").strip()
    page = _HF_PAGE.sub("", t)
    return "/".join(re.split(r"[?#]", page)[0].split("/")[:2]).strip("/ ") if page != t else t.strip("/ ")


def named_params(name):
    """Parámetros que dice el nombre («Qwen4-35B-A3B» -> 35e9); 0 si no los dice. Los activos («A3B», «E4B») no cuentan."""
    found = re.findall(r"(?i)(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)B(?![A-Za-z0-9])", str(name or "").split("/")[-1].replace("_", "-"))
    return max(map(float, found)) * 1e9 if found else 0.0


def _bare(repo):
    return re.sub(r"(?i)-gguf$", "", repo.split("/")[-1]).lower()


def search_models(text, limit=40, known=()):
    """Modelos de chat GGUF de cualquier autor que Hugging Face encuentra con ese texto, los más descargados primero. El
    catálogo solo lleva los de dos publicadores: así aparecen también los demás. Mismo formato, con «author».
    known: los del catálogo, para completar lo que no diga la ficha de una versión suya."""
    q = repo_of(text)
    if not q:
        return []
    hits = []
    for it in get_json("https://huggingface.co/api/models?search=%s&filter=gguf&sort=downloads&direction=-1&limit=%d%s" % (
            urllib.parse.quote(q, safe=""), limit, _HF_FIELDS), timeout=20):
        rid, g, pipe = it.get("id") or "", it.get("gguf") or {}, it.get("pipeline_tag") or ""
        arch = str(g.get("architecture") or "")
        if not _REPO_OK.match(rid) or not _chat_repo(rid, pipe, arch):
            continue
        said, total = named_params(rid), float(g.get("total") or 0)
        # Hugging Face publica los datos de un solo archivo, que puede ser un LoRA, el proyector de visión o una parte suelta:
        # «Qwen4-35B» salía con 0,03 mil millones de parámetros. Si no cuadra con el nombre, no se usa
        hits.append({"it": it, "id": rid, "pipe": pipe, "arch": arch, "said": said, "ctx": int(g.get("context_length") or 0),
                     "total": total if total >= max(_MIN_PARAMS, 0.6 * said) else 0.0, "tpl": str(g.get("chat_template") or "")})
    out = []
    for h in hits:
        kin = h
        if not h["total"] and h["said"]:             # lo que le falta lo dice otra copia del mismo modelo, si la hay
            kin = next((x for x in hits if x["total"] and x["said"] == h["said"] and h["arch"] in ("", x["arch"])), h)
        e = _entry(h["id"], h["total"] or kin["total"] or h["said"], vision=h["pipe"] in ("image-text-to-text", "any-to-any"),
                   ctx=h["ctx"] or kin["ctx"], downloads=h["it"].get("downloads") or 0, created=str(h["it"].get("createdAt") or "")[:10],
                   pipeline=h["pipe"], template=h["tpl"] or kin["tpl"] or None, arch=h["arch"])
        if not h["total"] and kin is h:
            base = max((k for k in known if k.get("params") and _bare(k["repo"]) in _bare(h["id"])), key=lambda k: len(_bare(k["repo"])), default=None)
            if base:
                e.update({k: base[k] for k in ("params", "active", "tools", "tags", "q4") if k in base}, ctx=h["ctx"] or base.get("ctx") or 0)
        out.append(dict(e, author=h["id"].split("/")[0]))
    return out


def catalog(cache_path, max_age=24 * 3600, refresh=False):
    """Catalogo con cache en disco: se renueva cada dia; sin internet usa la cache o una lista minima."""
    try:
        if not refresh and os.path.isfile(cache_path) and time.time() - os.path.getmtime(cache_path) < max_age:
            with open(cache_path, encoding="utf-8") as f:
                data = json.load(f)
            if data and all("tools" in e for e in data):     # una caché anterior sin el tipo de modelo se renueva
                return _with_short_list(data)
    except (OSError, ValueError):
        pass
    try:
        data = discover_models()
        if data:
            tmp = cache_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            os.replace(tmp, cache_path)
            return _with_short_list(data, refresh=True)
    except Exception:
        pass
    try:
        with open(cache_path, encoding="utf-8") as f:
            data = json.load(f)
        for e in data:                       # caché antigua sin conexión: el tipo se deduce del nombre
            if "tools" not in e:
                e.update({k: v for k, v in _entry(e["repo"], e["params"], e.get("active"), e.get("vision")).items() if k in ("tools", "audio", "tags")})
        return _with_short_list(data)
    except (OSError, ValueError):
        return _with_short_list([])


# ---------------------------------------------------------------- Hugging Face
QUANT_RE = re.compile(r"((?:UD-)?(?:IQ\d_[A-Z0-9_]+|Q\d_K(?:_[A-Z]+)?|Q\d_\d|Q\d_K_[A-Z]+|BF16|F16|F32|MXFP4\w*))", re.I)
SPLIT_RE = re.compile(r"^(.*)-(\d{5})-of-(\d{5})\.gguf$", re.I)


_JUNK = re.compile(r"(?i)[-_. ](?:UD[-_])?(?:I?Q\d(?:_[A-Z0-9]+)*|BF16|F16|F32|FP16|FP8|MXFP4\w*|GGUF|imatrix|i1|hf)(?=$|[-_. ])")
_WORDS = {"it": "IT", "qat": "QAT", "vl": "VL", "moe": "MoE", "gpt": "GPT", "oss": "OSS", "dpo": "DPO", "sft": "SFT"}


def pretty_name(text):
    """Nombre legible de un modelo: 'unsloth/Qwen3.8-27B-GGUF' o 'Qwen3.8-27B-UD-Q4_K_S.gguf' -> 'Qwen3.8 27B'.
    Conserva familia, versión, tamaño y variantes (Instruct, Coder, Flash, Thinking…); quita cuantización y extensiones."""
    base = str(text or "").split(" · ")[0].replace("\\", "/").split("/")[-1]
    base = re.sub(r"(?i)\.gguf$", "", base)
    base = re.sub(r"-\d{5}-of-\d{5}$", "", base)
    prev = None
    while prev != base:
        prev = base
        base = _JUNK.sub("", base)
    out = []
    for p in re.split(r"[-_ ]+", base):
        if not p:
            continue
        low = p.lower()
        if low in _WORDS:
            p = _WORDS[low]
        elif re.fullmatch(r"\d+(\.\d+)?[bmk]", low):
            p = p[:-1] + p[-1].upper()           # 27b -> 27B
        elif re.fullmatch(r"[ae]\d+(\.\d+)?b", low):
            p = p.upper()                         # a3b -> A3B (expertos activos)
        elif p.islower() and len(p) > 2:
            p = p.capitalize()                    # instruct -> Instruct
        out.append(p)
    return " ".join(out) or str(text)


def quant_label(fname):
    m = QUANT_RE.search(os.path.basename(fname))
    return m.group(1).upper() if m else os.path.basename(fname)


def hf_files(repo):
    """Lista los GGUF de un repo. Agrupa los archivos divididos (-00001-of-0000N) en una sola entrada. Los borradores que
    algunos traen para ir más rápido («mtp-…», «dspark-…») van aparte, en «drafts»: no son el modelo y no se pueden elegir."""
    repo = repo_of(repo)
    tree = get_json("https://huggingface.co/api/models/%s/tree/main?recursive=true" % repo)
    groups, mmproj, orig = {}, [], []
    for t in tree:
        p = t.get("path", "")
        if t.get("type") != "file":
            continue
        low = p.lower()
        if "/" not in p and (low.endswith((".safetensors", ".json", ".txt", ".model", ".jinja", ".tiktoken", ".py")) or re.match(r"pytorch_model.*\.bin$", low)) \
                and not low.endswith(".gguf"):
            lfs = t.get("lfs") or {}
            orig.append({"file": p, "size": int(lfs.get("size") or t.get("size") or 0), "sha256": lfs.get("oid") or ""})
        if not low.endswith(".gguf") or "imatrix" in low:
            continue
        lfs = t.get("lfs") or {}
        f = {"file": p, "size": int(lfs.get("size") or t.get("size") or 0), "sha256": lfs.get("oid") or ""}
        if "mmproj" in os.path.basename(p).lower():
            mmproj.append(f)
            continue
        m = SPLIT_RE.match(p)
        key = m.group(1) if m else p
        g = groups.setdefault(key, {"file": p, "size": 0, "parts": []})
        g["parts"].append(f)
        g["size"] += f["size"]
    quants = []
    for g in groups.values():
        g["parts"].sort(key=lambda x: x["file"])
        g["file"] = g["parts"][0]["file"]
        g["sha256"] = g["parts"][0]["sha256"] if len(g["parts"]) == 1 else ""
        folder = os.path.dirname(g["file"])
        # un GGUF suelto dentro de una subcarpeta suele ser un modelo auxiliar (p. ej. MTP/borrador), no una cuantizacion
        g["aux"] = bool(folder) and len(g["parts"]) == 1
        g["label"] = (folder + "/" if g["aux"] else "") + quant_label(g["file"]) + (" (%d partes)" % len(g["parts"]) if len(g["parts"]) > 1 else "")
        quants.append(g)
    drafts = _drafts(repo, quants)
    _lazy_parts(repo, [q for q in quants if q not in drafts])
    quants = sorted((q for q in quants if q not in drafts), key=lambda q: q["size"])
    mmproj.sort(key=lambda f: (0 if "f16" in f["file"].lower() and "bf16" not in f["file"].lower() else 1, f["size"]))
    # formato original (safetensors o PyTorch): se puede descargar y convertir a GGUF en el propio equipo
    original = None
    weights = [f for f in orig if f["file"].lower().endswith(".safetensors")] or [f for f in orig if f["file"].lower().endswith(".bin")]
    if weights and any(f["file"] == "config.json" for f in orig):
        files = weights + [f for f in orig if not f["file"].lower().endswith((".safetensors", ".bin"))]
        original = {"files": files, "size": sum(f["size"] for f in weights), "config": {}}
        try:
            original["config"] = get_json(hf_url(repo, "config.json"), timeout=20)
        except Exception:
            pass
    return {"repo": repo, "quants": quants, "mmproj": mmproj, "original": original, "drafts": drafts}


def _lazy_parts(repo, quants):
    """Apunta en «lazy» lo que el motor leerá del disco sin cargarlo en memoria (core.lazy_bytes), cuando el modelo viene partido y
    esa tabla es una parte suelta. Se sabe antes de descargar: basta el principio de la segunda parte (64 KB)."""
    import tempfile
    from concurrent.futures import ThreadPoolExecutor
    from . import core, gguf
    want = [q for q in quants if len(q["parts"]) > 1 and q["parts"][1]["size"] > 4 << 30][:12]

    def look(q):
        part, tmp, t = q["parts"][1], "", {}
        try:
            req = urllib.request.Request(hf_url(repo, part["file"]), headers=dict(UA, Range="bytes=0-65535"))
            with urllib.request.urlopen(req, timeout=10) as r:
                head = r.read(65536)
            fd, tmp = tempfile.mkstemp(prefix="jayth_gguf_")
            with os.fdopen(fd, "wb") as f:
                f.write(head)
            gguf.read_meta(tmp, {"general.alignment"}, tensors=t, size=part["size"])
            q["lazy"] = core.lazy_sum(t)
        except Exception:
            pass                                     # sin ese dato se cuenta entero, como antes
        finally:
            if tmp:
                os.unlink(tmp)
    if want:
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(look, want))


_DRAFT = re.compile(r"(?i)^(mtp|dspark|dflash|eagle\d?|medusa|draft|drafter|ngram|spec)[-_.]|[-_.](draft|drafter|dflash|dspark|eagle\d?|medusa)([-_.]|$)")


def _drafts(repo, quants):
    """Los archivos de un repositorio que no son el modelo sino un borrador auxiliar: por su nombre o, si el nombre es
    nuevo, porque llevando el del modelo pesan muchísimo menos de lo que pesaría con esa cuantización."""
    from .hardware import bits_per_weight
    base = lambda q: re.sub(r"(?i)(-\d{5}-of-\d{5})?\.gguf$", "", os.path.basename(q["file"]))
    own = bool(_DRAFT.search(repo.split("/")[-1]))         # el repositorio entero es de borradores: entonces se enseñan
    out = [] if own else [q for q in quants if _DRAFT.search(base(q))]
    rest = [q for q in quants if q not in out]
    if not rest:
        return []
    weights = lambda q: q["size"] * 8 / bits_per_weight(quant_label(q["file"]))      # parámetros que tendría
    top, model = max(map(weights, rest)), pretty_name(repo).lower()
    return out + [q for q in rest if weights(q) < 0.2 * top and model in pretty_name(base(q)).lower()]


def base_model(repo):
    """Repositorio original (formato de Hugging Face) del que sale un repo GGUF, segun su ficha (base_model)."""
    try:
        d = get_json("https://huggingface.co/api/models/%s" % repo, timeout=15)
        bm = (d.get("cardData") or {}).get("base_model")
        if isinstance(bm, list):
            bm = bm[0] if bm else None
        return bm if isinstance(bm, str) and "/" in bm else None
    except Exception:
        return None


def hf_url(repo, file):
    return "https://huggingface.co/%s/resolve/main/%s" % (repo, urllib.parse.quote(file))


# ---------------------------------------------------------------- llama.cpp
_ARM = platform.machine().lower() in ("arm64", "aarch64")
_A = "arm64" if _ARM else "x64"
_GZ = r"\.(tar\.gz|zip)$"
if osys.WIN:
    LLAMA_PATTERNS = {
        "cpu": [r"llama-b\d+-bin-win-cpu-%s\.zip$" % _A],
        "cuda": [r"llama-b\d+-bin-win-cuda-12\.4-x64\.zip$", r"^cudart-llama-bin-win-cuda-12\.4-x64\.zip$"],
        "vulkan": [r"llama-b\d+-bin-win-vulkan-%s\.zip$" % _A],
    }
    _CUDA13 = [r"llama-b\d+-bin-win-cuda-13\.\d+-%s\.zip$" % _A, r"^cudart-llama-bin-win-cuda-13\.\d+-%s\.zip$" % _A]
    if _ARM:                                    # en ARM solo hay CUDA 13
        LLAMA_PATTERNS["cuda"] = _CUDA13
elif osys.MAC:
    # las compilaciones de macOS para arm64 ya llevan Metal; en los Mac con Intel solo hay CPU
    LLAMA_PATTERNS = {"cpu": [r"llama-b\d+-bin-macos-%s" % _A + _GZ]}
    if _ARM:
        LLAMA_PATTERNS["metal"] = [r"llama-b\d+-bin-macos-arm64" + _GZ]
    _CUDA13 = []
else:
    LLAMA_PATTERNS = {
        "cpu": [r"llama-b\d+-bin-ubuntu-%s" % _A + _GZ],
        "cuda": [r"llama-b\d+-bin-ubuntu-cuda-12\.\d+-x64" + _GZ, r"^cudart-llama(-b\d+)?-bin-ubuntu-cuda-12\.\d+-x64" + _GZ],
        "vulkan": [r"llama-b\d+-bin-ubuntu-vulkan-%s" % _A + _GZ],
    }
    _CUDA13 = [r"llama-b\d+-bin-ubuntu-cuda-13\.\d+-%s" % _A + _GZ, r"^cudart-llama(-b\d+)?-bin-ubuntu-cuda-13\.\d+-%s" % _A + _GZ]
    if _ARM:
        LLAMA_PATTERNS["cuda"] = _CUDA13


def llama_patterns(backend, cuda=""):
    """Archivos del motor elegido; con CUDA, la versión que admite el controlador («13» o «12»)."""
    if backend == "cuda" and cuda == "13" and _CUDA13:
        return _CUDA13
    return LLAMA_PATTERNS.get(backend)


def engine_dir(tag, backend, cuda=""):
    return os.path.join(paths.RUNTIME_DIR, "llama-%s-%s%s" % (tag, backend, cuda if backend == "cuda" and cuda else ""))


def install_llama(backend, cuda="", progress=None, stop=None, rel=None):
    """Descarga e instala la última compilación oficial del motor elegido (o `rel`, una concreta). Devuelve (ruta de
    llama-server, versión). Se puede usar en segundo plano: lo instalado no se toca hasta que esto termina bien."""
    rel = rel or llama_release(backend, cuda)
    dl = os.path.join(paths.RUNTIME_DIR, "downloads")
    target = engine_dir(rel["tag"], backend, cuda)
    total = sum(a["size"] for a in rel["assets"])
    base = 0
    pr = progress or (lambda d, t, ph: None)
    for a in rel["assets"]:
        z = os.path.join(dl, a["name"])
        download(a["url"], z, a["size"], a["sha256"], lambda d, t, ph, b=base: pr(b + d, total, ph), stop)
        base += a["size"]
        pr(base, total, "descomprimiendo")
        extract_archive(z, target)
    exe = find_server(target)
    if not exe:
        raise RuntimeError(tr("El paquete de llama.cpp no contiene %s") % osys.exe("llama-server"))
    try:
        shutil.rmtree(dl)
    except OSError:
        pass
    return exe, rel["tag"]


def llama_release(backend, cuda=""):
    """Ultima compilacion oficial de llama.cpp para este sistema con los archivos del motor elegido."""
    pats = llama_patterns(backend, cuda)
    if not pats:
        raise RuntimeError(tr("El motor «%s» no está disponible en %s.") % (backend, osys.os_label()))
    for rel in get_json("https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10"):
        if rel.get("draft"):
            continue
        assets = []
        for p in pats:
            a = next((a for a in rel.get("assets", []) if re.search(p, a["name"])), None)
            if not a:
                break
            dig = (a.get("digest") or "")
            assets.append({"name": a["name"], "url": a["browser_download_url"], "size": a["size"],
                           "sha256": dig.split(":", 1)[1] if dig.startswith("sha256:") else ""})
        if len(assets) == len(pats):
            return {"tag": rel["tag_name"], "assets": assets}
    raise RuntimeError(tr("No encontré una versión de llama.cpp para %s (%s).") % (osys.os_label(), backend))


# ---------------------------------------------------------------- descarga generica
def sha256_file(path, progress=None, stop=None):
    h, done, total = hashlib.sha256(), 0, os.path.getsize(path)
    with open(path, "rb") as f:
        while True:
            if stop is not None and stop.is_set():
                raise Cancelled()
            b = f.read(8 * CHUNK)
            if not b:
                break
            h.update(b)
            done += len(b)
            if progress:
                progress(done, total, "verificando")
    return h.hexdigest()


OFFLINE = "sin conexión"         # fase: no hay salida a internet; la descarga espera y sigue sola al volver
# servidores muy estables: por IP (sin depender del DNS) y por nombre (redes que filtran esas IP)
NET_PROBES = (("1.1.1.1", 443), ("8.8.8.8", 53), ("208.67.222.222", 443), ("www.google.com", 443), ("huggingface.co", 443))
_NET = {"t": 0.0, "ok": True}
_NET_LOCK = threading.Lock()


def online(url="", timeout=2.5, max_age=0.0):
    """¿Hay salida a internet? Conexión TCP corta al servidor de `url` y, si no responde, a unos servidores muy estables
    (si alguno contesta, hay internet y el problema es de ese servidor). Con max_age se reutiliza el último resultado."""
    import socket
    forced = (os.environ.get("JAYTH_NET") or "").lower()       # pruebas: JAYTH_NET=off simula un equipo sin internet
    if forced in ("0", "off", "no"):
        return False
    if forced in ("1", "on", "si", "sí"):
        return True
    now = time.time()
    with _NET_LOCK:
        if max_age and now - _NET["t"] < max_age:
            return _NET["ok"]
    targets = []
    for link in [url] + list(urllib.request.getproxies().values()):     # el servidor del archivo y, si lo hay, el proxy del sistema
        try:
            u = urllib.parse.urlparse(link) if link else None
            if u and u.hostname:
                targets.append((u.hostname, u.port or (443 if u.scheme == "https" else 80)))
        except ValueError:
            pass
    targets += [t for t in NET_PROBES if t not in targets]
    # todos a la vez: basta con que uno conteste (así una red que filtra unos destinos no parece «sin internet»,
    # y sin conexión la espera es un solo plazo, no uno por destino)
    done, hit, left = threading.Event(), [False], [len(targets)]

    def probe(host, port):
        try:
            socket.create_connection((host, port), timeout=timeout).close()
            hit[0] = True
            done.set()
        except OSError:
            pass
        finally:
            with _NET_LOCK:
                left[0] -= 1
                if left[0] <= 0:
                    done.set()            # ya contestaron o fallaron todos: no hay que esperar más

    for host, port in targets:
        threading.Thread(target=probe, args=(host, port), daemon=True).start()
    done.wait(timeout + 0.5)
    ok = hit[0]
    with _NET_LOCK:
        _NET["t"], _NET["ok"] = time.time(), ok
    return ok


def wait_online(url, stopped, every=3.0):
    """Espera a que vuelva la conexión mirando cada pocos segundos. False si se canceló mientras tanto."""
    while not stopped():
        if online(url):
            return True
        end = time.time() + every
        while time.time() < end:
            if stopped():
                return False
            time.sleep(0.25)
    return False


PARALLEL_MIN = 48 << 20         # por debajo de este tamaño no compensa abrir varias conexiones
DEFAULT_CONNECTIONS = 6
STALL_AFTER = 8.0               # segundos sin recibir nada para dar la descarga por parada (velocidad 0)


class _NoRanges(Exception):
    """El servidor no admite descargar por partes: se usa una sola conexión."""


def connections():
    """Conexiones simultáneas por descarga (ajuste del usuario; 1 = como antes)."""
    try:
        from . import core
        return max(1, min(16, int(core.SET.snapshot().get("download_connections", DEFAULT_CONNECTIONS))))
    except Exception:
        return DEFAULT_CONNECTIONS


def _download_parallel(url, part, size, progress, stop, n, retries):
    """Descarga por trozos con n conexiones a la vez, escribiendo cada trozo en su sitio de part.
    Lo hecho se guarda en part.json: si se corta o se detiene, al volver a llamarla sigue donde iba."""
    state_path = part + ".json"
    state = None
    try:
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        pass
    resume = bool(state and state.get("size") == size and int(state.get("piece") or 0) > 0 and os.path.isfile(part) and os.path.getsize(part) == size)
    # al menos 4 trozos por conexión (así todas trabajan hasta el final), de 4 a 64 MB cada uno
    piece = int(state["piece"]) if resume else max(4 << 20, min(64 << 20, (size // (n * 4)) >> 20 << 20))
    pieces = [(s, min(s + piece, size)) for s in range(0, size, piece)]
    done = [0] * len(pieces)
    if resume:
        done = [min(int(x), e - s) for x, (s, e) in zip(state.get("done", []), pieces)] + [0] * max(0, len(pieces) - len(state.get("done", [])))
    else:
        # una descarga anterior de una sola conexión: lo que ya tenía (el principio del archivo) no se vuelve a bajar
        have = os.path.getsize(part) if os.path.isfile(part) else 0
        have = have if have < size else 0
        done = [max(0, min(e, have) - s) for s, e in pieces]
        with open(part, "ab" if have else "wb") as f:
            f.truncate(size)                 # el archivo ya mide lo que medirá; cada trozo se escribe en su sitio
    lock = threading.Lock()
    todo = [i for i, (s, e) in enumerate(pieces) if done[i] < e - s]
    err, quit_ = [], threading.Event()
    waiting = [0]                            # conexiones que esperan a que vuelva internet

    def save():
        tmp = state_path + ".tmp"
        with lock:
            data = {"size": size, "piece": piece, "done": list(done), "url": url}
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, state_path)

    def worker():
        with open(part, "r+b") as fh:
            while not quit_.is_set():
                with lock:
                    if not todo:
                        return
                    i = todo.pop(0)
                s, e = pieces[i]
                attempt = 0
                while done[i] < e - s and not quit_.is_set():
                    off = s + done[i]
                    hdr = dict(UA, Range="bytes=%d-%d" % (off, e - 1))
                    try:
                        with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=60) as r:
                            if r.status != 206:
                                raise _NoRanges()
                            fh.seek(off)
                            while not quit_.is_set():
                                b = r.read(min(CHUNK, e - s - done[i]))
                                if not b:
                                    break
                                fh.write(b)
                                with lock:
                                    done[i] += len(b)
                                if done[i] >= e - s:
                                    break
                        attempt = 0 if done[i] >= e - s else attempt
                    except _NoRanges:
                        err.append(_NoRanges())
                        quit_.set()
                        return
                    except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, OSError) as ex:
                        if isinstance(ex, urllib.error.HTTPError) and ex.code in (401, 403, 404):
                            err.append(RuntimeError(tr("No se puede descargar (%s): %s") % (ex.code, url)))
                            quit_.set()
                            return
                        if not isinstance(ex, urllib.error.HTTPError) and not online(url, max_age=2.0):
                            # se fue internet: no es un fallo de la descarga. Se espera lo que haga falta y se sigue sola
                            with lock:
                                waiting[0] += 1
                            try:
                                if not wait_online(url, quit_.is_set):
                                    return
                            finally:
                                with lock:
                                    waiting[0] -= 1
                            attempt = 0
                            continue
                        attempt += 1
                        if attempt > retries:
                            err.append(RuntimeError(tr("Falló la descarga tras %d intentos: %s") % (retries, ex)))
                            quit_.set()
                            return
                        for _ in range(min(30, 2 ** attempt) * 4):
                            if quit_.is_set():
                                return
                            time.sleep(0.25)
    threads = [threading.Thread(target=worker, daemon=True) for _ in range(max(1, min(n, len(todo))))]
    for t in threads:
        t.start()
    last_save = time.time()
    last_got, moved_at, probed, off = -1, time.time(), 0.0, False
    while any(t.is_alive() for t in threads):
        if stop is not None and stop.is_set():
            quit_.set()
        if progress and not quit_.is_set():
            with lock:
                got = sum(done)
                held = waiting[0]
            now = time.time()
            if got != last_got:
                last_got, moved_at, off = got, now, False
            elif held:
                off = True
            elif now - moved_at > STALL_AFTER and now - probed > 5:   # no llega nada: ¿se fue internet? (las lecturas tardan en fallar)
                probed = now
                off = not online(url)
            progress(got, size, OFFLINE if off else "descargando")
        if time.time() - last_save > 2:
            save()
            last_save = time.time()
        time.sleep(0.2)
    for t in threads:
        t.join(1)
    save()
    if stop is not None and stop.is_set():
        raise Cancelled()
    if err:
        raise err[0]
    if sum(done) != size:
        raise RuntimeError(tr("La descarga quedó incompleta; vuelve a intentarlo y seguirá donde iba."))
    if progress:
        progress(size, size, "descargando")
    try:
        os.remove(state_path)
    except OSError:
        pass


def download(url, dest, size=0, sha256="", progress=None, stop=None, retries=8, conns=None):
    """Descarga url -> dest. Reanuda desde dest.part. progress(hecho, total, fase).
    Los archivos grandes de tamaño conocido se bajan por varias conexiones a la vez (como un gestor de descargas):
    una sola conexión a menudo no aprovecha toda la línea."""
    if os.path.isfile(dest) and (not size or os.path.getsize(dest) == size):
        if progress:
            progress(size or os.path.getsize(dest), size or os.path.getsize(dest), "ya descargado")
        return dest
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    part = dest + ".part"
    n = conns or connections()
    if size and (os.path.isfile(part + ".json") or (n > 1 and size >= PARALLEL_MIN)):
        try:
            _download_parallel(url, part, size, progress, stop, n, retries)
            return _finish(part, dest, size, sha256, progress, stop)
        except _NoRanges:
            for p in (part, part + ".json"):     # el servidor no admite trozos: de cero, con una conexión
                try:
                    os.remove(p)
                except OSError:
                    pass
    attempt = 0
    while True:
        have = os.path.getsize(part) if os.path.isfile(part) else 0
        if size and have >= size:
            break
        hdr = dict(UA)
        if have:
            hdr["Range"] = "bytes=%d-" % have
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=60) as r:
                if have and r.status != 206:
                    have = 0      # el servidor no admite reanudar: empezar de cero
                total = size or (have + int(r.headers.get("Content-Length") or 0))
                with open(part, "ab" if have else "wb") as f:
                    done = have
                    while True:
                        if stop is not None and stop.is_set():
                            raise Cancelled()
                        b = r.read(CHUNK)
                        if not b:
                            break
                        f.write(b)
                        done += len(b)
                        if progress:
                            progress(done, total, "descargando")
            if os.path.getsize(part) >= total:             # (sin `size`, lo que anunció el servidor: un corte no es el final)
                break
            raise IOError(tr("conexión cortada"))
        except Cancelled:
            raise
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, IOError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code in (401, 403, 404):
                raise RuntimeError(tr("No se puede descargar (%s): %s") % (e.code, url))
            if isinstance(e, urllib.error.HTTPError) and e.code == 416:   # rango invalido: ya estaba completo
                break
            if not isinstance(e, urllib.error.HTTPError) and not online(url):
                # se fue internet: se espera sin contar intentos y se sigue donde iba al volver
                have = os.path.getsize(part) if os.path.isfile(part) else 0
                if progress:
                    progress(have, size or have, OFFLINE)
                if not wait_online(url, lambda: stop is not None and stop.is_set()):
                    raise Cancelled()
                attempt = 0
                continue
            attempt += 1
            if attempt > retries:
                raise RuntimeError(tr("Falló la descarga tras %d intentos: %s") % (retries, e))
            if progress:
                progress(have, size or have, "reintentando (%d/%d)…" % (attempt, retries))
            for _ in range(min(30, 2 ** attempt)):
                if stop is not None and stop.is_set():
                    raise Cancelled()
                time.sleep(1)
    return _finish(part, dest, size, sha256, progress, stop)


def _finish(part, dest, size, sha256, progress, stop):
    if size and os.path.getsize(part) != size:
        raise RuntimeError(tr("Tamaño incorrecto tras descargar %s") % os.path.basename(dest))
    if sha256:
        got = sha256_file(part, progress, stop)
        if got.lower() != sha256.lower():
            os.remove(part)
            raise RuntimeError(tr("La verificación SHA-256 falló para %s; se borró el archivo dañado.") % os.path.basename(dest))
    os.replace(part, dest)
    return dest


def extract_zip(zpath, dest):
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        for m in z.infolist():
            target = os.path.abspath(os.path.join(dest, m.filename))
            if not target.startswith(os.path.abspath(dest) + os.sep) and target != os.path.abspath(dest):
                raise RuntimeError(tr("Ruta peligrosa en el zip: %s") % m.filename)
        z.extractall(dest)


def extract_archive(path, dest):
    """Descomprime .zip o .tar.gz sin permitir rutas fuera de dest; conserva permisos y enlaces (bibliotecas de macOS/Linux)."""
    if path.lower().endswith(".zip"):
        return extract_zip(path, dest)
    import tarfile
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(path) as t:
        root = os.path.abspath(dest)
        for m in t.getmembers():
            target = os.path.abspath(os.path.join(dest, m.name))
            if not (target == root or target.startswith(root + os.sep)):
                raise RuntimeError(tr("Ruta peligrosa en el paquete: %s") % m.name)
        try:
            t.extractall(dest, filter="tar")         # Python 3.12+: bloquea rutas absolutas y enlaces hacia fuera
        except TypeError:
            t.extractall(dest)


def find_server(folder):
    name = osys.exe("llama-server")
    for root, _, files in os.walk(folder):
        if name in files:
            exe = os.path.join(root, name)
            if not osys.WIN:
                try:
                    os.chmod(exe, os.stat(exe).st_mode | 0o755)
                    if osys.MAC:                    # por si llego con cuarentena (descarga desde el navegador)
                        subprocess.run(["xattr", "-dr", "com.apple.quarantine", folder], capture_output=True)
                except OSError:
                    pass
            return exe
    return ""


# ---------------------------------------------------------------- trabajos con progreso (para la interfaz)
def fmt_duration(s):
    """Duracion legible: 45 s · 3 min 20 s · 14 min · 1 h 27 min · 2 d 5 h."""
    if s < 1:
        return tr("menos de 1 s")
    s = int(round(s))
    if s < 60:
        return "%d s" % s
    m, s = divmod(s, 60)
    if m < 10:
        return "%d min %02d s" % (m, s)
    if m < 60:
        return "%d min" % m
    h, m = divmod(m, 60)
    if h < 24:
        return "%d h %02d min" % (h, m)
    d, h = divmod(h, 24)
    return "%d d %d h" % (d, h)


def fmt_bytes(n):
    from .i18n import size
    return size(n)


ETA_MAX = 30 * 86400            # un tiempo restante mayor no dice nada: no se muestra


def _eta(left, speed):
    """Segundos que quedan, o None si no se puede saber (parada, o una cifra sin sentido)."""
    if speed <= 0 or left <= 0:
        return None
    eta = left / speed
    return eta if eta <= ETA_MAX else None


DOWNLOAD_PHASES = ("descargando", "ya descargado")
# las fases de download() se comparan (no se traducen): este es su texto en pantalla
_PHASE_TXT = {"descargando": tr("descargando"), "verificando": tr("verificando"), "ya descargado": tr("ya descargado"),
              "descomprimiendo": tr("descomprimiendo")}


def _phase_text(ph):
    """Texto en pantalla de una fase interna, también con el prefijo que le ponen otros módulos («uv: descargando»)."""
    pre, sep, last = ph.rpartition(": ")
    m = re.match(r"reintentando \((\d+/\d+)\)…$", last)
    return pre + sep + (tr("reintentando (%s)…") % m.group(1) if m else _PHASE_TXT.get(last, last))


class Job:
    """Ejecuta pasos en un hilo; la interfaz lee self.steps y self.overall() periodicamente.

    Por paso: done/total de la fase actual (descarga o verificacion), got = bytes descargados, speed = velocidad
    suavizada (media movil exponencial, no salta con cada bloque), eta = segundos que quedan de la fase."""

    def __init__(self):
        self.steps = []
        self.stop = threading.Event()
        self.thread = None
        self.error = None
        self.finished = False
        self.result = {}
        self.started = self.ended = 0.0

    def add(self, label, fn, size=0):
        """size: tamaño previsto en bytes (si se conoce), para calcular el total desde el principio."""
        self.steps.append({"label": label, "fn": fn, "status": "pending", "done": 0, "total": size, "size": size, "got": 0,
                           "phase": "", "speed": 0.0, "eta": None, "started": 0.0, "ended": 0.0, "base": None, "_t": 0.0, "_d": 0})

    def start(self):
        self.started = time.time()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def cancel(self):
        self.stop.set()

    def overall(self):
        """Progreso de todo el trabajo: bytes descargados de todos los pasos, velocidad actual y tiempo restante."""
        total = sum(st["size"] or st["total"] for st in self.steps)
        got = sum((st["size"] or st["total"]) if st["status"] == "done" else st["got"] for st in self.steps)
        run = next((st for st in self.steps if st["status"] == "running"), None)
        speed = run["speed"] if run and run["phase"] in DOWNLOAD_PHASES else 0.0
        eta = _eta(total - got, speed) if total > got else None
        end = self.ended or time.time()
        return {"got": got, "total": total, "speed": speed, "eta": eta, "elapsed": end - self.started if self.started else 0,
                "done_steps": sum(st["status"] == "done" for st in self.steps), "steps": len(self.steps)}

    @staticmethod
    def _progress(st, done, total, phase):
        now = time.time()
        if done != st.get("_seen"):                 # cuándo llegó el último dato
            st["_seen"], st["_moved"] = done, now
        if phase != st["phase"]:                    # nueva fase (descarga, verificacion, reintento): se reinicia la medida
            st["_t"], st["_d"], st["speed"], st["eta"] = now, done, 0.0, None
            st["_t0"], st["_d0"] = now, done
        elif now - st.get("_moved", now) >= STALL_AFTER:
            # no llega nada: velocidad 0. Antes la media iba bajando sin llegar a cero y el tiempo restante crecía
            # hasta cifras absurdas («quedan 630836075296866 d»)
            st["speed"], st["_t"], st["_d"] = 0.0, now, done
            st["_t0"], st["_d0"] = now, done        # al volver los datos, la velocidad se mide de nuevo desde ahí
        elif now - st["_t"] >= 0.5:
            if now - st["_t0"] < 4:                 # al empezar: media real desde el inicio de la fase (estable y sin picos)
                st["speed"] = max(0, done - st["_d0"]) / (now - st["_t0"])
            elif done == st["_d"]:
                # un instante sin datos (pasa con cualquier conexión): se conserva la última velocidad; si dura,
                # arriba se da por parada. Así el tiempo restante no se dispara justo antes de avisar
                return
            else:                                   # despues: media movil, sigue los cambios de la conexion sin saltar
                inst = max(0, done - st["_d"]) / (now - st["_t"])
                st["speed"] = st["speed"] * 0.8 + inst * 0.2
            st["_t"], st["_d"] = now, done
        if phase in DOWNLOAD_PHASES or phase == OFFLINE or phase.startswith("reintentando"):
            if st["base"] is None:
                st["base"] = done                   # lo que ya habia de una descarga anterior (reanudada)
            st["got"] = max(st["got"], done)
        elif phase == "verificando":
            st["got"] = total
        st["done"], st["total"], st["phase"] = done, total or st["total"], phase
        if total and not st["size"]:
            st["size"] = total
        st["eta"] = _eta(total - done, st["speed"]) if total > done else None

    def _run(self):
        try:
            for st in self.steps:
                st["status"] = "running"
                st["started"] = time.time()
                st["fn"](lambda done, total, phase, st=st: self._progress(st, done, total, phase), self.stop, self.result)
                st["ended"] = time.time()
                st["status"] = "done"
                st["skipped"] = st["phase"] == "ya descargado"
                st["phase"] = "listo"
        except Cancelled:
            for st in self.steps:
                if st["status"] == "running":
                    st["status"] = "cancelled"
            self.error = tr("Cancelado. Lo descargado se conserva y se reanudará la próxima vez.")
        except Exception as e:
            for st in self.steps:
                if st["status"] == "running":
                    st["status"] = "error"
            self.error = str(e)
        finally:
            self.ended = time.time()
            self.finished = True


def describe_step(st):
    """Texto de estado de un paso para la interfaz."""
    if st["status"] == "pending":
        return tr("en espera") + (" · %s" % fmt_bytes(st["size"]) if st["size"] else "")
    if st["status"] == "done":
        if st.get("skipped"):
            return tr("✓ ya estaba descargado") + (" · %s" % fmt_bytes(st["size"]) if st["size"] else "")
        took = st["ended"] - st["started"]
        moved = st["got"] - (st["base"] or 0)
        avg = moved / took if took > 0.5 and moved > 0 else 0
        parts = [tr("✓ listo")]
        if st["size"]:
            parts.append(fmt_bytes(st["size"]))
        parts.append(tr("en %s") % fmt_duration(took))
        if avg:
            parts.append(tr("%s/s de media") % fmt_bytes(avg))
        return " · ".join(parts)
    if st["status"] == "cancelled":
        return tr("✗ cancelado · %s de %s conservados") % (fmt_bytes(st["got"]), fmt_bytes(st["size"] or st["total"]))
    if st["status"] == "error":
        return tr("✗ error")
    # en curso
    ph, done, total = st["phase"], st["done"], st["total"]
    if ph == "verificando":
        head = tr("Verificando la integridad (SHA-256)")
    elif ph == "descomprimiendo":
        return tr("Descomprimiendo…")
    elif ph == OFFLINE:
        head = tr("Sin conexión a internet · se reanuda sola al volver")
    elif ph.startswith("reintentando"):
        head = tr("Conexión perdida · %s") % _phase_text(ph)
    elif ph == "descargando":
        head = tr("Descargando")
    else:
        head = _phase_text(ph).capitalize() if ph else tr("Preparando…")
    parts = [head]
    if total:
        parts.append("%s %%" % (("%.1f" % (100.0 * done / total)) if total > 2 * 1024 ** 3 else ("%d" % (100 * done // total))))
        parts.append(tr("%s de %s") % (fmt_bytes(done), fmt_bytes(total)))
    elif done:
        parts.append(fmt_bytes(done))
    if ph in ("descargando", "verificando"):
        if st["speed"] > 0:
            parts.append("%s/s" % fmt_bytes(st["speed"]))
            if st["eta"] is not None:
                parts.append(tr("quedan %s") % fmt_duration(st["eta"]))
        elif ph == "descargando" and time.time() - st.get("_moved", time.time()) >= STALL_AFTER:
            parts.append(tr("esperando datos…"))
        else:
            parts.append(tr("calculando velocidad…"))
    return " · ".join(parts)


def describe_overall(o):
    """Resumen de todo el trabajo: '6.5 GB de 17.1 GB · paso 2 de 3 · 11.2 MB/s · quedan ~16 min · llevas 9 min'."""
    parts = []
    if o["total"]:
        parts.append(tr("%s de %s") % (fmt_bytes(o["got"]), fmt_bytes(o["total"])))
    parts.append(tr("paso %d de %d") % (min(o["done_steps"] + 1, o["steps"]), o["steps"]))
    if o["speed"] > 0:
        parts.append("%s/s" % fmt_bytes(o["speed"]))
    if o["eta"] is not None:
        parts.append((tr("quedan ~%s") if o["eta"] >= 1 else tr("quedan %s")) % fmt_duration(o["eta"]))
    if o["elapsed"] >= 1:
        parts.append(tr("llevas %s") % fmt_duration(o["elapsed"]))
    return " · ".join(parts)
