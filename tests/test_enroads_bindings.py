"""En-ROADS slider matching (offline, no browser): every schema input is bound to the slider with its label
in its section, whatever order the page lists the sections in; a label that occurs twice without a section
in the schema, or a missing slider, stops start-up."""

from __future__ import annotations

import pytest
import yaml

from sim_framework.adapters.enroads.adapter import EnRoadsAdapter
from sim_framework.paths import DATA_DIR

SUPPLY = ["Coal", "Renewables", "Oil", "Nuclear", "Natural Gas", "New Zero-Carbon", "Bioenergy", "Carbon Price"]
REST = [("Population", "Growth"), ("Economic Growth", "Growth"),
        ("Nature-Based", "Carbon Dioxide Removal"), ("Technological", "Carbon Dioxide Removal"),
        ("Agricultural Emissions", "Other Sources of Greenhouse Gases"),
        ("Waste and Leakage", "Other Sources of Greenhouse Gases"),
        ("Deforestation", "Other Sources of Greenhouse Gases")]


def page(transport_first: bool) -> list[dict]:
    """The page's sliders in DOM order, with the two duplicated sections in either order."""
    transport = [("Energy Efficiency", "Transport"), ("Electrification", "Transport")]
    buildings = [("Energy Efficiency", "Buildings and Industry"), ("Electrification", "Buildings and Industry")]
    middle = transport + buildings if transport_first else buildings + transport
    rows = [(lab, "Energy Supply") for lab in SUPPLY] + middle + REST
    return [{"label": lab, "section": sec, "value": "0", "min": "0", "max": "100"} for lab, sec in rows]


def bindings(monkeypatch, live, schema_path=None):
    a = EnRoadsAdapter(headless=True, schema_path=schema_path)
    monkeypatch.setattr(a, "_read_live_sliders", lambda: live)
    return a._discover_bindings()


@pytest.mark.parametrize("transport_first", [True, False])
def test_duplicate_labels_are_matched_by_section(monkeypatch, transport_first) -> None:
    live = page(transport_first)
    b = bindings(monkeypatch, live)
    assert len(b) == 19
    for name, section in [("energy-efficiency-buildings", "Buildings and Industry"),
                          ("electrification-buildings", "Buildings and Industry"),
                          ("energy-efficiency-transport", "Transport"),
                          ("electrification-transport", "Transport")]:
        assert live[b[name].slider_index]["section"] == section, name
        assert b[name].section == section
    assert live[b["coal"].slider_index]["label"] == "Coal"


def schema_with(tmp_path, change) -> str:
    d = yaml.safe_load((DATA_DIR / "enroads" / "schema.yaml").read_text(encoding="utf-8"))
    change(d["parameters"])
    p = tmp_path / "schema.yaml"
    p.write_text(yaml.safe_dump(d, sort_keys=False), encoding="utf-8")
    return str(p)


def test_a_duplicate_label_without_section_is_refused(monkeypatch, tmp_path) -> None:
    def drop_section(params):
        next(p for p in params if p["name"] == "energy-efficiency-buildings")["label"] = "Energy Efficiency"
    with pytest.raises(RuntimeError, match="more than once"):
        bindings(monkeypatch, page(True), schema_with(tmp_path, drop_section))


def test_a_missing_slider_is_refused(monkeypatch) -> None:
    live = [s for s in page(True) if not (s["label"] == "Electrification" and s["section"] == "Transport")]
    with pytest.raises(RuntimeError, match="electrification-transport"):
        bindings(monkeypatch, live)
