"""Randomized tests for the code that turns text into HTML (no extra dependency; fixed seeds, so a failure
always reproduces).

The bundle's documents and the measure texts carry strings that come from public registers. Whatever those
strings contain, the rendered HTML may only hold the tags the renderer itself writes, no event-handler
attributes, and links only to http(s) or mailto. Generated inputs mix Markdown syntax with HTML,
entities, quotes, control characters and link schemes, which is where hand-written escaping usually breaks.
"""

from __future__ import annotations

import random
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SITE))
import build as sb  # noqa: E402
import mdlite  # noqa: E402

SEEDS = range(40)
CASES_PER_SEED = 50

ALLOWED_TAGS = {
    "p", "code", "pre", "a", "strong", "em", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "table",
    "thead", "tbody", "tr", "th", "td", "div", "blockquote", "hr",
}
ALLOWED_ATTRS = {"href", "rel", "id", "class", "role", "tabindex", "aria-label", "scope", "lang"}

TOKENS = [
    "<script>alert(1)</script>", "<img src=x onerror=alert(1)>", "<a href='javascript:alert(1)'>x</a>",
    "\"", "'", "<", ">", "&", "&lt;", "&amp;lt;", "&#60;", "&quot;", "\x00", "\x000\x00", "\x001\x00",
    "\u202e", "\n", "\n\n", "  ", "`", "``", "**", "*", "_", "|", "\\|", "[", "]", "(", ")",
    "[t](https://e.org)", "[t](javascript:alert(1))", "[t](JaVaScRiPt:x)", "[t](mailto:a@b.ch)",
    "[t](https://e.org/\" onmouseover=\"x)", "[t](data:text/html,<b>)", "[<b>](https://e.org)",
    "# ", "## ", "- ", "1. ", "> ", "```", "---", "| a | b |\n|---|---|\n| 1 | 2 |", "<!-- c -->", "<!--",
    "onload=", "style=", "Zürich", "Genève", "50,000", "70.8%", "1531.0", "‘", "’", "«", "»", "–",
]


def _random_text(rng: random.Random) -> str:
    parts = []
    for _ in range(rng.randint(1, 25)):
        if rng.random() < 0.7:
            parts.append(rng.choice(TOKENS))
        else:
            parts.append("".join(rng.choice("abc xyz<>&\"'`*|[]()#-") for _ in range(rng.randint(1, 8))))
    return "".join(parts)


class _Collect(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problems: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            self.problems.append(f"tag <{tag}>")
        for name, value in attrs:
            if name not in ALLOWED_ATTRS:
                self.problems.append(f"attribute {name}= on <{tag}>")
            if name == "href" and not (value or "").startswith(("https://", "http://", "mailto:")):
                self.problems.append(f"href {value!r}")

    handle_startendtag = handle_starttag

    def handle_comment(self, data):
        self.problems.append("comment in output")

    def handle_decl(self, decl):
        self.problems.append(f"declaration {decl!r}")

    def handle_pi(self, data):
        self.problems.append(f"processing instruction {data!r}")


def _problems(out: str) -> list[str]:
    p = _Collect()
    p.feed(out)
    p.close()
    return p.problems


@pytest.mark.parametrize("seed", SEEDS)
def test_markdown_renderer_writes_only_its_own_markup(seed):
    rng = random.Random(seed)
    for _ in range(CASES_PER_SEED):
        text = _random_text(rng)
        out = mdlite.render(text, table_label=_random_text(rng))
        assert not _problems(out), (repr(text), _problems(out))
        assert "\x00" not in out, repr(text)


@pytest.mark.parametrize("seed", SEEDS)
def test_inline_renderer_writes_only_its_own_markup(seed):
    rng = random.Random(1000 + seed)
    for _ in range(CASES_PER_SEED):
        text = _random_text(rng)
        out = mdlite.inline(text)
        assert not _problems(out), (repr(text), _problems(out))


@pytest.mark.parametrize("seed", SEEDS)
def test_number_localisation_keeps_the_markup(seed):
    """localize_html rewrites text nodes only: it must not turn escaped text back into markup."""
    rng = random.Random(2000 + seed)
    for _ in range(CASES_PER_SEED):
        rendered = mdlite.render(_random_text(rng))
        out = sb.localize_html(rendered)
        assert not _problems(out), (repr(rendered), _problems(out))
        assert out.count("<") == rendered.count("<"), repr(rendered)


@pytest.mark.parametrize("seed", SEEDS)
def test_attribute_escape(seed):
    rng = random.Random(3000 + seed)
    for _ in range(CASES_PER_SEED):
        value = _random_text(rng)
        out = f'<p class="{sb.e(value)}">{sb.e(value)}</p>'
        assert _problems(out) == [], repr(value)
        assert not any(c in sb.e(value) for c in "<>\"'"), repr(value)
