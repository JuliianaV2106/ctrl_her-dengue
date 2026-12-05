# Social determinants and territorial context

DengueEquity uses territorial context to investigate why timely consultation
may be harder in some places. The Social Determinants of Health framework
connects economic resources and living conditions with the ability to obtain
care. It also considers how health systems are organized and experienced.
ECV describes household financial constraints, perceived poverty, health
insurance, perceived service quality and care-seeking. REPS describes registered
health infrastructure. DIVIPOLA provides the shared geographic reference.
These indicators support hypotheses about territorial barriers and associations
with consultation delay. [WHO framework](https://www.who.int/health-topics/social-determinants-of-health) ·
[Systematic review of dengue care-seeking](https://doi.org/10.1111/tmi.13695)

## Official sources

### DIVIPOLA — DANE

The municipal-code catalogue has a reference date of **December 30, 2024**.
The portal records the data update on January 24, 2025 and the metadata
update on September 24, 2026. Source checked on December 4, 2026.
[Official catalogue](https://www.datos.gov.co/d/gdxc-w37w) ·
[CSV API](https://www.datos.gov.co/resource/gdxc-w37w.csv)

The pipeline reads `cod_mpio`, `nom_mpio`, `dpto`, `latitud` and `longitud`.
It trims whitespace, preserves the five-character code, converts decimal
commas in coordinates and validates names, unique codes and coordinate ranges.
The catalogue includes 1,103 entries classified as municipalities, 18
non-municipalized areas and one island. Published coordinates are reference
points for mapping. The tabular source does not describe how each point
was selected.

### REPS — Ministry of Health and Social Protection

The reference extract has a **March 12, 2026** snapshot date. The portal records the
data update on April 17, 2026 and the metadata update on May 18, 2026.
Source checked on December 4, 2026.
[Official registry](https://www.datos.gov.co/d/c36g-9fc2) ·
[CSV API](https://www.datos.gov.co/resource/c36g-9fc2.csv)

The downloader requests only `codigohabilitacionsede`, `municipiosede` and
`fecha_corte_reps`. It checks the downloaded pages against the current API
row count and requires a single valid cutoff. A complete, valid extract
with a different cutoff or a different row count from the reference
extract (76,821 rows) generates a warning and remains usable. Incomplete
downloads or invalid data are rejected before caching. Each run reports
the cutoff and input row count before deduplication. New downloads are
cached as `data/raw/reps_c36g-9fc2.csv`. The previous dated cache is still
recognized for reproducibility when the new cache is absent. To download the
current extract again, move both cache files out of `data/raw/` and rerun the
pipeline.

The pipeline counts each distinct site registration ID
once at its reported site location, using `municipiosede` for the join.
Identifiers are treated as text, including three with a letter or an internal
space. The extract contains four provider classes, including independent
professionals and special patient transport, although the catalogue
description mentions IPS.

A zero indicates a DIVIPOLA entity with no registered sites in the extract
when all rows have a valid location code. A missing count indicates a
missing or conflicting site ID in that entity, or an entity without matched
sites when there are unlocated records. In the latter case, positive counts
describe observed, assignable sites. Registered site counts alone cannot
establish travel time, operating hours, capacity, actual use or dengue care
availability. REPS is for the territorial profile only, including any
refresh of the reference snapshot.

### National Quality of Life Survey (ECV) 2022 — DANE

DANE published the results on **April 20, 2023**. ANDA dates the dwelling
and health files to May 23, 2023 and the household living conditions file to
July 4, 2023. The current catalogue entry was updated in May 2024. The 2022
edition provides a common pre-2024 reference for the `2024H2` and `2025`
prediction targets. The ECV 2023 edition was released in 2024.
[Official release](https://www.dane.gov.co/index.php/estadisticas-por-tema/salud/calidad-de-vida-ecv/encuesta-nacional-de-calidad-de-vida-ecv-2022) ·
[ANDA download index](https://microdatos.dane.gov.co/index.php/catalog/793/get-microdata) ·
[ECV 2023 catalogue](https://microdatos.dane.gov.co/index.php/catalog/827/data-dictionary)

The pipeline reads the CSV member of each official chapter ZIP. The health
CSV uses Deflate64, which requires `inflate64` in this project.
[Dwelling data](https://microdatos.dane.gov.co/index.php/catalog/793/download/22591) ·
[Health data](https://microdatos.dane.gov.co/index.php/catalog/793/download/22596) ·
[Household living conditions data](https://microdatos.dane.gov.co/index.php/catalog/793/download/22714)

Dwelling records supply `P1_DEPARTAMENTO`, joined to the household and
person records through `DIRECTORIO`. The living conditions chapter contributes
one record per household and the health chapter one per person. Each record
uses the finite, positive survey expansion factor provided as `FEX_C`. For each department
and question, the estimate divides the sum of `FEX_C` for valid responses
meeting the numerator condition by the sum of `FEX_C` for all valid responses
in the eligible universe. A zero denominator yields a missing estimate.
The diagnostic reports eligible and valid sample counts, excluded responses,
and weighted numerators and denominators.

| Output indicator | Numerator | Eligible universe and valid responses |
|---|---|---|
| `dept_income_insufficient` | `P9090=1`, income falls short of minimum expenses | Households with `P9090` in 1–3 |
| `dept_perceived_poverty` | `P5230=1`, the respondent considers themselves poor | Households with responses 1 or 2 from the household head or their partner |
| `dept_uninsured` | `P6090=2`, no health insurance affiliation | People who answered yes or no to `P6090` |
| `dept_poor_insurance_service` | `P6181=3` or `4`, poor or very poor service from the insurance entity | Affiliated people (`P6090=1`) with `P6181` in 1–4 |
| `dept_no_formal_care` | `P8563` in 3–8, the main response was outside the insurance entity or a private health professional | People with a health problem in the past 30 days that did not involve hospitalization (`P5665=1`) and `P8563` in 1–8 |

Unknown responses are excluded. The sample includes 87,878 dwellings, 88,328
households and 251,925 people across 32 departments and Bogotá D.C. The
pipeline excluded 1,073 unknown insurance responses and 4,962 invalid or
unknown service ratings among affiliated people. Each output indicator has a
positive denominator in all 33 domains. National weighted perceived poverty
was 50.6%, consistent with DANE's bulletin. DANE disaggregates San Andrés
only for the urban seat. The pipeline calculates point estimates and does
not estimate standard errors for the complex survey design.
[Health dictionary](https://microdatos.dane.gov.co/index.php/catalog/793/data-dictionary/F23?file_name=Salud) ·
[Living conditions dictionary](https://microdatos.dane.gov.co/index.php/catalog/793/data-dictionary/F39?file_name=Condiciones+de+vida+del+hogar+y+tenencia+de+bienes) ·
[Technical bulletin](https://www.dane.gov.co/files/investigaciones/condiciones_vida/calidad_vida/2022/Boletin_Tecnico_ECV_2022.pdf)

The care-seeking indicator has 24–501 valid responses per department and is
exploratory. The review also considered `P6153` for lack of money, distance or
travel difficulty (codes 4, 3 and 12). It applies to respondents whose main
action was outside formal care. With 1–164 valid responses per department
and 11 domains below 30, it appears only in the diagnostic. Appointment
and emergency waiting times begin at appointment request and arrival,
respectively. The psychosocial review considered distrust of doctors
(`P6153=7`), selected by 28 respondents in that restricted universe, and
excluded it as a standalone indicator. The output contains no measure of
trust in dengue care or perceived dengue severity.

## Integration and coverage

DIVIPOLA defines one row per municipal-level entity. REPS counts join one
to one by `municipality_code`. The ECV estimates join many to one by
the official two-digit department code, the prefix of the DIVIPOLA code.
A left join from the catalogue retains every entity and writes missing values
as empty CSV cells. The SIVIGILA compatibility check verifies a many-to-one
join and compares the original rows, including periods and case values.

The output has **1,122 rows and 11 columns**, with no duplicate codes or
missing cells in the validated snapshot. It covers all **771 SIVIGILA codes**
and preserves **1,926 rows** (656 for `2024H1`, 643 for `2024H2` and 627
for `2025`). REPS contributes 76,816 of 76,821 unique sites. The other five
are registered under `27086` (Belén de Bajirá), absent from this DIVIPOLA
catalogue, and remain unassigned.

## CSV data contract

| Column | Meaning | Type | Geographic scale | Permitted use |
|---|---|---|---|---|
| `municipality_code` | Official DIVIPOLA entity code | Five-character digit string | Municipal-level entity | Join key |
| `municipality` | Official entity name | String | Municipal-level entity | Profile label and filtering |
| `department` | Official department name | String | Department | Profile label and filtering |
| `latitude` | Published reference point latitude | Decimal degrees | Municipal-level entity | Profile mapping |
| `longitude` | Published reference point longitude | Decimal degrees | Municipal-level entity | Profile mapping |
| `health_sites` | Unique registered REPS site count | Nullable integer | Municipal-level entity | Territorial profile only |
| `dept_income_insufficient` | Households reporting insufficient income for minimum expenses | Proportion, 0–1 | Department | Profile and candidate ML feature |
| `dept_perceived_poverty` | Households whose respondent reports perceived poverty | Proportion, 0–1 | Department | Profile and candidate ML feature |
| `dept_uninsured` | People reporting no health insurance affiliation | Proportion, 0–1 | Department | Profile and candidate ML feature |
| `dept_poor_insurance_service` | Affiliated people rating their insurance entity's service poor or very poor | Proportion, 0–1 | Department | Profile and candidate ML feature |
| `dept_no_formal_care` | People whose main response to a recent non-hospitalized health problem was outside formal care | Proportion, 0–1 | Department | Profile and exploratory ML candidate |

Only the five ECV columns are candidate predictors from this dataset,
subject to temporal validation. `health_sites` is excluded from historical
training and evaluation. Codes, labels and coordinates support joins and
display. Each ECV estimate describes its department, even when repeated
across multiple rows. It cannot establish a municipality's or patient's
circumstances, dengue-specific behavior or the cause of a delay.

## Reproduce and test

Use Python 3.13 and install `requirements.txt` as shown in the
[README](../README.md#reproducir-los-datos). With that environment active,
run from the repository root:

```sh
python -m dengue_equity.municipality_context
python -m pytest
```

The command uses the existing `data/processed/municipality_delay.csv` for
compatibility validation. It downloads official inputs on first use and
caches them under `data/raw/`, which Git ignores. Subsequent runs reuse the
cache. The source portals can update their downloads. Repeated builds from
the same source files produce the same output. Preserve the municipality code
and nullable site count when reading the CSV in pandas with
`dtype={"municipality_code": "string", "health_sites": "Int64"}`.
