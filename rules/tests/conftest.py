import json
import shutil
from pathlib import Path

import pytest

from st_rules.common import find_root

REAL_ROOT = find_root(Path(__file__))


@pytest.fixture(scope="session")
def real_root() -> Path:
    return REAL_ROOT


@pytest.fixture
def mini(tmp_path) -> Path:
    """A tiny repo skeleton with the REAL ledger and a minimal data directory."""
    (tmp_path / "CLAUDE.md").write_text("# guide\n")
    (tmp_path / "README.md").write_text("# readme\n")
    for d in ("harvest/scripts/data", "harvest/public/data", "docs/merge", "harvest/docs/decisions"):
        (tmp_path / d).mkdir(parents=True)
    shutil.copy(REAL_ROOT / "harvest/scripts/data/retractions.json",
                tmp_path / "harvest/scripts/data/retractions.json")
    return tmp_path


def write_json(path: Path, doc) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return path
