"""Build municipal delay indicators from public SIVIGILA microdata.

Run with: python -m dengue_equity.sivigila
"""

from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUTPUT = ROOT / "data" / "processed" / "municipality_delay.csv"
REPORT = ROOT / "docs" / "data_quality.md"
SOURCE_URL = "https://portalsivigila.ins.gov.co/Microdatos/{name}"
FILES = [f"Datos_{year}_{event}.xlsx" for year in (2024, 2025) for event in (210, 220)]

THRESHOLDS = (3, 4, 5)
MAX_DELAY_DAYS = 14
MIN_PUBLISHED_CASES = 10
MIN_RANKED_CASES = 50
TOP_K = 20


def download(name: str) -> Path:
    """Download one SIVIGILA file unless it already exists."""
    path = RAW_DIR / name
    if not path.exists():
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        with requests.get(SOURCE_URL.format(name=name), stream=True, timeout=120) as response:
            response.raise_for_status()
            with partial.open("wb") as file:
                for chunk in response.iter_content(chunk_size=1 << 20):
                    file.write(chunk)
        partial.replace(path)
    return path


def load() -> pd.DataFrame:
    """Read every file as text, with lowercase columns and trimmed values."""
    frames = []
    for name in FILES:
        print(f"Reading {name}")
        frame = pd.read_excel(download(name), engine="calamine", dtype=str)
        frames.append(frame.rename(columns=str.lower))
    cases = pd.concat(frames, ignore_index=True)
    return cases.apply(lambda column: column.str.strip())


def parse_date(values: pd.Series) -> pd.Series:
    """Parse SIVIGILA dates such as '22/03/2025 12:00:00 a. m.'."""
    return pd.to_datetime(values.str.split().str[0], format="%d/%m/%Y", errors="coerce")


def add_features(cases: pd.DataFrame) -> pd.DataFrame:
    """Add delay, residence municipality, period and quality flags."""
    result = cases.copy()
    result["delay"] = (parse_date(cases["fec_con"]) - parse_date(cases["ini_sin"])).dt.days
    result["municipality_code"] = cases["cod_dpto_r"].str.zfill(2) + cases["cod_mun_r"].str.zfill(3)
    first_half = cases["semana"].astype(int) <= 26
    result["period"] = cases["ano"].where(
        cases["ano"] != "2024", first_half.map({True: "2024H1", False: "2024H2"})
    )
    result["duplicate"] = cases.drop(columns="consecutive").duplicated()

    facility = cases["cod_pre"] + "-" + cases["cod_sub"]
    same_day = (result["delay"] == 0).groupby(facility).transform("mean")
    result["flagged_facility"] = (same_day > 0.5) & (facility.map(facility.value_counts()) >= 50)
    return result


def exclusion_rules(cases: pd.DataFrame) -> dict[str, pd.Series]:
    """Return one mask per exclusion rule. True means the record is removed."""
    return {
        "Caso descartado o error de digitación": cases["ajuste"].isin(["6", "D"]),
        "Posible duplicado": cases["duplicate"],
        "Residencia en el exterior": cases["cod_dpto_r"].str.zfill(2) == "01",
        f"Demora inválida o mayor de {MAX_DELAY_DAYS} días": ~cases["delay"].between(0, MAX_DELAY_DAYS),
    }


def apply_exclusions(cases: pd.DataFrame) -> pd.DataFrame:
    """Keep only records that pass every exclusion rule."""
    excluded = pd.concat(exclusion_rules(cases).values(), axis=1).any(axis=1)
    return cases[~excluded]


def share(values: pd.Series, selected: list[str], valid: list[str]) -> pd.Series:
    """Mark selected categories as 1, other valid ones as 0 and the rest as missing."""
    return values.isin(selected).astype(float).where(values.isin(valid))


def aggregate(cases: pd.DataFrame) -> pd.DataFrame:
    """Aggregate cases by municipality and period, hiding small groups."""
    columns = {f"late_{days}": (cases["delay"] >= days).astype(int) for days in THRESHOLDS}
    # Category codes come from the official INS basic data form (FOR-R02.0000-001).
    columns["share_low_strata"] = share(cases["estrato"], ["1", "2"], list("123456"))
    columns["share_subsidized"] = share(cases["tip_ss"], ["S"], list("PECSN"))
    columns["share_rural"] = share(cases["area"], ["2", "3"], list("123"))
    columns["share_ethnic"] = share(cases["per_etn"], list("12345"), list("123456"))

    grouped = cases.assign(**columns).groupby(["municipality_code", "period"])
    result = grouped.agg(
        cases=("delay", "size"),
        **{name: (name, "sum" if name.startswith("late") else "mean") for name in columns},
    )
    return result[result["cases"] >= MIN_PUBLISHED_CASES].round(3).reset_index()


def top_municipalities(cases: pd.DataFrame, days: int = 4) -> set[str]:
    """Return the municipalities with the highest late consultation rate in 2024."""
    late = (cases["delay"] >= days)[cases["ano"] == "2024"]
    rates = late.groupby(cases["municipality_code"]).agg(["mean", "size"])
    return set(rates[rates["size"] >= MIN_RANKED_CASES]["mean"].nlargest(TOP_K).index)


def write_report(cases: pd.DataFrame, clean: pd.DataFrame) -> None:
    """Document how exclusions and doubtful records change the results."""
    rules = exclusion_rules(cases)
    located = cases[~rules["Residencia en el exterior"]]
    scenarios = {
        "Principal": clean,
        "Sin aplicar exclusiones (salvo residencia en el exterior)": located,
        "Sin instituciones señaladas": clean[~clean["flagged_facility"]],
        "Solo casos confirmados": clean[clean["nom_est_f_caso"].str.startswith("Confirmado")],
    }
    reference = top_municipalities(clean)
    facility = cases["cod_pre"] + "-" + cases["cod_sub"]
    lines = [
        "# Calidad de los datos",
        "",
        "Generado por `python -m dengue_equity.sivigila`. No editar a mano.",
        "",
        f"Registros leídos: **{len(cases):,}**. Registros usados: **{len(clean):,}**.",
        "",
        "## Registros excluidos",
        "",
        "Un registro puede cumplir más de una regla.",
        "",
        "| Regla | Registros |",
        "|---|---:|",
        *[f"| {name} | {mask.sum():,} |" for name, mask in rules.items()],
        "",
        "## Registros dudosos",
        "",
        f"Se señalaron **{facility[cases['flagged_facility']].nunique()} instituciones** con al menos 50 casos y más",
        "de la mitad de las consultas el mismo día del primer síntoma. Sus registros se conservan",
        f"({clean['flagged_facility'].sum():,} casos) y su efecto se mide en la siguiente tabla.",
        "",
        "## Efecto sobre los resultados",
        "",
        f"La última columna compara los {TOP_K} municipios con mayor proporción de consulta tardía en 2024",
        f"(cuatro días o más, con al menos {MIN_RANKED_CASES} casos) frente al escenario principal.",
        "",
        "| Escenario | Casos | 3 días o más | 4 días o más | 5 días o más | Municipios en común |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, data in scenarios.items():
        rates = " | ".join(f"{(data['delay'] >= days).mean():.1%}" for days in THRESHOLDS)
        common = len(reference & top_municipalities(data))
        lines.append(f"| {name} | {len(data):,} | {rates} | {common} de {TOP_K} |")
    lines += ["", "## Efecto del umbral", ""]
    for days in (3, 5):
        common = len(reference & top_municipalities(clean, days))
        lines.append(f"- Con {days} días se conservan {common} de los {TOP_K} municipios prioritarios.")
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    cases = add_features(load())
    clean = apply_exclusions(cases)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    aggregate(clean).to_csv(OUTPUT, index=False)
    write_report(cases, clean)
    print(f"Saved {OUTPUT.relative_to(ROOT)} and {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
