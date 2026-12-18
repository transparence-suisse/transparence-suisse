"""WP33 content tests (third test round): extends test_content_quality.py with the defects found by reading the
built pages. Same fixtures: the pages are built from the newest release bundle (skipped when there is none)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import build as sb  # noqa: E402
import test_site as ts  # noqa: E402
# `built` is a pytest fixture imported from test_content_quality; pyflakes reads each use as a redefinition
from test_content_quality import built, page_files, prose  # noqa: E402,F401

pytestmark = pytest.mark.skipif(ts.BUNDLE is None, reason="no release bundle (build/release/<version>)")


def _bundle_json(rel: str):
    return json.loads((ts.BUNDLE / rel).read_text(encoding="utf-8"))


def _pre(lang: str) -> str:
    return "fr/" if lang == "fr" else ""


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_gap_and_measures_pages_state_the_same_withheld_numbers(built, lang):
    """WP33-1: the procurement gap page and the measures page read the withheld-supplier coverage from procurement.json."""
    cov = _bundle_json("data/harvest/procurement.json")["coverage"]
    n, chf = sb.fint(cov["suppliers_withheld_contracts"]), sb.fint(cov["suppliers_withheld_chf"])
    gap = prose(built / _pre(lang) / "luecken/gap_procurement_below_threshold_ocds.html")
    meas = prose(built / _pre(lang) / "messungen.html")
    for name, t in (("gap", gap), ("measures", meas)):
        assert n in t, (name, n)
        assert chf in t, (name, chf)


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_roll_call_votes_show_the_meaning_of_yes_and_no(built, lang):
    """WP33-4: never 'Ja 88, Nein 79' without the meaning of Yes and No from the vote record."""
    yes = "Ja" if lang == "de" else "oui"
    seen = 0
    for p in sorted((built / _pre(lang) / "luecken").glob("gap_*.html")):
        t = prose(p)
        assert not re.search(rf"\b{yes} \d+, ", t), p.name
        seen += len(re.findall(rf"{yes} \(= ", t))
    assert seen > 10
    sh = prose(built / _pre(lang) / "luecken/gap_member_shareholdings.html")
    i = sh.index("2013-03-22")
    assert ("Ablehnung der Motion" if lang == "de" else "rejet de la motion") in sh[i:i + 400]


def test_intercantonal_gap_keeps_not_found_and_not_checked_apart(built):
    """WP33-5: 'not found' and 'not checked' are stated separately; 'unverified' is never presented as absent."""
    env = _bundle_json("data/measures/intercantonal_publication.json")["results"]["per_field"]
    t = prose(built / "luecken/gap_intercantonal_level.html")
    reg, fin = env["interest_register"], env["finances"]
    assert f"bei {reg['not_found']} gesucht und nicht gefunden, bei {reg['unverified']} nicht geprüft" in t
    assert f"bei {fin['unverified']} wurde sie nicht geprüft" in t
    assert not re.search(r"hat 0 ein Verzeichnis, \d+ eine Rechnung", t)


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_year_table_adds_up_to_the_total_with_a_row_without_year(built, lang):
    """WP33-6b: the rows of the year table (including 'no year') add up to the contracts of the federal list."""
    res = _bundle_json("data/measures/procurement_direct_awards.json")["results"]
    rows = res["federal_pooled_by_year"]
    assert sum(r["contracts"] for r in rows.values()) == res["federal_pooled"]["contracts"]
    # since the 2025 serial dates are read (December 2026) every contract has a year; the row appears only when some lack one
    if "no_year" in rows:
        t = prose(built / _pre(lang) / "messungen.html")
        assert ("ohne Jahr" if lang == "de" else "sans année") in t
        assert sb.fint(rows["no_year"]["contracts"]) in t


def test_base_of_the_two_unit_counts_is_explained_on_the_measures_page(built):
    """WP33-6a: the direct-award measure counts Vergabestellen with all contracts, the concentration measure
    Einheiten with named-supplier contracts; both texts say so."""
    t = prose(built / "messungen.html")
    d = _bundle_json("data/measures/procurement_direct_awards.json")["base_rate"]["population"]
    c = _bundle_json("data/measures/procurement_supplier_concentration.json")["base_rate"]["population"]
    n_d, n_c = int(d.split()[0]), int(c.split()[0])
    assert n_d != n_c
    assert f"{n_d} Vergabestellen" in t and f"{n_c} Einheiten" in t and "ohne Lieferantennamen mitgezählt" in t


def test_repeat_pairs_sentence_states_how_many_simulations_reach_the_observed_count(built):
    """WP33-9: k of 200 simulations reach or exceed the observed repeat count, from the data."""
    r = _bundle_json("data/measures/procurement_supplier_concentration.json")["results"]["repeat_direct_award_pairs"]
    t = prose(built / "messungen.html")
    assert f"{r['null_global_popularity']['sims_ge_observed']} von 200 bundesweiten" in t


JARGON = [r"coverage\.candidates", r"Registry-UID", r"Rolle 'mitglied'", r"Mandat\(e\)", r"\bLedger\b",
          r"Messhülle|Messumschlag|enveloppe de mesure", r"Passgebende|parrain de badge|membre parrain",
          r"Positivliste|Allowlist|allowlist|liste blanche", r"Respondent", r"V-PIB", r"Geschäftsführung",
          r"build/measures", r"refutations\.json", r"procurement_findings\.json", r"Stufe fuzzy|niveau fuzzy",
          r"lead, retired", r"lokaler Ordner", r"Quellen-ID", r"\bunklar\b"]


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_no_jargon_of_the_codebase_in_prose(built, lang):
    """WP33-8: one term per concept; no internal word of the codebase in visible prose (code spans excluded)."""
    for p in page_files(built, lang):
        t = prose(p)
        for pat in JARGON:
            m = re.search(pat, t)
            assert not m, f"{p.relative_to(built)}: {pat!r}: {t[max(0, m.start() - 60):m.end() + 40]!r}"


def test_french_pages_use_french_abbreviations_and_words(built):
    """WP33-7: LParl, LMP, OMP, LCo, LTrans, ORInt...; 'procédure de gré à gré'; 'état d'avancement'."""
    for p in page_files(built, "fr"):
        t = prose(p)
        for pat in (r"\b(ParlG|BöB|VöB|VlG|BGÖ|RVOG|BPR|VPiB|V-PIB)\b", r"[Ff]reihändig", r"Statusverlauf"):
            m = re.search(pat, t)
            assert not m, f"{p.relative_to(built)}: {pat!r}: {t[max(0, m.start() - 50):m.end() + 30]!r}"


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_no_greater_equal_sign_and_no_breaking_space_before_percent(built, lang):
    """WP33-10: '>=' never in prose; a non-breaking space between a number and '%'."""
    for p in page_files(built, lang):
        t = prose(p)
        assert ">=" not in t, p.name
        m = re.search(r"\d %", t)
        assert not m, f"{p.relative_to(built)}: {t[max(0, m.start() - 30):m.end() + 10]!r}"


def test_french_typography_is_set_by_the_renderer(built):
    """Narrow no-break space before : ; ? ! and » and after «; typographic apostrophe (set in site/polish.py)."""
    nn = " "
    for p in page_files(built, "fr"):
        t = prose(p)
        m = re.search(r"[A-Za-zéèàç)]:\s", t)
        assert not m, (p.name, t[max(0, m.start() - 20):m.end() + 10] if m else "")
        for m in re.finditer(r"«(.)", t):
            assert m.group(1) == nn, (p.name, t[max(0, m.start() - 20):m.end() + 20])
        for m in re.finditer(r"(.)»", t):
            assert m.group(1) == nn, (p.name, t[max(0, m.start() - 20):m.end() + 20])
        assert not re.search(r"[A-Za-zÀ-ÿ]'[A-Za-zÀ-ÿ]", t), p.name


def test_polish_unit_examples():
    import polish
    assert polish.polish_text("Anteil 72,3 % und 3 Mandat(e)", "de") == "Anteil 72,3 % und 3 Mandate"
    assert polish.polish_text("1 Mandat(e)", "de") == "1 Mandat"
    assert polish.polish_text("Stellen mit >= 20 Verträgen", "de") == "Stellen mit mindestens 20 Verträgen"
    assert polish.polish_text("Voir l'art. 5 ParlG: «oui»", "fr") == "Voir l’art. 5 LParl : « oui »"
    assert polish.polish_text("Freihändiges Verfahren (art. 21 BöB)", "fr") == "procédure de gré à gré (art. 21 LMP)"
    assert polish.drop_empty_headings("<h2>A</h2><h2>B</h2><p>x</p>") == "<h2>B</h2><p>x</p>"
    assert polish.drop_empty_headings("<h2>A</h2><h3>B</h3><p>x</p>") == "<h2>A</h2><h3>B</h3><p>x</p>"


def test_headings_do_not_skip_a_level(built):
    for p in sorted(built.rglob("*.html")):
        levels = [int(x) for x in re.findall(r"<h([1-6])\b", p.read_text(encoding="utf-8"))]
        for a, b in zip(levels, levels[1:]):
            assert b <= a + 1, f"{p.relative_to(built)}: h{a} then h{b}"


def test_no_empty_headings_anywhere(built):
    for p in sorted(built.rglob("*.html")):
        t = p.read_text(encoding="utf-8")
        for m in re.finditer(r"<h([1-6])[^>]*>(.*?)</h\1>\s*(?=<h([1-6])|</section>|</div>|</main>)", t, re.S):
            nxt = m.group(3)
            assert not (nxt is None or int(nxt) <= int(m.group(1))), f"{p.relative_to(built)}: empty heading {m.group(2)!r}"


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_kit_shows_no_raw_null_and_no_link_to_a_folder_that_is_not_in_the_bundle(built, lang):
    page = built / _pre(lang) / "kit.html"
    assert not re.search(r"\bnull\b", prose(page))
    assert 'href="tools/' not in page.read_text(encoding="utf-8")


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_evidence_table_has_a_header_for_every_column(built, lang):
    for p in sorted((built / _pre(lang) / "luecken").glob("gap_*.html")):
        for m in re.finditer(r"<thead><tr>(.*?)</tr></thead>", p.read_text(encoding="utf-8"), re.S):
            assert not re.search(r"<th[^>]*></th>", m.group(1)), p.name


def test_quartiles_are_percent_and_the_seed_is_not_shown(built):
    t = prose(built / "messungen.html")
    assert not re.search(r"Quartil\s*0,\d{4}", t)
    assert "20’240’611" not in t and "20240611" not in t
    assert re.search(r"1\. Quartil\s*[\d,]+ %", t)


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_consultation_headline_states_its_scope_and_reads_the_measure(built, lang):
    """WP33-2: the number on the start page names the rule regime (opened since 1 April 2016) and equals the measure."""
    r = _bundle_json("data/measures/consultation_periods.json")["results"]["regimes"]
    t = prose(built / _pre(lang) / "index.html")
    assert ("1. April 2016" if lang == "de" else "1er avril 2016") in t
    assert f"{r['vlg_2016']['pct_below_minimum']:.1f}".replace(".", ",") + " %" in t
    assert "72,3" not in t
    g = prose(built / _pre(lang) / "luecken/gap_legislative_footprint.html")
    for k in ("vlg_2005", "vlg_2016"):
        assert f"{r[k]['pct_below_minimum']:.1f}".replace(".", ",") + " %" in g
    assert "72,3" not in g and "Ferienbereinigung" not in g


def test_retraction_placeholder_says_why_and_never_quotes():
    import mdlite
    out = mdlite.render("ok line\nthe bad claim\nnext", omit=lambda ln: "bad claim" in ln, omitted=sb.OMITTED["de"],
                        omitted_lang="de")
    assert "zurückgezogene Aussage; Wortlaut wird nicht wiederholt" in out and "bad claim" not in out
    assert sb.OMITTED["fr"] == "[affirmation retirée ; formulation non reprise]"


def test_no_bare_ellipsis_placeholder_on_any_page(built):
    for p in sorted(built.rglob("*.html")):
        assert "[…]" not in p.read_text(encoding="utf-8"), p.name


def test_reform_history_does_not_repeat_the_status_as_outcome(built):
    """Round 4: a business without an adoption status showed 'Status: Erledigt; erledigt'."""
    for p in (built / "luecken").glob("*.html"):
        t = prose(p)
        assert not re.search(r"Erledigt; erledigt|Hängig; hängig", t), p.name


def test_every_page_has_a_strict_content_security_policy(built):
    """Publication hardening: no scripts, no inline styles, no external resources; the CSP says so."""
    for p in built.rglob("*.html"):
        h = p.read_text(encoding="utf-8")
        assert "default-src 'none'; style-src 'self'" in h, p.name
        assert "<script" not in h and 'style="' not in h and "<style" not in h, p.name
        assert not re.search(r'<(?:img|link)[^>]+(?:src|href)="https?://', h), p.name
