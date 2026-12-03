from sl_resolution import build_org_scorer, build_person_scorer
from sl_resolution.text import cologne, normalize_org, normalize_person


def person_features(name: str, birth: str = "", canton: str = "") -> dict[str, str]:
    surname = name.split()[-1]
    return {
        "full_norm": normalize_person(name),
        "surname_phon": cologne(surname),
        "birth_year": birth,
        "canton": canton,
    }


def org_features(name: str) -> dict[str, str]:
    n = normalize_org(name)
    return {"name_norm": n, "name_phon": cologne(n.split()[0] if n else "")}


class TestPersonScorer:
    def test_strong_match_is_near_certain(self) -> None:
        scorer = build_person_scorer()
        a = person_features("Hans Muster", birth="1965", canton="zurich")
        b = person_features("Hans Muster", birth="1965", canton="zurich")
        assert scorer.score(a, b).probability > 0.99

    def test_name_and_phonetic_only_is_plausible(self) -> None:
        scorer = build_person_scorer()
        # umlaut spelling variant, no birth/canton corroboration
        s = scorer.score(person_features("Hans Müller"), person_features("Hans Mueller"))
        assert 0.5 < s.probability < 0.99

    def test_different_people_are_rejected(self) -> None:
        scorer = build_person_scorer()
        s = scorer.score(
            person_features("Hans Muster", birth="1965"),
            person_features("Maria Beispiel", birth="1980"),
        )
        assert s.probability < 0.05

    def test_score_is_explainable(self) -> None:
        scorer = build_person_scorer()
        s = scorer.score(person_features("Hans Muster"), person_features("Hans Muster"))
        assert set(s.contributions) == {"full_name", "surname_phonetic", "birth_year", "canton"}
        # surname phonetic match contributes positive weight
        assert s.contributions["surname_phonetic"][1] > 0


class TestOrgScorer:
    def test_distinct_orgs_rejected(self) -> None:
        scorer = build_org_scorer()
        s = scorer.score(org_features("Muster Holding AG"), org_features("Beispiel Stiftung"))
        assert s.probability < 0.1
