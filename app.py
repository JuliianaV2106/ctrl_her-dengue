"""DengueEquity: Streamlit entry point. Run with: streamlit run app.py"""

import streamlit as st

st.set_page_config(page_title="DengueEquity", layout="wide")

with st.sidebar:
    st.header("Filtros")
    st.radio(
        "Umbral de consulta tardía", [3, 4, 5], index=1, key="threshold_days",
        format_func=lambda days: f"{days} días o más",
        help="Días entre el inicio de síntomas y la consulta médica.",
    )
    st.slider(
        "Mínimo de casos por municipio", 10, 200, 50, key="min_cases",
        help="Los grupos de menos de 10 casos nunca se muestran.",
    )

pages = [
    st.Page("app_pages/inicio.py", title="Inicio", default=True),
    st.Page("app_pages/mapa.py", title="Mapa"),
    st.Page("app_pages/ranking.py", title="Ranking"),
    st.Page("app_pages/perfil.py", title="Perfil municipal"),
    st.Page("app_pages/estrategias.py", title="Estrategias"),
    st.Page("app_pages/metodo.py", title="Método y límites"),
]
st.navigation(pages).run()
