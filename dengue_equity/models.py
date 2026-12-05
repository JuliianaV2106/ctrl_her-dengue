"""Compare methods that rank municipalities by late dengue consultation.

Run with: python -m dengue_equity.models
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from dengue_equity.sivigila import MIN_RANKED_CASES, THRESHOLDS, TOP_K

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
DELAY = PROCESSED / "municipality_delay.csv"
METRICS = PROCESSED / "model_metrics.csv"
RANKING = PROCESSED / "municipality_ranking.csv"
REPORT = ROOT / "docs" / "model_evaluation.md"

# Train on the first half of 2024 to predict the second half. Test on all of 2024 to predict 2025.
TRAIN = (("2024H1",), "2024H2")
TEST = (("2024H1", "2024H2"), "2025")
SOCIAL = ["share_low_strata", "share_subsidized", "share_rural", "share_ethnic"]
BASELINE = "historical_delay"
CASE_VOLUME = "case_volume"
# (method, uses social determinants). The baseline repeats each municipality's 2024 rate.
METHODS = [
    (BASELINE, False),
    ("logistic_regression", False),
    ("logistic_regression", True),
    ("random_forest", False),
    ("random_forest", True),
]
MAIN_THRESHOLD = 4
SEED = 0
BOOTSTRAP_SAMPLES = 1000
LABELS = {
    BASELINE: "Referencia histórica",
    "logistic_regression": "Regresión logística",
    "random_forest": "Random Forest",
    CASE_VOLUME: "Volumen de casos",
}
SIZE_GROUPS = [(50, 199, "50 a 199 casos"), (200, 999, "200 a 999 casos"), (1000, None, "1.000 casos o más")]


def load_delay(path: Path = DELAY) -> pd.DataFrame:
    """Read municipal aggregates, keeping municipality codes as five digit text."""
    return pd.read_csv(path, dtype={"municipality_code": str, "period": str})


def summarize(delay: pd.DataFrame, periods: Sequence[str], days: int) -> pd.DataFrame:
    """Pool the given periods into one row per municipality.

    Shares are averaged with case weights, ignoring periods where a share is missing.
    """
    rows = delay[delay["period"].isin(periods)]
    municipality = rows["municipality_code"]
    result = rows.groupby(municipality)[["cases", f"late_{days}"]].sum()
    result = result.rename(columns={f"late_{days}": "late"})
    for column in SOCIAL:
        known_cases = rows["cases"].where(rows[column].notna())
        weighted = (rows[column] * rows["cases"]).groupby(municipality).sum(min_count=1)
        result[column] = weighted / known_cases.groupby(municipality).sum()
    result["late_rate"] = result["late"] / result["cases"]
    return result


def eligible_municipalities(delay: pd.DataFrame) -> pd.Index:
    """Municipalities with enough 2024 cases to be ranked. 2025 is never used."""
    cases_2024 = delay[delay["period"].str.startswith("2024")].groupby("municipality_code")["cases"].sum()
    return cases_2024[cases_2024 >= MIN_RANKED_CASES].index


def build_dataset(
    delay: pd.DataFrame, feature_periods: Sequence[str], target_period: str, days: int
) -> pd.DataFrame:
    """Return features from earlier periods and the outcome of the target period.

    Every eligible municipality is kept. Target columns are missing when the target period
    was not published, because it had fewer than 10 cases.
    """
    if target_period in feature_periods:
        raise ValueError("The target period cannot be used as a feature")
    features = summarize(delay, feature_periods, days)
    features = features[features.index.isin(eligible_municipalities(delay))].copy()
    # A percentile keeps case volume comparable between half a year and a full year.
    features["volume_rank"] = features["cases"].rank(pct=True)
    target = summarize(delay, [target_period], days)[["cases", "late"]].add_prefix("target_")
    return features.join(target, how="left")


def feature_columns(social: bool) -> list[str]:
    """Past delay and case volume, plus the SIVIGILA social determinants when requested."""
    return ["late_rate", "volume_rank"] + (SOCIAL if social else [])


def make_model(method: str) -> Pipeline:
    """Create an untrained model. Hyperparameters are fixed, so no data is used to tune them."""
    if method == "logistic_regression":
        classifier = LogisticRegression(max_iter=1000)
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), classifier)
    if method == "random_forest":
        classifier = RandomForestClassifier(n_estimators=500, min_samples_leaf=5, random_state=SEED, n_jobs=-1)
        return make_pipeline(SimpleImputer(strategy="median"), classifier)
    raise ValueError(f"Unknown method: {method}")


def fit(method: str, train: pd.DataFrame, social: bool) -> Pipeline:
    """Fit on municipal aggregates, using late and on-time cases as weights."""
    train = train.dropna(subset=["target_cases"])
    x = pd.concat([train[feature_columns(social)]] * 2)
    y = np.repeat([1, 0], len(train))
    weight = np.concatenate([train["target_late"], train["target_cases"] - train["target_late"]])
    model = make_model(method)
    model.fit(x, y, **{f"{model.steps[-1][0]}__sample_weight": weight})
    return model


def predict(method: str, model: Pipeline | None, data: pd.DataFrame, social: bool) -> pd.Series:
    """Predicted late consultation rate for each municipality."""
    if method == BASELINE:
        return data["late_rate"]
    probability = model.predict_proba(data[feature_columns(social)])[:, 1]
    return pd.Series(probability, index=data.index, name="predicted_late_rate")


def observed_rate(data: pd.DataFrame) -> pd.Series:
    return data["target_late"] / data["target_cases"]


def accuracy(predicted: pd.Series, data: pd.DataFrame) -> dict[str, float]:
    """Mean absolute error and Spearman correlation on municipalities with a known outcome."""
    observed = observed_rate(data)
    known = observed.notna()
    return {
        "mae": (predicted[known] - observed[known]).abs().mean(),
        "spearman": spearmanr(predicted[known], observed[known]).statistic,
        "municipalities": int(known.sum()),
    }


def selection(score: pd.Series, data: pd.DataFrame) -> dict[str, float]:
    """Outcome of choosing the TOP_K municipalities with the highest score.

    Chosen municipalities without a published 2025 row had fewer than 10 cases, so they add
    no late patients.
    """
    chosen = data.loc[score.sort_values(ascending=False, kind="stable").index[:TOP_K]]
    return {
        "top_late_rate_2024": chosen["late"].sum() / chosen["cases"].sum(),
        "top_late_rate_2025": chosen["target_late"].sum() / chosen["target_cases"].sum(),
        "top_late_patients_2025": chosen["target_late"].sum(),
        "top_without_2025_data": int(chosen["target_cases"].isna().sum()),
    }


def evaluate(delay: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Train every method for each threshold and return long-format metrics and predictions."""
    rows, predictions = [], {}
    for days in THRESHOLDS:
        train = build_dataset(delay, *TRAIN, days)
        test = build_dataset(delay, *TEST, days)
        for method, social in METHODS:
            model = None if method == BASELINE else fit(method, train, social)
            predicted = predict(method, model, test, social)
            predictions[method, social, days] = predicted
            metrics = accuracy(predicted, test) | selection(predicted, test)
            metrics["train_mae"] = accuracy(predict(method, model, train, social), train)["mae"]
            rows += metric_rows(method, social, days, metrics)
        # Choosing by case volume is the usual alternative. It predicts no rate, only an order.
        rows += metric_rows(CASE_VOLUME, False, days, selection(test["cases"], test))
    return pd.DataFrame(rows), predictions


def metric_rows(method: str, social: bool, days: int, metrics: dict[str, float]) -> list[dict]:
    """Convert metrics to the long format of the data contract."""
    return [
        {"method": method, "social_determinants": social, "threshold_days": days,
         "metric": name, "value": value}
        for name, value in metrics.items()
    ]


def metric_table(metrics: pd.DataFrame, days: int) -> pd.DataFrame:
    """One row per method and one column per metric, for a single threshold."""
    rows = metrics[metrics["threshold_days"] == days]
    return rows.pivot_table(index=["method", "social_determinants"], columns="metric", values="value")


def choose_method(metrics: pd.DataFrame, days: int = MAIN_THRESHOLD) -> tuple[str, bool]:
    """A model replaces the baseline only if it improves both MAE and Spearman correlation."""
    table = metric_table(metrics, days).drop(CASE_VOLUME, level="method")
    baseline = table.loc[(BASELINE, False)]
    better = table[(table["mae"] < baseline["mae"]) & (table["spearman"] > baseline["spearman"])]
    return better["mae"].idxmin() if len(better) else (BASELINE, False)


def build_ranking(test: pd.DataFrame, predicted: pd.Series) -> pd.DataFrame:
    """Rank every eligible municipality, following the data contract."""
    ranking = pd.DataFrame({
        "cases_2024": test["cases"],
        "late_rate_2024": test["late_rate"],
        "predicted_late_rate": predicted,
        "observed_late_rate_2025": observed_rate(test),
    }).sort_values("predicted_late_rate", ascending=False, kind="stable")
    ranking["rank"] = range(1, len(ranking) + 1)
    return ranking.round(4).rename_axis("municipality_code").reset_index()


def bootstrap_difference(predicted: pd.Series, reference: pd.Series, data: pd.DataFrame) -> dict:
    """95% intervals for the change in MAE and Spearman correlation against the reference."""
    observed = observed_rate(data)
    known = observed.notna().to_numpy()
    values = observed.to_numpy()[known], predicted.to_numpy()[known], reference.to_numpy()[known]
    generator = np.random.default_rng(SEED)
    differences = []
    for _ in range(BOOTSTRAP_SAMPLES):
        sample = generator.integers(0, known.sum(), known.sum())
        actual, model, base = (value[sample] for value in values)
        differences.append((
            np.abs(model - actual).mean() - np.abs(base - actual).mean(),
            spearmanr(model, actual).statistic - spearmanr(base, actual).statistic,
        ))
    low, high = np.percentile(differences, [2.5, 97.5], axis=0)
    return {"mae": (low[0], high[0]), "spearman": (low[1], high[1])}


def label(method: str, social: bool) -> str:
    if method in (BASELINE, CASE_VOLUME):
        return LABELS[method]
    return f"{LABELS[method]} {'con' if social else 'sin'} determinantes"


def mae_by_size(predictions: dict, test: pd.DataFrame) -> list[str]:
    """Rows of a table with the test error by municipality size."""
    error = {key: (predicted - observed_rate(test)).abs() for key, predicted in predictions.items()}
    lines = []
    for method, social in METHODS:
        cells = []
        for low, high, _ in SIZE_GROUPS:
            in_group = test["cases"].between(low, high if high else np.inf)
            cells.append(f"{error[method, social, MAIN_THRESHOLD][in_group].mean():.3f}")
        lines.append(f"| {label(method, social)} | {' | '.join(cells)} |")
    return lines


def write_report(delay: pd.DataFrame, metrics: pd.DataFrame, predictions: dict, chosen: tuple[str, bool]) -> None:
    """Document the chosen method, the evidence and where each method fails."""
    train = build_dataset(delay, *TRAIN, MAIN_THRESHOLD)
    test = build_dataset(delay, *TEST, MAIN_THRESHOLD)
    table = metric_table(metrics, MAIN_THRESHOLD)
    baseline = table.loc[(BASELINE, False)]
    known = test.dropna(subset=["target_cases"])
    national = known["target_late"].sum() / known["target_cases"].sum()
    in_size = {name: test["cases"].between(low, high if high else np.inf).sum() for low, high, name in SIZE_GROUPS}

    if chosen == (BASELINE, False):
        reason = (
            "Ningún modelo mejoró a la vez el error y el orden de los municipios, así que se usa la "
            "proporción de consulta tardía de 2024. Es el método más simple y el más fácil de explicar a "
            "una secretaría."
        )
    else:
        reason = f"{label(*chosen)} mejoró el error y el orden de los municipios frente a la referencia."
    lines = [
        "# Evaluación de modelos",
        "",
        "Generado por `python -m dengue_equity.models`. No editar a mano.",
        "",
        "## Decisión",
        "",
        f"**Método elegido: {label(*chosen)}.** Regla fijada antes de evaluar: un modelo reemplaza a la",
        "referencia histórica solo si reduce el error absoluto medio (MAE) y aumenta la correlación de",
        f"Spearman con el umbral de {MAIN_THRESHOLD} días. {reason}",
        "",
        "## Datos y validación",
        "",
        f"- **Entrenamiento:** variables de `2024H1` y resultado de `2024H2`, en {train['target_cases'].notna().sum()} municipios.",
        f"- **Prueba:** variables de todo 2024 y resultado de `2025`. Entran al ranking {len(test)} municipios con al",
        f"  menos {MIN_RANKED_CASES} casos en 2024. De ellos, {len(known)} tienen resultado publicado en 2025.",
        "- Ninguna variable, ajuste ni selección de municipios usa 2025. Los hiperparámetros están fijos.",
        "- Los modelos se ajustan sobre agregados municipales, con los casos tardíos y a tiempo como pesos.",
        "- **Determinantes sociales:** proporciones de SIVIGILA de estrato 1 y 2, régimen subsidiado, zona rural",
        "  y pertenencia étnica. REPS no entra porque es de 2026. La ECV se probó en un [experimento aparte](ecv_experiment.md).",
        "- Todos los métodos usan la demora pasada. Los modelos también usan el volumen de casos como percentil.",
        "",
        f"## Precisión en 2025 ({MAIN_THRESHOLD} días o más)",
        "",
        "El MAE está en proporción: 0.08 equivale a 8 puntos porcentuales.",
        "",
        "| Método | MAE en prueba | MAE en entrenamiento | Spearman |",
        "|---|---:|---:|---:|",
    ]
    for method, social in METHODS:
        row = table.loc[(method, social)]
        lines.append(f"| {label(method, social)} | {row['mae']:.3f} | {row['train_mae']:.3f} | {row['spearman']:.3f} |")
    lines += [
        "",
        "### Incertidumbre frente a la referencia",
        "",
        f"Intervalos del 95 % con {BOOTSTRAP_SAMPLES:,} remuestreos de municipios. Un MAE negativo es mejor;",
        "una diferencia de Spearman positiva es mejor. Si el intervalo incluye 0, la diferencia no es clara.",
        "",
        "| Método | Cambio en MAE | Cambio en Spearman |",
        "|---|---|---|",
    ]
    reference = predictions[BASELINE, False, MAIN_THRESHOLD]
    for method, social in METHODS[1:]:
        interval = bootstrap_difference(predictions[method, social, MAIN_THRESHOLD], reference, test)
        cells = " | ".join(f"{low:+.3f} a {high:+.3f}" for low, high in interval.values())
        lines.append(f"| {label(method, social)} | {cells} |")
    lines += [
        "",
        f"## Priorización con capacidad de {TOP_K} municipios",
        "",
        f"Cada criterio elige {TOP_K} municipios con datos de 2024 y se mide qué pasó en 2025. En los",
        f"municipios evaluados, el {national:.1%} de los pacientes de 2025 consultó tarde.",
        "",
        "| Criterio | Consulta tardía 2024 | Consulta tardía 2025 | Pacientes tardíos 2025 | Sin datos 2025 |",
        "|---|---:|---:|---:|---:|",
    ]
    for method, social in [*METHODS, (CASE_VOLUME, False)]:
        row = table.loc[(method, social)]
        lines.append(
            f"| {label(method, social)} | {row['top_late_rate_2024']:.1%} | {row['top_late_rate_2025']:.1%} "
            f"| {row['top_late_patients_2025']:,.0f} | {row['top_without_2025_data']:.0f} |"
        )
    lines += [
        "",
        "Elegir por **tasa** encuentra los municipios con mayor desigualdad, que suelen ser pequeños. Elegir por",
        "**volumen** encuentra más pacientes tardíos, pero en municipios cuya tasa es parecida a la nacional.",
        "",
        "## Umbrales de 3 y 5 días",
        "",
        "| Umbral | Método | MAE | Spearman | Consulta tardía 2025 del top 20 | Método elegido |",
        "|---:|---|---:|---:|---:|---|",
    ]
    for days in THRESHOLDS:
        days_table = metric_table(metrics, days)
        winner = label(*choose_method(metrics, days))
        for method, social in METHODS:
            row = days_table.loc[(method, social)]
            lines.append(
                f"| {days} | {label(method, social)} | {row['mae']:.3f} | {row['spearman']:.3f} "
                f"| {row['top_late_rate_2025']:.1%} | {winner} |"
            )
    rf = table.loc[[("random_forest", False), ("random_forest", True)]]
    best_model = table.drop([BASELINE, CASE_VOLUME], level="method")["mae"].idxmin()
    volume = table.loc[(CASE_VOLUME, False)]
    lines += [
        "",
        "## Dónde falla cada método",
        "",
        f"- **Referencia histórica:** sobrestima a los municipios extremos. Su top {TOP_K} pasó de",
        f"  {baseline['top_late_rate_2024']:.1%} de consulta tardía en 2024 a {baseline['top_late_rate_2025']:.1%} en 2025. Parte de esa",
        "  caída es regresión a la media, no una mejora real. Aun así, conserva el mejor orden de municipios.",
        f"- **Regresión logística:** baja el MAE porque acerca las tasas extremas al promedio, pero eso no mejora",
        "  el orden de los municipios, que es lo que decide a quién priorizar.",
        f"- **Random Forest:** su error en entrenamiento ({rf['train_mae'].min():.3f}) es menor que en prueba",
        f"  ({rf['mae'].min():.3f}). Con pocos cientos de municipios aprende parte del ruido.",
        f"- **Volumen de casos:** encuentra {volume['top_late_patients_2025']:,.0f} pacientes tardíos, pero su tasa de 2025",
        f"  ({volume['top_late_rate_2025']:.1%}) es casi la nacional. Prioriza ciudades grandes, no demoras.",
        f"- El menor MAE lo obtiene {label(*best_model)} ({table.loc[best_model, 'mae']:.3f} frente a {baseline['mae']:.3f}).",
        "",
        "### Error por tamaño del municipio",
        "",
        "MAE en 2025 según los casos de 2024. Los municipios pequeños tienen tasas más inestables.",
        "",
        "| Método | " + " | ".join(f"{name} ({count})" for name, count in in_size.items()) + " |",
        "|---|" + "---:|" * len(SIZE_GROUPS),
        *mae_by_size(predictions, test),
        "",
        f"## Asociaciones ({MAIN_THRESHOLD} días, regresión logística con determinantes)",
        "",
        "Coeficientes con variables estandarizadas. Un valor positivo indica que la variable acompaña una",
        "mayor consulta tardía cuando las demás se mantienen iguales. **Son asociaciones, no causas.**",
        "",
        "| Variable | Coeficiente |",
        "|---|---:|",
    ]
    model = fit("logistic_regression", train, social=True)
    for name, value in zip(feature_columns(True), model[-1].coef_[0]):
        lines.append(f"| `{name}` | {value:+.3f} |")
    lines += [
        "",
        "## Límites",
        "",
        "- La evaluación es retrospectiva. 2025 es el último año cerrado de SIVIGILA.",
        "- Los modelos aprenden con medio año de variables y se prueban con un año completo, que es menos ruidoso.",
        f"- {len(test) - len(known)} municipios del ranking no tienen resultado en 2025 porque tuvieron menos de 10 casos.",
        "- Una consulta tardía no demuestra que se haya negado la atención. Solo se observan pacientes reportados.",
        "- Para priorizar en 2026 se debe repetir el cálculo con los datos de 2025.",
    ]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    delay = load_delay()
    metrics, predictions = evaluate(delay)
    chosen = choose_method(metrics)
    test = build_dataset(delay, *TEST, MAIN_THRESHOLD)
    build_ranking(test, predictions[*chosen, MAIN_THRESHOLD]).to_csv(RANKING, index=False)
    metrics.round(4).to_csv(METRICS, index=False)
    write_report(delay, metrics, predictions, chosen)
    print(f"Chosen method: {label(*chosen)}")
    print(f"Saved {RANKING.relative_to(ROOT)}, {METRICS.relative_to(ROOT)} and {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
