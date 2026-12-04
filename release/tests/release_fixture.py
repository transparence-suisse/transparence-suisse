"""Tiny repo + ledger fixtures for the release tests (no network, no real data)."""

from __future__ import annotations

import json
from pathlib import Path

from st_measures.envelope import ClaimTested, Measurement
from st_release import corrections as corr

PSEUDO = "individual:0123456789ab"
RETRACTION = {
    "id": "toy-claim", "claimed": "The toy register lists everybody", "retracted": "2026-01-02",
    "why_false": "It lists only those who declared; absence is not evidence of absence at all.",
    "forbid": ["lists everybody"],
}
DONATIONS = [
    {"register": "party_financing", "campaign_id": 1, "campaign": "2025", "actor": "Partei A",
     "form": "F1", "donor_type": "natural", "contribution": "monetary", "donor": PSEUDO,
     "place": "Bern", "value_chf": 100, "granted_on": "2025-01-02"},
    {"register": "party_financing", "campaign_id": 1, "campaign": "2025", "actor": "Partei A",
     "form": "F1", "donor_type": "legal", "contribution": "monetary", "donor": "Muster AG",
     "place": "Zug", "value_chf": 250, "granted_on": "2025-02-03"},
    {"register": "party_financing", "campaign_id": 2, "campaign": "2025", "actor": "Partei B",
     "form": "F2", "donor_type": "legal", "contribution": "monetary", "donor": "Beispiel GmbH",
     "place": "Chur", "value_chf": 300, "granted_on": "2025-03-04"},
]


def node(type_: str, label: str, attributes: dict | None = None) -> dict:
    return {"type": type_, "label": label, "lang": None, "source_key": None,
            "source_key_scheme": None, "attributes": attributes or {}}


def finance_obs(i: int, sha: str, **over) -> dict:
    d = DONATIONS[i]
    natural = d["donor_type"] == "natural"
    o = {
        "id": f"obs-{i:03d}", "source_id": "efk_political_finance",
        "document": {"source_id": "efk_political_finance", "uri": "harvest/public/data/finance_disclosures.json",
                     "retrieved_at": "2026-12-01T00:00:00Z", "content_sha256": sha,
                     "media_type": "application/json", "snapshot_uri": None,
                     "source_record_id": f"contribution/{i}"},
        "predicate": "CONTRIBUTED_TO",
        "subject": node("PSEUDONYMOUS_DONOR" if natural else "COMPANY", d["donor"],
                        {"pseudonymous": "true", "donor_type": "natural", "place": "Bern"} if natural
                        else {"donor_type": "legal", "place": d["place"]}),
        "object": node("PARTY", d["actor"], {"register": d["register"]}),
        "validity": {"valid_from": d["granted_on"], "valid_to": d["granted_on"]},
        "extraction_method": "api_structured", "confidence": 0.98, "mode": "observed",
        "raw": {"secret_payload": "x"},
        "attributes": {"amount_chf": str(d["value_chf"]), "date": d["granted_on"], "kind": d["register"],
                       "contribution": d["contribution"], "campaign": d["campaign"],
                       "campaign_id": str(d["campaign_id"]), "form": d["form"]},
        "retracts": None,
    }
    o.update(over)
    return o


def entity(i: int, sha: str) -> dict:
    d = DONATIONS[i]
    return {"id": f"ent-{i:03d}", "source_id": "efk_political_finance",
            "document": {"source_id": "efk_political_finance", "uri": "harvest/public/data/finance_disclosures.json",
                         "retrieved_at": "2026-12-01T00:00:00Z", "content_sha256": sha,
                         "media_type": "application/json", "snapshot_uri": None,
                         "source_record_id": f"donor/{d['donor']}"},
            "node": node("COMPANY", d["donor"]), "validity": {"valid_from": None, "valid_to": None},
            "extraction_method": "api_structured", "confidence": 0.98}


def make_repo(tmp: Path, *, extra_observations: list[dict] | None = None) -> dict:
    """Create a tiny fake repo under tmp. Returns paths."""
    import hashlib

    root = tmp / "repo"
    data = root / "harvest/public/data"
    data.mkdir(parents=True)
    fin = data / "finance_disclosures.json"
    fin.write_text(json.dumps({"donations": DONATIONS}), encoding="utf-8")
    sha = hashlib.sha256(fin.read_bytes()).hexdigest()
    (data / "politicians.json").write_text("[]", encoding="utf-8")
    (data / "leads.json").write_text("{}", encoding="utf-8")
    (data / "participation.json").write_text("{}", encoding="utf-8")
    (data / "datapackage.json").write_text(json.dumps({"resources": [
        {"path": "participation.json", "reproducible_from_published_data": False},
        {"path": "finance_disclosures.json", "reproducible_from_published_data": True}]}), encoding="utf-8")
    (root / "release/st_release").mkdir(parents=True)
    (root / "release/st_release/schemas.json").write_text(json.dumps({"resources": [{
        "name": "finance_disclosures", "path": "harvest/public/data/finance_disclosures.json", "records": "donations",
        "schema": {"fields": [{"name": k, "type": "any"} for k in dict.fromkeys(k for d in DONATIONS for k in d)]},
    }]}), encoding="utf-8")
    (root / "rules/st_rules").mkdir(parents=True)
    (root / "rules/st_rules/layers.json").write_text(json.dumps({"layers": {
        "finance_disclosures.json": "record", "politicians.json": "record",
        "participation.json": "record", "leads.json": "lead"}}), encoding="utf-8")
    (root / "harvest/scripts/data").mkdir(parents=True)
    (root / "harvest/scripts/data/retractions.json").write_text(
        json.dumps({"retractions": [RETRACTION]}), encoding="utf-8")
    (root / "docs/merge").mkdir(parents=True)
    (root / "docs/gaps").mkdir(parents=True)
    (root / "docs/merge/MERGE_PLAN.md").write_text(
        "# Plan\n\n## 4. Offen\n\nx\n\n## 5. Stand\n\nBekannte Grenzen: toy limit.\n", encoding="utf-8")
    (root / "docs/merge/audit_orgmatch.md").write_text(
        "# Audit\n\n## Method\n\nm\n\n## Result (n = 3)\n\nToy result.\n\n## Other\n\no\n", encoding="utf-8")
    (root / "docs/gaps/README.md").write_text("# Gaps\n", encoding="utf-8")
    (root / "docs/CORRECTIONS.md").write_text(corr.render([RETRACTION]), encoding="utf-8")
    (root / "LICENSE.md").write_text("# Licence\n\nToy licence text.\n", encoding="utf-8")

    build = root / "build"
    Measurement(
        name="m1", question="How many?", method="Count rows.", coverage={"rows": 3}, results={"n": 3},
        base_rate={"reference": "all rows"},
        claims_tested=[ClaimTested(claim="Rows are rare", source="hypothesis", verdict="not supported",
                                   why="There are three rows.")],
        caveats=["Toy data."], sources=["efk_political_finance"], reproducibility="python -m toy",
    ).write(build / "measures")
    obs = [finance_obs(i, sha) for i in range(3)] + (extra_observations or [])
    (build / "ledger.json").write_text(json.dumps({
        "version": "0.0.1", "entity_observations": [entity(1, sha), entity(2, sha)], "observations": obs}),
        encoding="utf-8")

    entries = [
        {"source": "build/measures/m1.json", "dest": "data/measures/m1.json", "origin": "build", "reason": "toy envelope"},
        {"source": "docs/gaps/README.md", "dest": "docs/gaps/README.md", "origin": "repo", "reason": "toy gaps"},
        {"source": "docs/CORRECTIONS.md", "dest": "docs/CORRECTIONS.md", "origin": "repo", "reason": "log"},
        {"source": "LICENSE.md", "dest": "LICENSE.md", "origin": "repo", "reason": "licence"},
        {"source": "harvest/public/data/finance_disclosures.json", "dest": "data/harvest/finance_disclosures.json",
         "origin": "repo", "reason": "toy record file"},
        {"dest": "data/ledger_public.json.gz", "origin": "generated", "generator": "ledger_public", "reason": "export"},
        {"dest": "COVERAGE.json", "origin": "generated", "generator": "coverage", "reason": "counts"},
        {"dest": "DATASHEET.md", "origin": "generated", "generator": "datasheet", "reason": "datasheet"},
        {"dest": "ACCURACY.md", "origin": "generated", "generator": "accuracy", "reason": "audit"},
    ]
    allow = tmp / "allowlist.json"
    allow.write_text(json.dumps({"version": 1, "entries": entries}), encoding="utf-8")
    return {"root": root, "build": build, "data": data, "allow": allow, "entries": entries, "sha": sha,
            "ledger": build / "ledger.json"}


CLEAN_GIT = lambda root: {"commit": "abc123", "dirty": False, "dirty_files": []}  # noqa: E731
DIRTY_GIT = lambda root: {"commit": "abc123", "dirty": True, "dirty_files": [" M x.py"]}  # noqa: E731
RULES_OK = lambda root, ledger: (0, "")  # noqa: E731
RULES_FAIL = lambda root, ledger: (1, "RULE x:1 boom")  # noqa: E731
