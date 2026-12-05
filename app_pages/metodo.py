import pandas as pd
import streamlit as st

from app_pages._common import get, pct
from app_pages._evidence import cohort_flow, national_priority, report_link, scientific_read, severity_card
from dengue_equity import app_evidence

st.title("Método y límites")
st.caption("Alcance epidemiológico, evaluación territorial y evidencia complementaria.")

st.header("Cohorte y publicación")
delay, _ = get("municipality_delay")
cohort_flow(delay)
st.write(
    "Se analizan casos notificados de dengue y dengue grave de SIVIGILA, 2024–2025. "
    "El indicador principal mide la proporción que consultó cuatro días o más después del inicio de síntomas. "
    "Los umbrales de tres y cinco días evalúan la sensibilidad."
)
report_link("data_quality.md", "Consultar calidad de datos, exclusiones y sensibilidad")

st.header("Selección del método")
national_priority()
st.write(
    "Se conserva la demora histórica de 2024 como referencia para priorizar proporciones altas en 2025. "
    "Es transparente y usa información disponible antes del período evaluado. El volumen complementa la decisión "
    "cuando importa el número de pacientes. El desenlace publicado limita la cobertura del contraste."
)
st.subheader("Comparación de métodos y dónde falla cada uno")
st.caption(
    "Regla fijada antes de evaluar: un modelo reemplaza la referencia solo si reduce el MAE "
    "y aumenta el Spearman con el umbral de 4 días."
)
comparison = scientific_read(lambda: app_evidence.method_comparison(get("model_metrics")[0]))
FAILURES = {
    "historical_delay": (
        "Sobrestima a los extremos: el top 20 bajó de {top_2024} a {top_2025} (regresión a la media). "
        "Conserva el mejor orden."
    ),
    "logistic_regression": "Baja el error acercando las tasas al promedio, pero no mejora el orden de los municipios.",
    "random_forest": "Sobreajuste: menor error en entrenamiento que en prueba; no mejora el orden.",
    "case_volume": "Encuentra más pacientes, pero su tasa es casi la nacional: prioriza ciudades grandes, no demoras.",
}


def cell(value, digits=3, percent=False):
    if pd.isna(value):
        return "—"
    return pct(value) if percent else f"{value:.{digits}f}".replace(".", ",")


st.dataframe(
    pd.DataFrame(
        {
            "Método": row.label,
            "MAE prueba": cell(row.mae),
            "MAE entrenamiento": cell(row.train_mae),
            "Spearman": cell(row.spearman),
            "Consulta tardía top 20 (2025)": cell(row.top_late_rate_2025, percent=True),
            "Dónde falla": FAILURES[row.method].format(
                top_2024=cell(row.top_late_rate_2024, percent=True).replace("%", " %"),
                top_2025=cell(row.top_late_rate_2025, percent=True).replace("%", " %"),
            ),
        }
        for row in comparison.itertuples()
    ),
    hide_index=True,
    width="stretch",
)
report_link("model_evaluation.md", "Consultar evaluación de modelos y errores")

st.header("Prueba complementaria con ECV 2022")
controls = scientific_read(app_evidence.ecv_controls)
labels = {
    "sivigila": "SIVIGILA",
    "real_ecv": "ECV real",
    "shuffled_ecv": "ECV permutada",
    "department": "Control departamental",
}
rows = []
for variant, label in labels.items():
    row = controls.loc[variant]
    rows.append(
        {
            "Variante": label,
            "MAE": f"{row['mae']:.4f}".replace(".", ","),
            "Spearman": f"{row['spearman']:.3f}".replace(".", ","),
        }
    )
st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
st.caption(
    "Random Forest · 4 días · medias sobre 30 semillas. La cobertura y los intervalos se detallan en el informe. "
    "El MAE se promedia desde valores por semilla redondeados a 4 decimales; por eso la ECV permutada puede verse como 0,0777 aquí y 0,0778 en el informe."
)
st.write(
    "La ECV real y la permutada muestran un desempeño parecido. El resultado no permite atribuir la mejora al "
    "contenido social de los indicadores. En producción, los cinco indicadores ECV describen el contexto departamental."
)
report_link("ecv_experiment.md", "Consultar experimento ECV y controles departamentales")
report_link("social_determinants.md", "Consultar fuentes y metodología de los determinantes sociales")

st.header("Gravedad e interpretación")
severity_card()
st.info(
    "Los indicadores y las señales orientan preguntas para las secretarías. Los datos observacionales no "
    "identifican las causas de la demora ni prueban que una recomendación reduzca complicaciones."
)
