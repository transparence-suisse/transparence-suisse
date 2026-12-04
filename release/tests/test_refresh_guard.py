from st_release.refresh_guard import compare


def pkg(*res):
    return {"resources": [dict(r) for r in res]}


def test_small_drop_and_growth_pass_as_notes():
    problems, notes = compare(pkg({"path": "a.json", "rowCount": 100}, {"path": "b.json", "rowCount": 10}),
                              pkg({"path": "a.json", "rowCount": 97}, {"path": "b.json", "rowCount": 12}), {}, {})
    assert problems == [] and len(notes) == 2


def test_large_row_drop_stops():
    problems, _ = compare(pkg({"path": "a.json", "rowCount": 100}), pkg({"path": "a.json", "rowCount": 90}), {}, {})
    assert problems and "a.json" in problems[0]


def test_vanished_resource_stops_and_new_one_is_noted():
    problems, notes = compare(pkg({"path": "a.json", "rowCount": 5}), pkg({"path": "c.json", "rowCount": 5}), {}, {})
    assert problems == ["a.json: resource is gone"] and notes == ["c.json: new resource"]


def test_documents_are_checked_by_size():
    old = pkg({"path": "d.json", "rowCount": 1})
    assert compare(old, old, {"d.json": 1000}, {"d.json": 700})[0]
    assert not compare(old, old, {"d.json": 1000}, {"d.json": 900})[0]
    assert compare(old, old, {"d.json": 1000}, {"d.json": None})[0] == ["d.json: file is missing"]


def test_thresholds_are_parameters():
    a, b = pkg({"path": "a.json", "rowCount": 100}), pkg({"path": "a.json", "rowCount": 90})
    assert not compare(a, b, {}, {}, max_row_drop=0.2)[0]


# Boundaries and the command line (added after a mutation-testing pass showed them untested).

def test_row_threshold_is_inclusive():
    a = pkg({"path": "a.json", "rowCount": 100})
    assert not compare(a, pkg({"path": "a.json", "rowCount": 95}), {}, {})[0]
    assert compare(a, pkg({"path": "a.json", "rowCount": 94}), {}, {})[0]


def test_two_row_tables_are_checked_by_rows():
    problems, _ = compare(pkg({"path": "a.json", "rowCount": 2}), pkg({"path": "a.json", "rowCount": 1}), {}, {})
    assert problems == ["a.json: rows 2 -> 1 (-50.0%)"]


def test_byte_threshold_is_inclusive_and_small_changes_are_quiet():
    d = pkg({"path": "d.json", "rowCount": 1})
    assert not compare(d, d, {"d.json": 1000}, {"d.json": 800})[0]
    assert compare(d, d, {"d.json": 1000}, {"d.json": 799})[0]
    assert compare(d, d, {"d.json": 1000}, {"d.json": 990}) == ([], ["d.json: size -1.0%"])
    assert compare(d, d, {"d.json": 1000}, {"d.json": 995}) == ([], [])


def test_unknown_old_size_is_not_a_missing_file():
    d = pkg({"path": "d.json", "rowCount": 1})
    assert compare(d, d, {"d.json": None}, {"d.json": None}) == ([], [])
    assert compare(d, d, {}, {"d.json": 10}) == ([], [])


def _data_repo(tmp_path, rows, files):
    import json
    import subprocess

    from st_release.refresh_guard import DATA, PKG

    def write(rows, files):
        (tmp_path / DATA).mkdir(parents=True, exist_ok=True)
        (tmp_path / PKG).write_text(json.dumps({"resources": [{"path": p, "rowCount": n} for p, n in rows.items()]}))
        for p, body in files.items():
            (tmp_path / DATA / p).write_text(body)

    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                       check=True, capture_output=True)

    git("init", "-q")
    write(rows, files)
    git("add", "-A")
    git("commit", "-qm", "base")
    return write


def test_cli_passes_unchanged_data_and_stops_on_loss(tmp_path, capsys):
    from st_release.refresh_guard import main
    write = _data_repo(tmp_path, {"a.json": 100, "d.json": 1}, {"d.json": "x" * 1000})
    assert main(["--repo", str(tmp_path)]) == 0
    write({"a.json": 95, "d.json": 1}, {"d.json": "x" * 1000})
    assert main(["--repo", str(tmp_path)]) == 0
    write({"a.json": 90, "d.json": 1}, {"d.json": "x" * 1000})
    assert main(["--repo", str(tmp_path)]) == 1
    assert "STOP: a.json: rows 100 -> 90" in capsys.readouterr().out
    assert main(["--repo", str(tmp_path), "--max-row-drop", "0.2"]) == 0
    write({"a.json": 100, "d.json": 1}, {"d.json": "x" * 500})
    assert main(["--repo", str(tmp_path)]) == 1
    assert main(["--repo", str(tmp_path), "--max-byte-drop", "0.6"]) == 0
    (tmp_path / "harvest/public/data/d.json").unlink()
    assert main(["--repo", str(tmp_path)]) == 1
    assert "STOP: d.json: file is missing" in capsys.readouterr().out


def test_cli_without_a_package_at_base_stops(tmp_path, capsys):
    import subprocess

    from st_release.refresh_guard import main
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert main(["--repo", str(tmp_path)]) == 1
