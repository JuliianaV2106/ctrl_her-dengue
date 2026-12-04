"""Build the municipal context CSV from DIVIPOLA, REPS and DANE ECV.

Run with: python -m dengue_equity.municipality_context
"""

from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from dengue_equity import divipola, ecv, reps

OUTPUT = divipola.ROOT / "data" / "processed" / "municipality_context.csv"
KEY = "municipality_code"
ECV_COLUMNS = [
    "dept_income_insufficient",
    "dept_perceived_poverty",
    "dept_uninsured",
    "dept_poor_insurance_service",
    "dept_no_formal_care",
]
OUTPUT_COLUMNS = [*divipola.SOURCE_COLUMNS.values(), "health_sites", *ECV_COLUMNS]


def build_context(
    catalogue: pd.DataFrame, sites: pd.DataFrame, indicators: pd.DataFrame
) -> pd.DataFrame:
    """Preserve the DIVIPOLA catalogue and attach nullable context values."""
    health_sites = reps.count_health_sites(sites, catalogue[KEY])
    context = catalogue.merge(health_sites, on=KEY, how="left", validate="one_to_one")
    context[ecv.DEPARTMENT] = context[KEY].str[:2]
    context = context.merge(
        indicators[[ecv.DEPARTMENT, *ECV_COLUMNS]],
        on=ecv.DEPARTMENT, how="left", validate="many_to_one",
    )

    proportions = context[ECV_COLUMNS]
    invalid = proportions.notna() & ~(proportions.ge(0) & proportions.le(1))
    if invalid.any().any():
        raise ValueError("ECV proportions must be between 0 and 1")
    distinct = context.groupby(ecv.DEPARTMENT)[ECV_COLUMNS].nunique(dropna=False)
    if distinct.gt(1).any().any():
        raise ValueError("ECV values must be consistent within each department")
    if set(context[KEY]) != set(catalogue[KEY]) or len(context) != len(catalogue):
        raise ValueError("Context must preserve every DIVIPOLA entity exactly once")
    return context[OUTPUT_COLUMNS].sort_values(KEY, ignore_index=True)


def validate_delay_join(context: pd.DataFrame, delay: pd.DataFrame) -> None:
    """Verify that each SIVIGILA row can be enriched without changing its data."""
    codes = delay[KEY].astype("string")
    if not codes.str.fullmatch(r"[0-9]{5}", na=False).all():
        raise ValueError("SIVIGILA municipality codes must contain exactly five digits")
    expected = delay.assign(municipality_code=codes).reset_index(drop=True)
    context = context.assign(municipality_code=context[KEY].astype("string"))
    joined = expected.merge(context, on=KEY, how="left", validate="many_to_one", indicator=True)
    unmatched = joined.loc[joined["_merge"].eq("left_only"), KEY].unique()
    if len(unmatched):
        raise ValueError(f"SIVIGILA codes without municipal context: {', '.join(sorted(unmatched))}")
    if not joined[expected.columns].equals(expected):
        raise ValueError("Context join changed the original SIVIGILA rows")


def write_context(context: pd.DataFrame, output: Path) -> None:
    """Replace the output only after writing the entire validated dataset."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix=".tmp", delete=False) as file:
        partial = Path(file.name)
    try:
        context.to_csv(partial, index=False, lineterminator="\n")
        partial.replace(output)
    finally:
        partial.unlink(missing_ok=True)


def main() -> None:
    catalogue = divipola.load_divipola()
    sites = reps.load_reps()
    indicators, _ = ecv.build_indicators(
        ecv.load_chapter("dwellings"), ecv.load_chapter("health"), ecv.load_chapter("households")
    )
    context = build_context(catalogue, sites, indicators)
    delay = pd.read_csv(divipola.DELAY_FILE, dtype={KEY: "string"})
    validate_delay_join(context, delay)
    write_context(context, OUTPUT)

    print(f"Contexto: {len(context)} entidades, {len(context.columns)} columnas")
    print(f"SIVIGILA: {len(delay)} filas y {delay[KEY].nunique()} códigos conservados")
    print("Filas por período:", delay["period"].value_counts().sort_index().to_dict())
    print("Valores faltantes por columna:")
    print(context.isna().sum().to_string())
    print(f"CSV: {OUTPUT.relative_to(divipola.ROOT)}")


if __name__ == "__main__":
    main()
