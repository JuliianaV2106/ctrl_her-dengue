import re

import streamlit as st

from dengue_equity.app_data import ROOT

README = (ROOT / "README.md").read_text(encoding="utf-8")
QUALITY = ROOT / "docs" / "data_quality.md"


def section(heading: str) -> str:
    """Body of a README section, up to the next heading of the same or higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    match = re.search(rf"^{re.escape(heading)}\n(.*?)(?=^#{{1,{level}}} |\Z)", README, re.S | re.M)
    return match.group(1).strip() if match else ""


st.title("Método y límites")
st.markdown("### Criterios\n" + section("### Criterios"))
st.markdown("### Método\n" + section("## Método"))
st.markdown("### Límites\n" + section("## Límites"))
st.divider()
if QUALITY.exists():
    st.markdown(re.sub(r"^#", "##", QUALITY.read_text(encoding="utf-8"), flags=re.M))
