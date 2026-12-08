"""Offline test (no Madaster, no browser): the generic what-if panel and worker in ui/ work
plug-and-play for a non-Madaster simulator with a clock, on a page that passes only the required
render() arguments (no hooks: every measurement goes through the runner).

Checks: worker start-up (reset), the run-length input (adapter default, changeable), Live Run through
the runner, scenarios saved on disk with their run length, Compare with the clock-mismatch flag,
Reset, 1-D sweep (numeric and enum axis) and 2-D heatmap saved as studies, no exceptions.
"""

import math
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "ui"), HERE]
sys.stdout.reconfigure(encoding="utf-8")

from streamlit.testing.v1 import AppTest

from sim_framework.provenance.scenario_store import ScenarioStore

ok = True


def check(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"  [{'OK' if cond else 'FAIL'}] {name} {detail}")


os.environ["DUMMY_RUNS_ROOT"] = tempfile.mkdtemp()   # the worker's run stack writes here, not to runs/
at = AppTest.from_file(os.path.join(HERE, "_dummy_page.py"), default_timeout=60).run()
check("page renders without exception", not at.exception, [e.value for e in at.exception][:1])
tabs = [t.label for t in at.tabs]
check("tabs = Live, Compare, 1-D sweep, 2-D sweep, Studies", tabs == ["Live", "Compare", "1-D sweep", "2-D sweep",
                                                                     "Studies"], tabs)
check("run-length input shows the adapter default (2 sim_s)", at.number_input(key="dm_run_length").value == 2.0)
w = at.session_state["dm_worker"]
check("worker start-up ran reset (clock at 0)", w.call("extract_outputs")["monitors"]["t"] == 0.0)

# Live: x = 4, n = 3, mode fast → y = 8 + 9 + 10 = 27
at.slider(key="dm_live_x").set_value(4.0)
at.slider(key="dm_live_n").set_value(3)
at.selectbox(key="dm_live_mode").set_value("fast")
at.button(key="dm_apply").click().run()
out = at.session_state["dm_last_outputs"]
meta = at.session_state["dm_last_run_meta"]
check("Live Run through the runner (reset, then 2 sim_s)", out["y"] == 27.0 and out["monitors"]["t"] == 2.0
      and bool(meta.get("run_id")) and meta.get("run_length") == 2.0, (out, meta.get("run_length")))
at.text_input(key="dm_scen_name").input("fast43").run()
at.button(key="dm_save").click().run()
at.selectbox(key="dm_live_mode").set_value("slow")
at.number_input(key="dm_run_length").set_value(3.0)
at.button(key="dm_apply").click().run()
check("run length 3 from the input: clock at 3 after the run", at.session_state["dm_last_outputs"]["monitors"]["t"] == 3.0,
      at.session_state["dm_last_outputs"]["monitors"])
at.text_input(key="dm_scen_name").input("slow43").run()
at.button(key="dm_save").click().run()
saved = ScenarioStore(os.path.join(os.environ["DUMMY_RUNS_ROOT"], "dummy")).list_scenarios()
check("two scenarios saved on disk with their run lengths",
      [(s["name"], s["metadata"].get("run_length")) for s in saved] == [("fast43", 2.0), ("slow43", 3.0)],
      [(s["name"], s["metadata"].get("run_length")) for s in saved])
at.selectbox(key="dm_cmp_a").set_value("fast43").run()
check("Compare renders its tables and flags the different run lengths",
      not at.exception and len(at.dataframe) >= 2 and any("different run lengths" in w.value for w in at.warning),
      [w.value for w in at.warning])
at.button(key="dm_reset_sim").click().run()
check("Reset simulator: clock back at 0", w.call("extract_outputs")["monitors"]["t"] == 0.0)
at.number_input(key="dm_run_length").set_value(2.0).run()

# 1-D sweep over x (numeric): 0..10, 5 points, other parameters = baseline (x=1, n=2, slow)
at.selectbox(key="dm_1d_param").set_value("x")
at.button(key="dm_1d_run").click().run()
r1 = at.session_state["dm_1d_results"]
ys = [row["y"] for row in r1["rows"] if row["label"] != "base"]
check("1-D numeric sweep: y = 2x + 6 at n=2, slow", ys == [6.0, 11.0, 16.0, 21.0, 26.0], ys)

# 1-D sweep over the enum
at.selectbox(key="dm_1d_param").set_value("mode")
at.button(key="dm_1d_run").click().run()
r1e = [row for row in at.session_state["dm_1d_results"]["rows"] if row["label"] != "base"]
check("1-D enum sweep: both choices, fast = slow + 10",
      [row["mode"] for row in r1e] == ["slow", "fast"] and r1e[1]["y"] - r1e[0]["y"] == 10)

# 2-D heatmap: x × n
at.selectbox(key="dm_2d_x").set_value("x")
at.selectbox(key="dm_2d_y").set_value("n")
at.button(key="dm_2d_run").click().run()
r2 = at.session_state["dm_2d_results"]
cells = {(row["x"], row["n"]): row["z"] for row in r2["rows"] if row["label"] != "base"}
check("2-D sweep: z = x·n in every cell", all(abs(z - x * n) < 1e-9 for (x, n), z in cells.items()),
      f"{len(cells)} cells")
check("2-D heatmap drawn", not at.exception)
studies = sorted(os.listdir(os.path.join(os.environ["DUMMY_RUNS_ROOT"], "dummy", "studies")))
check("the three sweeps are saved as studies", len(studies) == 3, studies)

# Studies tab: delete the 2-D study; the button needs the tick first
sid = next(s for s in studies if "sweep2d" in s)
at.selectbox(key="dm_study_sel").set_value(sid).run()
check("Delete is disabled until confirmed", at.button(key="dm_study_del").disabled)
at.checkbox(key=f"dm_study_del_ok_{sid}").check().run()
at.button(key="dm_study_del").click().run()
left = sorted(os.listdir(os.path.join(os.environ["DUMMY_RUNS_ROOT"], "dummy", "studies")))
check("Delete study removes only that study's folder", left == [s for s in studies if s != sid], left)
check("the 2-D tab no longer shows the deleted study", "dm_2d_results" not in at.session_state)

# Analysis views. 1-D: the enum sweep is still shown, with every output as % change and a target line
check("1-D: all outputs as % change shown", any("All outputs" in m.value for m in at.markdown))
at.number_input(key="dm_1d_pct_target").set_value(5.0).run()
check("1-D: the target line reports which values reach it",
      any("Reach +5 %" in c.value for c in at.caption), [c.value for c in at.caption if "Reach" in c.value])

# 2-D with the base values (x = 1, n = 2) on both axes: slices and one cell's waterfall
at.number_input(key="dm_2d_x_x_lo").set_value(1.0)
at.number_input(key="dm_2d_y_n_lo").set_value(2)
at.button(key="dm_2d_run").click().run()
check("2-D: slices shown", any("Slices" in m.value for m in at.markdown))
try:
    at.selectbox(key="dm_2d_wf_x")
    has_wf = True
except KeyError:
    has_wf = False
check("2-D: waterfall cell picker shown (base values on both axes)", has_wf and not at.exception,
      [e.value for e in at.exception][:1])

# Compare: scorecard, and the breakdown of base1 (x 1, n 2, slow) vs fast43 (x 4, n 3, fast)
at.slider(key="dm_live_x").set_value(1.0)
at.slider(key="dm_live_n").set_value(2)
at.selectbox(key="dm_live_mode").set_value("slow")
at.button(key="dm_apply").click().run()
at.text_input(key="dm_scen_name").input("base1").run()
at.button(key="dm_save").click().run()
at.selectbox(key="dm_cmp_a").set_value("base1")
at.selectbox(key="dm_cmp_b").set_value("fast43").run()
check("Compare: scorecard shown", any(s.value == "Scorecard" for s in at.subheader) and not at.exception)
at.button(key="dm_cmp_breakdown_run").click().run()
bd = at.session_state["dm_cmp_breakdown"]
import pandas as pd                                    # noqa: E402
from sim_framework.analysis import insight             # noqa: E402
tb = pd.DataFrame(bd["table"]).set_index("label")
wf = insight.waterfall(tb.loc["base", "y"], [(n, tb.loc[n, "y"]) for n in bd["names"]],
                       tb.loc["all changes together", "y"])
check("Compare breakdown: 3 single changes + all together, steps + interaction = total change",
      len(bd["names"]) == 3 and math.isclose(sum(d for _, d in wf["steps"]) + wf["interaction"],
                                             tb.loc["all changes together", "y"] - tb.loc["base", "y"]),
      bd["names"])
check("Compare breakdown: the combined run equals fast43's y", tb.loc["all changes together", "y"] == 27.0,
      tb.loc["all changes together", "y"])

# Studies tab: the saved breakdown shows its scorecard and waterfall
sid3 = sorted(s for s in os.listdir(os.path.join(os.environ["DUMMY_RUNS_ROOT"], "dummy", "studies"))
              if "compare" in s)[-1]
at.selectbox(key="dm_study_sel").set_value(sid3).run()
try:
    at.selectbox(key="dm_study_cmp_wf_metric")
    has_study_wf = True
except KeyError:
    has_study_wf = False
check("Studies tab: saved breakdown redrawn (scorecard + waterfall)", has_study_wf and not at.exception,
      [e.value for e in at.exception][:1])
# Warm-up: the box starts at the adapter's default (0); a 1-s warm-up runs before the 2-s run length
check("warm-up input shows the adapter default (0 sim_s)", at.number_input(key="dm_warmup").value == 0.0)
at.number_input(key="dm_warmup").set_value(1.0)
at.button(key="dm_apply").click().run()
meta = at.session_state["dm_last_run_meta"]
check("warm-up 1 from the input: clock at 3 after the run, kept in the run's metadata",
      at.session_state["dm_last_outputs"]["monitors"]["t"] == 3.0 and meta.get("warmup") == 1.0,
      (at.session_state["dm_last_outputs"]["monitors"], meta.get("warmup")))
at.text_input(key="dm_scen_name").input("base1w").run()
at.button(key="dm_save").click().run()
at.selectbox(key="dm_cmp_a").set_value("base1")
at.selectbox(key="dm_cmp_b").set_value("base1w").run()
check("Compare flags the different warm-ups", any("different warm-ups" in w_.value for w_ in at.warning),
      [w_.value for w_ in at.warning])
at.selectbox(key="dm_1d_param").set_value("x")
at.button(key="dm_1d_run").click().run()
import json                                            # noqa: E402
sid4 = sorted(os.listdir(os.path.join(os.environ["DUMMY_RUNS_ROOT"], "dummy", "studies")))[-1]
with open(os.path.join(os.environ["DUMMY_RUNS_ROOT"], "dummy", "studies", sid4, "study.json"), encoding="utf-8") as f:
    spec4 = json.load(f)["spec"]
check("a sweep keeps the sidebar's warm-up in its spec", spec4.get("warmup") == 1.0, spec4.get("warmup"))
check("no exceptions anywhere", not at.exception, [e.value for e in at.exception][:1])
w.shutdown()
shutil.rmtree(os.environ["DUMMY_RUNS_ROOT"], ignore_errors=True)
print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
