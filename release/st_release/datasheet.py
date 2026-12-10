"""DATASHEET.md and COVERAGE.json for a release bundle.

Every number printed in the datasheet is read from the COVERAGE dict (which is computed from the
public ledger and written next to it as COVERAGE.json), never typed in (rule 2). Source names and
licences come from ``sl_provenance.sources.SOURCES``. The known-gaps text states current facts in plain
language and quotes no planning document.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

def n(x: int) -> str:
    """An integer with the Swiss thousands separator (the documents are rendered into German and French)."""
    return f"{x:,}".replace(",", "\u2019")


REPO = "https://github.com/transparence-suisse/transparence-suisse"
REPORT_PUBLIC = f"{REPO}/issues"
REPORT_PRIVATE = f"{REPO}/security/advisories/new"


def extract_section(md: str, heading_prefix: str) -> str:
    """Text of the first '## ' section whose heading starts with ``heading_prefix`` (heading included)."""
    out: list[str] = []
    on = False
    for line in md.splitlines():
        if line.startswith("## "):
            if on:
                break
            on = line[3:].startswith(heading_prefix)
        if on:
            out.append(line)
    return "\n".join(out).strip()


def known_limits(section: str) -> str:
    """The 'Bekannte Grenzen' block of a plan section, without its heading, status line and next-packages line
    (those go stale; the limits themselves are what a reader of the datasheet needs)."""
    out: list[str] = []
    on = False
    for line in section.splitlines():
        if line.startswith("Bekannte Grenzen"):
            on = True
        elif line.startswith("Nächste Pakete") or line.startswith("Erledigt und"):
            on = False
        if on and line.strip():
            out.append(line)
    return "\n".join(out)


def build_coverage(public_ledger: dict, *, version: str, generated_at: str, git_commit: str,
                   dirty: bool, measures: list[dict], shipped_files: list[str],
                   export_stats: dict, accuracy: dict | None) -> dict:
    obs = public_ledger["observations"]
    ents = public_ledger["entity_observations"]
    per: dict[str, dict[str, Any]] = {}

    def slot(sid: str) -> dict[str, Any]:
        return per.setdefault(sid, {
            "observations": 0, "entity_observations": 0,
            "predicates": Counter(), "node_types": Counter(),
            "documents": {}, "retrieved_at": [],
        })

    for o in obs:
        s = slot(o["source_id"])
        s["observations"] += 1
        s["predicates"][o["predicate"]] += 1
        d = o["document"]
        s["documents"][d["uri"]] = d.get("content_sha256")
        s["retrieved_at"].append(d.get("retrieved_at") or "")
    for e in ents:
        s = slot(e["source_id"])
        s["entity_observations"] += 1
        s["node_types"][e["node"]["type"]] += 1
        d = e["document"]
        s["documents"][d["uri"]] = d.get("content_sha256")
        s["retrieved_at"].append(d.get("retrieved_at") or "")
    by_source = {}
    for sid in sorted(per):
        s = per[sid]
        ra = sorted(x for x in s["retrieved_at"] if x)
        by_source[sid] = {
            "observations": s["observations"],
            "entity_observations": s["entity_observations"],
            "predicates": dict(sorted(s["predicates"].items())),
            "node_types": dict(sorted(s["node_types"].items())),
            "documents": [{"uri": u, "content_sha256": h} for u, h in sorted(s["documents"].items())],
            "retrieved_at_min": ra[0] if ra else None,
            "retrieved_at_max": ra[-1] if ra else None,
        }
    return {
        "schema": "coverage@1",
        "version": version,
        "generated_at": generated_at,
        "git_commit": git_commit,
        "dirty": dirty,
        "ledger": {
            "observations": len(obs),
            "entity_observations": len(ents),
            "by_source": by_source,
        },
        "export": export_stats,
        "measures": [
            {"name": m["name"], "schema": m.get("schema"), "sources": m.get("sources", []),
             "generated_at": m.get("generated_at"), "claims_tested": len(m.get("claims_tested", []))}
            for m in measures
        ],
        "files_shipped": len(shipped_files),
        "accuracy": accuracy,
        "absence_note": "Absence of a record in this bundle means absence from the ingested files, "
                        "not absence from the world. Registers are self-declared or partial.",
    }


def render_datasheet(cov: dict, sources: dict[str, Any], allowlist_entries: list[dict]) -> str:
    L = cov["ledger"]
    acc = cov.get("accuracy") or {}
    out: list[str] = []
    w = out.append
    w(f"# Datasheet: Swiss transparency release {cov['version']}")
    w("")
    w(f"Built from commit `{cov['git_commit']}` at {cov['generated_at']}"
      + (" (working tree was dirty: development build, not for publication)." if cov["dirty"] else "."))
    w("")
    w("## What is in this bundle")
    w("")
    w("- `data/ledger_public.json.gz`: the observation ledger, public export. "
      f"{n(L['observations'])} observations and {n(L['entity_observations'])} entity observations. "
      "Each observation keeps its provenance (source id, document URI, content hash, retrieval time, "
      "source record id) and drops the raw source payload.")
    w(f"- `data/measures/*.json`: {len(cov['measures'])} measurement envelopes. Each states its question, "
      "method, coverage, base rate, the claim it tests, caveats and the command that reproduces it.")
    w("- `data/harvest/*.json`: record-layer data files from the harvest, one per allowlisted entry "
      "(reasons in the allowlist section below).")
    w("- `docs/gaps/README.md`: register gaps layer. `docs/CORRECTIONS.md`: public correction log.")
    w("- `COVERAGE.json` (machine-readable counts), `ACCURACY.md` (sampled accuracy audit), "
      "`MANIFEST.json` (sha256 of every file).")
    w("")
    w("Nothing outside the allowlist ships. Raw caches, the local database (`db/`), credentials and "
      "the full unredacted ledger are never part of a release.")
    w("")
    w("## What is not in this bundle")
    w("")
    w("- Leads and retired layers (exploratory and withdrawn analysis layers; none is published).")
    w("- Cross-source organisation links that are only approximate matches (none are published; see known limits).")
    w(f"- Observations dropped from the ledger export because they carried a fuzzy link marker: "
      f"{n(cov['export']['dropped_fuzzy_observations'])} observations, "
      f"{cov['export']['dropped_fuzzy_entities']} entity observations.")
    w("- Names of natural-person donors: replaced by the pseudonym `individual:<12 hex>`, which this project "
      "derives from a hash of the name. It keeps the names out of these files but does not make the donors "
      "anonymous: the Federal Audit Office publishes the names, and place, date and amount identify each entry "
      f"there ({n(cov['export']['pseudonymised_nodes'])} distinct pseudonymous donors, "
      f"mentioned {n(cov['export']['pseudonymised_node_mentions'])} times across the exported observations).")
    w("- Scores, ranks or ratings of natural persons. None exist in this data.")
    w("")
    w("## Sources, licences and coverage")
    w("")
    w("| source | tier | licence | observations | entity obs. | retrieved |")
    w("|---|---|---|---|---|---|")
    for sid, s in L["by_source"].items():
        src = sources.get(sid)
        tier = src.tier.value if src else ""
        lic = src.license if src else "unknown"
        rng = (s["retrieved_at_min"] or "")[:10]
        if s["retrieved_at_max"] and (s["retrieved_at_max"] or "")[:10] != rng:
            rng += f" to {(s['retrieved_at_max'] or '')[:10]}"
        w(f"| {sid} | {tier} | {lic} | {n(s['observations'])} | {n(s['entity_observations'])} | {rng} |")
    w("")
    w("Per-source predicates, node types and the cited files with their content hashes are in `COVERAGE.json`.")
    w("")
    w("## Measurements")
    w("")
    for m in cov["measures"]:
        w(f"- `{m['name']}` ({m['schema']}): sources {', '.join(m['sources']) or 'none'}; "
          f"{m['claims_tested']} claim(s) tested.")
    w("")
    w("## Accuracy")
    w("")
    if acc:
        w(f"A seeded sample of {n(acc['n_sampled'])} public-ledger observations was re-checked against the "
          f"harvested record each cites: {n(acc['match'])} of {n(acc['checked'])} agree; exact 95% lower bound "
          f"{100 * acc['cp_lower_95']:.2f}%. Method, strata and failures: `ACCURACY.md`.")
    else:
        w("No accuracy audit was run for this build.")
    w("")
    w("## Known gaps and limits")
    w("")
    w("- Organisations across sources: the same organisation can be written differently in different "
      "registers. A precision audit of automatic matching across sources did not establish the accuracy "
      "required for publication, so no cross-source organisation links are published. Every organisation "
      "appears as each source states it.")
    w("- Earlier holders of building passes: the data holds person numbers but not the names of former "
      "members of parliament, so most historical pass observations cannot be tied to a person and stay "
      "without a key.")
    w("- Federal contracts: suppliers carry no company identification number (UID), so supplier names are "
      "matched by their written form only. Where a supplier is a natural person or cannot be recognised as a "
      "legal entity, the contract carries no supplier name; the measurements give the number and share of "
      "such contracts.")
    w("")
    w("General limits:")
    w("")
    w("- Registers are self-declared (parliamentary interests) or partial (procurement below thresholds, "
      "cantonal registers). A missing tie is not evidence that no tie exists.")
    w("- A record states what a register says; it does not state wrongdoing. Measurements describe "
      "structure and name the claim they test (rule 5).")
    w("- Source-level confidence priors follow the source tier; they are not a probability that a "
      "record is true.")
    w("")
    w("## Ethics rules")
    w("")
    w("1. No scoring or ranking of persons; persons are named only on facts two registers state outright.")
    w("2. Every published number comes from a data file in this bundle.")
    w("3. Retracted sentences are forbidden; the retraction ledger is enforced before release.")
    w("4. Release is allowlist-only. Raw data and the local database never ship.")
    w("5. Every base rate names the claim it refutes.")
    w("6. Natural-person donors appear only under a pseudonym derived from the name; the source publishes the names.")
    w("")
    w("## Allowlist (what may ship, and why)")
    w("")
    for e in allowlist_entries:
        w(f"- `{e['dest']}`: {e['reason']}")
    w("")
    w("## Reporting an error")
    w("")
    w(f"Send the record (file and `source_record_id`, or the observation id from the ledger) and what the "
      f"source says instead as an issue at {REPORT_PUBLIC}. Confirmed errors are corrected in the next "
      "release and listed in `docs/CORRECTIONS.md` with the date and the reason. A person or organisation "
      "named in the data may ask for a record to be checked against its source at any time. Anything that "
      f"concerns a natural person, and any security problem, goes to the private report form at {REPORT_PRIVATE}, "
      "not to a public issue.")
    w("")
    return "\n".join(out)
