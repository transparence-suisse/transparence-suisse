"""Small Markdown to HTML converter (stdlib only) for the bundle's own documents.

Handles what DATASHEET.md, ACCURACY.md, CORRECTIONS.md and the kit documents use: headings, paragraphs,
bullet and numbered lists (nested by indent), pipe tables, fenced code, block quotes, rules, and the inline
forms code, bold, italic, link. Everything is HTML-escaped first. Relative links are not kept as links
(the bundle's files are not published one by one); only http(s) and mailto links stay.
"""

from __future__ import annotations

import html
import re

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_LIST = re.compile(r"^(\s*)([-*]|\d+[.)])\s+(.*)$")
_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_NUMCELL = re.compile(r"^[\d’'.,%\s+\-–]+$")


def slug(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", s.lower())
    return re.sub(r"[\s_]+", "-", s).strip("-")


def inline(s: str) -> str:
    # NUL marks the code placeholders below; one in the input would crash or duplicate them (and is not HTML)
    s = _COMMENT.sub("", s.replace("\x00", ""))
    codes: list[str] = []

    def stash(m: re.Match) -> str:
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    s = re.sub(r"`([^`]+)`", stash, s)
    s = html.escape(s, quote=False)

    def link(m: re.Match) -> str:
        text, url = m.group(1), html.unescape(m.group(2)).strip()
        if re.match(r"(https?://|mailto:)", url):
            return f'<a href="{html.escape(url)}" rel="noopener">{text}</a>'
        return text

    s = re.sub(r"\[([^\]]+)\]\(((?:[^()\s]|\([^()\s]*\))+)\)", link, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", s)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], s).strip()


def _cells(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", line)]


def _table(rows: list[str], table_label: str) -> str:
    head = _cells(rows[0])
    body = [_cells(r) for r in rows[2:]]
    out = [f'<div class="scroll" role="region" tabindex="0" aria-label="{html.escape(table_label.replace(chr(0), ''))}"><table><thead><tr>']
    for h in head:
        out.append(f"<th scope=\"col\">{inline(h)}</th>")
    out.append("</tr></thead><tbody>")
    for r in body:
        out.append("<tr>")
        for c in r:
            cls = ' class="num"' if _NUMCELL.match(c) and c else ""
            out.append(f"<td{cls}>{inline(c)}</td>")
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def _list(items: list[tuple[int, str, str]]) -> str:
    """items: (indent, marker, text). Builds nested lists by indent."""
    out: list[str] = []
    stack: list[tuple[int, str]] = []
    for indent, marker, text in items:
        tag = "ol" if marker[0].isdigit() else "ul"
        while stack and indent < stack[-1][0]:
            out.append(f"</li></{stack.pop()[1]}>")
        if stack and indent == stack[-1][0]:
            out.append("</li>")
        elif not stack or indent > stack[-1][0]:
            out.append(f"<{tag}>")
            stack.append((indent, tag))
        out.append(f"<li>{inline(text)}")
    while stack:
        out.append(f"</li></{stack.pop()[1]}>")
    return "".join(out)


def render(text: str, h_shift: int = 1, table_label: str = "Table", omit=None, id_prefix: str = "",
           omitted: str = "[…]", omitted_lang: str | None = None, _seen: set[str] | None = None) -> str:
    """`omit(line) -> bool` drops a line (used for retracted sentences). Heading ids are `id_prefix` + slug and
    unique within the page part (a repeated heading gets -2, -3, ...), so two documents never clash."""
    seen = _seen if _seen is not None else set()
    text = _COMMENT.sub("", text.replace("\x00", ""))
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    para: list[str] = []

    def flush() -> None:
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    while i < len(lines):
        ln = lines[i]
        if omit and omit(ln):
            flush()
            lang_attr = f' lang="{omitted_lang}"' if omitted_lang else ""
            out.append(f'<p class="muted"><em{lang_attr}>{html.escape(omitted)}</em></p>')
            i += 1
            continue
        if ln.strip().startswith("```"):
            flush()
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(buf))}</code></pre>")
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", ln)
        if m:
            flush()
            lvl = min(6, len(m.group(1)) + h_shift)
            base = id_prefix + slug(m.group(2))
            hid, n = base, 1
            while hid in seen:
                n += 1
                hid = f"{base}-{n}"
            seen.add(hid)
            out.append(f'<h{lvl} id="{hid}">{inline(m.group(2))}</h{lvl}>')
            i += 1
            continue
        if ln.strip().startswith("|") and i + 1 < len(lines) and _SEP.match(lines[i + 1]):
            flush()
            rows = [ln, lines[i + 1]]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|") and not (omit and omit(lines[i])):
                rows.append(lines[i])
                i += 1
            out.append(_table(rows, table_label))
            continue
        if _LIST.match(ln):
            flush()
            items: list[tuple[int, str, str]] = []
            while i < len(lines):
                lm = _LIST.match(lines[i])
                if lm and not (omit and omit(lines[i])):
                    items.append((len(lm.group(1).expandtabs(2)), lm.group(2), lm.group(3)))
                    i += 1
                elif lines[i].startswith("  ") and lines[i].strip() and items and not lm \
                        and not (omit and omit(lines[i])):
                    ind, mk, tx = items[-1]
                    items[-1] = (ind, mk, tx + " " + lines[i].strip())
                    i += 1
                else:
                    break
            out.append(_list(items))
            continue
        if ln.startswith(">"):
            flush()
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                if not (omit and omit(lines[i])):
                    buf.append(lines[i].lstrip(">").strip())
                i += 1
            inner = render("\n".join(buf), h_shift=h_shift, table_label=table_label, id_prefix=id_prefix, _seen=seen)
            out.append(f"<blockquote>{inner}</blockquote>")
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", ln):
            flush()
            out.append("<hr>")
            i += 1
            continue
        if not ln.strip():
            flush()
            i += 1
            continue
        para.append(ln.strip())
        i += 1
    flush()
    return "\n".join(out)
