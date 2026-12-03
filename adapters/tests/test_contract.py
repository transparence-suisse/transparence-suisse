from st_adapters.base import HARVEST_DATA, REGISTRY
from st_adapters.cli import load_all


def test_harvest_data_dir_exists():
    assert HARVEST_DATA.is_dir()


def test_all_adapters_load_and_declare_inputs():
    load_all()
    for name, adapter in REGISTRY.items():
        assert adapter.inputs, name
