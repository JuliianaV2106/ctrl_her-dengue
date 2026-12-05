from unittest.mock import Mock

import pandas as pd
import pytest

from dengue_equity import reps


def snapshot(rows, cutoff="Fecha corte REPS: Mar 12 2026  3:11PM"):
    source = pd.DataFrame(rows, columns=reps.SOURCE_COLUMNS[:2], dtype="string")
    return source.assign(fecha_corte_reps=cutoff)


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


@pytest.mark.parametrize("cutoff", ["", "2025", "Fecha corte REPS: Apr 31 2026  3:11PM"])
def test_invalid_cutoff_is_rejected(cutoff):
    source = snapshot([("910010001901", "91001")], cutoff)
    with pytest.raises(ValueError, match="Invalid REPS cutoff"):
        reps.normalize_reps(source)


def test_mixed_cutoffs_are_rejected():
    source = pd.concat([
        snapshot([("910010001901", "91001")]),
        snapshot([("914050001914", "91405")], "Fecha corte REPS: Apr 17 2026  4:15PM"),
    ])
    with pytest.raises(ValueError, match="single valid cutoff"):
        reps.normalize_reps(source)


def test_download_is_cached_and_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(reps, "REFERENCE_ROWS", 1)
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


def test_complete_updated_snapshot_warns_and_logs_real_cutoff_and_count(tmp_path, monkeypatch, capsys):
    source = snapshot(
        [("910010001901", "91001"), ("914050001914", "91405")],
        "Fecha corte REPS: Apr 17 2026  4:15PM",
    )
    count_response = Mock()
    count_response.json.return_value = [{"count": "2"}]
    csv_response = Mock(content=source.to_csv(index=False).encode("utf-8"))
    monkeypatch.setattr(reps.requests, "get", Mock(side_effect=[count_response, csv_response]))
    path = tmp_path / "reps.csv"

    with pytest.warns(UserWarning) as notices:
        sites = reps.load_reps(path)

    assert len(notices) == 2
    assert "cutoff changed" in str(notices[0].message)
    assert "row count changed from 76821 to 2" in str(notices[1].message)
    assert "REPS cutoff: 2026-04-17 16:15; source rows processed: 2" in capsys.readouterr().out
    assert sites["site_id"].tolist() == ["910010001901", "914050001914"]
    with pytest.warns(UserWarning) as cached_notices:
        pd.testing.assert_frame_equal(reps.load_reps(path), sites)
    assert len(cached_notices) == 2


def test_complete_snapshot_can_span_multiple_pages(tmp_path, monkeypatch):
    monkeypatch.setattr(reps, "SOURCE_LIMIT", 1)
    monkeypatch.setattr(reps, "REFERENCE_ROWS", 2)
    count_response = Mock()
    count_response.json.return_value = [{"count": "2"}]
    pages = [
        Mock(content=snapshot([(site_id, code)]).to_csv(index=False).encode("utf-8"))
        for site_id, code in [("910010001901", "91001"), ("914050001914", "91405")]
    ]
    get = Mock(side_effect=[count_response, *pages])
    monkeypatch.setattr(reps.requests, "get", get)

    assert len(reps.load_reps(tmp_path / "reps.csv")) == 2
    assert [call.kwargs["params"]["$offset"] for call in get.call_args_list[1:]] == [0, 1]


@pytest.mark.parametrize("corruption", ["missing_column", "invalid_encoding", "unusable_rows"])
def test_critical_data_errors_prevent_caching(tmp_path, monkeypatch, corruption):
    source = snapshot([("910010001901", "91001")])
    if corruption == "missing_column":
        source = source.drop(columns="municipiosede")
    elif corruption == "unusable_rows":
        source["municipiosede"] = ""
    content = b"\xff" if corruption == "invalid_encoding" else source.to_csv(index=False).encode("utf-8")
    count_response = Mock()
    count_response.json.return_value = [{"count": "1"}]
    csv_response = Mock(content=content)
    monkeypatch.setattr(reps.requests, "get", Mock(side_effect=[count_response, csv_response]))
    path = tmp_path / "reps.csv"

    with pytest.raises(ValueError):
        reps.load_reps(path)

    assert not path.exists()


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
