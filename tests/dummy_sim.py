"""A tiny in-process simulator for offline tests of the generic UI panel and worker (no browser).

It behaves like the browser cases: a clock (step advances time; runs last `default_run_length` = 2
simulated seconds unless the run length is given), parameters bound to "controls", a nested monitors
dict among the outputs, and no restore capability.
y = 2·x + 3·n (+10 if mode == "fast"), z = x · n; t counts simulated seconds.
"""

from __future__ import annotations

from typing import Any, Mapping

from sim_framework.adapter.base import ScenarioRef, SimulatorAdapter
from sim_framework.adapter.schema import Parameter, ParameterSchema

SCHEMA = ParameterSchema(parameters=[
    Parameter(name="x", dtype="float", default=1.0, minimum=0.0, maximum=10.0, tolerance=1e-6, label="X value"),
    Parameter(name="n", dtype="int", default=2, minimum=1, maximum=5, tolerance=0.5, label="N count"),
    Parameter(name="mode", dtype="enum", default="slow", choices=("slow", "fast"), label="Mode"),
])


class DummySim(SimulatorAdapter):
    name = "dummy-sim"
    version = "1"
    time_unit = "sim_s"
    default_run_length = 2.0

    def __init__(self):
        self.values = SCHEMA.defaults()
        self.t = 0.0
        self.opened = False

    def open(self) -> None:
        self.opened = True

    def close(self) -> None:
        self.opened = False

    @property
    def parameter_schema(self) -> ParameterSchema:
        return SCHEMA

    def scenarios(self) -> list[ScenarioRef]:
        return [ScenarioRef(id="s1", description="dummy scenario")]

    def reset(self, scenario: str, *, seed: int | None = None) -> None:
        self.values = SCHEMA.defaults()
        self.t = 0.0

    def apply_parameters(self, values: Mapping[str, Any]) -> None:
        self.values.update(SCHEMA.cast_all({**self.values, **dict(values)}))

    def verify_applied(self, values: Mapping[str, Any]) -> dict[str, Any]:
        return {k: self.values.get(k) for k in values}

    def step(self, duration_s: float) -> None:
        self.t += float(duration_s)

    def extract_outputs(self) -> dict[str, Any]:
        v = self.values
        y = 2 * v["x"] + 3 * v["n"] + (10 if v["mode"] == "fast" else 0)
        return {"y": float(y), "z": float(v["x"] * v["n"]), "monitors": {"t": self.t}}

    def capabilities(self) -> set[str]:
        return {"deterministic"}


class NoisyDummySim(DummySim):
    """Not deterministic: y gets + seed (the seed stands in for run-to-run noise; unseeded = + 0).
    Records the seeds its resets got."""

    def __init__(self):
        super().__init__()
        self.seed = 0
        self.seeds: list[int | None] = []

    def capabilities(self) -> set[str]:
        return set()

    def reset(self, scenario: str, *, seed: int | None = None) -> None:
        super().reset(scenario, seed=seed)
        self.seed = seed or 0
        self.seeds.append(seed)

    def extract_outputs(self) -> dict[str, Any]:
        out = super().extract_outputs()
        out["y"] += self.seed
        return out
