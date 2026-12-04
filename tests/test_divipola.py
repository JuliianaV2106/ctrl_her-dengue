from io import StringIO
from unittest.mock import Mock

import pandas as pd
import pytest

from dengue_equity import divipola


SOURCE_EXCERPT = """cod_mpio,nom_mpio,dpto,latitud,longitud
05002,ABEJORRAL,ANTIOQUIA,"5,789315","-75,428739"
05001,MEDELLÍN,ANTIOQUIA,"6,246631","-75,581775"
"""


@pytest.fixture
def source():
    return pd.read_csv(StringIO(SOURCE_EXCERPT), dtype="string")


def test_normalization_preserves_codes_names_and_coordinates(source):
    source.loc[1, "nom_mpio"] = " MEDELLÍN "
    result = divipola.normalize_divipola(source)
    assert result.columns.tolist() == [
        "municipality_code", "municipality", "department", "latitude", "longitude"
    ]
    assert result["municipality_code"].tolist() == ["05001", "05002"]
    assert result.iloc[0]["municipality"] == "MEDELLÍN"
    assert result.iloc[0]["latitude"] == pytest.approx(6.246631)
    assert result.iloc[0]["longitude"] == pytest.approx(-75.581775)


def test_duplicate_code_is_rejected(source):
    with pytest.raises(ValueError, match="Duplicate DIVIPOLA codes: 05001"):
        divipola.normalize_divipola(pd.concat([source, source.iloc[[1]]]))


@pytest.mark.parametrize(
    "column, value, error",
    [
        ("cod_mpio", "5001", "five digits"),
        ("nom_mpio", " ", "Missing DIVIPOLA names"),
        ("dpto", pd.NA, "Missing DIVIPOLA names"),
        ("latitud", "91", "Invalid latitude"),
        ("latitud", "", "Invalid latitude"),
        ("longitud", "-181", "Invalid longitude"),
        ("longitud", "n/a", "Invalid longitude"),
    ],
)
def test_invalid_source_value_is_rejected(source, column, value, error):
    source.loc[1, column] = value
    with pytest.raises(ValueError, match=error):
        divipola.normalize_divipola(source)


def test_coverage_reports_each_unmatched_code_once(source):
    catalogue = divipola.normalize_divipola(source)
    delay_codes = pd.Series(["05001", "11001", "11001"])
    assert divipola.unmatched_codes(catalogue, delay_codes) == ["11001"]


def test_first_load_downloads_and_later_load_reuses_cache(tmp_path, monkeypatch):
    response = Mock(content=SOURCE_EXCERPT.encode("utf-8"))
    get = Mock(return_value=response)
    monkeypatch.setattr(divipola.requests, "get", get)
    path = tmp_path / "raw" / "divipola.csv"

    first = divipola.load_divipola(path)
    second = divipola.load_divipola(path)

    get.assert_called_once_with(
        divipola.SOURCE_URL, params={"$limit": 5000, "$order": "cod_mpio"}, timeout=60
    )
    response.raise_for_status.assert_called_once()
    pd.testing.assert_frame_equal(first, second)
