"""Page-level wording and typography, applied to the text nodes of every built page (WP33).

The texts of the pages come from many sources (measure envelopes, the release documents, the translation
tables, the Gemeinde-Kit). This module fixes, in one place and for both languages, what a reader of the pages
must never see:

  * one term per concept (Beobachtungsregister, Messdatei, Freigabeliste, VPiB, Geschäftsleitung, ...),
  * internal words of the codebase in prose (coverage.candidates, Registry-UIDs, Rolle 'mitglied', ...),
  * ">=" in prose, a space before "%" that may break across a line,
  * French typography: narrow no-break space before : ; ? ! and » and after «, typographic apostrophe,
    French statute abbreviations (LParl, LMP, OMP, LCo, LTrans, LOGA, LDP, ORInt) and French words for the
    German terms of the procurement data.

Code spans, file paths in `<code>`, tags and attributes are not touched.
"""

from __future__ import annotations

import html
import re

NNBSP = " "
NBSP = " "

# (pattern, replacement) pairs per language; applied in order to the text of a node.
_DE: list[tuple[str, str]] = [
    (r"V-PIB", "VPiB"),
    (r"\bAllowlist-Release\b", "Release mit Freigabeliste"),
    (r"\b(?:Allowlist|allowlist|Positivliste)(?:en)?\b", "Freigabeliste"),
    (r"\bLedgers?\b", "Beobachtungsregister"),
    (r"\bMessumschläge\b|\bMesshüllen\b", "Messdateien"),
    (r"\bMessumschlag\b|\bMesshülle\b", "Messdatei"),
    (r"\bPassgebende[mnrs]?\b", "Ratsmitglied, das den Zutrittsausweis vergibt"),
    (r"\bRespondenten\b", "Teilnehmende"),
    (r"coverage\.candidates", "Abdeckungsangaben zu den Kandidaten"),
    (r"Registry-UIDs", "Registernummern (UID)"),
    (r"Rolle 'mitglied'", "Rolle «Mitglied»"),
    (r"\bGeschäftsführung\b", "Geschäftsleitung"),
    (r"Stufe fuzzy", "Stufe «unscharf»"),
    (r"Quellen-ID", "Quelle"),
    (r">=\s*", "mindestens "),
]
_FR: list[tuple[str, str]] = [
    (r"\bV-PIB\b|\bVPiB\b", "ORInt"),
    (r"\bParlG\b", "LParl"), (r"\bBöB\b", "LMP"), (r"\bVöB\b", "OMP"), (r"\bVlG\b", "LCo"),
    (r"\bBGÖ\b", "LTrans"), (r"\bRVOG\b", "LOGA"), (r"\bBPR\b", "LDP"),
    (r"«\s*Freihändiges Verfahren\s*»\s*\(gré à gré\)", "«procédure de gré à gré»"),
    (r"\s*\(freihändig\)", ""),
    (r"Freihändiges Verfahren|Freihändige Verfahren", "procédure de gré à gré"),
    (r"\bfreihändig\w*", "de gré à gré"),
    (r"\bStatusverlauf\b", "état d’avancement"),
    (r"\bLedgers?\b|\bledgers?\b", "registre d’observations"),
    (r"\benveloppes? de mesure\b", "fichier de mesure"),
    (r"\bparrains? de badge\b", "parlementaire qui délivre le badge"),
    (r"\bmembres? parrains?\b", "parlementaire qui délivre le badge"),
    (r"\b(?:allowlist|liste blanche|liste d[’']autorisation|liste positive|liste de diffusion autorisée)\b", "liste de publication"),
    (r"\bRespondenten\b", "participants"),
    (r"coverage\.candidates", "indications de couverture des candidats"),
    (r"Registry-UIDs?", "numéros de registre (IDE)"),
    (r"niveau fuzzy", "niveau « approximatif »"),
    (r"modèle «\s*Boden und Zonen\s*»", "modèle « Terrains et zones »"),
    (r">=\s*", "au moins "),
]
_COMPILED = {"de": [(re.compile(p), r) for p, r in _DE], "fr": [(re.compile(p), r) for p, r in _FR]}

_PCT = re.compile(r"(\d) %")
_MANDATE = re.compile(r"(\d[\d’]*) Mandat\(e\)")
_FR_APOS = re.compile(r"(?<=[A-Za-zÀ-ÿ])'(?=[A-Za-zÀ-ÿ])")
_FR_PUNCT = re.compile(r"(?<=[^\s\d/])[   ]?([;?!])(?=\s|$|[«»)])")
_FR_COLON = re.compile(r"(?<=[A-Za-zÀ-ÿ0-9)»’%.])[   ]?:(?=\s|$)")
_FR_OPEN = re.compile(r"«[   ]?")
_FR_CLOSE = re.compile(r"[   ]?»")


def _mandates(m: re.Match) -> str:
    n = m.group(1)
    return f"{n} Mandat" if n == "1" else f"{n} Mandate"


def polish_text(text: str, lang: str) -> str:
    for rx, rep in _COMPILED[lang]:
        text = rx.sub(rep, text)
    if lang == "de":
        text = _MANDATE.sub(_mandates, text)
    text = _PCT.sub(r"\1" + NBSP + "%", text)
    if lang == "fr":
        text = _FR_APOS.sub("’", text)
        text = _FR_PUNCT.sub(NNBSP + r"\1", text)
        text = _FR_COLON.sub(NNBSP + ":", text)
        text = _FR_OPEN.sub("«" + NNBSP, text)
        text = _FR_CLOSE.sub(NNBSP + "»", text)
    return text


def polish_html(body: str, lang: str) -> str:
    """polish_text on the text nodes of an HTML fragment (tags, attributes and code spans are left alone)."""
    parts = re.split(r"(<[^>]+>)", body)
    skip = 0
    for i, part in enumerate(parts):
        if part.startswith("<"):
            tag = re.match(r"</?([a-zA-Z0-9]+)", part)
            if tag and tag.group(1).lower() in ("code", "pre", "script", "style"):
                skip += -1 if part.startswith("</") else 1
                skip = max(skip, 0)
            continue
        if not skip and part.strip():
            parts[i] = html.escape(polish_text(html.unescape(part), lang), quote=False)
    return "".join(parts)


_HEADING = re.compile(r"<h([1-6])\b[^>]*>(?:(?!</h\1>).)*</h\1>", re.S)


def drop_empty_headings(body: str) -> str:
    """A heading that is followed directly by a heading of the same or a higher rank (or by the end of its
    container) has no content: it is omitted."""
    while True:
        out, last, changed = [], 0, False
        for m in _HEADING.finditer(body):
            rest = body[m.end():]
            nxt = re.match(r"\s*(?:<(/?)(h([1-6])|section|div|main|footer)\b)?", rest)
            empty = False
            if not rest.strip():
                empty = True
            elif nxt and nxt.group(2):
                if nxt.group(1) == "/" or nxt.group(2) in ("footer", "main"):
                    empty = True  # the container ends right after the heading
                elif nxt.group(3) and int(nxt.group(3)) <= int(m.group(1)):
                    empty = True
            if empty:
                out.append(body[last:m.start()])
                last = m.end()
                changed = True
        out.append(body[last:])
        body = "".join(out)
        if not changed:
            return body
