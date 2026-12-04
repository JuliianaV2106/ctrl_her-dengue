from unittest.mock import Mock

import pandas as pd
import pytest

from dengue_equity import reps


def snapshot(rows):
    source = pd.DataFrame(rows, columns=reps.SOURCE_COLUMNS[:2], dtype="string")
    return source.assign(fecha_corte_reps=reps.SOURCE_CUTOFF)


def test_counts_unique_sites_at_site_location():
    source = snapshot([
        (" 910010001901 ", " 91001 "),
        ("910010001901", "91001"),
        ("914050001914", "91405"),
        ("13001O366801", "13001"),
        ("41001 025801", "41001"),
        ("050010000101", "05001"),
        ("270860000101", "27086"),
    ]).assign(codigoprestador="9100100019")
    sites = reps.normalize_reps(source)
    codes = pd.Series(["05001", "13001", "41001", "91001", "91405", "11001"], dtype="string")

    result = reps.count_health_sites(sites, codes)

    assert len(sites) == 6
    assert "41001 025801" in sites["site_id"].tolist()
    assert result["municipality_code"].tolist() == codes.tolist()
    assert result["health_sites"].tolist() == [1, 1, 1, 1, 1, 0]
    assert str(result["health_sites"].dtype) == "Int64"


def test_missing_identifier_and_conflicting_location_produce_missing_counts():
    sites = reps.normalize_reps(snapshot([
        ("910010001901", "91001"),
        ("", "91001"),
        ("914050001914", "91405"),
        ("914050001914", "91407"),
    ]))

    counts = reps.count_health_sites(sites, pd.Series(["91001", "91405", "91407", "11001"]))

    assert counts["health_sites"].isna().tolist() == [True, True, True, False]
    assert counts.loc[3, "health_sites"] == 0


@pytest.mark.parametrize("location", ["", "5001", pd.NA])
def test_unlocated_site_does_not_turn_an_unobserved_code_into_zero(location):
    sites = reps.normalize_reps(snapshot([("910010001901", "91001"), ("914050001914", location)]))

    counts = reps.count_health_sites(sites, pd.Series(["91001", "91405"]))

    assert counts.loc[0, "health_sites"] == 1
    assert pd.isna(counts.loc[1, "health_sites"])


def test_wrong_snapshot_is_rejected():
    source = snapshot([("910010001901", "91001")]).assign(fecha_corte_reps="2025")
    with pytest.raises(ValueError, match="March 12, 2026"):
        reps.normalize_reps(source)


def test_download_is_cached_and_reused(tmp_path, monkeypatch):
    source = snapshot([("910010001901", "91001")])
    count_response = Mock()
    count_response.json.return_value = [{"count": "1"}]
    csv_response = Mock(content=source.to_csv(index=False).encode("utf-8"))
    get = Mock(side_effect=[count_response, csv_response])
    monkeypatch.setattr(reps.requests, "get", get)
    path = tmp_path / "raw" / "reps.csv"

    first = reps.load_reps(path)
    pd.testing.assert_frame_equal(first, reps.load_reps(path))

    assert get.call_count == 2
    count_response.raise_for_status.assert_called_once()
    csv_response.raise_for_status.assert_called_once()


def test_incomplete_download_is_not_cached(tmp_path, monkeypatch):
    source = snapshot([("910010001901", "91001")])
    count_response = Mock()
    count_response.json.return_value = [{"count": "2"}]
    csv_response = Mock(content=source.to_csv(index=False).encode("utf-8"))
    monkeypatch.setattr(reps.requests, "get", Mock(side_effect=[count_response, csv_response]))
    path = tmp_path / "reps.csv"

    with pytest.raises(ValueError, match="Incomplete REPS download"):
        reps.load_reps(path)

    assert not path.exists()
