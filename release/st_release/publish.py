"""Release pipeline: allowlist-only, checksummed, self-describing bundle (LOCAL ONLY).

    python -m st_release.publish --version v2026-12-01 [--out build/release] [--allow-dirty]

Builds ``<out>/<version>/`` and ``<out>/<version>.zip``. Nothing is uploaded or pushed.

Steps: (1) preconditions, all hard failures: publication rules pass on the ledger, every measurement
envelope validates, git tree clean (``--allow-dirty`` is recorded in the manifest);
(2) allowlist.json is validated: file-by-file, a reason per entry, hard denylist, record layer only;
(3) public ledger export (raw dropped, fuzzy-tier cross-source org links excluded, pseudonymous donors
reduced to the pseudonym); (4) COVERAGE.json + DATASHEET.md; (5) seeded accuracy audit -> ACCURACY.md;
(6) MANIFEST.json with sha256 of every shipped file, and a zip.

Rule 4 (CLAUDE.md): release is allowlist-only; raw data and db/ never ship. The denylist below wins
over the allowlist: a denied path cannot be shipped even if somebody lists it.
"""

from __future__ import annotations

import argparse
import fnmatch
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from st_release import accuracy as acc
from st_release import corrections as corr
from st_release import datasheet
from st_release import schema_check

REPO = Path(__file__).resolve().parents[2]
ALLOWLIST = Path(__file__).with_name("allowlist.json")
TOOL_VERSION = "1"
PSEUDONYM = re.compile(r"individual:[0-9a-f]{12}")
BARRED_PERSON_SOURCES = {"parl_access_register", "internet_archive"}

# ------------------------------------------------------------------------------- hard denylist
DENY_PARTS = {"db", "cache", ".git", "node_modules", "raw", "snapshots", ".venv", "venv", "__pycache__",
              ".claude", "secrets"}
DENY_NAMES = (".env", ".env.*", "*.pem", "*.key", "credentials*", "*.sqlite", "*.sqlite-*", "*.duckdb",
              "*.db", ".DS_Store")
DENY_EXACT = {"build/ledger.json"}  # the unredacted ledger: only its public export may ship


class AllowlistError(ValueError):
    pass


class PreconditionError(RuntimeError):
    pass


def deny_reason(rel: str) -> str | None:
    """Why ``rel`` (POSIX-style, relative) may never ship, or None."""
    p = PurePosixPath(rel)
    if p.is_absolute() or ".." in p.parts:
        return "absolute or parent-relative path"
    if rel in DENY_EXACT:
        return "unredacted ledger (only the public export ships)"
    for part in p.parts:
        if part in DENY_PARTS:
            return f"path component {part!r} is on the hard denylist"
    for pat in DENY_NAMES:
        if fnmatch.fnmatch(p.name, pat):
            return f"file name matches {pat!r} on the hard denylist"
    return None


# ----------------------------------------------------------------------------------- schemas
# Shipped harvest files without records to check: _meta.json is the producer's run summary (counts per file).
SCHEMA_EXEMPT = {"harvest/public/data/_meta.json"}


def schema_gate(entries: list[dict], root: Path) -> None:
    """Every shipped harvest JSON file has a table schema in the repository's schemas.json and passes it."""
    path = root / "release/st_release/schemas.json"
    if not path.is_file():
        raise PreconditionError(f"no table schemas at {path}")
    resources = {r["path"]: r for r in schema_check.load(path)}
    shipped = sorted(e["source"] for e in entries if e.get("origin") == "repo"
                     and e.get("source", "").startswith("harvest/public/data/") and e["source"].endswith(".json")
                     and e["source"] not in SCHEMA_EXEMPT)
    missing = [s for s in shipped if s not in resources]
    if missing:
        raise PreconditionError("shipped harvest files without a table schema in schemas.json: " + ", ".join(missing))
    problems = [p for s in shipped for p in schema_check.check_resource(resources[s], root)]
    if problems:
        raise PreconditionError("harvest files do not match their table schemas:\n" + "\n".join(problems[:30]))


# --------------------------------------------------------------------------------- allowlist
def load_allowlist(path: Path = ALLOWLIST) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["entries"]


def resolve_source(entry: dict, root: Path, build_dir: Path) -> Path:
    src = entry["source"]
    if src.startswith("build/"):
        return build_dir / src[len("build/"):]
    return root / src


def validate_allowlist(entries: list[dict], root: Path, build_dir: Path | None = None,
                       layers: dict[str, str] | None = None,
                       reproducible: dict[str, bool] | None = None) -> None:
    """Raise AllowlistError on the first problem. Pure checks, no file is copied."""
    build_dir = build_dir or root / "build"
    seen: set[str] = set()
    for e in entries:
        dest = e.get("dest", "")
        where = f"allowlist entry {dest or e!r}"
        if not (e.get("reason") or "").strip():
            raise AllowlistError(f"{where}: a reason is required")
        if e.get("origin") not in {"repo", "build", "generated"}:
            raise AllowlistError(f"{where}: origin must be repo, build or generated")
        if any(ch in dest + (e.get("source") or "") for ch in "*?["):
            raise AllowlistError(f"{where}: globs are not allowed; list files one by one")
        if not dest or dest in seen:
            raise AllowlistError(f"{where}: missing or duplicate dest")
        seen.add(dest)
        why = deny_reason(dest)
        if why:
            raise AllowlistError(f"{where}: dest denied: {why}")
        if e["origin"] == "generated":
            if not e.get("generator"):
                raise AllowlistError(f"{where}: generated entries name their generator")
            continue
        src = e.get("source") or ""
        why = deny_reason(src)
        if why:
            raise AllowlistError(f"{where}: source {src!r} denied: {why}")
        real = resolve_source(e, root, build_dir)
        if real.is_symlink():
            raise AllowlistError(f"{where}: source is a symlink")
        base = build_dir if src.startswith("build/") else root
        try:
            real.resolve().relative_to(base.resolve())
        except ValueError as exc:
            raise AllowlistError(f"{where}: source resolves outside {base}") from exc
        m = re.fullmatch(r"harvest/public/data/([^/]+)", src)
        if m and layers is not None:
            layer = layers.get(m.group(1))
            if layer != "record":
                raise AllowlistError(f"{where}: harvest file is layer {layer!r}; only 'record' may ship")
            if reproducible is not None and reproducible.get(m.group(1)) is False and not e.get("waiver"):
                raise AllowlistError(f"{where}: flagged not reproducible from published data; "
                                     "needs an explicit 'waiver' text")


def load_layers(root: Path) -> tuple[dict[str, str], dict[str, bool]]:
    layers = json.loads((root / "rules/st_rules/layers.json").read_text(encoding="utf-8"))["layers"]
    repro: dict[str, bool] = {}
    dp = root / "harvest/public/data/datapackage.json"
    if dp.is_file():
        for r in json.loads(dp.read_text(encoding="utf-8")).get("resources", []):
            if "reproducible_from_published_data" in r:
                repro[r["path"]] = bool(r["reproducible_from_published_data"])
    return layers, repro


# ----------------------------------------------------------------------------- preconditions
def sh(cmd: list[str], cwd: Path) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr)


def default_rules_runner(root: Path, ledger: Path) -> tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(root / "rules"), env.get("PYTHONPATH", "")]))
    p = subprocess.run([sys.executable, "-m", "st_rules", "check", "--ledger", str(ledger),
                        "--root", str(root)], capture_output=True, text=True, env=env, cwd=root)
    return p.returncode, (p.stdout + p.stderr)


def git_info(root: Path) -> dict:
    rc, head = sh(["git", "rev-parse", "HEAD"], root)
    if rc != 0:
        return {"commit": "unknown", "dirty": True, "dirty_files": ["(not a git repository)"]}
    _, status = sh(["git", "status", "--porcelain"], root)
    files = [ln for ln in status.splitlines() if ln.strip()]
    return {"commit": head.strip(), "dirty": bool(files), "dirty_files": files[:50]}


def validate_envelopes(measures_dir: Path) -> list[dict]:
    """Load and validate every measurement envelope; raise PreconditionError on any failure."""
    from st_measures.envelope import ClaimTested, Measurement

    files = sorted(measures_dir.glob("*.json"))
    if not files:
        raise PreconditionError(f"no measurement envelopes in {measures_dir}")
    out = []
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            d["claims_tested"] = [ClaimTested(**c) for c in d["claims_tested"]]
            Measurement(**d).validate()
        except Exception as exc:
            raise PreconditionError(f"envelope {f.name} does not validate: {exc}") from exc
        out.append(json.loads(f.read_text(encoding="utf-8")))
    return out


# -------------------------------------------------------------------------- public ledger export
FUZZY_KEYS = {"link_tier", "match_tier", "org_link_tier", "tier"}
LINK_LIST_KEYS = {"links", "org_links", "cross_source_links", "same_as"}


def _is_fuzzy(v: Any) -> bool:
    return isinstance(v, str) and v.strip().lower() == "fuzzy"


def has_fuzzy_marker(x: Any) -> bool:
    if isinstance(x, dict):
        return any((k in FUZZY_KEYS and _is_fuzzy(v)) or has_fuzzy_marker(v) for k, v in x.items())
    if isinstance(x, list):
        return any(has_fuzzy_marker(i) for i in x)
    return False


def _strip_fuzzy_links(attrs: dict, stats: dict) -> dict:
    """Remove fuzzy entries from link-annotation lists inside an attributes dict."""
    out = {}
    for k, v in attrs.items():
        if k in LINK_LIST_KEYS and isinstance(v, list):
            kept = [i for i in v if not has_fuzzy_marker(i)]
            stats["fuzzy_link_annotations_removed"] += len(v) - len(kept)
            if kept:
                out[k] = kept
        else:
            out[k] = v
    return out


def _clean_node(node: dict, stats: dict) -> dict | None:
    n = dict(node)
    pseudonymous_person = n.get("type") == "PERSON" and (n.get("attributes") or {}).get("pseudonymous") == "true"
    if n.get("type") == "PSEUDONYMOUS_DONOR" or pseudonymous_person:
        if not PSEUDONYM.fullmatch(n.get("label") or ""):
            return None  # not in the pseudonym form: never ship
        stats["pseudonymised_nodes"] += 1
        return {"type": n["type"], "label": n["label"], "lang": None, "source_key": None,
                "source_key_scheme": None,
                "attributes": {k: v for k, v in (n.get("attributes") or {}).items()
                               if k in {"pseudonymous", "donor_type"}}}
    n["attributes"] = _strip_fuzzy_links(n.get("attributes") or {}, stats)
    return n


def public_ledger(ledger: dict) -> tuple[dict, dict]:
    """Export of the ledger that may ship. Returns (export, stats)."""
    stats = {"dropped_fuzzy_observations": 0, "dropped_fuzzy_entities": 0,
             "fuzzy_link_annotations_removed": 0, "pseudonymised_nodes": 0, "pseudonymised_node_mentions": 0,
             "dropped_bad_pseudonym": 0, "dropped_barred_person_source": 0, "raw_payloads_dropped": 0}

    def merge(local: dict) -> None:
        for k, v in local.items():
            stats[k] += v

    obs_out = []
    for o in ledger["observations"]:
        if o.get("raw"):
            stats["raw_payloads_dropped"] += 1
        o = {k: v for k, v in o.items() if k != "raw"}
        local = {"pseudonymised_nodes": 0, "fuzzy_link_annotations_removed": 0}
        s, ob = _clean_node(o["subject"], local), _clean_node(o["object"], local)
        if s is None or ob is None:
            stats["dropped_bad_pseudonym"] += 1
            continue
        o["subject"], o["object"] = s, ob
        o["attributes"] = _strip_fuzzy_links(o.get("attributes") or {}, local)
        if has_fuzzy_marker(o):  # whatever is left carries a fuzzy marker: not publishable
            stats["dropped_fuzzy_observations"] += 1
            continue
        if o["source_id"] in BARRED_PERSON_SOURCES and (
                ob["type"] == "PERSON"
                or (s["type"] == "PERSON" and o["predicate"] != "SPONSORS_ACCESS_FOR")):
            stats["dropped_barred_person_source"] += 1
            continue
        merge(local)
        obs_out.append(o)
    ent_out = []
    for e in ledger["entity_observations"]:
        local = {"pseudonymised_nodes": 0, "fuzzy_link_annotations_removed": 0}
        n = _clean_node(e["node"], local)
        if n is None:
            stats["dropped_bad_pseudonym"] += 1
            continue
        e = {**e, "node": n}
        if has_fuzzy_marker(e):
            stats["dropped_fuzzy_entities"] += 1
            continue
        if e["source_id"] in BARRED_PERSON_SOURCES and n["type"] == "PERSON":
            stats["dropped_barred_person_source"] += 1
            continue
        merge(local)
        ent_out.append(e)
    export = {"version": ledger.get("version"), "schema": "ledger-public@1",
              "entity_observations": ent_out, "observations": obs_out}
    # `pseudonymised_nodes` counted every occurrence (a donor on both sides of many observations); the published
    # statement is about distinct pseudonyms, so keep both and name them apart.
    stats["pseudonymised_node_mentions"] = stats["pseudonymised_nodes"]
    def is_pseudonym(n: dict) -> bool:
        return n["type"] == "PSEUDONYMOUS_DONOR" or (n["attributes"] or {}).get("pseudonymous") == "true"

    distinct = {e["node"]["label"] for e in ent_out if is_pseudonym(e["node"])}
    for o in obs_out:
        distinct.update(n["label"] for n in (o["subject"], o["object"]) if is_pseudonym(n))
    stats["pseudonymised_nodes"] = len(distinct)
    return export, stats


def write_gz_json(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with open(path, "wb") as fh, gzip.GzipFile(filename="", mode="wb", fileobj=fh, mtime=0,
                                                compresslevel=6) as gz:
        gz.write(raw)


# ------------------------------------------------------------------------------ manifest / zip
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def list_files(bundle: Path) -> list[str]:
    return sorted(p.relative_to(bundle).as_posix() for p in bundle.rglob("*")
                  if p.is_file() and p.name != "MANIFEST.json")


def write_manifest(bundle: Path, meta: dict) -> dict:
    files = [{"path": rel, "sha256": sha256_file(bundle / rel), "bytes": (bundle / rel).stat().st_size}
             for rel in list_files(bundle)]
    manifest = {"schema": "manifest@1", **meta, "files": files}
    (bundle / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    return manifest


def verify_bundle(bundle: Path) -> list[str]:
    """Problems found re-hashing a bundle against its MANIFEST.json (empty list = verified)."""
    mf = json.loads((bundle / "MANIFEST.json").read_text(encoding="utf-8"))
    problems = []
    listed = {f["path"] for f in mf["files"]}
    for f in mf["files"]:
        p = bundle / f["path"]
        if not p.is_file():
            problems.append(f"missing: {f['path']}")
        elif sha256_file(p) != f["sha256"]:
            problems.append(f"checksum differs: {f['path']}")
    for rel in list_files(bundle):
        if rel not in listed:
            problems.append(f"unlisted file: {rel}")
    return problems


def make_zip(bundle: Path, zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in [*list_files(bundle), "MANIFEST.json"]:
            zi = zipfile.ZipInfo(f"{bundle.name}/{rel}", date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, (bundle / rel).read_bytes())


# ---------------------------------------------------------------------------------- text guard
def retraction_hits(text: str, retractions: list[dict]) -> list[str]:
    """Forbidden retraction patterns in ``text``; a line opts out with the rule marker on it or on
    the previous line (same semantics as st_rules.retraction)."""
    lines = text.splitlines()
    marker = "st-rules: quotes-retraction"
    hits = []
    for i, line in enumerate(lines):
        if marker in line or (i > 0 and marker in lines[i - 1]):
            continue
        low = line.lower()
        for r in retractions:
            for pat in r["forbid"]:
                if pat.lower() in low:
                    hits.append(f"line {i + 1}: {r['id']}: {pat!r}")
    return hits


# --------------------------------------------------------------------------------------- main
@dataclass
class Options:
    version: str
    out: Path
    root: Path = REPO
    build_dir: Path | None = None
    ledger: Path | None = None
    allowlist: Path = ALLOWLIST
    allow_dirty: bool = False
    n: int = acc.DEFAULT_N
    seed: int = acc.DEFAULT_SEED
    data_dir: Path | None = None
    rules_runner: Callable[[Path, Path], tuple[int, str]] = default_rules_runner
    git: Callable[[Path], dict] = git_info
    now: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))


def publish(o: Options) -> Path:
    if not re.fullmatch(r"v\d{4}-\d{2}-\d{2}(-[A-Za-z0-9.]+)?", o.version):
        raise PreconditionError(f"version {o.version!r} must look like v2026-12-01")
    root = o.root.resolve()
    build_dir = (o.build_dir or root / "build").resolve()
    ledger_path = (o.ledger or build_dir / "ledger.json").resolve()
    data_dir = (o.data_dir or root / acc.DATA_REL).resolve()

    # 1. preconditions (hard)
    rc, out = o.rules_runner(root, ledger_path)
    if rc != 0:
        raise PreconditionError("publication rules failed (st_rules check --ledger):\n" + out[-2000:])
    measures = validate_envelopes(build_dir / "measures")
    g = o.git(root)
    if g["dirty"] and not o.allow_dirty:
        raise PreconditionError("git working tree is not clean (use --allow-dirty for development builds):\n"
                                + "\n".join(g["dirty_files"][:10]))

    # 2. allowlist
    entries = load_allowlist(o.allowlist)
    layers, repro = load_layers(root)
    validate_allowlist(entries, root, build_dir, layers, repro)
    schema_gate(entries, root)
    retractions = corr.load_retractions(root)

    bundle = (o.out / o.version).resolve()
    if bundle.exists():
        shutil.rmtree(bundle)
    bundle.mkdir(parents=True)

    # copy file entries (allowlist is the only source of files)
    for e in entries:
        if e["origin"] == "generated":
            continue
        dst = bundle / e["dest"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(resolve_source(e, root, build_dir), dst)

    # 3. public ledger
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    export, stats = public_ledger(ledger)
    write_gz_json(export, bundle / "data/ledger_public.json.gz")

    # 5. accuracy (before datasheet so the datasheet can cite it)
    res = acc.run_audit(export["observations"], data_dir, o.n, o.seed)
    cmd = f"python -m st_release.accuracy --ledger build/ledger.json --n {o.n} --seed {o.seed}"
    (bundle / "ACCURACY.md").write_text(acc.render_markdown(res, cmd), encoding="utf-8")

    # 4. coverage + datasheet
    from sl_provenance.sources import SOURCES

    shipped = [e["dest"] for e in entries]
    cov = datasheet.build_coverage(
        export, version=o.version, generated_at=o.now, git_commit=g["commit"], dirty=g["dirty"],
        measures=measures, shipped_files=shipped, export_stats=stats,
        accuracy={k: res[k] for k in ("n_sampled", "seed", "population", "match", "mismatch", "not_found",
                                      "unchecked", "checked", "match_rate", "cp_lower_95", "cp_upper_95",
                                      "strict_cp_lower_95", "confidence")})
    (bundle / "COVERAGE.json").write_text(json.dumps(cov, ensure_ascii=False, indent=1), encoding="utf-8")
    (bundle / "DATASHEET.md").write_text(
        datasheet.render_datasheet(cov, SOURCES, entries), encoding="utf-8")

    present = set(list_files(bundle))
    # the licence travels with the data: LICENSE.md (repo root) must sit at the bundle root
    if "LICENSE.md" not in present or (bundle / "LICENSE.md").read_bytes() != (root / "LICENSE.md").read_bytes():
        raise AllowlistError("LICENSE.md (repo root) must be on the allowlist with dest LICENSE.md and ship unchanged")

    # allowlist closure: every shipped file is listed, every listed file exists
    listed = {e["dest"] for e in entries}
    if present - listed:
        raise AllowlistError(f"files not on the allowlist were produced: {sorted(present - listed)}")
    if listed - present:
        raise AllowlistError(f"allowlisted files missing from the bundle: {sorted(listed - present)}")

    # retracted sentences must not be in shipped prose (generated text and copied docs)
    for rel in sorted(present):
        if rel.endswith(".md"):
            bad = retraction_hits((bundle / rel).read_text(encoding="utf-8"), retractions)
            if bad:
                raise PreconditionError(f"retracted sentence in shipped file {rel}: {bad[:3]}")
    log = (bundle / "docs/CORRECTIONS.md").read_text(encoding="utf-8")
    problems = corr.check(log, retractions)
    if problems:
        raise PreconditionError("correction log incomplete: " + "; ".join(problems))

    # 6. manifest + zip
    write_manifest(bundle, {
        "version": o.version, "generated_at": o.now, "git_commit": g["commit"], "dirty": g["dirty"],
        "allow_dirty": o.allow_dirty, "dirty_files": g["dirty_files"] if g["dirty"] else [],
        "tool_version": TOOL_VERSION, "rules_check": "passed",
        "envelopes_validated": len(measures),
        "allowlist_sha256": hashlib.sha256(o.allowlist.read_bytes()).hexdigest(),
        "ledger_input_sha256": sha256_file(ledger_path),
    })
    bad = verify_bundle(bundle)
    if bad:
        raise PreconditionError(f"bundle failed self-verification: {bad[:5]}")
    make_zip(bundle, bundle.parent / f"{bundle.name}.zip")
    return bundle


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="st_release.publish")
    ap.add_argument("--version", required=True, help="e.g. v2026-12-01")
    ap.add_argument("--out", type=Path, default=Path("build/release"))
    ap.add_argument("--allow-dirty", action="store_true")
    ap.add_argument("--root", type=Path, default=REPO)
    ap.add_argument("--build-dir", type=Path, default=None, help="default <root>/build")
    ap.add_argument("--ledger", type=Path, default=None)
    ap.add_argument("--n", type=int, default=acc.DEFAULT_N)
    ap.add_argument("--seed", type=int, default=acc.DEFAULT_SEED)
    ap.add_argument("--verify", type=Path, default=None, help="verify an existing bundle and exit")
    args = ap.parse_args(argv)
    if args.verify:
        problems = verify_bundle(args.verify)
        for p in problems:
            print(p)
        print("verified" if not problems else f"{len(problems)} problem(s)")
        return 1 if problems else 0
    out = args.out if args.out.is_absolute() else args.root / args.out
    try:
        bundle = publish(Options(version=args.version, out=out, root=args.root, build_dir=args.build_dir,
                                 ledger=args.ledger, allow_dirty=args.allow_dirty, n=args.n, seed=args.seed))
    except (PreconditionError, AllowlistError) as exc:
        print(f"publish refused: {exc}", file=sys.stderr)
        return 2
    mf = json.loads((bundle / "MANIFEST.json").read_text(encoding="utf-8"))
    for f in mf["files"]:
        print(f"{f['bytes']:>12}  {f['path']}")
    print(f"bundle: {bundle}\nzip:    {bundle.parent / (bundle.name + '.zip')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
