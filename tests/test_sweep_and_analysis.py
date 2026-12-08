"""Pure-Python tests for sweep + heatmap pivoting. No browser needed."""

from __future__ import annotations

import pandas as pd
import pytest

from sim_framework.explorer import (
    ComparisonReport,
    ParameterGrid,
    SweepAxis,
)
from sim_framework.explorer.what_if import ComparisonRow
from sim_framework.analysis import pivot_metric, report_to_dataframe


def test_grid_shape_and_cell_count() -> None:
    grid = ParameterGrid(
        axes=[
            SweepAxis("IDM_v0", [60, 100, 140]),
            SweepAxis("IDM_T", [0.8, 1.6]),
        ],
    )
    assert grid.shape() == (3, 2)
    deltas = grid.to_deltas()
    assert len(deltas) == 6
    labels = {d.label for d in deltas}
    assert "IDM_v0=60|IDM_T=0.8" in labels
    assert "IDM_v0=140|IDM_T=1.6" in labels


def test_grid_rejects_3d() -> None:
    with pytest.raises(ValueError):
        ParameterGrid(
            axes=[
                SweepAxis("a", [1]),
                SweepAxis("b", [1]),
                SweepAxis("c", [1]),
            ]
        )


def test_report_to_dataframe_parses_axis_values() -> None:
    rows = [
        ComparisonRow(label="base", parameters={"IDM_v0": 100, "IDM_T": 1.2},
                      seed=None, status="OK",
                      outputs={"flow_veh_per_h": 1000.0}, run_id="a"),
        ComparisonRow(label="IDM_v0=120|IDM_T=1.6",
                      parameters={"IDM_v0": 120, "IDM_T": 1.6},
                      seed=None, status="OK",
                      outputs={"flow_veh_per_h": 1200.0}, run_id="b"),
    ]
    report = ComparisonReport(scenario="ring", base_label="base", rows=rows)
    df = report_to_dataframe(report, ["IDM_v0", "IDM_T"])
    assert set(df.columns) >= {"IDM_v0", "IDM_T", "flow_veh_per_h", "status"}
    assert df.loc[df["label"] == "IDM_v0=120|IDM_T=1.6", "IDM_v0"].iloc[0] == 120
    assert df.loc[df["label"] == "IDM_v0=120|IDM_T=1.6", "IDM_T"].iloc[0] == 1.6


def test_pivot_metric_shape() -> None:
    df = pd.DataFrame([
        {"IDM_v0": 60, "IDM_T": 0.8, "flow_veh_per_h": 500.0, "status": "OK",
         "label": "a"},
        {"IDM_v0": 60, "IDM_T": 1.6, "flow_veh_per_h": 400.0, "status": "OK",
         "label": "b"},
        {"IDM_v0": 120, "IDM_T": 0.8, "flow_veh_per_h": 900.0, "status": "OK",
         "label": "c"},
        {"IDM_v0": 120, "IDM_T": 1.6, "flow_veh_per_h": 700.0, "status": "OK",
         "label": "d"},
    ])
    piv = pivot_metric(df, axis_x="IDM_v0", axis_y="IDM_T",
                       metric="flow_veh_per_h")
    assert piv.shape == (2, 2)
    assert piv.loc[0.8, 60] == 500.0
    assert piv.loc[1.6, 120] == 700.0
