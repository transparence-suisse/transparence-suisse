"""Precision audit for cross-source organisation clusters, using the commercial register as oracle.

    python -m st_release.audit_orgmatch --n 200 --seed 20261201

Steps: (1) resolve the merged ledger as ``core/scripts/resolve_merged.py`` does (improved mode),
(2) draw a seeded, stratified sample of org clusters that link >= 2 sources, (3) look every distinct
member label up by exact legal name (case-insensitive, whitespace-normalised) in LINDAS/Zefix,
(4) classify each cluster, (5) report precision with an exact Clopper-Pearson interval.

The oracle only covers organisations that are in the commercial register under that exact name.
UNVERIFIABLE clusters are NOT evidence of correctness; see docs/merge/audit_orgmatch.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from st_release.stats import clopper_pearson

REPO = Path(__file__).resolve().parents[2]
ENDPOINT = "https://lindas.admin.ch/query"
USER_AGENT = "swiss-registers-precision-audit/0.1 (open-data research; exact-name lookups, <=2 req/s)"
THRESHOLD = 0.98
CORRECT, FALSE_MERGE, UNVERIFIABLE = "CORRECT", "FALSE_MERGE", "UNVERIFIABLE"


# ----------------------------------------------------------------------------- label keys / UIDs
def label_key(label: str) -> str:
    """Lookup key: whitespace-collapsed, lower-cased. Two labels with the same key are the same
    string for the oracle, so they can never evidence a merge decision."""
    return " ".join(label.split()).lower()


def format_uid(raw: str) -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if not raw.upper().startswith("CHE") or len(digits) != 9:
        return raw
    return f"CHE-{digits[0:3]}.{digits[3:6]}.{digits[6:9]}"


# ----------------------------------------------------------------------------- classification
@dataclass(frozen=True)
class Classification:
    verdict: str
    reason: str
    label_uids: dict[str, tuple[str, ...]] = field(default_factory=dict)  # lookup key -> UIDs


def classify(labels: list[str], uid_map: dict[str, list[str]]) -> Classification:
    """``uid_map``: lookup key -> UIDs the exact legal name maps to (possibly empty/ambiguous).

    A key is *resolvable* when it maps to exactly one UID (a name shared by several register
    entries is ambiguous and ignored). CORRECT/FALSE_MERGE need >= 2 distinct resolvable keys.
    """
    keys = sorted({label_key(x) for x in labels if label_key(x)})
    per = {k: tuple(sorted(set(uid_map.get(k, ())))) for k in keys}
    resolvable = {k: u[0] for k, u in per.items() if len(u) == 1}
    if len(keys) < 2:
        return Classification(UNVERIFIABLE, "single_distinct_label", per)
    if len(resolvable) < 2:
        return Classification(UNVERIFIABLE, f"{len(resolvable)}_resolvable_label", per)
    if len(set(resolvable.values())) >= 2:
        return Classification(FALSE_MERGE, "distinct_uids", per)
    return Classification(CORRECT, "single_uid", per)


# ----------------------------------------------------------------------------- sampling
def allocate(strata_sizes: dict[str, int], n: int) -> dict[str, int]:
    """Proportional allocation by largest remainder (ties by stratum name); never exceeds size."""
    total = sum(strata_sizes.values())
    if total <= n:
        return dict(strata_sizes)
    exact = {s: n * v / total for s, v in strata_sizes.items()}
    out = {s: int(e) for s, e in exact.items()}
    left = n - sum(out.values())
    for s in sorted(exact, key=lambda s: (-(exact[s] - out[s]), s))[:left]:
        out[s] += 1
    return out


def stratified_sample(clusters: list[dict], n: int, seed: int) -> list[dict]:
    """Seeded stratified sample. Each cluster dict needs ``id`` and ``stratum``. Deterministic: the
    pool is sorted by id and each stratum has its own RNG seeded by ``seed:stratum``."""
    by: dict[str, list[dict]] = defaultdict(list)
    for c in sorted(clusters, key=lambda c: c["id"]):
        by[c["stratum"]].append(c)
    alloc = allocate({s: len(v) for s, v in by.items()}, n)
    picked: list[dict] = []
    for s in sorted(by):
        if alloc[s]:
            picked.extend(random.Random(f"{seed}:{s}").sample(by[s], alloc[s]))
    return sorted(picked, key=lambda c: c["id"])


# ----------------------------------------------------------------------------- oracle (LINDAS)
def _sparql_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").replace("\r", " ") + '"'


def build_query(keys: list[str], limit: int) -> str:
    return (
        "PREFIX schema: <http://schema.org/> "
        "SELECT ?name ?id WHERE { "
        "?company a <https://schema.ld.admin.ch/ZefixOrganisation> ; "
        "schema:legalName ?name ; schema:identifier ?id . "
        f"FILTER(LCASE(STR(?name)) IN ({', '.join(_sparql_str(k) for k in keys)})) "
        'FILTER(CONTAINS(STR(?id), "/UID/")) '
        f"}} LIMIT {limit}"
    )


def parse_bindings(payload: dict) -> dict[str, set[str]]:
    """SPARQL JSON -> {lookup key of legal name: {UID}}."""
    out: dict[str, set[str]] = defaultdict(set)
    for row in payload.get("results", {}).get("bindings", []):
        name = row.get("name", {}).get("value", "")
        raw = row.get("id", {}).get("value", "")
        if name and "/UID/" in raw:
            out[label_key(name)].add(format_uid(raw.rsplit("/UID/", 1)[-1]))
    return out


Fetcher = Callable[[str], dict]


def http_fetch(query: str, *, endpoint: str = ENDPOINT, timeout: float = 120.0, retries: int = 3) -> dict:
    url = endpoint + "?" + urllib.parse.urlencode({"query": query})
    req = urllib.request.Request(url, headers={"Accept": "application/sparql-results+json", "User-Agent": USER_AGENT})
    last: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            last = e
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"LINDAS query failed after {retries} attempts: {last}")


class LindasOracle:
    """Exact-legal-name -> UID lookup with an on-disk cache and a request throttle.

    Cache layout (``cache_dir``): ``raw/<sha1(query)>.json`` is every SPARQL response verbatim;
    ``label/<sha1(key)>.json`` is the per-label result derived from it, so later runs with a
    different sample reuse earlier lookups. A label with no hit is cached as an empty list.
    """

    def __init__(
        self, cache_dir: Path, *, fetch: Fetcher | None = None, batch: int = 40,
        max_rps: float = 2.0, limit: int = 5000, sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.cache_dir = cache_dir
        self._fetch = fetch or http_fetch
        self._batch, self._limit = batch, limit
        self._min_gap = 1.0 / max_rps
        self._sleep, self._clock = sleep, clock
        self._last = -1e9
        self.requests = 0
        (cache_dir / "raw").mkdir(parents=True, exist_ok=True)
        (cache_dir / "label").mkdir(parents=True, exist_ok=True)

    def _label_path(self, key: str) -> Path:
        return self.cache_dir / "label" / (hashlib.sha1(key.encode()).hexdigest() + ".json")

    def _throttle(self) -> None:
        wait = self._min_gap - (self._clock() - self._last)
        if wait > 0:
            self._sleep(wait)
        self._last = self._clock()

    def lookup(self, keys: list[str]) -> dict[str, list[str]]:
        keys = sorted({k for k in keys if k})
        result: dict[str, list[str]] = {}
        todo = []
        for k in keys:
            p = self._label_path(k)
            if p.exists():
                result[k] = json.loads(p.read_text())["uids"]
            else:
                todo.append(k)
        for i in range(0, len(todo), self._batch):
            chunk = todo[i : i + self._batch]
            query = build_query(chunk, self._limit)
            raw_path = self.cache_dir / "raw" / (hashlib.sha1(query.encode()).hexdigest() + ".json")
            if raw_path.exists():
                payload = json.loads(raw_path.read_text())
            else:
                self._throttle()
                payload = self._fetch(query)
                self.requests += 1
                raw_path.write_text(json.dumps({"query": query, "response": payload}, ensure_ascii=False))
                payload = {"response": payload}
            body = payload["response"]
            if len(body.get("results", {}).get("bindings", [])) >= self._limit:
                raise RuntimeError("LINDAS result hit LIMIT; lower the batch size")
            hits = parse_bindings(body)
            for k in chunk:
                uids = sorted(hits.get(k, ()))
                self._label_path(k).write_text(json.dumps({"key": k, "uids": uids}, ensure_ascii=False))
                result[k] = uids
        return result


# ----------------------------------------------------------------------------- resolver run
def _wire_core() -> None:
    """Import sl_* from THIS checkout (the editable install may point at another worktree)."""
    for rel in ("packages/schema", "packages/provenance", "packages/ledger", "services/resolution"):
        p = str(REPO / "core" / rel)
        if p not in sys.path:
            sys.path.insert(0, p)


def org_clusters(ledger_path: Path) -> list[dict]:
    """Resolve as ``resolve_merged.py`` does (improved mode, offline UID index; person anchoring is
    skipped because it only touches PERSON nodes). Returns org clusters linking >= 2 sources."""
    _wire_core()
    from sl_ledger import load_ledger
    from sl_resolution import EntityResolver, InMemoryZefixIndex, ZefixRecord
    from sl_schema import ORG_TYPES

    ledger = load_ledger(ledger_path)
    recs = [
        ZefixRecord(uid=r["uid"], name=r["name"], aliases=tuple(r.get("aliases", ())))
        for r in json.loads((REPO / "core" / "data" / "zefix_uids.json").read_text())
    ]
    resolver = EntityResolver(body_match=True, stable_ids=True, org_index=InMemoryZefixIndex(recs))
    mentions = resolver.extract_mentions(ledger)
    result = resolver.resolve(ledger)
    out = []
    for c in result.clusters:
        if c.type not in ORG_TYPES:
            continue
        sources: set[str] = set()
        labels: dict[str, set[str]] = defaultdict(set)  # label -> sources it was seen in
        for k in c.member_keys:
            m = mentions.get(k)
            if m is None:
                continue
            sources |= m.source_ids
            for lab in m.all_labels:
                labels[lab] |= m.source_ids
        if len(sources) < 2:
            continue
        out.append(
            {
                "id": str(c.id),
                "stable_key": c.stable_key,
                "type": c.type.value,
                "anchor_id": c.anchor_id,
                "members": len(c.member_keys),
                "sources": sorted(sources),
                "stratum": "+".join(sorted(sources)),
                "labels": {lab: sorted(s) for lab, s in sorted(labels.items())},
            }
        )
    return out


# ----------------------------------------------------------------------------- report
def interval(k: int, n: int) -> dict:
    if n == 0:
        return {"k": k, "n": n, "point": None, "lo": None, "hi": None}
    lo, hi = clopper_pearson(k, n)
    return {"k": k, "n": n, "point": k / n, "lo": lo, "hi": hi}


def summarise(rows: list[dict]) -> dict:
    cnt = Counter(r["verdict"] for r in rows)
    verifiable = cnt[CORRECT] + cnt[FALSE_MERGE]
    prec = interval(cnt[CORRECT], verifiable)
    by_stratum: dict[str, Counter] = defaultdict(Counter)
    by_pair: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        by_stratum[r["stratum"]][r["verdict"]] += 1
        for i, a in enumerate(r["sources"]):
            for b in r["sources"][i + 1 :]:
                by_pair[f"{a}+{b}"][r["verdict"]] += 1
    def table(d):
        out = {}
        for s, c in sorted(d.items()):
            v = c[CORRECT] + c[FALSE_MERGE]
            out[s] = {**{x: c[x] for x in (CORRECT, FALSE_MERGE, UNVERIFIABLE)}, "total": sum(c.values()),
                      "precision": interval(c[CORRECT], v)}
        return out
    return {
        "counts": {x: cnt[x] for x in (CORRECT, FALSE_MERGE, UNVERIFIABLE)},
        "sampled": len(rows),
        "unverifiable_share": (cnt[UNVERIFIABLE] / len(rows)) if rows else None,
        "unverifiable_reasons": dict(Counter(r["reason"] for r in rows if r["verdict"] == UNVERIFIABLE)),
        "precision": prec,
        "clears_threshold": bool(prec["lo"] is not None and prec["lo"] >= THRESHOLD),
        "threshold": THRESHOLD,
        "by_stratum": table(by_stratum),
        "by_source_pair": table(by_pair),
    }


def run(args: argparse.Namespace) -> dict:
    pool = org_clusters(args.ledger)
    sample = stratified_sample(pool, args.n, args.seed) if args.n else sorted(pool, key=lambda c: c["id"])
    oracle = LindasOracle(args.cache, max_rps=args.max_rps)
    keys = sorted({label_key(lab) for c in sample for lab in c["labels"]})
    uid_map = oracle.lookup(keys)
    rows = []
    for c in sample:
        cl = classify(list(c["labels"]), uid_map)
        rows.append({**c, "verdict": cl.verdict, "reason": cl.reason,
                     "label_uids": {k: list(v) for k, v in cl.label_uids.items()}})
    summary = summarise(rows)
    doc = {
        "method": {
            "seed": args.seed, "n_requested": args.n, "pool_size": len(pool),
            "pool_by_stratum": dict(Counter(c["stratum"] for c in pool)),
            "oracle": f"{ENDPOINT} ZefixOrganisation schema:legalName, exact match after lower-casing "
                      "and whitespace collapse; names with >1 UID are ignored",
            "lookup_keys": len(keys), "http_requests_this_run": oracle.requests,
            "command": f"python -m st_release.audit_orgmatch --n {args.n} --seed {args.seed}",
        },
        "summary": summary,
        "false_merges": [r for r in rows if r["verdict"] == FALSE_MERGE],
        "clusters": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, indent=2, ensure_ascii=False))
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=200, help="sample size; 0 = every cross-source cluster (census)")
    ap.add_argument("--seed", type=int, default=20261201)
    ap.add_argument("--ledger", type=Path, default=REPO / "build" / "ledger.json")
    ap.add_argument("--cache", type=Path, default=REPO / "build" / "cache" / "lindas")
    ap.add_argument("--out", type=Path, default=REPO / "build" / "audit" / "orgmatch.json")
    ap.add_argument("--max-rps", type=float, default=2.0)
    args = ap.parse_args(argv)
    doc = run(args)
    s = doc["summary"]
    print(json.dumps({"counts": s["counts"], "precision": s["precision"],
                      "unverifiable_share": s["unverifiable_share"], "clears_98": s["clears_threshold"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
