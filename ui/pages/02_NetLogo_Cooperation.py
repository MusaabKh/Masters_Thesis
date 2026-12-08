import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "src"))
sys.path.insert(0,str(_ROOT / "ui"))

import streamlit as st;

from sim_framework.adapter.schema import ParameterSchema
from sim_framework.paths import DATA_DIR

from _adapter_worker import AdapterWorker;
import _whatif_panel as whatif_panel


SCHEMA_PATH = DATA_DIR / "netlogo_web" / "schema.yaml"



st.set_page_config(page_title="NetLogo - Cooperation", layout="wide")
st.title("NetLogo Web - Cooperation (BEAGLE / EACH)")
st.caption(
    "Agent-based cooperation vs greed, driven through the generic adapter "
    "contract. The simulator opens idle: pick parameters, choose a run "
    "length in ticks, click **Run** to run that scenario for exactly that "
    "many ticks and capture the outputs. Each scenario stores its run length "
    "so the Compare tab can flag scenarios measured on different clocks."
)


with st.sidebar:
    st.subheader("Session")
    headless = st.checkbox("Headless browser", value=True, key = "nl_headless")
    cs, csotp = st.columns(2)
    if cs.button("Start", use_container_width=True,
                 disabled=st.session_state.get("nl_worker") is not None):
        with st.spinner("Opening Chromium, loading NetLogo..."):
            try:
                whatif_panel.forget_live_widgets("nl")
                st.session_state["nl_worker"] = AdapterWorker(
                    scenario="cooperation",
                    headless=headless,
                    control_mode="state",
                    adapter_kind="netlogo",
                )
            except Exception as e:
                st.error("Startup failed: {}".format(e))
            else :
                st.rerun()
    if csotp.button("Stop", use_container_width=True,
                    disabled=st.session_state.get("nl_worker") is None):
        w = st.session_state.get("nl_worker")
        if w is not None:
            try:
                w.shutdown()
            finally:
                st.session_state["nl_worker"] = None
            st.rerun()

    # Ad-hoc controls that bypass the what-if loop entirely.
    worker: AdapterWorker | None = st.session_state.get("nl_worker")
    if worker is not None:
        st.divider()
        st.subheader("Simulator controls")
        c1, c2, c3 = st.columns(3)
        if c1.button("Setup", use_container_width=True,
                     help="Re-initialise the NetLogo world (apply current "
                          "sliders at setup time). Doesn't run."):
            try :
                worker.call("interact", "setup")
                st.toast("Setup ran.")
            except Exception as e:
                st.error(str(e))
        if c2.button("Go", use_container_width=True,
                     help="Start the forever-go button (runs continuously "
                          "until Stop)."):
            try:
                sttae = worker.call("interact", "get_playback_state") or dict()
                if not sttae.get('go_running'):
                    worker.call("interact", "go_toggle")
                st.toast("Go running.")
            except Exception as e:
                st.error(str(e));
        if c3.button("Stop", use_container_width=True,
                     help="Pause the forever-go button."):
            try:
                sttae = worker.call("interact", "get_playback_state") or dict()
                if sttae.get("go_running"):
                    worker.call("interact", 'go_toggle')
                st.toast("Stopped.")
            except Exception as e:
                st.error(str(e))

worker: AdapterWorker | None = st.session_state.get("nl_worker")
if worker is None:
    st.info(
        "Click **Start** in the sidebar to open the NetLogo model. "
        "It will load, run **setup** once, and then wait - no running "
        "until you click Run."
    )
    st.stop()

whatif_panel.render_llm_sidebar("nl")
whatif_panel.render(
    worker=worker,
    schema=ParameterSchema.from_yaml(SCHEMA_PATH),
    metric_labels=worker.metric_labels,
    key_prefix = "nl",
    simulator_name="NetLogo Web - Cooperation (BEAGLE/EACH)",
)
