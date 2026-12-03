"""Mandates of federal MPs in state-owned enterprises (SOEs): a structural measurement.

Inputs
  harvest/public/data/mandates.json       MP mandates (declared interest ties), joined by organization_id
  harvest/public/data/organizations.json  uid, legal_form
  harvest/public/data/politicians.json    party (used for aggregation only)
  measures/st_measures/data/soe_registry.json  curated SOE list, every row with a source_url

Matching is strictly UID first, exact normalised name second. Never fuzzy. A mandate is matched
through its organisation: the organisation's UID is looked up in the registry; only organisations
without a UID hit are compared by normalised name (casefold, punctuation to blank, whitespace
collapsed) against the registry name and its listed alternative names. A harvest organisation
name may carry several language variants separated by ";"; each variant is compared as a whole.
Mandates without an organisation record are compared by their own organisation_name in the same way.

Output (ADR-0008): aggregates only. No politician id, name or per-person count is produced; the
party table hides cells below MIN_CELL; matched organisations are not named because a single
mandate in a single named organisation would identify its holder.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from .envelope import REPO_ROOT, ClaimTested, Measurement

DATA = REPO_ROOT / "harvest" / "public" / "data"
REGISTRY = Path(__file__).resolve().parent / "data" / "soe_registry.json"
REPRO = "PYTHONPATH=measures python -m st_measures.cli --only soe_boards"
SOURCES = ["soe_registry", "lobbywatch", "fedlex"]
MIN_CELL = 5  # party cells below this are hidden

CATEGORIES = ("federal_enterprise", "cantonal_bank", "energy", "hospital", "transport", "insurance", "other")
PRESIDENCY = {"praesident", "vizepraesident", "präsident(in)"}
MANAGEMENT = {"geschaeftsfuehrend"}
MEMBER = {"mitglied"}
LEGAL_CLAIM = ("Unvereinbarkeitsregeln halten Bundesparlamentarier aus den Leitungsorganen "
               "staatsnaher Betriebe fern")
SECOND_CLAIM = ("Weil die Unvereinbarkeit nur den Bund erfasst, weichen Bundesparlamentarier in "
                "Leitungsämter kantonaler, kommunaler oder gemischter Betriebe aus")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w]+", " ", s.casefold())).strip()


def role_type(role: str | None) -> str:
    r = (role or "").strip().casefold()
    if r in PRESIDENCY:
        return "presidency"
    if r in MANAGEMENT:
        return "management"
    if r in MEMBER:
        return "member"
    return "other"


LEVELS = ("federal", "cantonal", "municipal", "mixed")
CANDIDATES = Path(__file__).resolve().parent / "data" / "soe_candidates.json"
CAND_STATUSES = ("confirmed_soe", "confirmed_not_soe", "excluded_not_enterprise", "unresolved")


def owner_level(row: dict[str, Any]) -> str:
    """Owner level is stated per registry row: federal, cantonal, municipal (Gemeinde) or mixed."""
    return row["owner_level"]


def candidate_coverage() -> dict[str, Any]:
    c = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    st = Counter(x["status"] for x in c)
    return {
        "candidates": len(c),
        **{s: st.get(s, 0) for s in CAND_STATUSES},
        "unresolved_not_researched": sum(1 for x in c if x["status"] == "unresolved" and x["reason"].startswith("Nicht recherchiert")),
        "unresolved_researched_without_proof": sum(1 for x in c if x["status"] == "unresolved" and x["reason"].startswith("Recherchiert")),
        "candidate_rule": ("Organisationen mit mindestens einem Mandat und Rechtsform Oeffentlich-rechtlich oder Staatlich, "
                           "oder Namensmuster Spital, Energie, Werk, Verkehr, Bahn, Bank, Versicherung u. ä.; "
                           "Mandate ohne Organisationseintrag nach Namen"),
    }


def load_registry() -> list[dict[str, Any]]:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def _name_index(reg: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    idx: dict[str, dict[str, Any]] = {}
    for r in reg:
        for n in [r["name"], *r.get("alt_names", [])]:
            idx.setdefault(norm(n), r)
    return idx


def match_name(name: str, idx: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """Exact normalised comparison of each ';'-separated variant of `name`. No fuzzy step."""
    for part in name.split(";"):
        hit = idx.get(norm(part))
        if hit and norm(part):
            return hit
    return None


def match_mandates(mandates, orgs, reg):
    """Return [(mandate, registry_row, method)] with method in {'uid', 'name'}."""
    by_uid = {r["uid"]: r for r in reg if r.get("uid")}
    idx = _name_index(reg)
    org = {o["id"]: o for o in orgs}
    cache: dict[str, tuple[dict[str, Any], str] | None] = {}
    out = []
    for m in mandates:
        oid = m.get("organization_id")
        o = org.get(oid)
        key = oid if o else f"name:{m.get('organization_name')}"
        if key not in cache:
            hit: tuple[dict[str, Any], str] | None = None
            if o is not None and o.get("uid") and o["uid"] in by_uid:
                hit = (by_uid[o["uid"]], "uid")
            else:
                nm = (o["name"] if o is not None else (m.get("organization_name") or ""))
                row = match_name(nm, idx) if nm else None
                if row:
                    hit = (row, "name")
            cache[key] = hit
        if cache[key]:
            out.append((m, cache[key][0], cache[key][1]))
    return out


def _share(a: int, b: int) -> float | None:
    return round(100 * a / b, 2) if b else None


def _table(rows: list[tuple[dict[str, Any], dict[str, Any], str]], keyf, keys) -> dict[str, int]:
    c = Counter(keyf(m, r) for m, r, _ in rows)
    return {k: c.get(k, 0) for k in keys}


def registry_summary(reg: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "rows": len(reg),
        "by_owner_level": {L: sum(1 for r in reg if owner_level(r) == L) for L in LEVELS},
        "by_category": {c: sum(1 for r in reg if r["category"] == c) for c in CATEGORIES},
        "cantonal_banks": sum(1 for r in reg if r["category"] == "cantonal_bank"),
        "rows_with_stated_share_pct": sum(1 for r in reg if r["ownership_share_pct"] is not None),
        "rows_with_uid": sum(1 for r in reg if r.get("uid")),
        "rows_without_source_url": sum(1 for r in reg if not r.get("source_url")),
    }


def run() -> list[Measurement]:
    reg = load_registry()
    orgs = json.loads((DATA / "organizations.json").read_text(encoding="utf-8"))
    mandates = json.loads((DATA / "mandates.json").read_text(encoding="utf-8"))
    pols = json.loads((DATA / "politicians.json").read_text(encoding="utf-8"))
    party_of = {p["id"]: p["party"] for p in pols}

    matched = match_mandates(mandates, orgs, reg)
    n_all = len(mandates)
    mps_all = {m["politician_id"] for m in mandates}
    mps_soe = {m["politician_id"] for m, _, _ in matched}
    n_soe = len(matched)

    org_ids_all = {m.get("organization_id") for m, _, _ in matched}
    methods = Counter(h for _, _, h in matched)
    staatlich = [o for o in orgs if o.get("legal_form") == "Staatlich"]
    staatlich_ids = {o["id"] for o in staatlich}
    staatlich_in_reg = len(staatlich_ids & org_ids_all)

    lvl = lambda m, r: owner_level(r)  # noqa: E731
    rol = lambda m, r: role_type(m["role_title"])  # noqa: E731
    by_cat = _table(matched, lambda m, r: r["category"], CATEGORIES)
    by_lvl = _table(matched, lvl, LEVELS)
    by_role = _table(matched, rol, ("presidency", "management", "member", "other"))
    cross = {L: {R: sum(1 for m, r, _ in matched if owner_level(r) == L and role_type(m["role_title"]) == R)
                 for R in ("presidency", "management", "member", "other")} for L in LEVELS}
    board_pres = {
        "presidency_or_management": by_role["presidency"] + by_role["management"],
        "member_or_other": by_role["member"] + by_role["other"],
    }

    # party aggregation: mandates and MPs per party, SOE mandates hidden below MIN_CELL
    party_mps = Counter(p["party"] for p in pols)
    party_mand = Counter(party_of.get(m["politician_id"], "unbekannt") for m in mandates)
    party_soe = Counter(party_of.get(m["politician_id"], "unbekannt") for m, _, _ in matched)
    party_rows = []
    for party in sorted(party_mps, key=lambda p: (-party_mps[p], p)):
        k = party_soe.get(party, 0)
        party_rows.append({"party": party, "mps_in_data": party_mps[party], "mandates": party_mand.get(party, 0),
                           "soe_mandates": k if k >= MIN_CELL else f"<{MIN_CELL}"})

    fed_lead = cross["federal"]["presidency"] + cross["federal"]["management"]
    fed_total = by_lvl["federal"]
    can_lead = sum(cross[L]["presidency"] + cross[L]["management"] for L in LEVELS if L != "federal")
    can_total = n_soe - fed_total

    if fed_lead > 0:
        v1 = "not supported"
        why1 = (f"{fed_lead} Bundesmandate in Präsidium oder Geschäftsführung widersprechen der Behauptung.")
    elif fed_total == 0:
        v1 = "supported"
        why1 = ("Keine Mandate in registrierten Betrieben des Bundes; die Behauptung wird nicht widerlegt. "
                "Das Register kennt aber nur offengelegte Mandate.")
    else:
        v1 = "inconclusive"
        why1 = (f"{fed_total} Mandat(e) in Betrieben des Bundes, keines in Präsidium oder Geschäftsführung. "
                "Die Rolle 'mitglied' des Registers trennt Verwaltungsrat und Geschäftsleitung nicht; "
                "ParlG Art. 14 lit. e erfasst nur geschäftsleitende Organe von Organisationen mit "
                "Verwaltungsaufgaben. Weder Bestätigung noch Widerlegung ist daraus ableitbar.")
    if can_lead == 0 and fed_lead == 0:
        v2 = "not supported"
        why2 = "Weder im Bund noch ausserhalb gibt es Mandate in Präsidium oder Geschäftsführung der erfassten Betriebe."
    else:
        v2 = "inconclusive"
        why2 = (f"{can_lead} Mandate in Präsidium oder Geschäftsführung ausserhalb des Bundes gegenüber {fed_lead} im Bund "
                f"({can_total} gegenüber {fed_total} Mandate insgesamt). Das zeigt Mandate in Betrieben, die Art. 14 ParlG "
                "nicht erfasst, aber kein Ausweichen: dafür fehlt der Vergleich vor und nach der Regel oder mit anderen Amtsträgern.")

    reg_sum = registry_summary(reg)
    m = Measurement(
        name="soe_boards",
        question=("Wie viele der Mandate von Bundesparlamentariern liegen in Betrieben, an denen Bund oder "
                  "Kanton die Mehrheit oder eine beherrschende Stellung halten, und wie verteilen sie sich "
                  "auf Kategorie, Staatsebene und Rolle?"),
        method=("Die kuratierte Liste staatsnaher Betriebe (jede Zeile mit Quelle) wird mit "
                "den Mandaten verbunden: zuerst über die UID der Organisation, danach über exakt gleichen "
                "normalisierten Namen. Kein unscharfer Abgleich. Ausgewiesen werden nur Summen nach "
                "Kategorie, Ebene, Rolle und Partei. Rolle: Präsidium (mit Vizepräsidium), "
                "Geschäftsführung, Mitglied, übrige. Referenz ist der "
                "Anteil aller Mandate und der Parlamentarier mit mindestens einem Mandat."),
        coverage={
            "mandates": n_all, "mps_in_politicians_file": len(pols), "mps_with_a_mandate": len(mps_all),
            "organizations": len(orgs), "organizations_legal_form_staatlich": len(staatlich),
            "mandates_without_organization_record": sum(1 for x in mandates
                                                       if x.get("organization_id") not in {o["id"] for o in orgs}),
            "registry": reg_sum,
            "candidates": candidate_coverage(),
            "matching": {
                "matched_mandates": n_soe, "matched_organizations": len(org_ids_all),
                "matched_organizations_by_uid": len({m.get("organization_id") for m, _, h in matched if h == "uid"}),
                "matched_organizations_by_name": len({m.get("organization_id") for m, _, h in matched if h == "name"}),
                "matched_mandates_by_uid": methods.get("uid", 0),
                "matched_mandates_by_name": methods.get("name", 0),
                "fuzzy_matches": 0,
                "staatlich_organizations_in_registry": staatlich_in_reg,
                "staatlich_organizations_not_in_registry": len(staatlich) - staatlich_in_reg,
            },
            "registry_note": ("Registry-UIDs stammen aus dem Organisationenverzeichnis und nur für Organisationen mit "
                              "identischem Namen; der UID-Weg ist deshalb vom Namensweg nicht unabhängig."),
        },
        results={
            "soe_mandates": n_soe,
            "mps_with_soe_mandate": len(mps_soe),
            "by_category": by_cat, "by_owner_level": by_lvl, "by_role_type": by_role,
            "owner_level_by_role_type": cross,
            "presidency_or_management_vs_other": board_pres,
            "by_party": party_rows, "party_min_cell": MIN_CELL,
            "legal_test": {
                "norm": "ParlG Art. 14 lit. e und f (SR 171.10)",
                "federal_soe_mandates": fed_total,
                "federal_in_presidency_or_management": fed_lead,
                "non_federal_soe_mandates": can_total,
                "non_federal_in_presidency_or_management": can_lead,
            },
        },
        base_rate={
            "claim_refuted_or_tested": LEGAL_CLAIM,
            "all_mandates": n_all,
            "soe_mandates": n_soe,
            "share_of_all_mandates_pct": _share(n_soe, n_all),
            "federal_share_of_all_mandates_pct": _share(fed_total, n_all),
            "non_federal_share_of_all_mandates_pct": _share(can_total, n_all),
            "mps_with_a_mandate": len(mps_all),
            "mps_with_soe_mandate": len(mps_soe),
            "share_of_mps_with_a_mandate_pct": _share(len(mps_soe), len(mps_all)),
            "presidency_or_management_share_of_all_mandates_pct": _share(
                sum(1 for x in mandates if role_type(x["role_title"]) in ("presidency", "management")), n_all),
            "presidency_or_management_share_of_soe_mandates_pct": _share(board_pres["presidency_or_management"], n_soe),
        },
        claims_tested=[
            ClaimTested(claim=LEGAL_CLAIM,
                        source=("ParlG Art. 14 lit. e: Mitglieder der geschäftsleitenden Organe, lit. f: Vertretende "
                                "des Bundes, jeweils bei Organisationen mit Verwaltungsaufgaben und beherrschender "
                                "Stellung des Bundes (fedlex.admin.ch/eli/cc/2003/510)"),
                        verdict=v1, why=why1),
            ClaimTested(claim=SECOND_CLAIM, source="hypothesis", verdict=v2, why=why2),
        ],
        caveats=[
            "Die Liste der Betriebe ist unvollständig: Bund und alle Kantonalbanken sind erfasst, übrige Betriebe "
            "nur, wo eine Quelle Mehrheit oder beherrschende Stellung belegt. Für die Kandidaten aus dem Mandats"
            "register ist der Stand unter coverage.candidates ausgewiesen; ein Teil bleibt ungeprüft oder ohne Beleg "
            "und fehlt in den Summen.",
            "Das Mandatsregister enthält nur offengelegte Mandate und führt viele Betriebe nicht als eigene "
            "Organisation; ein Fehlen im Register ist kein Beleg für ein Fehlen des Mandats.",
            "Die Rolle 'mitglied' trennt Verwaltungsrat, Geschäftsleitung und Beirat nicht. Art. 14 lit. e ParlG "
            "gilt nur für geschäftsleitende Organe von Organisationen mit Verwaltungsaufgaben; ob ein Betrieb "
            "solche Aufgaben hat, belegt die Liste nicht.",
            "Kantonale und kommunale Betriebe fallen nicht unter Art. 14 ParlG; für sie können eigene Regeln gelten, die "
            "hier nicht geprüft sind.",
            "Die Beteiligungshöhen stammen aus unterschiedlichen Stichtagen; Zeilen ohne Prozentsatz belegen "
            "die Trägerschaft durch Gesetz oder Eignerstrategie, nicht eine Quote.",
            "Zellen mit wenigen Mandaten sind Summen über Mandate, nicht über Personen; die Parteitabelle blendet "
            "Zellen unter dem Mindestwert aus.",
            "Registry-UIDs stammen aus dem Mandatsdatensatz selbst; der UID-Abgleich bestätigt daher nur die "
            "Namensgleichheit, er prüft sie nicht unabhängig.",
        ],
        sources=SOURCES, reproducibility=REPRO)
    return [m]
