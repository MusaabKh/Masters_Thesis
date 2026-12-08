"""Pure-Python tests. No browser required.

Covers:
  - YAML schema loading for the traffic_sim_de adapter
  - Parameter dtype casting and bounds
  - Schema/bounds/runtime validators
  - What-if delta application and comparison report
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sim_framework.adapter.schema import ParameterSchema
from sim_framework.explorer.what_if import (
    ComparisonReport,
    ComparisonRow,
    ParameterDelta,
    WhatIfExplorer,
)
from sim_framework.validation import (
    ValidationError,
    validate_bounds,
    validate_runtime,
    validate_schema,
)

SCHEMA_PATH = (
    Path(__file__).resolve().parents[1]
    / "data/traffic_sim_de/schema.yaml"
)


@pytest.fixture
def schema() -> ParameterSchema:
    return ParameterSchema.from_yaml(SCHEMA_PATH)


def test_schema_loads_expected_parameters(schema: ParameterSchema) -> None:
    names = set(schema.names())
    assert {"IDM_v0", "IDM_T", "IDM_s0", "IDM_a", "IDM_b"} <= names
    assert {"density", "qIn", "fracTruck", "MOBIL_p", "MOBIL_bThr"} <= names


def test_defaults_are_within_bounds(schema: ParameterSchema) -> None:
    defaults = schema.defaults()
    rep = validate_bounds(schema, defaults)
    assert rep.ok, rep.errors


def test_every_traffic_scenario_has_a_valid_schema(schema: ParameterSchema) -> None:
    import yaml
    scenarios = [s["id"] for s in yaml.safe_load(open(SCHEMA_PATH.parent / "scenarios.yaml", encoding="utf-8"))]
    assert sorted(schema.scenarios) == sorted(scenarios)
    for sc in scenarios:
        s = schema.for_scenario(sc)
        assert {"IDM_v0", "IDM_T", "IDM_s0", "IDM_a", "IDM_b"} <= set(s.names())
        rep = validate_bounds(s, s.defaults())
        assert rep.ok, (sc, rep.errors)
        assert set(s.defaults()) == set(s.names()), sc            # a start value for every input


def test_for_scenario_narrows_inputs_defaults_and_bounds(schema: ParameterSchema) -> None:
    rb = schema.for_scenario("roundabout")
    assert "density" not in rb.names() and "MOBIL_p" not in rb.names()
    assert (rb.get("IDM_v0").default, rb.get("IDM_v0").maximum) == (50.0, 70.0)
    assert schema.for_scenario("ring").get("density").default == 30.0
    assert schema.for_scenario("not-a-scenario") is schema
    assert not validate_bounds(rb, {"IDM_v0": 100.0}).ok


def test_schema_rejects_unknown_parameter(schema: ParameterSchema) -> None:
    rep = validate_schema(schema, {"not_a_real_param": 1.0})
    assert not rep.ok
    assert any("Unknown parameter" in e for e in rep.errors)


def test_bounds_reject_out_of_range(schema: ParameterSchema) -> None:
    rep = validate_bounds(schema, {"IDM_v0": 1_000.0})
    assert not rep.ok


def test_runtime_tolerance(schema: ParameterSchema) -> None:
    requested = {"IDM_v0": 100.0}
    close = {"IDM_v0": 100.0 + 0.5 * schema.get("IDM_v0").tolerance}
    far = {"IDM_v0": 100.0 + 10.0}
    assert validate_runtime(schema, requested, close).ok
    assert not validate_runtime(schema, requested, far).ok


def test_runtime_missing_read_back_is_an_error_unless_unobservable() -> None:
    from sim_framework.adapter.schema import Parameter
    s = ParameterSchema(parameters=(Parameter(name="a", dtype="float"),
                                    Parameter(name="b", dtype="float", observable=False)))
    assert not validate_runtime(s, {"a": 1.0}, {}).ok
    assert not validate_runtime(s, {"a": 1.0}, {"a": None}).ok
    assert validate_runtime(s, {"a": 1.0, "b": 2.0}, {"a": 1.0}).ok


def test_bool_cast_reads_text_and_numbers() -> None:
    from sim_framework.adapter.schema import Parameter
    p = Parameter(name="flag", dtype="bool")
    for raw in (True, 1, "true", "True", "yes", "1", 1.0):
        assert p.cast(raw) is True
    for raw in (False, 0, "false", "FALSE", "no", "0", 0.0):
        assert p.cast(raw) is False
    for raw in ("maybe", 2, None, ""):
        with pytest.raises(ValueError):
            p.cast(raw)
    rep = validate_schema(ParameterSchema(parameters=(p,)), {"flag": "nope"})
    assert not rep.ok


def test_validation_report_raises() -> None:
    from sim_framework.validation.validators import ValidationReport
    r = ValidationReport(ok=False, errors=["bad"])
    with pytest.raises(ValidationError):
        r.raise_if_bad()


# What-if delta logic (no browser) --------------------------------------
def test_absolute_delta_overrides_base() -> None:
    base = {"IDM_v0": 100.0, "IDM_T": 1.2}
    delta = ParameterDelta("v0=120", {"IDM_v0": 120.0}, kind="absolute")
    out = WhatIfExplorer.apply_changes_in_param(base, delta)
    assert out == {"IDM_v0": 120.0, "IDM_T": 1.2}


def test_relative_delta_multiplies_base() -> None:
    base = {"IDM_v0": 100.0, "IDM_T": 1.2}
    delta = ParameterDelta("v0+20%", {"IDM_v0": 1.2}, kind="relative")
    out = WhatIfExplorer.apply_changes_in_param(base, delta)
    assert out["IDM_v0"] == pytest.approx(120.0)
    assert out["IDM_T"] == 1.2


def test_relative_delta_rejects_non_numeric() -> None:
    base = {"scenario": "ring"}
    delta = ParameterDelta("x2", {"scenario": 2.0}, kind="relative")
    with pytest.raises(ValueError):
        WhatIfExplorer.apply_changes_in_param(base, delta)


def test_comparison_report_computes_deltas() -> None:
    report = ComparisonReport(
        scenario="ring",
        base_label="base",
        rows=[
            ComparisonRow(
                label="base", parameters={}, seed=None, status="OK",
                outputs={"flow": 1000.0}, run_id="a",
            ),
            ComparisonRow(
                label="hi", parameters={}, seed=None, status="OK",
                outputs={"flow": 1100.0}, run_id="b",
            ),
        ],
    )
    rows = report.deltas_vs_base(["flow"])
    assert rows[0]["flow_abs"] == 0.0
    assert rows[1]["flow_abs"] == pytest.approx(100.0)
    assert rows[1]["flow_rel"] == pytest.approx(0.1)


def test_relative_delta_sign_follows_the_value_for_a_negative_base() -> None:
    rows = [ComparisonRow(label=l, parameters={}, seed=None, status="OK", outputs={"gwp": v}, run_id=l)
            for l, v in (("base", -200.0), ("up", -100.0), ("zero_base", 0.0))]
    out = ComparisonReport(scenario="s", base_label="base", rows=rows).deltas_vs_base(["gwp"])
    assert out[1]["gwp_rel"] == pytest.approx(0.5)      # -200 -> -100 is higher: positive


def test_relative_delta_is_nan_for_a_zero_base() -> None:
    rows = [ComparisonRow(label=l, parameters={}, seed=None, status="OK", outputs={"x": v}, run_id=l)
            for l, v in (("base", 0.0), ("up", 1.0))]
    out = ComparisonReport(scenario="s", base_label="base", rows=rows).deltas_vs_base(["x"])
    assert out[1]["x_rel"] != out[1]["x_rel"]           # NaN
