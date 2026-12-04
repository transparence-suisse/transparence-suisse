"""Accessibility checks that need no browser: structure of every built page, and colour contrast (WCAG 2.2 AA)
of the stylesheet's colour pairs in light and dark mode."""
from __future__ import annotations

import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent
REPO = SITE.parent
import sys  # noqa: E402

sys.path.insert(0, str(SITE))
import build as sb  # noqa: E402

BUNDLE = sb.find_bundle(REPO / "build/release")
VAGUE = {"hier", "ici", "here", "mehr", "plus", "link", "lien", "klicken sie hier", "cliquez ici", "click here"}


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.headings: list[int] = []
        self.ids: list[str] = []
        self.imgs: list[dict] = []
        self.links: list[tuple[str, str]] = []
        self._a: list[str] | None = None
        self.tables = self.th = 0
        self.viewport = False
        self.first_links: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))
        elif tag == "img":
            self.imgs.append(a)
        elif tag == "table":
            self.tables += 1
        elif tag == "th":
            self.th += 1
        elif tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        elif tag == "a":
            self._a = [a.get("href", ""), a.get("aria-label") or ""]
            if len(self.first_links) < 3:
                self.first_links.append(a.get("href", ""))

    def handle_data(self, data):
        if self._a is not None and not self._a[1].strip():
            self._a.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._a is not None:
            self.links.append((self._a[0], (self._a[1] or "".join(self._a[2:])).strip()))
            self._a = None


@pytest.fixture(scope="module")
def parsed(tmp_path_factory):
    # fail rather than skip: a check that quietly does not run is no check
    assert BUNDLE is not None, "no release bundle: build one first (site/build.py --rebuild-bundle)"
    out = tmp_path_factory.mktemp("site")
    sb.build(BUNDLE, out, include_zip=False)
    res = {}
    for f in sorted(out.rglob("*.html")):
        p = Page()
        p.feed(f.read_text(encoding="utf-8"))
        res[str(f.relative_to(out))] = p
    assert res
    return res


def test_one_h1_first_and_no_skipped_heading_levels(parsed):
    bad = []
    for name, p in parsed.items():
        if p.headings.count(1) != 1 or p.headings[0] != 1:
            bad.append(f"{name}: headings start {p.headings[:3]}")
        bad += [f"{name}: h{a} -> h{b}" for a, b in zip(p.headings, p.headings[1:]) if b > a + 1]
    assert not bad, bad


def test_images_have_alt_text(parsed):
    assert not [(n, i.get("src")) for n, p in parsed.items() for i in p.imgs if "alt" not in i]


def test_links_have_a_meaningful_name(parsed):
    bad = [(n, h, t) for n, p in parsed.items() for h, t in p.links if not t or t.lower() in VAGUE]
    assert not bad, bad[:10]


def test_ids_are_unique_per_page(parsed):
    bad = {n: [i for i, c in Counter(p.ids).items() if c > 1] for n, p in parsed.items()}
    assert not {n: d for n, d in bad.items() if d}


def test_tables_have_header_cells(parsed):
    assert not [n for n, p in parsed.items() if p.tables and not p.th]


def test_skip_link_and_viewport(parsed):
    assert not [n for n, p in parsed.items() if not any(h.startswith("#") for h in p.first_links)]
    assert not [n for n, p in parsed.items() if not p.viewport]


# ------------------------------------------------------------------------------------------- contrast
def _luminance(hexcolour: str) -> float:
    h = hexcolour.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _themes() -> dict[str, dict[str, str]]:
    css = (SITE / "static/style.css").read_text(encoding="utf-8")
    light = dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]{6})", css.split("@media (prefers-color-scheme:dark)")[0]))
    dark_block = re.search(r"@media \(prefers-color-scheme:dark\)\{:root\{(.*?)\}\}", css, re.S).group(1)
    dark = {**light, **dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]{6})", dark_block))}
    return {"light": light, "dark": dark}


TEXT_PAIRS = [(fg, bg) for fg in ("ink", "muted", "accent") for bg in ("bg", "soft", "box")] + [("accent-ink", "accent")]
UI_PAIRS = [("accent", "bg"), ("box-edge", "box")]  # focus ring, caveat border: 3:1 (WCAG 1.4.11)


def test_contrast_helper():
    assert round(contrast("#000000", "#ffffff"), 1) == 21.0
    assert contrast("#777777", "#777777") == 1.0


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_text_and_ui_contrast(theme):
    t = _themes()[theme]
    bad = [f"{fg} on {bg}: {contrast(t[fg], t[bg]):.2f}" for fg, bg in TEXT_PAIRS if contrast(t[fg], t[bg]) < 4.5]
    bad += [f"{fg} on {bg}: {contrast(t[fg], t[bg]):.2f}" for fg, bg in UI_PAIRS if contrast(t[fg], t[bg]) < 3]
    assert not bad, bad
