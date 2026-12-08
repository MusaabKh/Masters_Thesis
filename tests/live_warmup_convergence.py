"""Live script (browser, public simulators): how long the traffic scenarios and the NetLogo model take to
settle after the measurement restart, to choose their warm-up.

For each traffic scenario and seed 1-3: prepare_measurement, then 15 steps of 20 s (300 s), reading the
outputs after each step (detector flow / speed over that 20-s interval, or the spatial values on pages
without detectors, and the vehicles on the main road). NetLogo Cooperation, seed 1-3: 50 steps of 20
ticks (1,000 ticks), reading the cow counts. Writes runs/warmup_convergence.csv and prints,
per series, the first time from which the 60-s (60-tick) moving average stays within 5 % of the mean
over the second half of the run.

    python -B tests/live_warmup_convergence.py [traffic] [netlogo]
"""

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from sim_framework.adapters.netlogo_web import NetLogoWebAdapter  # noqa: E402
from sim_framework.adapters.traffic_sim_de import TrafficSimDeAdapter  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "runs", "warmup_convergence.csv")
SEEDS = (1, 2, 3)


def settled_from(times, values, tol=0.05):
    """First time from which the 3-point moving average stays within `tol` of the second-half mean."""
    ref = [v for t, v in zip(times, values) if t > times[-1] / 2]
    ref = sum(ref) / len(ref)
    ma = [sum(values[i - 2:i + 1]) / 3 for i in range(2, len(values))]
    for k in range(len(ma)):
        if all(abs(m - ref) <= tol * abs(ref) for m in ma[k:]):
            return times[k + 2]
    return None


def run(sim, model, scenario, step, n, keys, rows):
    for seed in SEEDS:
        model.reset(scenario, seed=seed)
        model.apply_parameters(model.parameter_schema.for_scenario(scenario).defaults())
        model.prepare_measurement()
        series = {k: [] for k in keys}
        times = []
        for i in range(1, n + 1):
            model.step(step)
            out = model.extract_outputs()
            times.append(i * step)
            for k in keys:
                series[k].append(out.get(k))
            rows.append({"sim": sim, "scenario": scenario, "seed": seed, "t": i * step,
                         **{k: out.get(k) for k in keys}})
        for k in keys:
            vals = series[k]
            if all(isinstance(v, (int, float)) for v in vals):
                print(f"{sim} {scenario} seed {seed} {k}: settled from {settled_from(times, vals)}", flush=True)


def main(which):
    rows = []
    if "traffic" in which:
        with TrafficSimDeAdapter(headless=True) as ad:
            for sc in ("ring", "onramp", "offramp", "roadworks", "roundabout"):
                run("traffic", ad, sc, 20.0, 15, ("flow_veh_per_h", "mean_speed_kmh", "n_vehicles"), rows)
    if "netlogo" in which:
        with NetLogoWebAdapter(headless=True) as ad:
            run("netlogo", ad, "cooperation", 20.0, 50, ("n_greedy_cows", "n_cooperative_cows", "n_cows"), rows)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=sorted({k for r in rows for k in r}))
        w.writeheader()
        w.writerows(rows)
    print("wrote", OUT)


if __name__ == "__main__":
    main(sys.argv[1:] or ["traffic", "netlogo"])
