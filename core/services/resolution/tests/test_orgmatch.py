"""Regression cases ported from harvest/scripts/findings.test.mjs ("the organisation matcher
rejects the pairs that produced false positives") and harvest/scripts/lib/orgmatch.mjs.

Every must-not-match pair is a join that once produced, or would have produced, a false statement
about a named person. Keep this list append-only.
"""

import pytest

from sl_resolution.orgmatch import before_address, keys, norm, places_in, same_body
from sl_resolution.text import normalize_org

MUST_NOT_MATCH = [
    ("Gewerbeverband Berner KMU", "Schweizerischer Gewerbeverband (sgv), Bern"),  # cantonal/national
    ("Klima-Allianz Schweiz", "Cinéconomie Allianz"),  # joined on "Allianz"
    ("Fédération romande des consommateurs", "Fédération romande immobilière, Lausanne"),
    ("Amnesty International / Section suisse", "Lenkungsgremium International Certification Bio (ICB)"),
    ("Farner Consulting AG", "DRHD Consulting AG"),  # joined on "Consulting"
    ("Spitex Schweiz", "Association Spitex privée Suisse (ASPS)"),  # umbrella vs private providers
    ("Hauseigentümerverband Zürich", "Hauseigentümerverband Schweiz"),  # section vs national
    ("Auto AG Uri", "Autogewerbeverband Schweiz"),  # joined on "Auto"
    ("Aargauischer Gewerbeverband", "Schweizerischer Gewerbeverband"),
    ("Lignum Holzwirtschaft Bern", "LIGNUM - Holzwirtschaft Schweiz"),
    # place name is a disqualifier, never an identifier; single-token names need literal containment
    ("ETH Zürich", "Zürich Versicherungsgesellschaft AG"),
    ("Wilhelm AG Bern", "TCS Sektion Bern"),
    ("Tozzo AG Aargau", "TCS Aargau"),
    ("Frutiger SA Vaud", "PLR Vaud"),
    ("bio-familia AG Nahrungsmittel", "Pro Familia Schweiz"),
    ("Global IT AG", "Swiss Institute for Global Affairs (SIGA)"),
]

MUST_MATCH = [
    ("SSC, Swiss Shippers’ Council", "Swiss Shippers' Council"),  # leading abbreviation
    ("Pro Familia Schweiz", "Pro Familia Suisse, Berne"),  # trailing city IS an address
    ("Glasfasernetz Schweiz", "Glasfasernetz Schweiz, Bern"),
    ("Swiss Medtech", "SWISS MEDTECH - Schweizer Medizintechnikverband"),
    ("LIGNUM - Holzwirtschaft Schweiz", "Lignum Holzwirtschaft Schweiz"),
    ("Hauseigentümerverband Schweiz", "Hauseigentümerverband (HEV) Schweiz, Zürich"),
]

# Found by reading merged clusters of the real 130k-observation ledger (resolution_report.md).
MUST_NOT_MATCH += [
    ("Eidgenössische Kommission für Denkmalpflege (EKD)", "Eidgenössische Kommission für Frauenfragen (EKF)"),
    ("BAP Ingenieure AG", "BBS Ingenieure AG"),  # 18 "... Architekten AG" firms once formed one cluster
    ("3B Architekten AG", "ASP Architekten AG"),
    ("Groupement CGR", "Groupement CSD-BG II"),  # procurement consortia
    ("Keller AG, Basel", "Keller AG, Bern"),  # two head offices, two firms
    ("Delta Electronics (Switzerland) AG", "Samsung Electronics Switzerland GmbH"),
    ("Rohn Elektro-Unternehmen AG", "Unternehmen"),
    ("Verband öffentlicher Verkehr (VÖV), Bern", "IG Öffentlicher Verkehr Wil"),
    ("Forum des consommateurs", "Fédération romande des consommateurs"),
    ("Institut International des droits de l’enfant IDE", "Office de l’Ombudsman des droits de l’enfant Suisse"),
    ("Letzte Aktualisierung: 01.05.2025", "Letzte Aktualisierung: 25.09.2025"),
    ("Basel Landschaft", "Amt für Justizvollzug Basel-Landschaft"),
    ("T-FORCE Company", "US Air Force FMS"),
    ("BK (PARL,BR,BK)", "BR (PARL,BR,BK)"),
    ("Ingenieurgemeinschaft E+B+S", "Ingenieurgemeinschaft SG 3+"),
    ("Groupement FAKT p.a. AFRY Suisse SA", "FAKT AG, Prüf- und Ingenieurzentrum Augrabenstrasse 9"),
    ("Casafair Mittelland", "Casafair"),  # regional section vs national body
    ("Mieterinnen- und Mieterverband Ostschweiz", "Mieterinnen- und Mieterverband Schweiz"),
    ("Generalsekretariat", "Generalsekretariat SVP Schweiz"),  # a unit name, not a body
    ("ACTIONS EN SANTE PUBLIQUE c/o Me Maude Riedo, avocate, Ochsne", "Avocate, Bienne"),
    ("Beratungsstelle Unfallverhütung Landwirtschaft BUL", "Beratungsstelle für Unfallverhütung (BFU)"),
]
MUST_MATCH += [
    ("Keller AG, Basel", "Keller AG"),  # head office on one side only
    ("Schweizerischer Gewerkschaftsbund (SGB)", "SGB - Schweizerischer Gewerkschaftsbund"),
    ("IG Detailhandel Schweiz (IG)", "Interessengemeinschaft Detailhandel"),
    ("Association Suisse d’Assurances ASA", "Association suisse d'assurances"),
    ("Stiftung Landschaftsschutz Schweiz (SL)", "Landschaftsschutz"),
]


def test_common_tokens_alone_do_not_justify_a_match() -> None:
    assert same_body("Rheinwerk Stiftung", "Rheinwerk")
    assert not same_body("Rheinwerk Stiftung", "Rheinwerk", common=frozenset({"rheinwerk"}))


@pytest.mark.parametrize(("a", "b"), MUST_NOT_MATCH)
def test_must_not_match(a: str, b: str) -> None:
    assert not same_body(a, b)
    assert not same_body(b, a)


@pytest.mark.parametrize(("a", "b"), MUST_MATCH)
def test_must_match(a: str, b: str) -> None:
    assert same_body(a, b)
    assert same_body(b, a)


class TestSektionHandling:
    """ADR-0012: JS ``beforeAddress`` stripped ", Sektion Basel" before the canton guard."""

    def test_sektion_tail_is_not_an_address(self) -> None:
        assert before_address("Schweizer Alpen-Club, Sektion Basel") == (
            "Schweizer Alpen-Club, Sektion Basel"
        )
        assert places_in("Schweizer Alpen-Club, Sektion Basel") == {"basel"}

    def test_section_does_not_join_national_body(self) -> None:
        assert not same_body("Touring Club, Sektion Basel", "Touring Club Schweiz")
        assert not same_body("Pro Natura, Sektion Bern", "Pro Natura Schweiz")

    def test_two_sections_of_different_cantons_differ(self) -> None:
        assert not same_body("Pro Natura Sektion Basel", "Pro Natura Sektion Bern")

    def test_same_section_matches_itself_across_forms(self) -> None:
        assert same_body("Pro Natura, Sektion Basel", "Pro Natura Sektion Basel")

    def test_normalize_org_keeps_section_scope(self) -> None:
        assert normalize_org("Pro Natura, Sektion Basel") != normalize_org("Pro Natura")
        assert "basel" in normalize_org("Pro Natura, Sektion Basel")

    def test_bare_place_and_postcode_tails_are_addresses(self) -> None:
        assert before_address("Pro Familia Suisse, Berne") == "Pro Familia Suisse"
        assert before_address("Muster AG, 3000 Bern") == "Muster AG"
        assert before_address("Muster AG, Bahnhofstrasse 4") == "Muster AG"
        assert before_address("Muster, Basel-Stadt") == "Muster"
        assert before_address("Muster, St. Gallen") == "Muster"


class TestNormalizeOrgLegalForms:
    @pytest.mark.parametrize(
        "label",
        [
            "Muster AG",
            "Muster Aktiengesellschaft",
            "Muster SA",
            "Muster S.A.",
            "Muster Société Anonyme",
            "Muster Società anonima",
            "Muster GmbH",
            "Muster Gesellschaft mit beschränkter Haftung",
            "Muster Sàrl",
            "Muster S.à r.l.",
            "Muster Sagl",
            "Muster Société à responsabilité limitée",
            "Muster, Bern",
            "Muster (MU)",
        ],
    )
    def test_suffix_variants_collapse(self, label: str) -> None:
        assert normalize_org(label) == "muster"

    def test_does_not_strip_identifying_words(self) -> None:
        assert normalize_org("Muster Stiftung") == "muster stiftung"
        assert normalize_org("Gemeindeverband") != normalize_org("Gewerbeverband")


def test_helpers() -> None:
    assert norm("Zürich Ünter") == "zurich unter"
    assert keys("Hauseigentümerverband Zürich") == {"hauseigentumerverband"}
    assert places_in("Hauseigentümerverband Zürich") == {"zurich"}


class TestCareOf:
    def test_c_o_host_is_a_different_organisation(self) -> None:
        assert not same_body("ARGE Elektro Nordrampe c/o EWA-energieUri AG", "EWA-energieUri AG")
        assert not same_body("Groupement SG p.a. Gruner Stucky SA", "Stucky SA")
        assert before_address("Ingenieurgemeinschaft EHA c/o B + S AG") == "Ingenieurgemeinschaft EHA"

    def test_same_consortium_with_and_without_host_matches(self) -> None:
        assert same_body("Ingenieurgemeinschaft EHA", "Ingenieurgemeinschaft EHA c/o B + S AG")


# Audit false merges (docs/merge/audit_orgmatch.md): UID oracle showed distinct UIDs.
AUDIT_FALSE_MERGES = [
    ("F.G. Pfister Stiftung", "Pfister & Netzwerk"),
    ("F.G. Pfister Stiftung", "Pfister & Netzwerk, Zug"),
    ("H. Theiler GmbH", "Theiler Landschaft GmbH"),
    ("Rahn AG", "Rahn-Stiftung"),
    ("Rahn AG, Zürich", "Rahn-Stiftung"),
    ("F.G. Pfister", "H. Pfister"),  # different initials before the same surname
    ("Muster GmbH Verein", "Muster Stiftung"),
]
POSITIVE_CONTROLS = [
    ("Schweizerischer Bauernverband", "Schweizer Bauernverband (SBV)"),
    ("Muster AG", "Muster SA"),
    ("Rahn AG", "Rahn AG, Zürich"),
    ("Muster Sàrl", "Muster GmbH"),
]


@pytest.mark.parametrize(("a", "b"), AUDIT_FALSE_MERGES)
def test_audit_false_merges_blocked(a: str, b: str) -> None:
    assert not same_body(a, b)
    assert not same_body(b, a)


@pytest.mark.parametrize(("a", "b"), POSITIVE_CONTROLS)
def test_blocking_keeps_positive_controls(a: str, b: str) -> None:
    assert same_body(a, b)
    assert same_body(b, a)
