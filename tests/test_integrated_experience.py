from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dengue_equity import app_data, app_evidence

ROOT = Path(__file__).resolve().parents[1]


def app_on(page):
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run().switch_page(f"app_pages/{page}.py").run()


def test_territory_links_and_reset():
    app = app_on("mapa")
    app.selectbox(key="_filter_department_widget").set_value("23").run()
    app.switch_page("app_pages/ranking.py").run()
    assert app.selectbox(key="_filter_department_widget").value == "23"
    app.selectbox(key="_filter_municipality_widget").set_value("23855").run()
    next(button for button in app.button if button.label == "Ver perfil municipal").click().run()
    assert not app.exception
    assert app.session_state["filter_municipality"] == "23855"
    assert app.header[0].value == "VALENCIA · CÓRDOBA"
    next(button for button in app.button if button.label == "Ver estrategias del municipio").click().run()
    assert not app.exception
    assert app.header[0].value == "VALENCIA · CÓRDOBA"
    app.switch_page("app_pages/mapa.py").run()
    assert app.selectbox(key="_filter_department_widget").value == "23"
    next(button for button in app.button if button.label == "Restablecer filtros").click().run()
    assert app.selectbox(key="_filter_department_widget").value is None


@pytest.mark.parametrize(("code", "expected"), [
    ("23855", {"late_rate_high", "share_rural_high", "share_subsidized_high"}),
    ("27001", {"late_rate_high", "share_ethnic_high"}),
    ("05480", set(app_data.HIGH_SIGNALS) | {"few_health_sites"}),
    ("05001", {"late_rate_high"}),
    ("05142", {"few_health_sites"}),
])
def test_real_recommendations_match_in_both_pages(code, expected):
    app = app_on("perfil")
    app.session_state["filter_department"] = code[:2]
    app.session_state["filter_municipality"] = code
    app.run()
    catalog, _ = app_data.load("strategies")
    expected_titles = set(catalog[catalog["profile_signal"].isin(expected)]["barrier"])
    for page in ("perfil", "estrategias"):
        app.switch_page(f"app_pages/{page}.py").run()
        assert not app.exception
        titles = {heading.value for heading in app.subheader} & set(catalog["barrier"])
        assert titles == expected_titles
        if code == "05142":
            assert any("Fuera del mínimo" in item.value for item in app.markdown)


def test_production_evidence_matches_published_outputs():
    inputs = [app_data.load(name)[0] for name in ("municipality_delay", "municipality_ranking", "model_metrics")]
    assert app_evidence.cohort_counts() == (434485, 431132)
    assert inputs[0]["cases"].sum() == 427967
    assert app_evidence.priority_comparison(*inputs) == [
        ("historical_delay", 2396, 3533, 18), ("case_volume", 17641, 37918, 20),
    ]
    severity = app_evidence.severity_result()
    assert [round(severity[key], 2) for key in ("ratio", "ci_low", "ci_high")] == [2.06, 1.94, 2.19]
