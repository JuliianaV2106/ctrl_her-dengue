"""Shared recommendation cards for the municipal profile and strategies pages."""

import pandas as pd
import streamlit as st

from app_pages._common import pct_or_missing
from dengue_equity import app_data

ECV_BY_SIGNAL = {
    "share_low_strata_high": ("dept_income_insufficient", "dept_perceived_poverty"),
    "share_subsidized_high": ("dept_uninsured", "dept_poor_insurance_service"),
    "few_health_sites": ("dept_poor_insurance_service",),
    "late_rate_high": ("dept_no_formal_care",),
}
LIMITATIONS = {
    "late_rate_high": "La demora observada no mide el reconocimiento de signos ni la automedicación.",
    "share_rural_high": "La residencia en zona rural no mide la distancia, el transporte ni el tiempo de viaje.",
    "share_subsidized_high": "Pertenecer al régimen subsidiado no demuestra dificultades con trámites de EPS.",
    "share_low_strata_high": "El estrato no mide el ingreso laboral ni la pérdida de un día de trabajo.",
    "share_ethnic_high": "La proporción corresponde a los casos notificados y no mide barreras culturales.",
    "few_health_sites": "El conteo no mide accesibilidad, capacidad instalada, horarios ni tiempos de viaje.",
}
STATUS = {
    "active": "Activada",
    "inactive": "No activada",
    "missing": "Sin dato suficiente para evaluar",
    "below_minimum": "Fuera del mínimo de casos elegido",
}


def _content(row):
    st.markdown(f"**Acción posible.** {row.intervention}")
    st.markdown(f"**Mensaje comunitario.** {row.message}")
    st.caption(f"Referencia: {row.source}")


def catalog(strategies):
    st.caption("Ideas para contrastar con el equipo local. Cada ficha describe la señal que orienta su uso.")
    for row in strategies.itertuples():
        with st.expander(row.barrier):
            st.markdown(f"**Señal.** {app_data.signal_label(row.profile_signal)}")
            _content(row)
            st.caption(LIMITATIONS.get(row.profile_signal, ""))


@st.cache_data
def municipality_table(delay, days):
    return app_data.municipality_table(delay, days)


def recommendations(code, delay, context, strategies, days, min_cases):
    chosen = context.set_index("municipality_code").loc[code]
    with st.spinner("Calculando las señales territoriales…"):
        table = municipality_table(delay, days)
    eligible = app_data.filter_min_cases(table, min_cases)
    mine = delay[delay["municipality_code"] == code]
    cases = int(mine["cases"].sum()) if not mine.empty else None
    assessed = app_data.signal_evidence(code, table, context, eligible, cases)
    active = {item.code for item in assessed if item.status == "active"}
    st.caption(
        "Las señales sugieren posibles barreras que la secretaría debe verificar localmente. "
        "La evidencia describe el territorio y no demuestra causas de la demora ni eficacia de las acciones."
    )
    if not active:
        st.info("No hay recomendaciones activas con la información y los filtros actuales.")
    by_signal = {item.code: item for item in assessed}
    for row in strategies.itertuples():
        item = by_signal.get(row.profile_signal)
        if item is None or item.status != "active":
            continue
        is_reps = item.code == "few_health_sites"
        fmt = app_data.format_count if is_reps else pct_or_missing
        symbol = "≤" if is_reps else ">"
        with st.container(border=True):
            st.subheader(row.barrier)
            st.markdown(f"**{chosen['municipality']} · DIVIPOLA {code}**")
            st.write(app_data.signal_label(item.code))
            st.markdown(f"**Dato observado.** Valor observado: {fmt(item.value)} · corte: {symbol} {fmt(item.cutoff)}")
            if is_reps:
                st.caption(
                    f"REPS, corte del 12 de marzo de 2026 · percentil 25 de las "
                    f"{len(context):,} entidades DIVIPOLA del archivo de contexto."
                )
                st.write("Se sugiere verificar la oferta local porque el municipio está en el cuartil inferior de sedes registradas.")
            else:
                detail = f" · demora de {days} días o más" if item.code == "late_rate_high" else ""
                st.caption(
                    f"SIVIGILA, casos notificados en agregados de 2024–2025{detail} · percentil 75 nacional "
                    f"de {len(eligible):,} municipios con al menos {min_cases} casos publicados."
                )
                st.write("Se sugiere verificar esta barrera porque el indicador supera el corte entre los municipios elegibles.")
            st.markdown(f"**Qué verificar.** {LIMITATIONS[item.code]}")
            _content(row)

            ecv = ECV_BY_SIGNAL.get(item.code, ())
            if ecv:
                st.markdown(f"**Contexto departamental · {chosen['department']}**")
                for column in ecv:
                    st.write(f"{app_data.dept_label(column)}: **{pct_or_missing(chosen.get(column, pd.NA))}**")
                st.caption(
                    "Fuente: DANE, ECV 2022. Estimaciones del departamento. "
                    "No activan esta recomendación ni demuestran la causa de la demora municipal."
                )

    with st.expander("Estado de las seis señales"):
        case_text = app_data.format_count(cases)
        st.caption(
            f"{case_text} casos municipales publicados en 2024–2025. "
            f"Mínimo para señales SIVIGILA: {min_cases}. REPS se evalúa por separado."
        )
        for item in assessed:
            is_reps = item.code == "few_health_sites"
            fmt = app_data.format_count if is_reps else pct_or_missing
            symbol = "≤" if is_reps else ">"
            st.write(f"**{app_data.signal_label(item.code)}.** {STATUS[item.status]} · "
                     f"valor {fmt(item.value)} · corte {symbol} {fmt(item.cutoff)}.")
