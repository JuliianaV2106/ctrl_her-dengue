import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

from app_pages._common import PERIOD_LABELS, filters, get, pct, pct_or_missing, sample_notice
from dengue_equity import app_data

SHARE_LABELS = {
    "share_low_strata": "Estratos 1 y 2", "share_subsidized": "Régimen subsidiado",
    "share_rural": "Zona rural", "share_ethnic": "Pertenencia étnica",
}

days, min_cases = filters()
delay, _ = get("municipality_delay")
context, _ = get("municipality_context")
strategies, _ = get("strategies")
sample_notice("municipality_delay", "municipality_context", "strategies")

st.title("Perfil municipal")
context = context.assign(department_code=app_data.department_code(context["municipality_code"]))
analysed = context[context["municipality_code"].isin(delay["municipality_code"])]
# Open on the municipality with the most cases, so the first view shows a full series.
busiest = analysed.set_index("municipality_code").loc[delay.groupby("municipality_code")["cases"].sum().idxmax()]
departments = sorted(analysed["department"].dropna().unique())
department = st.selectbox("Departamento", departments, index=departments.index(busiest["department"]))
options = analysed[analysed["department"] == department].sort_values("municipality")
names = options["municipality"].tolist()
default = names.index(busiest["municipality"]) if busiest["municipality"] in names else 0
name = st.selectbox("Municipio", names, index=default)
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

department_label = f"{department} (departamento)"
domain = [name, department_label, "Colombia"]
chart = pd.concat([
    pd.DataFrame({"Periodo": mine["period"], "Territorio": name, "Consulta tardía": mine["late_rate"]}),
    pd.DataFrame({"Periodo": list(regional), "Territorio": department_label, "Consulta tardía": list(regional.values())}),
    pd.DataFrame({"Periodo": list(national), "Territorio": "Colombia", "Consulta tardía": list(national.values())}),
])
chart["Etiqueta"] = chart["Consulta tardía"].map(pct)
st.altair_chart(
    alt.Chart(chart).mark_line(point=alt.OverlayMarkDef(size=60)).encode(
        strokeWidth=alt.condition(alt.datum.Territorio == name, alt.value(4), alt.value(2)),
        x=alt.X("Periodo:N", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Consulta tardía:Q", axis=alt.Axis(format="%"), scale=alt.Scale(zero=False)),
        color=alt.Color(
            "Territorio:N", scale=alt.Scale(domain=domain, range=["#B3261E", "#9AA0A6", "#3C4043"]),
            legend=alt.Legend(orient="bottom", labelLimit=0, title=None),
        ),
        tooltip=["Periodo", "Territorio", alt.Tooltip("Etiqueta:N", title="Consulta tardía")],
    ),
    width="stretch",
)

neighbours = options.dropna(subset=["latitude", "longitude"]).assign(
    selected=lambda d: d["municipality_code"] == code)
if not neighbours.empty and pd.notna(chosen["latitude"]) and pd.notna(chosen["longitude"]):
    st.markdown(f"**{name} en {department}**")
    grey = neighbours[~neighbours["selected"]]
    red = neighbours[neighbours["selected"]]
    layers = [
        pdk.Layer("ScatterplotLayer", data, get_position=["longitude", "latitude"], get_radius=radius,
                  get_fill_color=color, radius_min_pixels=pixels, pickable=True)
        for data, radius, color, pixels in ((grey, 4000, [154, 160, 166, 180], 4), (red, 9000, [179, 38, 30, 230], 8))
    ]
    st.pydeck_chart(
        pdk.Deck(
            layers=layers, map_provider="carto", map_style="light", tooltip={"text": "{municipality}"},
            initial_view_state=pdk.ViewState(latitude=chosen["latitude"], longitude=chosen["longitude"], zoom=7),
        ),
        height=300,
    )

st.subheader("Condiciones del municipio")
profile = pd.DataFrame({
    "Municipio": app_data.weighted_shares(delay[delay["municipality_code"] == code]),
    "Promedio nacional": app_data.weighted_shares(delay),
})
profile.index = profile.index.map(SHARE_LABELS)
st.dataframe(profile.map(pct_or_missing), width="stretch")
st.metric("Sedes de salud inscritas en REPS", app_data.format_count(chosen["health_sites"]))
st.caption(
    "Las sedes incluyen hospitales, consultorios de profesionales independientes y transporte especial "
    "de pacientes, por eso las ciudades grandes tienen cifras muy altas (Medellín tiene 10.056). "
    "Úsese solo como contexto, no como medida de acceso."
)
st.caption("Los porcentajes de esta sección salen de los casos reportados en SIVIGILA.")

dept_columns = [c for c in context.columns if c.startswith("dept_")]
if dept_columns:
    st.markdown("**Contexto departamental (ECV)**")
    st.caption("Encuesta de Calidad de Vida 2022 (DANE). Describe al departamento, no al municipio.")
    labels = [app_data.dept_label(c) for c in dept_columns]
    # A static table wraps long labels instead of cutting them.
    st.table(pd.DataFrame(
        {"Valor": [pct_or_missing(chosen[c]) for c in dept_columns]}, index=pd.Index(labels, name="Indicador")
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
            st.write(f"Cuándo aplica: {app_data.signal_label(row.profile_signal)}")
            st.write(f"Intervención: {row.intervention}")
            st.write(f"Mensaje comunitario: \"{row.message}\"")
            st.caption(f"Fuente: {row.source}")
