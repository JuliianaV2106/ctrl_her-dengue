"""Association between consultation delay and severe dengue, from SIVIGILA microdata.

The app does not use these results. Only aggregated tables are saved.
Run with: python -m dengue_equity.severity
"""

import numpy as np
import pandas as pd

from dengue_equity import sivigila

EXPERIMENTS = sivigila.ROOT / "data" / "experiments"
BY_DAY = EXPERIMENTS / "severity_by_delay.csv"
ASSOCIATIONS = EXPERIMENTS / "severity_associations.csv"
REPORT = sivigila.ROOT / "docs" / "severity_delay.md"

SEVERE_EVENT = "220"
LAB_CONFIRMED = "3"
Z = 1.959964
# Age units in the INS form: 1 years, 2 months, 3 days, 4 hours.
AGE_UNITS = {"1": 1, "2": 12, "3": 365.25, "4": 365.25 * 24}
AGE_GROUPS = [0, 5, 15, 45, 65, np.inf]
AGE_LABELS = ["0-4", "5-14", "15-44", "45-64", "65+"]
# Strata for each adjusted analysis. Case confirmation can depend on severity, so it is only
# used in a sensitivity analysis, never in the main adjustment.
ADJUSTMENTS = {
    "age_sex_year": ["age_group", "sex", "year"],
    "age_sex_year_department": ["age_group", "sex", "year", "department"],
    "plus_insurance": ["age_group", "sex", "year", "department", "insurance"],
    "plus_confirmation": ["age_group", "sex", "year", "department", "confirmation"],
}
MAIN_ADJUSTMENT = "age_sex_year_department"
SPARSE_SEVERE = 5


def prepare(cases: pd.DataFrame) -> pd.DataFrame:
    """Keep the variables of this analysis, one row per clean case."""
    ages = pd.to_numeric(cases["edad"], errors="coerce") / cases["uni_med"].map(AGE_UNITS)
    return pd.DataFrame({
        "delay": cases["delay"].astype(int),
        "severe": cases["cod_eve"].eq(SEVERE_EVENT),
        "age_group": pd.cut(ages, AGE_GROUPS, right=False, labels=AGE_LABELS).astype("string"),
        "sex": cases["sexo"],
        "year": cases["ano"],
        "department": cases["cod_dpto_r"].str.zfill(2),
        "insurance": cases["tip_ss"],
        "confirmation": cases["tip_cas"],
        "flagged_facility": cases["flagged_facility"],
    }, index=cases.index)


def wilson(events: pd.Series, total: pd.Series) -> tuple[pd.Series, pd.Series]:
    """95% Wilson interval for a proportion."""
    p = events / total
    centre = (p + Z**2 / (2 * total)) / (1 + Z**2 / total)
    half = Z * np.sqrt(p * (1 - p) / total + Z**2 / (4 * total**2)) / (1 + Z**2 / total)
    return centre - half, centre + half


def by_delay(data: pd.DataFrame) -> pd.DataFrame:
    """Severe dengue by day of delay, hiding days with fewer than 10 cases."""
    table = data.groupby("delay")["severe"].agg(cases="size", severe="sum")
    table["severe_share"] = table["severe"] / table["cases"]
    table["ci_low"], table["ci_high"] = wilson(table["severe"], table["cases"])
    return table[table["cases"] >= sivigila.MIN_PUBLISHED_CASES].reset_index()


def risk_ratio(late_severe, late_total, early_severe, early_total) -> tuple[float, float, float]:
    """Crude risk ratio with a 95% interval on the log scale."""
    ratio = (late_severe / late_total) / (early_severe / early_total)
    se = np.sqrt(1 / late_severe - 1 / late_total + 1 / early_severe - 1 / early_total)
    return ratio, ratio * np.exp(-Z * se), ratio * np.exp(Z * se)


def mantel_haenszel(late: pd.Series, severe: pd.Series, strata: pd.DataFrame) -> dict:
    """Mantel-Haenszel risk ratio with the Greenland-Robins 95% interval.

    Only strata with late and early cases contribute. The sparse-strata figures show how much
    of the information comes from strata with very few severe cases.
    """
    frame = strata.assign(late=late.to_numpy(), severe=severe.to_numpy())
    keys = list(strata.columns)
    counts = frame.groupby([*keys, "late"], observed=True)["severe"].agg(["size", "sum"]).unstack("late", fill_value=0)
    n1, a = counts[("size", True)], counts[("sum", True)]
    n0, c = counts[("size", False)], counts[("sum", False)]
    used = (n1 > 0) & (n0 > 0)
    n1, a, n0, c = n1[used], a[used], n0[used], c[used]
    total = n1 + n0
    r, s = a * n0 / total, c * n1 / total
    variance = ((n1 * n0 * (a + c) - a * c * total) / total**2).sum() / (r.sum() * s.sum())
    ratio = r.sum() / s.sum()
    se = np.sqrt(variance)
    sparse = (a + c) < SPARSE_SEVERE
    return {
        "ratio": ratio, "ci_low": ratio * np.exp(-Z * se), "ci_high": ratio * np.exp(Z * se),
        "strata": len(counts), "strata_used": int(used.sum()),
        "cases_used": int(total.sum()), "severe_used": int((a + c).sum()),
        "strata_without_severe": int(((a + c) == 0).sum()),
        "severe_in_sparse_strata": float((a + c)[sparse].sum() / (a + c).sum()),
    }


def populations(data: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """All cases and three sensitivity subsets."""
    return {
        "all": data,
        "lab_confirmed": data[data["confirmation"] == LAB_CONFIRMED],
        "without_flagged_facilities": data[~data["flagged_facility"]],
        "without_day_0": data[data["delay"] > 0],
    }


def associations(data: pd.DataFrame) -> pd.DataFrame:
    """Crude and adjusted risk ratios for every threshold, for all cases and lab-confirmed cases."""
    rows = []
    for population, subset in populations(data).items():
        for days in sivigila.THRESHOLDS:
            late = subset["delay"] >= days
            counts = {
                "late_cases": int(late.sum()), "late_severe": int(subset["severe"][late].sum()),
                "early_cases": int((~late).sum()), "early_severe": int(subset["severe"][~late].sum()),
            }
            ratio, low, high = risk_ratio(
                counts["late_severe"], counts["late_cases"], counts["early_severe"], counts["early_cases"]
            )
            base = {"population": population, "threshold_days": days, **counts}
            rows.append({**base, "adjustment": "crude", "ratio": ratio, "ci_low": low, "ci_high": high})
            for name, keys in ADJUSTMENTS.items():
                if population != "all" and name != MAIN_ADJUSTMENT:
                    continue
                complete = subset[keys].notna().all(axis=1) & subset[keys].ne("").all(axis=1)
                result = mantel_haenszel(late[complete], subset["severe"][complete], subset.loc[complete, keys])
                rows.append({**base, "adjustment": name, **result})
    return pd.DataFrame(rows)


def write_report(data: pd.DataFrame, days_table: pd.DataFrame, results: pd.DataFrame, raw_severe: int) -> None:
    """Document the association, its adjustment and its limits."""
    main_days = 4
    pick = results.set_index(["population", "threshold_days", "adjustment"])
    crude = pick.loc[("all", main_days, "crude")]
    adjusted = pick.loc[("all", main_days, MAIN_ADJUSTMENT)]
    lab = pick.loc[("lab_confirmed", main_days, MAIN_ADJUSTMENT)]
    no_day_0 = pick.loc[("without_day_0", main_days, MAIN_ADJUSTMENT)]
    day_0 = days_table.set_index("delay").loc[0]
    later = days_table[days_table["delay"].between(1, 3)]
    flagged = data["flagged_facility"] & data["delay"].eq(0)
    names = {
        "crude": "Sin ajuste", "age_sex_year": "Edad, sexo y año",
        "age_sex_year_department": "Edad, sexo, año y departamento (principal)",
        "plus_insurance": "Principal + régimen de salud", "plus_confirmation": "Principal + tipo de confirmación",
    }

    def interval(row) -> str:
        return f"{row['ratio']:.2f} ({row['ci_low']:.2f} a {row['ci_high']:.2f})"

    lines = [
        "# Consulta tardía y dengue grave",
        "",
        "Generado por `python -m dengue_equity.severity`. No editar a mano. Solo se publican tablas agregadas.",
        "",
        "## Resultado",
        "",
        f"Entre quienes consultaron **{main_days} días o más** después del primer síntoma, el {crude['late_severe'] / crude['late_cases']:.2%}",
        f"fue notificado como dengue grave, frente al {crude['early_severe'] / crude['early_cases']:.2%} de quienes consultaron antes.",
        f"La razón de proporciones es {interval(crude)} sin ajuste y {interval(adjusted)} con el ajuste principal.",
        f"Con solo casos confirmados por laboratorio es {interval(lab)}.",
        "Las razones de esta página son razones de proporciones (riesgos relativos), no de odds.",
        "",
        "**Es una asociación, no una relación causal.** No demuestra que consultar antes evite el dengue grave ni que",
        "las intervenciones de DengueEquity reduzcan complicaciones. Muestra que la demora coincide con más casos graves,",
        "lo que justifica identificar dónde se consulta tarde.",
        "",
        "## Datos",
        "",
        f"- {len(data):,} casos de 2024 y 2025 después de las exclusiones del [informe de calidad](data_quality.md).",
        f"- {int(data['severe'].sum()):,} notificados como dengue grave (evento 220). Antes de las exclusiones eran {raw_severe:,}.",
        "- Demora: días entre el inicio de síntomas y la consulta, de 0 a 14.",
        "- Intervalos del 95 %: Wilson para proporciones y escala logarítmica para razones.",
        "",
        "## Dengue grave por día de demora",
        "",
        "| Días | Casos | Graves | Proporción | IC 95 % |",
        "|---:|---:|---:|---:|---|",
    ]
    for row in days_table.itertuples():
        lines.append(
            f"| {row.delay} | {row.cases:,} | {row.severe:,} | {row.severe_share:.2%} | {row.ci_low:.2%} a {row.ci_high:.2%} |"
        )
    lines += [
        "",
        f"**El día 0 no sigue el patrón.** El {day_0['severe_share']:.2%} de quienes consultaron el mismo día fue grave, más que en",
        f"los días 1 a 3 ({later['severe'].sum() / later['cases'].sum():.2%}). Solo {int(flagged.sum()):,} de esos {int(day_0['cases']):,} casos vienen de",
        "instituciones marcadas en el informe de calidad, así que no lo explican. Puede deberse a casos graves",
        "desde el inicio, a fechas de inicio registradas igual a la consulta o a otra causa que no se puede comprobar.",
        f"El análisis principal lo incluye, lo que reduce la razón. Sin el día 0, la razón ajustada es {interval(no_day_0)}.",
        "",
        "## Umbrales",
        "",
        "| Población | Umbral | Graves / casos con consulta tardía | Graves / casos con consulta temprana | Ajuste | Razón (IC 95 %) |",
        "|---|---:|---|---|---|---|",
    ]
    population_names = {
        "all": "Todos", "lab_confirmed": "Confirmados por laboratorio",
        "without_flagged_facilities": "Sin instituciones marcadas", "without_day_0": "Sin demora de 0 días",
    }
    for row in results.itertuples():
        lines.append(
            f"| {population_names[row.population]} | {row.threshold_days} | {row.late_severe:,} / {row.late_cases:,} "
            f"| {row.early_severe:,} / {row.early_cases:,} | {names[row.adjustment]} | {interval(row._asdict())} |"
        )
    adjusted_rows = results[(results["adjustment"] != "crude") & (results["threshold_days"] == main_days)]
    lines += [
        "",
        "## Ajuste",
        "",
        "Se usó la razón de Mantel-Haenszel, que compara consulta tardía y temprana dentro de grupos parecidos.",
        "",
        "- **Principal:** grupo de edad (0-4, 5-14, 15-44, 45-64 y 65 o más), sexo, año y departamento de residencia.",
        "  Son anteriores a la consulta y pueden influir en la demora y en la gravedad.",
        "- **Régimen de salud:** solo como sensibilidad, porque puede estar en el camino entre el acceso y la demora.",
        "- **Tipo de confirmación:** solo como sensibilidad. Los casos graves reciben más pruebas de laboratorio, así",
        "  que la confirmación puede ser consecuencia de la gravedad. Ajustar por ella podría sesgar la razón.",
        "- No se ajusta por hospitalización, porque ocurre después de la consulta.",
        "",
        f"Estabilidad de los estratos ({main_days} días):",
        "",
        "| Población | Ajuste | Estratos | Con casos tardíos y tempranos | Sin graves | Graves en estratos con menos de 5 |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in adjusted_rows.itertuples():
        lines.append(
            f"| {population_names[row.population]} | {names[row.adjustment]} | {row.strata:,.0f} | {row.strata_used:,.0f} "
            f"| {row.strata_without_severe:,.0f} | {row.severe_in_sparse_strata:.0%} |"
        )
    lines += [
        "",
        "Mantel-Haenszel admite estratos pequeños, pero si muchos graves están en estratos escasos la estimación es",
        "menos estable. Por eso se comparan ajustes con distinto número de estratos.",
        "",
        "## Límites",
        "",
        "- **No hay muertes.** Todos los registros publicados figuran como vivos, así que no se analiza mortalidad.",
        "- **La gravedad puede estar mal medida en el tiempo.** El dengue grave suele aparecer entre los días 3 y 7.",
        "  Quien consulta el primer día puede ser clasificado antes de agravarse, si la notificación no se actualiza.",
        "- **Causalidad inversa.** La aparición de síntomas graves puede motivar la consulta y cambiar la demora.",
        "- **Confusión residual.** Faltan comorbilidades, infección previa, serotipo y calidad de la atención.",
        "- **Día 0 sin explicar.** Su exceso de casos graves no se puede atribuir a una causa con estos datos.",
        "- **Selección.** Solo se observan personas que consultaron y fueron notificadas.",
        "- El análisis es descriptivo y retrospectivo. Se usaron los mismos datos que en el resto del proyecto.",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    raw = sivigila.add_features(sivigila.load())
    raw_severe = int(raw["cod_eve"].eq(SEVERE_EVENT).sum())
    data = prepare(sivigila.apply_exclusions(raw))
    days_table, results = by_delay(data), associations(data)
    if int(days_table["severe"].sum()) != int(data["severe"].sum()):
        raise ValueError("The daily table does not add up to every severe case")
    EXPERIMENTS.mkdir(parents=True, exist_ok=True)
    days_table.round(5).to_csv(BY_DAY, index=False, lineterminator="\n")
    results.round(5).to_csv(ASSOCIATIONS, index=False, lineterminator="\n")
    write_report(data, days_table, results, raw_severe)
    print(f"Severe cases: {int(data['severe'].sum())} of {len(data)} ({raw_severe} before exclusions)")
    print(f"Saved {BY_DAY.relative_to(sivigila.ROOT)}, {ASSOCIATIONS.relative_to(sivigila.ROOT)} and {REPORT.relative_to(sivigila.ROOT)}")


if __name__ == "__main__":
    main()
