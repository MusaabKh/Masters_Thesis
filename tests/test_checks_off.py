"""Evaluation mode (checks off, experiment E2): a read-back mismatch is noted instead of failing the
run, the adapter sees checks=False only during the run, and the cache is bypassed. No browser."""

from __future__ import annotations

from sim_framework.execution import RunStatus, SimulationRunner
from sim_framework.execution.cache import CachedRunner, ResultCache
from sim_framework.execution.runner import CHECKS_OFF_NOTE
from sim_framework.provenance import ProvenanceStore

from tests.dummy_sim import DummySim


class ClampingSim(DummySim):
    """Takes x only up to 5 (like a slider that stops early); records the checks flag it saw."""

    capabilities_ = {"deterministic"}

    def capabilities(self):
        return set(self.capabilities_)

    def apply_parameters(self, values):
        super().apply_parameters(values)
        self.values["x"] = min(self.values["x"], 5.0)

    def step(self, duration_s):
        self.seen = self.checks
        super().step(duration_s)


def test_checks_on_fails_mismatch(tmp_path):
    ad = ClampingSim()
    r = SimulationRunner(ad, ProvenanceStore(tmp_path)).run("s1", {"x": 8.0})
    assert r.status == RunStatus.FAILED_APPLY
    assert ad.checks is True


def test_checks_off_notes_mismatch_and_runs(tmp_path):
    ad = ClampingSim()
    runner = SimulationRunner(ad, ProvenanceStore(tmp_path), checks=False)
    r = runner.run("s1", {"x": 8.0})
    assert r.status == RunStatus.OK
    assert CHECKS_OFF_NOTE in r.notes
    assert any(n.startswith("unchecked read-back") for n in r.notes)
    assert ad.seen is False          # the adapter saw checks off during the run
    assert ad.checks is True         # and back on afterwards
    assert r.observed["x"] == 5.0    # what the simulator really used is recorded


def test_checks_off_bypasses_cache(tmp_path):
    ad = ClampingSim()
    base = SimulationRunner(ad, ProvenanceStore(tmp_path / "prov"))
    cached = CachedRunner(base, ResultCache(str(tmp_path / "cache.jsonl")))
    cached.run("s1", {"x": 2.0})                  # checked run: stored
    assert cached.misses == 1 and len(cached.cache._mem) == 1
    base.checks = False
    r = cached.run("s1", {"x": 2.0})              # same inputs, checks off: executed, not from cache
    assert cached.hits == 0 and CHECKS_OFF_NOTE in r.notes
    cached.run("s1", {"x": 3.0})
    assert len(cached.cache._mem) == 1            # nothing unchecked was stored
