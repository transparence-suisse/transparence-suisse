"""Flag changes that weaken the test suites, so a person looks at them before they land.

A green suite proves little if a change deleted the test that would have failed. This guard reads a git
diff and lists, for test files only:

- test files deleted, or renamed to a path that is no longer a test file
- added skip, xfail, todo or only markers (pytest, vitest)
- files that lose more assertion lines than they gain
- changed snapshot files

It never edits anything. Exit code 1 means "a person must review these changes", not "the change is
wrong": deleting an obsolete test is fine once someone has checked it.

    python release/st_release/test_guard.py --base <ref> [--head <ref>]   # two commits (CI)
    python release/st_release/test_guard.py --cached                       # staged changes (publish)

Standard library only, so CI can run it without installing anything.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys

TEST_PATH = re.compile(r"(^|/)(tests?/|test_[^/]*\.py$|[^/]*_test\.py$|[^/]*\.test\.[cm]?[jt]s$|conftest\.py$)")
SNAPSHOT_PATH = re.compile(r"(^|/)__snapshots__/|\.snap$")
SKIP_MARKER = re.compile(
    r"pytest\.mark\.(skip|skipif|xfail)\b|pytest\.(skip|xfail)\(|pytest\.importorskip\("
    r"|\b(it|test|describe|suite)\.(skip|todo|only|skipIf|fails)\b|\b(xit|xdescribe|fit|fdescribe)\("
)
ASSERTION = re.compile(r"^\s*assert\b|\bexpect\(|\bassert\.\w+\(|\bpytest\.raises\(|\bself\.assert\w*\(")


def is_test(path: str) -> bool:
    return bool(TEST_PATH.search(path))


def _git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True).stdout


def analyse(name_status: str, patch: str) -> list[str]:
    """Return findings from `git diff --name-status -M` output and a `git diff -U0` patch."""
    findings: list[str] = []
    for line in name_status.splitlines():
        parts = line.split("\t")
        status = parts[0]
        if status.startswith("D") and is_test(parts[1]):
            findings.append(f"deleted test file: {parts[1]}")
        elif status.startswith("R") and is_test(parts[1]) and not is_test(parts[2]):
            findings.append(f"test file renamed out of the test suites: {parts[1]} -> {parts[2]}")
        path = parts[-1]
        if SNAPSHOT_PATH.search(path) and not status.startswith("A"):
            findings.append(f"snapshot changed: {path}")

    path, added, removed = None, 0, 0

    def close() -> None:
        if path and removed > added:
            findings.append(f"assertions removed: {path} ({removed} removed, {added} added)")

    for line in patch.splitlines():
        if line.startswith("+++ "):
            close()
            target = line[4:]
            path = target[2:] if target.startswith("b/") else None
            path = path if path and is_test(path) else None
            added = removed = 0
        elif path is None or line.startswith("--- "):
            continue
        elif line.startswith("+"):
            if SKIP_MARKER.search(line):
                findings.append(f"skip or only marker added: {path}: {line[1:].strip()[:100]}")
            added += bool(ASSERTION.search(line[1:]))
        elif line.startswith("-"):
            removed += bool(ASSERTION.search(line[1:]))
    close()
    return findings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--base")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--cached", action="store_true", help="compare the staged changes with HEAD")
    a = ap.parse_args(argv)
    if a.cached:
        rng = ["--cached"]
    elif a.base and set(a.base) != {"0"}:
        rng = [a.base, a.head]
    else:
        print("test guard: no base to compare with; nothing checked")
        return 0
    findings = analyse(
        _git(a.repo, "diff", "--name-status", "-M", *rng),
        _git(a.repo, "diff", "-U0", "--no-color", "--no-ext-diff", *rng),
    )
    if not findings:
        print("test guard: no deleted, skipped or weakened tests")
        return 0
    print("test guard: these changes weaken the tests; a person must review them before they land:")
    for f in findings:
        print(f"  - {f}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
