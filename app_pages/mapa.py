import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

from dengue_equity import app_data
from app_pages._common import PERIOD_LABELS, control, get, minimum, pct, show_profile_action, territory_filter, threshold

LIGHT, DARK = np.array([255, 255, 178]), np.array([128, 0, 38])

delay, _ = get("municipality_delay")
context, _ = get("municipality_context")

st.title("Mapa de consulta tardía")
with st.expander("Filtros del mapa", expanded=True):
    department = territory_filter(context)
    period = control("selectbox", "Período epidemiológico", "map_period", "2025", options=list(PERIOD_LABELS), format_func=PERIOD_LABELS.get)
    days = threshold("map")
    min_cases = minimum("map", "Mínimo de casos por municipio en el período")
st.caption(f"{PERIOD_LABELS[period]} · {days} días o más · mínimo {min_cases} casos por municipio")

view = app_data.filter_min_cases(delay[delay["period"] == period], min_cases)
view = app_data.add_late_rate(view, days).merge(context, on="municipality_code").dropna(subset=["latitude", "longitude"])
if department is not None:
    view = view[app_data.department_code(view["municipality_code"]) == department]
if view.empty:
    st.info("No hay municipios con ese mínimo de casos en el periodo y departamento elegidos.")
    st.stop()

position = view["late_rate"].clip(0, 1).to_numpy()[:, None]
view["color"] = list((LIGHT + position * (DARK - LIGHT)).round().astype(int).tolist())
view["radius"] = np.sqrt(view["cases"]) * 700
view["rate_text"] = view["late_rate"].map(pct)

if department is None:
    center = pdk.ViewState(latitude=4.5, longitude=-74, zoom=4.5)
else:
    center = pdk.ViewState(latitude=view["latitude"].mean(), longitude=view["longitude"].mean(), zoom=6.5)

show_profile_action(view)

layer = pdk.Layer(
    "ScatterplotLayer", view, get_position=["longitude", "latitude"], get_radius="radius",
    get_fill_color="color", get_line_color=[90, 90, 90], line_width_min_pixels=0.5, stroked=True,
    opacity=0.8, pickable=True, radius_min_pixels=3, radius_max_pixels=45,
)
tooltip = {"text": "{municipality}\n{department}\nCasos: {cases}\nConsulta tardía: {rate_text}"}
st.pydeck_chart(
    pdk.Deck(
        layers=[layer], initial_view_state=center,
        map_provider="carto", map_style="light", tooltip=tooltip,
    ),
    height=460,
)
st.markdown(
    f"**Consulta tardía ({days} días o más):** 0 % "
    "<span style='display:inline-block;width:160px;height:12px;vertical-align:middle;"
    "background:linear-gradient(to right,#FFFFB2,#800026)'></span> "
    f"100 %  \nEscala fija para todos los territorios. El tamaño del círculo indica el número de casos.",
    unsafe_allow_html=True,
)

st.subheader("Diez municipios con mayor proporción de consulta tardía")
top = view.nlargest(10, "late_rate")
st.dataframe(
    top.assign(late_rate=top["late_rate"].map(pct))[["municipality", "department", "cases", "late_rate"]],
    hide_index=True, width="stretch",
    column_config={
        "municipality": "Municipio", "department": "Departamento", "cases": "Casos",
        "late_rate": "Consulta tardía",
    },
)
