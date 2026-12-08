import argparse
import datetime as dt
import json
import os
import sys

from . import buildings
from .outputs import read_kpis
from .state import Snapshot
from .platform import MadasterClient


def onboard(sandbox, protect, name, description="", recalculate=False, dry_run=False, log=print):
    if sandbox in set(protect) | buildings.protected_objects():
        raise SystemExit("%s is protected; onboard its sandbox design variant instead." % sandbox)

    with MadasterClient(sandbox, browser="own", login_timeout_s=900, log=log) as client:
        sb = client.building(sandbox)
        # version/parent/source fields say where the sandbox was copied from
        lin = dict((k, v) for k, v in sb.items()
                   if not isinstance(v, (dict, list)) and
                   ("version" in k.lower() or "parent" in k.lower() or "source" in k.lower()))
        log("sandbox: %s %s" % (sb.get('name'), lin))
        if sb.get("isDirty") or sb.get("processing"):
            if not recalculate:
                raise SystemExit("The sandbox isn't calculated (dirty/processing). Recalculate it in Madaster "
                                 "or pass --recalculate.")
            t = client.recalculate(sandbox)
            log("recalculated in %.0f s" % t)
        state = client.read_state(sandbox)
        kpis = read_kpis(client, sandbox, with_npv=True)

    numbers = dict((k, v) for k, v in kpis.items() if isinstance(v, (int, float)))
    snap = Snapshot.from_state(name, sandbox, state, reference_kpis=numbers)
    n_layers = sum(1 for item in snap.items.values() if item["layer"])
    n_elements = len(snap.items) - n_layers

    manifest = {"name": name,
                "created": dt.datetime.now().isoformat(timespec="seconds"),
                "object": {"id": sandbox, "name": sb.get("name"), "lineage": lin},
                "protected": list(protect),
                "files": snap.files,
                "building_settings": snap.building,
                "fingerprint_sha256": snap.fingerprint}
    manifest["n_elements"], manifest["n_layers"] = n_elements, n_layers
    manifest["reference_kpis"] = snap.reference_kpis
    manifest["metric_source"] = kpis.get("metric_source")
    log("%d elements, %d layers, files %s; GWP A-C %s, MCI %s"
        % (n_elements, n_layers, list(snap.files), kpis.get('gwp_AC_t'), kpis.get('mci_pct')))

    if dry_run:
        log('dry run: nothing written')
        return manifest

    paths = buildings.paths(name)
    os.makedirs(buildings.BASELINES, exist_ok=True)
    snap.save(buildings.BASELINES)
    json.dump(manifest, open(paths["manifest"], "w", encoding="utf-8"), indent=2, ensure_ascii=False, default=str)
    registry = buildings.registry()
    registry.setdefault("baselines", {})[name] = \
        {"sandbox": sandbox, "protected": list(protect), "description": description or sb.get("name")}
    if not registry.get("default"):  # first baseline becomes the default
        registry["default"] = name
    buildings.save_registry(registry)
    log("onboarded %s: %s, %s; next: python -m sim_framework.adapters.madaster.generate %s"
        % (name, paths['snapshot'], paths['manifest'], name))
    return manifest


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument("--sandbox", required=True, help="object id of the design variant all runs write to")
    parser.add_argument("--protect", nargs="+", required=True, help="validated original object id(s), never written")
    parser.add_argument("--name", required=True, help="baseline name, e.g. S0_<building>")
    parser.add_argument("--description", default="")
    parser.add_argument("--recalculate", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    onboard(args.sandbox, args.protect, args.name, args.description, args.recalculate, args.dry_run)
