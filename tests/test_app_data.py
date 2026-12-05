"""Tests use invented data, never real patients."""

import pandas as pd
import pytest

from dengue_equity import app_data

DELAY = pd.DataFrame({
    "municipality_code": ["05001", "05001", "08001", "99001"],
    "period": ["2024H1", "2025", "2025", "2025"],
    "cases": [100, 50, 20, 5],
    "late_3": [80, 40, 15, 4], "late_4": [50, 20, 10, 2], "late_5": [30, 10, 5, 1],
    "share_low_strata": [0.5, 0.5, 0.2, 0.9], "share_subsidized": [0.3, 0.3, 0.1, 0.8],
    "share_rural": [0.1, 0.1, 0.0, 0.7], "share_ethnic": [0.0, 0.0, 0.0, 0.5],
})


def write(folder, name, data):
    folder.mkdir(exist_ok=True)
    data.to_csv(folder / f"{name}.csv", index=False)


def test_load_prefers_processed_and_reports_sample(tmp_path):
    processed, sample = tmp_path / "processed", tmp_path / "sample"
    write(sample, "municipality_delay", DELAY.head(1))
    data, is_sample = app_data.load("municipality_delay", processed, sample)
    assert is_sample and len(data) == 1
    write(processed, "municipality_delay", DELAY)
    data, is_sample = app_data.load("municipality_delay", processed, sample)
    assert not is_sample and len(data) == 4


def test_production_load_fails_when_only_example_exists(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write(tmp_path / "sample", "municipality_delay", DELAY)
    with pytest.raises(FileNotFoundError, match="municipality_delay.csv"):
        app_data.load("municipality_delay", tmp_path / "processed")


def test_load_rejects_missing_columns(tmp_path):
    write(tmp_path, "municipality_delay", DELAY.drop(columns="late_4"))
    with pytest.raises(ValueError, match="late_4"):
        app_data.load("municipality_delay", tmp_path, tmp_path)


def test_codes_keep_leading_zeros(tmp_path):
    write(tmp_path, "municipality_delay", DELAY.assign(municipality_code=["5001", "05001", "8001", "99001"]))
    data, _ = app_data.load("municipality_delay", tmp_path, tmp_path)
    assert data["municipality_code"].tolist() == ["05001", "05001", "08001", "99001"]


def test_suppress_small_hides_groups_under_ten():
    assert app_data.suppress_small(DELAY)["cases"].min() >= 10
    assert len(app_data.suppress_small(DELAY)) == 3
    assert len(app_data.filter_min_cases(DELAY, 50)) == 2
    assert len(app_data.filter_min_cases(DELAY, 1)) == 3  # the floor of 10 always applies


def test_late_rates():
    rated = app_data.add_late_rate(DELAY, 4)
    assert rated["late_rate"].iloc[0] == 0.5
    assert app_data.national_rate(DELAY, 4) == pytest.approx(82 / 175)
    departments = app_data.department_rates(DELAY, 4).set_index(["department_code", "period"])
    assert departments.loc[("05", "2025"), "late_rate"] == pytest.approx(0.4)
    assert ("99", "2025") not in departments.index  # only 5 cases


def test_strategy_signals_and_matching():
    delay = pd.DataFrame({
        "municipality_code": [f"0500{i}" for i in range(1, 5)], "period": "2025", "cases": 100,
        "late_3": 80, "late_4": [10, 20, 30, 90], "late_5": 5,
        "share_low_strata": 0.5, "share_subsidized": 0.3, "share_ethnic": 0.0,
        "share_rural": [0.1, 0.2, 0.3, 0.9],
    })
    context = pd.DataFrame({"municipality_code": delay["municipality_code"], "health_sites": [1, 5, 6, 7]})
    table = app_data.municipality_table(delay, 4)
    assert app_data.municipality_signals("05004", table, context) == ["share_rural_high", "late_rate_high"]
    assert app_data.municipality_signals("05001", table, context) == ["few_health_sites"]
    strategies = pd.DataFrame({"profile_signal": ["share_rural_high", "few_health_sites", "late_rate_high"]})
    matches = app_data.match_strategies(strategies, ["share_rural_high", "late_rate_high"])
    assert matches.index.tolist() == [0, 2]


def test_has_social_determinants_treats_empty_as_false():
    values = pd.Series([True, "True", "true", "1", 1, False, "False", "false", "0", 0, None, float("nan"), ""])
    expected = [True, True, True, True, True] + [False] * 8
    result = app_data.has_social_determinants(values)
    assert result.tolist() == expected and result.dtype == bool


def test_has_social_determinants_from_csv_column_with_empty_cells(tmp_path):
    path = tmp_path / "metrics.csv"
    path.write_text("method,social_determinants\na,True\nb,\nc,False\n")
    assert app_data.has_social_determinants(pd.read_csv(path)["social_determinants"]).tolist() == [True, False, False]


def test_signal_labels_and_fallback():
    assert app_data.signal_label("share_rural_high") == "Alta proporción de casos en zona rural"
    assert set(app_data.HIGH_SIGNALS) | {"few_health_sites"} == set(app_data.SIGNAL_LABELS)
    assert app_data.signal_label("new_unknown_signal") == "New unknown signal"


def test_dept_label_and_fallback():
    assert app_data.dept_label("dept_uninsured") == "Personas sin afiliación a salud"
    assert app_data.dept_label("dept_new_indicator") == "New indicator"


def test_format_count():
    assert app_data.format_count(10056) == "10.056"
    assert app_data.format_count(10056.0) == "10.056"
    assert app_data.format_count(float("nan")) == "Sin dato"


def test_load_reports_invalid_counts(tmp_path):
    write(tmp_path, "municipality_delay", DELAY.assign(late_5=500))
    with pytest.raises(ValueError, match="conteos de demora"):
        app_data.load("municipality_delay", tmp_path)


def test_signal_evidence_distinguishes_absence_from_ineligibility():
    table = app_data.municipality_table(DELAY, 4)
    eligible = app_data.filter_min_cases(table, 50)
    context = pd.DataFrame({"municipality_code": ["05001", "08001"], "health_sites": [8, float("nan")]})
    results = {item.code: item for item in app_data.signal_evidence("08001", table, context, eligible, 20)}
    assert results["late_rate_high"].status == "below_minimum"
    assert results["late_rate_high"].value == 0.5
    assert results["few_health_sites"].status == "missing"
    assert app_data.signal_evidence("00000", table, context, eligible)[0].status == "missing"
    assert app_data.signal_evidence("05001", table, context, eligible, 150)[0].status == "inactive"
