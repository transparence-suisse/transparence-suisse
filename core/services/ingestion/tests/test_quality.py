from sl_ingestion.quality import (
    PARLIAMENT_EXPECTATIONS,
    check_output,
    check_rows,
    has_errors,
)


class TestRowChecks:
    def test_good_rows_pass(self) -> None:
        rows = [{"PersonNumber": "1", "InterestName": "Pro Natura"}] * 3
        issues = check_rows("PersonInterest", rows, PARLIAMENT_EXPECTATIONS["PersonInterest"])
        assert not has_errors(issues)

    def test_renamed_field_is_flagged(self) -> None:
        # The exact bug: org name field renamed away from any known alternative.
        rows = [{"PersonNumber": "1", "SomeNewOrgField": "Pro Natura"}] * 3
        issues = check_rows("PersonInterest", rows, PARLIAMENT_EXPECTATIONS["PersonInterest"])
        assert has_errors(issues)
        assert any("renamed/removed" in i.message for i in issues)

    def test_too_few_rows_flagged(self) -> None:
        issues = check_rows(
            "MemberCouncil", [], PARLIAMENT_EXPECTATIONS["MemberCouncil"]
        )
        assert has_errors(issues)


class TestOutputCanary:
    def test_rows_but_no_output_is_error(self) -> None:
        issues = check_output("PersonInterest", rows_seen=1960, observations_produced=0)
        assert has_errors(issues)
        assert "0 observations" in issues[0].message

    def test_healthy_output_passes(self) -> None:
        assert check_output("PersonInterest", rows_seen=1960, observations_produced=1960) == []

    def test_no_rows_no_output_is_ok(self) -> None:
        assert check_output("X", rows_seen=0, observations_produced=0) == []
