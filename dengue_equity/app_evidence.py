"""Read and reconcile published research outputs for the interface."""

import re

import pandas as pd

from dengue_equity.app_data import ROOT

TOP_K = 20
EXPERIMENTS = ROOT / "data" / "experiments"
QUALITY = ROOT / "docs" / "data_quality.md"


def cohort_counts() -> tuple[int, int]:
    report = QUALITY.read_text(encoding="utf-8")
    match = re.search(r"Registros leídos: \*\*([\d,]+)\*\*\. Registros usados: \*\*([\d,]+)\*\*", report)
    if match is None:
        raise ValueError(f"{QUALITY.name}: faltan los conteos de la cohorte")
    original, cohort = match.groups()
    return int(original.replace(",", "")), int(cohort.replace(",", ""))


def priority_comparison(delay, ranking, metrics):
    """Recover the observed denominator for both four-day selections."""
    outcomes = delay[delay["period"] == "2025"].set_index("municipality_code")
    four_day = metrics[metrics["threshold_days"] == 4]
    four_day = four_day[four_day["social_determinants"].astype(str).str.lower() == "false"]
    results = []
    for method, order in [("historical_delay", "rank"), ("case_volume", "cases_2024")]:
        top = ranking.sort_values(
            [order, "municipality_code"], ascending=[order == "rank", True]
        ).head(TOP_K)
        observed = outcomes.reindex(top["municipality_code"])
        denominator = int(observed["cases"].sum())
        numerator = int(observed["late_4"].sum())
        covered = int(observed["cases"].count())
        reported = four_day[four_day["method"] == method].set_index("metric")["value"]
        if (
            len(top) != TOP_K or not denominator
            or round(numerator / denominator, 4) != reported.get("top_late_rate_2025")
            or numerator != reported.get("top_late_patients_2025")
            or len(top) - covered != reported.get("top_without_2025_data")
        ):
            raise ValueError("La comparación de cuatro días no coincide con las métricas publicadas")
        results.append((method, numerator, denominator, covered))
    return results


def severity_result():
    path = EXPERIMENTS / "severity_associations.csv"
    if not path.exists():
        return None
    data = pd.read_csv(path)
    principal = data[
        (data["population"] == "all") & (data["threshold_days"] == 4)
        & (data["adjustment"] == "age_sex_year_department")
    ]
    if len(principal) != 1:
        raise ValueError(f"{path.name}: falta la estimación principal o está duplicada")
    return principal.iloc[0]


def ecv_controls():
    return pd.read_csv(EXPERIMENTS / "ecv_controls.csv").groupby("variant")[["mae", "spearman"]].mean()
