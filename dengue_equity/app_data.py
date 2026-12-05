"""Data layer for the Streamlit app. Pure pandas, no Streamlit imports."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
SAMPLE_DIR = ROOT / "data" / "sample"

MIN_PUBLISHED_CASES = 10
SHARES = ["share_low_strata", "share_subsidized", "share_rural", "share_ethnic"]

# Required columns of the data contract. The context file may add `dept_*` columns.
CONTRACT: dict[str, list[str]] = {
    "municipality_delay": [
        "municipality_code", "period", "cases", "late_3", "late_4", "late_5", *SHARES,
    ],
    "municipality_context": [
        "municipality_code", "municipality", "department", "latitude", "longitude", "health_sites",
    ],
    "municipality_ranking": [
        "municipality_code", "cases_2024", "late_rate_2024", "predicted_late_rate",
        "observed_late_rate_2025", "rank",
    ],
    "model_metrics": ["method", "social_determinants", "threshold_days", "metric", "value"],
    "strategies": ["barrier", "profile_signal", "intervention", "message", "source"],
}

# Strategy signal -> column of the municipality table that must be in the top quartile.
HIGH_SIGNALS = {
    "share_rural_high": "share_rural",
    "share_subsidized_high": "share_subsidized",
    "share_low_strata_high": "share_low_strata",
    "share_ethnic_high": "share_ethnic",
    "late_rate_high": "late_rate",
}

SIGNAL_LABELS = {
    "share_rural_high": "Alta proporción de casos en zona rural",
    "share_subsidized_high": "Alta proporción de afiliados al régimen subsidiado",
    "share_low_strata_high": "Alta proporción de casos en estratos 1 y 2",
    "share_ethnic_high": "Alta proporción de población con pertenencia étnica",
    "few_health_sites": "Pocas sedes de servicios de salud",
    "late_rate_high": "Alta proporción de consulta tardía",
}

DEPT_LABELS = {
    "dept_income_insufficient": "Hogares con ingresos insuficientes para los gastos mínimos",
    "dept_perceived_poverty": "Hogares que se consideran pobres",
    "dept_uninsured": "Personas sin afiliación a salud",
    "dept_poor_insurance_service": "Afiliados que califican mal el servicio de su entidad de salud",
    "dept_no_formal_care": (
        "Personas cuya acción principal ante un problema de salud reciente sin hospitalización "
        "fue distinta de acudir a atención formal"
    ),
}
MISSING = "Sin dato"


def dept_label(column: str) -> str:
    """Spanish label of a `dept_*` column. Unknown columns become a readable version of the name."""
    return DEPT_LABELS.get(column) or column.removeprefix("dept_").replace("_", " ").capitalize()


def format_count(value) -> str:
    """Whole number with a dot as thousands separator (10.056). Missing values give "Sin dato"."""
    return MISSING if pd.isna(value) else f"{int(value):,}".replace(",", ".")


def signal_label(signal: str) -> str:
    """Spanish text for a strategy signal. Unknown codes become a readable version of the code."""
    return SIGNAL_LABELS.get(signal) or str(signal).replace("_", " ").capitalize()


def has_social_determinants(values: pd.Series) -> pd.Series:
    """True only for explicit true values (True, "True", "true", "1", 1). Empty or NaN is False."""
    text = values.astype("string").str.strip().str.lower()
    return text.isin(["true", "1", "1.0"]).fillna(False).astype(bool)


def load(
    name: str, processed_dir: Path = PROCESSED_DIR, sample_dir: Path = SAMPLE_DIR
) -> tuple[pd.DataFrame, bool]:
    """Read a contract file from processed data, or from sample data if it is missing.

    Returns the table and whether it comes from the sample folder.
    """
    path = processed_dir / f"{name}.csv"
    is_sample = not path.exists()
    if is_sample:
        path = sample_dir / f"{name}.csv"
    data = pd.read_csv(path, dtype={"municipality_code": str})
    missing = [column for column in CONTRACT[name] if column not in data.columns]
    if missing:
        raise ValueError(f"{path.name} is missing required columns: {', '.join(missing)}")
    if "municipality_code" in data.columns:
        data["municipality_code"] = data["municipality_code"].str.strip().str.zfill(5)
    return data, is_sample


def department_code(code: pd.Series) -> pd.Series:
    """DANE department code: the first two digits of the municipality code."""
    return code.str[:2]


def suppress_small(data: pd.DataFrame, min_cases: int = MIN_PUBLISHED_CASES) -> pd.DataFrame:
    """Drop groups with fewer than `min_cases` cases. Never show them, whatever the filter."""
    return data[data["cases"] >= max(min_cases, MIN_PUBLISHED_CASES)]


def filter_min_cases(data: pd.DataFrame, min_cases: int) -> pd.DataFrame:
    """Keep groups with at least `min_cases` cases (and never fewer than the publishing floor)."""
    return suppress_small(data, min_cases)


def add_late_rate(data: pd.DataFrame, days: int) -> pd.DataFrame:
    """Add `late_rate`: share of cases with a delay of `days` days or more."""
    return data.assign(late_rate=data[f"late_{days}"] / data["cases"])


def national_rate(data: pd.DataFrame, days: int) -> float:
    """Late rate of all cases pooled together."""
    return data[f"late_{days}"].sum() / data["cases"].sum()


def department_rates(delay: pd.DataFrame, days: int) -> pd.DataFrame:
    """Late rate by department code and period."""
    grouped = delay.assign(department_code=department_code(delay["municipality_code"]))
    grouped = grouped.groupby(["department_code", "period"], as_index=False)[["cases", f"late_{days}"]].sum()
    return add_late_rate(suppress_small(grouped), days)


def weighted_shares(delay: pd.DataFrame) -> pd.Series:
    """Cases-weighted mean of the social shares. Missing values are ignored."""
    values = delay[SHARES]
    weights = values.notna().mul(delay["cases"], axis=0)
    return (values.fillna(0).mul(delay["cases"], axis=0).sum() / weights.sum()).rename("value")


def municipality_table(delay: pd.DataFrame, days: int, period: str | None = None) -> pd.DataFrame:
    """One row per municipality: cases, late rate and shares, pooled over the chosen period(s)."""
    data = delay if period is None else delay[delay["period"] == period]
    rows = {
        code: {"cases": group["cases"].sum(), f"late_{days}": group[f"late_{days}"].sum(), **weighted_shares(group)}
        for code, group in data.groupby("municipality_code")
    }
    table = pd.DataFrame.from_dict(rows, orient="index").rename_axis("municipality_code")
    return add_late_rate(suppress_small(table), days).reset_index()


def municipality_signals(code: str, table: pd.DataFrame, context: pd.DataFrame) -> list[str]:
    """Signals that describe a municipality compared with the rest of `table`.

    A `*_high` signal means the value is above the 75th percentile of `table`. `few_health_sites`
    means health_sites is in the bottom quartile of `context`.
    """
    signals = []
    row = table[table["municipality_code"] == code]
    if not row.empty:
        for signal, column in HIGH_SIGNALS.items():
            value = row[column].iloc[0]
            if pd.notna(value) and value > table[column].quantile(0.75):
                signals.append(signal)
    sites = context.set_index("municipality_code")["health_sites"]
    if code in sites.index and sites[code] <= sites.quantile(0.25):
        signals.append("few_health_sites")
    return signals


def match_strategies(strategies: pd.DataFrame, signals: list[str]) -> pd.DataFrame:
    """Rows of strategies.csv whose `profile_signal` is among the municipality signals."""
    return strategies[strategies["profile_signal"].isin(signals)]
