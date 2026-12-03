"""French content tests (WP17): coverage, stale entries, number/code preservation, and rule 3 in French.

    PYTHONPATH=release:rules:measures python -m pytest site/tests -q
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SITE = HERE.parent
REPO = SITE.parent
I18N = SITE / "i18n"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SITE))
import build as sb  # noqa: E402
import test_site as ts  # noqa: E402

BUNDLE = ts.BUNDLE
pytestmark = pytest.mark.skipif(BUNDLE is None, reason="no release bundle (build/release/<version>)")


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("site_fr")
    sb.build(BUNDLE, out, include_zip=False)
    return out


def fr_site(table: dict | None = None, tmp: Path | None = None):
    """A Site with the French table (or a modified copy of it); all pages are built in memory."""
    b = sb.Bundle(BUNDLE)
    path = I18N / "fr.json"
    if table is not None:
        path = tmp / "fr.json"
        path.write_text(json.dumps(table, ensure_ascii=False), encoding="utf-8")
    site = sb.Site(b, sb.I18n(path, b.forbidden_fr))
    site.build_all()
    return site


def table() -> dict:
    return json.loads((I18N / "fr.json").read_text(encoding="utf-8"))


TITLE = "Karenzfristen beim Seitenwechsel"
GAP = "fr/luecken/gap_cooling_off.html"


# ------------------------------------------------------------------------------------ coverage
def test_french_content_is_translated():
    site = fr_site()
    done, total = site.i18n.coverage()
    assert total > 200, "French pages should ask for many content strings"
    assert done / total >= 0.95, (
        f"{done}/{total} French content strings translated; run site/i18n/extract.py and translate the rest")
    assert not site.i18n.stale


def test_french_pages_carry_the_translation(built):
    gap = (built / GAP).read_text(encoding="utf-8")
    assert 'lang="fr"' in gap and "Délais de carence" in gap
    assert TITLE not in gap
    assert "Share of contracts with procedure" not in (built / "fr/messungen.html").read_text(encoding="utf-8")
    assert "Fiche technique" in (built / "fr/daten.html").read_text(encoding="utf-8")


def test_german_pages_are_unchanged(built):
    de = (built / "luecken/gap_cooling_off.html").read_text(encoding="utf-8")
    assert TITLE in de and 'lang="de"' in de and "Délais de carence" not in de


def test_stale_and_missing_entries_fall_back_to_the_original(tmp_path):
    t = table()
    key = sb.tkey(TITLE)
    assert key in t and t[key]["src"] == TITLE
    stale = {k: dict(v) for k, v in t.items()}
    stale[key]["src"] = TITLE + " (alt)"          # the source changed after it was translated
    site = fr_site(stale, tmp_path)
    page = next(p for p in site.pages if p.path == GAP)
    assert f'<span lang="de">{TITLE}</span>' in page.body       # the original, marked as German
    assert "Délais de carence lors d" not in page.body.split("<h2>")[0]
    assert TITLE not in site.i18n.table or site.i18n.table[key]["src"] != TITLE
    done, total = site.i18n.coverage()
    assert done < total
    gone = {k: v for k, v in t.items() if k != key}              # no entry at all
    site2 = fr_site(gone, tmp_path)
    assert f'<span lang="de">{TITLE}</span>' in next(p for p in site2.pages if p.path == GAP).body
    empty = {k: dict(v) for k, v in t.items()}
    empty[key]["fr"] = "  "                                       # an entry waiting for its translation
    assert f'<span lang="de">{TITLE}</span>' in next(p for p in fr_site(empty, tmp_path).pages if p.path == GAP).body


def test_translations_keep_numbers_code_and_links():
    def digits(s):
        return sorted(re.findall(r"\d+", s))

    def codes(s):
        return sorted(re.findall(r"`[^`]*`", s))

    def links(s):
        return sorted(re.findall(r"\]\(([^)]*)\)", s))

    bad = []
    for k, v in table().items():
        assert k == sb.tkey(v["src"]), f"key does not match its source: {v['src'][:50]}"
        if v["fr"].strip() and (digits(v["src"]) != digits(v["fr"]) or codes(v["src"]) != codes(v["fr"])
                                or links(v["src"]) != links(v["fr"])):
            bad.append(v["src"][:60])
    assert not bad, f"numbers, code spans or link targets changed in: {bad[:5]}"


def test_extract_reports_few_missing_for_the_current_bundle():
    # Every bundle carries volatile strings (build commit, counts), so a new build always
    # misses a few; they fall back to the original with its lang attribute. Gate at 95 %.
    sys.path.insert(0, str(I18N))
    import extract
    missing, stale, seen = extract.collect(BUNDLE)
    assert len(seen) > 200
    assert len(missing) + len(stale) <= 0.05 * len(seen), sorted(missing)[:10]


# --------------------------------------------------------------------- rule 3 in French
def ledger() -> list[dict]:
    p = REPO / "harvest/scripts/data/retractions.json"
    if not p.is_file():
        pytest.skip("retraction ledger not at hand")
    return json.loads(p.read_text(encoding="utf-8"))["retractions"]


def test_every_retraction_has_french_forbid_phrases():
    fr = {r["id"]: r for r in json.loads((I18N / "retractions_fr.json").read_text(encoding="utf-8"))["retractions"]}
    for r in ledger():
        assert r["id"] in fr, f"retraction {r['id']} has no entry in site/i18n/retractions_fr.json"
        assert fr[r["id"]]["forbid"] and fr[r["id"]].get("claimed_fr")
    assert len(sb.load_fr_forbid()) >= len(ledger())


def test_french_forbid_phrases_do_not_hit_the_french_site(built):
    forbid = sb.load_fr_forbid()
    pages = sorted((built / "fr").rglob("*.html"))
    assert pages
    for p in pages:
        text = sb.norm_fr(" ".join(ts.scan(p).text))
        for f in forbid:
            assert f not in text, f"{p.name}: {f!r}"


def test_translation_of_a_retracted_sentence_stops_the_build(tmp_path):
    key = sb.tkey(TITLE)
    for bad_fr in ("Nos détecteurs retrouvent 11 sur 15 cas",
                   "Le conseil ratifie; la commission décide",
                   "Le conseil  ratifie, la commission décide",
                   "Aucun canton ne publie le financement",
                   "Les registres ne peuvent pas détecter la capture de façon prospective",
                   "Aucun canton n’a de transparence: l’argent des campagnes et des partis avant 2022"):
        t = {k: dict(v) for k, v in table().items()}
        t[key]["fr"] = bad_fr
        with pytest.raises(SystemExit, match="retracted"):
            fr_site(t, tmp_path)


def test_french_page_with_a_retracted_sentence_stops_the_build(tmp_path):
    fake = tmp_path / "bundle"
    shutil.copytree(BUNDLE, fake, ignore=shutil.ignore_patterns("ledger_public.json.gz", "harvest"))
    p = fake / "data/measures/gap_cooling_off.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["results"]["title"] = "Aucun canton ne divulgue rien"            # French source text, no translation involved
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit, match="retracted"):
        sb.build(fake, tmp_path / "site", include_zip=False)


def test_french_source_line_with_a_retracted_sentence_is_omitted(tmp_path):
    fake = tmp_path / "bundle"
    shutil.copytree(BUNDLE, fake, ignore=shutil.ignore_patterns("ledger_public.json.gz", "harvest"))
    shutil.rmtree(fake / "kit", ignore_errors=True)
    (fake / "kit").mkdir()
    (fake / "kit/README.md").write_text("# Kit\n\nPremière ligne.\n\nLe conseil ratifie, la commission décide.\n",
                                        encoding="utf-8")
    sb.build(fake, tmp_path / "site", include_zip=False)
    text = (tmp_path / "site/fr/kit.html").read_text(encoding="utf-8")
    assert "Première ligne" in text and "la commission décide" not in text
