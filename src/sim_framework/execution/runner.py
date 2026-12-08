import time
from dataclasses import dataclass, field
from enum import Enum

from .. import __version__ as FRAMEWORK_VERSION
from ..provenance import ProvenanceStore, RunRecord
from ..validation import validate_bounds, validate_runtime, validate_schema


class RunStatus(str, Enum):
    OK = "OK"
    FAILED_SCHEMA = "FAILED_SCHEMA"
    FAILED_BOUNDS = "FAILED_BOUNDS"
    FAILED_RESET = "FAILED_RESET"
    FAILED_APPLY = "FAILED_APPLY"
    FAILED_RUN = "FAILED_RUN"
    FAILED_EXTRACT = "FAILED_EXTRACT"


@dataclass
class RunResult:
    status: RunStatus
    run_id: str
    requested: dict
    observed: dict = field(default_factory=dict)
    outputs: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    duration_s: float = 0.0
    run_length: float = None
    run_info: dict = field(default_factory=dict)
    warmup: float = None   # warm-up discarded before run_length, same unit


CHECKS_OFF_NOTE = "checks off: read-back not validated, settle checks off (evaluation mode)"


class SimulationRunner:

    def __init__(self, adapter, store, warmup_s=None, measure_s=None, checks=True):
        self.adapter = adapter
        self.store = store
        self.warmup_s = warmup_s
        self.measure_s = measure_s
        self.checks = checks

    def clock(self, run_length=None, warmup=None):
        # argument, else runner setting, else what the adapter says
        warmup = next(x for x in (warmup, self.warmup_s, self.adapter.default_warmup) if x is not None)
        run_length = next(x for x in (run_length, self.measure_s, self.adapter.default_run_length)
                          if x is not None)
        return float(warmup), float(run_length)

    def run(self, scenario, parameters, *, seed=None, run_length=None, warmup=None):
        schema = self.adapter.parameter_schema.for_scenario(scenario)
        run_id = ProvenanceStore.new_run_id()
        started = ProvenanceStore.utctimenow()
        t0 = time.perf_counter()
        notes = [] if self.checks else [CHECKS_OFF_NOTE]
        warmup, run_length = self.clock(run_length, warmup)
        self.adapter.checks = self.checks
        try:
            return self._run(scenario, schema, run_id, started, t0, notes, requested_in=parameters,
                             seed=seed, run_length=run_length, warmup=warmup)
        finally:
            self.adapter.checks = True  # never leave the checks off

    def _run(self, scenario, schema, run_id, started, t0, notes, *, requested_in, seed, run_length, warmup):
        requested = schema.defaults()
        requested.update(requested_in)
        observed = {}

        def finish(status, errors=None, outputs=None):
            return self._finalize(status, run_id, scenario, seed, requested, observed, outputs or dict(),
                                  (errors or []) + notes, started, t0, run_length, warmup)

        for validator, status in ((validate_schema, RunStatus.FAILED_SCHEMA),
                                  (validate_bounds, RunStatus.FAILED_BOUNDS)):
            result = validator(schema, requested)
            if not result.ok:
                return finish(status, result.errors)
        requested = schema.cast_all(requested)  # all values valid by now

        try:
            self.adapter.reset(scenario, seed=seed)
        except Exception as e:
            return finish(RunStatus.FAILED_RESET, ["reset: %s" % e])

        try:
            self.adapter.apply_parameters(requested)
            observed = self.adapter.verify_applied(requested)
        except Exception as e:
            return finish(RunStatus.FAILED_APPLY, ["apply: %s" % e])

        result = validate_runtime(schema, requested, observed)
        if not result.ok:
            if self.checks:
                return finish(RunStatus.FAILED_APPLY, result.errors)
            # evaluation mode: carry on, but say so in the notes
            notes += ["unchecked read-back: %s" % msg for msg in result.errors]

        try:
            self.adapter.prepare_measurement()
            if warmup > 0:
                self.adapter.step(warmup)
            self.adapter.step(run_length)
        except Exception as e:
            return finish(RunStatus.FAILED_RUN, ["run: %s" % e])
        try:
            outputs = self.adapter.extract_outputs()
        except Exception as e:
            return finish(RunStatus.FAILED_EXTRACT, ["extract: %s" % e])
        return finish(RunStatus.OK, outputs=outputs)

    def _finalize(self, status, run_id, scenario, seed, requested, observed, outputs,
                  notes, started, t0, run_length, warmup):
        try:
            info = dict(self.adapter.run_info())
        except Exception as e:
            info = {"error": "run_info: %s" % e}
        elapsed = time.perf_counter() - t0
        record = RunRecord(run_id, self.adapter.name, self.adapter.version, scenario, seed,
                           started, ProvenanceStore.utctimenow(), elapsed,
                           dict(requested), dict(observed), dict(outputs), status.value,
                           list(notes), run_length, warmup, info, FRAMEWORK_VERSION)
        self.store.append(record)
        return RunResult(status, run_id, dict(requested), dict(observed), dict(outputs),
                         list(notes), elapsed, run_length, info, warmup)
