"""The prompts for the language-model explanations: values travel with their meaning."""
from insights.prompts import load_prompt, render_comparison_context, render_single_scenario_context
from sim_framework.adapter.schema import Parameter, ParameterSchema

SCHEMA = ParameterSchema(parameters=[
    Parameter(name="natural-gas", dtype="int", unit="% change from baseline", default=-30,
              label="Natural Gas", description="Tax or subsidy on natural gas."),
    Parameter(name="swap__eps", dtype="enum", default="baseline", choices=("baseline", "cellulose"),
              label="Insulation: product", choice_labels={"cellulose": "Cellulose fibre"}),
    Parameter(name="life", dtype="int", unit="a", default=50, label="CLT lifespan"),
])
A = {"name": "base", "params": {"natural-gas": -30, "swap__eps": "baseline", "life": 50},
     "outputs": {"temp_c": 3.1, "mass_t": 13124.329240414529, "n_lanes": 3, "src": "x"},
     "metadata": {"run_length": 0.0, "time_unit": None, "scenario": "default", "run_id": "a1"}}
B = {"name": "alt", "params": {"natural-gas": 200, "swap__eps": "cellulose", "life": 50},
     "outputs": {"temp_c": 2.8, "mass_t": 13151.66, "n_lanes": 3, "src": "x"},
     "metadata": {"run_length": 0.0, "time_unit": None, "scenario": "default", "run_id": "b2"}}
LABELS = {"temp_c": "2100 Temperature increase (°C)", "mass_t": "Mass (t)"}


def _ctx():
    return render_comparison_context(A, B, simulator_name="X", schema=SCHEMA,
                                     metric_labels=LABELS, hidden_outputs={"n_lanes"})


def test_changes_carry_label_unit_and_meaning():
    block = _ctx()["param_changes_block"]
    assert "Natural Gas [% change from baseline]: -30 → 200  (change +230)" in block
    assert "Meaning: Tax or subsidy on natural gas." in block
    assert "CLT lifespan" not in block                      # unchanged inputs are not listed


def test_non_numeric_change_is_listed():
    assert "Insulation: product: Baseline → Cellulose fibre" in _ctx()["param_changes_block"]
    # the raw v1 block lists it too (it used to drop every non-numeric change)
    assert "swap__eps: baseline → cellulose" in _ctx()["param_deltas_block"]


def test_outputs_labelled_plain_numbers_setup_hidden():
    block = _ctx()["output_changes_block"]
    assert "2100 Temperature increase (°C): 3.1 → 2.8  (change -0.3, -9.7 %)" in block
    assert "Mass (t): 13,124.3 → 13,151.7" in block and "e+" not in block
    assert "n_lanes" not in block and "src" not in block


def test_comparability_ignores_bookkeeping():
    block = _ctx()["run_comparability_block"]
    assert block.startswith("Both results were measured under the same conditions")
    assert "run_id" not in block and "clock: none" in block


def test_v2_prompts_fill_every_placeholder():
    _, user = load_prompt("scenario_compare_v2").render(_ctx())
    assert "{" not in user
    single = render_single_scenario_context(B, simulator_name="X", schema=SCHEMA, metric_labels=LABELS,
                                            hidden_outputs={"n_lanes"})
    assert "Natural Gas [% change from baseline]: -30 → 200" in single["changed_from_defaults_block"]
    _, user = load_prompt("scenario_interpret_v2").render(single)
    assert "{" not in user
