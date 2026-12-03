import json

from sl_schema import NodeType, Predicate

from st_adapters.cli import load_all
from st_adapters.base import REGISTRY


def test_withheld_supplier_keeps_contract_but_makes_no_supplier_node(tmp_path):
    load_all()
    rows = [
        {"year": 2023, "department": "VBS", "unit": "V", "supplier": None, "supplier_withheld": True,
         "zip": None, "place": None, "object": "x", "procedure": "Offenes Verfahren",
         "from": "2023-01-01", "to": None, "value_chf": 100000, "publication": "regular"},
        {"year": 2023, "department": "VBS", "unit": "V", "supplier": "Beispiel AG", "zip": "3000",
         "place": "Bern", "object": "y", "procedure": "Offenes Verfahren",
         "from": "2023-01-01", "to": None, "value_chf": 200000, "publication": "regular"},
    ]
    (tmp_path / "procurement.json").write_text(json.dumps({"contracts": rows}), encoding="utf-8")
    res = REGISTRY["bkb_procurement"].run(tmp_path)
    types = [e.node.type for e in res.entities]
    assert types.count(NodeType.PROCUREMENT_CONTRACT) == 2
    assert NodeType.PERSON not in types
    received = [o for o in res.observations if o.predicate is Predicate.RECEIVED_CONTRACT]
    assert len(received) == 1                     # only the named legal person
    assert not res.skipped
