import json
import shutil
import subprocess

import pytest

from st_rules import layers, port_layers

from conftest import write_json


def test_layers_json_is_in_sync_with_layers_mjs(real_root):
    if not shutil.which("node"):
        pytest.skip("node not available")
    assert port_layers.port(real_root) == layers.load_layers()


def test_table_has_three_layers_and_retirement_reasons():
    t = layers.load_layers()
    assert set(t["layers"].values()) == {"record", "lead", "retired"}
    retired = {f for f, l in t["layers"].items() if l == "retired"}
    assert retired == set(t["retirements"])
    assert t["lead_contract"] == ["conditions", "evidence", "retrieval_path", "innocent_explanation"]


def test_real_data_directory_is_clean(real_root):
    assert layers.check(real_root) == []


def test_unclassified_and_retired_files_are_flagged(mini):
    d = mini / "harvest/public/data"
    write_json(d / "politicians.json", [])  # record: fine
    write_json(d / "datapackage.json", {})  # self-describing: fine
    write_json(d / "mystery.json", [])  # unclassified
    write_json(d / "findings.json", [])  # retired, must not be published
    vs = layers.check(mini)
    assert sorted((v.file.split("/")[-1], "still in" in v.message) for v in vs) == [
        ("findings.json", True), ("mystery.json", False)]
