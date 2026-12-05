import altair as alt
import pandas as pd
import streamlit as st

from app_pages._common import control, get, minimum, pct, pct_or_missing, show_profile_action, territory_filter, threshold
from app_pages._evidence import priority_summary
from dengue_equity import app_data

METHODS = {
    "case_volume": "Número de casos", "historical_delay": "Demora histórica",
    "logistic_regression": "Regresión logística", "random_forest": "Random Forest",
}
SOCIAL = {True: "Con determinantes sociales", False: "Sin determinantes sociales"}

ranking, _ = get("municipality_ranking")
context, _ = get("municipality_context")
metrics, _ = get("model_metrics")

st.title("Ranking municipal")
st.caption(
    "Municipios ordenados por la consulta tardía esperada. El ranking usa el umbral de cuatro días "
    "y los casos de 2024. La sensibilidad se consulta por separado, en la comparación nacional."
)
with st.expander("Filtros del ranking", expanded=True):
    department = territory_filter(context)
    min_cases = minimum("ranking", "Mínimo de casos notificados en 2024")
    top_n = control("number_input", "Cantidad de municipios del ranking", "ranking_count", 20, min_value=5, max_value=100, step=5)
st.caption(f"Referencia histórica de producción · 4 días · mínimo {min_cases} casos en 2024 · hasta {top_n} municipios")

table = ranking[ranking["cases_2024"] >= min_cases].merge(context, on="municipality_code", how="left")
if department is not None:
    table = table[app_data.department_code(table["municipality_code"]) == department]
table = table.sort_values("rank").head(top_n)
if table.empty:
    st.info("Ningún municipio de este departamento cumple el mínimo de casos.")
show_profile_action(table)
shown = table[["rank", "municipality", "department", "cases_2024", "late_rate_2024",
               "predicted_late_rate", "observed_late_rate_2025"]].copy()
percent_columns = ["late_rate_2024", "predicted_late_rate", "observed_late_rate_2025"]
for column in percent_columns:
    shown[column] = shown[column].map(pct_or_missing)
text_columns = ["municipality", "department", "cases_2024"]
shown[text_columns] = shown[text_columns].astype(object).where(shown[text_columns].notna(), app_data.MISSING)
st.dataframe(
    shown, hide_index=True, width="stretch", placeholder="Sin dato",
    column_config={
        "rank": "Puesto nacional", "municipality": "Municipio", "department": "Departamento",
        "cases_2024": "Casos 2024",
        "late_rate_2024": st.column_config.TextColumn("Tardía 2024"),
        "predicted_late_rate": st.column_config.TextColumn("Tardía esperada"),
        "observed_late_rate_2025": st.column_config.TextColumn("Tardía observada 2025"),
    },
)
st.download_button(
    "Descargar CSV", table.to_csv(index=False).encode("utf-8"), "ranking_municipal.csv", "text/csv"
)

st.subheader("Comparación nacional de priorización · 4 días")
delay, _ = get("municipality_delay")
priority_summary(delay, ranking, metrics)
st.subheader("Comparación nacional de métodos")
days = threshold("comparison", "Umbral para el análisis de sensibilidad")
st.caption(
    f"Porcentaje de consulta tardía ({days} días o más) en 2025 entre los 20 municipios que cada método "
    "prioriza. Esta comparación es nacional y usa el top 20 de la evaluación publicada. Los filtros del ranking afectan solo la tabla y su descarga."
)
rates = metrics[(metrics["metric"] == "top_late_rate_2025") & (metrics["threshold_days"] == days)].copy()
if rates.empty:
    st.info("No hay métricas para el umbral elegido.")
else:
    rates["Método"] = rates["method"].map(METHODS).fillna(rates["method"])
    rates["Variables"] = app_data.has_social_determinants(rates["social_determinants"]).map(SOCIAL)
    rates["Etiqueta"] = rates["value"].map(pct)
    order = [*METHODS.values(), *sorted(set(rates["Método"]) - set(METHODS.values()))]
    bars = alt.Chart(rates).encode(
        x=alt.X("Método:N", title=None, sort=order, axis=alt.Axis(labelAngle=0)),
        xOffset="Variables:N",
        y=alt.Y("value:Q", title="Consulta tardía en 2025", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
        color=alt.Color(
            "Variables:N", title=None,
            scale=alt.Scale(domain=[SOCIAL[True], SOCIAL[False]], range=["#0F5E78", "#9AA0A6"]),
            legend=alt.Legend(orient="bottom", labelLimit=0),
        ),
        tooltip=["Método", "Variables", alt.Tooltip("Etiqueta:N", title="Consulta tardía")],
    )
    st.altair_chart(
        bars.mark_bar() + bars.mark_text(dy=-6).encode(text="Etiqueta:N"),
        width="stretch",
    )
