"""DengueEquity: Streamlit entry point. Run with: streamlit run app.py"""

import streamlit as st

from app_pages._common import reset_filters

st.set_page_config(page_title="DengueEquity", layout="wide")
st.markdown("""
<style>
[data-testid="stMainBlockContainer"] {max-width: 76rem; padding-top: 3rem;}
[data-testid="stMetricLabel"] {white-space: normal;}
[data-testid="stMetricValue"] {font-variant-numeric: tabular-nums;}
@media (max-width: 600px) {
  [data-testid="stMainBlockContainer"] {padding: 2rem 1rem 4rem;}
  [data-testid="stHorizontalBlock"] {flex-wrap: wrap; gap: .65rem;}
  [data-testid="stColumn"] {min-width: min(100%, 10rem);}
}
</style>
""", unsafe_allow_html=True)

st.sidebar.button("Restablecer filtros", on_click=reset_filters)

pages = [
    st.Page("app_pages/inicio.py", title="Inicio", default=True),
    st.Page("app_pages/mapa.py", title="Mapa"),
    st.Page("app_pages/ranking.py", title="Ranking"),
    st.Page("app_pages/perfil.py", title="Perfil municipal"),
    st.Page("app_pages/estrategias.py", title="Estrategias"),
    st.Page("app_pages/metodo.py", title="Método y límites"),
]
st.navigation(pages).run()
