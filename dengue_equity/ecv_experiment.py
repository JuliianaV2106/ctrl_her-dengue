"""Test whether departmental ECV 2022 indicators help to predict late consultation.

The app does not use these results. It takes about five minutes.
Run with: python -m dengue_equity.ecv_experiment
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.pipeline import Pipeline

from dengue_equity import models
from dengue_equity.municipality_context import ECV_COLUMNS
from dengue_equity.sivigila import THRESHOLDS, TOP_K

CONTEXT = models.PROCESSED / "municipality_context.csv"
METRICS = models.ROOT / "data" / "experiments" / "ecv_metrics.csv"
CONTROLS = models.ROOT / "data" / "experiments" / "ecv_controls.csv"
REPORT = models.ROOT / "docs" / "ecv_experiment.md"

WEAK_INDICATOR = "dept_no_formal_care"
FEATURE_SETS = {
    "epidemiological": models.feature_columns(False),
    "sivigila": models.feature_columns(True),
    "sivigila_ecv": models.feature_columns(True) + ECV_COLUMNS,
    "sivigila_ecv_reduced": models.feature_columns(True) + [c for c in ECV_COLUMNS if c != WEAK_INDICATOR],
}
# Published variants that this experiment must reproduce.
PUBLISHED = {"epidemiological": False, "sivigila": True}
CONTROL_SEEDS = range(30)
ALGORITHMS = ["logistic_regression", "random_forest"]
BASELINE = (models.BASELINE, "none")
LABELS = {
    "none": "", "epidemiological": "A. Epidemiológicas", "sivigila": "B. A + SIVIGILA",
    "sivigila_ecv": "C. B + ECV", "sivigila_ecv_reduced": "C sin el indicador débil",
}
CONTROL_LABELS = {
    "sivigila": "1. SIVIGILA sin ECV", "real_ecv": "2. SIVIGILA + ECV real",
    "shuffled_ecv": "3. SIVIGILA + ECV permutada", "department": "4. SIVIGILA + departamento, sin ECV",
}


def load_ecv(path: Path = CONTEXT) -> pd.DataFrame:
    """Departmental indicators by municipality code. REPS is never read, because it is from 2026."""
    columns = ["municipality_code", *ECV_COLUMNS]
    return pd.read_csv(path, usecols=columns, dtype={"municipality_code": str}).set_index("municipality_code")


def add_ecv(data: pd.DataFrame, ecv: pd.DataFrame) -> pd.DataFrame:
    """Attach the department's values to each municipality, keeping every row."""
    missing = data.index.difference(ecv.index)
    if len(missing):
        raise ValueError(f"Municipalities without ECV context: {', '.join(missing)}")
    return data.join(ecv, validate="one_to_one")


def fit(method: str, train: pd.DataFrame, columns: list[str], seed: int = models.SEED) -> Pipeline:
    """Same procedure as models.fit, for any list of columns and random seed."""
    train = train.dropna(subset=["target_cases"])
    x = pd.concat([train[columns]] * 2)
    y = np.repeat([1, 0], len(train))
    weight = np.concatenate([train["target_late"], train["target_cases"] - train["target_late"]])
    model = models.make_model(method)
    if method == "random_forest":
        model[-1].set_params(random_state=seed)
    return model.fit(x, y, **{f"{model.steps[-1][0]}__sample_weight": weight})


def evaluate(delay: pd.DataFrame, ecv: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Evaluate the baseline and every algorithm with every feature set, for each threshold."""
    rows, predictions = [], {}
    for days in THRESHOLDS:
        train = add_ecv(models.build_dataset(delay, *models.TRAIN, days), ecv)
        test = add_ecv(models.build_dataset(delay, *models.TEST, days), ecv)
        predictions[(*BASELINE, days)] = test["late_rate"]
        for method in ALGORITHMS:
            for name, columns in FEATURE_SETS.items():
                probability = fit(method, train, columns).predict_proba(test[columns])[:, 1]
                predictions[method, name, days] = pd.Series(probability, index=test.index)
        for (method, name, threshold), predicted in predictions.items():
            if threshold == days:
                metrics = models.accuracy(predicted, test) | models.selection(predicted, test)
                rows.append({"method": method, "features": name, "threshold_days": days, **metrics})
    return pd.DataFrame(rows), predictions


def check_reproduction(results: pd.DataFrame, published: pd.DataFrame) -> None:
    """Stop if the variants without ECV differ from the published metrics."""
    wide = published.pivot(
        index=["method", "social_determinants", "threshold_days"], columns="metric", values="value"
    )
    for row in results[results["features"].isin(["none", *PUBLISHED])].to_dict("records"):
        expected = wide.loc[(row["method"], PUBLISHED.get(row["features"], False), row["threshold_days"])]
        for metric in ("mae", "spearman", "top_late_rate_2025", "top_late_patients_2025"):
            if abs(row[metric] - expected[metric]) > 0.0001:
                raise ValueError(f"{row['method']} {row['features']} does not reproduce the published {metric}")


def department_interval(predicted: pd.Series, reference: pd.Series, test: pd.DataFrame) -> dict[str, tuple]:
    """95% intervals for the change in MAE and Spearman, resampling whole departments.

    Municipalities of a department share the same ECV values, so they are not independent.
    """
    observed = models.observed_rate(test)
    known = observed.notna().to_numpy()
    actual, model, base = (s.to_numpy()[known] for s in (observed, predicted, reference))
    departments = test.index[known].str[:2]
    groups = [np.flatnonzero(departments == code) for code in departments.unique()]
    generator = np.random.default_rng(models.SEED)
    differences = []
    for _ in range(models.BOOTSTRAP_SAMPLES):
        chosen = generator.integers(0, len(groups), len(groups))
        sample = np.concatenate([groups[i] for i in chosen])
        differences.append((
            np.abs(model[sample] - actual[sample]).mean() - np.abs(base[sample] - actual[sample]).mean(),
            spearmanr(model[sample], actual[sample]).statistic - spearmanr(base[sample], actual[sample]).statistic,
        ))
    low, high = np.percentile(differences, [2.5, 97.5], axis=0)
    return {"mae": (low[0], high[0]), "spearman": (low[1], high[1])}


def shuffle_departments(ecv: pd.DataFrame, generator: np.random.Generator) -> pd.DataFrame:
    """Give each department the complete ECV profile of a random department."""
    codes = ecv.index.str[:2]
    profiles = ecv.groupby(codes).first()
    shuffled = profiles.iloc[generator.permutation(len(profiles))].set_axis(profiles.index)
    return shuffled.loc[codes].set_axis(ecv.index)


def department_columns(codes: pd.Index) -> pd.DataFrame:
    """One yes/no column per department, without any ECV value."""
    return pd.get_dummies(pd.Series(codes.str[:2], index=codes), prefix="department", dtype=float)


def run_controls(delay: pd.DataFrame, ecv: pd.DataFrame) -> pd.DataFrame:
    """Compare real ECV values with two controls that only identify the department.

    Each seed changes the Random Forest and draws a new shuffle of the ECV profiles.
    """
    train = models.build_dataset(delay, *models.TRAIN, models.MAIN_THRESHOLD)
    test = models.build_dataset(delay, *models.TEST, models.MAIN_THRESHOLD)
    sivigila, departments = FEATURE_SETS["sivigila"], department_columns(ecv.index)
    rows = []
    for seed in CONTROL_SEEDS:
        shuffled = shuffle_departments(ecv, np.random.default_rng(seed))
        variants = {
            "sivigila": ecv[[]], "real_ecv": ecv, "shuffled_ecv": shuffled, "department": departments,
        }
        for name, extra in variants.items():
            columns = [*sivigila, *extra.columns]
            model = fit("random_forest", add_ecv(train, extra), columns, seed)
            probability = model.predict_proba(add_ecv(test, extra)[columns])[:, 1]
            predicted = pd.Series(probability, index=test.index)
            metrics = models.accuracy(predicted, test) | models.selection(predicted, test)
            rows.append({"variant": name, "seed": seed, **metrics})
    return pd.DataFrame(rows)


def beats_baseline(results: pd.DataFrame, days: int) -> pd.DataFrame:
    """Original rule: a model must improve both MAE and Spearman."""
    rows = results[results["threshold_days"] == days]
    baseline = rows[rows["method"] == models.BASELINE].iloc[0]
    return rows[(rows["mae"] < baseline["mae"]) & (rows["spearman"] > baseline["spearman"])]


def label(method: str, features: str) -> str:
    return f"{models.LABELS[method]} {LABELS[features]}".strip()


def write_report(results: pd.DataFrame, predictions: dict, test: pd.DataFrame, controls: pd.DataFrame) -> None:
    """Document the comparison, its uncertainty and the geographic controls."""
    days = models.MAIN_THRESHOLD
    means = controls.groupby("variant").mean()
    by_seed = controls.pivot(index="seed", columns="variant", values=["mae", "spearman"])
    real_mae, real_spearman = by_seed["mae"]["real_ecv"], by_seed["spearman"]["real_ecv"]
    as_good = {
        name: ((by_seed["mae"][name] <= real_mae).sum(), (by_seed["spearman"][name] >= real_spearman).sum())
        for name in ("shuffled_ecv", "department")
    }
    seeds = len(by_seed)
    if max(as_good["shuffled_ecv"]) > 0.05 * seeds:
        conclusion = (
            "**No hay evidencia de que el contenido social de la ECV mejore la predicción.** Random Forest mejora al "
            "agregarla, pero mejora casi igual con perfiles permutados entre departamentos. La ganancia parece venir "
            "de identificar el departamento."
        )
    else:
        conclusion = (
            "**El contenido de la ECV aporta información predictiva.** Random Forest mejora más con los perfiles "
            "reales que con perfiles permutados entre departamentos."
        )
    lines = [
        "# Experimento: determinantes sociales de la ECV 2022",
        "",
        "Generado por `python -m dengue_equity.ecv_experiment`. No editar a mano.",
        "",
        "## Conclusión",
        "",
        conclusion,
        "",
        "**Recomendación: conservar la referencia histórica.** Las razones están en [Decisión](#decisión). La",
        "aplicación y el ranking no usan estos resultados.",
        "",
        "## Comparación",
        "",
        "- **A:** demora pasada y volumen de casos.",
        "- **B:** A y cuatro determinantes de SIVIGILA.",
        "- **C:** B y cinco indicadores departamentales de la ECV 2022.",
        f"- **C sin el indicador débil:** excluye `{WEAK_INDICATOR}`, que tiene pocas respuestas en algunos departamentos.",
        "",
        "Los periodos, los municipios y los parámetros son los de la [evaluación de modelos](model_evaluation.md).",
        "A y B reproducen sus resultados. REPS no entra porque es de 2026.",
        "",
        "| Umbral | Método | MAE | Spearman | Consulta tardía 2025 del top 20 | Pacientes tardíos 2025 | Sin datos 2025 |",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for row in results.itertuples():
        lines.append(
            f"| {row.threshold_days} | {label(row.method, row.features)} | {row.mae:.3f} | {row.spearman:.3f} "
            f"| {row.top_late_rate_2025:.1%} | {row.top_late_patients_2025:,.0f} | {row.top_without_2025_data} |"
        )
    lines += [
        "",
        f"## Incertidumbre ({days} días)",
        "",
        f"Intervalos del 95 % con {models.BOOTSTRAP_SAMPLES:,} remuestreos de departamentos completos. Un MAE negativo es",
        "mejor; un Spearman positivo es mejor. Si el intervalo incluye 0, la diferencia no es clara.",
        "",
        "| Método | Frente a | Cambio en MAE | Cambio en Spearman |",
        "|---|---|---|---|",
    ]
    for method in ALGORITHMS:
        for name in ("sivigila_ecv", "sivigila_ecv_reduced"):
            for reference in ((method, "sivigila"), BASELINE):
                interval = department_interval(
                    predictions[method, name, days], predictions[(*reference, days)], test
                )
                cells = " | ".join(f"{low:+.3f} a {high:+.3f}" for low, high in interval.values())
                lines.append(f"| {label(method, name)} | {label(*reference)} | {cells} |")
    lines += [
        "",
        "## ¿Es el contenido social o el departamento?",
        "",
        f"Random Forest con el umbral de {days} días. Cada valor es el promedio de {seeds} semillas. En cada una cambian el",
        "modelo y la permutación. La permutación da a cada departamento el perfil completo de otro: sigue siendo",
        "reconocible, pero sus datos sociales son falsos. La variante 4 usa una columna de sí o no por departamento.",
        "",
        "| Variante | MAE | Spearman | Consulta tardía 2025 del top 20 | Pacientes tardíos 2025 | Top 20 con resultado |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, text in CONTROL_LABELS.items():
        row = means.loc[name]
        lines.append(
            f"| {text} | {row['mae']:.4f} | {row['spearman']:.3f} | {row['top_late_rate_2025']:.1%} "
            f"| {row['top_late_patients_2025']:,.0f} | {TOP_K - row['top_without_2025_data']:.1f} de {TOP_K} |"
        )
    lines += [
        "",
        f"El MAE y Spearman se calculan en los mismos {means['municipalities'].iloc[0]:.0f} municipios con resultado en 2025, de {len(test)} evaluados.",
        "",
        f"- **Permutada frente a real:** igualó o superó a la ECV real en {as_good['shuffled_ecv'][0]} de {seeds} semillas según el MAE y en",
        f"  {as_good['shuffled_ecv'][1]} de {seeds} según Spearman.",
        f"- **Departamento frente a real:** la igualó o superó en {as_good['department'][0]} de {seeds} semillas según el MAE y en",
        f"  {as_good['department'][1]} de {seeds} según Spearman.",
        "",
        "La variante 4 recupera buena parte de la mejora, pero no toda. La diferencia no demuestra un aporte social,",
        "porque la ECV permutada también la supera en promedio. Una explicación posible es que los valores numéricos",
        "permiten al modelo agrupar departamentos con una sola división, y las columnas de sí o no los separan uno a uno.",
        "",
        "## Regla de selección",
        "",
        "Un modelo reemplaza a la referencia histórica solo si mejora el MAE y Spearman. Con esa regla, pasarían:",
        "",
    ]
    for threshold in THRESHOLDS:
        winners = beats_baseline(results, threshold)
        names = ", ".join(label(m, f) for m, f in zip(winners["method"], winners["features"])) or "ninguno"
        lines.append(f"- **{threshold} días:** {names}.")
    lines += [
        "",
        "Cumplir la regla no demuestra que los determinantes sociales expliquen la mejora.",
        "",
        "## Decisión",
        "",
        "Random Forest con la ECV cumple la regla original. Aun así, se recomienda conservar la referencia histórica:",
        "",
        "- **No es una mejora social.** Presentarla como aporte de los determinantes sería incorrecto.",
        "- **La mejora del orden es incierta.** Frente a la referencia, el intervalo de Spearman de Random Forest con los",
        "  cinco indicadores incluye 0. El del modelo sin el indicador débil queda apenas por encima.",
        "- **La utilidad práctica es pequeña.** La consulta tardía de los 20 municipios elegidos cambia poco.",
        "- **La evaluación es retrospectiva.** Hace falta confirmar la mejora con datos que no se hayan consultado.",
        "- **La referencia es más fácil de explicar** a una secretaría de salud.",
        "",
        "El siguiente paso sería probar un modelo con el departamento en los datos de 2026, con la regla fijada antes.",
        "",
        "## Límites",
        "",
        "- La ECV solo tiene 33 perfiles departamentales. No describe municipios ni pacientes.",
        "- Los resultados de 2025 ya se habían consultado. Es una extensión retrospectiva, no una validación nueva.",
        "- Los controles se agregaron después de ver que Random Forest mejoraba.",
        "- Las semillas miden la variación del modelo y de las permutaciones, no la de los datos de 2025.",
        "- Se probaron varias combinaciones, lo que aumenta la posibilidad de que alguna gane por azar.",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    delay, ecv = models.load_delay(), load_ecv()
    results, predictions = evaluate(delay, ecv)
    check_reproduction(results, pd.read_csv(models.METRICS))
    METRICS.parent.mkdir(parents=True, exist_ok=True)
    results.round(4).to_csv(METRICS, index=False, lineterminator="\n")
    test = models.build_dataset(delay, *models.TEST, models.MAIN_THRESHOLD)
    controls = run_controls(delay, ecv)
    controls.round(4).to_csv(CONTROLS, index=False, lineterminator="\n")
    write_report(results, predictions, test, controls)
    print(f"Saved {METRICS.parent.relative_to(models.ROOT)} and {REPORT.relative_to(models.ROOT)}")


if __name__ == "__main__":
    main()
