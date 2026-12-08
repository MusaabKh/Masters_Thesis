"""Unit tests for sim_framework.analysis.insight (pure pandas, no simulator)."""

import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sim_framework.analysis import insight  # noqa: E402


def _table():
    # base: a = 1, b = "p"; outputs y = 10 * a (+5 if b == "q"), flat = 3, neg = -100 * a
    rows = [{"label": "base", "status": "OK", "a": 1.0, "b": "p", "y": 10.0, "flat": 3.0, "neg": -100.0}]
    for a in (1.0, 2.0, 3.0):
        for b in ("p", "q"):
            rows.append({"label": f"a={a}|b={b}", "status": "OK", "a": a, "b": b,
                         "y": 10 * a + (5 if b == "q" else 0), "flat": 3.0, "neg": -100.0 * a})
    rows.append({"label": "broken", "status": "FAILED_APPLY", "a": 9.0, "b": "p", "y": None, "flat": None,
                 "neg": None})
    t = pd.DataFrame(rows)
    t["y_abs"] = t["y"] - 10.0          # delta columns must not count as outputs
    return t


def test_output_columns_and_split():
    t = _table()
    assert insight.output_columns(t, exclude=["a"]) == ["y", "flat", "neg"]
    base, rest = insight.split_base(t)
    assert base["y"] == 10.0 and len(rest) == 6 and "broken" not in set(rest["label"])


def test_pct_change_sign_follows_the_value_not_the_base():
    assert insight.pct_change(15, 10) == 50.0
    assert insight.pct_change(-50, -100) == 50.0          # higher (less negative) = positive
    assert insight.pct_change(-150, -100) == -50.0
    assert insight.pct_change(1, 0) is None and insight.pct_change(None, 1) is None
    assert insight.pct_change(float("nan"), 1) is None


def test_pct_table_and_changing():
    t = _table()
    base, rest = insight.split_base(t)
    pct = insight.pct_table(rest, base, ["y", "flat", "neg"])
    assert list(pct.columns) == ["y", "flat", "neg"] and pct.index.equals(rest.index)
    assert insight.changing(pct) == ["y", "neg"]           # flat never moves
    assert math.isclose(pct.loc[rest.index[-1], "y"], 250.0)   # a = 3, q: 35 vs 10


def test_crossings():
    assert insight.crossings([0, 1, 2], [0, 10, 20], 15) == [1.5]
    assert insight.crossings([2, 0, 1], [20, 0, 10], 15) == [1.5]       # order by x first
    assert insight.crossings([0, 1, 2], [0, 10, 0], 5) == [0.5, 1.5]
    assert insight.crossings([0, 1, 2], [0, 5, 10], 5) == [1.0]          # a point on the target counts once
    assert insight.crossings([0, 1], [0, 1], 5) == []


def test_waterfall_interaction():
    wf = insight.waterfall(100.0, [("A", 90.0), ("B", 105.0)], 95.0)
    assert wf["steps"] == [("A", -10.0), ("B", 5.0)] and wf["interaction"] == 0.0 and wf["combined"] == 95.0
    wf = insight.waterfall(100.0, [("A", 90.0), ("B", 105.0)], 80.0)
    assert wf["interaction"] == -15.0


def test_interaction_is_material_relative_to_the_effects():
    # large base, small effects: an interaction of 2 on effects of 10 matters (the old rule, 0.5 % of the
    # base = 50, hid it)
    wf = insight.waterfall(10_000.0, [("A", 10_010.0), ("B", 10_008.0)], 10_020.0)
    assert wf["interaction"] == 2.0 and insight.interaction_is_material(wf)
    # an interaction of 0.2 on effects of 10 is below 5 % of the largest effect
    assert not insight.interaction_is_material(insight.waterfall(10.0, [("A", 20.0), ("B", 15.0)], 25.2))
    # nothing moved, only rounding noise
    assert not insight.interaction_is_material(insight.waterfall(5.0, [("A", 5.0)], 5.0 + 1e-12))


def test_grid_waterfall():
    t = _table()
    base, cells = insight.split_base(t)
    wf = insight.grid_waterfall(cells, "a", "b", base, 3.0, "q", "y")
    assert wf["steps"] == [("a", 20.0), ("b", 5.0)] and wf["interaction"] == 0.0     # y is additive
    assert insight.grid_waterfall(cells, "a", "b", base, 1.0, "q", "y") is None        # base X: one change only
    assert insight.grid_waterfall(cells, "a", "b", base, 9.0, "q", "y") is None        # no such cell
