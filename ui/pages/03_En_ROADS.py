import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "src"));
sys.path.insert(0,str(_ROOT / "ui"))

import streamlit as st

from sim_framework.adapter.schema import ParameterSchema
from sim_framework.paths import DATA_DIR

from _adapter_worker import AdapterWorker
import _whatif_panel as whatif_panel


SCHEMA_PATH = DATA_DIR / "enroads" / "schema.yaml"

ENROADS_SECTIONS = {
    "Energy Supply": [
        "coal", "renewables", "oil", "nuclear", "natural-gas",
        "new-zero-carbon", "bioenergy",
    ],
    "Pricing": ["carbon-price"],
    "Buildings & Industry": [
        'energy-efficiency-buildings', "electrification-buildings",
    ],
    "Transport": [
        "energy-efficiency-transport", "electrification-transport",
    ],
    "Growth": ['population', "economic-growth"],
    "Carbon Removal": ["nature-based", "technological"],
    "Non-CO2 / Land Use": [
        "agricultural-emissions","waste-and-leakage", "deforestation",
    ],
}



st.set_page_config(page_title="En-ROADS", layout='wide')
st.title("En-ROADS: climate policy explorer");
st.caption(
    "Climate policy nudges that recompute the 2000-2100 projection in real "
    "time. Live run, scenario comparison, 1-D sweep, 2-D heatmap - all "
    "powered by the same generic what-if panel the NetLogo page uses."
)


with st.sidebar:
    st.subheader("Session")
    headles = st.checkbox("Headless browser",value=True, key="er_headless")
    cs, csotp = st.columns(2)
    if cs.button("Start", use_container_width=True,
                 disabled=st.session_state.get("er_worker") is not None):
        with st.spinner("Opening En-ROADS..."):
            try:
                whatif_panel.forget_live_widgets("er")
                st.session_state["er_worker"] = AdapterWorker(
                    scenario="default",
                    headless = headles,
                    control_mode="gui",
                    adapter_kind="enroads",
                )
            except Exception as e:
                st.error('Startup failed: {}'.format(e))
            else:
                st.rerun()  # redraw the sidebar so Start/Stop show the new state
    if csotp.button("Stop", use_container_width=True,
                    disabled = st.session_state.get("er_worker") is None):
        w = st.session_state.get("er_worker")
        if (w is not None):
            try:
                w.shutdown()
            finally:
                st.session_state["er_worker"] = None
            st.rerun()

worker: AdapterWorker | None =st.session_state.get("er_worker")
if(worker is None):
    st.info("Click **Start** in the sidebar to open En-ROADS.")
    st.stop();

whatif_panel.render_llm_sidebar("er")
whatif_panel.render(
    worker=worker,
    schema=ParameterSchema.from_yaml(SCHEMA_PATH),
    metric_labels=worker.metric_labels,
    key_prefix="er",
    simulator_name = "En-ROADS (climateinteractive.org)",
    sections=ENROADS_SECTIONS,
)
