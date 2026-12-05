import altair as alt
import pandas as pd
import streamlit as st

from app_pages._common import PERIOD_LABELS, filters, get, pct, sample_notice
from dengue_equity import app_data

SHARE_LABELS = {
    "share_low_strata": "Estratos 1 y 2", "share_subsidized": "Régimen subsidiado",
    "share_rural": "Zona rural", "share_ethnic": "Pertenencia étnica",
}
DEPARTMENT_LABELS = {
    "dept_income_insufficient": "Hogares con ingresos insuficientes para los gastos mínimos",
    "dept_perceived_poverty": "Hogares que se consideran pobres",
    "dept_uninsured": "Personas sin afiliación a salud",
    "dept_poor_insurance_service": "Afiliados que califican mal el servicio de su entidad de salud",
    "dept_no_formal_care": (
        "Personas cuya acción principal ante un problema de salud reciente sin hospitalización "
        "fue distinta de acudir a atención formal"
    ),
}

days, min_cases = filters()
delay, _ = get("municipality_delay")
context, _ = get("municipality_context")
strategies, _ = get("strategies")
sample_notice("municipality_delay", "municipality_context", "strategies")

st.title("Perfil municipal")
context = context.assign(department_code=app_data.department_code(context["municipality_code"]))
analysed = context[context["municipality_code"].isin(delay["municipality_code"])]
department = st.selectbox("Departamento", sorted(analysed["department"].dropna().unique()))
options = analysed[analysed["department"] == department].sort_values("municipality")
name = st.selectbox("Municipio", options["municipality"])
chosen = options[options["municipality"] == name].iloc[0]
code, dept_code = chosen["municipality_code"], chosen["department_code"]

mine = app_data.suppress_small(delay[delay["municipality_code"] == code])
if mine.empty:
    st.info("Este municipio no tiene suficientes casos para mostrar resultados (mínimo 10 por periodo).")
    st.stop()

# Late rate by period: municipality vs department vs country.
national = {p: app_data.national_rate(g, days) for p, g in delay.groupby("period")}
dept_delay = delay[app_data.department_code(delay["municipality_code"]) == dept_code]
regional = {p: app_data.national_rate(g, days) for p, g in dept_delay.groupby("period")}
mine = app_data.add_late_rate(mine, days)

st.subheader("Consulta tardía por periodo")
cols = st.columns(len(mine))
for col, row in zip(cols, mine.itertuples()):
    delta = row.late_rate - national[row.period]
    col.metric(
        PERIOD_LABELS.get(row.period, row.period), pct(row.late_rate),
        f"{delta * 100:+.1f} puntos frente al país".replace(".", ","), delta_color="inverse",
    )

chart = pd.concat([
    pd.DataFrame({"Periodo": mine["period"], "Territorio": name, "Consulta tardía": mine["late_rate"]}),
    pd.DataFrame({"Periodo": list(regional), "Territorio": f"{department} (departamento)", "Consulta tardía": list(regional.values())}),
    pd.DataFrame({"Periodo": list(national), "Territorio": "Colombia", "Consulta tardía": list(national.values())}),
])
st.altair_chart(
    alt.Chart(chart).mark_line(point=True).encode(
        x=alt.X("Periodo:N", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Consulta tardía:Q", axis=alt.Axis(format="%"), scale=alt.Scale(zero=False)),
        color=alt.Color("Territorio:N", scale=alt.Scale(range=["#B3261E", "#E39A94", "#6B6B6B"])),
        tooltip=["Periodo", "Territorio", alt.Tooltip("Consulta tardía:Q", format=".1%")],
    ),
    width="stretch",
)

st.subheader("Condiciones del municipio")
profile = pd.DataFrame({
    "Municipio": app_data.weighted_shares(delay[delay["municipality_code"] == code]),
    "Promedio nacional": app_data.weighted_shares(delay),
}) * 100
profile.index = profile.index.map(SHARE_LABELS)
st.dataframe(
    profile, width="stretch",
    column_config={c: st.column_config.NumberColumn(c, format="%.1f%%") for c in profile.columns},
)
st.metric("Sedes de servicios de salud (REPS)", int(chosen["health_sites"]) if pd.notna(chosen["health_sites"]) else "Sin dato")
st.caption(
    "Las sedes incluyen hospitales, consultorios de profesionales independientes y transporte especial "
    "de pacientes. Se muestran solo como contexto. Los porcentajes salen de los casos reportados en SIVIGILA."
)

dept_columns = [c for c in context.columns if c.startswith("dept_")]
if dept_columns:
    st.markdown("**Contexto departamental (ECV). No describe al municipio.**")
    values = chosen[dept_columns]
    labels = [
        DEPARTMENT_LABELS.get(c, c.removeprefix("dept_").replace("_", " ").capitalize()) for c in dept_columns
    ]
    # A static table wraps long labels instead of cutting them.
    st.table(pd.DataFrame(
        {"Valor": [pct(v) if pd.notna(v) else "Sin dato" for v in values]}, index=pd.Index(labels, name="Indicador")
    ))

st.subheader("Estrategias sugeridas")
table = app_data.municipality_table(delay, days)
table = app_data.filter_min_cases(table, min_cases)
signals = app_data.municipality_signals(code, table, context)
matches = app_data.match_strategies(strategies, signals)
if matches.empty:
    st.info("Con los filtros actuales, este municipio no coincide con ninguna estrategia.")
else:
    st.caption("Barreras probables según el perfil. Son hipótesis que la secretaría debe verificar en el territorio.")
    for row in matches.itertuples():
        with st.container(border=True):
            st.markdown(f"**{row.barrier}**")
            st.write(f"Intervención: {row.intervention}")
            st.write(f"Mensaje comunitario: \"{row.message}\"")
            st.caption(f"Fuente: {row.source}")
