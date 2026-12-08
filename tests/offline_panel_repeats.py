"""Offline test (no browser): Repeats and seeds in the what-if panel for a simulator that isn't
deterministic (the noisy dummy: y = 2x + 3n + seed).

Checks: the Repeats / Fixed seeds / First seed controls show; a Live run gets the first seed; a 1-D sweep
with 3 repeats runs every configuration 3 times with seeds 5, 6, 7, shows the means and the CI table,
writes runs.csv and summary.csv; the Studies tab shows the summary; with fixed seeds off the runs are
unseeded; no exceptions.
"""

import os
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "ui"), HERE]
sys.stdout.reconfigure(encoding="utf-8")

import pandas as pd
from streamlit.testing.v1 import AppTest

ok = True


def check(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"  [{'OK' if cond else 'FAIL'}] {name} {detail}")


with tempfile.TemporaryDirectory() as tmp:
    os.environ["DUMMY_RUNS_ROOT"] = tmp
    os.environ["DUMMY_NOISY"] = "1"
    at = AppTest.from_file(os.path.join(HERE, "_dummy_page_runner.py"), default_timeout=60).run()
    check("page renders without exception", not at.exception, [e.value for e in at.exception][:1])
    keys = {w.key for w in at.sidebar.number_input} | {w.key for w in at.sidebar.checkbox}
    check("sidebar has Repeats, Fixed seeds, First seed", {"dr_repeats", "dr_fixed_seeds", "dr_first_seed"} <= keys,
          sorted(keys))

    at.number_input(key="dr_first_seed").set_value(5)
    at.button(key="dr_apply").click().run()
    out = at.session_state["dr_last_outputs"] if "dr_last_outputs" in at.session_state else {}
    check("Live run gets the first seed (y = 2 + 6 + 5)", out.get("y") == 13.0, out.get("y"))

    at.number_input(key="dr_repeats").set_value(3)
    at.selectbox(key="dr_1d_param").set_value("x")
    at.button(key="dr_1d_run").click().run()
    check("1-D sweep with repeats: no exception", not at.exception, [e.value for e in at.exception][:1])
    sdir = os.path.join(tmp, "dummy", "studies")
    folder = os.path.join(sdir, sorted(os.listdir(sdir))[-1])
    runs = pd.read_csv(os.path.join(folder, "runs.csv"))
    results = pd.read_csv(os.path.join(folder, "results.csv"))
    check("every configuration ran 3 times with seeds 5, 6, 7",
          len(runs) == 3 * len(results) and sorted(set(runs["seed"])) == [5, 6, 7], (len(runs), len(results)))
    base = results.set_index("label").loc["base", "y"]
    check("results.csv holds the means (base y = 2 + 6 + mean(5, 6, 7))", abs(base - 14.0) < 1e-9, base)
    check("summary.csv written", os.path.exists(os.path.join(folder, "summary.csv")))
    check("CI table shown after the sweep", any("95 %" in e.label for e in at.expander), [e.label for e in at.expander])

    at.selectbox(key="dr_study_sel").set_value(os.path.basename(folder)).run()
    check("Studies tab shows the summary", not at.exception and any("95 %" in e.label for e in at.expander))

    at.checkbox(key="dr_fixed_seeds").uncheck()
    at.number_input(key="dr_repeats").set_value(1)
    at.button(key="dr_apply").click().run()
    out = at.session_state["dr_last_outputs"]
    check("fixed seeds off: unseeded run (y = 2 + 6 + 0)", out.get("y") == 8.0, out.get("y"))
    check("no exceptions at the end", not at.exception, [e.value for e in at.exception][:1])

print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
