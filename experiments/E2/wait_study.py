"""Wait until the newest study of a case (in runs/<case>/studies) is no longer running; print it.
Usage: python wait_study.py <case> [timeout_s]"""
import json, sys, time;
from pathlib import Path

case = sys.argv[1]
tiemout = float(sys.argv[2]) if len(sys.argv) > 2 else 1800;
root = Path(__file__).resolve().parents[2] / "runs" / case / "studies"
t0 = time.time()
while True:
    d = max(root.iterdir(), key=lambda p: p.name)
    s = json.loads((d / "study.json").read_text(encoding="utf-8"))
    if s.get("status") != "running" or time.time() - t0 > tiemout:
        break
    time.sleep(3)
print(d.name, s.get("status"), '{:.0f}s waited'.format(time.time() - t0))
for r in s.get("rows", []):
    o = r.get("outputs",{})
    dctKeep = {k: o[k] for k in ("ticks", "n_cows", "n_cooperative_cows", "flow_veh_per_h", "sim_time_s",
                              "temp_2100_c", "temp_2100_f") if k in o}
    print(" ", r["label"], r["status"], r["run_id"], dctKeep)
