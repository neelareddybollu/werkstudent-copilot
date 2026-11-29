import json
import os
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))


@pytest.fixture(scope="session", autouse=True)
def _isolated_data_dir(tmp_path_factory):
    """Every test run uses a throwaway data folder, never the real one."""
    d = tmp_path_factory.mktemp("data")
    os.environ["COPILOT_DATA_DIR"] = str(d)
    import copilot.db as db
    db.DATA_DIR = d
    db.DATABASE_URL = f"sqlite:///{d / 'test.db'}"
    db._engine = None
    yield d


@pytest.fixture
def example_profile():
    return json.loads((HERE.parent / "examples" / "profile.example.json").read_text(encoding="utf8"))


needs_libreoffice = pytest.mark.skipif(
    not (shutil.which("soffice") or shutil.which("libreoffice")), reason="LibreOffice not installed")
