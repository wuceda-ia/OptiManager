# -*- coding: utf-8 -*-
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"


@pytest.fixture(scope="session", autouse=True)
def _path():
    import sys

    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))


def test_config_paths():
    from mantenimiento_saas.config import get_data_dir, get_project_root

    root = get_project_root()
    assert (root / "app.py").is_file() or (root / "src").is_dir()
    dd = get_data_dir()
    assert dd.name == "data" or dd.exists()


def test_find_excel_or_skip():
    from mantenimiento_saas.data.service import find_excel

    try:
        p = find_excel()
        assert p.suffix.lower() == ".xlsx"
    except FileNotFoundError:
        pytest.skip("No hay .xlsx en data/ ni en la raíz")
