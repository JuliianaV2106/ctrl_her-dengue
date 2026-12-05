import streamlit as st

from app_pages._common import chosen_profile, control, get, minimum, threshold
from app_pages._strategies import catalog, recommendations

strategies, _ = get("strategies")

st.title("Estrategias")
st.caption("Oriente acciones con evidencia territorial y valide las posibles barreras con el equipo local.")
mode = control("radio", "Vista", "strategy_mode", "Por municipio", options=["Por municipio", "Catálogo general"], horizontal=True)
if mode == "Catálogo general":
    catalog(strategies)
    st.stop()

delay, _ = get("municipality_delay")
context, _ = get("municipality_context")
analysed = context[context["municipality_code"].isin(delay["municipality_code"])]
with st.expander("Territorio y alcance de las señales", expanded=True):
    _, _, code = chosen_profile(analysed)
    days = threshold("municipal", "Umbral de consulta tardía para la señal de demora")
    min_cases = minimum("strategies", "Mínimo de casos acumulados para las señales SIVIGILA")
if code is None:
    st.info("Seleccione un municipio o consulte el catálogo general.")
    st.stop()
chosen = analysed.set_index("municipality_code").loc[code]
st.header(f"{chosen['municipality']} · {chosen['department']}")
if st.button("Volver al perfil municipal"):
    st.switch_page("app_pages/perfil.py")
recommendations(code, delay, context, strategies, days, min_cases)
