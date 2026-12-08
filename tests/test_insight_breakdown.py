"""The saved breakdown behind a comparison: found only when it matches, never from a checks-off run."""
import csv
import json
import os

from insights.breakdown import find_breakdown
from insights.prompts import load_prompt, render_comparison_context

BASE = {"a": 1, "b": "x", "c": 5}
ALT = {"a": 2, "b": "y", "c": 5}
VARIANTS = [["A → 2", {"a": 2}], ["B → y", {"b": "y"}], ["all changes together", {"a": 2, "b": "y"}]]
# out = 10 + 3·[a changed] − 1·[b changed] + 0.5·[both]  →  δa = +3, δb = −1, I = +0.5
VALUES = {"base": 10.0, "A → 2": 13.0, "B → y": 9.0, "all changes together": 12.5}


def _study(root, sid, *, base=BASE, repeats=1, seeds=(None,), checks_off=False, noise=0.0, label="p_vs_q_breakdown",
           warmup="unset"):
    folder = os.path.join(root, "studies", sid)
    os.makedirs(folder)
    os.makedirs(os.path.join(root, "provenance"), exist_ok=True)
    spec = {"scenario": "s", "base": base, "variants": VARIANTS, "metrics": ["out"],
            "run_length": None, "repeats": repeats, "seeds": list(seeds) if seeds[0] is not None else None}
    if warmup != "unset":
        spec["warmup"] = warmup
    with open(os.path.join(folder, "study.json"), "w", encoding="utf-8") as f:
        json.dump({"id": sid, "label": label, "spec": spec, "status": "done", "failed": 0}, f)
    name = "runs.csv" if repeats > 1 else "results.csv"
    with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["label", "status", "seed", "run_id", "a", "b", "out"])
        w.writeheader()
        for i, s in enumerate(seeds):
            for lab, v in VALUES.items():
                rid = f"{sid[:4]}{lab[:1]}{i}".replace(" ", "")
                w.writerow({"label": lab, "status": "OK", "seed": s, "run_id": rid, "a": 1, "b": "x",
                            "out": v + noise * (i if lab != "base" else 0)})
                with open(os.path.join(root, "provenance", f"{rid}.json"), "w", encoding="utf-8") as pf:
                    json.dump({"notes": ["checks off: read-back not validated"] if checks_off else []}, pf)
    return sid


def test_effects_of_a_matching_study(tmp_path):
    _study(str(tmp_path), "001_single")
    bd = find_breakdown(str(tmp_path), "p", "q", BASE, ALT)
    o = bd["outputs"]["out"]
    assert [e["mean"] for e in o["effects"]] == [3.0, -1.0]
    assert o["interaction"]["mean"] == 0.5 and o["total"]["mean"] == 2.5


def test_checks_off_and_mismatching_studies_are_never_used(tmp_path):
    root = str(tmp_path)
    _study(root, "002_off", checks_off=True)
    _study(root, "003_otherbase", base={**BASE, "c": 6})
    _study(root, "004_otherpair", label="p_vs_r_breakdown")
    assert find_breakdown(root, "p", "q", BASE, ALT) is None


def test_repeats_preferred_with_interval(tmp_path):
    root = str(tmp_path)
    _study(root, "005_single")
    _study(root, "006_ten", repeats=3, seeds=(1, 2, 3), noise=0.1)
    bd = find_breakdown(root, "p", "q", BASE, ALT)
    assert bd["study_id"] == "006_ten" and bd["repeats"] == 3
    e = bd["outputs"]["out"]["effects"][0]
    assert e["n"] == 3 and e["lo"] < e["mean"] < e["hi"] and e["same_sign"] == 3


def test_v3_prompt_with_and_without_breakdown(tmp_path):
    _study(str(tmp_path), "007_single")
    a = {"name": "p", "params": BASE, "outputs": {"out": 10.0}, "metadata": {}}
    b = {"name": "q", "params": ALT, "outputs": {"out": 12.5}, "metadata": {}}
    bd = find_breakdown(str(tmp_path), "p", "q", BASE, ALT)
    ctx = render_comparison_context(a, b, simulator_name="X", breakdown=bd)
    assert "a → 2, alone: +3" in ctx["breakdown_block"] and "Interaction: +0.5" in ctx["breakdown_block"]
    _, user = load_prompt("scenario_compare_v3").render(ctx)
    assert "{" not in user
    none = render_comparison_context(a, b, simulator_name="X", breakdown=None)["breakdown_block"]
    assert none.startswith("No breakdown study is saved")


def test_a_study_matches_only_at_the_same_warmup(tmp_path):
    root = str(tmp_path)
    _study(root, "008_w20", warmup=20.0)
    assert find_breakdown(root, "p", "q", BASE, ALT, warmup=20.0)["study_id"] == "008_w20"
    assert find_breakdown(root, "p", "q", BASE, ALT, warmup=40.0) is None
    _study(root, "009_old")                                # saved before the warm-up was kept: the default
    assert find_breakdown(root, "p", "q", BASE, ALT, warmup=40.0, default_warmup=40.0)["study_id"] == "009_old"
    assert find_breakdown(root, "p", "q", BASE, ALT, warmup=40.0, default_warmup=20.0) is None
