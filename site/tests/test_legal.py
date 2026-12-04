"""The legal notice exists only once the responsible party is configured, and then on every language."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SITE = HERE.parent
sys.path.insert(0, str(SITE))
sys.path.insert(0, str(HERE))
import build as sb  # noqa: E402
import legal  # noqa: E402
from test_site import BUNDLE, pages, scan  # noqa: E402

pytestmark = pytest.mark.skipif(BUNDLE is None, reason="no release bundle")

CFG = {"controller": "Verein Beispiel", "address": "Musterweg 1, 3000 Bern", "contact": "kontakt@example.org"}


@pytest.fixture(scope="module")
def built_legal(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("site_legal")
    sb.build(BUNDLE, out, include_zip=False, legal_cfg=CFG)
    return out


def test_load_needs_controller_and_contact(tmp_path):
    p = tmp_path / "legal.json"
    assert legal.load(p) is None
    p.write_text(json.dumps({"controller": "X", "contact": ""}))
    assert legal.load(p) is None
    p.write_text(json.dumps({"controller": " X ", "contact": "a@b.ch"}))
    assert legal.load(p) == {"controller": "X", "address": "", "contact": "a@b.ch"}


def test_no_page_and_no_link_without_config(tmp_path):
    out = tmp_path / "s"
    sb.build(BUNDLE, out, include_zip=False, legal_cfg={})
    assert not list(out.rglob(legal.PATH))
    assert all(legal.PATH not in p.read_text(encoding="utf-8") for p in pages(out))


def test_shipped_config_is_empty_or_complete():
    """Never ship a half-filled config: either no page or a complete one."""
    if legal.CONFIG.is_file():
        raw = json.loads(legal.CONFIG.read_text(encoding="utf-8"))
        filled = [k for k in ("controller", "contact") if str(raw.get(k) or "").strip()]
        assert len(filled) in (0, 2), "legal.json: controller and contact go together"


def test_page_in_both_languages_with_footer_link_everywhere(built_legal):
    for rel in (legal.PATH, "fr/" + legal.PATH):
        p = built_legal / rel
        assert p.is_file(), rel
        s = scan(p)
        assert s.h1 == 1 and s.main == 1
        text = p.read_text(encoding="utf-8")
        assert "Verein Beispiel" in text and 'href="mailto:kontakt@example.org"' in text
        assert "/security/advisories/new" in text
    for p in pages(built_legal):
        assert f'{legal.PATH}"' in p.read_text(encoding="utf-8"), p


def test_footer_links_resolve(built_legal):
    for p in pages(built_legal):
        for href in re.findall(r'href="([^"]*rechtliches\.html)"', p.read_text(encoding="utf-8")):
            assert (p.parent / href).resolve().is_file(), (p, href)


def test_page_states_the_duties_of_the_data_protection_act(built_legal):
    de = (built_legal / legal.PATH).read_text(encoding="utf-8")
    fr = (built_legal / "fr" / legal.PATH).read_text(encoding="utf-8")
    for needle in ("Art. 25 DSG", "Art. 32 DSG", "Art. 31 Abs. 1 DSG", "GitHub", "EDÖB", "keine Cookies"):
        assert needle in de, needle
    for needle in ("art. 25 LPD", "art. 32 LPD", "art. 31, al. 1, LPD", "GitHub", "PFPDT", "ni cookies"):
        assert needle in fr, needle


def test_contact_is_escaped():
    body = legal.body("de", {"controller": "<b>x</b>", "address": "", "contact": "a@b.ch\"><script>"}, "https://r")
    assert "<script>" not in body and "<b>x</b>" not in body
