import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import pandas as pd
import streamlit as st
from _adapter_worker import AdapterWorker
import _whatif_panel as whatif_panel
from sim_framework.adapter.schema import ParameterSchema
from sim_framework.adapters.madaster import buildings
from sim_framework.adapters.madaster.levers import choice_labels
from sim_framework.adapters.madaster.outputs import METRIC_LABELS
from sim_framework.explorer.study import baseline_mismatch

PREFIX = "md"
WORKER_KEY = PREFIX + "_worker"
st.set_page_config(page_title="Madaster what-if", page_icon="🏗️", layout="wide")

reg = buildings.registry()
names = list(reg.get("baselines", {}))
if not names:
    st.error("No building is onboarded yet (data/madaster/buildings.yaml). "
             "Run python -m sim_framework.adapters.madaster.onboard.")
    st.stop()
_running = st.session_state.get(WORKER_KEY)

defaultIdx = names.index(reg.get("default")) if reg.get("default") in names else 0
# can't switch building while a worker is up, it's bound to one sandbox
bl_nm = st.sidebar.selectbox(
    "Building (baseline)", names, index=defaultIdx,
    disabled=_running is not None, key=PREFIX + "_baseline",
    help="Onboarded buildings; each has a protected original and a sandbox design variant that runs write to.")
bpaths = buildings.paths(bl_nm)
manifest = json.loads(Path(bpaths["manifest"]).read_text(encoding="utf-8"))
schema = ParameterSchema.from_yaml(bpaths["schema"]).with_choice_labels(choice_labels(bpaths["levers"]))

def _worker():
    w = st.session_state.get(WORKER_KEY)
    if w is not None and not w.is_alive():
        st.session_state.pop(WORKER_KEY, None)
        return None
    return w

def _check_against_reference(outputs):
    ref = buildings.reference_outputs(bl_nm)
    different = baseline_mismatch(ref, outputs)
    rows = []
    for key, refval in ref.items():
        if not isinstance(outputs.get(key), (int, float)):
            continue  # non-numeric outputs, nothing to compare
        rows.append({"metric": METRIC_LABELS.get(key, key), "baseline (manifest)": refval,
                     "now": round(outputs[key], 4), "equal": key not in different})
    return rows


st.sidebar.header("Madaster")
st.sidebar.caption("Sandbox **%s** | `%s...` | baseline `%s`"
                   % (manifest['object']['name'], manifest['object']['id'][:8], manifest['name']))
worker = _worker()
c1, c2 = st.sidebar.columns(2)
startClicked = c1.button("Start", type="primary", disabled=worker is not None, use_container_width=True)
if c2.button("Stop", disabled=worker is None, use_container_width=True,
             help="Closes the browser window of this session."):
    worker.shutdown()
    st.session_state.pop(WORKER_KEY, None)
    st.rerun()

whatif_panel.render_llm_sidebar(PREFIX)
st.title("Madaster what-if analysis")
st.caption(
    "Each run changes the sandbox variant, lets Madaster recalculate and reads the results from the "
    "platform. The validated building **test** is never written to. Sweeps put the sandbox back to "
    "its baseline when they finish; after single runs on the Live tab use **Restore baseline**.")

if startClicked:
    box = st.empty()

    def _show_startup(w):
        # called every second or so while the browser opens and the user logs in
        lines = w.log_tail(8)
        waiting = False
        for line in lines:
            if "LOGIN NEEDED" in line:
                waiting = True
            elif "logged in" in line:
                waiting = False
        with box.container():
            if waiting:
                st.warning("**Log in to Madaster in the browser window that opened** (LinkedIn SSO). "
                           "The analysis continues by itself once you are logged in.")
            else:
                st.info("Starting the browser, opening Madaster and checking the sandbox...")
            if lines:
                st.code("\n".join(lines), language=None)

    try:
        # long startup timeout, the user may need a while to log in
        st.session_state[WORKER_KEY] = AdapterWorker(
            scenario=bl_nm, headless=False, control_mode="api", adapter_kind="madaster",
            call_timeout_s=900.0, startup_timeout_s=1200.0, on_wait=_show_startup)
        whatif_panel.forget_live_widgets(PREFIX)
        st.rerun()
    except Exception as e:
        box.empty()
        msg = str(e)
        if "LoginExpired" in msg:
            st.error("No Madaster login within the wait time. Press **Start** again and log in in the "
                     "browser window.")
        else:
            lines = [ln for ln in msg.strip().splitlines() if ln.strip()]
            last = lines[-1] if lines else msg
            st.error("Start failed: " + last[-600:])
        with st.expander("Details"):
            st.code(msg[-3000:], language=None)
    st.stop()

if worker is None:
    st.info("Press **Start** in the sidebar. A browser window opens with Madaster; if Madaster asks for "
            'a login, log in there (LinkedIn SSO) and the page continues by itself. The login is kept in '
            "the browser profile for the next start.")
    st.stop()
st.sidebar.subheader("Sandbox")
status_box = st.sidebar.container()

def _render_status(box):
    if worker.busy:
        box.warning("Busy: %s" % worker.busy)
        return
    try:
        info = worker.call("interact", "session_status")
        journal = worker.call("interact", "journal_status")
        touched = journal["touched_since_restore"]  # back to 0 after every restore
        if info["clean"] and touched == 0:
            box.success("State: at baseline")
        elif touched:
            box.warning("State: modified (%s element(s)/layer(s) changed since the last restore)" % touched)
        else:
            box.warning("State: not confirmed")
        caption = "Madaster: dirty=%s | processing=%s" % (info['isDirty'], info['processing'])
        if journal["open_entries"]:
            caption += " | open journal entries: %d" % len(journal['open_entries'])
        box.caption(caption)
    except Exception as e:
        box.error("Status failed: " + str(e)[-600:])

full = st.sidebar.checkbox('Restore: check all elements', value=False,
                           help="Off: restore what the journal says was touched since the last restore. "
                                "On: compare all 3,611 elements/layers with the snapshot and fix any difference.")

if st.sidebar.button("Restore baseline", use_container_width=True, disabled=bool(worker.busy)):
    try:
        res = whatif_panel.long_call(worker, "interact", "restore_baseline", full=full,
                                     status_text="Restoring the baseline...")
        # recalc first or we'd be reading the pre-restore KPIs
        whatif_panel.long_call(worker, "step", 0.0, status_text="Recalculating...")
        outs = whatif_panel.long_call(worker, "extract_outputs", status_text="Reading KPIs...")
        rows = _check_against_reference(outs)
        if res.get('ok'):
            whatif_panel.set_live(PREFIX, schema.defaults())
        else:
            whatif_panel.invalidate_live(PREFIX)
        st.session_state[PREFIX + "_restore_report"] = {"restore": res, "rows": rows}
    except Exception as e:
        st.sidebar.error("Restore failed: " + str(e)[-800:])

if st.sidebar.button("Verify baseline (full diff)", use_container_width=True, disabled=bool(worker.busy)):
    try:
        st.session_state[PREFIX + "_verify_report"] = whatif_panel.long_call(
            worker, "interact", "verify_baseline", status_text="Reading all elements...")
    except Exception as e:
        st.sidebar.error("Verify failed: " + str(e)[-800:])

rr = st.session_state.get(PREFIX + "_restore_report")
if rr:
    rows = rr["rows"]
    ok = rr["restore"].get("ok") and all(r['equal'] for r in rows)
    with st.sidebar.expander("Last restore: " + ("OK" if ok else "CHECK"), expanded=not ok):
        n_equal = sum(r['equal'] for r in rows)
        st.write("fixed %s, remaining %s | %s/%d KPIs equal the baseline"
                 % (rr['restore'].get('fixed'), rr['restore'].get('remaining'), n_equal, len(rows)))
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
vr = st.session_state.get(PREFIX + "_verify_report")
if vr:
    summary = "identical to the snapshot" if vr["ok"] else "%s difference(s)" % vr['differing']
    with st.sidebar.expander("Last verify: " + summary, expanded=not vr["ok"]):
        if vr["examples"]:
            st.json(vr["examples"])

if PREFIX + "_levers" not in st.session_state and not worker.busy:
    st.session_state[PREFIX + "_levers"] = worker.call('interact', "list_levers")["levers"]
lbls = worker.metric_labels
sections = {}
for _n, _d in st.session_state.get(PREFIX + "_levers", {}).items():
    sections.setdefault(_d.get("section") or "Levers", []).append(_n)

with st.expander("Levers (what each parameter changes in the sandbox)"):
    table_rows = []
    for lever, descr in st.session_state.get(PREFIX + "_levers", {}).items():
        r = {"parameter": lever}
        for k, v in descr.items():
            r[k] = ", ".join(v) if isinstance(v, list) else v
        table_rows.append(r)
    st.dataframe(pd.DataFrame(table_rows), hide_index=True, use_container_width=True)

whatif_panel.render(worker=worker, schema=schema, metric_labels=lbls, key_prefix=PREFIX,
                    simulator_name="Madaster (platform.madaster.com)", cache_live=True,
                    scenario=bl_nm, sections=sections)
_render_status(status_box)
