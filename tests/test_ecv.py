from io import BytesIO
from unittest.mock import MagicMock, Mock
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
import pytest

from dengue_equity import ecv


def test_weighted_share_distinguishes_no_events_and_no_valid_answers():
    universe = pd.DataFrame({
        "department_code": ["05", "05", "05", "08", "11"],
        "FEX_C": [3, 1, 100, 2, 2],
        "answer": ["1", "2", "9", "2", ""],
    })
    audit = ecv.weighted_share(universe, "dept_example", "answer", ("1", "2"), ("1",))
    assert audit.loc["05", "estimate"] == 0.75
    assert audit.loc["05", "weighted_denominator"] == 4
    assert audit.loc["05", "n_missing"] == 1
    assert audit.loc["08", "estimate"] == 0
    assert pd.isna(audit.loc["11", "estimate"])


def test_build_indicators_respects_units_and_question_universes():
    dwellings = pd.DataFrame({"DIRECTORIO": ["a", "b"], "P1_DEPARTAMENTO": ["5", "08"]})
    people = pd.DataFrame(
        [
            ["a", "1", "1", "1", "3", "1", "4", "1", "3", "4"],
            ["a", "1", "1", "2", "1", "1", "2", "1", "1", ""],
            ["a", "2", "1", "1", "100", "2", "4", "2", "8", "4"],
            ["b", "1", "1", "1", "2", "1", "2", "2", "", ""],
        ],
        columns=ecv.SOURCES["health"][1],
    )
    homes = pd.DataFrame(
        [["a", "1", "3", "1", "2"], ["a", "2", "1", "2", "1"], ["b", "1", "2", "3", "2"]],
        columns=ecv.SOURCES["households"][1],
    )
    indicators, audit = ecv.build_indicators(dwellings, people, homes)
    assert indicators["department_code"].tolist() == ["05", "08"]
    antioquia = indicators.iloc[0]
    assert antioquia["dept_income_insufficient"] == 0.75
    assert antioquia["dept_perceived_poverty"] == 0.25
    assert antioquia["dept_no_formal_care"] == 0.75
    assert antioquia["dept_poor_insurance_service"] == 0.75
    assert antioquia["dept_uninsured"] == pytest.approx(100 / 104)
    assert pd.isna(indicators.iloc[1]["dept_no_formal_care"])
    barriers = audit.loc[audit["indicator"].eq("cost_or_travel_barrier")].iloc[0]
    assert barriers["n_eligible"] == 1
    assert barriers["estimate"] == 1


@pytest.mark.parametrize("weight", ["", "0", "-1", "inf"])
def test_invalid_expansion_factors_are_rejected(weight):
    geography = pd.DataFrame({"DIRECTORIO": ["a"], "department_code": ["05"]})
    frame = pd.DataFrame({"DIRECTORIO": ["a"], "FEX_C": [weight]})
    with pytest.raises(ValueError, match="finite and positive"):
        ecv.attach_department(frame, geography, ["DIRECTORIO"])


def test_geographic_join_rejects_unmatched_rows():
    frame = pd.DataFrame({"DIRECTORIO": ["a"], "FEX_C": ["1"]})
    geography = pd.DataFrame({"DIRECTORIO": ["b"], "department_code": ["05"]})
    with pytest.raises(ValueError, match="no department"):
        ecv.attach_department(frame, geography, ["DIRECTORIO"])


def test_download_reads_projected_csv_and_reuses_cache(tmp_path, monkeypatch):
    content = BytesIO()
    with ZipFile(content, "w", ZIP_DEFLATED) as archive:
        archive.writestr("Datos de la vivienda.CSV", "DIRECTORIO;P1_DEPARTAMENTO;OTHER\na; 05 ;1\n")
    response = MagicMock()
    response.__enter__.return_value = response
    response.iter_content.return_value = [content.getvalue()]
    get = Mock(return_value=response)
    monkeypatch.setattr(ecv.requests, "get", get)

    downloaded = ecv.load_chapter("dwellings", tmp_path)
    pd.testing.assert_frame_equal(downloaded, ecv.load_chapter("dwellings", tmp_path))

    assert downloaded.iloc[0].to_dict() == {"DIRECTORIO": "a", "P1_DEPARTAMENTO": "05"}
    get.assert_called_once_with(f"{ecv.SOURCE_URL}/22591", stream=True, timeout=120)
