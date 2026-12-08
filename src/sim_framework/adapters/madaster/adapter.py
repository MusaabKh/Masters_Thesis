import hashlib
import os

from sim_framework.adapter.base import ScenarioRef, SimulatorAdapter
from sim_framework.adapter.schema import ParameterSchema

from . import buildings
from .levers import LeverSet, choice_labels
from .outputs import METRIC_LABELS, implausible, read_kpis
from .platform import MadasterClient
from .state import Journal, Snapshot, diff, keyed, read_items, restore

RUNS = buildings.RUNS


class BaselineNotRestored(RuntimeError):
    pass


class ImplausibleOutputs(RuntimeError):
    pass


class MadasterPlatformAdapter(SimulatorAdapter):
    name = 'platform.madaster.com'
    version = '0.3.0'

    def __init__(self, baseline=None, snapshot_path=None, schema_path=None,
                 levers_path=None, journal_path=None, with_npv=True, log=print,
                 client_options=None):
        self.baseline_info = buildings.baseline(baseline)
        where = buildings.paths(self.baseline_info['name'])
        self._snapshot_path = snapshot_path or where['snapshot']
        self._schema_path = schema_path or where['schema']
        self._levers_path = levers_path or where['levers']
        self.journal = Journal(journal_path or os.path.join(RUNS, 'journal.jsonl'))
        self.with_npv = with_npv
        self.log = log
        self.client_options = dict(client_options or {})
        # set in open()
        self.snapshot = None
        self.levers = None
        self.client = None
        self._schema = None
        self._cache_ctx = None
        self._clean = False
        self._changed_since_calc = False
        self._pending_reset = False
        self._known = None

    def open(self):
        self.snapshot = snap = Snapshot.load(self._snapshot_path)
        if snap.object_id in buildings.protected_objects():
            raise RuntimeError("Snapshot points at protected object %s; use the sandbox." % snap.object_id)
        sandbox = self.baseline_info['sandbox']
        if snap.object_id != sandbox:
            raise RuntimeError("Snapshot object %s isn't the registered sandbox %s of baseline %s."
                               % (snap.object_id, sandbox, self.baseline_info['name']))
        self.levers = LeverSet(snap, self._levers_path)
        self.client = MadasterClient(snap.object_id, log=self.log, **self.client_options).open()
        touched = self.journal.touched_keys(snap.object_id)
        res = {}
        try:
            if touched:
                res = diff(snap, read_items(self.client, snap, touched), touched)
        except BaseException:
            # don't leave the browser session hanging around
            self.close()
            raise
        self._clean = not res
        self.log("open: sandbox %s, baseline %s, touched since last restore: %d, differing: %d"
                 % (snap.object_id[:8], snap.name, len(touched), len(res)))

    def close(self):
        if self.client is not None:
            self.client.close()
        self.client = None

    @property
    def parameter_schema(self):
        if self._schema is None:
            self._schema = (ParameterSchema.from_yaml(self._schema_path)
                            .with_choice_labels(choice_labels(self._levers_path)))
        return self._schema

    def scenarios(self):
        name = self.snapshot.name if self.snapshot else self.baseline_info['name']
        desc = self.baseline_info.get('description') or "Baseline of the sandbox"
        return [ScenarioRef(id=name, description=desc)]

    def capabilities(self):
        return {"platform_computed", "stateful", "deterministic", "restorable", "interactive_login"}

    def change_cost(self, parameter):
        lever = self.levers.levers.get(parameter) if self.levers else None
        return float(len(lever.keys)) if lever else 1.0

    def cache_context(self):
        if self._cache_ctx is None:
            definitions = b"".join(open(p, 'rb').read() for p in (self._schema_path, self._levers_path))
            self._cache_ctx = {"baseline": self.snapshot.name,
                               "fingerprint": self.snapshot.fingerprint,
                               "definitions": hashlib.sha256(definitions).hexdigest(),
                               "with_npv": self.with_npv}
        return dict(self._cache_ctx)

    def run_info(self):
        d = {"sandbox": self.snapshot.object_id}
        d.update(self.cache_context())
        return d

    def baseline_outputs(self, scenario):
        if scenario != self.snapshot.name:
            raise ValueError("Unknown scenario %r; known: %s" % (scenario, self.snapshot.name))
        return buildings.reference_outputs(self.baseline_info['name'])

    @property
    def metric_labels(self):
        return dict(METRIC_LABELS)

    def supported_actions(self):
        return ["restore_baseline", "verify_baseline", "list_levers", "session_status", "journal_status"]

    def interact(self, action, **params):
        if action == "restore_baseline":
            return self._restore(full=params.get("full", False))
        elif action == "verify_baseline":
            res = diff(self.snapshot, keyed(self.client.read_state(self.snapshot.object_id)))
            sample = dict(list(res.items())[:5])
            return {"ok": not res, "differing": len(res), "examples": sample}
        elif action == "list_levers":
            return {"ok": True, "levers": self.levers.describe()}
        elif action == "session_status":
            info = self.client.building(self.snapshot.object_id)
            return {"ok": True, "clean": self._clean,
                    "isDirty": info.get("isDirty"), "processing": info.get("processing")}
        elif action == "journal_status":
            oid = self.snapshot.object_id
            return dict(ok=True, open_entries=self.journal.open_entries(oid),
                        touched_since_restore=len(self.journal.touched_keys(oid)))
        return super().interact(action, **params)

    def reset(self, scenario, *, seed=None):
        if scenario != self.snapshot.name:
            raise ValueError("%r isn't this baseline, only %s" % (scenario, self.snapshot.name))
        # put back everything else that was touched; the lever items wait for step()
        others = self.journal.touched_keys(self.snapshot.object_id) - set(self.levers.all_keys())
        res = self._restore(full=False, keys=others)
        if not res['ok']:
            raise BaselineNotRestored("Restore left %s differing element(s)" % res['remaining'])
        self._pending_reset = True

    def _restore(self, full, keys=None):
        if keys is None:  # restore whatever was touched, or everything if full
            self._pending_reset = False
            if not full:
                keys = self.journal.touched_keys(self.snapshot.object_id)
        if keys is not None and not keys:
            self._clean = True
            return {"ok": True, "fixed": 0, "remaining": 0}
        self._known = None  # cached read-back is stale after a restore
        outcome = restore(self.client, self.snapshot, self.journal, keys=keys, log=self.log)
        self._clean = not outcome['remaining']
        if outcome['fixed']:
            self._changed_since_calc = True
        return {"ok": self._clean, "fixed": outcome['fixed'], "remaining": len(outcome['remaining'])}

    def apply_parameters(self, values):
        if not self._clean:
            raise BaselineNotRestored("don't know if the sandbox is at baseline, reset() first")
        current, self._known = self._known, None  # may be None
        result = self.levers.apply(self.client, self.journal, values, log=self.log, current=current)
        self._pending_reset = False
        if result['changed']:
            self._changed_since_calc = True

    def verify_applied(self, values):
        current = read_items(self.client, self.snapshot, self.levers.all_keys())
        self._known = current
        actual = self.levers.observe(current)
        return {k: actual.get(k) for k in values}

    def step(self, duration_s):
        if self._pending_reset:
            res = self._restore(full=False)
            if not res['ok']:
                raise BaselineNotRestored("Restore left %s differing element(s)" % res['remaining'])
        bldg = self.client.building(self.snapshot.object_id)
        if self._changed_since_calc or bldg.get('isDirty'):
            secs = self.client.recalculate(self.snapshot.object_id)
            self.log("  recalculated in %.0f s" % secs)
            self._changed_since_calc = False

    def extract_outputs(self):
        bldg = self.client.building(self.snapshot.object_id)
        if bldg.get('isDirty') or bldg.get('processing'):
            raise RuntimeError("results are stale (dirty/processing) - step() first")
        kpis = read_kpis(self.client, self.snapshot.object_id, with_npv=self.with_npv)
        problems = implausible(kpis)
        if problems:
            raise ImplausibleOutputs("Implausible results (check the lever values and units): "
                                     + "; ".join(problems))
        kpis['baseline'] = self.snapshot.name
        kpis['object_id'] = self.snapshot.object_id
        return kpis
