import collections
import contextlib
import math
import queue
import sys
import threading
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_ROOT / "src"))
from sim_framework.paths import RUNS_DIR as RUNS_ROOT


class AdapterWorker:
    _SHUTDOWN = object()

    def __init__(self, *, scenario, headless, control_mode, adapter_kind="madaster",
                 call_timeout_s=120.0, startup_timeout_s=120.0, on_wait=None):
        self._cmd_q = queue.Queue()
        self._out_q = queue.Queue()
        self._alive = True
        self.call_timeout_s = call_timeout_s
        self._log = collections.deque(maxlen=200)
        self.progress = {}
        self.busy = None
        self._seq = 0
        kwargs = dict(scenario=scenario, headless=headless, control_mode=control_mode,
                      adapter_kind=adapter_kind)
        # the adapter lives on its own thread, we only talk to it through the queues
        self._thread = threading.Thread(target=self._run, daemon=True, kwargs=kwargs,
                                        name="sim-adapter-worker:%s" % adapter_kind)
        self._thread.start()
        deadline = time.monotonic() + startup_timeout_s
        while True:
            try:
                msg, out = self._out_q.get(timeout=1.)
            except queue.Empty:
                if not self._thread.is_alive() or time.monotonic() > deadline:
                    self._alive = False
                    raise RuntimeError("adapter worker did not start within %.0f s" % startup_timeout_s)
                if on_wait is not None:
                    on_wait(self)
            else:
                break
        if msg != "ready":
            self._alive = False
            raise RuntimeError("adapter worker failed to start: %s" % (out,))
        self.supported_actions = out["actions"]
        self.capabilities = set(out["capabilities"])
        self.adapter_name = out["name"]
        self.scenarios = out["scenarios"]
        self.metric_labels = out["metric_labels"]
        self.setup_outputs = set(out["setup_outputs"])
        self.time_unit = out["time_unit"]
        self.default_run_length = out["default_run_length"]
        self.default_warmup = out["default_warmup"]

    def _run(self, scenario, headless, control_mode, adapter_kind):
        try:
            make_adapter = _REGISTRY.get(adapter_kind)
            if make_adapter is None:
                raise ValueError("no adapter called %r (have: %s)" % (adapter_kind, sorted(_REGISTRY)))
            adapter = make_adapter(headless=headless, control_mode=control_mode,
                                   log=self._append_log, scenario=scenario)
        except Exception as e:
            self._out_q.put(("error", "import: %s" % e))
            return

        try:  # open the adapter and tell __init__ we're ready
            adapter.open()
            # adapters that can't restore their own state need a reset first
            if "restorable" not in adapter.capabilities():
                adapter.reset(scenario)
            self._stack = _RunStack(adapter, adapter_kind, self)
            out = dict(actions=list(adapter.supported_actions()),
                       capabilities=sorted(adapter.capabilities()),
                       name=adapter.name,
                       scenarios=[s.id for s in adapter.scenarios()],
                       metric_labels=dict(adapter.metric_labels),
                       setup_outputs=sorted(adapter.setup_outputs),
                       time_unit=adapter.time_unit,
                       default_run_length=float(adapter.default_run_length),
                       default_warmup=float(adapter.default_warmup))
            self._out_q.put(("ready", out))
        except Exception:
            self._out_q.put(("error", traceback.format_exc()))
            with contextlib.suppress(Exception):
                adapter.close()
            return

        try:
            while True:  # main command loop
                cmd = self._cmd_q.get()
                if cmd is self._SHUTDOWN:
                    break
                n, funcname, args, kwargs = cmd
                self.busy = funcname
                try:
                    target = self._stack if funcname in _RunStack.METHODS else adapter
                    out = (n, "ok", getattr(target, funcname)(*args, **kwargs))
                except Exception:
                    # only the last line of the traceback goes in the log
                    self._append_log("error in %s: %s"
                                     % (funcname, traceback.format_exc().strip().splitlines()[-1]))
                    out = (n, "error", traceback.format_exc())
                self.busy = None  # has to be cleared before the reply goes out
                self._out_q.put(out)
        finally:
            with contextlib.suppress(Exception):
                adapter.close()

    def _append_log(self, *args):
        self._log.append(time.strftime("%H:%M:%S ") + " ".join(map(str, args)))

    def is_alive(self):
        # the thread can die without anyone clearing self._alive
        return self._alive and self._thread.is_alive()

    def log_tail(self, n=12):
        return list(self._log)[-n:]

    def call(self, method, *args, _timeout=None, _on_wait=None, **kwargs):
        if not self.is_alive():
            raise RuntimeError("adapter worker is not running")
        if self.busy:  # one call at a time
            raise RuntimeError("worker busy (%r), try again in a moment" % (self.busy,))
        timeout = self.call_timeout_s if _timeout is None else _timeout
        self._seq += 1
        n = self._seq
        self.busy = method
        self._cmd_q.put((n, method, args, kwargs))
        deadline = time.monotonic() + timeout
        while True:
            try:
                n2, status, result = self._out_q.get(timeout=1.0)
            except queue.Empty:
                if time.monotonic() > deadline:
                    raise TimeoutError("%s did not finish within %.0f s" % (method, timeout))
                if _on_wait is not None:
                    _on_wait()
                continue
            if n2 == n:
                break
        took = timeout - (deadline - time.monotonic())
        if took > 1.5:
            print("[worker] %s%s took %.1f s" % (method, args[:1], took), flush=True)
        if status == "error":
            raise RuntimeError(result)
        return result

    def shutdown(self, timeout=10.):
        if not self._alive:
            return
        self._alive = False
        with contextlib.suppress(Exception):
            self._cmd_q.put(self._SHUTDOWN)
            self._thread.join(timeout=timeout)


class _ProgressRunner:
    def __init__(self, inner, worker):
        self.inner = inner
        self.adapter = inner.adapter
        self.worker = worker

    def run(self, scenario, parameters, *, seed=None, run_length=None, warmup=None):
        progress = self.worker.progress
        res = self.inner.run(scenario, parameters, seed=seed, run_length=run_length,
                             warmup=warmup)
        progress["done"] = progress.get("done", 0) + 1
        return res

    def __getattr__(self, attr):
        return getattr(self.inner, attr)


class _RunStack:
    METHODS = {"run", "study_sweep", "study_compare", "run_stack_info", "set_checks"}

    def __init__(self, adapter, kind, worker):
        from sim_framework.execution import SimulationRunner
        from sim_framework.execution.cache import CachedRunner, ResultCache
        from sim_framework.provenance import ProvenanceStore
        from sim_framework.provenance.scenario_store import ScenarioStore
        self.adapter = adapter
        self.worker = worker
        self.root = RUNS_ROOT / kind
        runner = SimulationRunner(adapter, ProvenanceStore(str(self.root / "provenance")))
        self.base_runner = runner
        # deterministic adapters get a result cache in front
        self.cached = "deterministic" in adapter.capabilities()
        if self.cached:
            runner = CachedRunner(runner, ResultCache(str(self.root / "cache.jsonl")))
        self.runner = _ProgressRunner(runner, worker)
        self.store = ScenarioStore(str(self.root))

    def set_checks(self, on):
        self.base_runner.checks = bool(on)
        self.worker._append_log("checks %s" % ("ON" if on else "OFF (evaluation mode)"))
        return self.base_runner.checks

    def run_stack_info(self):
        return dict(root=str(self.root))

    def run(self, scenario, parameters, seed=None, run_length=None, warmup=None):
        self.worker.progress = dict(total=1, done=0)
        res = self.runner.run(scenario, parameters, seed=seed, run_length=run_length, warmup=warmup)
        # status is usually an Enum, but not always
        result = dict(status=getattr(res.status, "value", str(res.status)),
                      run_id=res.run_id,
                      parameters=dict(res.requested),
                      observed=dict(res.observed),
                      outputs=dict(res.outputs),
                      notes=list(res.notes))
        result["duration_s"] = res.duration_s
        result["run_length"] = res.run_length
        result["warmup"] = res.warmup
        result["cache_hit"] = any(str(s).startswith("cache hit") for s in res.notes)
        return result

    def study_sweep(self, scenario, base, axes, metrics, label="", run_length=None, repeats=1, seeds=None,
                    warmup=None):
        from sim_framework.explorer.study import run_sweep
        self.worker.progress = dict(total=(1 + math.prod(len(vals) for _, vals in axes)) * repeats,
                                    done=0)
        axes = [(name, list(vals)) for name, vals in axes]
        res = run_sweep(self.runner, self.store, scenario, base, axes, metrics,
                        label=label, log=self.worker._append_log, run_length=run_length,
                        warmup=warmup, repeats=repeats, seeds=seeds)
        return self._study_result(res)

    def study_compare(self, scenario, base, variants, metrics, label="", run_length=None,
                      repeats=1, seeds=None, warmup=None):
        from sim_framework.explorer.study import run_comparison
        self.worker.progress = dict(total=(1 + len(variants)) * repeats, done=0)
        variants = [(tag, dict(params)) for tag, params in variants]
        res = run_comparison(self.runner, self.store, scenario, base, variants, metrics,
                             label=label, log=self.worker._append_log, run_length=run_length,
                             warmup=warmup, repeats=repeats, seeds=seeds)
        return self._study_result(res)

    def _study_result(self, res):
        def to_records(df):  # DataFrame -> list of dicts, NaN -> None
            if df is None:
                return None
            return df.astype(object).where(df.notna(), None).to_dict("records")
        return dict(study_id=res["study_id"], folder=res["folder"],
                    table=to_records(res["table"]),
                    summary=to_records(res["summary"]),
                    restored=res["restored"],
                    cache=dict(hits=getattr(self.runner, "hits", None),
                               misses=getattr(self.runner, "misses", None)))

_REGISTRY = {}

def register_adapter(kind, factory):
    _REGISTRY[kind] = factory

def _madaster_factory(*, headless, control_mode, log=print, scenario=None):
    from sim_framework.adapters.madaster.adapter import MadasterPlatformAdapter
    client_options = dict(browser="own", login_timeout_s=900)
    return MadasterPlatformAdapter(baseline=scenario or None, log=log, client_options=client_options)

register_adapter("madaster", _madaster_factory)

def _traffic_factory(*, headless, control_mode, log=print, scenario=None):
    from sim_framework.adapters.traffic_sim_de import TrafficSimDeAdapter
    return TrafficSimDeAdapter(headless=headless)

def _netlogo_factory(*, headless, control_mode, log=print, scenario=None):
    from sim_framework.adapters import netlogo_web
    return netlogo_web.NetLogoWebAdapter(headless=headless)

def _enroads_factory(*, headless, control_mode, log=print, scenario=None):
    from sim_framework.adapters.enroads import EnRoadsAdapter
    return EnRoadsAdapter(headless=headless)

register_adapter("traffic_sim", _traffic_factory)
register_adapter("netlogo", _netlogo_factory)
register_adapter("enroads", _enroads_factory)
