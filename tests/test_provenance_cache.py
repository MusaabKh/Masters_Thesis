"""Run records: warm-up, adapter run info, framework version; a cache hit gets a record of its own."""

from __future__ import annotations

import json

from sim_framework import __version__
from sim_framework.execution import RunStatus, SimulationRunner
from sim_framework.execution.cache import CachedRunner, ResultCache
from sim_framework.provenance import ProvenanceStore, RunRecord

from tests.dummy_sim import DummySim


class InfoSim(DummySim):
    default_warmup = 1.0

    def run_info(self):
        return {"model_version": "m7"}


def test_record_holds_warmup_run_info_and_framework_version(tmp_path) -> None:
    store = ProvenanceStore(tmp_path / "prov")
    res = SimulationRunner(InfoSim(), store).run("s1", {"x": 2.0})
    rec = store.load(res.run_id)
    assert (rec.warmup, rec.run_length) == (1.0, 2.0)
    assert rec.run_info == {"model_version": "m7"} and res.run_info == {"model_version": "m7"}
    assert rec.framework_version == __version__ and rec.cache_hit is False


def test_a_failing_run_info_does_not_lose_the_record(tmp_path) -> None:
    class Broken(DummySim):
        def run_info(self):
            raise RuntimeError("page closed")
    store = ProvenanceStore(tmp_path / "prov")
    res = SimulationRunner(Broken(), store).run("s1", {})
    assert res.status == RunStatus.OK and "page closed" in store.load(res.run_id).run_info["error"]


def test_a_cache_hit_writes_its_own_record(tmp_path) -> None:
    store = ProvenanceStore(tmp_path / "prov")
    cached = CachedRunner(SimulationRunner(InfoSim(), store), ResultCache(str(tmp_path / "cache.jsonl")))
    first = cached.run("s1", {"x": 3.0})
    hit = cached.run("s1", {"x": 3.0})
    assert cached.hits == 1 and hit.run_id != first.run_id and hit.outputs == first.outputs
    rec = store.load(hit.run_id)
    assert rec.cache_hit and rec.source_run_id == first.run_id
    assert rec.requested_parameters == {"x": 3.0, "n": 2, "mode": "slow"}     # the full input vector
    assert rec.run_info == {"model_version": "m7"} and rec.warmup == 1.0
    index = [json.loads(line) for line in open(tmp_path / "prov" / "index.jsonl", encoding="utf-8")]
    assert [e["cache_hit"] for e in index] == [False, True]


def test_old_records_still_load(tmp_path) -> None:
    old = {"run_id": "a", "adapter_name": "x", "adapter_version": "1", "scenario": "s", "seed": None,
           "requested_parameters": {}, "observed_parameters": {}, "outputs": {}, "started_at": "",
           "finished_at": "", "duration_s": 0.0, "status": "OK", "notes": [], "run_length": 2.0}
    (tmp_path / "a.json").write_text(json.dumps(old), encoding="utf-8")
    rec = ProvenanceStore(tmp_path).load("a")
    assert isinstance(rec, RunRecord) and rec.run_info == {} and rec.cache_hit is False


def test_a_given_warmup_reaches_the_result_the_record_and_the_cache_key(tmp_path) -> None:
    store = ProvenanceStore(tmp_path / "prov")
    cached = CachedRunner(SimulationRunner(InfoSim(), store), ResultCache(str(tmp_path / "cache.jsonl")))
    res = cached.run("s1", {"x": 2.0}, warmup=0.5)
    assert res.warmup == 0.5 and store.load(res.run_id).warmup == 0.5
    hit = cached.run("s1", {"x": 2.0}, warmup=0.5)
    assert cached.hits == 1 and hit.warmup == 0.5 and store.load(hit.run_id).warmup == 0.5
    default = cached.run("s1", {"x": 2.0})                 # the adapter's warm-up: another cache key
    assert cached.hits == 1 and default.warmup == 1.0
