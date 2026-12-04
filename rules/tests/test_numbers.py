from st_rules import numbers

from conftest import write_json


def test_flags_unknown_numbers_and_skips_known_and_noise(mini):
    write_json(mini / "harvest/public/data/a.json", {"n": 1595, "share": 0.516, "x": "12345"})
    (mini / "README.md").write_text(
        "We saw 1,595 slots, 51.6% discussed, 4,321 unknown, 77% too.\n"
        "Year 2026, ADR-0008, version 12 are ignored.\n")
    got = {v.message.split()[0] for v in numbers.check(mini)}
    assert got == {"4,321", "77%"}


def test_never_blocks_and_is_capped(mini):
    (mini / "README.md").write_text(" ".join(f"{1000 + i}" for i in range(80)))
    vs = numbers.check(mini)
    assert len(vs) == numbers.TOP == 30
    assert all(v.rule == "numbers-in-prose" for v in vs)


def test_cli_exit_code_ignores_warnings(mini, capsys):
    from st_rules import cli
    (mini / "README.md").write_text("There are 9,999 things.\n")
    assert cli.main(["check", "--root", str(mini)]) == 0
    out = capsys.readouterr().out
    assert "warning: numbers-in-prose" in out


# Matching details (added after a mutation-testing pass showed them untested).

def _unknown(mini, data, prose):
    write_json(mini / "harvest/public/data/a.json", data)
    (mini / "README.md").write_text(prose + "\n")
    return {v.message.split()[0] for v in numbers.check(mini)}


def test_percentages_match_fractions_at_every_stored_precision(mini):
    assert _unknown(mini, {"v": 0.516234}, "Share 51.6234%.") == set()   # six decimals
    assert _unknown(mini, {"v": 0.5162}, "Share 51.6234%.") == set()     # four
    assert _unknown(mini, {"v": 0.516}, "Share 51.62%.") == set()        # three
    assert _unknown(mini, {"v": 0.52}, "Share 51.62%.") == set()         # two
    assert _unknown(mini, {"v": 0.517}, "Share 51.6%.") == {"51.6%"}


def test_trailing_zeros_match_both_ways(mini):
    assert _unknown(mini, {"v": "12.50"}, "Rate 12.5%.") == set()
    assert _unknown(mini, {"v": 130}, "We counted 130.0 units.") == set()


def test_short_numbers_and_padded_ids_are_ignored_but_three_digits_count(mini):
    assert _unknown(mini, {}, "Only 12 cases, id 0815.") == set()
    assert _unknown(mini, {}, "Exactly 123 cases.") == {"123"}


def test_reference_prefix_at_the_start_of_the_text(mini):
    assert _unknown(mini, {}, "ISO 27001 applies.") == set()
    assert _unknown(mini, {}, "Art. 123 applies.") == set()
