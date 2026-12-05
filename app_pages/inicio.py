import streamlit as st

from app_pages._common import get, pct, threshold
from app_pages._evidence import cohort_flow, national_priority, scientific_read, signed, severity_card
from dengue_equity import app_data, app_evidence

delay, _ = get("municipality_delay")

st.title("DengueEquity")
st.subheader("No buscamos solo dónde hay más dengue, sino dónde la atención oportuna llega tarde.")
st.write(
    "Para secretarías municipales y departamentales de salud: identificar territorios, comprender su contexto "
    "y orientar estrategias."
)

for index, (col, page, label) in enumerate(zip(
    st.columns(3),
    ("mapa", "ranking", "estrategias"),
    ("Explorar el mapa", "Ver prioridades", "Consultar estrategias"),
)):
    if col.button(label, width="stretch", type="primary" if index == 0 else "secondary", key=f"nav_{page}"):
        st.switch_page(f"app_pages/{page}.py")

st.header("Evidencia principal")
ranking, _ = get("municipality_ranking")
metrics, _ = get("model_metrics")
late4, total4 = int(delay["late_4"].sum()), int(delay["cases"].sum())
severity = scientific_read(app_evidence.severity_result)
(_, late_hist, total_hist, _), (_, late_vol, total_vol, _) = scientific_read(
    lambda: app_evidence.priority_comparison(delay, ranking, metrics)
)
card_late, card_severe, card_priority = st.columns(3)
with card_late.container(border=True):
    st.markdown("**Consulta tardía**")
    st.metric("Consulta a 4 días o más", pct(late4 / total4))
    st.caption(f"de {app_data.format_count(total4)} casos en agregados publicados 2024–2025.")
    st.caption("Umbral operativo, no clasificación clínica.")
with card_severe.container(border=True):
    st.markdown("**Dengue grave**")
    if severity is None:
        st.info("El informe agregado de gravedad no está disponible en esta versión.")
    else:
        def ratio(value):
            return f"{value:.2f}".replace(".", ",")

        st.metric("Razón ajustada", ratio(severity["ratio"]))
        st.caption(
            f"Dengue grave con consulta a ≥4 días frente a <4 días. "
            f"IC del 95 %: {ratio(severity['ci_low'])}–{ratio(severity['ci_high'])}. "
            f"Ajuste con {app_data.format_count(severity['cases_used'])} casos."
        )
        st.caption("Asociación observacional; no demuestra causalidad.")
with card_priority.container(border=True):
    st.markdown("**Priorización top 20 (2025)**")
    st.metric("Demora histórica vs volumen", f"{pct(late_hist / total_hist)} vs {pct(late_vol / total_vol)}")
    points = f"{(late_hist / total_hist - late_vol / total_vol) * 100:+.1f}".replace(".", ",")
    st.caption(
        f"{points} puntos porcentuales en consulta tardía a 4 días, sobre {app_data.format_count(total_hist)} "
        f"y {app_data.format_count(total_vol)} casos observados en 2025."
    )
    st.caption("El volumen reúne más pacientes tardíos en términos absolutos.")
    rate, excess = scientific_read(lambda: app_evidence.excess_late(delay, ranking, metrics))
    st.caption(
        f"Por encima de lo esperado con la tasa nacional ({pct(rate)}): "
        f"{signed(excess['historical_delay'])} con demora histórica y {signed(excess['case_volume'])} con volumen."
    )

with st.expander("Datos del pipeline y sensibilidad del umbral"):
    cohort_flow(delay)
    days = threshold("overview", "Umbral de consulta tardía en los agregados publicados")
    cols = st.columns(3)
    late, total = int(delay[f"late_{days}"].sum()), int(delay["cases"].sum())
    cols[0].metric(f"Consulta tardía · {days} días o más", pct(late / total))
    cols[1].metric("Consultas tardías publicadas", app_data.format_count(late))
    cols[2].metric("Municipios con datos publicados", app_data.format_count(delay["municipality_code"].nunique()))
    st.caption(f"Denominador: {app_data.format_count(total)} casos en los agregados publicados de 2024–2025.")

with st.expander("Detalle de la evidencia e informes"):
    national_priority()
    severity_card()
