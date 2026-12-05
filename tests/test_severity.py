"""Tests use invented cases, never SIVIGILA microdata."""

import numpy as np
import pandas as pd
import pytest

from dengue_equity import severity


def make_cases(rows):
    """Raw-like cases: (delay, event, age, unit, sex, year, department, insurance, confirmation)."""
    columns = ["delay", "cod_eve", "edad", "uni_med", "sexo", "ano", "cod_dpto_r", "tip_ss", "tip_cas"]
    cases = pd.DataFrame(rows, columns=columns)
    return cases.assign(flagged_facility=False)


def test_prepare_marks_severe_cases_and_converts_age_units():
    cases = make_cases([
        (2, "210", "30", "1", "F", "2024", "5", "S", "3"),
        (5, "220", "6", "2", "M", "2025", "76", "C", "2"),
        (1, "210", "70", "1", "F", "2024", "8", "S", "3"),
    ])
    data = severity.prepare(cases)
    assert data["severe"].tolist() == [False, True, False]
    assert data["age_group"].tolist() == ["15-44", "0-4", "65+"]
    assert data["department"].tolist() == ["05", "76", "08"]


def test_daily_table_hides_small_days_and_adds_intervals():
    data = pd.DataFrame({"delay": [0] * 20 + [1] * 5, "severe": [True] * 2 + [False] * 23})
    table = severity.by_delay(data)
    assert table["delay"].tolist() == [0]
    assert table.loc[0, "severe_share"] == pytest.approx(0.1)
    assert table.loc[0, "ci_low"] < 0.1 < table.loc[0, "ci_high"]


def test_crude_risk_ratio():
    ratio, low, high = severity.risk_ratio(20, 1000, 10, 1000)
    assert ratio == pytest.approx(2)
    assert low < 2 < high


def test_mantel_haenszel_equals_crude_with_one_stratum():
    late = pd.Series([True] * 100 + [False] * 100)
    severe = pd.Series([True] * 20 + [False] * 80 + [True] * 10 + [False] * 90)
    result = severity.mantel_haenszel(late, severe, pd.DataFrame({"group": ["a"] * 200}))
    assert result["ratio"] == pytest.approx(severity.risk_ratio(20, 100, 10, 100)[0])
    low, high = severity.risk_ratio(20, 100, 10, 100)[1:]
    assert (result["ci_low"], result["ci_high"]) == pytest.approx((low, high), rel=0.01)


def test_mantel_haenszel_removes_confounding_by_stratum():
    # Inside each stratum late and early cases have the same risk, but late cases are concentrated
    # in the high-risk stratum, so the crude ratio is misleading.
    rows = [("high", True, 0.2, 900), ("high", False, 0.2, 100), ("low", True, 0.01, 100), ("low", False, 0.01, 900)]
    frames = [
        pd.DataFrame({"group": group, "late": late, "severe": np.arange(n) < round(risk * n)})
        for group, late, risk, n in rows
    ]
    data = pd.concat(frames, ignore_index=True)
    crude = severity.risk_ratio(
        data["severe"][data["late"]].sum(), data["late"].sum(),
        data["severe"][~data["late"]].sum(), (~data["late"]).sum(),
    )[0]
    adjusted = severity.mantel_haenszel(data["late"], data["severe"], data[["group"]])
    assert crude > 3
    assert adjusted["ratio"] == pytest.approx(1)
    assert adjusted["strata"] == 2


def test_sensitivity_populations_are_subsets():
    data = severity.prepare(make_cases([
        (0, "220", "30", "1", "F", "2024", "5", "S", "3"),
        (4, "210", "30", "1", "F", "2024", "5", "S", "2"),
    ]))
    groups = severity.populations(data)
    assert len(groups["all"]) == 2
    assert groups["lab_confirmed"]["confirmation"].eq(severity.LAB_CONFIRMED).all()
    assert groups["without_day_0"]["delay"].gt(0).all()


def test_confirmation_is_never_part_of_the_main_adjustment():
    assert "confirmation" not in severity.ADJUSTMENTS[severity.MAIN_ADJUSTMENT]
