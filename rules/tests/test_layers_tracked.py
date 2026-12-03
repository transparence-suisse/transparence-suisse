from st_rules.layers import tracked_leads

LAYERS = {"leads.json": "lead", "procurement.json": "record", "old.json": "retired"}


def test_tracked_lead_and_retired_files_are_violations(tmp_path):
    out = tracked_leads(tmp_path, LAYERS, tracked=[
        "harvest/public/data/leads.json",
        "harvest/public/data/procurement.json",
        "harvest/public/data/old.json",
    ])
    assert sorted(v.file for v in out) == ["harvest/public/data/leads.json", "harvest/public/data/old.json"]


def test_no_git_checkout_is_not_a_violation(tmp_path):
    assert tracked_leads(tmp_path, LAYERS, tracked=[]) == []
