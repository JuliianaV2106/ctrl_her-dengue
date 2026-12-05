"""Shared helpers for the app pages: cached data loading and the sample-data notice."""

import pandas as pd
import streamlit as st

from dengue_equity import app_data

PERIOD_LABELS = {"2024H1": "2024, primer semestre", "2024H2": "2024, segundo semestre", "2025": "2025"}


@st.cache_data
def get(name: str) -> tuple[pd.DataFrame, bool]:
    return app_data.load(name)


def filters() -> tuple[int, int]:
    """Threshold days and minimum cases chosen in the sidebar."""
    return st.session_state.get("threshold_days", 4), st.session_state.get("min_cases", 50)


def sample_notice(*names: str) -> None:
    """Warn that some of the given files come from sample data."""
    sample = [f"{name}.csv" for name in names if get(name)[1]]
    if sample:
        st.warning(
            f"Datos de ejemplo: {', '.join(sample)}. No hay archivo en data/processed/, "
            "así que estos valores son inventados y no describen la realidad."
        )


def pct(value: float) -> str:
    return f"{value:.1%}".replace(".", ",")


def pct_or_missing(value: float) -> str:
    return app_data.MISSING if pd.isna(value) else pct(value)
