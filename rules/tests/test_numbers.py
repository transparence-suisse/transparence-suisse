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
    assert len(vs) == numbers.TOP
    assert all(v.rule == "numbers-in-prose" for v in vs)


def test_cli_exit_code_ignores_warnings(mini, capsys):
    from st_rules import cli
    (mini / "README.md").write_text("There are 9,999 things.\n")
    assert cli.main(["check", "--root", str(mini)]) == 0
    out = capsys.readouterr().out
    assert "warning: numbers-in-prose" in out
