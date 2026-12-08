"""Runner statuses: a step that raises is recorded with its status, and a study goes on. No browser."""

from __future__ import annotations

import pytest

from sim_framework.execution import RunStatus, SimulationRunner
from sim_framework.explorer.study import run_comparison
from sim_framework.provenance import ProvenanceStore
from sim_framework.provenance.scenario_store import ScenarioStore

from tests.dummy_sim import DummySim


class FailingSim(DummySim):
    """Raises in `fail_in` when x == 9 (the bad variant); otherwise the dummy simulator."""

    def __init__(self, fail_in: str):
        super().__init__()
        self.fail_in = fail_in
        self.bad = False

    def reset(self, scenario, *, seed=None):
        super().reset(scenario, seed=seed)
        if self.fail_in == "reset" and self.bad:
            raise RuntimeError("baseline not restored")

    def apply_parameters(self, values):
        self.bad = values.get("x") == 9
        if self.fail_in == "apply" and self.bad:
            raise RuntimeError("write refused")
        super().apply_parameters(values)

    def step(self, duration_s):
        if self.fail_in == "step" and self.bad:
            raise TimeoutError("simulator did not advance")
        super().step(duration_s)

    def extract_outputs(self):
        if self.fail_in == "extract" and self.bad:
            raise RuntimeError("implausible")
        return super().extract_outputs()


@pytest.mark.parametrize("fail_in, status", [("apply", RunStatus.FAILED_APPLY), ("step", RunStatus.FAILED_RUN),
                                             ("extract", RunStatus.FAILED_EXTRACT)])
def test_a_raising_step_is_recorded(tmp_path, fail_in, status) -> None:
    store = ProvenanceStore(tmp_path / "prov")
    runner = SimulationRunner(FailingSim(fail_in), store)
    res = runner.run("s1", {"x": 9.0})
    assert res.status == status
    assert res.notes and res.outputs == {}
    assert store.load(res.run_id).status == status.value
    assert runner.run("s1", {"x": 2.0}).status == RunStatus.OK      # the next run is unaffected


def test_a_failed_reset_is_recorded(tmp_path) -> None:
    sim = FailingSim("reset")
    runner = SimulationRunner(sim, ProvenanceStore(tmp_path / "prov"))
    sim.bad = True                                    # the previous run left the simulator broken
    res = runner.run("s1", {"x": 2.0})
    assert res.status == RunStatus.FAILED_RESET and "baseline not restored" in res.notes[0]


def test_a_study_goes_on_after_a_failed_run(tmp_path) -> None:
    runner = SimulationRunner(FailingSim("step"), ProvenanceStore(tmp_path / "prov"))
    res = run_comparison(runner, ScenarioStore(str(tmp_path)), "s1", {"x": 1.0},
                         [("bad", {"x": 9.0}), ("good", {"x": 3.0})], ["y"], log=lambda *a: None)
    status = dict(zip(res["table"]["label"], res["table"]["status"]))
    assert status == {"base": "OK", "bad": "FAILED_RUN", "good": "OK"}
