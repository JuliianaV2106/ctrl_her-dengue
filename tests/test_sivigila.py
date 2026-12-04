"""Tests use invented records, never real patients."""

import pandas as pd
import pytest

from dengue_equity import sivigila


def make_cases(delays, **changes):
    """Create one valid record per delay, with symptoms starting on 1 March 2024."""
    start = pd.Timestamp("2024-03-01")
    data = {
        "consecutive": [str(i) for i in range(len(delays))],
        "ini_sin": "1/03/2024 12:00:00 a.\xa0m.",
        "fec_con": [f"{start + pd.Timedelta(days=d):%d/%m/%Y} 12:00:00 a.\xa0m." for d in delays],
        "ano": "2024", "semana": "10", "ajuste": "0",
        "cod_dpto_r": "5", "cod_mun_r": "1",
        "cod_pre": "1", "cod_sub": "01",
        "estrato": "1", "tip_ss": "S", "area": "1", "per_etn": "6",
        "edad": [str(i) for i in range(len(delays))],
    }
    return pd.DataFrame(data | changes, dtype="str")


def test_parse_date_reads_day_first():
    parsed = sivigila.parse_date(pd.Series(["2/12/2024 12:00:00 a.\xa0m.", "invalid"]))
    assert parsed[0] == pd.Timestamp("2024-12-02")
    assert pd.isna(parsed[1])


def test_delay_and_municipality_code():
    cases = sivigila.add_features(make_cases([0, 4]))
    assert cases["delay"].tolist() == [0, 4]
    assert set(cases["municipality_code"]) == {"05001"}


@pytest.mark.parametrize(
    "year, week, period", [("2024", "26", "2024H1"), ("2024", "27", "2024H2"), ("2025", "5", "2025")]
)
def test_periods(year, week, period):
    assert sivigila.add_features(make_cases([1], ano=year, semana=week))["period"][0] == period


def test_thresholds_include_their_own_day():
    result = sivigila.aggregate(sivigila.add_features(make_cases([2, 3, 4, 5] * 3))).iloc[0]
    assert (result["late_3"], result["late_4"], result["late_5"]) == (9, 6, 3)


def test_small_groups_are_not_published():
    assert sivigila.aggregate(sivigila.add_features(make_cases([1] * 9))).empty


def test_unknown_categories_do_not_count_in_shares():
    strata = ["1"] * 5 + ["4"] * 5 + ["SIN DATO"] * 5
    result = sivigila.aggregate(sivigila.add_features(make_cases([1] * 15, estrato=strata)))
    assert result["share_low_strata"][0] == 0.5


def test_exclusions():
    cases = make_cases([1, 14, 15, -1, 2, 3])
    cases.loc[4, "ajuste"] = "6"
    cases.loc[5, "cod_dpto_r"] = "01"
    cases = pd.concat([cases, cases.iloc[[0]].assign(consecutive="99")], ignore_index=True)
    assert sivigila.apply_exclusions(sivigila.add_features(cases))["delay"].tolist() == [1, 14]


def test_facilities_with_many_same_day_consultations_are_flagged():
    cases = make_cases([0] * 40 + [3] * 20 + [3] * 60, cod_pre=["1"] * 60 + ["2"] * 60)
    flagged = sivigila.add_features(cases)["flagged_facility"]
    assert flagged[:60].all() and not flagged[60:].any()
