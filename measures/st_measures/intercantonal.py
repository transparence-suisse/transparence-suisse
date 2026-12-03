"""The intercantonal level: conferences of cantonal governments and directors.

Two measurements over a hand-curated inventory (data/intercantonal.json, every field with source URL
and checked_on, null with a reason where not verifiable):

  intercantonal_publication     what share of the conferences publish statutes, annual report, accounts,
                                decisions, minutes, consultation responses, a register of interests;
                                tested against the claim that this level is as transparent as the federal one.
  intercantonal_consultations   in how many of the parsed federal consultations does each conference appear
                                on the list of respondents (harvest/public/data/respondents.json), against
                                the base rate of all respondents and of the cantons.

Matching rule (docs/merge/link_tiers.md): exact normalised official name only. respondents.json carries no
UID, so the UID tier yields zero matches. Names that share only the abbreviation, or that the extractor cut
off, are NOT counted as matches; they are reported separately as an upper bound that is not published as a
result. No natural person appears anywhere in the data (secretariats are named as organisations).
"""

from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

from .envelope import REPO_ROOT, ClaimTested, Measurement

DATA = Path(__file__).resolve().parent / "data" / "intercantonal.json"
RESPONDENTS = REPO_ROOT / "harvest" / "public" / "data" / "respondents.json"
REPRO = "PYTHONPATH=measures python -m st_measures.cli --only intercantonal"
SOURCES = ["fedlex", "intercantonal_conferences"]  # consultations; conference websites

FIELDS = ["statutes", "annual_report", "finances", "decisions", "minutes", "consultation_responses",
          "interest_register", "access_principles"]
CANTONS = {"AG", "AI", "AR", "BE", "BL", "BS", "FR", "GE", "GL", "GR", "JU", "LU", "NE", "NW", "OW", "SG",
           "SH", "SO", "SZ", "TG", "TI", "UR", "VD", "VS", "ZG", "ZH"}
CONF_WORD = re.compile(r"konferenz|conf[eé]rence|conferenza", re.I)


def load() -> dict[str, Any]:
    return json.loads(DATA.read_text(encoding="utf-8"))


def norm(s: str) -> str:
    """Exact-match normal form: unify dashes, drop soft hyphens, collapse whitespace, casefold."""
    s = s.replace("­", "").replace("–", "-").replace("’", "'").replace("`", "'")
    return re.sub(r"\s+", " ", s).strip().casefold()


# --------------------------------------------------------------------------- publication

def publication_matrix(doc: dict[str, Any]) -> dict[str, Any]:
    confs = doc["conferences"]
    per_field: dict[str, Counter[str]] = {}
    for fld in FIELDS:
        c: Counter[str] = Counter()
        for conf in confs:
            v = conf["publishes"][fld]["value"]
            c["unverified" if v is None else v] += 1
        per_field[fld] = c
    n = len(confs)
    table = {}
    for fld, c in per_field.items():
        verified = n - c["unverified"]
        table[fld] = {
            "yes": c["yes"], "not_found": c["not_found"], "no_by_policy": c["no_by_policy"],
            "unverified": c["unverified"], "verified": verified,
            "share_yes_of_all": round(c["yes"] / n, 3),
            "share_yes_of_verified": round(c["yes"] / verified, 3) if verified else None,
        }
    per_conf = {}
    for conf in confs:
        vals = [conf["publishes"][f]["value"] for f in FIELDS]
        per_conf[conf["id"]] = {"yes": vals.count("yes"), "not_found": vals.count("not_found"),
                                "no_by_policy": vals.count("no_by_policy"), "unverified": vals.count(None),
                                "fields": len(vals)}
    legal = Counter(c["legal_form"]["value"] is not None for c in confs)
    return {"n_conferences": n, "per_field": table, "per_conference": per_conf,
            "legal_form_stated": legal[True], "legal_form_unverified": legal[False],
            "own_access_principles_found": per_field["access_principles"]["yes"]}


def concordat_summary(doc: dict[str, Any]) -> dict[str, Any]:
    """Counts over the listed instruments of the Interkantonale Rechtssammlung (data/intercantonal.json)."""
    c = doc["concordats"]
    agr = [x for x in c["listed"] if x["kind"] == "agreement"]
    chapters = Counter(x["chapter"] for x in agr)
    return {"agreements_in_collection": len(agr),
            "subordinate_texts_in_collection": sum(1 for x in c["listed"] if x["kind"] != "agreement"),
            "all_texts": len(c["listed"]),
            "with_responsible_conference_stated": sum(1 for x in agr if x["responsible_conference"]),
            "responsible_conference_not_stated": sum(1 for x in agr if not x["responsible_conference"]),
            "chapters": dict(sorted(chapters.items(), key=lambda kv: (-kv[1], kv[0]))),
            "source": c["source"]["name"], "count_basis": c["count_basis"],
            "list_complete": c["list_complete"], "list_complete_reason": c["list_complete_reason"],
            "fields_not_available": c["fields_not_available"], "checked_on": c["checked_on"]}


def publication_measurement(doc: dict[str, Any]) -> Measurement:
    mx = publication_matrix(doc)
    mx["concordats"] = concordat_summary(doc)
    n = mx["n_conferences"]
    ref = doc["federal_reference"]
    cl = doc["claims"]["publication"]
    sources_note = "; ".join(r["ref"] for r in ref["rules"])
    return Measurement(
        name="intercantonal_publication",
        question="Welche Dokumente veröffentlichen die interkantonalen Konferenzen (Statuten, Jahresbericht, "
                 "Rechnung, Beschlüsse, Protokolle, Vernehmlassungsantworten, Verzeichnis von Interessenbindungen)?",
        method="Pro Konferenz Abruf der eigenen Website und der verlinkten Statuten und Jahresberichte am "
               f"{doc['checked_on']}; jedes Feld mit Quelle und Prüfdatum, «nicht gefunden», wenn in den durchsuchten Seiten "
               "nichts steht (kein Beweis für Nichtexistenz), leer mit Grund wenn nicht prüfbar. Die Referenz ist "
               "eine Regel (kein Anteil): die Bundesverwaltung unterliegt dem Öffentlichkeitsgesetz.",
        coverage={"conferences_inventoried": n,
                  "further_conferences_named_only": len(doc["further_conferences"]["items"]),
                  "fields": FIELDS, "checked_on": doc["checked_on"],
                  "concordats_listed": len(doc["concordats"]["listed"]),
                  "agreements_in_collection": doc["concordats"]["count"],
                  "concordat_count_known": doc["concordats"]["count"] is not None,
                  "concordat_list_complete": doc["concordats"]["list_complete"]},
        results=mx,
        base_rate={"kind": "rule, not a share",
                   "reference": "Bundesebene: " + sources_note,
                   "federal_rules": ref["rules"], "open_question": ref["open_question"],
                   "refutes": cl["claim"]},
        claims_tested=[ClaimTested(
            claim=cl["claim"], source=cl["source"], verdict="inconclusive",
            why=("Der Bund hat eine Regel (Öffentlichkeitsgesetz, einklagbarer Zugang). Für die Konferenzen sind in "
                 "den Daten nur selbstgesetzte Grundsätze belegt, und nur bei einem Teil der Konferenzen geprüft; "
                 "ob ein kantonales Gesetz sie erfasst, ist offen. Weder 'gleich' noch 'ungleich' lässt sich aus "
                 "Veröffentlichungsanteilen allein ableiten, da der Bund keinen vergleichbaren Anteil hat."))],
        caveats=[f"Nur {n} Konferenzen mit Prüfung; die übrigen sind nur namentlich erfasst.",
                 "Der Eintrag «nicht gefunden» heisst: auf den durchsuchten Seiten nicht gefunden, nicht: nicht vorhanden.",
                 "Seiten hinter Anmeldung oder mit HTTP 403 (etwa edk.ch) wurden nicht gelesen.",
                 "Das Fehlen eines Verzeichnisses von Interessenbindungen sagt nichts über Interessenbindungen selbst.",
                 "Die Zahl der Vereinbarungen stammt aus der Interkantonalen Rechtssammlung (Intlex auf lexfind.ch) und zählt auch "
                 "zweiseitige Grenz-, Gegenrechts- und Verwaltungsvereinbarungen; sie ist keine Zahl der Konkordate im engen Sinn, "
                 "und die Sammlung ist nicht als vollständig zugesichert. Datum, Zahl der Vertragsparteien und zuständige Konferenz "
                 "sind in der Systematik nicht angegeben und nur bei vier Einträgen aus anderen Quellen gesetzt."],
        sources=SOURCES, reproducibility=REPRO)


# --------------------------------------------------------------------------- consultations

def _aliases(doc: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for c in doc["conferences"]:
        for key in ("name_de", "name_fr"):
            out[norm(c[key])] = c["id"]
    return out


def consultation_numbers(doc: dict[str, Any], respondents: dict[str, Any]) -> dict[str, Any]:
    per = respondents["per_consultation"]
    n_cons = len(per)
    alias = _aliases(doc)
    abbr = {norm(c["abbr"]): c["id"] for c in doc["conferences"]}
    exact: dict[str, set[int]] = {c["id"]: set() for c in doc["conferences"]}
    abbr_only: dict[str, set[int]] = {c["id"]: set() for c in doc["conferences"]}
    name_hits: Counter[str] = Counter()
    unmatched_variants: Counter[str] = Counter()
    by_name: dict[str, set[int]] = {}
    cant: dict[str, set[int]] = {}
    for i, p in enumerate(per):
        for r in p["names"]:
            nm = norm(r["name"])
            by_name.setdefault(nm, set()).add(i)
            if r.get("category") == "cantons" and (r.get("abbreviation") or "") in CANTONS:
                cant.setdefault(r["abbreviation"], set()).add(i)
            if nm in alias:
                exact[alias[nm]].add(i)
                name_hits[alias[nm]] += 1
            else:
                ab = norm(r.get("abbreviation") or "")
                if ab in abbr:
                    abbr_only[abbr[ab]].add(i)
                    unmatched_variants[f"{abbr[ab]}: {r['name']}"] += 1
                elif CONF_WORD.search(r["name"]):
                    unmatched_variants[f"(andere): {r['name']}"] += 1
    counts = sorted(len(v) for v in by_name.values())
    cant_counts = sorted(len(v) for v in cant.values())
    per_conf = {}
    for c in doc["conferences"]:
        k = c["id"]
        both = exact[k] | abbr_only[k]
        per_conf[k] = {"consultations_exact_name": len(exact[k]),
                       "share_exact_name": round(len(exact[k]) / n_cons, 3),
                       "consultations_abbreviation_variant_not_counted": len(abbr_only[k] - exact[k]),
                       "upper_bound_share_not_published": round(len(both) / n_cons, 3)}
    return {
        "consultations_parsed": n_cons,
        "match_methods": {"exact_normalised_name": sum(name_hits.values()), "uid": 0,
                          "uid_reason": "Das Verzeichnis der Eingaben enthält keine UID der Eingebenden",
                          "abbreviation_or_truncated_name_not_counted": sum(
                              v for k, v in unmatched_variants.items() if not k.startswith("(andere)")),
                          "other_conference_like_names_not_matched": sum(
                              v for k, v in unmatched_variants.items() if k.startswith("(andere)"))},
        "per_conference": per_conf,
        "conferences_with_at_least_one_exact_match": sum(1 for v in per_conf.values() if v["consultations_exact_name"]),
        "unmatched_variants": dict(sorted(unmatched_variants.items())),
        "base_rate": {
            "distinct_respondent_names": len(by_name),
            "median_consultations_per_name": statistics.median(counts),
            "share_of_names_in_one_consultation": round(sum(1 for c in counts if c == 1) / len(counts), 3),
            "cantons_identified": len(cant),
            "cantons_mean_consultations": round(statistics.mean(cant_counts), 1),
            "cantons_mean_share": round(statistics.mean(cant_counts) / n_cons, 3),
            "cantons_median_share": round(statistics.median(cant_counts) / n_cons, 3),
            "cantons_min_max_consultations": [cant_counts[0], cant_counts[-1]],
        },
        "invited_list_available": False,
    }


def consultation_measurement(doc: dict[str, Any], respondents: dict[str, Any]) -> Measurement:
    r = consultation_numbers(doc, respondents)
    b = r["base_rate"]
    cl = doc["claims"]["consultation"]
    return Measurement(
        name="intercantonal_consultations",
        question="In wie vielen der ausgewerteten Vernehmlassungen des Bundes erscheint jede Konferenz auf der "
                 "Liste der Eingebenden, verglichen mit allen Eingebenden und mit den Kantonen?",
        method="Pro Vernehmlassung (Ergebnisbericht mit Verzeichnis der Eingaben) wird jede "
               "Konferenz höchstens einmal gezählt, wenn der normalisierte Name dem amtlichen deutschen oder "
               "französischen Namen exakt gleicht. Abkürzungs- oder abgeschnittene Namen zählen nicht. Die Liste der "
               "Eingeladenen steht nicht in den Daten; Basisrate sind deshalb alle namentlich verzeichneten "
               "Eingebenden und die 26 Kantone.",
        coverage={"consultations_parsed": r["consultations_parsed"],
                  "reports_examined": respondents["coverage"]["reports_examined"],
                  "conferences_matched_by_name": len(doc["conferences"]),
                  "invited_list_available": False},
        results=r,
        base_rate={"kind": "share of parsed consultations", "distinct_respondent_names": b["distinct_respondent_names"],
                   "median_consultations_per_name": b["median_consultations_per_name"],
                   "share_of_names_in_one_consultation": b["share_of_names_in_one_consultation"],
                   "cantons_mean_share": b["cantons_mean_share"], "cantons_median_share": b["cantons_median_share"],
                   "refutes": cl["claim"]},
        claims_tested=[ClaimTested(
            claim=cl["claim"], source=cl["source"], verdict="inconclusive",
            why=("Bei exaktem Namen liegt der höchste Anteil einer Konferenz weit unter dem mittleren Anteil der "
                 "Kantone, und auch die Obergrenze mit Abkürzungsvarianten erreicht ihn nicht. Das Verzeichnis der "
                 "Eingaben schneidet Namen aber teils ab und kennt die Eingeladenen nicht; die Unterzählung lässt sich "
                 "mit exaktem Namensabgleich nicht beziffern. Ein Urteil über das Verhalten der Konferenzen trägt "
                 "das nicht."))],
        caveats=["Stichprobe: 73 geparste von 150 untersuchten Berichten; Berichte ohne Verzeichnis der Eingaben fehlen.",
                 "Namen sind vom Extraktor teils abgeschnitten (Zeilenumbruch); exakter Namensvergleich unterschätzt deshalb.",
                 "Eine Konferenz kann ihre Stellungnahme im Namen der Kantone abgeben oder die Kantone eigene; "
                 "die Zählung sagt nichts über den Einfluss.",
                 "Die Liste der Eingeladenen ist nicht in den Daten; die Basisrate bezieht sich auf Eingebende, nicht Eingeladene.",
                 "Die Kantone antworten aus Anspruch; viele Organisationen antworten nur einmal."],
        sources=SOURCES, reproducibility=REPRO)


def run() -> list[Measurement]:
    doc = load()
    respondents = json.loads(RESPONDENTS.read_text(encoding="utf-8"))
    return [publication_measurement(doc), consultation_measurement(doc, respondents)]
