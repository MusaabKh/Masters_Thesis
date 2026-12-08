import math
from dataclasses import dataclass, field

from scipy.stats import t as student_t


@dataclass
class ExperimentPlan:
    scenario: str
    base_parameters: dict
    deltas: list = field(default_factory=list)
    repeats: int = 1
    seeds: list = None  # missing seeds (fewer than repeats) mean seed=None
    run_length: float = None
    warmup: float = None  # discarded before run_length; None = the runner's default


@dataclass(frozen=True)
class ParameterDelta:
    label: str
    changes: dict
    kind: str = 'absolute'  # or 'relative'


def t975(df):  # two-sided 95 % interval
    return float(student_t.ppf(0.975, df))


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


@dataclass
class ComparisonRow:
    label: str
    parameters: dict
    seed: int
    status: str
    outputs: dict
    run_id: str
    rep: int = 0


@dataclass
class ComparisonReport:
    scenario: str
    base_label: str
    rows: list

    def mean_rows(self):
        out = []
        for label in dict.fromkeys(r.label for r in self.rows):  # keeps first-seen order
            rows = [r for r in self.rows if r.label == label]
            ok = [r for r in rows if r.status == 'OK']
            if len(rows) == 1 or not ok:
                out.append(rows[0])
                continue
            r0 = ok[0]
            outputs = dict(r0.outputs)
            for name in outputs:
                vals = [r.outputs.get(name) for r in ok]
                if all(_number(v) for v in vals):
                    outputs[name] = sum(vals) / len(vals)
            out.append(ComparisonRow(label, r0.parameters, None, 'OK', outputs, r0.run_id))
        return out

    def summary(self, metrics):
        rows = []
        for label in dict.fromkeys(r.label for r in self.rows):
            oks = [r for r in self.rows if r.label == label and r.status == 'OK']
            for name in metrics:
                values = [r.outputs.get(name) for r in oks if _number(r.outputs.get(name))]
                n = len(values)
                if n == 0:
                    continue
                mean = sum(values) / n
                r = dict(label=label, metric=name, n=n, mean=mean, sd=None, ci95_low=None, ci95_high=None)
                if n > 1:  # no spread from a single rep
                    sd = (sum((v - mean) ** 2 for v in values) / (n - 1)) ** 0.5
                    half = t975(n - 1) * sd / n ** 0.5
                    r.update(sd=sd, ci95_low=mean - half, ci95_high=mean + half)
                rows.append(r)
        return rows

    def deltas_vs_base(self, metrics):
        rows = self.mean_rows()  # one averaged row per configuration
        base_values = {}
        for r in rows:
            if r.label == self.base_label:
                base_values = r.outputs
                break
        results = []
        for r in rows:
            result = dict(label=r.label, seed=r.seed, status=r.status, run_id=r.run_id)
            for name in metrics:
                result[name] = v = r.outputs.get(name)
                base = base_values.get(name)
                if isinstance(base, (int, float)) and isinstance(v, (int, float)):
                    result['%s_abs' % name] = v - base
                    result['%s_rel' % name] = (v - base) / abs(base) if base else float('nan')
            results.append(result)
        return results


class WhatIfExplorer:
    BASE_LABEL = 'base'

    def __init__(self, runner):
        self.runner = runner

    def run_plan(self, plan):
        rows = self._run_config(plan, plan.base_parameters, self.BASE_LABEL)
        for delta in plan.deltas:
            modified = self.apply_changes_in_param(plan.base_parameters, delta)
            rows += self._run_config(plan, modified, delta.label)
        return ComparisonReport(plan.scenario, self.BASE_LABEL, rows)

    def _run_config(self, plan, params, label):
        rows = []
        for rep in range(plan.repeats):
            seed = plan.seeds[rep] if plan.seeds is not None and rep < len(plan.seeds) else None
            result = self.runner.run(plan.scenario, params, seed=seed, run_length=plan.run_length,
                                         warmup=plan.warmup)
            rows.append(ComparisonRow(label, dict(params), seed, result.status.value, result.outputs,
                                      result.run_id, rep))
        return rows

    @staticmethod
    def apply_changes_in_param(base, delta):
        new_params = dict(base)
        for name, value in delta.changes.items():
            if delta.kind == 'absolute':
                new_params[name] = value
            elif delta.kind == 'relative':
                if not isinstance(base.get(name), (int, float)):
                    raise ValueError("can't do a relative change on %r, it's not a number" % (name,))
                new_params[name] = base[name] * float(value)
            else:
                raise ValueError('delta kind %r?' % (delta.kind,))
        return new_params


def _number(v):
    return is_num(v) and not (isinstance(v, float) and math.isnan(v))
