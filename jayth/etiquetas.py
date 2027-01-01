# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Las etiquetas HTML que los modelos mezclan en su Markdown, pasadas a Markdown.

Un <br> en una celda, un <details> para plegar el plan o un «List<String>» sin comillas: Qt las importa mal y se come o
desordena el texto que va detrás, y en un Word o un Excel quedaban escritas tal cual. Aquí se convierten las que dicen cómo se
ve algo y se dejan a la vista las que son parte de lo que se cuenta («usa <form>»). Lo que va como código no se toca."""
import html, re

BR = "\u2028"                    # salto de línea dentro del mismo párrafo o de la misma celda
_TAG = re.compile(r"(?<!\\)<(/?)([a-zA-Z][a-zA-Z0-9-]*)((?:\s[^<>]*)?)/?>")
_FENCE = re.compile(r"\s*(`{3,}|~{3,})")
_CODE = re.compile(r"(?<![`\\])(`+)(?!`)((?:(?!\n\s*\n).)+?)(?<!`)\1(?!`)", re.S)
_LIST = re.compile(r"\s*(?:[-*+]|\d{1,9}[.)])\s")
_PAGE = re.compile(r"<!--\s*(?:salto|page ?break|nueva p[aá]gina)", re.I)
_MARK = {"b": "**", "strong": "**", "i": "*", "em": "*", "s": "~~", "del": "~~", "strike": "~~"}
_BLOCK = {"p", "div", "center", "section", "article", "header", "footer", "main", "nav", "aside", "figure", "figcaption", "blockquote", "ul", "ol",
          "dl", "dt", "dd", "pre", "address"}
_PLAIN = {"span", "font", "small", "big", "mark", "abbr", "cite", "q", "ins", "u", "time", "label", "var", "bdi", "wbr"}
_UP = str.maketrans("0123456789+-=()n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ")
_KEEP, _BACK = str.maketrans("<>", "\ue002\ue003"), str.maketrans("\ue002\ue003", "<>")      # «&lt;b&gt;» se lee <b>, no es una etiqueta
_DOWN = str.maketrans("0123456789+-=()", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎")


def _attr(s, name):
    m = re.search(r"\b%s\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s\"'>]+)" % name, s or "", re.I)
    return m.group(1).strip("\"'") if m else ""


def _table(m):
    """<table>…</table> -> tabla de Markdown."""
    rows = []
    for tr in re.findall(r"<tr\b[^>]*>(.*?)(?=</tr>|<tr\b|$)", m.group(1), re.S | re.I):
        cells = re.findall(r"<t[dh]\b([^>]*)>(.*?)(?=</t[dh]>|<t[dh]\b|$)", tr, re.S | re.I)
        rows.append([x for at, c in cells for x in [re.sub(r"[^\S%s]+" % BR, " ", re.sub(r"\s*<br\s*/?>\s*", BR, c, flags=re.I)).strip(" ").replace("|", "\\|")]
                     + [""] * (min(20, int(_attr(at, "colspan"))) - 1 if re.fullmatch(r"[1-9]\d?", _attr(at, "colspan")) else 0)])
    rows = [r for r in rows if r]
    if not rows:
        return m.group(0)
    n = max(map(len, rows))
    rows = ["| " + " | ".join(r + [""] * (n - len(r))) + " |" for r in rows]
    title = re.search(r"<caption\b[^>]*>(.*?)</caption>", m.group(1), re.S | re.I)
    return ("\n\n**%s**" % re.sub(r"\s+", " ", title.group(1)).strip() if title and title.group(1).strip() else "") + "\n\n" + "\n".join([rows[0], "|" + "---|" * n] + rows[1:]) + "\n\n"


def _wrap(m):
    """<b>Nota:</b>texto -> **Nota:** texto (sin el espacio, Markdown no cerraría la negrita)."""
    mark, inner = _MARK[m.group(1).lower()], m.group(2)
    core = inner.strip(" \t\n" + BR)
    if not core or "\n\n" in core or mark in core:
        return inner
    after = m.string[m.end():m.end() + 1]
    if BR in core:                                            # en cada renglón la suya: así la entiende también un documento
        return BR.join("%s%s%s" % (mark, x.strip(), mark) if x.strip() else "" for x in core.split(BR)) + (" " if inner[-1:].isspace() else "")
    return "%s%s%s%s%s" % (" " if inner[:1].isspace() else "", mark, core, mark,
                           " " if inner[-1:].isspace() or not core[-1].isalnum() and after.isalnum() else "")


def _prose(t, qt):
    """Un trozo de texto sin código."""
    if not qt:                                                # &amp; y &nbsp;: la ventana ya los entiende
        t = re.sub(r"&(?:[a-zA-Z]{2,8}|#\d{2,6}|#[xX][0-9a-fA-F]{2,5});", lambda m: html.unescape(m.group(0)).replace("|", "\\|").translate(_KEEP), t)
    t = re.sub(r"<!--(.*?)-->", lambda m: m.group(0) if _PAGE.match(m.group(0)) else "", t, flags=re.S)
    if qt:
        t = re.sub(r"(?<!\\)<(?=[!?][a-zA-Z])", r"\\<", t)        # «<!DOCTYPE html>», «<?php»: Qt se los come
    if not _TAG.search(t):
        return t.translate(_BACK)
    t = re.sub(r"(?<!\\)</([a-zA-Z][a-zA-Z0-9-]*)(?:\s[^<>]*|/)>", r"</\1>", t)      # «</b/>»
    t = re.sub(r"<table\b[^>]*>(.*?)</table>", _table, t, flags=re.S | re.I)
    t = re.sub(r"<a\s([^<>]*)>(.*?)</a>", lambda m: "[%s](%s)" % (m.group(2).strip(), _attr(m.group(1), "href"))
               if re.match(r"(?:https?|mailto):\S+$|[\w./#-]+$", _attr(m.group(1), "href")) and m.group(2).strip() else m.group(2), t, flags=re.S | re.I)
    t = re.sub(r"<img\s([^<>]*)>", lambda m: "![%s](%s)" % (_attr(m.group(1), "alt"), _attr(m.group(1), "src")) if _attr(m.group(1), "src") else "", t, flags=re.I)
    t = re.sub(r"<(?:code|kbd|samp|tt)(?:\s[^<>]*)?>([^<`\n]+)</(?:code|kbd|samp|tt)>", lambda m: "`%s`" % html.unescape(m.group(1)).translate(_KEEP), t, flags=re.I)
    for name, table in (("sup", _UP), ("sub", _DOWN)):
        t = re.sub(r"<%s>([^<\n]+)</%s>" % (name, name), lambda m: m.group(1).translate(table) if all(ord(c) in table for c in m.group(1)) else
                   m.group(0).translate(_KEEP) if qt and not re.search("[*_`\\[\ue000]", m.group(1)) else m.group(1), t, flags=re.I)      # (esa sí la entiende Qt)
    names, mates, opened = {}, set(), {}                      # mates: las que tienen su pareja («foto_<i>.png» o «Optional<S>», no)
    for m in _TAG.finditer(t):
        name = m.group(2).lower()
        names.setdefault(name, [0, 0])[bool(m.group(1))] += 1
        if not m.group(1):
            opened.setdefault(name, []).append(m)
        elif opened.get(name):
            first = opened[name].pop()
            if name != "s" or not (t[first.end():first.end() + 1].isspace() or t[m.start() - 1:m.start()].isspace()):      # («el token <s> marca el inicio y </s> el final»)
                mates |= {first.start(), m.start()}
    lists, out, pos = [], [], 0
    for m in _TAG.finditer(t):
        name, close = m.group(2).lower(), bool(m.group(1))
        a = t.rfind("\n", 0, m.start()) + 1
        b = t.find("\n", m.end())
        line = t[a:b if b >= 0 else len(t)]
        cell = line.lstrip().startswith("|")                  # dentro de una fila de tabla no cabe otra línea
        pair = m.start() in mates
        alone = not t[a:m.start()].strip() and not line[m.end() - a:].strip()
        new = None
        if name == "br":
            new = BR
        elif name in ("details", "summary") and (pair or alone or not t[b if b >= 0 else len(t):].strip() and not t[a:m.start()].strip()):      # (sin cerrar: aún está escribiendo)
            new = ("**" if pair else "") if name == "summary" else ""
            new = new if cell else "\n\n" + new if not close else new + "\n\n"
        elif name == "hr" and not close:
            new = "" if cell else "\n\n---\n\n"
        elif re.match(r"h[1-6]$", name) and pair:
            new = "" if cell else "\n\n" if close else "\n\n%s " % ("#" * int(name[1]))
        elif name == "li" and (pair or names[name][0] > 1):
            if close:
                new = ""
            elif cell:
                new = (BR if re.search(r"[^|\s]\s*$", "".join(out)[-3:] + t[pos:m.start()]) else "") + "• "
            else:
                n = lists[-1] if lists else None
                if n is not None:
                    lists[-1] = n + 1
                new = "\n%s%s\ue004" % ("   " * max(0, len(lists) - 1), "%d. " % n if n is not None else "- ")
        elif name in _BLOCK and (pair or alone):
            if name in ("ul", "ol"):
                if close:
                    lists[-1:] = []
                else:
                    lists.append(1 if name == "ol" else None)
            new = "" if cell or (name in ("ul", "ol") and len(lists) > (0 if close else 1)) else "\n\n"
        elif name in _PLAIN and (pair or name == "wbr"):
            new = ""
        elif name in ("sub", "sup") and pair:
            new = ""
        elif name in _MARK and pair:                          # las negritas, al final: pueden llevar otra etiqueta dentro
            new = m.group(0)
        if new is None:                                       # no da formato: es parte del texto
            new = "\\" + m.group(0) if qt else m.group(0).translate(_KEEP)
        out += [t[pos:m.start()], new]
        pos = m.end()
    out.append(t[pos:])
    t = "".join(out)
    for _ in range(4):                                        # <b><i>…</i></b>
        t = re.sub(r"(?<!\\)<(%s)(?:\s[^<>]*)?>((?:(?!</?(?:%s)\b)[\s\S])*?)</\1>" % ("|".join(_MARK), "|".join(_MARK)), _wrap, t, flags=re.I)
    t = re.sub(r"(?<!\\)</?(?:%s)(?:\s[^<>]*)?/?>" % "|".join(_MARK), "", t)
    t = re.sub("\ue004\\s*", "", t).translate(_BACK)           # (<li> con el texto en la línea de abajo)
    t = re.sub(r"[ \t]*%s[ \t]*(?:\n(?![ \t]*\n|[ \t]*$))?" % BR, BR, t)
    t = re.sub(r"%s+(?=\n[ \t]*\n|\s*$)" % BR, "", t)          # al final del párrafo no hace falta
    return re.sub(r"\n[ \t]*(?:\n[ \t]*){2,}", "\n\n", t)


def to_md(md, qt=False):
    """El Markdown sin etiquetas HTML. Con `qt`, para la ventana: las que no dan formato van escapadas, para que se lean."""
    if not md or "<" not in md and (qt or "&" not in md):
        return md
    out, text, fence, prev, item = [], [], "", "", False

    def flush():
        if not text:
            return
        t, kept = "\n".join(text), []
        text.clear()
        if "<" in t or not qt:
            t = _CODE.sub(lambda m: (kept.append(m.group(0)), "\ue000%d\ue001" % (len(kept) - 1))[1], t)
            t = re.sub("\ue000(\\d+)\ue001", lambda m: kept[int(m.group(1))], _prose(t, qt))
        out.append(t)
    for l in md.split("\n"):
        m = _FENCE.match(l)
        if fence:
            out.append(l)
            if m and m.group(1).startswith(fence) and not l[m.end():].strip():
                fence = ""
        elif m:
            flush()
            out.append(l)
            fence = m.group(1)
        elif re.match(r" {4}|\t", l) and l.strip() and not item and prev in ("", "código"):       # código por sangría
            flush()
            out.append(l)
            prev = "código"
            continue
        else:
            text.append(l)
            if l.strip():
                item = bool(_LIST.match(l)) or item and l[:1].isspace()
        prev = l.strip()
    flush()
    return "\n".join(out)
