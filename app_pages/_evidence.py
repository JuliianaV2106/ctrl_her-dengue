"""Compact views of the versioned scientific evidence."""

import streamlit as st

from app_pages._common import get, pct
from dengue_equity import app_data, app_evidence

REPORTS = "https://github.com/JuliianaV2106/ctrl_her-dengue/blob/b226631aba3fb23006fa2b75d48abe0bca9b4cca/docs/"
METHOD_NAMES = {"historical_delay": "Demora histórica", "case_volume": "Volumen de casos"}


def scientific_read(read):
    try:
        return read()
    except (OSError, ValueError, KeyError) as error:
        st.error(f"No se pudo leer la evidencia publicada. {error}")
        st.stop()


def report_link(filename, title):
    st.markdown(f"[{title}]({REPORTS}{filename})")


def cohort_flow(delay):
    original, cohort = scientific_read(app_evidence.cohort_counts)
    published = int(delay["cases"].sum())
    cols = st.columns(3)
    for col, label, value in zip(
        cols, ["Registros originales", "Casos en la cohorte", "Casos en agregados publicados"],
        [original, cohort, published],
    ):
        col.metric(label, app_data.format_count(value))
    st.caption(
        f"Después de aplicar los criterios de calidad, {app_data.format_count(cohort)} casos integran la cohorte. "
        f"Los agregados omiten {app_data.format_count(cohort - published)} casos de grupos "
        "municipio–período con menos de 10 casos para proteger la privacidad."
    )


def severity_card():
    result = scientific_read(app_evidence.severity_result)
    if result is None:
        st.info("El informe agregado de gravedad no está disponible en esta versión.")
        return
    def ratio(value):
        return f"{value:.2f}".replace(".", ",")

    cohort = int(result["late_cases"] + result["early_cases"])
    with st.container(border=True):
        st.subheader("Consulta tardía y dengue grave")
        st.metric(
            "Razón de riesgos ajustada · 4 días",
            ratio(result["ratio"]),
            help="Razón de proporciones de dengue grave, estratificada por edad, sexo, año y departamento.",
        )
        st.caption(f"IC del 95 %: {ratio(result['ci_low'])}–{ratio(result['ci_high'])}.")
        st.write(
            f"En la cohorte completa, {app_data.format_count(result['late_cases'])} de "
            f"{app_data.format_count(cohort)} casos consultaron tarde "
            f"({pct(result['late_cases'] / cohort)}). El ajuste utilizó "
            f"{app_data.format_count(result['cases_used'])} casos."
        )
        st.caption(
            "Asociación observacional con posible confusión residual. La estimación no demuestra causalidad "
            "ni cuánto reduciría el dengue grave una intervención."
        )
        report_link("severity_delay.md", "Consultar el análisis de dengue grave")


def signed(value):
    return f"{round(value):+,}".replace(",", ".")


def priority_summary(delay, ranking, metrics):
    results = scientific_read(lambda: app_evidence.priority_comparison(delay, ranking, metrics))
    for col, (method, late, total, covered) in zip(st.columns(2), results):
        with col.container(border=True):
            st.metric(METHOD_NAMES[method], pct(late / total))
            st.caption(
                f"{app_data.format_count(late)} consultas tardías de {app_data.format_count(total)} casos "
                f"observados en 2025 · {covered} de {app_evidence.TOP_K} municipios con dato."
            )
    (_, late_hist, total_hist, _), (_, late_vol, total_vol, _) = results
    points = f"{(late_hist / total_hist - late_vol / total_vol) * 100:+.1f}".replace(".", ",")
    st.caption(
        f"Diferencia: {points} puntos porcentuales en la proporción de consulta tardía. "
        "La priorización por volumen reúne más consultas tardías en términos absolutos "
        f"({app_data.format_count(late_vol)} frente a {app_data.format_count(late_hist)})."
    )
    rate, excess = scientific_read(lambda: app_evidence.excess_late(delay, ranking, metrics))
    st.caption(
        f"Pacientes con consulta tardía por encima de lo esperado (tasa nacional de {pct(rate)}): "
        f"{signed(excess['historical_delay'])} con demora histórica frente a {signed(excess['case_volume'])} con volumen."
    )
    st.caption(
        "Comparación nacional retrospectiva del top 20 a cuatro días. Los municipios sin desenlace publicado "
        "se excluyen del denominador. Los conteos son consultas observadas."
    )


def national_priority():
    priority_summary(*(get(name)[0] for name in ("municipality_delay", "municipality_ranking", "model_metrics")))
