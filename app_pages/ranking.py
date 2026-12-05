import altair as alt
import pandas as pd
import streamlit as st

from app_pages._common import filters, get, sample_notice

METHODS = {"historical": "Demora histórica", "logistic_regression": "Regresión logística", "random_forest": "Random Forest"}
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
top_n = st.number_input("Número de municipios", 5, 100, 20, step=5)

table = ranking[ranking["cases_2024"] >= min_cases].merge(context, on="municipality_code", how="left")
table = table.sort_values("rank").head(top_n)
shown = table[["rank", "municipality", "department", "cases_2024", "late_rate_2024",
               "predicted_late_rate", "observed_late_rate_2025"]].copy()
percent_columns = ["late_rate_2024", "predicted_late_rate", "observed_late_rate_2025"]
shown[percent_columns] = shown[percent_columns] * 100
st.dataframe(
    shown, hide_index=True, width="stretch", placeholder="Sin dato",
    column_config={
        "rank": "Puesto", "municipality": "Municipio", "department": "Departamento",
        "cases_2024": "Casos 2024",
        "late_rate_2024": st.column_config.NumberColumn("Tardía 2024", format="%.1f%%"),
        "predicted_late_rate": st.column_config.NumberColumn("Tardía esperada", format="%.1f%%"),
        "observed_late_rate_2025": st.column_config.NumberColumn("Tardía observada 2025", format="%.1f%%"),
    },
)
st.download_button(
    "Descargar CSV", table.to_csv(index=False).encode("utf-8"), "ranking_municipal.csv", "text/csv"
)

st.subheader("Comparación de métodos")
st.caption(
    f"Pacientes con consulta tardía ({days} días o más) que se encuentran al priorizar 20 municipios, "
    "según el método."
)
found = metrics[(metrics["metric"] == "late_patients_found_top20") & (metrics["threshold_days"] == days)].copy()
if found.empty:
    st.info("No hay métricas para el umbral elegido.")
else:
    found["Método"] = found["method"].map(METHODS).fillna(found["method"])
    found["Variables"] = found["social_determinants"].astype(bool).map(SOCIAL)
    st.altair_chart(
        alt.Chart(found).mark_bar().encode(
            x=alt.X("Método:N", title=None, axis=alt.Axis(labelAngle=0)),
            xOffset="Variables:N",
            y=alt.Y("value:Q", title="Pacientes con consulta tardía encontrados"),
            color=alt.Color("Variables:N", scale=alt.Scale(range=["#8C8C8C", "#B3261E"]), title=None),
            tooltip=["Método", "Variables", alt.Tooltip("value:Q", title="Pacientes")],
        ),
        width="stretch",
    )
