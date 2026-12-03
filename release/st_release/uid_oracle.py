"""Second oracle for organisation links: the BFS UID register (public web service, SOAP).

    python -m st_release.uid_oracle --n 200 --seed 20261201

For every cross-source organisation cluster, each distinct source label is looked up by *exact
name* in the UID register (``PublicServices.svc`` V5.0, operation ``Search``). A label resolves
only when exactly one UID has a registered name equal to the label (whitespace-collapsed,
lower-cased string equality; no punctuation or legal-form normalisation). Verdicts, never by
similarity:

  VERIFIED_SAME       >= 2 distinct labels, all resolve, to one UID
  VERIFIED_DIFFERENT  >= 2 distinct labels resolve to >= 2 different UIDs
  UNVERIFIABLE        anything else (fewer than 2 resolvable labels, or a single distinct label)

Rate limit: the service allows 20 requests per minute; this client spaces calls >= 3.2 s apart.
Every response is cached verbatim under ``harvest/db/uid_cache/`` (gitignored symlink to the
local cache; never committed).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path

from st_release.audit_orgmatch import format_uid, label_key
from st_release.stats import clopper_pearson

REPO = Path(__file__).resolve().parents[2]
ENDPOINT = "https://www.uid-wse.admin.ch/V5.0/PublicServices.svc"
NS_SVC = "http://www.uid.admin.ch/xmlns/uid-wse"
NS_T = "http://www.uid.admin.ch/xmlns/uid-wse/5"
NS_SH = "http://www.uid.admin.ch/xmlns/uid-wse-shared/2"
ACTION = NS_SVC + "/IPublicServices/{op}"
USER_AGENT = "swiss-registers-precision-audit/0.1 (open-data research; exact-name lookups, <=20 req/min)"
MIN_GAP_S = 3.2  # 20 requests/minute is the documented ceiling; stay below it
MAX_RECORDS = 10

VERIFIED_SAME, VERIFIED_DIFFERENT, UNVERIFIABLE = "VERIFIED_SAME", "VERIFIED_DIFFERENT", "UNVERIFIABLE"
TIERS = ("anchored", "exact", "fuzzy")


# ----------------------------------------------------------------------------- SOAP
def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def search_envelope(name: str, *, mode: str = "Normal", max_records: int = MAX_RECORDS) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>'
        f'<Search xmlns="{NS_SVC}"><searchParameters>'
        f'<uidEntitySearchParameters xmlns="{NS_T}"><organisationName>{_esc(name)}</organisationName>'
        "</uidEntitySearchParameters></searchParameters><config>"
        f'<searchMode xmlns="{NS_SH}">{mode}</searchMode>'
        f'<maxNumberOfRecords xmlns="{NS_SH}">{max_records}</maxNumberOfRecords>'
        f'<searchNameAndAddressHistory xmlns="{NS_SH}">false</searchNameAndAddressHistory>'
        "</config></Search></s:Body></s:Envelope>"
    )


def getbyuid_envelope(uid: str) -> str:
    """GetByUID(uid): ``uid`` is the eCH-0097 structure (category + 9 digits)."""
    digits = "".join(c for c in uid if c.isdigit())
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>'
        f'<GetByUID xmlns="{NS_SVC}"><uid>'
        f'<uidOrganisationIdCategorie xmlns="http://www.ech.ch/xmlns/eCH-0097/5">CHE</uidOrganisationIdCategorie>'
        f'<uidOrganisationId xmlns="http://www.ech.ch/xmlns/eCH-0097/5">{digits}</uidOrganisationId>'
        "</uid></GetByUID></s:Body></s:Envelope>"
    )


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_search(xml_text: str) -> list[dict]:
    """SOAP response -> list of {uid, names, legal_form}. Faults and 'no hit' give []."""
    root = ET.fromstring(xml_text)
    if any(_local(e.tag) == "Fault" for e in root.iter()):
        return []
    out = []
    for item in (e for e in root.iter() if _local(e.tag) == "uidEntitySearchResultItem"):
        digits = cat = ""
        names: list[str] = []
        legal_form = ""
        for e in item.iter():
            t = _local(e.tag)
            txt = (e.text or "").strip()
            if t == "uidOrganisationIdCategorie" and not cat:
                cat = txt
            elif t == "uidOrganisationId" and not digits:
                digits = txt
            elif t in ("organisationName", "legalName", "organisationLegalName", "organisationAdditionalName",
                       "commercialName", "otherName") and txt:
                names.append(txt)
            elif t == "legalForm" and txt and not legal_form:
                legal_form = txt
        if cat and digits:
            out.append({"uid": format_uid(f"{cat}{digits}"), "names": sorted(set(names)), "legal_form": legal_form})
    return out


# ----------------------------------------------------------------------------- transport
Transport = Callable[[str, str], str]  # (operation, envelope) -> response text


def http_transport(op: str, envelope: str, *, endpoint: str = ENDPOINT, timeout: float = 60.0) -> str:
    req = urllib.request.Request(
        endpoint, envelope.encode("utf-8"),
        {"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '"' + ACTION.format(op=op) + '"',
         "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:  # SOAP faults arrive as HTTP 500 with an XML body
        body = e.read().decode("utf-8", "replace")
        if "Fault" in body:
            return body
        raise


class UidClient:
    """Throttled, disk-cached UID register client. Cache: ``<cache_dir>/<sha1(op|envelope)>.json``
    holding the verbatim response, so a repeated lookup never costs a request."""

    def __init__(self, cache_dir: Path, *, transport: Transport | None = None, min_gap: float = MIN_GAP_S,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
                 retries: int = 3) -> None:
        self.cache_dir = cache_dir
        self._transport = transport or http_transport
        self._min_gap, self._sleep, self._clock, self._retries = min_gap, sleep, clock, retries
        self._last = -1e9
        self.requests = 0
        self.register_forms: dict[str, str] = {}  # UID -> eCH legal-form code seen in responses
        cache_dir.mkdir(parents=True, exist_ok=True)

    def _call(self, op: str, envelope: str) -> str:
        p = self.cache_dir / (hashlib.sha1(f"{op}|{envelope}".encode()).hexdigest() + ".json")
        if p.exists():
            return json.loads(p.read_text())["response"]
        last: Exception | None = None
        for attempt in range(self._retries):
            wait = self._min_gap - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
            self._last = self._clock()
            try:
                resp = self._transport(op, envelope)
                self.requests += 1
                p.write_text(json.dumps({"op": op, "envelope": envelope, "response": resp}, ensure_ascii=False))
                return resp
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
                self._sleep(self._min_gap * (attempt + 2))
        raise RuntimeError(f"UID service failed after {self._retries} attempts: {last}")

    def search(self, name: str) -> list[dict]:
        return parse_search(self._call("Search", search_envelope(name)))

    def get_by_uid(self, uid: str) -> str:
        return self._call("GetByUID", getbyuid_envelope(uid))

    def resolve_label(self, label: str) -> list[str]:
        """UIDs whose registered name equals ``label`` exactly (collapsed, lower-cased)."""
        key = label_key(label)
        if not key:
            return []
        hits = [h for h in self.search(label) if key in {label_key(n) for n in h["names"]}]
        for h in hits:
            self.register_forms[h["uid"]] = h["legal_form"]
        return sorted({h["uid"] for h in hits})


# ----------------------------------------------------------------------------- verdicts
def classify(labels: list[str], uid_map: dict[str, list[str]]) -> tuple[str, str]:
    """``uid_map``: label key -> UIDs with an exactly equal registered name. A key resolves only
    when it maps to exactly one UID."""
    keys = sorted({label_key(x) for x in labels if label_key(x)})
    resolved = {k: u[0] for k in keys if len(u := sorted(set(uid_map.get(k, ())))) == 1}
    if len(keys) < 2:
        return UNVERIFIABLE, "single_distinct_label"
    if len(resolved) < len(keys):
        # a partially resolved cluster is not VERIFIED_SAME; two different UIDs still refute it
        if len(set(resolved.values())) >= 2:
            return VERIFIED_DIFFERENT, "distinct_uids"
        return UNVERIFIABLE, f"{len(resolved)}_of_{len(keys)}_labels_resolve"
    return (VERIFIED_SAME, "single_uid") if len(set(resolved.values())) == 1 else (VERIFIED_DIFFERENT, "distinct_uids")


LEGAL_FORMS = (
    ("Verein", ("verein", "association", "associazione", "vereinigung")),
    ("Stiftung", ("stiftung", "fondation", "fondazione", "foundation")),
    ("Genossenschaft", ("genossenschaft", "coopérative", "cooperative", "cooperativa")),
    ("AG/SA", (" ag", " sa", " s.a.", " ag,", " sa,")),
    ("GmbH/Sàrl", ("gmbh", "sàrl", "sarl", "s.à r.l.")),
    ("Verband", ("verband", "fédération", "federazione", "federation", "föderation")),
)


def legal_form_of(labels: list[str]) -> str:
    """Coarse form class from the label strings (for coverage reporting only, never for verdicts)."""
    text = " " + " | ".join(l.lower() for l in labels) + " "
    for name, words in LEGAL_FORMS:
        if any(w in text for w in words):
            return name
    return "other/unmarked"


# ----------------------------------------------------------------------------- run
def load_pool(resolution_dir: Path, ledger_path: Path) -> list[dict]:
    """Cross-source org clusters with link tier, source labels and sources.

    Uses the resolver run in-process (same code path as ``core/scripts/resolve_merged.py``
    improved mode) so labels per source are available; tiers are read from ``cluster.link_tier``.
    Cross-checked against ``cross_source_links_improved.json`` when present."""
    import sys

    from st_release.audit_orgmatch import _wire_core

    _wire_core()
    for rel in ("adapters",):
        p = str(REPO / rel)
        if p not in sys.path:
            sys.path.insert(0, p)
    from sl_ledger import load_ledger
    from sl_resolution import EntityResolver, InMemoryZefixIndex, ZefixRecord
    from sl_schema import ORG_TYPES

    ledger = load_ledger(ledger_path)
    recs = [ZefixRecord(uid=r["uid"], name=r["name"], aliases=tuple(r.get("aliases", ())))
            for r in json.loads((REPO / "core" / "data" / "zefix_uids.json").read_text())]
    resolver = EntityResolver(body_match=True, stable_ids=True, org_index=InMemoryZefixIndex(recs))
    mentions = resolver.extract_mentions(ledger)
    result = resolver.resolve(ledger)
    pool = []
    for c in result.clusters:
        if c.type not in ORG_TYPES or len(c.source_ids) < 2:
            continue
        labels: dict[str, set[str]] = defaultdict(set)
        for k in c.member_keys:
            m = mentions.get(k)
            if m is None:
                continue
            for lab in m.all_labels:
                labels[lab] |= m.source_ids
        pool.append({"id": str(c.id), "link_tier": c.link_tier, "stratum": c.link_tier,
                     "sources": sorted(c.source_ids), "type": c.type.value,
                     "labels": {l: sorted(s) for l, s in sorted(labels.items())}})
    expect = resolution_dir / "cross_source_links_improved.json"
    if expect.exists():
        want = Counter(r["link_tier"] for r in json.loads(expect.read_text()))
        got = Counter(c["link_tier"] for c in pool)
        if want != got:
            raise RuntimeError(f"pool tiers {dict(got)} differ from {expect}: {dict(want)}")
    return pool


def interval(k: int, n: int) -> dict:
    if n == 0:
        return {"k": k, "n": n, "point": None, "lo": None, "hi": None}
    lo, hi = clopper_pearson(k, n)
    return {"k": k, "n": n, "point": k / n, "lo": lo, "hi": hi}


def _cov(rows: list[dict]) -> dict:
    n = len(rows)
    v = sum(r["verdict"] != UNVERIFIABLE for r in rows)
    return {"n": n, "verifiable": v, "share": (v / n) if n else None}


def label_resolution(rows: list[dict]) -> dict:
    """Label-level view: how many distinct labels hit the register at all (per tier, per coarse form)."""
    def tally(rs: list[dict]) -> dict:
        n = one = amb = 0
        for r in rs:
            for u in r["label_uids"].values():
                n += 1
                one += len(u) == 1
                amb += len(u) > 1
        return {"labels": n, "resolve_to_one_uid": one, "ambiguous": amb, "no_exact_hit": n - one - amb,
                "share_resolved": (one / n) if n else None}
    return {
        "all": tally(rows),
        "by_tier": {t: tally([r for r in rows if r["link_tier"] == t]) for t in TIERS},
        "by_legal_form": {f: tally([r for r in rows if r["legal_form"] == f]) for f in sorted({r["legal_form"] for r in rows})},
        "register_legal_form_codes_of_resolved": dict(Counter(c for r in rows for c in r["register_legal_forms"] if c)),
    }


def summarise(rows: list[dict]) -> dict:
    cnt = Counter(r["verdict"] for r in rows)
    ver = cnt[VERIFIED_SAME] + cnt[VERIFIED_DIFFERENT]
    by_tier = {}
    for t in TIERS:
        rs = [r for r in rows if r["link_tier"] == t]
        c = Counter(r["verdict"] for r in rs)
        by_tier[t] = {**_cov(rs), "counts": {x: c[x] for x in (VERIFIED_SAME, VERIFIED_DIFFERENT, UNVERIFIABLE)},
                      "precision": interval(c[VERIFIED_SAME], c[VERIFIED_SAME] + c[VERIFIED_DIFFERENT])}
    by_form = {}
    for f in sorted({r["legal_form"] for r in rows}):
        rs = [r for r in rows if r["legal_form"] == f]
        c = Counter(r["verdict"] for r in rs)
        by_form[f] = {**_cov(rs), "counts": {x: c[x] for x in (VERIFIED_SAME, VERIFIED_DIFFERENT, UNVERIFIABLE)}}
    return {
        "label_resolution": label_resolution(rows),
        "sampled": len(rows),
        "counts": {x: cnt[x] for x in (VERIFIED_SAME, VERIFIED_DIFFERENT, UNVERIFIABLE)},
        "coverage": _cov(rows),
        "precision_all_tiers": interval(cnt[VERIFIED_SAME], ver),
        "by_tier": by_tier,
        "by_legal_form": by_form,
        "unverifiable_reasons": dict(Counter(r["reason"] for r in rows if r["verdict"] == UNVERIFIABLE)),
    }


def run(args: argparse.Namespace, client: UidClient | None = None) -> dict:
    pool = load_pool(args.resolution, args.ledger)
    sample = stratified_by_tier(pool, args.n, args.seed)
    client = client or UidClient(args.cache)
    rows = []
    for i, c in enumerate(sample, 1):
        labels = list(c["labels"])
        uid_map = {label_key(l): client.resolve_label(l) for l in labels if label_key(l)}
        verdict, reason = classify(labels, uid_map)
        rows.append({**c, "legal_form": legal_form_of(labels), "verdict": verdict, "reason": reason,
                     "label_uids": uid_map,
                     "register_legal_forms": sorted({client.register_forms.get(u, "") for us in uid_map.values() for u in us})})
        if i % 10 == 0:
            print(f"{i}/{len(sample)} clusters, {client.requests} requests", flush=True)
    doc = {
        "method": {"seed": args.seed, "n_requested": args.n, "pool_size": len(pool),
                   "pool_by_tier": dict(Counter(c["link_tier"] for c in pool)),
                   "endpoint": ENDPOINT, "operation": "Search (searchMode Normal, exact-equality filter on returned names)",
                   "rate": f">= {MIN_GAP_S}s between requests", "http_requests_this_run": client.requests,
                   "cached_responses_total": len(list(client.cache_dir.glob("*.json"))),
                   "command": f"python -m st_release.uid_oracle --n {args.n} --seed {args.seed}"},
        "summary": summarise(rows),
        "clusters": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, indent=2, ensure_ascii=False))
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps({"method": {k: v for k, v in doc["method"].items()},
                                            "summary": doc["summary"]}, indent=2, ensure_ascii=False))
    return doc


def tier_quota(sizes: dict[str, int], n: int) -> dict[str, int]:
    """Equal split of ``n`` over the tiers; a tier smaller than its share is taken whole and the
    remainder is shared among the others (water-filling)."""
    quota = {t: 0 for t in sizes}
    open_ = sorted(t for t, v in sizes.items() if v > 0)
    left = min(n, sum(sizes.values()))
    while left > 0 and open_:
        share, extra = divmod(left, len(open_))
        progressed = False
        for i, t in enumerate(list(open_)):
            want = share + (1 if i < extra else 0)
            take = min(want, sizes[t] - quota[t])
            quota[t] += take
            left -= take
            progressed |= take > 0
            if quota[t] >= sizes[t]:
                open_.remove(t)
        if not progressed:
            break
    return quota


def stratified_by_tier(pool: list[dict], n: int, seed: int) -> list[dict]:
    """Seeded sample, equal allocation per link tier (small tiers are taken whole)."""
    by: dict[str, list[dict]] = defaultdict(list)
    for c in sorted(pool, key=lambda c: c["id"]):
        by[c["link_tier"]].append(c)
    quota = tier_quota({t: len(by[t]) for t in TIERS}, n)
    picked = []
    for t in TIERS:
        if quota[t]:
            picked.extend(random.Random(f"{seed}:{t}").sample(by[t], quota[t]))
    return sorted(picked, key=lambda c: c["id"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=20261201)
    ap.add_argument("--ledger", type=Path, default=REPO / "build" / "ledger.json")
    ap.add_argument("--resolution", type=Path, default=REPO / "build" / "resolution")
    ap.add_argument("--cache", type=Path, default=REPO / "harvest" / "db" / "uid_cache")
    ap.add_argument("--out", type=Path, default=REPO / "build" / "uid_oracle" / "sample.json")
    ap.add_argument("--summary", type=Path, default=Path(__file__).parent / "data" / "uid_oracle_summary.json")
    args = ap.parse_args(argv)
    doc = run(args)
    print(json.dumps(doc["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
