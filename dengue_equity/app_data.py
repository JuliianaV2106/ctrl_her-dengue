"""Data layer for the Streamlit app. Pure pandas, no Streamlit imports."""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
SAMPLE_DIR = ROOT / "data" / "sample"

MIN_PUBLISHED_CASES = 10
SHARES = ["share_low_strata", "share_subsidized", "share_rural", "share_ethnic"]

# Required columns of the production data contract.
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
    "share_subsidized_high": "Alta proporción de casos notificados en el régimen subsidiado",
    "share_low_strata_high": "Alta proporción de casos en estratos 1 y 2",
    "share_ethnic_high": "Alta proporción de casos notificados con pertenencia étnica",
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
    name: str, processed_dir: Path = PROCESSED_DIR, sample_dir: Path | None = None
) -> tuple[pd.DataFrame, bool]:
    """Read production data. Example data requires an explicit directory.

    Returns the table and whether it comes from the sample folder.
    """
    path = processed_dir / f"{name}.csv"
    is_sample = not path.exists()
    if is_sample and sample_dir is not None:
        path = sample_dir / f"{name}.csv"
    data = pd.read_csv(path, dtype={"municipality_code": str})
    required = CONTRACT[name] + (list(DEPT_LABELS) if name == "municipality_context" else [])
    missing = [column for column in required if column not in data.columns]
    if missing:
        raise ValueError(f"{path.name} is missing required columns: {', '.join(missing)}")
    if data.empty:
        raise ValueError(f"{path.name}: el archivo no contiene filas")
    if "municipality_code" in data.columns:
        data["municipality_code"] = data["municipality_code"].str.strip().str.zfill(5)
        if not data["municipality_code"].str.fullmatch(r"[0-9]{5}").fillna(False).all():
            raise ValueError(f"{path.name}: códigos DIVIPOLA inválidos")
    keys = {
        "municipality_delay": ["municipality_code", "period"],
        "municipality_context": ["municipality_code"],
        "municipality_ranking": ["municipality_code"],
        "model_metrics": ["method", "social_determinants", "threshold_days", "metric"],
        "strategies": ["profile_signal"],
    }[name]
    if data.duplicated(keys).any():
        raise ValueError(f"{path.name}: claves duplicadas ({', '.join(keys)})")
    ranges = {
        "municipality_delay": {"cases": (1, None), **dict.fromkeys(SHARES, (0, 1)),
                               **dict.fromkeys(["late_3", "late_4", "late_5"], (0, None))},
        "municipality_context": {"latitude": (-90, 90), "longitude": (-180, 180),
                                 "health_sites": (0, None), **dict.fromkeys(DEPT_LABELS, (0, 1))},
        "municipality_ranking": {"cases_2024": (1, None), "rank": (1, None),
                                 **dict.fromkeys(["late_rate_2024", "predicted_late_rate", "observed_late_rate_2025"], (0, 1))},
        "model_metrics": {"threshold_days": (3, 5)},
        "strategies": {},
    }[name]
    for column, (lower, upper) in ranges.items():
        values = pd.to_numeric(data[column], errors="coerce")
        invalid = (data[column].notna() & values.isna()) | values.lt(lower)
        if upper is not None:
            invalid |= values.gt(upper)
        if invalid.any():
            raise ValueError(f"{path.name}: valores inválidos en {column}")
        data[column] = values
    required_values = {
        "municipality_delay": ["cases", "late_3", "late_4", "late_5", "period"],
        "municipality_context": ["municipality", "department"],
        "municipality_ranking": ["cases_2024", "rank", "late_rate_2024", "predicted_late_rate"],
        "model_metrics": ["method", "threshold_days", "metric"],
        "strategies": CONTRACT["strategies"],
    }[name]
    if data[required_values].isna().any().any():
        raise ValueError(f"{path.name}: faltan valores obligatorios")
    if name == "municipality_delay" and (
        (data["late_5"] > data["late_4"]) | (data["late_4"] > data["late_3"]) | (data["late_3"] > data["cases"])
    ).any():
        raise ValueError(f"{path.name}: conteos de demora incompatibles con los casos publicados")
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
    columns = ["cases", f"late_{days}", *SHARES]
    table = pd.DataFrame.from_dict(rows, orient="index").reindex(columns=columns).rename_axis("municipality_code")
    return add_late_rate(suppress_small(table), days).reset_index()


@dataclass(frozen=True)
class Signal:
    code: str
    value: float | None
    cutoff: float | None
    status: str


def signal_evidence(code, table, context, eligible, known_cases=None):
    """Assess the existing quartile rules and preserve the reason for each inactive signal."""
    row = table[table["municipality_code"] == code]
    known_cases = None if known_cases is None or pd.isna(known_cases) else known_cases
    signals = []
    for signal, column in HIGH_SIGNALS.items():
        value = None if row.empty or pd.isna(row[column].iloc[0]) else float(row[column].iloc[0])
        quantile = eligible[column].quantile(0.75)
        cutoff = None if pd.isna(quantile) else float(quantile)
        if known_cases is not None and code not in eligible["municipality_code"].values:
            status = "below_minimum"
        elif value is None or cutoff is None:
            status = "missing"
        else:
            status = "active" if value > cutoff else "inactive"
        signals.append(Signal(signal, value, cutoff, status))
    sites = context.set_index("municipality_code")["health_sites"]
    value, cutoff = sites.get(code), sites.quantile(0.25)
    value = None if pd.isna(value) else float(value)
    cutoff = None if pd.isna(cutoff) else float(cutoff)
    status = "missing" if value is None or cutoff is None else ("active" if value <= cutoff else "inactive")
    signals.append(Signal("few_health_sites", value, cutoff, status))
    return signals


def municipality_signals(code: str, table: pd.DataFrame, context: pd.DataFrame) -> list[str]:
    return [item.code for item in signal_evidence(code, table, context, table) if item.status == "active"]


def match_strategies(strategies: pd.DataFrame, signals: list[str]) -> pd.DataFrame:
    """Rows of strategies.csv whose `profile_signal` is among the municipality signals."""
    return strategies[strategies["profile_signal"].isin(signals)]
