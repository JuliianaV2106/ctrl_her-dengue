import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

from app_pages._common import PERIOD_LABELS, filters, get, pct, sample_notice
from dengue_equity import app_data

LIGHT, DARK = np.array([255, 255, 178]), np.array([128, 0, 38])

days, min_cases = filters()
delay, _ = get("municipality_delay")
context, _ = get("municipality_context")
sample_notice("municipality_delay", "municipality_context")

st.title("Mapa de consulta tardía")
period = st.selectbox("Periodo", list(PERIOD_LABELS), index=2, format_func=PERIOD_LABELS.get)
department = st.selectbox("Departamento", ["Todos los departamentos", *sorted(context["department"].dropna().unique())])

view = app_data.filter_min_cases(delay[delay["period"] == period], min_cases)
view = app_data.add_late_rate(view, days).merge(context, on="municipality_code").dropna(subset=["latitude", "longitude"])
if department != "Todos los departamentos":
    view = view[view["department"] == department]
if view.empty:
    st.info("No hay municipios con ese mínimo de casos en el periodo y departamento elegidos.")
    st.stop()

low, high = view["late_rate"].quantile([0.05, 0.95])
position = ((view["late_rate"] - low) / max(high - low, 1e-9)).clip(0, 1).to_numpy()[:, None]
view["color"] = list((LIGHT + position * (DARK - LIGHT)).round().astype(int).tolist())
view["radius"] = np.sqrt(view["cases"]) * 700
view["rate_text"] = view["late_rate"].map(pct)

if department == "Todos los departamentos":
    center = pdk.ViewState(latitude=4.5, longitude=-74, zoom=4.5)
else:
    center = pdk.ViewState(latitude=view["latitude"].mean(), longitude=view["longitude"].mean(), zoom=6.5)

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
    height=560,
)
st.markdown(
    f"**Consulta tardía ({days} días o más):** {pct(low)} "
    "<span style='display:inline-block;width:160px;height:12px;vertical-align:middle;"
    "background:linear-gradient(to right,#FFFFB2,#800026)'></span> "
    f"{pct(high)}  \nEl tamaño del círculo indica el número de casos.",
    unsafe_allow_html=True,
)

st.subheader("Diez municipios con mayor proporción de consulta tardía")
top = view.nlargest(10, "late_rate")
st.dataframe(
    top.assign(late_rate=top["late_rate"] * 100)[["municipality", "department", "cases", "late_rate"]],
    hide_index=True, width="stretch",
    column_config={
        "municipality": "Municipio", "department": "Departamento", "cases": "Casos",
        "late_rate": st.column_config.NumberColumn("Consulta tardía", format="%.1f%%"),
    },
)
