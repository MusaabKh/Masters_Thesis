"""Streamlit page used by offline_panel_runner_tabs.py: the dummy simulator rendered the way ui/Madaster.py
renders Madaster (cache_live, a fixed scenario), with the worker's runs folder in a temp dir."""

import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(os.path.dirname(HERE), "ui"), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

from pathlib import Path

import streamlit as st

import _adapter_worker
from _adapter_worker import AdapterWorker, register_adapter
import _whatif_panel as whatif_panel
from dummy_sim import DummySim, NoisyDummySim

_adapter_worker.RUNS_ROOT = Path(os.environ["DUMMY_RUNS_ROOT"])   # keep test studies out of runs/
# DUMMY_NOISY=1: a simulator that is not deterministic (the Repeats and seed controls show)
register_adapter("dummy", lambda **kw: NoisyDummySim() if os.environ.get("DUMMY_NOISY") else DummySim())
if "dr_worker" not in st.session_state:
    st.session_state["dr_worker"] = AdapterWorker(scenario="s1", headless=True, control_mode="state",
                                                  adapter_kind="dummy")
worker = st.session_state["dr_worker"]

whatif_panel.render(
    worker=worker,
    schema=DummySim().parameter_schema,
    metric_labels={"y": "Output y", "z": "Output z"},
    key_prefix="dr",
    simulator_name="dummy",
    cache_live=True,
    scenario="s1",
)
