import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "src"))
sys.path.insert(0, str(_ROOT / "ui"))

import streamlit as st

from sim_framework.adapter.schema import ParameterSchema
from sim_framework.paths import DATA_DIR, RUNS_DIR
from sim_framework.adapters.traffic_sim_de import SCENARIOS

from _adapter_worker import AdapterWorker
import _whatif_panel as whatif_panel


SCHEMA_PATH = DATA_DIR / 'traffic_sim_de' / "schema.yaml"
# Input groups on the Live tab.
SECTIONS = {
    "Drivers and vehicles": ["IDM_v0", "IDM_T", "IDM_s0", "IDM_a", "IDM_b", "MOBIL_p", "MOBIL_bThr",
                             "MOBIL_bBiasRight_car", 'MOBIL_bBiasRight_truck'],
    "Demand and routes":["density", "qIn", "qOn", "fracOff", "mainFrac", "fracTruck"],
    "Road objects and events": ["obstacle_on", "obstacle_u_m", 'speed_limit_on', "speed_limit_u_m",
                                "speed_limit_kmh", "perturb_on", "perturb_at_s", 'perturb_u_m', "perturb_lane",
                                "perturb_factor"],
}


st.set_page_config(page_title="Traffic Simulation", layout="wide")
st.title("traffic-simulation.de: IDM / MOBIL case study")
st.caption(
    "The primary case study. All four what-if tabs (Live, Compare, 1-D "
    "sweep, 2-D heatmap) and the LLM insights come from the generic "
    "panel shared with the NetLogo and En-ROADS pages. Pick a scenario, "
    'choose how many simulated seconds to measure over (Run length), click '
    "Run, interpret the results."
)


with st.sidebar:
    st.subheader("Session")
    scenerio = st.selectbox(
        "Scenario",
        list(SCENARIOS),
        format_func=lambda s : SCENARIOS[s].description,
        index=0,
        key="ts_scenario_pick",
        disabled=st.session_state.get("ts_worker") is not None,
        help="Pick before Start. Changing scenario requires Stop + Start.",
    )
    headles =st.checkbox("Headless browser", value=True, key="ts_headless")
    cs, cstpo = st.columns(2)
    if cs.button("Start",use_container_width=True,
                 disabled=st.session_state.get("ts_worker") is not None):
        with st.spinner(f"Opening Chromium, loading {scenerio}..."):
            try:
                whatif_panel.forget_live_widgets("ts")
                st.session_state["ts_worker"] = AdapterWorker(
                    scenario=scenerio,
                    headless=headles,
                    control_mode="state",
                    adapter_kind="traffic_sim",
                )
            except Exception as e:
                st.error(f"Startup failed: {e}")
            else:
                st.rerun()  # redraw the sidebar so Start/Stop show the new state
    if cstpo.button('Stop', use_container_width=True,
                    disabled=st.session_state.get("ts_worker") is None) :
        w = st.session_state.get("ts_worker")
        if w is not None:
            try:
                w.shutdown()
            finally:
                st.session_state["ts_worker"] = None
            st.rerun()

worker: AdapterWorker | None = st.session_state.get('ts_worker')
if worker is None:
    st.info(
        "Pick a scenario in the sidebar, click **Start**. The browser "
        "opens, the simulator loads but no measurement runs until you "
        "click **Run** on the Live tab."
    )
    st.stop()

whatif_panel.render_llm_sidebar("ts")
whatif_panel.render(
    worker=worker,
    schema =ParameterSchema.from_yaml(SCHEMA_PATH).for_scenario(scenerio),
    metric_labels=worker.metric_labels,
    key_prefix = "ts",
    simulator_name=f"traffic-simulation.de ({scenerio})",
    sections=SECTIONS,
    scenario=scenerio,
)

st.divider()
st.header('Traffic-sim extras')
st.caption(
    "Features unique to traffic-simulation.de - not part of the generic "
    "what-if contract. Use these for interactive demos. They act on the "
    "running simulator outside measured runs: every Run starts with a "
    "reset, which removes them. To measure with an obstacle, a speed sign "
    'or a perturbation, use the inputs under "Road objects and events".'
)

_last = st.session_state.get("ts_last_outputs")
if(not _last):
    _last ={};
_road_len = float(_last.get("road_length_m") or 1000.)

obj_tab, veh_tab, playTab, shotTab = st.tabs(
    ["Traffic objects", "Perturb vehicle", "Playback","Screenshot"]
)

with obj_tab:
    c1, c2, c3 = st.columns([2, 2, 2])
    signU = c1.slider(
        "Position along road u (m)",
        min_value=0., max_value=_road_len, value=min(_road_len / 2, 500.0),
        step=10.0, key="ts_obj_u",
    )
    signKmh = c2.slider(
        "Speed limit (km/h)",
        min_value=20, max_value=160, value= 60, step=5, key="ts_obj_kmh",
    )
    actoins = c3.columns(2);
    if actoins[0].button("Place speed sign", use_container_width=True,
                         key="ts_place_sign"):
        try:
            r = worker.call("interact", "place_speed_limit",
                            u=float(signU), limit_kmh=float(signKmh))
            st.success(f"Placed speed sign: {r}")
        except Exception as e:
            st.error(str(e))
    if actoins[1].button("Place obstacle",use_container_width = True,
                         key="ts_place_obstacle"):
        try:
            r=worker.call("interact", "place_obstacle",u=float(signU))
            st.success('Placed obstacle: {}'.format(r))
        except Exception as e:
            st.error(str(e))
    c4, c5 = st.columns(2)
    if c4.button("Clear all objects", use_container_width=True,
                 key="ts_clear_objects"):
        try:
            r = worker.call("interact", "clear_traffic_objects")
            st.success(f"Cleared: {r}")
        except Exception as e:
            st.error(str(e))
    if c5.button('List objects', use_container_width=True,
                 key="ts_list_objects"):
        try:
            r = worker.call("interact", "list_traffic_objects")
            st.json(r)
        except Exception as e:
            st.error(str(e))

with veh_tab:
    c1, c2, c3 = st.columns([2, 1, 1])
    veh_u=c1.slider(
        "Position u (m)",
        min_value=0.0, max_value =_road_len,
        value=min(_road_len / 2, 400.),
        step=10., key="ts_veh_u",
    )
    veh_lane = c2.number_input(
        "Lane (0 = left-most, -1 = any)", min_value=-1, max_value=5,
        value=0, step=1, key= "ts_veh_lane",
    )
    vehSf = c3.slider(
        "Speed factor", 0., 1.0, 0.5, 0.05,
        key="ts_veh_sf", help="New speed = current x this. 0.5 halves it.",
    )
    if st.button("Perturb nearest vehicle",
                 key="ts_perturb_btn", type="primary"):
        try:
            r = worker.call("interact","perturb_vehicle",
                            u=float(veh_u), lane=int(veh_lane),
                            speed_factor=float(vehSf))
            if r.get("ok"):
                st.success(
                    f"Slowed vehicle id={r['vehicle_id']} "
                    f"lane={r['lane']} u={r['u']:.1f}m "
                    f"{r['prev_speed_mps']:.1f} -> {r['new_speed_mps']:.1f} m/s"
                )
            else:
                st.warning(f"No vehicle slowed: {r}")
        except Exception as e:
            st.error(str(e))

# --- Playback ---
with playTab:
    try:
        pb = worker.call("interact", "get_playback_state")
    except Exception:
        pb = {}
    c1, c2, c3 = st.columns(3)
    c1.metric("Playing", "yes" if pb.get("playing") else "no")
    c2.metric("Sim time (s)",
              f"{pb.get('sim_time_s', 0):.1f}"
              if isinstance(pb.get("sim_time_s"), (int, float)) else "-")
    c3.metric("Timewarp", f"{pb.get('timewarp', 1):.1f}x"
              if isinstance(pb.get('timewarp'), (int, float)) else "-")
    b1, b2, b3 = st.columns(3)
    if b1.button("Play", use_container_width=True, key="ts_play_btn"):
        try:
            worker.call("interact", "play"); st.toast("Playing.")
        except Exception as e:st.error(str(e))
    if b2.button("Pause", use_container_width=True, key="ts_pause_btn"):
        try:
            worker.call("interact", "pause"); st.toast("Paused.")
        except Exception as e: st.error(str(e))
    if b3.button("Soft restart", use_container_width=True,
                 key="ts_restart_btn"):
        try:
            worker.call("interact", "soft_restart"); st.toast("Restarted.")
        except Exception as e: st.error(str(e))
    tw = st.slider('Timewarp (sim-sec per real-sec)',
                   min_value=0.1, max_value=20.0,
                   value=float(pb.get("timewarp") or 1.0),
                   step = 0.1, key="ts_tw_slider")
    if st.button("Apply timewarp", key="ts_tw_apply"):
        try:
            worker.call("interact", "set_timewarp", value=float(tw))
            st.toast("Timewarp = {}".format(tw))
        except Exception as e:
            st.error(str(e))

# --- Screenshot ---
with shotTab:
    st.caption(
        "Capture the current canvas (shows active vehicles, placed "
        "objects, perturbations). Useful before/after a what-if."
    )
    shotPath = str(
        RUNS_DIR / "traffic_sim"
        / f"ts_{scenerio}_canvas.png"
    )
    if (st.button("Capture canvas", key="ts_shot_btn", type="primary")):
        try:
            r= worker.call("interact", "screenshot", path=shotPath)
            if r.get("ok"):
                st.success(f"Saved: {r['path']}")
                st.image(r['path'])
            else:
                st.error(f"Failed: {r}");
        except Exception as e:
            st.error(str(e))
