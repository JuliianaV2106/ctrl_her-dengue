"""Generate synthetic sample data for the app.

Run with: python -m dengue_equity.make_sample
Everything here is invented, except the ranking, which reuses the real delay file if present.
"""

import numpy as np
import pandas as pd

from dengue_equity.app_data import PROCESSED_DIR, SAMPLE_DIR

SEED = 42
PERIODS = ["2024H1", "2024H2", "2025"]
# DANE department code -> (name, approximate centroid latitude, longitude)
DEPARTMENTS = {
    "05": ("Antioquia", 6.9, -75.5), "08": ("Atlántico", 10.7, -74.9),
    "11": ("Bogotá D.C.", 4.65, -74.1), "13": ("Bolívar", 9.0, -74.5),
    "15": ("Boyacá", 5.6, -73.1), "17": ("Caldas", 5.2, -75.5),
    "18": ("Caquetá", 1.0, -73.9), "19": ("Cauca", 2.4, -76.8),
    "20": ("Cesar", 9.5, -73.5), "23": ("Córdoba", 8.4, -75.7),
    "25": ("Cundinamarca", 4.9, -74.2), "27": ("Chocó", 5.7, -76.7),
    "41": ("Huila", 2.6, -75.5), "44": ("La Guajira", 11.4, -72.5),
    "47": ("Magdalena", 10.2, -74.2), "50": ("Meta", 3.9, -73.0),
    "52": ("Nariño", 1.3, -77.6), "54": ("Norte de Santander", 8.0, -72.9),
    "63": ("Quindío", 4.5, -75.7), "66": ("Risaralda", 5.2, -75.9),
    "68": ("Santander", 6.9, -73.2), "70": ("Sucre", 9.0, -75.2),
    "73": ("Tolima", 4.0, -75.2), "76": ("Valle del Cauca", 3.8, -76.6),
    "81": ("Arauca", 6.8, -70.9), "85": ("Casanare", 5.3, -71.7),
    "86": ("Putumayo", 0.4, -76.6), "88": ("San Andrés", 12.55, -81.7),
    "91": ("Amazonas", -1.5, -71.5), "94": ("Guainía", 2.8, -68.5),
    "95": ("Guaviare", 2.0, -72.6), "97": ("Vaupés", 0.8, -70.5),
    "99": ("Vichada", 4.9, -69.5),
}
STRATEGIES = [
    ("Distancia y acceso rural", "share_rural_high",
     "Brigadas de salud y puntos de orientación en veredas y corregimientos.",
     "Si tiene fiebre, no espere: acuda al puesto de salud más cercano desde el primer día."),
    ("Barreras de aseguramiento", "share_subsidized_high",
     "Jornadas de afiliación y orientación sobre cómo acceder a la atención con el régimen actual.",
     "Su afiliación le da derecho a consulta. Pregunte en su EPS o en la secretaría de salud."),
    ("Condiciones económicas", "share_low_strata_high",
     "Apoyo para el transporte a la consulta y rutas de atención cercanas a los barrios.",
     "Consultar a tiempo evita complicaciones. Pregunte por las rutas de atención de su barrio."),
    ("Pertinencia cultural", "share_ethnic_high",
     "Mensajes en lenguas locales, con apoyo de autoridades y promotores comunitarios.",
     "Los síntomas de dengue pueden cuidarse a tiempo. Consulte con su promotor de salud."),
    ("Baja oferta de servicios", "few_health_sites",
     "Telemedicina, puestos de atención temporales y rutas de remisión claras.",
     "Si no hay sede cerca, llame a la línea de la secretaría de salud para orientación."),
    ("Reconocimiento de signos de alarma", "late_rate_high",
     "Campañas de signos de alarma en colegios, mercados y emisoras locales.",
     "Fiebre, dolor de cabeza y dolor detrás de los ojos: consulte pronto, no espere a empeorar."),
]
SOURCE = "Ejemplo, reemplazar con contenido del equipo"


def sample_delay(rng: np.random.Generator, n: int = 60) -> pd.DataFrame:
    """Synthetic delay table with n municipalities and three periods."""
    depts = list(DEPARTMENTS)
    codes = sorted({f"{rng.choice(depts)}{rng.integers(1, 900):03d}" for _ in range(n * 2)})[:n]
    rows = []
    for code in codes:
        base = rng.beta(6, 5)
        shares = rng.beta(2, 4, size=4)
        for period in PERIODS:
            cases = int(rng.integers(12, 400))
            late_3 = rng.binomial(cases, min(base + 0.2, 0.95))
            late_4 = rng.binomial(late_3, 0.68)
            late_5 = rng.binomial(late_4, 0.6)
            rows.append([code, period, cases, late_3, late_4, late_5, *shares.round(3)])
    columns = ["municipality_code", "period", "cases", "late_3", "late_4", "late_5",
               "share_low_strata", "share_subsidized", "share_rural", "share_ethnic"]
    return pd.DataFrame(rows, columns=columns)


def sample_context(rng: np.random.Generator, codes: list[str]) -> pd.DataFrame:
    """Synthetic context: department centroid plus jitter, and department-level columns."""
    dept_values = {d: rng.uniform(0.1, 0.6, size=2).round(3) for d in DEPARTMENTS}
    rows = []
    for code in codes:
        name, lat, lon = DEPARTMENTS.get(code[:2], (f"Departamento {code[:2]}", 4.5, -74.0))
        jitter = rng.uniform(-0.6, 0.6, size=2)
        poverty, internet = dept_values.get(code[:2], (0.3, 0.3))
        rows.append([code, f"Municipio {code}", name, round(lat + jitter[0], 4), round(lon + jitter[1], 4),
                     int(rng.integers(1, 40)), poverty, internet])
    return pd.DataFrame(rows, columns=[
        "municipality_code", "municipality", "department", "latitude", "longitude",
        "health_sites", "dept_poverty_share", "dept_internet_access_share"])


def sample_ranking(rng: np.random.Generator, delay: pd.DataFrame, min_cases: int = 50) -> pd.DataFrame:
    """Ranking built from the delay data with a naive blend of history and the national mean."""
    in_2024 = delay[delay["period"].isin(["2024H1", "2024H2"])].groupby("municipality_code")[["cases", "late_4"]].sum()
    in_2024 = in_2024[in_2024["cases"] >= min_cases]
    rate_2024 = in_2024["late_4"] / in_2024["cases"]
    data = delay[delay["period"] == "2025"].set_index("municipality_code")
    observed = (data["late_4"] / data["cases"]).reindex(in_2024.index)
    national = rate_2024.mean()
    predicted = rate_2024 * 0.9 + national * 0.1 + rng.normal(0, 0.02, len(rate_2024))
    ranking = pd.DataFrame({
        "cases_2024": in_2024["cases"], "late_rate_2024": rate_2024.round(3),
        "predicted_late_rate": predicted.round(3), "observed_late_rate_2025": observed.round(3)})
    ranking["rank"] = ranking["predicted_late_rate"].rank(ascending=False, method="first").astype(int)
    return ranking.sort_values("rank").reset_index()


def sample_metrics() -> pd.DataFrame:
    """Plausible, invented metrics in the format of the real model_metrics.csv."""
    # method -> (social_determinants options, top_late_rate_2025 at 4 days)
    methods = {
        "case_volume": ([False], 0.46), "historical_delay": ([False], 0.68),
        "logistic_regression": ([False, True], 0.63), "random_forest": ([False, True], 0.65),
    }
    rows = []
    for method, (options, rate) in methods.items():
        for social in options:
            for days, shift in ((3, 0.12), (4, 0.0), (5, -0.12)):
                bonus = 0.01 if social else 0.0
                top_rate = round(rate + shift + bonus, 4)
                values = {
                    "mae": round(0.085 - bonus - (0.01 if method in ("logistic_regression", "random_forest") else 0), 4),
                    "spearman": round(0.62 + bonus * 3 + (0.02 if method == "random_forest" else 0), 4),
                    "municipalities": 442.0,
                    "top_late_rate_2024": round(top_rate + 0.02, 4),
                    "top_late_rate_2025": top_rate,
                    "top_late_patients_2025": float(round(top_rate * 3000)),
                    "top_without_2025_data": 1.0,
                    "train_mae": round(0.085 - bonus, 4),
                }
                rows += [[method, social, days, metric, value] for metric, value in values.items()]
    return pd.DataFrame(rows, columns=["method", "social_determinants", "threshold_days", "metric", "value"])


def main() -> None:
    rng = np.random.default_rng(SEED)
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    synthetic = sample_delay(rng)
    real_path = PROCESSED_DIR / "municipality_delay.csv"
    real = pd.read_csv(real_path, dtype={"municipality_code": str}) if real_path.exists() else synthetic
    codes = sorted(set(real["municipality_code"]) | set(synthetic["municipality_code"]))
    synthetic.to_csv(SAMPLE_DIR / "municipality_delay.csv", index=False)
    sample_context(rng, codes).to_csv(SAMPLE_DIR / "municipality_context.csv", index=False)
    sample_ranking(rng, real).to_csv(SAMPLE_DIR / "municipality_ranking.csv", index=False)
    sample_metrics().to_csv(SAMPLE_DIR / "model_metrics.csv", index=False)
    pd.DataFrame(STRATEGIES, columns=["barrier", "profile_signal", "intervention", "message"]).assign(
        source=SOURCE).to_csv(SAMPLE_DIR / "strategies.csv", index=False)
    print(f"Saved sample data in {SAMPLE_DIR}")


if __name__ == "__main__":
    main()
