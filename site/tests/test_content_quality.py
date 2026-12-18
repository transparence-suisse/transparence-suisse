"""Content-quality tests (WP29): defects that were found by reading the built pages.

    PYTHONPATH=release:rules:measures python -m pytest site/tests/test_content_quality.py -q

Each test names the defect it would have caught: a future "Stand" date, run-internal phrases, English sentences
on German pages, duplicate ids, empty lists, a heading directly followed by a heading of the same level, a
percentage above 100 or off by a factor of 100 from the data, raw data keys or repository paths in prose.
"""

from __future__ import annotations

import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import build as sb  # noqa: E402
import labels  # noqa: E402
import test_site as ts  # noqa: E402

pytestmark = pytest.mark.skipif(ts.BUNDLE is None, reason="no release bundle (build/release/<version>)")


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("site_quality")
    sb.build(ts.BUNDLE, out, include_zip=False)
    return out


def page_files(root: Path, lang: str) -> list[Path]:
    fs = sorted(root.rglob("*.html"))
    fr = [f for f in fs if "fr" in f.relative_to(root).parts[:1]]
    return fr if lang == "fr" else [f for f in fs if f not in fr]


def text_of(p: Path) -> str:
    return " ".join(ts.scan(p).text).replace("\u00a0", " ")  # the non-breaking space before % reads as a space


class Structure(HTMLParser):
    """Collects ids, empty lists, heading order and text blocks with their language."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: list[str] = []
        self.empty_lists: list[str] = []
        self.heading_pairs: list[tuple[str, str]] = []
        self.blocks: list[tuple[str, str]] = []  # (lang, text) of p / li / td blocks
        self.en_elements = 0
        self.table_cells: list[str] = []
        self._stack: list[tuple[str, str]] = []  # (tag, lang)
        self._lists: list[list[bool]] = []
        self._last_heading: str | None = None
        self._buf: list[str] = []
        self._block_tag: str | None = None
        self._cell = False

    def _lang(self) -> str:
        for _, lang in reversed(self._stack):
            if lang:
                return lang
        return ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        if a.get("lang") == "en" and tag != "html":
            self.en_elements += 1
        if tag in ("ul", "ol"):
            self._lists.append([False])
        if tag == "li" and self._lists:
            self._lists[-1][0] = True
        if re.fullmatch(r"h[1-6]", tag):
            if self._last_heading == tag:
                self.heading_pairs.append((tag, "same level directly after the previous heading"))
            self._last_heading = tag
        elif tag not in ("div", "section", "span", "a", "strong", "em", "code", "br", "thead", "tbody", "tr", "th"):
            self._last_heading = None
        if tag in ("p", "li", "td", "th") and self._block_tag is None:
            self._block_tag, self._buf = tag, []
        if tag == "td":
            self._cell = True
        self._stack.append((tag, a.get("lang", "")))

    def handle_endtag(self, tag):
        if tag in ("ul", "ol") and self._lists:
            if not self._lists.pop()[0]:
                self.empty_lists.append(tag)
        if tag == self._block_tag:
            self.blocks.append((self._lang(), " ".join("".join(self._buf).split())))
            if tag == "td":
                self.table_cells.append(" ".join("".join(self._buf).split()))
            self._block_tag = None
        while self._stack and self._stack[-1][0] != tag:
            self._stack.pop()
        if self._stack:
            self._stack.pop()

    def handle_data(self, data):
        if data.strip():
            if self._last_heading and not self._stack_in_heading():
                self._last_heading = None
        if self._block_tag:
            self._buf.append(data)

    def _stack_in_heading(self) -> bool:
        return any(re.fullmatch(r"h[1-6]", t) for t, _ in self._stack)


def structure(p: Path) -> Structure:
    s = Structure()
    s.feed(p.read_text(encoding="utf-8"))
    return s


# --------------------------------------------------------------------------------------- dates
def test_no_stand_date_in_the_future(built):
    """A legal reference must show the version in force on the retrieval date, never a version not yet in force."""
    manifest = json.loads((ts.BUNDLE / "MANIFEST.json").read_text(encoding="utf-8"))
    built_on = manifest["generated_at"][:10]
    pat = re.compile(r"(?:Stand|Fassung vom|état au|version du)\s+(\d{4}-\d\d-\d\d)")
    seen = 0
    for p in sorted(built.rglob("*.html")):
        for m in pat.finditer(text_of(p)):
            seen += 1
            assert m.group(1) <= built_on, f"{p.name}: {m.group(0)} is after the build date {built_on}"
    assert seen, "no dated legal reference found: the test would pass vacuously"


def test_no_run_internal_phrases(built):
    bad = ("in diesem Lauf", "nicht aufgelöst", "dans cette exécution", "in this run", "in diesem Durchlauf")
    for p in sorted(built.rglob("*.html")):
        low = text_of(p).lower()
        for ph in bad:
            assert ph not in low, f"{p.name}: run-internal phrase {ph!r}"


# --------------------------------------------------------------------------------------- language
EN_WORDS = re.compile(r"\b(the|is|are|of|and|not|that|with|for|which|this|from|be|has|have|only|by)\b", re.I)


def english_sentences(blocks: list[tuple[str, str]]) -> list[str]:
    out = []
    for lang, txt in blocks:
        if len(txt.split()) >= 7 and len(EN_WORDS.findall(txt)) >= 3 and sb.lg(txt) == "en":
            out.append(f"[{lang or '?'}] {txt[:120]}")
    return out


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_no_english_text_on_german_and_french_pages(built, lang):
    for p in page_files(built, lang):
        st = structure(p)
        assert st.en_elements == 0, f"{p.name}: {st.en_elements} element(s) left in English"
        bad = english_sentences(st.blocks)
        assert not bad, f"{p.name}: English sentences: {bad[:3]}"


def test_brand_name_is_the_same_in_all_languages(built):
    for p in sorted(built.rglob("*.html")):
        t = text_of(p)
        assert "Transparenz Schweiz" not in t, p.name
        assert "Transparence Suisse" in t, p.name


# --------------------------------------------------------------------------------------- structure
def test_ids_are_unique_on_every_page(built):
    for p in sorted(built.rglob("*.html")):
        ids = structure(p).ids
        dup = sorted({i for i in ids if ids.count(i) > 1})
        assert not dup, f"{p.name}: duplicate ids {dup}"


def test_no_empty_lists(built):
    for p in sorted(built.rglob("*.html")):
        assert not structure(p).empty_lists, f"{p.name}: empty <ul>/<ol>"


def test_no_heading_directly_followed_by_a_heading_of_the_same_level(built):
    for p in sorted(built.rglob("*.html")):
        assert not structure(p).heading_pairs, f"{p.name}: {structure(p).heading_pairs}"


def test_no_empty_sections_on_measures_page(built):
    for rel in ("messungen.html", "fr/messungen.html"):
        html_ = (built / rel).read_text(encoding="utf-8")
        for m in re.finditer(r"<h4[^>]*>(.*?)</h4>\s*(<h[1-4][^>]*>|</section>)", html_, re.S):
            raise AssertionError(f"{rel}: heading {m.group(1)!r} has no content")


# --------------------------------------------------------------------------------------- numbers
def percentages_outside_excess_columns(html_: str) -> list[tuple[str, float]]:
    """(text, value) of every percentage in the page; cells of a relative-excess column (a ratio that may
    exceed 100 %) are left out."""
    skip_cols = ("Überschuss", "Excédent")

    def table(m: re.Match) -> str:
        t = m.group(0)
        heads = [re.sub(r"<[^>]+>", "", h) for h in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)]
        keep = []
        for row in re.findall(r"<tr>(.*?)</tr>", t, re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
            if cells and any(w in re.sub(r"<[^>]+>", "", cells[0]) for w in skip_cols):
                continue  # a key-value row about a relative excess
            keep += [c for i, c in enumerate(cells)
                     if not (i < len(heads) and any(w in heads[i] for w in skip_cols))]
        return " ".join(keep)

    flat = re.sub(r"(?s)<table.*?</table>", table, html_)
    flat = re.sub(r"<[^>]+>", " ", flat)
    out = []
    for m in re.finditer(r"(\d[\d’]*(?:[.,]\d+)?)\s*%", flat):
        out.append((m.group(0), float(m.group(1).replace("’", "").replace(",", "."))))
    return out


def test_no_percentage_above_100(built):
    for p in sorted(built.rglob("*.html")):
        for txt, v in percentages_outside_excess_columns(p.read_text(encoding="utf-8")):
            assert v <= 100, f"{p.name}: {txt}"


def test_percent_keys_are_shown_as_percent_not_times_100():
    """Keys with `pct` hold a percentage already (0.29 means 0.29 %); other share keys hold fractions."""
    assert sb.fval("share_of_all_mandates_pct", 0.29) == "0,29 %"
    assert sb.fval("share_of_mps_with_a_mandate_pct", 8.4) == "8,4 %"
    assert sb.fval("presidency_or_management_share_of_all_mandates_pct", 20.26) == "20,26 %"
    assert sb.fval("share_value", 0.196) == "19,6 %"
    assert sb.fval("federal_share_of_all_mandates_pct", 0.01) == "0,01 %"


def test_soe_boards_percentages_match_the_data(built):
    env = json.loads((ts.BUNDLE / "data/measures/soe_boards.json").read_text(encoding="utf-8"))
    page = text_of(built / "messungen.html")
    for k, v in env["base_rate"].items():
        if k.endswith("_pct") and isinstance(v, (int, float)):
            assert sb.fpct_value(float(v)) in page, f"{k} = {v} not shown as {sb.fpct_value(float(v))}"
    # 22 of 7578 is 0.29 %, never 29 %
    soe, allm = env["base_rate"]["soe_mandates"], env["base_rate"]["all_mandates"]
    assert abs(env["base_rate"]["share_of_all_mandates_pct"] - 100 * soe / allm) < 0.01


# --------------------------------------------------------------------------------------- prose
def test_no_raw_data_keys_or_repository_paths(built):
    key = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)+$")
    for p in sorted(built.rglob("*.html")):
        st = structure(p)
        for cell in st.table_cells:
            assert not key.match(cell), f"{p.name}: raw key {cell!r} in a table"
        t = text_of(p)
        for pat in ("harvest/public", "harvest/scripts", "harvest/README"):
            assert pat not in t, f"{p.name}: internal path {pat}"


def test_no_raw_source_ids_in_prose(built):
    ids = set(labels.SOURCES)
    for p in sorted(built.rglob("*.html")):
        if p.name == "kit.html" or "kit" in p.name:
            continue
        t = re.sub(r"[\w.]+\.json", "", text_of(p))
        for sid in ids:
            if "_" in sid:
                assert not re.search(rf"(?<![\w-]){sid}(?![\w-])", t), f"{p.name}: raw source id {sid}"


def test_every_source_id_in_the_bundle_has_a_human_name(built):
    b = sb.Bundle(ts.BUNDLE)
    used = {s for env in b.measures.values() for s in env["sources"]}
    assert used <= set(labels.SOURCES), used - set(labels.SOURCES)


def test_every_measure_table_key_has_a_label():
    b = sb.Bundle(ts.BUNDLE)
    missing = set()
    shown = set(sb.PROCUREMENT) | {"soe_boards", "subsidies_share_of_spending", "intercantonal_publication",
                                   "intercantonal_consultations", "consultation_periods"}
    for name, env in b.measures.items():
        if name not in shown:
            continue
        res, br = env["results"], env["base_rate"]
        keys = set()
        for d in (res, br, res.get("federal_pooled") or {}):
            keys |= {k for k, v in d.items() if isinstance(v, (int, float, str)) and not isinstance(v, bool)}
        for d in (res.get("federal_pooled_by_year") or {}).values():
            keys |= set(d)
        for key in ("departments", "thresholds"):
            for row in res.get(key) or []:
                keys |= set(row)
        keys |= {k for k, v in br.items() if k.endswith("quantiles")}
        missing |= {k for k in keys if "_" in k and k not in labels.KEYS and not k.startswith(("p", "q"))
                    and re.fullmatch(r"[a-z0-9_]+", k)}
    # only keys that are rendered matter; those of the kv tables
    assert not {k for k in missing if k.endswith(("_pct", "_share", "_count", "_chf"))}, missing


def test_gap_count_on_measures_page_is_derived(built):
    b = sb.Bundle(ts.BUNDLE)
    t = text_of(built / "messungen.html")
    assert f"Die {len(b.gaps)} Lückenmessungen" in t
    assert not re.search(r"\bneun\b", t)


def test_french_statute_citations_are_french(built):
    html_ = (built / "fr/luecken/gap_procurement_below_threshold_ocds.html").read_text(encoding="utf-8")
    assert "LMP art. 16 et annexe 4" in html_
    ic = (built / "fr/luecken/gap_intercantonal_level.html").read_text(encoding="utf-8")
    assert "LTrans art. 2 et 6" in ic
    assert "Convention sur la Conférence des gouvernements cantonaux" in ic
    for p in page_files(built, "fr"):
        if p.parent.name != "luecken":
            continue
        for m in re.finditer(r"<h2>Base juridique</h2><ul>(.*?)</ul>", p.read_text(encoding="utf-8"), re.S):
            for ref in re.findall(r"<strong>(.*?)</strong>", m.group(1)):
                assert not re.search(r"\b(BöB|VöB|ParlG|BGÖ|BPR|VlG|VPiB)\b", re.sub(r"<[^>]+>", "", ref)), ref


def test_gap_pages_with_no_reform_history_say_so(built):
    t = text_of(built / "luecken/gap_intercantonal_level.html")
    assert "keine früheren Reformgeschäfte" in t
    assert "nach Art: ." not in t


def test_cooling_off_numbers_agree(built):
    t = text_of(built / "luecken/gap_cooling_off.html")
    # the sentence states the census of the occupation register (3 von 235 in September, 7 von 239 in December 2026)
    lx = json.loads((Path(__file__).resolve().parents[2] / "measures/st_measures/data/lead_extracts.json").read_text(encoding="utf-8"))
    vals = lx["files"]["occupation_findings.json"]["values"]
    assert re.search(rf"\b{vals['census.rows_carrying_an_end_date']} von {sb.fint(vals['census.rows'])}\b", t)


def test_translation_coverage_is_at_least_99_percent():
    b = sb.Bundle(ts.BUNDLE)
    site = sb.Site(b)
    site.build_all()
    for tr in (site.i18n, site.i18n_de):
        done, total = tr.coverage()
        assert total == 0 or done / total >= 0.99, f"{tr.lang}: {done}/{total}"


# ------------------------------------------------------------------ WP30: internal references and number format
def prose(p: Path, tables: bool = True) -> str:
    """Visible text of a page without code, preformatted text and links to data files (evidence links). With
    `tables=False` the table cells (numbers there are formatted from data, decimals with a comma) are left out."""
    t = p.read_text(encoding="utf-8")
    if not tables:
        t = re.sub(r"(?s)<table.*?</table>", " ", t)
    t = re.sub(r"(?s)<(code|pre|style|script|title)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r'(?s)<a [^>]*href="[^"]*\.json"[^>]*>.*?</a>', " ", t)
    return html.unescape(re.sub(r"<[^>]+>", " ", t))


INTERNAL = {
    "snake_case token": re.compile(r"(?<![\w/.])[a-z]+(?:_[a-z0-9]+)+\b"),
    "commit hash": re.compile(r"(?<![\w-])(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}(?![\w-])"),
    "file path": re.compile(r"[\w/-]+\.(?:md|py|mjs)\b|\bdocs/\S+|\bCLAUDE\b"),
    "decision record id": re.compile(r"\bADR-\d+"),
    "planning document": re.compile(r"MERGE_PLAN|STRATEGY|random\.Random|Zefix-Anker|group_alignment"),
}


def test_no_internal_references_in_prose(built):
    """Paths, ADR ids, commit hashes, snake_case field names and planning quotes are never visible prose. Data files
    are cited in code or as links (traceability)."""
    for p in sorted(built.rglob("*.html")):
        t = prose(p)
        for what, pat in INTERNAL.items():
            m = pat.search(t)
            assert not m, f"{p.relative_to(built)}: {what}: {t[max(0, m.start() - 40):m.end() + 40]!r}"


EN_NUMBER = [
    ("thousands comma", re.compile(r"(?<![\w.,/-])[1-9]\d{0,2}(?:,\d{3})+(?!\d)")),
    ("decimal point before percent", re.compile(r"\d\.\d+\s?%")),
    ("decimal point before a unit word", re.compile(r"\d\.\d+ (?:Prozent|pour cent|Prozentpunkte)")),
    ("percent without space", re.compile(r"\d%")),
    ("long integer without separator", re.compile(r"(?<![\w.,/#:’-])\d{5,}(?![\w.,’-])")),
    ("decimal point", re.compile(r"(?<![\w.,/’-])\d+\.\d{1,4}(?![\w.,]|-\d)")),
]


@pytest.mark.parametrize("lang", ["de", "fr"])
def test_numbers_use_swiss_format_on_german_and_french_pages(built, lang):
    """50’000, 70,8 %, 1531,0: never 50,000, 70.8%, 1531.0. Years, dates, statute numbers and Curia Vista numbers
    (24.4235) are not numbers in this sense."""
    for p in page_files(built, lang):
        for what, pat in EN_NUMBER:
            t = prose(p, tables=what not in ("thousands comma", "decimal point"))
            for m in pat.finditer(t):
                tok = m.group(0)
                if what == "decimal point" and (re.fullmatch(r"\d{2}\.\d{3,4}", tok) or sb.systematic_before(t[:m.start()])):
                    continue
                raise AssertionError(f"{p.relative_to(built)}: {what}: {t[max(0, m.start() - 50):m.end() + 30]!r}")


def test_localize_text_examples():
    f = sb.localize_text
    assert f("CHF 50,000 and 1,378 contracts") == "CHF 50’000 and 1’378 contracts"
    assert f("lower bound 98.78% (0% to 70.8%)") == "lower bound 98,78 % (0 % to 70,8 %)"
    assert f("1531.0 and 39.17 Prozent") == "1531,0 and 39,17 Prozent"
    assert f("126715 observations") == "126’715 observations"
    for keep in ("Geschäft 24.4235", "SR 172.056.1", "iSR 1.2-2", "2026-12-02", "Art. 21 Abs. 1", "09.486", "Art. 8.1",
                 "SAR 150.700", "bGS 133.1", "RB 2.2711", "SG 153.260"):
        assert f(keep) == keep, keep


# ------------------------------------------------------------------ WP30: content
def measure_env(name: str) -> dict:
    return json.loads((ts.BUNDLE / f"data/measures/{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("lang,rel", [("de", "messungen.html"), ("fr", "fr/messungen.html")])
def test_supplier_concentration_shows_the_withheld_coverage(built, lang, rel):
    cov = measure_env("procurement_supplier_concentration")["coverage"]
    page = (built / rel).read_text(encoding="utf-8")
    sec = page[page.index('id="m-procurement_supplier_concentration"'):page.index('id="m-procurement_threshold_bunching"')]
    h = "Abdeckung" if lang == "de" else "Couverture"
    assert f"<h4>{h}</h4>" in sec
    text = html.unescape(re.sub(r"<[^>]+>", " ", sb.localize_html(sec)))
    assert sb.localize_text(sb.fint(cov["suppliers_withheld_contracts"])) in text
    assert sb.fpct(cov["suppliers_withheld_share_of_contracts"]) in text
    assert sb.fint(cov["suppliers_withheld_chf"]) in text
    assert sb.fpct(cov["suppliers_withheld_share_of_chf"]) in text
    assert ("nur über Lieferanten mit veröffentlichtem Namen" in text) or ("sur les fournisseurs dont le nom est publié" in text)
    assert "Einzelunternehmen" not in text and "fournisseur est retenu" not in page


def test_direct_awards_and_procurement_gap_carry_the_withheld_note(built):
    cov = measure_env("procurement_direct_awards")["coverage"]
    page = text_of(built / "messungen.html")
    assert sb.fint(cov["suppliers_withheld_contracts"]) in page
    gap = text_of(built / "luecken/gap_procurement_below_threshold_ocds.html")
    n = measure_env("gap_procurement_below_threshold_ocds")
    ev = {x["id"]: x for x in n["results"]["evidence"]}
    assert sb.fint(ev["pr_withheld"]["value"]) in gap
    assert "Lieferantenname nicht veröffentlicht" in gap


def test_group_secretariat_count_and_share_have_one_stated_base(built):
    env = measure_env("gap_group_secretariat_funding")
    ev = {x["id"]: x for x in env["results"]["evidence"]}
    groups, subject = ev["grp_company_groups"]["value"], ev["grp_subject"]["value"]
    assert abs(ev["grp_company_share"]["value"] - groups / subject) < 1e-9
    page = text_of(built / "luecken/gap_group_secretariat_funding.html")
    assert sb.fpct(groups / subject) in page
    assert "an allen untersuchten Gruppen" in page


def test_register_versioning_names_what_each_relationship_count_covers(built):
    env = measure_env("gap_register_versioning")
    ev = {x["id"]: x for x in env["results"]["evidence"]}
    assert ev["bh_rel"]["value"] > ev["bh_rel3"]["value"]  # at least one version vs at least three versions
    page = text_of(built / "luecken/gap_register_versioning.html")
    assert "mindestens einer rekonstruierten Version" in page and "mindestens drei" in page


def test_shareholdings_cites_the_norm_in_force(built):
    page = text_of(built / "luecken/gap_member_shareholdings.html")
    assert "OR Art. 734d" in page and "seit dem 1. Januar 2023 aufgehoben" in page
    assert "OR Art. 663c" not in page


def test_lexfind_link_is_the_working_one(built):
    for rel in ("luecken/gap_intercantonal_level.html", "fr/luecken/gap_intercantonal_level.html"):
        h = (built / rel).read_text(encoding="utf-8")
        assert 'href="https://www.lexfind.ch/tol/34564/de"' in h
        assert 'tol/34564"' not in h


def test_data_files_are_cited_as_links_to_the_repository_at_the_release_commit(built):
    commit = sb.Bundle(ts.BUNDLE).manifest["git_commit"]
    for rel in ("luecken/gap_intervention_drafting.html", "fr/luecken/gap_intervention_drafting.html"):
        h = (built / rel).read_text(encoding="utf-8")
        # leads.json stays local; its cited scalars come from the committed snapshot
        assert f'href="{sb.REPO_URL}/blob/{commit}/measures/st_measures/data/lead_extracts.json"' in h
        assert "harvest/public/data/leads.json" not in h
    ic = (built / "fr/luecken/gap_intercantonal_level.html").read_text(encoding="utf-8")
    assert 'href="../../download/measures/intercantonal_consultations.json"' in ic  # bundle files link to the download


def test_no_english_phrase_left_on_german_and_french_gap_pages(built):
    for rel in ("luecken/gap_intervention_drafting.html", "fr/luecken/gap_intervention_drafting.html",
                "luecken/gap_procurement_below_threshold_ocds.html", "fr/luecken/gap_procurement_below_threshold_ocds.html"):
        t = text_of(built / rel)
        assert "Who drafted" not in t and "publishes every contract" not in t, rel


def test_french_kit_has_french_templates_and_no_german_sentence(built):
    fr = (built / "fr/kit.html").read_text(encoding="utf-8")
    de = (built / "kit.html").read_text(encoding="utf-8")
    assert "Freundliche Grüsse" not in fr and "Sehr geehrte Damen und Herren" not in fr
    assert "Veuillez agréer" in fr
    frt = html.unescape(fr).replace("’", "'")
    for frag in ("contrats avec des conseillers externes", "terrains et l'aménagement des zones", "liens d'intérêts de l'exécutif"):
        assert frag in frt, frag
    assert "Veuillez agréer" not in de and "Freundliche Grüsse" in de
    assert "Kosten und Gebühren" not in re.sub(r"(?s)<[^>]+>", " ", fr)


def test_no_correction_ids_or_hashes_on_the_data_page(built):
    for rel in ("daten.html", "fr/daten.html"):
        t = prose(built / rel)
        for bad in ("benchmark-eleven-of-fifteen", "wp28-", "wp7-", "9d68618", "aa61dc8", "ADR-"):
            assert bad not in t, (rel, bad)


def test_french_tables_do_not_show_german_yes_no(built):
    t = (built / "fr/messungen.html").read_text(encoding="utf-8")
    assert not re.search(r"<td[^>]*>(ja|nein)</td>", t)
