"""Streamlit page used by offline_panel_plug_and_play.py: a minimal simulator page (register the adapter,
start a worker, render_llm_sidebar + render with the required arguments only)."""

import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(os.path.dirname(HERE), "ui"), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import streamlit as st

import _adapter_worker
from _adapter_worker import AdapterWorker, register_adapter
import _whatif_panel as whatif_panel
from dummy_sim import DummySim

_adapter_worker.RUNS_ROOT = Path(os.environ["DUMMY_RUNS_ROOT"])   # keep test output out of runs/
register_adapter("dummy", lambda **kw: DummySim())
if "dm_worker" not in st.session_state:
    st.session_state["dm_worker"] = AdapterWorker(scenario="s1", headless=True, control_mode="state",
                                                  adapter_kind="dummy")
worker = st.session_state["dm_worker"]


whatif_panel.render_llm_sidebar("dm")
whatif_panel.render(
    worker=worker,
    schema=DummySim().parameter_schema,
    metric_labels={"y": "Output y", "z": "Output z"},
    key_prefix="dm",
    simulator_name="dummy",
)
