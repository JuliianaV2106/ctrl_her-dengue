import streamlit as st

from app_pages._common import get, pct, threshold
from app_pages._evidence import cohort_flow, national_priority, severity_card
from dengue_equity import app_data

delay, _ = get("municipality_delay")

st.title("DengueEquity")
st.subheader("Consulta oportuna por dengue en Colombia")
st.write("Identifique territorios prioritarios, comprenda sus condiciones y oriente acciones con el equipo local.")

for col, page, label in zip(
    st.columns(3),
    ("mapa", "ranking", "estrategias"),
    ("Explorar el mapa", "Ver prioridades", "Consultar estrategias"),
):
    col.page_link(f"app_pages/{page}.py", label=label, width="stretch")

st.header("De los registros a los datos publicados")
cohort_flow(delay)
days = threshold("overview", "Umbral de consulta tardía en los agregados publicados")
cols = st.columns(3)
late, total = int(delay[f"late_{days}"].sum()), int(delay["cases"].sum())
cols[0].metric(f"Consulta tardía · {days} días o más", pct(late / total))
cols[1].metric("Consultas tardías publicadas", app_data.format_count(late))
cols[2].metric("Municipios con datos publicados", app_data.format_count(delay["municipality_code"].nunique()))
st.caption(f"Denominador: {app_data.format_count(total)} casos en los agregados publicados de 2024–2025.")

st.header("Evidencia para decidir")
national_priority()
severity_card()
