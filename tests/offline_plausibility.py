"""Offline test: the adapter's output plausibility guard. No browser, no live calls.

1. `outputs.implausible` on fake KPI dicts: the baseline and a 50 % concrete-input run pass; a run with
   10,000 % window reuse (MCI 101.90 %) fails; so do detachability > 100, negative mass and NaN;
   negative GWP (biogenic carbon, module D) is allowed.
2. `MadasterPlatformAdapter.extract_outputs` with a stub client: raises ImplausibleOutputs.
3. Through the framework's SimulationRunner + CachedRunner: the run ends FAILED_EXTRACT with the
   reason in its notes, and nothing is cached; a plausible run is cached.
"""

import os
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.stdout.reconfigure(encoding="utf-8")

from sim_framework.execution.cache import CachedRunner, ResultCache
from sim_framework.execution import SimulationRunner
from sim_framework.provenance import ProvenanceStore
from sim_framework.adapters.madaster import adapter as adapter_mod
from sim_framework.adapters.madaster.adapter import ImplausibleOutputs, MadasterPlatformAdapter
from sim_framework.adapters.madaster.outputs import implausible
from sim_framework.adapters.madaster.state import Snapshot

BASE = {"mass_t": 13203.35, "mci_pct": 51.202, "detachability_pct": 57.576, "input_secondary_kg_m2": 12.3,
        "gwp_A1A3_t": 1782.48, "gwp_B1B5_t": 7142.64, "gwp_D_t": -3108.52, "gwp_AD_t": 7605.06, "npv_eur": None}
CASES = [
    ("baseline", BASE, True),
    ("concrete input 50 %", {**BASE, "mci_pct": 64.353, "gwp_A1A3_t": 1331.02}, True),
    ("window input '100' = 10,000 %", {**BASE, "mci_pct": 101.90, "gwp_A1A3_t": -79066.99,
                                            "gwp_AD_t": -49352.56}, False),
    ("timber building: negative A1-A3 and A-D", {**BASE, "gwp_A1A3_t": -250.0, "gwp_AD_t": -40.0}, True),
    ("MCI exactly 100", {**BASE, "mci_pct": 100.0}, True),
    ("detachability 100.5 %", {**BASE, "detachability_pct": 100.5}, False),
    ("MCI below 0", {**BASE, "mci_pct": -0.2}, False),
    ("negative mass", {**BASE, "mass_t": -1.0}, False),
    ("NaN GWP", {**BASE, "gwp_B1B5_t": float("nan")}, False),
]
checks = []
for label, out, want_ok in CASES:
    p = implausible(out)
    checks.append((f"implausible(): {label} -> {'plausible' if want_ok else 'refused'}", (not p) == want_ok))
    if p:
        print("   ", label, "->", p)


class StubClient:
    def building(self, _bid):
        return {"isDirty": False, "processing": False}


class StubAdapter(MadasterPlatformAdapter):
    """The real extract_outputs; the rest of the run cycle is stubbed (no platform)."""
    kpis = BASE

    def open(self):
        self.snapshot = Snapshot.load(self._snapshot_path)
        self.client = StubClient()

    def close(self):
        pass

    def reset(self, scenario, *, seed=None):
        pass

    def apply_parameters(self, values):
        StubAdapter.kpis = values.get("_kpis", BASE)

    def verify_applied(self, values):
        return dict(values)

    def step(self, duration_s):
        pass


adapter_mod.read_kpis = lambda client, bid, with_npv=True: dict(StubAdapter.kpis)
ad = StubAdapter(with_npv=False)
ad.open()

StubAdapter.kpis = CASES[2][1]
try:
    ad.extract_outputs()
    raised = None
except ImplausibleOutputs as e:
    raised = str(e)
checks.append(("extract_outputs raises ImplausibleOutputs on MCI 101.9 %", raised is not None and "mci_pct" in raised))
print("   message:", raised)
StubAdapter.kpis = BASE
checks.append(("extract_outputs passes the baseline", ad.extract_outputs()["mci_pct"] == BASE["mci_pct"]))

# Through the runner + cache, with a valid parameter assignment; the stubbed apply sets the fake KPIs
# that the (real) extract_outputs then reads.
with tempfile.TemporaryDirectory() as tmp:
    runner = SimulationRunner(ad, ProvenanceStore(os.path.join(tmp, "prov")), warmup_s=0, measure_s=0)
    cached = CachedRunner(runner, ResultCache(os.path.join(tmp, "cache.jsonl")))
    schema = ad.parameter_schema
    reuse = next(p.name for p in schema.parameters if p.name.startswith("reuse_in__"))
    orig_apply = StubAdapter.apply_parameters

    def run_with(kpis, value):
        StubAdapter.apply_parameters = lambda self, values: setattr(StubAdapter, "kpis", kpis)
        try:
            return cached.run(ad.snapshot.name, {**schema.defaults(), reuse: value})
        finally:
            StubAdapter.apply_parameters = orig_apply

    bad = run_with(CASES[2][1], 100.0)
    checks.append(("runner: implausible run is FAILED_EXTRACT with the reason in its notes",
                   bad.status.value == "FAILED_EXTRACT" and any("mci_pct" in n for n in bad.notes)))
    checks.append(("cache: the failed run is not cached", cached.cache.get(cached.key_for(ad.snapshot.name,
                   {**schema.defaults(), reuse: 100.0})) is None))
    good = run_with(BASE, 1.0)
    checks.append(("runner: plausible run is OK and cached", good.status.value == "OK" and
                   cached.cache.get(cached.key_for(ad.snapshot.name, {**schema.defaults(), reuse: 1.0})) is not None))

for what, ok in checks:
    print("PASS" if ok else "FAIL", what)
n = sum(ok for _, ok in checks)
print("RESULT:", "PASS" if n == len(checks) else "FAIL", f"{n}/{len(checks)}")
sys.exit(0 if n == len(checks) else 1)
