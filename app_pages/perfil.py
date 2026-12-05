import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

from app_pages._common import PERIOD_LABELS, chosen_profile, get, minimum, pct, pct_or_missing, threshold
from app_pages._strategies import municipality_table, recommendations
from dengue_equity import app_data

SHARE_LABELS = {
    "share_low_strata": "Estratos 1 y 2", "share_subsidized": "Régimen subsidiado",
    "share_rural": "Zona rural", "share_ethnic": "Pertenencia étnica",
}

delay, _ = get("municipality_delay")
context, _ = get("municipality_context")
strategies, _ = get("strategies")

st.title("Perfil municipal")
context = context.assign(department_code=app_data.department_code(context["municipality_code"]))
analysed = context[context["municipality_code"].isin(delay["municipality_code"])]
with st.expander("Territorio y alcance", expanded=True):
    dept_code, options, code = chosen_profile(analysed)
    days = threshold("municipal")
    min_cases = minimum("strategies", "Mínimo de casos acumulados para las señales SIVIGILA")
if code is None:
    st.info("Seleccione un municipio para consultar su perfil. También puede abrirlo desde Mapa o Ranking.")
    st.stop()
chosen = options.set_index("municipality_code").loc[code]
name, department = chosen["municipality"], chosen["department"]
st.header(f"{name} · {department}")
st.caption(f"DIVIPOLA {code} · consulta tardía desde {days} días")
table = municipality_table(delay, days)
eligible = app_data.filter_min_cases(table, min_cases)
all_rows = delay[delay["municipality_code"] == code]
case_total = int(all_rows["cases"].sum()) if not all_rows.empty else None
pooled = table[table["municipality_code"] == code]
pooled_rate = pooled["late_rate"].iloc[0] if not pooled.empty else pd.NA
active_signals = sum(
    item.status == "active"
    for item in app_data.signal_evidence(code, table, context, eligible, case_total)
)
summary = st.columns(4)
summary[0].metric("Consulta tardía 2024–2025", pct_or_missing(pooled_rate))
summary[1].metric("Casos notificados 2024–2025", app_data.format_count(case_total))
summary[2].metric("Sedes REPS", app_data.format_count(chosen["health_sites"]))
summary[3].metric("Estrategias con señal activa", str(active_signals))
if st.button("Ver estrategias del municipio", type="primary"):
    st.session_state["filter_strategy_mode"] = "Por municipio"
    st.switch_page("app_pages/estrategias.py")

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
            "Territorio:N", scale=alt.Scale(domain=domain, range=["#0F5E78", "#9AA0A6", "#3C4043"]),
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
    selected = neighbours[neighbours["selected"]]
    layers = [
        pdk.Layer("ScatterplotLayer", data, get_position=["longitude", "latitude"], get_radius=radius,
                  get_fill_color=color, radius_min_pixels=pixels, pickable=True)
        for data, radius, color, pixels in ((grey, 4000, [154, 160, 166, 180], 4), (selected, 9000, [15, 94, 120, 230], 8))
    ]
    st.pydeck_chart(
        pdk.Deck(
            layers=layers, map_provider="carto", map_style="light", tooltip={"text": "{municipality}"},
            initial_view_state=pdk.ViewState(latitude=chosen["latitude"], longitude=chosen["longitude"], zoom=7),
        ),
        height=300,
    )

st.subheader("Condiciones de los casos notificados")
profile = pd.DataFrame({
    "Municipio": app_data.weighted_shares(delay[delay["municipality_code"] == code]),
    "Promedio nacional": app_data.weighted_shares(delay),
})
profile.index = profile.index.map(SHARE_LABELS)
st.dataframe(profile.map(pct_or_missing), width="stretch")
st.metric("Sedes de salud inscritas en REPS", app_data.format_count(chosen["health_sites"]))
st.caption(
    "Las sedes incluyen hospitales, consultorios de profesionales independientes y transporte especial "
    "de pacientes. "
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
recommendations(code, delay, context, strategies, days, min_cases)
