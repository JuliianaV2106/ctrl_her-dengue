"""Tests use invented data, except those that read the published aggregates."""

import numpy as np
import pandas as pd
import pytest

from dengue_equity import ecv_experiment as experiment
from dengue_equity import models


def make_ecv():
    codes = ["05001", "05002", "08001", "11001"]
    values = {column: [0.1, 0.1, 0.2, 0.3] for column in experiment.ECV_COLUMNS}
    return pd.DataFrame(values, index=pd.Index(codes, name="municipality_code"))


def test_features_exclude_reps_identifiers_and_outcomes():
    allowed = {"late_rate", "volume_rank", *models.SOCIAL, *experiment.ECV_COLUMNS}
    for columns in experiment.FEATURE_SETS.values():
        assert set(columns) <= allowed
    assert experiment.WEAK_INDICATOR not in experiment.FEATURE_SETS["sivigila_ecv_reduced"]


def test_load_ecv_keeps_leading_zeros_and_skips_reps():
    ecv = experiment.load_ecv()
    assert "05001" in ecv.index
    assert list(ecv.columns) == experiment.ECV_COLUMNS


def test_add_ecv_keeps_every_municipality_in_order():
    data = pd.DataFrame({"cases": [1, 2]}, index=["08001", "05001"])
    result = experiment.add_ecv(data, make_ecv())
    assert result.index.tolist() == ["08001", "05001"]
    assert result["dept_uninsured"].tolist() == [0.2, 0.1]


def test_add_ecv_rejects_municipalities_without_context():
    with pytest.raises(ValueError, match="99001"):
        experiment.add_ecv(pd.DataFrame({"cases": [1]}, index=["99001"]), make_ecv())


def test_shuffled_profiles_stay_constant_within_departments():
    ecv = make_ecv()
    shuffled = experiment.shuffle_departments(ecv, np.random.default_rng(1))
    assert shuffled.index.equals(ecv.index)
    assert shuffled.loc["05001"].equals(shuffled.loc["05002"])
    profiles = shuffled.groupby(shuffled.index.str[:2])["dept_uninsured"].first()
    assert sorted(profiles) == [0.1, 0.2, 0.3]


def test_department_columns_only_identify_the_department():
    columns = experiment.department_columns(make_ecv().index)
    assert list(columns) == ["department_05", "department_08", "department_11"]
    assert columns.sum(axis=1).eq(1).all()
    assert columns.loc["05001"].equals(columns.loc["05002"])


def test_controls_compare_the_four_variants_on_the_same_municipalities(monkeypatch):
    monkeypatch.setattr(experiment, "CONTROL_SEEDS", range(2))
    controls = experiment.run_controls(models.load_delay(), experiment.load_ecv())
    assert controls.groupby("seed")["variant"].apply(list).tolist() == [list(experiment.CONTROL_LABELS)] * 2
    assert controls["municipalities"].nunique() == 1


def test_reproduction_check_detects_a_different_result():
    metrics = {"mae": 0.1, "spearman": 0.6, "top_late_rate_2025": 0.7, "top_late_patients_2025": 50}
    published = pd.DataFrame(models.metric_rows(models.BASELINE, False, 4, metrics))
    row = {"method": models.BASELINE, "features": "none", "threshold_days": 4, **metrics}
    experiment.check_reproduction(pd.DataFrame([row]), published)
    with pytest.raises(ValueError, match="mae"):
        experiment.check_reproduction(pd.DataFrame([row | {"mae": 0.2}]), published)
