import subprocess
import sys

from st_release import mutate

SRC = '''"""doc"""
def f(a, b):
    if a < b and not a == 0:
        return a + 1
    return True
'''


def test_every_operator_gets_one_mutant_and_docstrings_none():
    whats = [m.what for m in mutate.mutants(SRC)]
    assert whats == ["and -> or", "Lt -> LtE", "drop not", "Eq -> NotEq", "0 -> 1", "Add -> Sub", "1 -> 2", "True -> False"]


def test_mutants_compile_and_differ():
    for m in mutate.mutants(SRC):
        compile(m.source, "m", "exec")
        assert m.source != SRC


def test_drop_not_removes_only_the_not():
    m = [m for m in mutate.mutants(SRC) if m.what == "drop not"][0]
    assert "a < b and a == 0" in m.source


def test_run_finds_survivor_and_restores_file(tmp_path):
    mod = tmp_path / "m.py"
    mod.write_text("def f(a):\n    return a > 0\n")
    test = tmp_path / "test_m.py"
    test.write_text("import sys\nsys.path.insert(0, %r)\nfrom m import f\n\ndef test_f():\n    assert f(5)\n    assert not f(-5)\n" % str(tmp_path))
    before = mod.read_text()
    total, survivors = mutate.run(mod, [str(test)])
    assert mod.read_text() == before
    assert total == 2  # Gt -> GtE, 0 -> 1
    # f(0) is never tested, so Gt -> GtE survives; 0 -> 1 survives as well (f(5) and f(-5) unchanged)
    assert sorted(s.what for s in survivors) == ["0 -> 1", "Gt -> GtE"]
