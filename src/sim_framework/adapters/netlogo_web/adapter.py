from urllib.parse import quote
import time
import yaml
from typing import Any, Mapping
from pathlib import Path
from dataclasses import dataclass

from playwright.sync_api import Frame, Page
import re

from ...adapter.base import ScenarioRef, SimulatorAdapter
from ...adapter.schema import ParameterSchema
from .._playwright import PlaywrightPage
from ...paths import DATA_DIR


_WEB = "https://www.netlogoweb.org/web"

SCENARIOS: dict[str, ScenarioRef] = {
    s["id"]:ScenarioRef(id=s["model_url"], description=s["description"])
    for s in yaml.safe_load(open(DATA_DIR / "netlogo_web" / "scenarios.yaml", encoding="utf-8"))
}

METRIC_LABELS: dict[str, str] = {
    "ticks":                "Ticks",
    "n_greedy_cows":        "# greedy cows",
    "n_cooperative_cows":   "# cooperative cows",
    "n_cows":               "# cows (total)",
    "cooperator_share":     "Cooperator share (cooperative / total)",
    "monitors":             "All monitors (label -> value)",
    "metric_source":        "Metric source",
}


@dataclass(frozen=True)
class _SliderBinding:
    variable: str
    slider_id: str
    input_id: str
    minimum: float
    maximum: float
    step: float

class NetLogoWebAdapter(PlaywrightPage, SimulatorAdapter):
    name = "netlogoweb.org"
    version = "0.2.0"
    time_unit = "ticks"
    default_run_length = 500.

    def __init__(
        self,
        headless=True,
        schema_path=None,
    ):
        self.headless = headless
        self._schema_path = (
            Path(schema_path)
            if schema_path
            else DATA_DIR / "netlogo_web" / "schema.yaml"
        )
        self._schema : ParameterSchema | None = None
        self._pw = None
        self._browser = None
        self._context = None
        self._page: Page | None = None
        self._frame: Frame | None = None
        self._loaded_model: str | None = None
        self._bindings: dict[str, _SliderBinding] = dict()
        self._seed: int | None = None
        self._stopped_at: float | None = None  # tick at which the model stopped itself in this run

    def close(self):
        super().close()
        self._frame = None

    @property
    def parameter_schema(self) -> ParameterSchema:
        if self._schema is None:
            self._schema=ParameterSchema.from_yaml(self._schema_path)
        return self._schema

    def scenarios(self) -> list[ScenarioRef]:
        return list(SCENARIOS.values())


    @property
    def metric_labels(self):
        return dict(METRIC_LABELS)

    def capabilities(self) -> set[str]:
        return {'headless', "state_pathway", 'interactions'}

    def run_info(self):
        return {"model_url": self._loaded_model , "browser": self._browser.version, "headless": self.headless,
                "stopped_early_at_tick": self._stopped_at}

    def supported_actions(self):
        return [
            "setup",
            "go_toggle",
            "get_playback_state",
        ]

    def interact(self, action, **params):
        if action == "setup":
            return self._click_button_by_text('setup')
        if action == 'go_toggle':
            return self._click_button_by_text("go")
        if action == 'get_playback_state':
            return self._playback()
        return super().interact(action, **params)

    def reset(self, scenario: str, *, seed: int | None = None):
        self._seed = seed
        if(self._loaded_model == self._resolve_scenario(scenario) and self._setup_from_scratch()):
            return
        self._load_model(scenario)
        if not self._setup_from_scratch():
            raise RuntimeError("fresh model, but setup didn't land on tick 0 with go off")

    def _setup_from_scratch(self):
        self._set_go_running(False)
        if not self._click_button_by_text("setup").get("ok"):
            return False
        for _ in range(20):
            time.sleep(0.1)
            if (self._ticks() == 0 and not self._playback().get("go_running")):
                return True
        return False


    def prepare_measurement(self):
        """`setup` again: some inputs (initial-cows) are only read at setup. With a seed, NetLogo's
        main random generator is seeded first (as `random-seed` would), so setup and every tick
        draw the same numbers for the same seed."""
        if self._seed is not None:
            self._require_frame().evaluate("(s) => workspace.rng.setSeed(s)", self._seed);
        if(not self._setup_from_scratch()):
            raise RuntimeError("NetLogo setup before the measurement did not give tick 0 with go off.")
        self._stopped_at = None

    def _ticks(self):
        raw = self._require_frame().evaluate(
            "() => { const s = [...document.querySelectorAll('span.netlogo-label')]"
            ".find(x => /^ticks:/.test(x.textContent.trim()));"
            " return s ? s.textContent.replace('ticks:', '').trim() : null; }")
        try :
            return float(raw)
        except (TypeError, ValueError):
            return None

    def _load_model(self, scenario):
        model_url = self._resolve_scenario(scenario)
        page = self._require_page()
        webUrl = f"{_WEB}?url={quote(model_url, safe='')}"
        page.goto(webUrl, wait_until="load" , timeout=60_000)
        self._frame = page.main_frame

        # Wait for the sliders and setup button to appear these are
        # the earliest DOM anchors we can trust across models.
        self._frame.wait_for_function(
            "document.querySelectorAll('[aria-label$=\" slider\"]')"
            ".length > 1",
            timeout=30_000,
        )
        self._frame.wait_for_selector(
            "button.netlogo-command", timeout=10_000
        )
        self._bindings = self._find_sliders(self._frame)

        if not self._bindings:
            raise RuntimeError("no sliders found on the NetLogo page - did the DOM change?")
        mising = []
        for p in self.parameter_schema.parameters:
            #edge case
            if p.name not in self._bindings:
                mising.append(p.name)
        if mising:
            raise RuntimeError('these have no NetLogo slider: {} (page has {})'.format(mising, sorted(self._bindings)))
        # works, dont touch
        self._loaded_model = model_url

    def apply_parameters(self, values):
        if not self._bindings:
            raise RuntimeError("call reset() first, sliders aren't scanned yet")
        for name, val in values.items():
            binding = self._bindings.get(name)
            if binding is None:
                raise ValueError('{!r}: no slider for it ({})'.format(name, sorted(self._bindings)))
            self._write_slider_input(binding, float(val));

    def verify_applied(self, values: Mapping[str, Any]) -> dict[str, Any]:
        raw = self._require_frame().evaluate(
            "(names) => { const out = {}; for (const n of names) {"
            " try { out[n] = world.observer.getGlobal(n); } catch (e) { out[n] = null; } } return out; }",
            list(values))
        return {name: raw.get(name) for name in values}


    def step(self, duration):
        ival = int(round(float(duration)))
        if ival <= 0: return
        if self._ticks() is None:
            raise RuntimeError("no ticks yet - reset() first")
        if not self.checks:
            self._step_naive(ival)
            return
        res= self._require_frame().evaluate(
            """async ({n, slowFrom}) => {
                const lbl = () => [...document.querySelectorAll('span.netlogo-label')]
                    .find(s => /^ticks:/.test(s.textContent.trim()));
                const ticks = () => parseFloat(lbl().textContent.replace('ticks:', ''));
                const go = () => [...document.querySelectorAll('label')]
                    .find(l => (l.textContent || '').trim() === 'go' && l.className.includes('forever-button'));
                const on = () => go().className.includes('netlogo-active');
                const toggle = () => { const g = go(); const i = g.querySelector('input[type="checkbox"]'); (i || g).click(); };
                const sp = document.getElementById('speed-slider-input');
                const speed = v => { if (!sp) return; sp.value = String(v);
                    sp.dispatchEvent(new Event('input', {bubbles: true}));
                    sp.dispatchEvent(new Event('change', {bubbles: true})); };
                const SLOW = -0.5;   // below normal: NetLogo pauses between ticks, so the stop lands in time
                const start = ticks(), target = start + n;
                let slow = start >= target - slowFrom;
                speed(slow ? SLOW : 0.5);
                if (!on()) toggle();
                let last = start, lastChange = performance.now(), stalled = false;
                await new Promise(res => { const iv = setInterval(() => {
                    const t = ticks();
                    if (t !== last) { last = t; lastChange = performance.now(); }
                    if (!slow && t >= target - slowFrom) { slow = true; speed(SLOW); }
                    stalled = performance.now() - lastChange > 10000;
                    if (t >= target || !on() || stalled) { clearInterval(iv); res(); }
                }, 1); });
                const modelStopped = !on();
                if (on()) toggle();
                speed(1);
                await new Promise(r => setTimeout(r, 200));
                return {start, end: ticks(), modelStopped, stalled};
            }""",
            {"n": ival, "slowFrom": 10},
        )
        self._set_go_running(False)  # verified off
        if res["modelStopped"] and res['end'] < res["start"] + ival:
            self._stopped_at = res["end"]
        if res["stalled"] or (res["end"] < res["start"] + ival and not res['modelStopped']):
            raise RuntimeError(f"NetLogo advanced {res["end"] - res["start"]:.0f} of {ival} ticks: {res}")

    def _step_naive(self, n):
        frame=self._require_frame()
        traget = (self._ticks() or 0) + n
        frame.evaluate("""() => { const sp = document.getElementById('speed-slider-input');
            if (sp) { sp.value = '0'; sp.dispatchEvent(new Event('input', {bubbles: true}));
                      sp.dispatchEvent(new Event('change', {bubbles: true})); } }""")
        self._set_go_running(True)
        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            t=self._ticks()
            if t is not None and t >= traget:
                break
            time.sleep(0.1)
        self._set_go_running(False)

    def extract_outputs(self):
        """Scrape monitor widgets."""
        mons = self._read_monitors()
        dOut: dict[str,Any] = {
            "ticks": self._ticks(),
            "monitors": mons,
            "metric_source": "netlogo-monitor-dom",
        }
        lable_to_key = {
            "# greedy cows":        "n_greedy_cows",
            "# cooperative cows":   "n_cooperative_cows",
        }
        for label,key in lable_to_key.items():
            mon = mons.get(label)
            dOut[key] = mon
        greedy, coop = dOut.get("n_greedy_cows"), dOut.get("n_cooperative_cows")
        tot = greedy+ coop if isinstance(greedy, (int, float)) and isinstance(coop, (int , float)) else None
        #print(tot)
        dOut["n_cows"] = tot
        dOut["cooperator_share"] = coop / tot if tot else None
        return dOut

    def _click_button_by_text(self, text):
        frame = self._require_frame()
        try:
            frame.get_by_text(text, exact=True).first.click(timeout=5_000)
            return {"ok": True, "text": text}
        except Exception as error:
            return {"ok": False, "text": text, "error": str(error)}

    def _set_go_running(self, want_on):
        frame =self._require_frame()
        for _ in range(5):
            state = frame.evaluate(
                """() => {
                    const el = [...document.querySelectorAll('label')]
                        .find(l => (l.textContent || '').trim() === 'go'
                                   && l.className.includes('forever-button'));
                    if (!el) return { present: false };
                    return {
                        present: true,
                        on: el.className.includes('netlogo-active'),
                    };
                }"""
            )
            if not state.get("present"):
                return
            if bool(state["on"]) == want_on: return
            frame.evaluate(
                """() => {
                    const el = [...document.querySelectorAll('label')]
                        .find(l => (l.textContent || '').trim() === 'go'
                                   && l.className.includes('forever-button'));
                    if (!el) return;
                    // The <label> wraps the real toggle. Click the
                    // inner checkbox when present; otherwise fall back
                    // to clicking the label itself.
                    const inp = el.querySelector('input[type="checkbox"]');
                    if (inp) { inp.click(); } else { el.click(); }
                }"""
            )
            time.sleep(0.15)

    def _playback(self):
        frame = self._require_frame()
        state = frame.evaluate(
            """() => {
                const el = [...document.querySelectorAll('label')]
                    .find(l => (l.textContent || '').trim() === 'go'
                               && l.className.includes('forever-button'));
                return {
                    go_running: el ? el.className.includes('netlogo-active') : null,
                };
            }"""
        )
        state["ticks"] = self._ticks()
        return state

    def _read_monitors(self):
        frame = self._require_frame()
        raw = frame.evaluate(
            """() => [...document.querySelectorAll('.netlogo-widget.netlogo-monitor')]
                .map(el => (el.textContent || '').trim())
                .filter(s => s.length > 0)
            """
        )
        out: dict[str, Any] = {}
        for txt in raw:
            lable, val = _split_monitor_text(txt)
            if not lable: continue
            out[lable] = val
        return out

    def _write_slider_input(
        self, binding, value
    ):
        clamped = max(binding.minimum, min(binding.maximum, float(value)))
        frame = self._require_frame()   #keep this
        frame.evaluate(
            """({id, val}) => {
                const el = document.getElementById(id);
                if (!el) return { present: false };
                el.value = String(val);
                el.dispatchEvent(new Event('input',  { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
                return { present: true, value: el.value };
            }""",
            {'id': binding.input_id, 'val': clamped},
        )

    def _find_sliders(
        self, frame
    ):
        raw = frame.evaluate(
            """() => [...document.querySelectorAll('[aria-label$=" slider"]')]
                .filter(el => el.id && el.id.startsWith('netlogo-slider-')
                              && !el.id.endsWith('-custom-slider')
                              && el.id !== 'speed-slider-input-interface')
                .map(el => {
                    const aria = el.getAttribute('aria-label') || '';
                    const name = aria.replace(/\\s+slider$/i, '').trim();
                    const inp = document.getElementById(el.id + '-input-field');
                    return {
                        variable: name,
                        slider_id: el.id,
                        input_id: inp ? inp.id : null,
                        min: parseFloat(el.getAttribute('aria-valuemin') || (inp && inp.min) || '0'),
                        max: parseFloat(el.getAttribute('aria-valuemax') || (inp && inp.max) || '0'),
                        step: parseFloat((inp && inp.step) || '1'),
                    };
                })
                .filter(b => b.input_id && b.variable)
            """
        )
        out:dict[str, _SliderBinding] = {};
        #could probably do this without the loop
        for b in raw:
            out[b["variable"]] = _SliderBinding(
                variable=b["variable"],
                slider_id=b["slider_id"],
                input_id=b["input_id"],
                minimum=float(b["min"]),
                maximum=float(b["max"]),
                step=float(b["step"]),
            )
        return out

    def _resolve_scenario(self, scenario: str):
        if scenario in SCENARIOS:
            return SCENARIOS[scenario].id
        if scenario.startswith("http"):
            return scenario
        raise ValueError(f"Unknown NetLogo scenario {scenario!r}: use a key of scenarios.yaml or a model URL")

    def _require_frame(self):
        if (self._frame is None) :
            raise RuntimeError("no frame, call reset(scenario)")
        return self._frame

_MONITOR_RE = re.compile(
    r"^(.*?)[\s:]+(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|NaN|N/A|-)\s*$",
    re.DOTALL,
)


def _split_monitor_text(text):
    s = text.strip()
    if(not s):
        return "", None
    mo = _MONITOR_RE.match(s)
    if mo is None:
        parts = s.rsplit(None, 1)
        if len(parts) == 2:
            return parts[0].strip(), parts[1].strip()
        return s, None
    lbl = mo.group(1).strip().rstrip(":")
    raw = mo.group(2)
    if raw in ("NaN","N/A", "-"):
        return lbl, None
    try:
        fFval = float(raw)
        if fFval.is_integer():
            return lbl, int(fFval)
        return lbl, fFval
    except ValueError:
        return lbl , raw
