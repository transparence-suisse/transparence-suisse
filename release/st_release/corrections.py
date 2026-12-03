"""Public correction log (glasshouse pattern C10): docs/CORRECTIONS.md.

    python -m st_release.corrections --write docs/CORRECTIONS.md   # regenerate the seeded log
    python -m st_release.corrections --check docs/CORRECTIONS.md   # every retraction id is listed

The log is seeded from two places: the harvest retraction ledger
(`harvest/scripts/data/retractions.json`, never copied: read at generation time) and the
corrections made while merging the projects (`MERGE_CORRECTIONS` below). Later corrections are
appended by hand to the `## Corrections after this release` section, which `--write` preserves.

Lines that quote a retracted claim carry the opt-out marker the retraction rule understands
(`st-rules: quotes-retraction`): the claim is quoted only to refute it.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RETRACTIONS = "harvest/scripts/data/retractions.json"
MARKER = "<!-- st-rules: quotes-retraction -->"
APPENDED = "## Corrections after this release"

# Corrections made while merging the two projects (2026-12-01). Facts from the merge commits
# of the merge. `quotes` marks entries whose text quotes a retracted or
# drifting sentence (they get the marker).
MERGE_CORRECTIONS: list[dict] = [
    {
        "id": "wp7-person-influence-scores-removed",
        "date": "2026-12-01",
        "what": "Per-person influence fields were removed from the published data: the impact, impact "
                "rank and lobby influence figures on person-linked records, the influence score per "
                "person, and the party loyalty score.",
        "why": "The project does not score or rank individuals. The fields combined third-party "
               "ratings under our own weights, which is a score. The share of a member's votes cast "
               "with their group was first kept as a descriptive figure with its denominator; that "
               "decision was reversed later (see the corrections after this release). Lobbywatch's "
               "organisation-level rating may appear only on organisations, labelled as a third-party field.",
        "where": "harvest/public/data/mandates.json, organizations.json, politicians.json; "
                 "harvest/scripts/build_local_data.mjs; harvest/scripts/lib/metrics.mjs",
        "quotes": False,
    },
    {
        "id": "wp7-readme-parliamentary-groups-count",
        "date": "2026-12-01",
        "what": "README said 132 parliamentary groups; the data holds 139 (132 subject groups and 7 "
                "bilateral groups). Corrected to state both.",
        "why": "The number had drifted from the published data on parliamentary groups.",
        "where": "harvest/README.md",
        "quotes": False,
    },
    {
        "id": "wp7-readme-unmentioned-respondents",
        "date": "2026-12-01",
        "what": "README stated that 44.5% of consultation submissions are never mentioned outside the "
                "list of names. Replaced by 51.6% of respondents appearing only in a result report's "
                "list of names (48.4% discussed), on 1’595 comparable respondent slots, cantons excluded.",
        "why": "The earlier figure used a different denominator than the measurement now published; "
               "the corrected sentence names its denominator.",
        "where": "harvest/README.md",
        "quotes": False,
    },
    {
        "id": "wp7-readme-committee-density-headline",
        "date": "2026-12-01",
        "what": "README headline that business handled this term goes to a committee a median 1.57 times "
                "denser in paid ties to its own subject than the chamber was removed.",
        "why": "The ratio is a per-sector median and was presented as one headline figure. The README now "
               "points to the pipeline page where it is reported per sector.",
        "where": "harvest/README.md",
        "quotes": False,
    },
    {
        "id": "wp7-readme-benchmark-fraction",
        "date": "2026-12-01",
        "what": "README claimed the capabilities re-found eleven of fifteen documented cases and that two "
                "techniques are invisible to every Swiss watchdog. Replaced by: re-finding by name is "
                "defined for the 7 Swiss cases that name an organisation, 4 of those are re-found, and the "
                "other 8 entries are reported separately and not folded into one fraction.",
        "why": "The single fraction mixed cases it could not be defined for. The retraction ledger "
               "already forbids the earlier wording.",
        "where": "harvest/README.md",
        "quotes": True,
    },
    {
        "id": "wp7-readme-retraction-quotes-marked",
        "date": "2026-12-01",
        "what": "README lines that quote retracted sentences in order to refute them were marked with the "
                "rule opt-out marker, and the retired observatory workflow was removed.",
        "why": "The publication rules scan README prose against the retraction ledger; a quoted "
               "refutation must be marked, otherwise it reads as a reintroduction.",
        "where": "harvest/README.md; harvest/.github/workflows/observatory.yml (removed)",
        "quotes": True,
    },
]


def load_retractions(root: Path = REPO) -> list[dict]:
    return json.loads((root / RETRACTIONS).read_text(encoding="utf-8"))["retractions"]


def _mark(line: str, quotes: bool) -> str:
    return f"{line} {MARKER}" if quotes else line


def preserved_tail(existing: str | None) -> str:
    """The hand-written section after `## Corrections after this release`, if any."""
    if not existing or APPENDED not in existing:
        return ""
    return existing.split(APPENDED, 1)[1].strip("\n")


def render(retractions: list[dict], existing: str | None = None) -> str:
    L: list[str] = []
    w = L.append
    w("# Corrections")
    w("")
    w("Every claim this project has published and then retracted, and every correction made to the "
      "published data or prose, with the date and the reason. Corrections are never silent: a "
      "correction that changes a number or a sentence appears here. To report an error, see "
      "the Datasheet in each release bundle.")
    w("")
    w("A retracted sentence is forbidden in published text; the publication rules fail the release "
      "if one reappears. The copy of this log in the release bundle quotes retracted sentences only to refute them; "
      "the web pages show a placeholder instead.")
    w("")
    w("## Retractions (from the retraction ledger)")
    w("")
    w("These entries come from the project's retraction ledger, which the publication rules check before every release.")
    w("")
    for r in sorted(retractions, key=lambda x: (x["retracted"], x["id"])):
        w(f"### {r['id']}")
        w("")
        w(_mark(f"- Retracted: {r['retracted']}", False))
        w(_mark(f"- Claimed: {r['claimed']}", True))
        w(_mark(f"- Why it is false: {r['why_false']}", True))
        if r.get("reintroduced_as"):
            w(_mark(f"- Reintroduced as: {r['reintroduced_as']}", True))
        w("")
    w("## Corrections made in the merge (2026-12-01)")
    w("")
    w("These corrections were made while the two predecessor projects were merged into this one.")
    w("")
    for c in MERGE_CORRECTIONS:
        w(f"### {c['id']}")
        w("")
        w(_mark(f"- Date: {c['date']}", False))
        w(_mark(f"- What: {c['what']}", c["quotes"]))
        w(_mark(f"- Why: {c['why']}", c["quotes"]))
        w(_mark(f"- Where: {c['where']}", False))
        w("")
    w(APPENDED)
    tail = preserved_tail(existing)
    w("")
    w(tail if tail else "None yet. Add entries as `### id`, then date, what, why, where.")
    w("")
    return "\n".join(L)


def check(text: str, retractions: list[dict]) -> list[str]:
    """Every retraction id must be listed, with its date."""
    problems = []
    for r in retractions:
        if f"### {r['id']}" not in text:
            problems.append(f"retraction {r['id']} missing from the correction log")
        elif f"Retracted: {r['retracted']}" not in text:
            problems.append(f"retraction {r['id']}: date {r['retracted']} missing")
    ids = re.findall(r"^### (\S+)", text, re.M)
    dup = {i for i in ids if ids.count(i) > 1}
    problems += [f"duplicate entry {i}" for i in sorted(dup)]
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="st_release.corrections")
    ap.add_argument("--root", type=Path, default=REPO)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", type=Path)
    g.add_argument("--check", type=Path)
    args = ap.parse_args(argv)
    ret = load_retractions(args.root)
    if args.write:
        existing = args.write.read_text(encoding="utf-8") if args.write.is_file() else None
        args.write.write_text(render(ret, existing), encoding="utf-8")
        print(f"wrote {args.write} ({len(ret)} retractions, {len(MERGE_CORRECTIONS)} merge corrections)")
        return 0
    problems = check(args.check.read_text(encoding="utf-8"), ret)
    for p in problems:
        print(p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
