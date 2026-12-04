"""Tests use invented municipal aggregates, never real data."""

import pandas as pd
import pytest

from dengue_equity import models


def make_delay():
    """Three municipalities with every period. Municipality 03 has too few cases to rank."""
    rows = []
    for code, cases in [("05001", 100), ("05002", 60), ("05003", 10)]:
        for period, rate in [("2024H1", 0.2), ("2024H2", 0.4), ("2025", 0.6)]:
            late = round(cases * rate)
            rows.append({
                "municipality_code": code, "period": period, "cases": cases,
                "late_3": late, "late_4": late, "late_5": late,
                "share_low_strata": 0.5, "share_subsidized": 0.5,
                "share_rural": 0.5, "share_ethnic": 0.5,
            })
    return pd.DataFrame(rows)


def test_summarize_pools_periods_with_case_weights():
    delay = make_delay()
    delay.loc[delay["period"] == "2024H2", "share_rural"] = [1.0, 1.0, float("nan")]
    result = models.summarize(delay, ["2024H1", "2024H2"], 4)
    assert result.loc["05001", "late_rate"] == pytest.approx(0.3)
    assert result.loc["05001", "share_rural"] == pytest.approx(0.75)
    assert result.loc["05003", "share_rural"] == pytest.approx(0.5)


def test_only_municipalities_with_enough_2024_cases_are_eligible():
    assert list(models.eligible_municipalities(make_delay())) == ["05001", "05002"]


def test_training_data_contains_no_2025_rows():
    delay = make_delay()
    changed = delay.copy()
    changed.loc[changed["period"] == "2025", ["cases", "late_4", "share_rural"]] = [500, 1, 0.0]
    train = models.build_dataset(delay, *models.TRAIN, 4)
    assert train.equals(models.build_dataset(changed, *models.TRAIN, 4))
    assert train["target_late"].tolist() == [40, 24]


def test_2025_is_only_used_as_test_target():
    delay = make_delay()
    test = models.build_dataset(delay, *models.TEST, 4)
    changed = delay[delay["period"] != "2025"]
    without_2025 = models.build_dataset(changed, *models.TEST, 4)
    features = test.columns.drop(["target_cases", "target_late"])
    assert test[features].equals(without_2025[features])
    assert without_2025["target_cases"].isna().all()


def test_target_period_cannot_be_a_feature():
    with pytest.raises(ValueError):
        models.build_dataset(make_delay(), ["2024H1", "2025"], "2025", 4)


def test_baseline_repeats_the_past_rate():
    test = models.build_dataset(make_delay(), *models.TEST, 4)
    predicted = models.predict(models.BASELINE, None, test, False)
    assert predicted.tolist() == pytest.approx([0.3, 0.3])


def test_accuracy_ignores_municipalities_without_outcome():
    data = pd.DataFrame({"target_late": [5, 2, None], "target_cases": [10, 10, None]})
    result = models.accuracy(pd.Series([0.4, 0.6, 0.9]), data)
    assert result["mae"] == pytest.approx(0.25)
    assert result["municipalities"] == 2


@pytest.mark.parametrize("method", ["logistic_regression", "random_forest"])
def test_models_learn_from_case_weights(method):
    rates = [0.1] * 10 + [0.9] * 10
    train = pd.DataFrame({
        "late_rate": rates, "volume_rank": 0.5,
        "target_cases": 100, "target_late": [round(rate * 100) for rate in rates],
    })
    for column in models.SOCIAL:
        train[column] = 0.5
    model = models.fit(method, train, social=False)
    predicted = models.predict(method, model, train.iloc[[0, -1]], False)
    assert predicted.iloc[0] < 0.3 < 0.7 < predicted.iloc[1]


def test_selection_counts_late_patients_of_the_chosen_municipalities(monkeypatch):
    monkeypatch.setattr(models, "TOP_K", 2)
    data = pd.DataFrame({
        "cases": [10, 10, 10], "late": [9, 5, 1],
        "target_cases": [20, None, 20], "target_late": [10, None, 2],
    })
    result = models.selection(pd.Series([0.9, 0.5, 0.1]), data)
    assert result["top_late_rate_2024"] == pytest.approx(0.7)
    assert result["top_late_rate_2025"] == pytest.approx(0.5)
    assert result["top_late_patients_2025"] == 10
    assert result["top_without_2025_data"] == 1


def make_metrics(model_mae, model_spearman):
    rows = []
    for method, social, mae, spearman in [
        (models.BASELINE, False, 0.10, 0.60), ("random_forest", True, model_mae, model_spearman)
    ]:
        rows += models.metric_rows(method, social, 4, {"mae": mae, "spearman": spearman})
    rows += models.metric_rows(models.CASE_VOLUME, False, 4, {"top_late_patients_2025": 99})
    return pd.DataFrame(rows)


@pytest.mark.parametrize(
    "mae, spearman, chosen",
    [
        (0.08, 0.65, ("random_forest", True)),
        (0.08, 0.55, (models.BASELINE, False)),
        (0.12, 0.65, (models.BASELINE, False)),
    ],
)
def test_a_model_must_improve_error_and_order_to_replace_the_baseline(mae, spearman, chosen):
    assert models.choose_method(make_metrics(mae, spearman)) == chosen


def test_ranking_follows_the_data_contract():
    test = models.build_dataset(make_delay(), *models.TEST, 4)
    ranking = models.build_ranking(test, pd.Series([0.2, 0.7], index=test.index))
    assert list(ranking.columns) == [
        "municipality_code", "cases_2024", "late_rate_2024",
        "predicted_late_rate", "observed_late_rate_2025", "rank",
    ]
    assert ranking["municipality_code"].tolist() == ["05002", "05001"]
    assert ranking["rank"].tolist() == [1, 2]
