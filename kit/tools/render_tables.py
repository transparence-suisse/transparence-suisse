"""Erzeugt die Kantonstabellen aus kit/oeffentlichkeitsprinzip.json (einzige Datenquelle).

    python kit/tools/render_tables.py

Schreibt kit/kantone.md (volle Tabelle) und ersetzt den Block zwischen den Markern
<!-- tabelle:start --> und <!-- tabelle:end --> in kit/README.md (Kurztabelle ohne Zahlen).
Die Zahlen (Nummern, Fristen) stehen nur in der JSON-Datei und in kantone.md.
"""
import json
import re
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
data = json.loads((KIT / "oeffentlichkeitsprinzip.json").read_text(encoding="utf-8"))


def cell(fld, na="nicht geprüft"):
    if fld is None or fld.get("wert") is None:
        return na
    w = fld["wert"]
    if isinstance(w, bool):
        return "ja" if w else "nein"
    return str(w).replace("|", "/")


def full():
    rows = [
        "| Kanton | Gesetz (Nummer, Text) | Gemeinden erfasst | Gebühren | Antwortfrist | Stelle für Eskalation |",
        "|---|---|---|---|---|---|",
    ]
    for k in data["kantone"]:
        g = k["gesetz"]
        st = "" if g["status"] == "in_kraft" else f" ({g['status'].replace('_', ' ')})"
        law = f"[{g['abkuerzung']}, {g['systematische_nummer']}]({g['text_url']}){st}"
        na_frist = "keine Frist im Text gefunden" if k["antwortfrist"]["status"] == "keine_regel_gefunden" else "nicht geprüft"
        b = k["beauftragte"]
        ofc = f"[{b['wert']}]({b['url']})" if b["wert"] else "keine im Gesetz vorgesehen"
        rows.append(
            f"| {k['kanton']} {k['name']} | {law} | {cell(k['gilt_fuer_gemeinden'], 'nicht geprüft')} | "
            f"{cell(k['gebuehren'], 'nicht geprüft')} | {cell(k['antwortfrist'], na_frist)} | {ofc} |"
        )
    return "\n".join(rows)


def short():
    rows = ["| Kanton | Gesetz | Gemeinden erfasst | Eskalationsstelle im Gesetz |", "|---|---|---|---|"]
    for k in data["kantone"]:
        g = k["gesetz"]
        st = "" if g["status"] == "in_kraft" else " (Inkraftsetzung offen)"
        ofc = "ja" if k["beauftragte"]["wert"] else "nein"
        gem = cell(k["gilt_fuer_gemeinden"], "nicht geprüft")
        # Keine Links: URLs enthalten Nummern, die der Prosa-Zahlen-Check bemängelt; Links stehen in kantone.md.
        rows.append(f"| {k['kanton']} | {g['abkuerzung']}{st} | {gem} | {ofc} |")
    return "\n".join(rows)


head = (
    "# Öffentlichkeitsprinzip nach Kanton\n\n"
    "Erzeugt aus der Datei `oeffentlichkeitsprinzip.json`. Stand: "
    f"{data['stand']}. «nicht geprüft» heisst: nicht verifiziert oder im Gesetzestext nicht geregelt; es wurde nichts geraten. "
    "Jedes Feld mit Quelle und Prüfstatus steht in der JSON-Datei. Das Kit ist keine Rechtsberatung; "
    "vor einem Gesuch den aktuellen Text im verlinkten Erlass prüfen.\n\n"
)
notes = "\n\n## Hinweise\n\n" + "\n".join(f"- {h}" for h in data["hinweise"]) + "\n"
(KIT / "kantone.md").write_text(head + full() + notes, encoding="utf-8")

readme = KIT / "README.md"
if readme.exists():
    text = readme.read_text(encoding="utf-8")
    block = "<!-- tabelle:start -->\n" + short() + "\n<!-- tabelle:end -->"
    new = re.sub(r"<!-- tabelle:start -->.*?<!-- tabelle:end -->", lambda m: block, text, flags=re.S)
    readme.write_text(new, encoding="utf-8")
print("ok")
