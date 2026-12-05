import pandas as pd
import pytest

from dengue_equity import divipola, municipality_context as mc, reps


CONTRACT = [
    "municipality_code", "municipality", "department", "latitude", "longitude",
    "health_sites", "dept_income_insufficient", "dept_perceived_poverty",
    "dept_uninsured", "dept_poor_insurance_service", "dept_no_formal_care",
]
ECV_COLUMNS = CONTRACT[6:]
CSV_DTYPES = {"municipality_code": "string", "health_sites": "Int64"}


@pytest.fixture
def sources():
    geography = pd.DataFrame(
        [
            ["08001", "Municipio C", "Departamento B", "7,0", "-74,0"],
            ["05002", "Municipio B", "Departamento A", "6,1", "-75,1"],
            ["05001", "Municipio A", "Departamento A", "6,0", "-75,0"],
        ],
        columns=["cod_mpio", "nom_mpio", "dpto", "latitud", "longitud"],
    )
    register = pd.DataFrame({
        "codigohabilitacionsede": ["s1", "s1", "s2", None, "outside"],
        "municipiosede": ["05001", "05001", "05001", "08001", "99001"],
        "fecha_corte_reps": reps.SOURCE_CUTOFF,
    })
    indicators = pd.DataFrame(
        [["05", 0.0, 1.0, 0.2, None, 0.5]], columns=["department_code", *ECV_COLUMNS]
    )
    return geography, reps.normalize_reps(register), indicators


def test_contract_and_missing_values(sources, tmp_path):
    geography, sites, indicators = sources
    context = mc.build_context(divipola.normalize_divipola(geography), sites, indicators)
    output = tmp_path / "context.csv"
    mc.write_context(context, output)
    result = pd.read_csv(output, dtype=CSV_DTYPES)

    assert result.columns.tolist() == CONTRACT
    assert result["municipality_code"].tolist() == ["05001", "05002", "08001"]
    assert result["municipality_code"].str.fullmatch(r"[0-9]{5}").all()
    assert result["municipality_code"].is_unique
    assert result["health_sites"].iloc[:2].tolist() == [2, 0]
    assert pd.isna(result.loc[2, "health_sites"])
    assert result.loc[2, ECV_COLUMNS].isna().all()
    assert result.loc[:1, "dept_poor_insurance_service"].isna().all()
    assert result.loc[:1, "dept_income_insufficient"].eq(0).all()
    assert result.loc[:1, "dept_perceived_poverty"].eq(1).all()
    pd.testing.assert_series_equal(result.loc[0, ECV_COLUMNS], result.loc[1, ECV_COLUMNS], check_names=False)


def test_rejects_duplicate_divipola_codes(sources):
    geography, _, _ = sources
    with pytest.raises(ValueError, match="Duplicate DIVIPOLA codes"):
        divipola.normalize_divipola(pd.concat([geography, geography.iloc[[0]]]))


def test_rejects_duplicate_department_rows(sources):
    geography, sites, indicators = sources
    duplicate = pd.concat([indicators, indicators])
    with pytest.raises(pd.errors.MergeError, match="many-to-one"):
        mc.build_context(divipola.normalize_divipola(geography), sites, duplicate)


@pytest.mark.parametrize("column,value", [("latitud", "91"), ("longitud", "-181")])
def test_rejects_invalid_coordinates(sources, column, value):
    geography, _, _ = sources
    geography.loc[0, column] = value
    with pytest.raises(ValueError, match="Invalid"):
        divipola.normalize_divipola(geography)


@pytest.mark.parametrize("value", [-0.01, 1.01, float("inf")])
def test_rejects_invalid_proportions(sources, value):
    geography, sites, indicators = sources
    indicators.loc[0, ECV_COLUMNS[0]] = value
    with pytest.raises(ValueError, match="between 0 and 1"):
        mc.build_context(divipola.normalize_divipola(geography), sites, indicators)


def test_delay_join_preserves_multiple_periods_and_rejects_duplicate_context(sources):
    geography, sites, indicators = sources
    context = mc.build_context(divipola.normalize_divipola(geography), sites, indicators)
    delay = pd.DataFrame({
        "municipality_code": ["05001", "08001", "05001"],
        "period": ["2024H1", "2025", "2024H2"],
        "cases": [11, 42, 17],
    }, index=[7, 1, 9])
    mc.validate_delay_join(context, delay)
    with pytest.raises(pd.errors.MergeError, match="many-to-one"):
        mc.validate_delay_join(pd.concat([context, context.iloc[[0]]]), delay)


@pytest.mark.parametrize(
    "code,error",
    [("99999", "99999"), ("5001", "five digits"), (pd.NA, "five digits")],
)
def test_rejects_invalid_or_unmatched_delay_codes(code, error):
    context = pd.DataFrame({"municipality_code": ["05001"]})
    delay = pd.DataFrame({"municipality_code": pd.Series([code], dtype="string")})
    with pytest.raises(ValueError, match=error):
        mc.validate_delay_join(context, delay)


def test_output_is_reproducible_regardless_of_source_row_order(sources, tmp_path):
    geography, sites, indicators = sources
    first = mc.build_context(divipola.normalize_divipola(geography), sites, indicators)
    second = mc.build_context(
        divipola.normalize_divipola(geography.iloc[::-1]), sites.iloc[::-1], indicators
    )
    output = tmp_path / "context.csv"
    mc.write_context(first, output)
    original = output.read_bytes()
    mc.write_context(second, output)
    assert output.read_bytes() == original


def test_published_csv_contract_and_sivigila_coverage():
    context = pd.read_csv(mc.OUTPUT, dtype=CSV_DTYPES)
    delay = pd.read_csv(divipola.DELAY_FILE, dtype=CSV_DTYPES)
    codes = context["municipality_code"]

    assert context.columns.tolist() == CONTRACT
    assert codes.str.fullmatch(r"[0-9]{5}", na=False).all() and codes.is_unique
    assert context[["municipality", "department"]].apply(
        lambda col: col.astype("string").str.strip().fillna("").ne("").all()
    ).all()
    assert context["latitude"].between(-90, 90).all()
    assert context["longitude"].between(-180, 180).all()
    assert context[ECV_COLUMNS].apply(lambda col: col.dropna().between(0, 1).all()).all()
    assert context.groupby(codes.str[:2])[ECV_COLUMNS].nunique(dropna=False).eq(1).all().all()
    assert delay["municipality_code"].isin(codes).all()
    mc.validate_delay_join(context, delay)

    joined = delay.merge(context, on="municipality_code", how="left", validate="many_to_one")
    pd.testing.assert_frame_equal(joined[delay.columns], delay)
