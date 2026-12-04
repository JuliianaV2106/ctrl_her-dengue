"""Count unique REPS sites by DIVIPOLA code for the territorial profile.

Run with: python -m dengue_equity.reps
"""

from io import BytesIO
from pathlib import Path

import pandas as pd
import requests

from dengue_equity import divipola

SOURCE_URL = "https://www.datos.gov.co/resource/c36g-9fc2"
SOURCE_LIMIT = 100_000
SOURCE_CUTOFF = "Fecha corte REPS: Mar 12 2026  3:11PM"
RAW_FILE = divipola.ROOT / "data" / "raw" / "reps_c36g-9fc2_2026-03-12.csv"
SOURCE_COLUMNS = ["codigohabilitacionsede", "municipiosede", "fecha_corte_reps"]


def normalize_reps(source: pd.DataFrame) -> pd.DataFrame:
    """Normalize the reported site ID and the municipality where it is located."""
    missing = set(SOURCE_COLUMNS) - set(source.columns)
    if missing:
        raise ValueError(f"Missing REPS columns: {', '.join(sorted(missing))}")
    cutoff = source["fecha_corte_reps"].astype("string").str.strip()
    if source.empty or not cutoff.eq(SOURCE_CUTOFF).fillna(False).all():
        raise ValueError("Expected the REPS snapshot dated March 12, 2026")

    site_ids = source["codigohabilitacionsede"].astype("string").str.strip()
    codes = source["municipiosede"].astype("string").str.strip()
    return pd.DataFrame({
        "site_id": site_ids.mask(site_ids.eq("")),
        "municipality_code": codes.where(codes.str.fullmatch(r"[0-9]{5}", na=False)),
    }).drop_duplicates(ignore_index=True)


def load_reps(path: Path = RAW_FILE) -> pd.DataFrame:
    """Download and cache the complete selection of REPS columns on first use."""
    if path.exists():
        return normalize_reps(pd.read_csv(path, dtype="string", keep_default_na=False))

    count = requests.get(f"{SOURCE_URL}.json", params={"$select": "count(*)"}, timeout=60)
    count.raise_for_status()
    expected_rows = int(count.json()[0]["count"])
    if not 0 < expected_rows < SOURCE_LIMIT:
        raise ValueError("REPS row count is outside the supported download range")

    response = requests.get(
        f"{SOURCE_URL}.csv",
        params={"$select": ",".join(SOURCE_COLUMNS), "$limit": SOURCE_LIMIT, "$order": ":id"},
        timeout=90,
    )
    response.raise_for_status()
    source = pd.read_csv(BytesIO(response.content), dtype="string", keep_default_na=False)
    if len(source) != expected_rows:
        raise ValueError(f"Incomplete REPS download: expected {expected_rows}, got {len(source)}")
    sites = normalize_reps(source)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_bytes(response.content)
    partial.replace(path)
    return sites


def count_health_sites(sites: pd.DataFrame, municipality_codes: pd.Series) -> pd.DataFrame:
    """Return nullable counts on the DIVIPOLA index, without guessing assignments."""
    located = sites.dropna(subset=["municipality_code"])
    identified = located.dropna(subset=["site_id"])
    ambiguous_ids = identified.loc[identified["site_id"].duplicated(keep=False), "site_id"]
    ambiguous = identified["site_id"].isin(ambiguous_ids)
    incomplete_codes = located.loc[located["site_id"].isna(), "municipality_code"]
    incomplete_codes = pd.concat([incomplete_codes, identified.loc[ambiguous, "municipality_code"]])

    counts = (
        identified.loc[~ambiguous].groupby("municipality_code")["site_id"].nunique()
        .reindex(pd.Index(municipality_codes, name="municipality_code")).astype("Int64")
    )
    if sites["municipality_code"].notna().all():
        counts = counts.fillna(0)
    counts.loc[counts.index.isin(incomplete_codes)] = pd.NA
    return counts.rename("health_sites").reset_index()


def main() -> None:
    sites = load_reps()
    catalogue = divipola.load_divipola()
    indicator = count_health_sites(sites, catalogue["municipality_code"])
    delay_codes = pd.read_csv(
        divipola.DELAY_FILE, usecols=["municipality_code"], dtype="string", keep_default_na=False
    )["municipality_code"].drop_duplicates()

    counts = indicator.set_index("municipality_code")["health_sites"]
    outside = sites.loc[
        sites["municipality_code"].notna() & ~sites["municipality_code"].isin(counts.index)
    ]
    print(f"REPS: {sites['site_id'].nunique()} identificadores de sede únicos")
    print(f"DIVIPOLA: {counts.gt(0).sum()}/{len(counts)} códigos con sedes, {counts.sum()} sedes")
    print(f"DIVIPOLA: {counts.eq(0).sum()} códigos con cero y {counts.isna().sum()} sin dato")
    delay_counts = counts.reindex(delay_codes)
    print(f"SIVIGILA: {delay_counts.gt(0).sum()}/{len(delay_codes)} códigos con sedes")
    print("Códigos SIVIGILA sin dato: " + (", ".join(delay_counts[delay_counts.isna()].index) or "ninguno"))
    print(f"Registros sin municipio válido: {sites['municipality_code'].isna().sum()}")
    print("Códigos REPS fuera de DIVIPOLA (sedes):")
    print(outside.groupby("municipality_code")["site_id"].nunique().to_string() if len(outside) else "ninguno")


if __name__ == "__main__":
    main()
