import streamlit as st

from app_pages._common import filters, get, pct, sample_notice
from dengue_equity import app_data

days, min_cases = filters()
delay, _ = get("municipality_delay")
sample_notice("municipality_delay")

st.title("DengueEquity")
st.subheader("Otros predicen dónde habrá dengue. DengueEquity muestra dónde la consulta médica está llegando tarde.")
st.write(
    "Herramienta para que las secretarías municipales y departamentales de salud identifiquen "
    "desigualdades territoriales en los tiempos de consulta de pacientes con dengue y decidan "
    "dónde y cómo intervenir primero."
)

table = app_data.municipality_table(delay, days)
cols = st.columns(4)
cols[0].metric("Casos analizados", f"{int(delay['cases'].sum()):,}".replace(",", "."))
cols[1].metric(f"Consulta tardía ({days} días o más)", pct(app_data.national_rate(delay, days)))
cols[2].metric("Municipios analizados", f"{delay['municipality_code'].nunique():,}".replace(",", "."))
cols[3].metric(f"Municipios con al menos {min_cases} casos", f"{(table['cases'] >= min_cases).sum():,}".replace(",", "."))

st.markdown(
    """
    ### Cómo usar la herramienta
    1. **Filtros (barra lateral):** elija el umbral de consulta tardía y el mínimo de casos.
    2. **Mapa:** vea dónde se consulta más tarde.
    3. **Ranking:** priorice municipios cuando los recursos son limitados.
    4. **Perfil municipal:** revise las condiciones de un territorio y las estrategias sugeridas.
    """
)
st.info(
    "Los resultados muestran asociaciones, no causas. Una consulta tardía no demuestra que se haya "
    "negado la atención. Consulte la página *Método y límites*."
)
