from sl_resolution.text import (
    cologne,
    fold,
    jaro_winkler,
    normalize_org,
    normalize_person,
    surname_token,
)


class TestFold:
    def test_strips_diacritics_and_case(self) -> None:
        assert fold("Müller-Zürich") == "muller zurich"

    def test_eszett(self) -> None:
        assert fold("Straße") == "strasse"


class TestNormalize:
    def test_person_drops_titles(self) -> None:
        assert normalize_person("Dr. Hans Muster") == "hans muster"

    def test_org_drops_legal_form(self) -> None:
        assert normalize_org("Muster Holding AG") == "muster holding"
        assert normalize_org("Exemple Sàrl") == "exemple"

    def test_surname_is_last_token(self) -> None:
        assert surname_token("Hans Peter Muster") == "muster"


class TestCologne:
    def test_umlaut_spelling_variants_match(self) -> None:
        # The whole point: "Müller" and "Mueller" must share a phonetic key.
        assert cologne("Müller") == cologne("Mueller")

    def test_distinct_names_differ(self) -> None:
        assert cologne("Muster") != cologne("Beispiel")


class TestSimilarity:
    def test_identical(self) -> None:
        assert jaro_winkler("muster", "muster") == 1.0

    def test_close(self) -> None:
        assert jaro_winkler("hans muller", "hans mueller") > 0.9

    def test_far(self) -> None:
        assert jaro_winkler("muster", "beispiel") < 0.6
