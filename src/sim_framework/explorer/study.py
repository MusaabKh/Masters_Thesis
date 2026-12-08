import contextlib
import math
import os

import pandas as pd

from .sweep import ParameterGrid, SweepAxis
from .what_if import ExperimentPlan, ParameterDelta, WhatIfExplorer, is_num
from ..analysis import pivot_metric, plot_heatmap
from ..analysis.labels import axis_title, wrap


def _numeric(d):
    return {k: v for k, v in d.items() if is_num(v)}


def _finish(runner, store, study_id, report, axis_names, metrics, log=print):
    folder = store.folder(study_id)
    means = report.mean_rows()
    frame = _frame(means, axis_names)
    delta_frame = pd.DataFrame(report.deltas_vs_base(metrics))
    # status/run_id/seed are already in frame
    delta_frame = delta_frame.drop(columns=["status", "run_id", "seed"], errors="ignore")
    table = frame[["label", "status", "run_id"] + axis_names].merge(delta_frame, on="label", how="left")
    table.to_csv(os.path.join(folder, "results.csv"), index=False, encoding="utf-8-sig")
    summary = None
    if len(report.rows) > len(means):  # repeats, so keep every run and a summary as well
        runs = _frame(report.rows, axis_names).assign(rep=[r.rep for r in report.rows])
        runs.to_csv(os.path.join(folder, "runs.csv"), index=False, encoding="utf-8-sig")
        summary = pd.DataFrame(report.summary(metrics))
        summary.to_csv(os.path.join(folder, "summary.csv"), index=False, encoding="utf-8-sig")

    rows = [{"label": m.label, "parameters": m.parameters, "status": m.status,
             "run_id": m.run_id, "outputs": _numeric(m.outputs)} for m in means]
    n_failed = sum(1 for r in report.rows if r.status != "OK")
    cache = {"hits": getattr(runner, "hits", None), "misses": getattr(runner, "misses", None)}
    store.update_study(study_id, rows=rows, status="done", failed=n_failed, cache=cache)
    restored = _restore_if_needed(runner, report.scenario, log)
    store.update_study(study_id, restored=restored)
    return dict(study_id=study_id, folder=folder, table=table, summary=summary, restored=restored)


@contextlib.contextmanager
def _failsafe(runner, store, study_id, scenario, log=print):
    try:
        yield
    except BaseException as e:
        try:
            restored = _restore_if_needed(runner, scenario, log)
        except BaseException as e2:
            restored = {"applicable": True, "ok": False, "error": repr(e2)[:300]}
            log("  study failed and the baseline restore failed too: %r" % (e2,))
        store.update_study(study_id, status="failed", error=repr(e)[:500], restored=restored)
        raise


def sweep_plots(folder, df, axis_names, metrics, labels=None, metric_labels=None, names=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels = labels or {}
    metric_labels = metric_labels or {}
    names = names or {}

    def tick(axis, val):
        plain = format(val, ".4g") if isinstance(val, float) else str(val)
        return names.get(axis, {}).get(str(val), plain)

    for metric in metrics:
        if metric not in df.columns or pd.to_numeric(df[metric], errors="coerce").dropna().empty:
            continue
        m_label = metric_labels.get(metric, metric)
        if len(axis_names) == 1:
            axis = axis_names[0]
            ok = df[df["status"] == "OK"]
            is_category = ok[axis].dtype.kind not in "if"
            if not is_category:
                ok = ok.sort_values(axis)
            xticks = [wrap(tick(axis, v), 14) for v in ok[axis]]
            fig, ax = plt.subplots(figsize=(max(1.2 * len(ok) + 1.5, 6.0), 4.2))
            if is_category:
                ax.bar(range(len(ok)), ok[metric])
                ax.set_xticks(range(len(ok)))
                ax.set_xticklabels(xticks, fontsize=9)
                ymin, ymax = ok[metric].min(), ok[metric].max()
                # 10% of the spread, or 1% of the value if all bars are equal, or 1 if they're all 0
                ypad = 0.1 * (ymax - ymin) or 0.01 * abs(ymax) or 1.0
                ax.set_ylim(ymin - ypad, ymax + ypad)
            else:
                ax.plot(ok[axis], ok[metric], marker="o")
            ax.set_xlabel(axis_title(labels.get(axis, axis)))
            ax.set_ylabel(axis_title(m_label, 30))
            ax.set_title(axis_title("%s vs %s" % (m_label, labels.get(axis, axis)), 50))
            ax.grid(alpha=0.3)
            fig.tight_layout()
            fig.savefig(os.path.join(folder, "line_%s.png" % metric), dpi=150)
            plt.close(fig)
        else:
            xaxis, yaxis = axis_names[0], axis_names[1]
            pivot = pivot_metric(df, xaxis, yaxis, metric)
            pivot = pivot.rename(columns={v: tick(xaxis, v) for v in pivot.columns},
                                 index={v: tick(yaxis, v) for v in pivot.index})
            fig = plot_heatmap(pivot, title=m_label, xlabel=labels.get(xaxis, xaxis),
                               ylabel=labels.get(yaxis, yaxis),
                               out_path=os.path.join(folder, "heatmap_%s.png" % metric))
            plt.close(fig)


def _frame(rows, axis_names):
    recs = []
    for r in rows:
        rec = {"label": r.label, "status": r.status, "seed": r.seed, "run_id": r.run_id}
        for name in axis_names:
            rec[name] = r.parameters.get(name)
        rec.update(r.outputs)
        recs.append(rec)
    return pd.DataFrame(recs)


def _restore_if_needed(runner, scenario, log=print):
    adpt = runner.adapter
    if "restorable" not in adpt.capabilities():
        return {"applicable": False}
    adpt.reset(scenario)
    adpt.step(0.)
    rec = adpt.baseline_outputs(scenario)
    if rec is None:
        log("  baseline restored (reset); no recorded baseline outputs to compare with")
        return {"applicable": True, "ok": True, "compared": 0, "mismatch": {}}
    cur = _numeric(adpt.extract_outputs())
    mismatched = baseline_mismatch(rec, cur)
    log("  baseline restored (reset); outputs == recorded baseline: %s" % (not mismatched))
    return {"applicable": True, "ok": not mismatched,
            "compared": sum(k in cur for k in rec), "mismatch": mismatched}


def baseline_mismatch(reference, outputs):
    out = {}
    for name, expected in reference.items():
        actual = outputs.get(name)
        if not is_num(actual):
            continue
        if not math.isclose(expected, actual, rel_tol=1e-9, abs_tol=6e-5):
            out[name] = (expected, actual)
    return out


def run_sweep(runner, store, scenario, base, axes, metrics, label="", log=print,
              run_length=None, repeats=1, seeds=None, warmup=None):
    grid = ParameterGrid(axes=[SweepAxis(name, list(values)) for name, values in axes])
    axis_names = [a.name for a in grid.axes]
    par_schema = runner.adapter.parameter_schema.for_scenario(scenario)
    c_names = choice_names(par_schema, axes)
    config = {"scenario": scenario, "base": dict(base), "axes": [(n, list(v)) for n, v in axes],
              "metrics": metrics, "run_length": run_length, "warmup": warmup, "repeats": repeats,
              "seeds": seeds, "choice_labels": c_names}
    study_id = store.new_study("sweep%dd" % len(axis_names), config, label)
    log("study %s: grid %s = %s cell(s) + base" % (study_id, grid.shape(), math.prod(grid.shape())))
    with _failsafe(runner, store, study_id, scenario, log):
        changes = grid.to_deltas(outer=grid.outer_axis(runner.adapter.change_cost))
        plan = ExperimentPlan(scenario, dict(base), changes, repeats, seeds, run_length, warmup)
        report = WhatIfExplorer(runner).run_plan(plan)
        res = _finish(runner, store, study_id, report, axis_names, metrics, log)

    df = _frame(report.mean_rows(), axis_names)
    df = df[df["label"] != WhatIfExplorer.BASE_LABEL]
    labels = {p.name: p.label or p.name for p in par_schema.parameters}
    setup = runner.adapter.setup_outputs
    plot_metrics = [m for m in metrics if m not in setup]  # setup outputs don't move in a sweep
    sweep_plots(res["folder"], df, axis_names, plot_metrics, labels, runner.adapter.metric_labels, c_names)
    return res


def run_comparison(runner, store, scenario, base, variants, metrics, label="",
                   log=print, run_length=None, repeats=1, seeds=None, warmup=None):
    changes = [ParameterDelta(name, dict(vals), "absolute") for name, vals in variants]
    spec = {"scenario": scenario, "base": dict(base), "variants": [(n, dict(vals)) for n, vals in variants],
            "metrics": metrics, "run_length": run_length, "warmup": warmup, "repeats": repeats,
            "seeds": seeds}
    study_id = store.new_study("compare", spec, label)
    log("study %s: base + %d variant(s)" % (study_id, len(changes)))
    with _failsafe(runner, store, study_id, scenario, log):
        plan = ExperimentPlan(scenario=scenario, base_parameters=dict(base), deltas=changes,
                              run_length=run_length, warmup=warmup, repeats=repeats, seeds=seeds)
        report = WhatIfExplorer(runner).run_plan(plan)
        touched = set()
        for _, vals in variants:
            touched.update(vals)
        return _finish(runner, store, study_id, report, sorted(touched), metrics, log)


def choice_names(schema, axes):
    out = {}
    for name, values in axes:
        par = schema.get(name) if name in schema.names() else None
        if par is not None and par.dtype == "enum":
            out[name] = {str(v): par.choice_name(v) for v in values}
    return out
