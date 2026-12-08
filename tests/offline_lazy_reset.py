"""Offline test: Madaster runs write only what changed since the previous run. No browser.

A fake platform holds the S0_sandbox snapshot's elements in memory and counts every write. The
real adapter, lever set, journal, runner and sweep code run on top of it. Levers are picked by
size (most and fewest items), not by name, so the test doesn't depend on the generated levers.

1. Consecutive runs write only the items of levers whose value changed; a run that changes
   nothing writes nothing.
2. After every run the lever items equal the levers' targets and every other item the snapshot.
3. reset() + step(0) with no apply in between (how a study ends) restores the levers.
4. reset() restores an item outside the levers at once.
5. A failed write makes the adapter read the state again before the next apply.
6. 2-D sweep order: consecutive cells differ in one axis; the costlier axis is the outer loop
   whichever way round the axes are given; the sweep restores the baseline at the end.
7. The end-of-study check compares with the recorded baseline outputs, not the base run: a
   comparison whose base is not the baseline is confirmed; a wrong record is reported.
"""

import hashlib
import json
import os
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.stdout.reconfigure(encoding="utf-8")

from sim_framework.execution import SimulationRunner
from sim_framework.explorer.study import run_comparison, run_sweep
from sim_framework.explorer.sweep import ParameterGrid, SweepAxis
from sim_framework.provenance import ProvenanceStore
from sim_framework.provenance.scenario_store import ScenarioStore
from sim_framework.adapters.madaster import adapter as adapter_mod
from sim_framework.adapters.madaster.adapter import MadasterPlatformAdapter
from sim_framework.adapters.madaster.levers import LeverSet
from sim_framework.adapters.madaster.state import Snapshot


class FakePlatform:
    """Elements and layers of one object in memory; counts writes and reads."""

    def __init__(self, snap: Snapshot):
        self.fid_kind = {fid: kind for kind, fid in snap.files.items()}
        self.recs: dict[tuple[str, str], dict] = {}          # (kind, id) -> record
        self.children: dict[tuple[str, str], list[str]] = {}  # (kind, parent id) -> layer ids
        for it in snap.items.values():
            rec = {**it["fields"], "id": it["id"], "topParentId": it["top"], "name": it["name"]}
            self.recs[(it["file"], it["id"])] = rec
            if it["layer"]:
                self.children.setdefault((it["file"], it["top"]), []).append(it["id"])
        self.dirty = False
        self.writes = 0
        self.reads = 0
        self.fail_next_write = False

    def _write(self, fid, items, field, value):
        if self.fail_next_write:
            self.fail_next_write = False
            raise RuntimeError("simulated HTTP 500")
        kind = self.fid_kind[fid]
        for i in items:
            self.recs[(kind, i)][field] = value
        self.writes += len(items)
        self.dirty = True

    # reads
    def element_records(self, bid, fid, ids):
        ids = list(ids)
        self.reads += len(ids)
        return {i: dict(self.recs[(self.fid_kind[fid], i)]) for i in ids}

    def layers_of(self, fid, parents):
        kind, out = self.fid_kind[fid], {}
        for p in parents:
            for c in self.children.get((kind, p), []):
                out[c] = {**self.recs[(kind, c)], "_parent": p, "materialNames": self.recs[(kind, c)]["name"]}
                self.reads += 1
        return out

    def building(self, bid):
        return {"isDirty": self.dirty, "processing": False, "accountId": "x"}

    # writes (the same signatures as MadasterClient)
    def relink(self, bid, fid, items, commodity_id):
        self._write(fid, [i for i, _ in items], "commodityId", commodity_id)

    def unlink(self, bid, fid, items):
        self._write(fid, [i for i, _ in items], "commodityId", None)

    def set_excluded(self, bid, fid, items, excluded):
        self._write(fid, [i for i, _ in items], "isExcluded", excluded)

    def edit(self, bid, fid, records, target):
        if self.fail_next_write:
            self.fail_next_write = False
            raise RuntimeError("simulated HTTP 500")
        kind = self.fid_kind[fid]
        for i in records:
            self.recs[(kind, i)].update(target)
        self.writes += len(records)
        self.dirty = True

    def recalculate(self, bid):
        self.dirty = False
        return 0.0

    def close(self):
        pass


def fake_kpis(platform: FakePlatform) -> dict:
    """Deterministic 'results' of the whole state: equal states give equal outputs."""
    digest = hashlib.sha256(json.dumps(sorted((k, sorted(r.items())) for k, r in platform.recs.items()),
                                       default=str).encode()).hexdigest()
    n = int(digest[:8], 16)
    return {"mass_t": 10000.0 + n % 5000, "mci_pct": 40.0 + n % 2000 / 100, "npv_eur": -float(n % 100000)}


class FakeAdapter(MadasterPlatformAdapter):
    def open(self):
        self.snapshot = Snapshot.load(self._snapshot_path)
        self.levers = LeverSet(self.snapshot, self._levers_path)
        self.client = FakePlatform(self.snapshot)
        self._clean = True
        self.recorded = fake_kpis(self.client)    # the fake's onboarding record: its starting state

    def baseline_outputs(self, scenario):
        return dict(self.recorded)


checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


tmp = tempfile.mkdtemp()
ad = FakeAdapter(baseline="S0_sandbox", journal_path=os.path.join(tmp, "journal.jsonl"), with_npv=False,
                 log=lambda *a: None)
ad.open()
fake = ad.client
adapter_mod.read_kpis = lambda client, bid, with_npv=True: fake_kpis(client)
runner = SimulationRunner(ad, ProvenanceStore(os.path.join(tmp, "prov")))
schema = ad.parameter_schema
snap, levers = ad.snapshot, ad.levers.levers


def state_ok(values):
    """Lever items at the levers' targets, every other item at the snapshot."""
    targets = ad.levers.targets({**schema.defaults(), **values})
    for k, it in snap.items.items():
        rec = fake.recs[(it["file"], it["id"])]
        want = {**it["fields"], **targets.get(k, {})}
        if any(rec.get(f) != v for f, v in want.items()):
            return False
    return True


def run(values, label):
    fake.writes = 0
    r = runner.run("S0_sandbox", values)
    check(f"{label}: run OK", r.status.value == "OK", r.notes[:1])
    check(f"{label}: state = targets", state_ok(values))
    return fake.writes


by_size = lambda action: sorted((l for l in levers.values() if l.action == action), key=lambda l: len(l.keys))
relinks = by_size("relink")
big, small = relinks[-1], relinks[0]
bv = [c for c in schema.get(big.name).choices if c != "baseline"]
sv = [c for c in schema.get(small.name).choices if c != "baseline"]
print(f"levers: big {big.name} ({len(big.keys)} items), small {small.name} ({len(small.keys)} items)")

# 1 + 2: consecutive runs write only what changed
check("base run writes nothing", run({}, "base") == 0)
w = run({big.name: bv[0]}, "big=v0")
check("big lever changed: writes its items", w == len(big.keys), w)
w = run({big.name: bv[0], small.name: sv[0]}, "big=v0, small=s0")
check("only small changed: writes only small's items", w == len(small.keys), w)
w = run({big.name: bv[0], small.name: sv[0]}, "same again")
check("nothing changed: writes nothing", w == 0, w)
w = run({big.name: bv[1], small.name: sv[0]}, "big=v1")
check("big changed to another value: writes only big's items", w == len(big.keys), w)
w = run({big.name: "baseline", small.name: sv[0]}, "big=baseline")
check("big back to baseline: writes only big's items", w == len(big.keys), w)

# every other lever kind at once, then back
mixed = {}
for action in ("edit", "scale", "exclude", "edit_pattern"):
    lev = by_size(action)[0]
    p = schema.get(lev.name)
    mixed[lev.name] = (True if action == "exclude" else [c for c in p.choices if c != "baseline"][0]
                       if action == "edit_pattern" else p.maximum)
w = run(mixed, "edit + scale + exclude + edit_pattern")
check("other lever kinds: writes only their items",
      w == sum(len(levers[n].keys) for n in mixed), w)
run({}, "all back to defaults")

# 3: reset + step(0) restores the levers (the end of a study)
run({big.name: bv[2], small.name: sv[-1]}, "before study end")
ad.reset("S0_sandbox")
ad.step(0)
check("reset + step(0) restores the lever items", state_ok({}))
check("journal: nothing touched after the restore", not ad.journal.touched_keys(snap.object_id))

# 4: an item outside the levers is restored by reset at once
lever_keys = set(ad.levers.all_keys())
other = next(k for k, it in snap.items.items() if k not in lever_keys and not it["layer"])
it = snap.items[other]
e = ad.journal.begin(snap.object_id, "apply", [other], {"test": "outside the levers"})
fake.recs[(it["file"], it["id"])]["lifeSpan"] = 999
ad.journal.done(e)
ad.reset("S0_sandbox")
check("reset restores an item outside the levers", fake.recs[(it["file"], it["id"])]["lifeSpan"]
      == it["fields"]["lifeSpan"])

# 5: a failed write: the next apply reads the state again
run({small.name: sv[0]}, "known state")
fake.fail_next_write = True
failed = runner.run("S0_sandbox", {small.name: sv[-1], big.name: bv[0]})
check("simulated failure recorded as FAILED_APPLY", failed.status.value == "FAILED_APPLY", failed.notes[:1])
fake.reads = 0
run({small.name: sv[-1], big.name: bv[0]}, "after the failure")
check("after a failure the next apply reads the state", fake.reads >= 2 * len(lever_keys), fake.reads)

# 6: sweep order and the end-of-study restore
ad.reset("S0_sandbox")
ad.step(0)
for axes in ([(small.name, ["baseline", *sv]), (big.name, ["baseline", *bv])],
             [(big.name, ["baseline", *bv]), (small.name, ["baseline", *sv])]):
    grid = ParameterGrid(axes=[SweepAxis(n, v) for n, v in axes])
    deltas = grid.to_deltas(outer=grid.outer_axis(ad.change_cost))
    changes = [sum(a.changes.get(n) != b.changes.get(n) for n, _ in axes) for a, b in zip(deltas, deltas[1:])]
    big_changes = sum(a.changes[big.name] != b.changes[big.name] for a, b in zip(deltas, deltas[1:]))
    order = " x ".join(n.split("__")[1][:12] for n, _ in axes)
    check(f"sweep {order}: consecutive cells differ in one axis", set(changes) == {1}, changes)
    check(f"sweep {order}: costlier axis changes least ({big_changes}x)", big_changes == len(bv))
    fake.writes = 0
    res = run_sweep(runner, ScenarioStore(tmp), "S0_sandbox", schema.defaults(), axes, ["mass_t", "mci_pct"],
                    label="offline", log=lambda *a: None)
    expected = len(bv) * len(big.keys) + len(sv) * (len(bv) + 1) * len(small.keys)
    check(f"sweep {order}: writes {fake.writes} <= {expected} + final restore",
          fake.writes <= expected + len(big.keys) + len(small.keys))
    check(f"sweep {order}: baseline restored, outputs = recorded baseline", res["restored"].get("ok") is True
          and state_ok({}), res["restored"])

# 7: the end-of-study check uses the recorded baseline, whatever the study's base run is
base = {**schema.defaults(), small.name: sv[0]}
res = run_comparison(runner, ScenarioStore(tmp), "S0_sandbox", base, [("B", {big.name: bv[0]})],
                     ["mass_t", "mci_pct"], label="offline", log=lambda *a: None)
check("comparison with a non-baseline base: restore confirmed", res["restored"].get("ok") is True
      and res["restored"]["compared"] == 3 and state_ok({}), res["restored"])
ad.recorded["mass_t"] += 1.0
res = run_comparison(runner, ScenarioStore(tmp), "S0_sandbox", base, [("B", {big.name: bv[0]})],
                     ["mass_t", "mci_pct"], label="offline", log=lambda *a: None)
check("a baseline that differs from the record is reported", res["restored"].get("ok") is False
      and list(res["restored"]["mismatch"]) == ["mass_t"], res["restored"])
ad.recorded["mass_t"] -= 1.0

grid1 = ParameterGrid(axes=[SweepAxis(small.name, ["baseline", *sv])])
check("1-D sweep keeps its value order", [d.changes[small.name] for d in grid1.to_deltas()] == ["baseline", *sv])

failed = [n for n, ok in checks if not ok]
print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
sys.exit(1 if failed else 0)
