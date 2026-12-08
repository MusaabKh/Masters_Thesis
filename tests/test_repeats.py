"""Repeats with seeds: one row per configuration (means), every run kept, n / mean / SD / 95 % CI."""

from __future__ import annotations

import json
import os

import pandas as pd
import pytest

from sim_framework.execution import SimulationRunner
from sim_framework.explorer.study import run_comparison, run_sweep
from sim_framework.explorer.what_if import ComparisonReport, ComparisonRow, t975
from sim_framework.provenance import ProvenanceStore
from sim_framework.provenance.scenario_store import ScenarioStore

from tests.dummy_sim import NoisyDummySim as NoisySim


def rows(label, ys, status="OK"):
    return [ComparisonRow(label=label, parameters={}, seed=i, status=status, outputs={"y": y, "src": "a"},
                          run_id=f"{label}{i}", rep=i) for i, y in enumerate(ys)]


def test_mean_rows_and_summary() -> None:
    rep = ComparisonReport("s", "base", rows("base", [10.0, 12.0, 14.0]) + rows("hi", [20.0, 22.0, 24.0]))
    means = rep.mean_rows()
    assert [(r.label, r.outputs["y"], r.outputs["src"]) for r in means] == [("base", 12.0, "a"), ("hi", 22.0, "a")]
    s = {d["label"]: d for d in rep.summary(["y"])}
    assert s["base"]["n"] == 3 and s["base"]["sd"] == pytest.approx(2.0)
    half = t975(2) * 2.0 / 3 ** 0.5                       # t(0.975, 2) * SD / sqrt(n)
    assert (s["base"]["ci95_low"], s["base"]["ci95_high"]) == (pytest.approx(12 - half), pytest.approx(12 + half))
    d = {e["label"]: e for e in rep.deltas_vs_base(["y"])}
    assert d["hi"]["y_abs"] == pytest.approx(10.0)       # against the base mean


def test_t975_matches_the_published_t_table() -> None:
    # Two-sided 95 % critical values of Student's t (standard statistical tables, 3 decimals)
    for df, t in {1: 12.706, 2: 4.303, 9: 2.262, 29: 2.045, 30: 2.042, 40: 2.021, 120: 1.980}.items():
        assert t975(df) == pytest.approx(t, abs=5e-4)
    assert t975(10**6) == pytest.approx(1.960, abs=5e-4)     # tends to the normal quantile


def test_failed_repeats_are_left_out_of_the_mean() -> None:
    bad = rows("base", [99.0], status="FAILED_RUN")
    bad[0].rep = 1
    rep = ComparisonReport("s", "base", rows("base", [10.0]) + bad + rows("x", [5.0], status="FAILED_RUN"))
    means = {r.label: r for r in rep.mean_rows()}
    assert means["base"].outputs["y"] == 10.0 and means["base"].status == "OK"
    assert means["x"].status == "FAILED_RUN"
    assert {d["label"]: d["n"] for d in rep.summary(["y"])} == {"base": 1}


def test_single_runs_are_unchanged() -> None:
    rep = ComparisonReport("s", "base", rows("base", [10.0]) + rows("hi", [11.0]))
    assert rep.mean_rows() == rep.rows
    assert next(s for s in rep.summary(["y"]) if s["label"] == "hi")["sd"] is None


def test_study_with_repeats_writes_runs_and_summary(tmp_path) -> None:
    sim = NoisySim()
    runner = SimulationRunner(sim, ProvenanceStore(tmp_path / "prov"))
    res = run_comparison(runner, ScenarioStore(str(tmp_path)), "s1", {"x": 1.0}, [("hi", {"x": 2.0})], ["y"],
                         log=lambda *a: None, repeats=3, seeds=[1, 2, 3])
    assert sim.seeds == [1, 2, 3, 1, 2, 3]                 # the same seeds for every configuration
    table = res["table"].set_index("label")
    assert table.loc["base", "y"] == pytest.approx(8.0 + 2.0)   # 2*1 + 3*2 + mean(1, 2, 3)
    assert table.loc["hi", "y_abs"] == pytest.approx(2.0)       # seeds cancel out: the pure effect
    runs = pd.read_csv(os.path.join(res["folder"], "runs.csv"))
    assert list(runs["rep"]) == [0, 1, 2, 0, 1, 2] and list(runs["seed"]) == [1, 2, 3, 1, 2, 3]
    assert set(res["summary"]["label"]) == {"base", "hi"}


def test_sweep_without_repeats_writes_no_extra_files(tmp_path) -> None:
    runner = SimulationRunner(NoisySim(), ProvenanceStore(tmp_path / "prov"))
    res = run_sweep(runner, ScenarioStore(str(tmp_path)), "s1", {}, [("x", [1.0, 2.0])], ["y"], log=lambda *a: None)
    assert res["summary"] is None and not os.path.exists(os.path.join(res["folder"], "runs.csv"))


def test_studies_run_and_keep_their_warmup(tmp_path) -> None:
    store = ProvenanceStore(tmp_path / "prov")
    runner = SimulationRunner(NoisySim(), store)
    for res in (run_sweep(runner, ScenarioStore(str(tmp_path)), "s1", {}, [("x", [1.0])], ["y"],
                          log=lambda *a: None, warmup=0.5),
                run_comparison(runner, ScenarioStore(str(tmp_path)), "s1", {"x": 1.0}, [("hi", {"x": 2.0})], ["y"],
                               log=lambda *a: None, warmup=0.5)):
        with open(os.path.join(res["folder"], "study.json"), encoding="utf-8") as f:
            assert json.load(f)["spec"]["warmup"] == 0.5
        assert {store.load(r).warmup for r in res["table"]["run_id"]} == {0.5}
