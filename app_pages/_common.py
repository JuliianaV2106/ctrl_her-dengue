"""Shared production loading, filter state and navigation helpers."""

import pandas as pd
import streamlit as st

from dengue_equity import app_data

PERIOD_LABELS = {"2024H1": "2024, primer semestre", "2024H2": "2024, segundo semestre", "2025": "2025"}


@st.cache_data
def get(name: str) -> tuple[pd.DataFrame, bool]:
    try:
        return app_data.load(name)
    except (OSError, ValueError) as error:
        st.error(f"No se pudo cargar data/processed/{name}.csv. {error}")
        st.stop()


def reset_filters():
    for key in list(st.session_state):
        if key.startswith(("filter_", "_filter_")):
            del st.session_state[key]


def _store(key, widget_key):
    st.session_state[key] = st.session_state[widget_key]


def control(kind, label, key, default, **kwargs):
    """Preserve the filter independently of Streamlit's page-specific widget keys."""
    key = "filter_" + key
    widget_key = "_" + key
    st.session_state[widget_key] = st.session_state.get(key, default)
    return getattr(st, kind)(
        label, key=widget_key, on_change=_store, args=(key, widget_key), **kwargs
    )


def threshold(scope, label="Umbral de consulta tardía"):
    return control(
        "radio", label, f"{scope}_days", 4, options=[3, 4, 5],
        format_func=lambda days: f"{days} días o más", horizontal=True,
    )


def minimum(scope, label):
    return control("slider", label, f"{scope}_min", 50, min_value=10, max_value=200)


def _department_changed(widget_key):
    selected = st.session_state[widget_key]
    st.session_state["filter_department"] = selected
    code = st.session_state.get("filter_municipality")
    if code and selected and not code.startswith(selected):
        st.session_state.pop("filter_municipality", None)


def territory_filter(context, *, include_all=True):
    dept_codes = app_data.department_code(context["municipality_code"])
    names = dict(zip(dept_codes, context["department"]))
    options = sorted(names, key=names.get)
    selected = st.session_state.get("filter_department")
    municipality = st.session_state.get("filter_municipality")
    if not include_all and selected is None and municipality:
        selected = municipality[:2]
    if include_all:
        options.insert(0, None)
    if selected not in options:
        selected = options[0]
    key = "_filter_department_widget"
    st.session_state[key] = selected
    return st.selectbox(
        "Departamento", options, key=key, placeholder="Todos los departamentos",
        format_func=lambda code: names.get(code, "Todos los departamentos"),
        on_change=_department_changed, args=(key,),
    )


def selected_municipality(options, label="Municipio"):
    names = options.set_index("municipality_code")["municipality"].to_dict()
    codes = sorted(names, key=names.get)
    current = st.session_state.get("filter_municipality")
    key = "_filter_municipality_widget"
    st.session_state[key] = current if current in names else None
    return st.selectbox(
        label, codes, key=key, format_func=names.get, placeholder="Seleccione un municipio",
        on_change=_store, args=("filter_municipality", key), disabled=not codes,
    )


def show_profile_action(view):
    selected = selected_municipality(view, "Municipio de los resultados")
    if st.button("Ver perfil municipal", disabled=selected is None):
        st.switch_page("app_pages/perfil.py")


def chosen_profile(context):
    department = territory_filter(context, include_all=False)
    options = context[app_data.department_code(context["municipality_code"]) == department]
    code = selected_municipality(options)
    return department, options, code


def pct(value: float) -> str:
    return f"{value:.1%}".replace(".", ",")


def pct_or_missing(value: float) -> str:
    return app_data.MISSING if pd.isna(value) else pct(value)
