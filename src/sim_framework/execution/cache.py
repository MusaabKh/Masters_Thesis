import os
import json
import hashlib

from .. import __version__ as FRAMEWORK_VERSION
from ..provenance import RunRecord
from .runner import RunResult, RunStatus


def _key(payload):
    s = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(s.encode()).hexdigest()


class CachedRunner:

    def __init__(self, runner, cache):
        self.runner = runner
        self.cache = cache
        self.adapter = runner.adapter
        self.hits = 0
        self.misses = 0

        # only worth caching if the simulator gives the same answer every time
        if 'deterministic' not in self.adapter.capabilities():
            raise ValueError("not caching %s, its runs aren't deterministic" % self.adapter.name)

    def _typed(self, scenario, parameters):
        sch = self.adapter.parameter_schema.for_scenario(scenario)
        return sch.cast_all({**sch.defaults(), **dict(parameters)})

    def key_for(self, scenario, parameters, run_length=None, warmup=None):
        d = {'adapter': self.adapter.name,
             'version': self.adapter.version,
             'context': self.adapter.cache_context(),
             'scenario': scenario,
             'parameters': self._typed(scenario, parameters)}
        if self.adapter.time_unit is not None:
            d['warmup'], d['run_length'] = self.runner.clock(run_length, warmup)
        return _key(d)

    def run(self, scenario, parameters, *, seed=None, run_length=None, warmup=None):
        if not getattr(self.runner, 'checks', True):
            # checks off, so a cached result can't be trusted either way
            return self.runner.run(scenario, parameters, seed=seed, run_length=run_length, warmup=warmup)
        key = self.key_for(scenario, parameters, run_length, warmup)
        previous = self.cache.get(key)
        if previous is not None:
            self.hits += 1
            return self._from_cache(previous, scenario, parameters, seed, run_length, warmup)
        self.misses += 1
        result = self.runner.run(scenario, parameters, seed=seed, run_length=run_length, warmup=warmup)
        if result.status == RunStatus.OK:
            finished = self.runner.store.utctimenow()
            self.cache.put(key, {'run_id': result.run_id, 'scenario': scenario, 'parameters': dict(parameters),
                                 'observed': result.observed, 'outputs': result.outputs,
                                 'run_length': result.run_length, 'run_info': result.run_info,
                                 'finished_at': finished})
        return result

    def _from_cache(self, prev, scenario, parameters, seed, run_length, warmup):
        now = self.runner.store.utctimenow()
        warmup, length = self.runner.clock(run_length, warmup)
        run_id = self.runner.store.new_run_id()
        original_run = prev['run_id']
        note = 'cache hit (run %s, %s)' % (original_run, prev.get('finished_at', ''))
        params = self._typed(scenario, parameters)
        # start and finish are the same, a hit takes no time
        record = RunRecord(run_id, self.adapter.name, self.adapter.version, scenario, seed, now, now, 0.0,
                           params, prev.get('observed', {}), prev['outputs'], RunStatus.OK.value,
                           [note], prev.get('run_length', length), warmup)
        record.run_info = prev.get('run_info', {})
        record.framework_version = FRAMEWORK_VERSION
        record.cache_hit = True
        record.source_run_id = original_run
        self.runner.store.append(record)
        return RunResult(RunStatus.OK, run_id, params, record.observed_parameters, record.outputs,
                         record.notes, 0.0, record.run_length, record.run_info, record.warmup)


class ResultCache:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self._mem = {}
        if os.path.exists(path):
            for line in open(path, encoding='utf-8'):
                if line.strip():
                    j = json.loads(line)
                    self._mem[j['key']] = j

    def get(self, key):
        return self._mem.get(key)

    def put(self, key, entry):
        d = {'key': key, **entry}
        self._mem[key] = d
        s = json.dumps(d, ensure_ascii=False, default=str)
        with open(self.path, 'a', encoding='utf-8') as f:
            f.write(s + '\n')
