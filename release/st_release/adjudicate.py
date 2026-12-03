"""Hand adjudication of cross-source organisation links (local tool, blind review).

    python -m st_release.adjudicate sample   # draw the seeded sample (already committed)
    python -m st_release.adjudicate serve    # http://127.0.0.1:8765, one cluster at a time
    python -m st_release.adjudicate report   # precision per tier + Clopper-Pearson lower bound

The reviewer sees labels, sources, roles and legal forms of a cluster, never its tier. Answers
are written to ``data/adjudication_labels.json`` immediately (atomic replace). The decision rule
is in docs/merge/adjudication.md. Stdlib only; the page makes no external request.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from st_release.stats import clopper_pearson

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SAMPLE_PATH = DATA / "adjudication_sample.json"
LABELS_PATH = DATA / "adjudication_labels.json"
SUMMARY_PATH = DATA / "adjudication_summary.json"
PAGE_PATH = HERE / "adjudicate_page.html"
LINKS_PATH = REPO / "build" / "resolution" / "cross_source_links_improved.json"

HOST, PORT = "127.0.0.1", 8765
SEED = 20261202
N_FUZZY, N_EXACT = 120, 80
VERDICTS = ("same", "different", "unclear")
THRESHOLD = 0.95
_TITLES = {"herr", "frau", "monsieur", "madame", "dr", "prof", "mr", "mrs", "ms", "signor", "signora"}


# ------------------------------------------------------------------------------ person filter
def _wire_core() -> None:
    for rel in ("packages/schema", "packages/provenance", "packages/ledger", "services/resolution"):
        p = str(REPO / "core" / rel)
        if p not in sys.path:
            sys.path.insert(0, p)


def _orgmatch():
    try:
        from sl_resolution import orgmatch
    except ImportError:
        _wire_core()
        from sl_resolution import orgmatch
    return orgmatch


def legal_forms(label: str) -> list[str]:
    return sorted(_orgmatch().legal_form(label))


def looks_like_person(label: str) -> bool:
    """Conservative natural-person heuristic: 2-4 words, no legal form or organisation word, and a
    title, dotted initials, or a parliamentarian surname (orgmatch lexicon) among the words."""
    om = _orgmatch()
    if om.legal_form(label):
        return False
    words = om.norm(om.before_address(label)).split()
    if not 2 <= len(words) <= 4 or any(w in om.GENERIC or w in om.WEAK_ALONE for w in words):
        return False
    if words[0] in _TITLES or om._initials(label):
        return True
    return any(w in om.surname_lexicon() for w in words)


def cluster_is_person_like(row: dict) -> bool:
    return any(looks_like_person(lab) for lab in row.get("labels", []))


# ------------------------------------------------------------------------------ sampling
def build_sample(
    links: list[dict],
    *,
    seed: int = SEED,
    n_fuzzy: int = N_FUZZY,
    n_exact: int = N_EXACT,
    label_sources: dict[str, dict[str, list[str]]] | None = None,
    is_person=cluster_is_person_like,
    forms=legal_forms,
) -> dict:
    """Seeded sample of fuzzy and exact clusters; person-like clusters are dropped and counted."""
    rng = random.Random(seed)
    clusters, dropped, pool = [], {}, {}
    for tier, n in (("fuzzy", n_fuzzy), ("exact", n_exact)):
        rows = sorted((r for r in links if r.get("link_tier") == tier), key=lambda r: r["id"])
        keep = [r for r in rows if not is_person(r)]
        pool[tier], dropped[tier] = len(keep), len(rows) - len(keep)
        for r in rng.sample(keep, min(n, len(keep))):
            ls = (label_sources or {}).get(r["id"], {})
            clusters.append(
                {
                    "id": r["id"],
                    "tier": tier,
                    "anchor": r.get("anchor"),
                    "source_ids": r.get("source_ids", []),
                    "roles": r.get("roles", []),
                    "labels": [
                        {"label": lab, "sources": ls.get(lab, []), "legal_forms": forms(lab)}
                        for lab in r.get("labels", [])
                    ],
                }
            )
    return {
        "seed": seed,
        "targets": {"fuzzy": n_fuzzy, "exact": n_exact},
        "pool_after_person_filter": pool,
        "dropped_person_like": dropped,
        "clusters": clusters,
    }


def review_order(sample: dict) -> list[str]:
    """Deterministic shuffle of cluster ids (independent of tier and of file order)."""
    ids = sorted(c["id"] for c in sample["clusters"])
    random.Random(f"order:{sample['seed']}").shuffle(ids)
    return ids


def blind_item(c: dict) -> dict:
    """What the page may see: no tier."""
    return {k: c[k] for k in ("id", "anchor", "source_ids", "roles", "labels")}


def search_links(label: str) -> dict:
    q = quote(label)
    return {
        "zefix": f"https://www.zefix.ch/de/search/entity/list?name={q}&searchType=exact",
        "uid": f"https://www.uid.admin.ch/Search.aspx?lang=de&name={q}",
        "web": f"https://duckduckgo.com/?q={q}",
    }


# ------------------------------------------------------------------------------ storage
def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def atomic_write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


class Store:
    def __init__(self, sample_path: Path = SAMPLE_PATH, labels_path: Path = LABELS_PATH):
        self.labels_path = labels_path
        self.sample = load_json(sample_path, {"seed": 0, "clusters": []})
        self.by_id = {c["id"]: c for c in self.sample["clusters"]}
        self.order = review_order(self.sample)
        self.lock = threading.Lock()

    def labels(self) -> dict:
        return load_json(self.labels_path, {"labels": {}}).get("labels", {})

    def state(self) -> dict:
        done = self.labels()
        nxt = next((i for i, cid in enumerate(self.order) if cid not in done), len(self.order))
        return {"total": len(self.order), "done": sum(1 for c in self.order if c in done), "next": nxt}

    def item(self, i: int) -> dict | None:
        if not 0 <= i < len(self.order):
            return None
        c = self.by_id[self.order[i]]
        out = blind_item(c)
        out["index"] = i
        out["answer"] = self.labels().get(c["id"])
        out["labels"] = [dict(lab, search=search_links(lab["label"])) for lab in out["labels"]]
        return out

    def answer(self, cid: str, verdict: str, note: str) -> None:
        if cid not in self.by_id:
            raise KeyError(cid)
        if verdict not in VERDICTS:
            raise ValueError(verdict)
        with self.lock:
            data = load_json(self.labels_path, {"labels": {}})
            data.setdefault("labels", {})[cid] = {"verdict": verdict, "note": note[:1000]}
            atomic_write(self.labels_path, data)


# ------------------------------------------------------------------------------ server
def make_handler(store: Store):
    page = PAGE_PATH.read_bytes()

    class Handler(BaseHTTPRequestHandler):
        server_version = "adjudicate"

        def log_message(self, *a):  # quiet
            pass

        def _host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            origin = self.headers.get("Origin")
            if host not in ("127.0.0.1", "localhost"):
                return False
            return origin is None or urlparse(origin).hostname in ("127.0.0.1", "localhost")

        def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'",
            )
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode())

        def do_GET(self):
            if not self._host_ok():
                return self._json(403, {"error": "forbidden"})
            u = urlparse(self.path)
            if u.path == "/":
                return self._send(200, page, "text/html; charset=utf-8")
            if u.path == "/api/state":
                return self._json(200, store.state())
            if u.path == "/api/item":
                try:
                    i = int(parse_qs(u.query).get("i", ["0"])[0])
                except ValueError:
                    return self._json(400, {"error": "bad index"})
                it = store.item(i)
                return self._json(200, it) if it else self._json(404, {"error": "no such item"})
            self._json(404, {"error": "not found"})

        def do_POST(self):
            if not self._host_ok():
                return self._json(403, {"error": "forbidden"})
            if urlparse(self.path).path != "/api/answer":
                return self._json(404, {"error": "not found"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n))
                store.answer(str(body["id"]), str(body["verdict"]), str(body.get("note") or ""))
            except (ValueError, KeyError, TypeError):
                return self._json(400, {"error": "bad request"})
            self._json(200, store.state())

    return Handler


def make_server(store: Store, port: int = PORT) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((HOST, port), make_handler(store))


# ------------------------------------------------------------------------------ report
def tier_stats(sample: dict, labels: dict) -> dict:
    out = {}
    for tier in ("fuzzy", "exact"):
        ids = [c["id"] for c in sample["clusters"] if c["tier"] == tier]
        v = [labels[i]["verdict"] for i in ids if i in labels]
        same, diff, unc = v.count("same"), v.count("different"), v.count("unclear")
        row = {"sampled": len(ids), "labelled": len(v), "same": same, "different": diff,
               "unclear": unc, "precision": None, "ci95_lower": None, "ci95_upper": None}
        if same + diff:
            lo, hi = clopper_pearson(same, same + diff)
            row.update(precision=same / (same + diff), ci95_lower=lo, ci95_upper=hi)
        out[tier] = row
    return out


def decide(stats: dict, threshold: float = THRESHOLD) -> dict:
    f, e = stats["fuzzy"], stats["exact"]
    fuzzy_ok = f["ci95_lower"] is not None and f["ci95_lower"] >= threshold
    return {
        "threshold": threshold,
        "fuzzy_meets_threshold": fuzzy_ok,
        "exact_review_triggered": e["different"] > 0,
    }


def report(sample_path: Path = SAMPLE_PATH, labels_path: Path = LABELS_PATH,
           out_path: Path = SUMMARY_PATH) -> dict:
    sample = load_json(sample_path, {"clusters": []})
    labels = load_json(labels_path, {"labels": {}}).get("labels", {})
    stats = tier_stats(sample, labels)
    summary = {"seed": sample.get("seed"), "unit": "cluster", "tiers": stats,
               "dropped_person_like": sample.get("dropped_person_like"),
               "decision": decide(stats)}
    atomic_write(out_path, summary)
    return summary


def format_report(s: dict) -> str:
    lines = []
    for tier, r in s["tiers"].items():
        p = "n/a" if r["precision"] is None else f"{r['precision']:.3f} (95% CP lower {r['ci95_lower']:.3f})"
        lines.append(f"{tier:6} labelled {r['labelled']}/{r['sampled']}  same {r['same']}  "
                     f"different {r['different']}  unclear {r['unclear']}  precision {p}")
    d = s["decision"]
    ok = d["fuzzy_meets_threshold"]
    lines.append(f"fuzzy tier lower bound >= {d['threshold']}: {'YES' if ok else 'NO'}"
                 + ("" if ok else " -> fuzzy links stay unpublished"))
    if d["exact_review_triggered"]:
        lines.append("exact tier contains false links -> review the exact rule")
    return "\n".join(lines)


# ------------------------------------------------------------------------------ cli
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample", help="draw the seeded sample")
    s.add_argument("--links", type=Path, default=LINKS_PATH)
    s.add_argument("--ledger", type=Path, help="enrich labels with the sources they were seen in")
    s.add_argument("--seed", type=int, default=SEED)
    s.add_argument("--out", type=Path, default=SAMPLE_PATH)
    sv = sub.add_parser("serve", help="localhost review page")
    sv.add_argument("--port", type=int, default=PORT)
    sub.add_parser("report", help="precision per tier")
    a = ap.parse_args(argv)

    if a.cmd == "sample":
        links = json.loads(a.links.read_text())
        ls = None
        if a.ledger:
            from st_release.audit_orgmatch import org_clusters

            ls = {c["id"]: c["labels"] for c in org_clusters(a.ledger)}
        smp = build_sample(links, seed=a.seed, label_sources=ls)
        atomic_write(a.out, smp)
        print(f"{len(smp['clusters'])} clusters; dropped person-like {smp['dropped_person_like']}")
        if not LABELS_PATH.exists():
            atomic_write(LABELS_PATH, {"labels": {}})
    elif a.cmd == "serve":
        store = Store()
        srv = make_server(store, a.port)
        st = store.state()
        print(f"http://{HOST}:{a.port}  ({st['done']}/{st['total']} beantwortet; Strg+C beendet)")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
    else:
        print(format_report(report()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
