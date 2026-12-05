import altair as alt
import pandas as pd
import streamlit as st

from app_pages._common import filters, get, pct, pct_or_missing, sample_notice
from dengue_equity import app_data

METHODS = {
    "case_volume": "Número de casos", "historical_delay": "Demora histórica",
    "logistic_regression": "Regresión logística", "random_forest": "Random Forest",
}
SOCIAL = {True: "Con determinantes sociales", False: "Sin determinantes sociales"}

days, min_cases = filters()
ranking, _ = get("municipality_ranking")
context, _ = get("municipality_context")
metrics, _ = get("model_metrics")
sample_notice("municipality_ranking", "municipality_context", "model_metrics")

st.title("Ranking municipal")
st.caption(
    "Municipios ordenados por la consulta tardía esperada. El ranking usa el umbral de cuatro días "
    "y los casos de 2024. El filtro de mínimo de casos de la barra lateral también aplica aquí."
)
department = st.selectbox("Departamento", ["Todos los departamentos", *sorted(context["department"].dropna().unique())])
top_n = st.number_input("Número de municipios", 5, 100, 20, step=5)

table = ranking[ranking["cases_2024"] >= min_cases].merge(context, on="municipality_code", how="left")
if department != "Todos los departamentos":
    table = table[table["department"] == department]
table = table.sort_values("rank").head(top_n)
if table.empty:
    st.info("Ningún municipio de este departamento cumple el mínimo de casos.")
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
        "rank": "Puesto", "municipality": "Municipio", "department": "Departamento",
        "cases_2024": "Casos 2024",
        "late_rate_2024": st.column_config.TextColumn("Tardía 2024"),
        "predicted_late_rate": st.column_config.TextColumn("Tardía esperada"),
        "observed_late_rate_2025": st.column_config.TextColumn("Tardía observada 2025"),
    },
)
st.download_button(
    "Descargar CSV", table.to_csv(index=False).encode("utf-8"), "ranking_municipal.csv", "text/csv"
)

st.subheader("Comparación de métodos")
st.caption(
    f"Porcentaje de consulta tardía ({days} días o más) en 2025 entre los 20 municipios que cada método "
    "prioriza. Esta comparación es nacional: no cambia con el filtro de departamento."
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
            scale=alt.Scale(domain=[SOCIAL[True], SOCIAL[False]], range=["#B3261E", "#9AA0A6"]),
            legend=alt.Legend(orient="bottom", labelLimit=0),
        ),
        tooltip=["Método", "Variables", alt.Tooltip("Etiqueta:N", title="Consulta tardía")],
    )
    st.altair_chart(
        bars.mark_bar() + bars.mark_text(dy=-6).encode(text="Etiqueta:N"),
        width="stretch",
    )
