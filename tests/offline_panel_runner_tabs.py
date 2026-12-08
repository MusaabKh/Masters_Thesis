"""Offline test (no Madaster, no browser): the what-if panel in the Madaster configuration
(cache_live, fixed scenario) after the sensitivity feature was parked.

Checks: tabs are Live, Compare, 1-D sweep, 2-D sweep, Studies (no Sensitivity); a Live run through the runner; a 1-D sweep saved as a
study; the study opens in the Studies tab; no exceptions.
"""

import os
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "ui"), HERE]
sys.stdout.reconfigure(encoding="utf-8")

from streamlit.testing.v1 import AppTest

import _adapter_worker

ok = True


def check(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"  [{'OK' if cond else 'FAIL'}] {name} {detail}")


with tempfile.TemporaryDirectory() as tmp:
    os.environ["DUMMY_RUNS_ROOT"] = tmp
    at = AppTest.from_file(os.path.join(HERE, "_dummy_page_runner.py"), default_timeout=60).run()
    check("page renders without exception", not at.exception, [e.value for e in at.exception][:1])
    tabs = [t.label for t in at.tabs]
    check("tabs = Live, Compare, 1-D sweep, 2-D sweep, Studies", tabs == ["Live", "Compare", "1-D sweep",
                                                                         "2-D sweep", "Studies"], tabs)
    methods = _adapter_worker._RunStack.METHODS
    check("run stack has no sensitivity methods", "study_sensitivity" not in methods
          and "cache_status" not in methods, sorted(methods))

    # Live run through the runner: x = 4, n = 3, mode fast → y = 2·4 + 3·3 + 10 = 27
    at.slider(key="dr_live_x").set_value(4.0)
    at.slider(key="dr_live_n").set_value(3)
    at.selectbox(key="dr_live_mode").set_value("fast")
    at.button(key="dr_apply").click().run()
    meta = at.session_state["dr_last_run_meta"] if "dr_last_run_meta" in at.session_state else {}
    out = at.session_state["dr_last_outputs"] if "dr_last_outputs" in at.session_state else {}
    check("Live run through the runner", out.get("y") == 27.0 and bool(meta.get("run_id")), {"y": out.get("y"),
                                                                                              "run": meta.get("run_id")})

    # 1-D sweep over x, saved as a study
    at.selectbox(key="dr_1d_param").set_value("x")
    at.button(key="dr_1d_run").click().run()
    check("1-D sweep runs without exception", not at.exception, [e.value for e in at.exception][:1])
    studies = sorted(os.listdir(os.path.join(tmp, "dummy", "studies"))) if os.path.isdir(
        os.path.join(tmp, "dummy", "studies")) else []
    check("the sweep is saved as a study", len(studies) == 1 and "sweep1d" in studies[0], studies)

    at.run()
    sel = at.selectbox(key="dr_study_sel")
    check("Studies tab lists the study", studies and sel.value == studies[0], sel.value)
    check("no exceptions at the end", not at.exception, [e.value for e in at.exception][:1])

    w = at.session_state["dr_worker"]
    w.shutdown()

print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
