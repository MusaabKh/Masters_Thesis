"""Offline test: percent levers on fraction fields.

Madaster stores inputPercentageReuse / outputPercentageReuse as fractions (0-1); its Edit dialog
shows and takes percent. A reuse lever is in percent and must send value x 0.01, read back
value / 0.01, and a lever file without api_scale must be refused.
"""

import os
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.stdout.reconfigure(encoding="utf-8")

import yaml

from sim_framework.adapters.madaster import buildings
from sim_framework.adapters.madaster.levers import LeverSet
from sim_framework.adapters.madaster.platform import PERCENT_FIELDS
from sim_framework.adapters.madaster.state import Snapshot

p = buildings.paths(buildings.default_baseline()["name"])
snap = Snapshot.load(p["snapshot"])
ls = LeverSet(snap, p["levers"])
checks = []

reuse = [n for n, l in ls.levers.items() if l.action == "edit" and l.field in PERCENT_FIELDS]
checks.append(("8 reuse levers, all api_scale 0.01", len(reuse) == 8
               and all(ls.levers[n].api_scale == 0.01 for n in reuse)))

for name, pct, want in [("reuse_in__window_aluminium", 1, 0.01), ("reuse_in__window_aluminium", 50, 0.5),
                        ("reuse_eol__cross_laminated_timber_clt", 100, 1.0)]:
    tg = ls.targets({name: pct})
    lev = ls.levers[name]
    got = {tg[k][lev.field] for k in lev.keys}
    checks.append((f"{name}={pct} % sends {want}", got == {want}))
    items = {k: {"fields": {**snap.items[k]["fields"], **tg[k]}} for k in ls.all_keys()}
    checks.append((f"{name}: reads back {pct}", ls.observe(items)[name] == pct))

tg = ls.targets({})
checks.append(("baseline restores the snapshot value (empty)",
               all(tg[k][ls.levers[n].field] == snap.items[k]["fields"][ls.levers[n].field]
                   for n in reuse for k in ls.levers[n].keys)))

life = next(n for n, l in ls.levers.items() if l.field == "lifeSpan")
tg = ls.targets({life: 30})
checks.append(("lifespan lever unaffected (30 -> 30)", {tg[k]["lifeSpan"] for k in ls.levers[life].keys} == {30}))

spec = yaml.safe_load(open(p["levers"], encoding="utf-8"))
for s in spec["levers"].values():
    s.pop("api_scale", None)
with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
    yaml.safe_dump(spec, f)
try:
    LeverSet(snap, f.name)
    refused = False
except ValueError as e:
    refused = "api_scale" in str(e)
os.unlink(f.name)
checks.append(("lever file without api_scale is refused", refused))

for what, ok in checks:
    print("PASS" if ok else "FAIL", what)
print("RESULT:", "PASS" if all(ok for _, ok in checks) else "FAIL", f"{sum(ok for _, ok in checks)}/{len(checks)}")
sys.exit(0 if all(ok for _, ok in checks) else 1)
