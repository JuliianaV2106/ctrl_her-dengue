import streamlit as st

from app_pages._common import get, sample_notice
from dengue_equity import app_data

strategies, _ = get("strategies")
sample_notice("strategies")

st.title("Estrategias")
st.caption(
    "Las barreras son hipótesis que cada secretaría debe verificar en su territorio. "
    "No son diagnósticos ni demuestran la causa de la demora."
)
for barrier, group in strategies.groupby("barrier", sort=False):
    with st.container(border=True):
        st.subheader(barrier)
        for row in group.itertuples():
            st.write(f"**Cuándo aplica:** {app_data.signal_label(row.profile_signal)}")
            st.write(f"**Intervención:** {row.intervention}")
            st.write(f"**Mensaje comunitario:** \"{row.message}\"")
            st.caption(f"Fuente: {row.source}")
