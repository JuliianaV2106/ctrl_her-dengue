"""Build weighted departmental indicators from the DANE ECV 2022.

Run with: python -m dengue_equity.ecv
"""

from io import BytesIO
from pathlib import Path
from struct import unpack_from
from zipfile import BadZipFile, ZipFile
from zlib import crc32

import pandas as pd
import requests
from inflate64 import Inflater

from dengue_equity import divipola

SOURCE_URL = "https://microdatos.dane.gov.co/index.php/catalog/793/download"
RAW_DIR = divipola.ROOT / "data" / "raw"
HOUSEHOLD_KEY = ["DIRECTORIO", "SECUENCIA_ENCUESTA"]
PERSON_KEY = [*HOUSEHOLD_KEY, "SECUENCIA_P", "ORDEN"]
SOURCES = {
    "dwellings": (22591, ["DIRECTORIO", "P1_DEPARTAMENTO"]),
    "health": (22596, [*PERSON_KEY, "FEX_C", "P6090", "P6181", "P5665", "P8563", "P6153"]),
    "households": (22714, [*HOUSEHOLD_KEY, "FEX_C", "P9090", "P5230"]),
}
DEPARTMENT = "department_code"
WEIGHT = "FEX_C"


def read_chapter(path: Path, columns: list[str]) -> pd.DataFrame:
    with ZipFile(path) as archive:
        members = [member for member in archive.infolist() if member.filename.lower().endswith(".csv")]
        if len(members) != 1:
            raise BadZipFile(f"Expected one CSV in {path.name}")
        member = members[0]
        if member.compress_type == 9:  # Deflate64 is unsupported by Python's zipfile.
            with path.open("rb") as file:
                file.seek(member.header_offset)
                header = file.read(30)
                if len(header) != 30 or header[:4] != b"PK\x03\x04":
                    raise BadZipFile(f"Invalid ZIP member header in {path.name}")
                name_size, extra_size = unpack_from("<HH", header, 26)
                file.seek(name_size + extra_size, 1)
                content = Inflater().inflate(file.read(member.compress_size))
            if len(content) != member.file_size or crc32(content) != member.CRC:
                raise BadZipFile(f"Invalid CSV checksum in {path.name}")
        else:
            content = archive.read(member)
    frame = pd.read_csv(
        BytesIO(content), sep=";", encoding="latin-1", usecols=columns,
        dtype="string", keep_default_na=False,
    )
    if frame.empty:
        raise ValueError(f"Empty ECV chapter: {path.name}")
    return frame.apply(lambda column: column.str.strip())


def load_chapter(chapter: str, raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    resource, columns = SOURCES[chapter]
    path = raw_dir / f"ecv_2022_{chapter}.zip"
    if path.exists():
        return read_chapter(path, columns)

    raw_dir.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    with requests.get(f"{SOURCE_URL}/{resource}", stream=True, timeout=120) as response:
        response.raise_for_status()
        with partial.open("wb") as file:
            for chunk in response.iter_content(chunk_size=1 << 20):
                file.write(chunk)
    frame = read_chapter(partial, columns)
    partial.replace(path)
    return frame


def attach_department(frame: pd.DataFrame, geography: pd.DataFrame, key: list[str]) -> pd.DataFrame:
    if frame[key].fillna("").eq("").any().any() or frame.duplicated(key).any():
        raise ValueError("ECV observations must have complete, unique identifiers")
    result = frame.merge(geography, on="DIRECTORIO", how="left", validate="many_to_one")
    if result[DEPARTMENT].isna().any():
        raise ValueError("Some ECV observations have no department")
    weights = pd.to_numeric(result[WEIGHT], errors="coerce")
    if not (weights.gt(0) & weights.lt(float("inf"))).fillna(False).all():
        raise ValueError("ECV expansion factors must be finite and positive")
    return result.assign(FEX_C=weights)


def weighted_share(
    universe: pd.DataFrame, name: str, question: str, valid: tuple[str, ...], event: tuple[str, ...]
) -> pd.DataFrame:
    """Compute a weighted share and expose respondent counts and denominators."""
    eligible = universe.groupby(DEPARTMENT).size().rename("n_eligible")
    answered = universe.loc[universe[question].isin(valid), [DEPARTMENT, WEIGHT]].copy()
    answered["event_weight"] = answered[WEIGHT].where(universe[question].isin(event), 0)
    stats = answered.groupby(DEPARTMENT).agg(
        n_valid=(WEIGHT, "size"),
        weighted_denominator=(WEIGHT, "sum"),
        weighted_numerator=("event_weight", "sum"),
    )
    result = eligible.to_frame().join(stats).fillna(0)
    result["n_valid"] = result["n_valid"].astype(int)
    result["n_missing"] = result["n_eligible"] - result["n_valid"]
    result["estimate"] = result["weighted_numerator"] / result["weighted_denominator"].where(
        result["weighted_denominator"].gt(0)
    )
    return result.assign(indicator=name)


def build_indicators(
    dwellings: pd.DataFrame, health: pd.DataFrame, households: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return departmental estimates and a long-format denominator audit."""
    codes = dwellings["P1_DEPARTAMENTO"]
    if not codes.str.fullmatch(r"[0-9]{1,2}", na=False).all():
        raise ValueError("Invalid ECV department codes")
    if dwellings["DIRECTORIO"].fillna("").eq("").any():
        raise ValueError("ECV dwellings must have complete identifiers")
    geography = dwellings[["DIRECTORIO"]].assign(department_code=codes.str.zfill(2))
    departments = pd.Index(geography[DEPARTMENT].unique(), name=DEPARTMENT).sort_values()
    people = attach_department(health, geography, PERSON_KEY)
    homes = attach_department(households, geography, HOUSEHOLD_KEY)
    insured = people.loc[people["P6090"].eq("1")]
    ill = people.loc[people["P5665"].eq("1")]
    alternatives = ill.loc[ill["P8563"].isin(tuple("345678"))]
    estimates = [
        weighted_share(homes, "dept_income_insufficient", "P9090", tuple("123"), ("1",)),
        weighted_share(homes, "dept_perceived_poverty", "P5230", tuple("12"), ("1",)),
        weighted_share(people, "dept_uninsured", "P6090", tuple("12"), ("2",)),
        weighted_share(insured, "dept_poor_insurance_service", "P6181", tuple("1234"), tuple("34")),
        weighted_share(ill, "dept_no_formal_care", "P8563", tuple("12345678"), tuple("345678")),
    ]
    barriers = weighted_share(
        alternatives, "cost_or_travel_barrier", "P6153", tuple(map(str, range(1, 14))), ("3", "4", "12")
    )
    indicators = pd.concat([item.set_index("indicator", append=True) for item in estimates])
    wide = indicators["estimate"].unstack().reindex(departments)
    audit = pd.concat([*estimates, barriers]).reset_index()
    return wide.reset_index().rename_axis(columns=None), audit


def main() -> None:
    indicators, audit = build_indicators(
        load_chapter("dwellings"), load_chapter("health"), load_chapter("households")
    )
    catalogue = divipola.load_divipola()
    expected = set(catalogue["municipality_code"].str[:2])
    observed = set(indicators[DEPARTMENT])
    print(f"ECV 2022: {len(observed & expected)}/{len(expected)} departamentos de DIVIPOLA")
    print("Departamentos sin correspondencia:", sorted(expected ^ observed))
    print(indicators.head().to_string(index=False))
    print("Valores faltantes por indicador:")
    print(indicators.drop(columns=DEPARTMENT).isna().sum().to_string())
    print("Diagnóstico de respuestas válidas y faltantes dentro del universo:")
    print(audit.groupby("indicator").agg(
        min_valid=("n_valid", "min"), max_valid=("n_valid", "max"),
        missing=("n_missing", "sum"), min_weighted_denominator=("weighted_denominator", "min"),
    ).to_string())


if __name__ == "__main__":
    main()
