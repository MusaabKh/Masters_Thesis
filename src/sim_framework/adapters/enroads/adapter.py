from dataclasses import dataclass
import time
from typing import Any, Mapping
import yaml
from pathlib import Path

from playwright.sync_api import Page
import re

from ...adapter.base import ScenarioRef, SimulatorAdapter
from ...adapter.schema import ParameterSchema
from .._playwright import PlaywrightPage
from ...paths import DATA_DIR


_URL = "https://en-roads.climateinteractive.org/scenario.html"

SCENARIOS: dict[str, ScenarioRef] = {
    s["id"]: ScenarioRef(id=s["id"], description=s["description"])
    for s in yaml.safe_load(open(DATA_DIR / "enroads" / "scenarios.yaml", encoding="utf-8"))
}

METRIC_LABELS: dict[str, str] = {
    "temp_2100_c":    "2100 Temperature increase (°C)",
    'temp_2100_f':    "2100 Temperature increase (°F)",
    "metric_source":  "Metric source",
}


@dataclass(frozen=True)
class _SliderBinding:
    label: str
    slider_index: int
    minimum: float;
    maximum: float
    section: str = ""   # the page section the slider sits in, e.g. "Transport"


def _norm_section(text):
    # "Buildings & Industry" and "Buildings and Industry" are the same section
    return re.sub(r"\s+", " ", text.replace("&", "and")).strip().lower()

class EnRoadsAdapter(PlaywrightPage, SimulatorAdapter):
    name= "en-roads.climateinteractive.org"
    version = "0.3.0"  # 0.3.0: duplicate labels matched by section, not by order
    _context_args = {"viewport": {"width": 1600, "height": 1000}}

    def __init__(
        self,
        headless = True,
        schema_path=None,
    ):
        self.headless = headless
        # En-ROADS has one way in: the GUI.
        self._schema_path = (
            Path(schema_path)
            if schema_path
            else DATA_DIR / "enroads" / "schema.yaml"
        )
        self._schema: ParameterSchema | None = None
        self._pw = None
        self._browser = None
        # probaly fine
        self._context = None
        self._page: Page | None = None
        self._current_scenario: str | None = None
        self._start_values: list[Any] | None = None
        self._model_version: str | None = None  # as the page shows it, e.g. "v26.11"
        # Each schema parameter maps to a label-prefix we hunt for in the DOM and a disambiguation
        self._bindings: dict[str, _SliderBinding] = {}

    @property
    def parameter_schema(self) -> ParameterSchema:
        if self._schema is None:
            self._schema = ParameterSchema.from_yaml(self._schema_path)
        return self._schema

    def scenarios(self):
        return list(SCENARIOS.values())

    @property
    def metric_labels(self) -> dict[str, str]:
        return dict(METRIC_LABELS)

    def capabilities(self):
        return {"headless", "gui_pathway", "continuous", "deterministic"}

    def cache_context(self):
        return {"model_version": self._model_version}

    def run_info(self):
        return {"url": _URL, "model_version": self._model_version,"browser": self._browser.version,
                "headless": self.headless}

    def reset(self, scenario, *, seed=None):
        if scenario not in SCENARIOS:
            raise ValueError(f"no En-ROADS scenario {scenario!r}, pick one of {sorted(SCENARIOS)}")
        if (scenario == self._current_scenario and self._native_reset()):
            return
        self._open_scenario(scenario)

    def _native_reset(self):
        page = self._require_page()
        try:
            page.locator("li.top-menu", has_text="Simulation").first.locator("> div").first.click(timeout=3_000)
            page.locator("#menu-cmd-reset-all").click(timeout=3_000)
        except Exception:
            return False
        for _ in range(25):
            page.wait_for_timeout(200)
            if [s["value"] for s in self._read_live_sliders()] == self._start_values:
                return True
        return False


    def _open_scenario(self, scenario):
        dbg = 0
        page = self._require_page()
        page.goto(_URL, wait_until="networkidle", timeout=60_000)
        self._dismiss_welcome()
        page.wait_for_function(
            "document.querySelectorAll('div.slider-handle.min-slider-handle:not(.hide)').length >= 5",
            timeout=30_000,
        )
        page.wait_for_selector(".primary-temp-value", timeout=20_000)

        self._bindings = self._discover_bindings()
        if not self._bindings:
            raise RuntimeError("page is up but found zero sliders")
        self._start_values = [live_slider["value"] for live_slider in self._read_live_sliders()]
        version = re.search(r"\bv\d+\.\d+\b", page.evaluate("() => document.body.innerText"))
        self._model_version = version.group(0) if version else None
        self._current_scenario = scenario

    def apply_parameters(self, values):
        if not self._bindings:
            raise RuntimeError('no sliders yet, reset() first')
        for name, traget in values.items():
            binding= self._bindings.get(name)
            if(binding is None):
                raise ValueError(f"nothing bound to {name!r} on En-ROADS; bound are {sorted(self._bindings)}")
            if self._read_slider_value(binding.slider_index) == max(binding.minimum, min(binding.maximum, float(traget))):
                continue
            self._set_slider(binding, float(traget))

    def verify_applied(self, values: Mapping[str, Any]) -> dict[str, Any]:
        out: dict[str, Any]={}
        live = self._read_live_sliders()
        for nm in values:
            binding = self._bindings.get(nm)
            if binding is None or binding.slider_index>= len(live):
                out[nm] = None
                continue
            out[nm] = _as_number(live[binding.slider_index]["value"])
        return out

    def step(self, duration_s):
        _ = duration_s
        if (not self.checks):
            return
        page = self._require_page()
        last, same = None, 0
        deadline = time.monotonic() + 15.
        while time.monotonic() < deadline:
            val = page.evaluate("() => { const e = document.querySelector('.primary-temp-value');"
                                  ' return e ? e.textContent.trim() : null; }')
            same = same + 1 if val is not None and val == last else 0
            if same >= 2:
                return
            last = val
            page.wait_for_timeout(250)
        raise TimeoutError(f"temperature kept changing for 15 s, last read {last!r}")

    def extract_outputs(self):
        page = self._require_page()
        # fixme later if needed
        js = """() => {
            const q = sel => {
                const el = document.querySelector(sel);
                return el ? (el.textContent || '').trim() : null;
            };
            return {
                primary: q('.primary-temp-value'),
                secondary: q('.secondary-temp-value'),
            };
        }"""
        res = page.evaluate(js)
        dctOut: dict[str, Any] = {'metric_source': "en-roads-headline"}
        dctOut["temp_2100_c"] = _as_number(res['primary'])
        dctOut["temp_2100_f"] = _as_number(res["secondary"])
        dctOut['temp_2100_c_text'] = res['primary']
        dctOut['temp_2100_f_text'] = res['secondary']
        return dctOut

    def _dismiss_welcome(self):
        page = self._require_page();
        try:
            page.get_by_text("Get Started", exact = True).first.click(
                timeout=3_000
            )
            page.wait_for_timeout(1_000)
            return {"ok": True, "dismissed": True}
        except Exception:
            return {"ok": True, "dismissed": False}

    def _read_live_sliders(self):
        page = self._require_page()
        return page.evaluate(
            """() => {
                const out = [];
                const handles = document.querySelectorAll(
                    'div.slider-handle.min-slider-handle:not(.hide)'
                );
                for (const h of handles) {
                    let container = h;
                    for (let i = 0; i < 10 && container; i++) {
                        if (container.classList
                            && container.classList.contains('slider-container')) break;
                        container = container.parentElement;
                    }
                    let label = '';
                    if (container) {
                        for (const kid of container.children) {
                            if (!kid.classList.contains('slider-content')
                                && kid.textContent) {
                                label = kid.textContent.trim();
                                break;
                            }
                        }
                        if (!label) {
                            label = container.textContent
                                .replace(/\\s+/g, ' ').trim()
                                .split(/\\s{2,}/)[0];
                        }
                    }
                    const sec = h.closest('.section-container');
                    const title = sec ? sec.querySelector('.section-title') : null;
                    out.push({
                        label,
                        section: title ? title.textContent.trim() : '',
                        value: h.getAttribute('aria-valuenow'),
                        min: h.getAttribute('aria-valuemin'),
                        max: h.getAttribute('aria-valuemax'),
                    });
                }
                return out;
            }"""
        )

    def _discover_bindings(self):
        # Match each schema parameter to a live slider by its label and, where the label is in the
        # page twice ("Energy Efficiency", "Electrification": Transport and Buildings & Industry),
        # by the section named in brackets in the schema label. Never by order on the page.
        live = self._read_live_sliders()
        schema = self.parameter_schema

        _split = re.compile(r"^(.*?)\s*\((.*)\)\s*$")

        out: dict[str, _SliderBinding] = {}
        lstMissing: list[str] = []
        lstAmbiguous: list[str] = []

        for parameter in schema.parameters:
            label, section = (parameter.label or parameter.name), None
            m = _split.match(label)
            if m:
                label, section = m.group(1).strip(), m.group(2).strip()
            slots = [i for i, s in enumerate(live) if s["label"] == label
                     and (section is None or _norm_section(s.get("section", "")) == _norm_section(section))]
            if not slots:
                lstMissing.append(parameter.name)
                continue
            if len(slots) > 1:
                lstAmbiguous.append("{} ({!r} in {})".format(parameter.name, label, [live[i].get("section") for i in slots]))
                continue
            live_slot = live[slots[0]]
            out[parameter.name] = _SliderBinding(
                label=live_slot["label"],
                slider_index=slots[0],
                minimum=float(live_slot["min"]),
                maximum=float(live_slot["max"]),
                section=live_slot.get("section", ""),
            )
        if lstMissing or lstAmbiguous:
            msg = ""
            if lstMissing:
                msg += "couldn't find a slider for {}. ".format(lstMissing)
            if lstAmbiguous:
                msg += "labels found more than once; give the section in the schema label: {}. ".format(lstAmbiguous)
            raise RuntimeError(msg + "sliders on the page: {}".format(sorted({(x["label"], x.get("section", "")) for x in live})))
        return out

    def _set_slider(
        self, binding, target
    ):
        page = self._require_page()
        clamped = max(binding.minimum, min(binding.maximum, float(target)))

        self._focus_slider(binding.slider_index)
        page.keyboard.press("Home")
        page.wait_for_timeout(50)
        slider_vaule_0 = self._read_slider_value(binding.slider_index)
        page.keyboard.press('ArrowRight')
        page.wait_for_timeout(30)
        sliderval1 = self._read_slider_value(binding.slider_index)
        if sliderval1 is None or slider_vaule_0 is None or sliderval1 == slider_vaule_0:
            fStep = 1.
            afterOne = (slider_vaule_0 or binding.minimum) + 1.0
        else:
            fStep = sliderval1 - slider_vaule_0
            afterOne = sliderval1

        if fStep <= 0:
            fStep = 1.

        remaining = round((clamped - afterOne) / fStep)
        if remaining > 0:
            for _ in range(remaining):
                page.keyboard.press('ArrowRight')
            page.wait_for_timeout(50)
        elif remaining < 0:
            for _ in range(-remaining):
                page.keyboard.press('ArrowLeft')
            page.wait_for_timeout(50)

    def _focus_slider(self, idx):
        page = self._require_page()
        page.evaluate(
            """(i) => {
                const handles = document.querySelectorAll(
                    'div.slider-handle.min-slider-handle:not(.hide)'
                );
                const h = handles[i];
                if (h) h.focus();
            }""",
            idx,
        )

    def _read_slider_value(self, idx):
        page = self._require_page()
        raw = page.evaluate(
            """(i) => {
                const handles = document.querySelectorAll(
                    'div.slider-handle.min-slider-handle:not(.hide)'
                );
                const h = handles[i];
                return h ? h.getAttribute('aria-valuenow') : null;
            }""",
            idx,
        )
        return _as_number(raw)

def _as_number(raw):
    if (raw is None): return None
    if (isinstance(raw, (int, float))):
        return float(raw)
    lable = str(raw).strip().replace(",", "")
    # Strip ºC / °C / °F / %
    lable = re.sub(r"[°º][CF]?|%", "", lable).strip()
    try:
        fFval = float(lable)
        return fFval
    except ValueError:
        return None
