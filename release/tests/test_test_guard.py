import subprocess

from st_release import test_guard as tg

# Markers are assembled at run time so this file does not itself trip the guard when it is added.
SKIP = "@pytest.mark." + "skip"
ONLY = "it." + "only"


def test_is_test_paths():
    for p in ["rules/tests/test_x.py", "harvest/scripts/alerts.test.mjs", "core/packages/a/b_test.py",
              "site/tests/conftest.py", "test/foo.js"]:
        assert tg.is_test(p), p
    for p in ["release/st_release/test_guard.py.bak", "harvest/scripts/build_all.mjs", "docs/testing.md",
              "release/st_release/refresh_guard.py"]:
        assert not tg.is_test(p), p


def test_deleted_and_renamed_tests_are_flagged():
    ns = "D\trules/tests/test_a.py\nR100\trules/tests/test_b.py\trules/old_b.py\nM\tsite/build.py\n"
    f = tg.analyse(ns, "")
    assert f == ["deleted test file: rules/tests/test_a.py",
                 "test file renamed out of the test suites: rules/tests/test_b.py -> rules/old_b.py"]


def test_renaming_within_tests_and_deleting_non_tests_is_fine():
    ns = "R090\trules/tests/test_a.py\trules/tests/test_a2.py\nD\tsite/old.py\nA\trules/tests/test_c.py\n"
    assert tg.analyse(ns, "") == []


def _patch(path, lines):
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n" + "\n".join(lines) + "\n"


def test_skip_markers_added_are_flagged():
    p = _patch("rules/tests/test_a.py", [f"+{SKIP}(reason='flaky')", "+def test_x():"])
    p += _patch("harvest/scripts/alerts.test.mjs", [f"+  {ONLY}('works', () => {{"])
    f = tg.analyse("", p)
    assert len(f) == 2
    assert f[0].startswith("skip or only marker added: rules/tests/test_a.py")
    assert f[1].startswith("skip or only marker added: harvest/scripts/alerts.test.mjs")


def test_markers_outside_tests_are_ignored():
    assert tg.analyse("", _patch("site/build.py", [f"+{SKIP}"])) == []


def test_net_assertion_loss_is_flagged_and_rewrites_are_not():
    weakened = _patch("rules/tests/test_a.py", ["-    assert x == 1", "-    assert y == 2", "+    assert x"])
    rewritten = _patch("rules/tests/test_b.py", ["-    assert x == 1", "+    assert x == 2"])
    f = tg.analyse("", weakened + rewritten)
    assert f == ["assertions removed: rules/tests/test_a.py (2 removed, 1 added)"]


def test_vitest_expect_counts_as_assertion():
    p = _patch("harvest/scripts/alerts.test.mjs", ["-  expect(a).toBe(1);", "-  expect(b).toBe(2);"])
    assert tg.analyse("", p) == ["assertions removed: harvest/scripts/alerts.test.mjs (2 removed, 0 added)"]


def test_snapshot_change_is_flagged_but_new_snapshot_is_not():
    ns = "M\tharvest/__snapshots__/a.test.mjs.snap\nA\tharvest/__snapshots__/b.test.mjs.snap\n"
    assert tg.analyse(ns, "") == ["snapshot changed: harvest/__snapshots__/a.test.mjs.snap"]


def _repo(tmp_path):
    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                       check=True, capture_output=True)
    git("init", "-q")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("def test_a():\n    assert 1 == 1\n    assert 2 == 2\n")
    git("add", "-A")
    git("commit", "-qm", "base")
    return git


def test_cli_on_a_real_repository(tmp_path, capsys):
    git = _repo(tmp_path)
    assert tg.main(["--repo", str(tmp_path), "--base", "HEAD", "--head", "HEAD"]) == 0
    (tmp_path / "tests" / "test_a.py").write_text("def test_a():\n    assert 1 == 1\n")
    git("add", "-A")
    assert tg.main(["--repo", str(tmp_path), "--cached"]) == 1
    assert "assertions removed: tests/test_a.py (1 removed, 0 added)" in capsys.readouterr().out
    git("commit", "-qm", "weaken")
    assert tg.main(["--repo", str(tmp_path), "--base", "HEAD~1"]) == 1


def test_cli_without_base_checks_nothing(tmp_path):
    _repo(tmp_path)
    assert tg.main(["--repo", str(tmp_path)]) == 0
    assert tg.main(["--repo", str(tmp_path), "--base", "0" * 40]) == 0
