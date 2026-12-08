import math
import pandas as pd

META = {"label", "status", "run_id", "seed", "_error"}
BASE = "base"


def output_columns(table, exclude=()):
    skip = META | set(exclude)
    return [c for c in table.columns
            if c not in skip and not c.endswith(("_abs", "_rel")) and table[c].dtype.kind in "if"]


def split_base(table):
    base_rows, rest = table.iloc[0:0], table
    if "label" in table.columns:
        base_rows = table[table["label"] == BASE]
        rest = table[table["label"] != BASE]
    if "status" in rest.columns:  # no status column, every row counts as OK
        rest = rest[rest["status"] == "OK"]
    base = base_rows.iloc[0] if len(base_rows) else None
    return base, rest


def pct_change(value, base):
    try:
        v, b = float(value), float(base)
    except (TypeError, ValueError):
        return None
    if b == 0 or math.isnan(v) or math.isnan(b):
        return None
    return (v - b) / abs(b) * 100.0


def pct_table(rows, base, outputs):
    data = {m: [pct_change(v, base.get(m)) for v in rows[m]] for m in outputs}
    return pd.DataFrame(data, index=rows.index, dtype=float)


def changing(pct, tol=1e-6):
    return [c for c in pct.columns if (pct[c].abs() > tol).any()]


def interaction_is_material(wf, share=0.05):
    sizes = [abs(s[1]) for s in wf["steps"]]
    sizes.append(abs(wf["combined"] - wf["base"]))
    # floor, so rounding noise on a tiny run doesn't count as an interaction
    floor = 1e-9 * max(abs(wf["base"]), 1.0)
    return abs(wf["interaction"]) > max(share * max(sizes), floor)


def crossings(xs, ys, target):
    pts = [(float(x), float(y)) for x, y in zip(xs, ys)
           if not (y is None or (isinstance(y, float) and math.isnan(y)))]
    pts.sort()
    hits = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if y0 == target:
            hits.append(x0)
        elif (y0 - target) * (y1 - target) < 0:
            # straight line between the two points
            hits.append(x0 + (target - y0) * (x1 - x0) / (y1 - y0))
    if pts and pts[-1][1] == target:
        hits.append(pts[-1][0])
    return hits


def waterfall(base, singles, combined):
    # singles has to cover every factor, once each
    steps = [(label, float(val) - float(base)) for label, val in singles]
    rest = float(combined) - float(base) - sum(d for _, d in steps)
    return {"base": float(base), "steps": steps, "interaction": rest, "combined": float(combined)}


def grid_waterfall(cells, px, py, base, x, y, metric):
    base_x, base_y = base.get(px), base.get(py)

    def cell_value(cx, cy):
        rows = cells[(cells[px] == cx) & (cells[py] == cy)]
        if len(rows) == 0:
            return None
        return float(rows.iloc[0][metric])  # duplicates: take the first

    if x == base_x or y == base_y:  # on the base row/column, nothing to split
        return None
    along_x = cell_value(x, base_y)  # only x changed
    along_y = cell_value(base_x, y)  # only y changed
    corner = cell_value(x, y)  # both
    if None in (along_x, along_y, corner) or base.get(metric) is None:
        return None
    return waterfall(float(base[metric]), [(px, along_x), (py, along_y)], corner)
