"""Load the DANE DIVIPOLA catalogue and check SIVIGILA coverage.

Run with: python -m dengue_equity.divipola
"""

from io import BytesIO
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
SOURCE_URL = "https://www.datos.gov.co/resource/gdxc-w37w.csv"
SOURCE_LIMIT = 5000
RAW_FILE = ROOT / "data" / "raw" / "divipola_gdxc-w37w.csv"
DELAY_FILE = ROOT / "data" / "processed" / "municipality_delay.csv"
SOURCE_COLUMNS = {
    "cod_mpio": "municipality_code",
    "nom_mpio": "municipality",
    "dpto": "department",
    "latitud": "latitude",
    "longitud": "longitude",
}


def normalize_divipola(source: pd.DataFrame) -> pd.DataFrame:
    """Return one validated row per official municipal-level code."""
    missing = SOURCE_COLUMNS.keys() - set(source.columns)
    if missing:
        raise ValueError(f"Missing DIVIPOLA columns: {', '.join(sorted(missing))}")
    if source.empty:
        raise ValueError("The DIVIPOLA catalogue is empty")

    catalogue = source[list(SOURCE_COLUMNS)].rename(columns=SOURCE_COLUMNS)
    for column in catalogue:
        catalogue[column] = catalogue[column].astype("string").str.strip()

    codes = catalogue["municipality_code"]
    if not codes.str.fullmatch(r"[0-9]{5}", na=False).all():
        raise ValueError("DIVIPOLA municipality codes must contain exactly five digits")
    duplicates = codes[codes.duplicated()].unique()
    if len(duplicates):
        raise ValueError(f"Duplicate DIVIPOLA codes: {', '.join(sorted(duplicates))}")

    for column in ("municipality", "department"):
        if catalogue[column].fillna("").eq("").any():
            raise ValueError(f"Missing DIVIPOLA names in {column}")

    for column, maximum in (("latitude", 90), ("longitude", 180)):
        values = pd.to_numeric(catalogue[column].str.replace(",", ".", regex=False), errors="coerce")
        invalid = ~values.between(-maximum, maximum).fillna(False)
        if invalid.any():
            raise ValueError(f"Invalid {column} for DIVIPOLA codes: {', '.join(codes[invalid])}")
        catalogue[column] = values

    return catalogue.sort_values("municipality_code").reset_index(drop=True)


def load_divipola(path: Path = RAW_FILE) -> pd.DataFrame:
    """Download and cache the source CSV on first use, then validate each read."""
    if path.exists():
        return normalize_divipola(pd.read_csv(path, dtype="string", keep_default_na=False))

    response = requests.get(
        SOURCE_URL, params={"$limit": SOURCE_LIMIT, "$order": "cod_mpio"}, timeout=60
    )
    response.raise_for_status()
    source = pd.read_csv(BytesIO(response.content), dtype="string", keep_default_na=False)
    if len(source) >= SOURCE_LIMIT:
        raise ValueError("DIVIPOLA reached the download limit and may be incomplete")
    catalogue = normalize_divipola(source)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_bytes(response.content)
    partial.replace(path)
    return catalogue


def unmatched_codes(catalogue: pd.DataFrame, delay_codes: pd.Series) -> list[str]:
    """Return sorted SIVIGILA codes absent from the catalogue."""
    return sorted(set(delay_codes) - set(catalogue["municipality_code"]))


def main() -> None:
    catalogue = load_divipola()
    delay_codes = pd.read_csv(
        DELAY_FILE, usecols=["municipality_code"], dtype="string", keep_default_na=False
    )["municipality_code"]
    missing = unmatched_codes(catalogue, delay_codes)
    total = delay_codes.nunique()
    print(f"DIVIPOLA: {len(catalogue)} entidades territoriales de nivel municipal")
    print(f"SIVIGILA: {total - len(missing)} de {total} códigos con correspondencia")
    print("Códigos sin correspondencia: " + (", ".join(missing) or "ninguno"))


if __name__ == "__main__":
    main()
