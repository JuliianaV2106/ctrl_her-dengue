"""Every page of the app renders without exceptions (uses processed data if present, else sample)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["inicio", "mapa", "ranking", "perfil", "estrategias", "metodo"]


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.switch_page(f"app_pages/{page}.py").run()
    assert not app.exception
