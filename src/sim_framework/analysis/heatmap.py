import numpy as np
import pandas as pd

from .labels import axis_title, wrap

_BASE_LABEL = "base"


def _coerce(raw):
    try:
        return float(raw) if ("." in raw or "e" in raw.lower()) else int(raw)
    except (TypeError, ValueError):
        return raw


def report_to_dataframe(report, axis_names):
    data = []
    for res in report.rows:
        d = {"label": res.label, "status": res.status, "seed": res.seed, "run_id": res.run_id}
        if res.label == _BASE_LABEL:
            # the base label has no axis=value parts, so use the parameters
            for name in axis_names:
                d[name] = res.parameters.get(name)
        else:
            vals = dict(x.split("=", 1) for x in res.label.split("|"))
            for name in axis_names:
                d[name] = _coerce(vals[name]) if vals.get(name) is not None else res.parameters.get(name)
        d.update(res.outputs)
        data.append(d)
    return pd.DataFrame(data)


def pivot_metric(df, axis_x, axis_y, metric):
    ok = df[df['status'] == 'OK'].copy()
    return ok.pivot_table(index=axis_y, columns=axis_x, values=metric, aggfunc="mean")


def _fmt_tick(val):
    if isinstance(val, float):
        return "%.3g" % val  # keeps the tick labels short
    return str(val)


def plot_heatmap(matrix, *, title, xlabel, ylabel, out_path=None):
    import matplotlib.pyplot as plt

    nx, ny = len(matrix.columns), len(matrix.index)
    xticks = [wrap(_fmt_tick(c), 14) for c in matrix.columns]
    yticks = [wrap(_fmt_tick(r), 18) for r in matrix.index]
    max_w = max([len(ln) for t in yticks for ln in t.split("\n")], default=0)
    max_h = max([t.count("\n") + 1 for t in xticks] + [1])

    # extra room for long tick labels
    fig, ax = plt.subplots(figsize=(1.3 * nx + 2.5 + 0.06 * max_w, ny + 2.0 + 0.15 * max_h))
    img = ax.imshow(matrix.values, cmap="viridis", aspect="auto", origin="lower")
    ax.set_xticks(range(nx))
    ax.set_xticklabels(xticks, fontsize=9)
    ax.set_yticks(range(ny))
    ax.set_yticklabels(yticks, fontsize=9)
    ax.set_xlabel(axis_title(xlabel))
    ax.set_ylabel(axis_title(ylabel, 30))
    ax.set_title(axis_title(title))
    fig.colorbar(img, ax=ax, shrink=0.85)
    lo, hi = float(np.nanmin(matrix.values)), float(np.nanmax(matrix.values))
    middle = .5 * (lo + hi) if hi > lo else lo
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            v = matrix.values[i, j]
            if not np.isnan(v):
                ax.text(j, i, "%.1f" % v, ha="center", va="center", fontsize=9,
                        color='white' if v < middle else 'black')
    fig.tight_layout()
    if out_path is not None:
        fig.savefig(out_path, dpi=150, bbox_inches='tight')
    return fig
