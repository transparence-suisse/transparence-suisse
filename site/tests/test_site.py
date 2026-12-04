"""Site tests: build into a temp dir from a release bundle and check the rules that matter.

    PYTHONPATH=release:rules:measures python -m pytest site/tests -q

The bundle is `$ST_BUNDLE`, else the newest build/release/<version>. If none exists the tests are skipped
(build one with `python -m st_release.publish --version vX --allow-dirty`). A small synthetic bundle is
used for the checks that need a case the real bundle does not contain (kit present).
"""

from __future__ import annotations

import gzip  # noqa: F401
import json
import os
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SITE = HERE.parent
REPO = SITE.parent
sys.path.insert(0, str(SITE))
import build as sb  # noqa: E402
import mdlite  # noqa: E402

try:
    from st_rules import numbers as stn
except ImportError:  # pragma: no cover
    stn = None


def _bundle() -> Path | None:
    env = os.environ.get("ST_BUNDLE")
    if env:
        return Path(env)
    return sb.find_bundle(REPO / "build/release")


BUNDLE = _bundle()
pytestmark = pytest.mark.skipif(BUNDLE is None, reason="no release bundle (build/release/<version>)")


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("site")
    sb.build(BUNDLE, out, include_zip=False)
    return out


def pages(root: Path) -> list[Path]:
    return sorted(root.rglob("*.html"))


class Scan(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.lang = None
        self.title = ""
        self.in_title = False
        self.skip = 0
        self.text: list[str] = []
        self.assets: list[str] = []
        self.links: list[str] = []
        self.scripts = 0
        self.h1 = 0
        self.main = 0
        self.unlabelled_tables = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self.in_title = True
        if tag in ("style", "script"):
            self.skip += 1
        if tag == "script":
            self.scripts += 1
        if tag == "h1":
            self.h1 += 1
        if tag == "main":
            self.main += 1
        for k in ("src", "href"):
            v = a.get(k)
            if v is None:
                continue
            if tag in ("link", "script", "img", "source", "iframe", "video", "audio") or k == "src":
                self.assets.append(v)
            elif tag == "a":
                self.links.append(v)
        if tag == "img" and "alt" not in a:
            self.assets.append("IMG-WITHOUT-ALT")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in ("style", "script"):
            self.skip -= 1

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if not self.skip:
            self.text.append(data)


def scan(p: Path) -> Scan:
    s = Scan()
    s.feed(p.read_text(encoding="utf-8"))
    return s


def test_expected_pages(built):
    names = {p.relative_to(built).as_posix() for p in pages(built)}
    for lang in ("", "fr/"):
        for must in ("index.html", "luecken/index.html", "messungen.html", "daten.html", "methode.html", "kit.html"):
            assert lang + must in names
    b = sb.Bundle(BUNDLE)
    for g in b.gaps:
        assert f"luecken/{g}.html" in names and f"fr/luecken/{g}.html" in names
    assert len(b.gaps) >= 1


def test_every_page_has_lang_title_h1_main(built):
    for p in pages(built):
        s = scan(p)
        rel = p.relative_to(built).as_posix()
        assert s.lang == ("fr" if rel.startswith("fr/") else "de"), rel
        assert s.title.strip(), rel
        assert s.h1 == 1, f"{rel}: {s.h1} h1"
        assert s.main == 1, rel
        assert s.scripts == 0, f"{rel}: site must work without JS"


def test_no_external_assets(built):
    for p in pages(built):
        s = scan(p)
        for a in s.assets:
            assert a != "IMG-WITHOUT-ALT"
            assert not re.match(r"(https?:)?//", a), f"{p.name}: external asset {a}"
        css = (built / "static/style.css").read_text(encoding="utf-8")
        assert "@import" not in css and "url(http" not in css
    assert not re.search(r"https?://", (built / "static/style.css").read_text(encoding="utf-8"))


def test_internal_links_resolve(built):
    for p in pages(built):
        s = scan(p)
        for h in s.links + s.assets:
            if re.match(r"(https?:|mailto:|data:)", h) or h.startswith("#"):
                continue
            target = (p.parent / h.split("#")[0]).resolve()
            if h.split("#")[0] == "":
                continue
            if "download/" in h and not target.exists():
                continue  # zip not copied in this test build
            assert target.exists(), f"{p.relative_to(built)}: dead link {h}"


def test_language_switch_and_nav(built):
    for p in pages(built):
        text = p.read_text(encoding="utf-8")
        assert 'hreflang="' in text and 'aria-label="' in text
        assert 'class="skip"' in text


def test_only_bundle_files_feed_the_site():
    src = (SITE / "build.py").read_text(encoding="utf-8").split('"""', 2)[2]  # without the module docstring
    # the repository path of the cited data files appears once, as the target of evidence links (nothing is read)
    assert src.count("harvest/public") == 1 and 'CITED_FILES_DIR = "harvest/public/data"' in src
    assert "ledger.json" not in src
    # the retraction ledger is a guard only: it is read for the list of forbidden strings, nothing else
    assert src.count("retractions.json") == 1


# --------------------------------------------------------------------------------- rule 2: numbers
def _known_numbers(bundle: Path) -> set[str]:
    """Every number the bundle's text files state, plus the percent forms of fractions."""
    known: set[str] = set()
    num = re.compile(r"-?\d+(?:\.\d+)?")
    texts: list[str] = []
    for p in bundle.rglob("*"):
        if p.is_file() and p.suffix in {".json", ".md"}:
            texts.append(p.read_text(encoding="utf-8", errors="replace"))
    for t in texts:
        for m in num.finditer(t):
            s = m.group(0).lstrip("-")
            known.add(s)
            if "." in s:
                known.add(s.rstrip("0").rstrip("."))
                f = float(s)
                for places in (0, 1, 2):
                    v = f"{f * 100:.{places}f}"
                    known.add(v)
                    if "." in v:
                        known.add(v.rstrip("0").rstrip("."))
        if stn:
            for m in stn._NUM.finditer(t):
                known |= stn._candidates(m.group(1), bool(m.group(2)))
    return known


def _visible_text(p: Path) -> str:
    return " ".join(scan(p).text)


def test_every_number_traces_to_the_bundle(built):
    assert stn is not None, "st_rules.numbers is needed (PYTHONPATH=rules)"
    known = _known_numbers(BUNDLE)
    commit = json.loads((BUNDLE / "MANIFEST.json").read_text(encoding="utf-8")).get("git_commit", "")
    bad: list[str] = []
    for p in pages(built):
        if p.name == "rechtliches.html":
            continue  # legal notice: statute articles and a postal address, no published figures
        # git commit hashes (build provenance) are identifiers, not published numbers
        text = re.sub(r"\b(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b", "", _visible_text(p))
        if commit:  # the short hash can be all digits
            text = text.replace(commit[:7], "")
        for tok, _ in stn.scan_text(text, known):
            bad.append(f"{p.relative_to(built)}: {tok}")
    assert not bad, "numbers in no bundle file:\n" + "\n".join(bad[:30])


def test_templates_type_no_numbers():
    """Numbers of three or more digits must not appear in build.py's string tables."""
    src = (SITE / "build.py").read_text(encoding="utf-8")
    table = src.split("T: dict[str, dict[str, str]] = {", 1)[1].split("MEASURE_NAMES", 1)[0]
    assert not re.findall(r"(?<![\w-])\d{3,}(?![\w])", table)
    assert not re.findall(r"\d+[.,]\d+\s*%|\d+\s*%", table)


# ----------------------------------------------------------------------------------- rule 1: names
def _person_names() -> list[str]:
    p = BUNDLE / "data/harvest/politicians.json"
    if not p.is_file():
        p = REPO / "harvest/public/data/politicians.json"
    if not p.is_file():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("politicians", [])
    names: set[str] = set()
    for r in rows:
        if r.get("full_name"):
            names.add(r["full_name"])
        if r.get("first_name") and r.get("last_name"):
            names.add(f'{r["first_name"]} {r["last_name"]}')
            names.add(f'{r["last_name"]}, {r["first_name"]}')
    return sorted(names)


def test_no_person_names(built):
    names = _person_names()
    assert names, "politicians.json not found; cannot check names"
    corpus = "\n".join(_visible_text(p) for p in pages(built))
    hits = [n for n in names if n in corpus]
    assert not hits, f"person names on the site: {hits[:5]}"


def test_no_scores_or_rankings_of_persons(built):
    for p in pages(built):
        if p.name == "daten.html":
            continue  # the correction log names the removed fields in order to say they are gone
        low = _visible_text(p).lower()
        for w in ("influencescore", "impact_rank", "lobby_influence", "party_loyalty_score"):
            assert w not in low


# ------------------------------------------------------------------------------ rule 3: retractions
def test_no_retracted_sentence(built):
    b = sb.Bundle(BUNDLE)
    assert b.forbidden
    for p in pages(built):
        low = _visible_text(p).lower()
        for f in b.forbidden:
            assert f not in low, f"{p.relative_to(built)} carries a retracted sentence: {f!r}"


# ------------------------------------------------------------------------------ rule 5 and caveats
def test_each_measure_shows_claim_baserate_and_caveats(built):
    b = sb.Bundle(BUNDLE)
    t = built / "messungen.html"
    text = t.read_text(encoding="utf-8")
    de = sb.I18n(lang="de")  # German pages show the German text of an English source string

    def shown(src: str) -> str:
        return de.get(src) or src if sb.lg(src) == "en" else src

    for n in sb.PROCUREMENT:
        if n in b.measures:
            env = b.measures[n]
            assert shown(env["base_rate"]["claim_refuted_or_tested"]) in html_unescape(text)
            for c in env["caveats"]:
                assert html_unescape(sb.polish.polish_text(sb.localize_text(shown(c)), "de")) in html_unescape(text)
    for g in b.gaps:
        pg = (built / f"luecken/{g}.html").read_text(encoding="utf-8")
        assert 'class="box caveat"' in pg
        for c in b.measures[g]["caveats"]:
            assert html_unescape(sb.localize_text(c)) in html_unescape(pg)


def html_unescape(s: str) -> str:
    import html
    return html.unescape(s).replace("\u00a0", " ")  # a non-breaking space before % is the same text


def test_no_verdict_words_about_people(built):
    for p in pages(built):
        low = _visible_text(p).lower()
        for w in ("schuldig", "korrupt(?!ion)", "betrüger", "skandal", "coupable", "scandale", "corrompu",
                  "frauduleu", "fraudeur", "escroc", "criminel", "malhonnête", "magouill"):
            # whole words only: "Anschuldigung" (in "Keine Anschuldigung") is not a verdict
            assert not re.search(rf"(?<![a-zäöüéè]){w}", low), f"{p.name}: {w}"


# -------------------------------------------------------------------------------------- the kit
def test_kit_notice_when_not_in_bundle(built):
    b = sb.Bundle(BUNDLE)
    if not b.kit:
        assert "nicht Teil dieses Release" in (built / "kit.html").read_text(encoding="utf-8")


def test_kit_rendered_when_in_bundle(tmp_path):
    fake = tmp_path / "bundle"
    shutil.copytree(BUNDLE, fake, ignore=shutil.ignore_patterns("ledger_public.json.gz", "harvest"))
    (fake / "kit/vorlagen").mkdir(parents=True, exist_ok=True)
    (fake / "kit/README.md").write_text("# Gemeinde-Kit\n\nText mit `Code`.\n\n| a | b |\n|---|---|\n| x | y |\n",
                                        encoding="utf-8")
    (fake / "kit/vorlagen/vergaben.md").write_text("# Vorlage\n\n- eins\n- zwei\n", encoding="utf-8")
    out = tmp_path / "site"
    sb.build(fake, out, include_zip=False)
    text = (out / "kit.html").read_text(encoding="utf-8")
    assert "<table>" in text and "<li>eins</li>" in text and "nicht Teil dieses Release" not in text


# ------------------------------------------------------------------------------------ md converter
def test_markdown_basics():
    h = mdlite.render("# T\n\ntext **b** [x](rel.md) [y](https://e.org)\n\n- a\n  - b\n\n| h |\n|---|\n| 1 |\n")
    assert "<h2" in h and "<strong>b</strong>" in h and "rel.md" not in h
    assert 'href="https://e.org"' in h and "<ul><li>a<ul><li>b</li></ul></li></ul>" in h and "<th" in h
    assert "&lt;script&gt;" in mdlite.render("<script>alert(1)</script>")


def test_build_stops_on_retracted_sentence(tmp_path):
    fake = tmp_path / "bundle"
    shutil.copytree(BUNDLE, fake, ignore=shutil.ignore_patterns("ledger_public.json.gz", "harvest"))
    ds = fake / "DATASHEET.md"
    ds.write_text(ds.read_text(encoding="utf-8") + "\nNo canton disclosed anything, fine.\n", encoding="utf-8")
    b = sb.Bundle(fake)
    if not any("no canton disclose" in f for f in b.forbidden):
        pytest.skip("retraction ledger not at hand")
    out = tmp_path / "site"
    sb.build(fake, out, include_zip=False)  # filtered line: must not raise, must not appear
    assert "no canton disclosed" not in (out / "daten.html").read_text(encoding="utf-8").lower()


# ----------------------------------------------------------------------------- no secrets in the output
SECRET_PATTERNS = re.compile(
    r"AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-ant-[A-Za-z0-9_-]{20,}"
    r"|sk-(?:proj-)?[A-Za-z0-9]{32,}|AIza[0-9A-Za-z_-]{35}|xox[abposr]-[A-Za-z0-9-]{10,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|eyJhbGciOi[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}"
)


def test_built_site_carries_no_secret_shaped_strings(built):
    hits = []
    for p in sorted(built.rglob("*")):
        if p.is_file() and p.suffix in (".html", ".css", ".json", ".txt", ".xml"):
            for m in SECRET_PATTERNS.finditer(p.read_text(encoding="utf-8", errors="replace")):
                hits.append(f"{p.relative_to(built)}: {m.group(0)[:12]}…")
    assert not hits, "secret-shaped strings in the site:\n" + "\n".join(hits)
    assert SECRET_PATTERNS.search("x ghp_" + "a" * 36 + " y")  # sanity: the pattern matches
