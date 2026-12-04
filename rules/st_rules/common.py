"""Shared types and repo discovery."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Violation:
    rule: str
    file: str  # path relative to the repo root (or as given)
    line: int
    message: str

    def __str__(self) -> str:
        return f"{self.rule} {self.file}:{self.line} {self.message}"


def unreadable(rule: str, file: str, err: Exception) -> Violation:
    """A file a rule cannot read or parse has not been checked, so it fails the rule instead of passing it."""
    return Violation(rule, file, 1, f"cannot be read or parsed, so it was not checked: {type(err).__name__}: "
                                    f"{str(err).splitlines()[0] if str(err) else ''}")


def find_root(start: Path | None = None) -> Path:
    """Locate the monorepo root: $ST_RULES_ROOT, else walk up to a dir with CLAUDE.md + harvest/."""
    env = os.environ.get("ST_RULES_ROOT")
    if env:
        return Path(env).resolve()
    here = (start or Path(__file__)).resolve()
    for p in [here, *here.parents]:
        if (p / "CLAUDE.md").is_file() and (p / "harvest").is_dir():
            return p
    raise RuntimeError("repo root not found; pass --root or set ST_RULES_ROOT")


def rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def published_pages(root: Path) -> list[Path]:
    """Text the public site is made of: the sources of site/ (templates, styles and the
    French translation file; the retraction translations are not included because that
    file quotes retractions in order to forbid them) plus every page of a built site
    (build/site/**/*.html) when one exists. The legacy harvest/public/*.html front end
    is gone and is not scanned."""
    out: list[Path] = []
    site = root / "site"
    if site.is_dir():
        for name in ("build.py", "mdlite.py"):
            if (site / name).is_file():
                out.append(site / name)
        static = site / "static"
        if static.is_dir():
            out += [p for p in sorted(static.rglob("*")) if p.is_file()
                    and p.suffix in {".html", ".css", ".js", ".xml", ".txt", ".md", ".json"}]
        fr = site / "i18n" / "fr.json"
        if fr.is_file():
            out.append(fr)
    built = root / "build" / "site"
    if built.is_dir():
        out += sorted(built.rglob("*.html"))
    return out
