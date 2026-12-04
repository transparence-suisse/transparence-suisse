"""Small mutation tester: do the tests notice when the code is wrong?

Coverage says a line ran; it does not say a test would fail if the line were wrong. This tool makes one
small change at a time to a module (flip a comparison, swap and/or, drop a `not`, change a constant,
swap + and -), runs the given tests, and lists every change the tests did not catch ("survivors").
A survivor is either a missing test or an equivalent change that cannot alter behaviour; a person decides
which.

    python -m st_release.mutate rules/st_rules/person_metrics.py rules/tests/test_person_metrics.py

The module is changed in place and restored after every run, also on errors or Ctrl-C. It refuses to run
on a file with uncommitted changes, so `git checkout -- <file>` is always a safe way back. No dependencies
beyond pytest; slow by design (one test run per mutant), so it runs by hand, not in CI.
"""
from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

CMP_SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
            ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
BIN_SWAP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}


@dataclass
class Mutant:
    line: int
    what: str
    source: str


class _Sites(ast.NodeVisitor):
    """Collect (node, field, description) for every place one mutation can be made."""

    def __init__(self) -> None:
        self.sites: list[tuple[ast.AST, str, str]] = []

    def visit_Compare(self, n: ast.Compare) -> None:
        for i, op in enumerate(n.ops):
            if type(op) in CMP_SWAP:
                self.sites.append((n, f"cmp{i}", f"{type(op).__name__} -> {CMP_SWAP[type(op)].__name__}"))
        self.generic_visit(n)

    def visit_BoolOp(self, n: ast.BoolOp) -> None:
        self.sites.append((n, "boolop", "and -> or" if isinstance(n.op, ast.And) else "or -> and"))
        self.generic_visit(n)

    def visit_UnaryOp(self, n: ast.UnaryOp) -> None:
        if isinstance(n.op, ast.Not):
            self.sites.append((n, "not", "drop not"))
        self.generic_visit(n)

    def visit_BinOp(self, n: ast.BinOp) -> None:
        if type(n.op) in BIN_SWAP:
            self.sites.append((n, "binop", f"{type(n.op).__name__} -> {BIN_SWAP[type(n.op)].__name__}"))
        self.generic_visit(n)

    def visit_Constant(self, n: ast.Constant) -> None:
        if isinstance(n.value, bool):
            self.sites.append((n, "const", f"{n.value} -> {not n.value}"))
        elif isinstance(n.value, (int, float)):
            self.sites.append((n, "const", f"{n.value} -> {n.value + 1}"))

    # docstrings and other bare string expressions carry no behaviour
    def visit_Expr(self, n: ast.Expr) -> None:
        if not (isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)):
            self.generic_visit(n)


def _apply(node: ast.AST, field: str) -> None:
    if field.startswith("cmp"):
        i = int(field[3:])
        node.ops[i] = CMP_SWAP[type(node.ops[i])]()
    elif field == "boolop":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
    elif field == "binop":
        node.op = BIN_SWAP[type(node.op)]()
    elif field == "const":
        node.value = (not node.value) if isinstance(node.value, bool) else node.value + 1


def _drop_not(tree: ast.AST, target: ast.UnaryOp) -> None:
    for parent in ast.walk(tree):
        for name, value in ast.iter_fields(parent):
            if value is target:
                setattr(parent, name, target.operand)
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    if item is target:
                        value[i] = target.operand


def mutants(source: str) -> list[Mutant]:
    """Every single-change variant of `source` that still compiles."""
    count = len(_collect(ast.parse(source)))
    out: list[Mutant] = []
    for k in range(count):
        tree = ast.parse(source)  # fresh tree per mutant; the k-th site is the same node in each parse
        node, field, what = _collect(tree)[k]
        if field == "not":
            _drop_not(tree, node)
        else:
            _apply(node, field)
        ast.fix_missing_locations(tree)
        out.append(Mutant(node.lineno, what, ast.unparse(tree)))
    return out


def _collect(tree: ast.AST) -> list[tuple[ast.AST, str, str]]:
    v = _Sites()
    v.visit(tree)
    return v.sites


def run(module: Path, tests: list[str], timeout: int = 300, python: str = sys.executable) -> tuple[int, list[Mutant]]:
    original = module.read_text()
    found = mutants(original)
    survivors: list[Mutant] = []
    cmd = [python, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *tests]
    try:
        for i, m in enumerate(found, 1):
            module.write_text(m.source)
            try:
                r = subprocess.run(cmd, capture_output=True, timeout=timeout)
                caught = r.returncode != 0
            except subprocess.TimeoutExpired:
                caught = True
            if not caught:
                survivors.append(m)
            print(f"\r{i}/{len(found)} mutants, {len(survivors)} survived", end="", file=sys.stderr, flush=True)
    finally:
        module.write_text(original)
        print(file=sys.stderr)
    return len(found), survivors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("module", type=Path)
    ap.add_argument("tests", nargs="+")
    ap.add_argument("--timeout", type=int, default=300)
    a = ap.parse_args(argv)
    dirty = subprocess.run(["git", "status", "--porcelain", "--", str(a.module)], capture_output=True, text=True)
    if dirty.stdout.strip():
        print(f"{a.module} has uncommitted changes; commit them first so it can always be restored from git")
        return 2
    baseline = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *a.tests],
                              capture_output=True)
    if baseline.returncode != 0:
        print("the tests fail without any mutation; fix them first")
        return 2
    total, survivors = run(a.module, a.tests, a.timeout)
    killed = total - len(survivors)
    score = 100.0 * killed / total if total else 100.0
    print(f"{a.module}: {killed}/{total} mutants caught ({score:.1f} %)")
    lines = a.module.read_text().splitlines()
    for m in survivors:
        print(f"  survived line {m.line}: {m.what}   | {lines[m.line - 1].strip()[:90]}")
    return 0 if not survivors else 1


if __name__ == "__main__":
    sys.exit(main())
