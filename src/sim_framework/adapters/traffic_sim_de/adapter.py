from pathlib import Path
from typing import Any, Mapping
from playwright.sync_api import Page

import yaml
from dataclasses import dataclass

from ...adapter.base import ScenarioRef, SimulatorAdapter
from ...adapter.schema import ParameterSchema
from .._playwright import PlaywrightPage
from ...paths import DATA_DIR, RUNS_DIR


SCENARIOS: dict[str, ScenarioRef] = {
    s["id"]: ScenarioRef(id=s['id'], description=s["description"])
    for s in yaml.safe_load(open(DATA_DIR / 'traffic_sim_de' / "scenarios.yaml", encoding="utf-8"))
}

METRIC_LABELS: dict[str, str] = {
    "flow_veh_per_h": "Flow Q (veh/h, cross-section mean)",
    "mean_density_veh_per_km": "Density ρ (veh/km, cross-section mean)",
    "mean_speed_kmh": "Mean speed v̄ (km/h, cross-section mean)",
    "spatial_flow_veh_per_h_per_lane": "Spatial flow (veh/h per lane)",
    "spatial_density_veh_per_km_per_lane": "Spatial density (veh/km per lane)",
    'spatial_speed_kmh': "Spatial mean speed (km/h)",
    "n_vehicles": "Vehicles on road",
    "n_lanes": "Number of lanes",
    "n_detectors": "Number of detectors",
    "metric_source": "Metric source",
    "road_length_m": "Road length (m)",
    "sim_time_s": "Simulated time (s)",
}

_BASE_URL ="https://traffic-simulation.de"

_SLIDER_IDS: dict[str, str] = {
    "IDM_v0": "slider_IDM_v0",
    "IDM_T":"slider_IDM_T",
    "IDM_s0": "slider_IDM_s0",
    "IDM_a": "slider_IDM_a",
    "IDM_b" : "slider_IDM_b",
    "density": "slider_density",
    "qIn": "slider_qIn",
    "qOn": "slider_qOn",
    "fracOff": 'slider_fracOff',
    "mainFrac": "slider_mainFrac",
    "fracTruck": "slider_fracTruck",
    "MOBIL_p": "slider_MOBIL_p",
    "MOBIL_bThr": "slider_MOBIL_bThr",
    "MOBIL_bBiasRight_car": "slider_MOBIL_bBiasRight_car",
    "MOBIL_bBiasRight_truck": "slider_MOBIL_bBiasRight_truck",
}


@dataclass(frozen=True)
class _SliderDisplay:
    scale: float
    unit_suffix: str
    decimals: int = 1

_SLIDER_DISPLAY: dict[str, _SliderDisplay] = {
    "IDM_v0":     _SliderDisplay(scale=1.0,   unit_suffix=' km/h',       decimals=0),
    "IDM_T":      _SliderDisplay(scale=1.0,   unit_suffix=" s",          decimals=1),
    "IDM_s0":     _SliderDisplay(scale=1.,   unit_suffix=" m",          decimals=1),
    "IDM_a":      _SliderDisplay(scale= 1.0,   unit_suffix=" m/s²",       decimals=1),
    "IDM_b":      _SliderDisplay(scale=1.0 ,   unit_suffix=" m/s²",       decimals=1),
    "density":    _SliderDisplay(scale=1.0,   unit_suffix=" veh/km",     decimals=0),
    "qIn":        _SliderDisplay(scale=1.0,   unit_suffix=" veh/h",decimals=0),
    "qOn":        _SliderDisplay(scale=1.0,   unit_suffix=" veh/h",      decimals=0),
    "fracOff":    _SliderDisplay(scale=100., unit_suffix=" %",          decimals=0),
    'mainFrac':   _SliderDisplay(scale=100.0, unit_suffix=" %",          decimals=0),
    "fracTruck":  _SliderDisplay(scale=100., unit_suffix=" %",          decimals=0),
    "MOBIL_p":    _SliderDisplay(scale=1.0,   unit_suffix="",            decimals=1),
    "MOBIL_bThr":_SliderDisplay(scale=1.0,   unit_suffix=" m/s²",       decimals=1),
    'MOBIL_bBiasRight_car':   _SliderDisplay(scale=1., unit_suffix=" m/s²", decimals=2),
    "MOBIL_bBiasRight_truck": _SliderDisplay(scale=1.0, unit_suffix=" m/s²", decimals=2),
}

@dataclass(frozen=True)
class _Transform:
    to_js: Any
    from_js: Any

_IDENT = _Transform(to_js=lambda x: x, from_js=lambda x: x)

_DENSITY = _Transform(to_js=lambda x: x / 1000., from_js=lambda x: x * 1000.)

_FLOW = _Transform(to_js =lambda x: x / 3600., from_js=lambda x: x * 3600.0)

# IDM_v0 is km/h in the schema and slider, but m/s in the JS global
_KMH_MPS = _Transform(to_js=lambda x: x / 3.6, from_js=lambda x: x * 3.6)

_TRANSFORMS: dict[str, _Transform] = {
    "IDM_v0": _KMH_MPS,
    "IDM_T": _IDENT,
    "IDM_s0": _IDENT,
    "IDM_a": _IDENT,
    "IDM_b": _IDENT,
    "density": _DENSITY,
    "qIn": _FLOW,
    "qOn": _FLOW,
}


# Where the model keeps the value it uses
_MODEL_READ: dict[str, str] = {
    "IDM_v0": "longModelCar.v0", "IDM_T": "longModelCar.T", "IDM_s0": "longModelCar.s0",
    "IDM_a": "longModelCar.a", "IDM_b": "longModelCar.b",
    "MOBIL_p": "LCModelCar.p", "MOBIL_bThr": "LCModelCar.bThr",
    "MOBIL_bBiasRight_car": "LCModelCar.bBiasRight", "MOBIL_bBiasRight_truck": "LCModelTruck.bBiasRight",
}


_SCENE_INPUTS = {"obstacle_on", "obstacle_u_m", "speed_limit_on", "speed_limit_u_m", "speed_limit_kmh",
                 "perturb_on", "perturb_at_s", "perturb_u_m", "perturb_lane", 'perturb_factor'}
_PERTURB_MAX_DISTANCE_M= 50.0


class TrafficSimDeAdapter(PlaywrightPage,SimulatorAdapter):
    name = "traffic-simulation.de"
    version ="0.2.0"
    time_unit="sim_s";
    default_warmup = 20.  # multiples of the detectors' 20-s interval; the UI can change both
    default_run_length = 60.

    def __init__(
        self,
        base_url: str = _BASE_URL,
        headless: bool = True,
        schema_path: str | Path | None=None,
    ):
        self.base_url = base_url.rstrip("/")
        self.headless = headless
        self._schema_path = (
            Path(schema_path)
            if schema_path
            else DATA_DIR / "traffic_sim_de" / 'schema.yaml'
        )
        self._schema: ParameterSchema | None = None
        self._pw = None
        self._browser = None
        self._context = None
        self._page: Page | None = None
        self._current_scenario: str | None = None
        self._start_timewarp: float | None= None
        self._start_objects: list | None = None
        self._seed: int | None=None  # the current run's seed
        self._clock = .0
        self._window: tuple[float, float] | None=None
        self._placed: list[dict] = [] # road objects this run placed
        self._event: dict | None = None
        self._event_result: dict | None = None

    @property
    def parameter_schema(self):
        if self._schema is None:
            self._schema = ParameterSchema.from_yaml(self._schema_path)
        return self._schema

    def scenarios(self) -> list[ScenarioRef]:
        return list(SCENARIOS.values())

    @property
    def metric_labels(self):
        return dict(METRIC_LABELS)

    @property
    def setup_outputs(self) -> frozenset[str]:
        return frozenset({"n_lanes", "n_detectors", "road_length_m","sim_time_s"})

    def capabilities(self) -> set[str]:
        return {"headless", "state_pathway" , 'interactions'}

    def run_info(self) -> dict[str, Any]:
        playbackState = self._get_playback_state()
        warp, fps = playbackState.get("timewarp"), playbackState.get("fps")
        dt_s = warp / fps if warp and fps else None
        return {"url": self._require_page().url, "browser": self._browser.version, "headless": self.headless,
                "timewarp": warp, "dt_s": dt_s,
                "placed_objects": self._placed, "perturbation": self._event_result}


    def supported_actions(self):
        return [
            'perturb_vehicle',
            'place_speed_limit',
            "place_obstacle",
            "clear_traffic_objects",
            'list_traffic_objects',
            'screenshot',
            'play',
            "pause",
            'soft_restart',
            "set_timewarp",
            "get_playback_state",
        ]

    def interact(self , action:str, **params) -> dict[str,Any]:
        if(action == "perturb_vehicle"):
            return self._perturb_vehicle(
                u=float(params.get("u", 0.0)),
                lane= int(params.get("lane", 0)),
                speed_factor=float(params.get("speed_factor", .5)),
            )
        if action == "place_speed_limit":
            return self._place_traffic_object(
                kind="speedLimit",
                u=float(params["u"]),
                value=float(params.get("limit_kmh",60.0)),
            )
        if action == "place_obstacle":
            return self._place_traffic_object(
                kind="obstacle",
                u=float(params["u"]),
                value=None,
            )
        if(action == "clear_traffic_objects"):
            return self._clear_traffic_objects()
        if (action == "list_traffic_objects"): return self._list_traffic_objects()
        if action == "screenshot":
            return self._screenshot(path=params.get("path"))
        if action == "play":
            return self._set_playing(True)
        if (action == "pause"):
            return self._set_playing(False)
        if action == "soft_restart" :
            return self._soft_restart()
        if action == "set_timewarp": return self._set_timewarp(float(params["value"]))
        if(action == "get_playback_state"):
            return self._get_playback_state()
        return super().interact(action, **params)

    def _perturb_vehicle(
        self, *, u, lane, speed_factor
    ):
        tmp = None
        page = self._require_page()
        js = """
        (args) => {
            const road = (typeof mainroad !== 'undefined') ? mainroad : null;
            if (!road || !road.veh || road.veh.length === 0) {
                return { ok: false, reason: 'no vehicles' };
            }
            const u = args.u;
            const lane = args.lane;
            let best = -1, bestD = Infinity;
            for (let i = 0; i < road.veh.length; i++) {
                const v = road.veh[i];
                if (typeof v.isRegularVeh === 'function' && !v.isRegularVeh()) continue;
                if (lane >= 0 && Math.round(v.lane) !== lane) continue;
                const d = Math.abs((v.u || 0) - u);
                if (d < bestD) { bestD = d; best = i; }
            }
            if (best < 0) return { ok: false, reason: 'no eligible vehicle' };
            const v = road.veh[best];
            const prevSpeed = v.speed;
            v.speed *= args.speed_factor;
            if (typeof idPerturbed === 'number') {
                v.id = idPerturbed;
                idPerturbed = (idPerturbed === 49) ? 10 : (idPerturbed + 1);
            } else {
                v.id = 10;
            }
            return {
                ok: true, vehicle_id: v.id, lane: v.lane,
                u: v.u, prev_speed_mps: prevSpeed, new_speed_mps: v.speed,
                distance_m: bestD,
            };
        }
        """
        return page.evaluate(js, {'u': u, "lane": lane, 'speed_factor': speed_factor})

    def _place_traffic_object(
        self, *, kind, u, value
    ):
        if kind not in ("speedLimit", "obstacle"):
            raise ValueError(f"what traffic object is {kind!r}?")
        page = self._require_page()
        js = """
        (args) => {
            if (typeof trafficObjs === 'undefined' || !trafficObjs.trafficObj) {
                return { ok: false, reason: 'no trafficObjs on this scenario' };
            }
            const road = (typeof mainroad !== 'undefined') ? mainroad : null;
            if (!road) return { ok: false, reason: 'no mainroad' };
            // Find first depot object of the right type.
            let picked = null;
            for (const obj of trafficObjs.trafficObj) {
                if (obj.type === args.kind && obj.inDepot) { picked = obj; break; }
            }
            if (!picked) {
                return { ok: false,
                         reason: 'no free depot object of type ' + args.kind };
            }
            // Apply the value FIRST (speed limit must be set before activate
            // so the model picks up the correct limit at drop time).
            if (args.kind === 'speedLimit' && args.value !== null) {
                if (typeof trafficObjs.setSpeedlimit === 'function') {
                    trafficObjs.setSpeedlimit(picked, args.value);
                }
                picked.value = args.value;
            }
            trafficObjs.activate(picked, road, args.u);
            return {
                ok: true, id: picked.id, type: picked.type,
                u: picked.u, value: picked.value,
            };
        }
        """
        return page.evaluate(js,{"kind": kind, "u": u,"value": value})


    def _clear_traffic_objects(self, keep= ()) :
        page = self._require_page()
        js = """
        (keep) => {
            if (typeof trafficObjs === 'undefined' || !trafficObjs.trafficObj) {
                return { ok: false, cleared: 0, reason: 'no trafficObjs' };
            }
            let cleared = 0;
            for (const obj of trafficObjs.trafficObj) {
                if (obj.isActive && !keep.includes(obj.id)) {
                    trafficObjs.deactivate(obj);
                    obj.inDepot = true;
                    obj.isActive = false;
                    cleared++;
                }
            }
            return { ok: true, cleared: cleared };
        }
        """
        return page.evaluate(js, list(keep))

    def _list_traffic_objects(self):
        page = self._require_page()
        js = """
        () => {
            if (typeof trafficObjs === 'undefined' || !trafficObjs.trafficObj) {
                return { ok: false, objects: [] };
            }
            return {
                ok: true,
                objects: trafficObjs.trafficObj.map(o => ({
                    id: o.id, type: o.type, value: o.value,
                    isActive: !!o.isActive, inDepot: !!o.inDepot,
                    u: o.u,
                })),
            };
        }
        """
        return page.evaluate(js)

    def _get_playback_state(self):
        page = self._require_page()
        return page.evaluate(
            """() => ({
                playing: (typeof isStopped === 'boolean') ? !isStopped : null,
                timewarp: (typeof timewarp === 'number') ? timewarp : null,
                sim_time_s: (typeof time === 'number') ? time : null,
                fps: (typeof fps === 'number') ? fps : null,
            })"""
        )

    def _set_playing(self, playing):
        page = self._require_page()
        return page.evaluate(
            """(wantPlaying) => {
                if (typeof isStopped !== 'boolean') {
                    return { ok: false, reason: 'isStopped not defined' };
                }
                const currentlyPlaying = !isStopped;
                if (currentlyPlaying === wantPlaying) {
                    return { ok: true, playing: currentlyPlaying,
                             changed: false };
                }
                if (typeof myStartStopFunction === 'function') {
                    myStartStopFunction();
                    return { ok: true, playing: !isStopped,
                             changed: true, via: 'myStartStopFunction' };
                }
                // Fallback: toggle the global and (re)start the loop
                // ourselves.
                isStopped = !wantPlaying;
                if (wantPlaying && typeof main_loop === 'function'
                    && typeof fps === 'number') {
                    try { clearInterval(myRun); } catch (e) {}
                    myRun = setInterval(main_loop, 1000 / fps);
                } else if (!wantPlaying) {
                    try { clearInterval(myRun); } catch (e) {}
                }
                return { ok: true, playing: !isStopped,
                         changed: true, via: 'fallback' };
            }""",
            playing,
        )

    def _soft_restart(self, seed=None):
        page = self._require_page()
        return page.evaluate(
            """(seed) => {
                if (typeof myRestartFunction !== 'function') {
                    return { ok: false, reason: 'myRestartFunction not defined' };
                }
                if (seed !== null) {
                    Math.seedrandom(String(seed));
                    for (const road of network) { road.randomValBCup = 1; }
                }
                myRestartFunction();
                return { ok: true, via: 'myRestartFunction', seed: seed };
            }""",
            seed,
        )

    def _set_timewarp(self, value):
        page = self._require_page()
        clamped = max(0.1, min(20.0, float(value)))
        return page.evaluate(
            """(val) => {
                if (typeof timewarp !== 'number') {
                    return { ok: false, reason: 'timewarp not defined' };
                }
                timewarp = val;
                if (typeof fps === 'number') { dt = val / fps; }
                // Sync the slider display if present.
                const sl = document.getElementById('slider_timewarp');
                if (sl) {
                    sl.value = val;
                    const lbl = document.getElementById('slider_timewarpVal');
                    if (lbl) lbl.innerHTML = val + ' times';
                }
                return { ok: true, timewarp: timewarp };
            }""",
            clamped,
        )

    def _screenshot(self, *, path):
        from pathlib import Path as _P
        page = self._require_page()
        if (path is None):
            path = str(RUNS_DIR / "traffic_sim" / "last_canvas.png")
        _P(path).parent.mkdir(parents = True, exist_ok=True)
        # Full-page screenshot clips the browser chrome; we save only
        # the canvas element.
        page.locator("#canvas").screenshot(path=path)
        return {"ok": True, "path": path}


    def reset(self, scenario, *, seed=None):
        if scenario not in SCENARIOS:
            raise ValueError(
                f"Unknown scenario {scenario!r}. "
                f"Known: {sorted(SCENARIOS)}"
            )
        self._seed = seed
        if scenario == self._current_scenario and self._native_restart():
            return
        self._load_page(scenario)

    def _active_objects(self):
        return sorted((o["id"], o["type"], str(o["value"]), o['u'])
                      for o in self._list_traffic_objects().get('objects') or []
                      if o.get('isActive') and not o.get("inDepot"))

    def _native_restart(self):
        self._clear_traffic_objects(keep=[start_object[0] for start_object in self._start_objects])
        if not self._soft_restart().get('ok'):
            return False
        self._set_timewarp(self._start_timewarp)
        return self._active_objects() == self._start_objects

    def prepare_measurement(self):
        r = self._soft_restart(self._seed)
        if (not r.get("ok")):
            raise RuntimeError("restart didn't work before measuring: {}".format(r))
        self._clock=0.  # simulated time since this restart

    def _load_page(self, scenario):
        page = self._require_page()
        strUrl = f"{self.base_url}/{scenario}.html"
        page.goto(strUrl, wait_until="load")
        page.wait_for_function(
            "typeof updateModels === 'function' && typeof time !== 'undefined'",
            timeout=15_000,
        )
        self._current_scenario = scenario
        self._start_timewarp=self._get_playback_state().get("timewarp") or 1.
        self._start_objects = self._active_objects()

    def apply_parameters(self , values: Mapping[str, Any]) -> None:
        self._apply_via_state({key: v for key, v in values.items() if key not in _SCENE_INPUTS})
        self._placed, self._event, self._event_result = [], None, None
        for on, kind, at, limit in (('obstacle_on', "obstacle", "obstacle_u_m", None),
                                    ('speed_limit_on', "speedLimit", "speed_limit_u_m", "speed_limit_kmh")):
            if (not values.get(on)): continue
            u, vaule = float(values[at]), None if limit is None else float(values[limit])
            r = self._place_traffic_object(kind=kind, u=u,value=vaule)
            if(not r.get('ok') or abs(r["u"] - u) > 0.5 or (vaule is not None and float(r["value"]) !=vaule)):
                raise RuntimeError(f"{kind} not placed as requested (at {u} m, value {vaule}): {r}")
            self._placed.append(r)
        if values.get('perturb_on'):
            self._event = {key: values[key] for key in ("perturb_at_s", 'perturb_u_m', 'perturb_lane', 'perturb_factor')}

    def verify_applied(self, values: Mapping[str, Any]) -> dict[str, Any]:
        """Read back the value the model uses: the car models built by updateModels() for the IDM and
        MOBIL inputs (reading the global just written would only echo the write), the global the
        simulation reads for the others."""
        exprs = {name: _MODEL_READ.get(name, f"window.{name}") for name in values if name not in _SCENE_INPUTS}
        raw = self._require_page().evaluate(
            "(exprs) => { const out = {}; for (const k in exprs) {"
            " try { out[k] = eval(exprs[k]); } catch (e) { out[k] = null; } } return out; }", exprs)
        return {name: None if raw.get(name) is None else _TRANSFORMS.get(name, _IDENT).from_js(raw[name])
                for name in exprs}

    def step(self, duration_s: float) -> None:
        start, self._clock = self._clock, self._clock + float(duration_s)
        self._window=(start, self._clock)
        if self._event and start <= self._event["perturb_at_s"] <= self._clock:
            self._run_until(self._event["perturb_at_s"])
            event=self._event
            r = self._perturb_vehicle(u=float(event["perturb_u_m"]),lane=int(event["perturb_lane"]),
                                      speed_factor=float(event["perturb_factor"]))
            if not r.get("ok") or r["distance_m"] > _PERTURB_MAX_DISTANCE_M:
                raise RuntimeError(f"perturbation at {event['perturb_at_s']} s found no vehicle within "
                                   f"{_PERTURB_MAX_DISTANCE_M:g} m of {event['perturb_u_m']} m "
                                   f"on lane {event['perturb_lane']}: {r}")
            self._event,self._event_result = None, {**r, "at_s": self._time()}
        self._run_until(self._clock)

    def _time(self):
        return self._require_page().evaluate('() => time')

    def _run_until(self, target):
        timewarp = self._get_playback_state().get("timewarp") or 1.
        # dont remove this check
        if (not self.checks):
            # Evaluation mode (E2, checks off)
            page = self._require_page()
            wait_ms = max(target - self._time(), 0.) / timewarp * 1000
            page.evaluate("() => { if (isStopped) myStartStopFunction(); }")
            page.wait_for_timeout(wait_ms)
            page.evaluate("() => { if (!isStopped) myStartStopFunction(); }") # hack
            return
        res = self._require_page().evaluate(
            """async ({target, timeoutMs}) => {
                if (isStopped) myStartStopFunction();
                const t0 = performance.now();
                await new Promise(done => { const iv = setInterval(() => {
                    if (time >= target || performance.now() - t0 > timeoutMs) { clearInterval(iv); done(); }
                }, 1); });
                if (!isStopped) myStartStopFunction();
                return { reached: time };
            }""",
            {"target": target, "timeoutMs" : (max(target - self._time(), .0) / timewarp * 3 +10) * 1000},
        )
        if(res["reached"] < target):
            raise TimeoutError("only got to {:.1f} s (wanted {:.1f} s simulated)".format(res['reached'], target))

    def extract_outputs(self):
        if (self._event):
            raise RuntimeError(f"the perturbation at {self._event["perturb_at_s"]} s is after the run's end "
                               f"({self._clock:g} s simulated); set it inside warm-up + run length")
        raw = self._require_page().evaluate(
            """() => {
              const road = mainroad;
              // regular vehicles only: obstacles are special vehicles on the road
              const speeds = road.veh.filter(v => v.isRegularVeh()).map(v => v.speed || 0);
              return {
                n: speeds.length,
                mean_v_mps: speeds.length ? speeds.reduce((a, b) => a + b, 0) / speeds.length : null,
                length_m: road.roadLen || 0,
                n_lanes: road.nLanes || 1,
                sim_time_s: time,
                detectors: (typeof detectors !== 'undefined' ? detectors : []).map(d => ({
                    u_m: d.u, dt_aggr_s: d.dtAggr, flow: d.historyFlow, speed: d.historySpeed })),
              };
            }"""
        )
        nLanes = max(int(raw['n_lanes']), 1)
        lenght_m = float(raw['length_m'])
        lo, hi = self._window or (0., float(raw['sim_time_s']))

        spatialSpeedKmh = None if raw['mean_v_mps'] is None else raw['mean_v_mps'] * 3.6
        spatialRho = raw['n'] / (lenght_m * nLanes) * 1000.0 if lenght_m > 0 else None
        spatialFlow = (spatialRho * spatialSpeedKmh if spatialRho is not None and spatialSpeedKmh is not None
                        else 0.0 if raw['n'] == 0 else None)

        dets = []
        for pos, detector in enumerate(raw["detectors"]):
            T =float(detector['dt_aggr_s'])
            used = [i for i in range(1, len(detector['flow'])) if (i - 1) * T >= lo - 1e-9 and i * T <=hi + 1e-9];
            lstFlows = [detector["flow"][i] for i in used]
            lstCrossed = [(f, detector['speed'][i]) for i, f in zip(used, lstFlows) if f and detector["speed"][i] is not None]
            # print('lstCrossed', lstCrossed)
            q=sum(lstFlows) / len(lstFlows) if lstFlows else None  # veh/s
            v =sum(f * s for f, s in lstCrossed) / sum(f for f, _ in lstCrossed) if lstCrossed else None
            dets.append({"index": pos, "u_m": detector['u_m'], "intervals": len(used),
                         'flow_veh_per_h': None if q is None else 3600 * q,
                         "speed_kmh": None if v is None else 3.6 * v,
                         'density_veh_per_km': 1000 * q / v if q is not None and v else None})

        def mean(key):
            vals = [x[key] for x in dets if x[key] is not None]
            return sum(vals) / len(vals) if vals else None

        if dets:
            flow, speed, density = mean('flow_veh_per_h'), mean("speed_kmh"), mean('density_veh_per_km')
            T = raw['detectors'][0]['dt_aggr_s']
            used = max(x['intervals'] for x in dets)
            source = (f"detectors: {used} interval(s) of {T:g} s in the window {lo:g}-{hi:g} s" if used else
                      f"detectors: no complete {T:g}-s interval in the window {lo:g}-{hi:g} s "
                      f"(use a warm-up and run length that are multiples of {T:g} s)")
        else:
            flow = None if spatialFlow is None else spatialFlow * nLanes
            speed = spatialSpeedKmh
            density=None if spatialRho is None else spatialRho * nLanes
            source= 'spatial: main road at {:g} s (this page has no detectors)'.format(raw['sim_time_s'])

        return {
            'n_vehicles': raw["n"],
            "n_lanes": nLanes,
            "road_length_m": lenght_m,
            "sim_time_s": raw["sim_time_s"],
            # Canonical metrics (total across lanes)
            'flow_veh_per_h': flow,
            "mean_density_veh_per_km": density,
            "mean_speed_kmh": speed,
            "metric_source": source,
            'n_detectors': len(dets),
            'detectors': dets,
            'spatial_flow_veh_per_h_per_lane': spatialFlow,
            "spatial_density_veh_per_km_per_lane": spatialRho,
            "spatial_speed_kmh" : spatialSpeedKmh,
        }

    def _apply_via_state(self, values):
        page = self._require_page()
        js_values: dict[str, Any] = {}
        lstSliderSync: list[dict[str,Any]] = []
        for name, val in values.items():
            trans = _TRANSFORMS.get(name, _IDENT)
            js_values[name] = trans.to_js(val)
            disp = _SLIDER_DISPLAY.get(name)
            sid = _SLIDER_IDS.get(name)
            if disp is not None and sid is not None:
                slidr_val = float(val) * disp.scale
                lstSliderSync.append({
                    'sliderId': sid,
                    "valId": f"{sid}Val",
                    'value': slidr_val,
                    'text': f"{slidr_val:.{disp.decimals}f}{disp.unit_suffix}",
                })
        # hack
        page.evaluate(
            """(args) => {
                const kv = args.kv;
                const sliders = args.sliders;
                for (const k in kv) { window[k] = kv[k]; }
                if (typeof updateModels === 'function') updateModels();
                const road = (typeof mainroad !== 'undefined' && mainroad)
                    ? mainroad
                    : (typeof road !== 'undefined' ? road : null);
                if (road) {
                    if (typeof road.updateModelsOfAllVehicles === 'function'
                        && typeof longModelCar !== 'undefined') {
                        road.updateModelsOfAllVehicles(
                            longModelCar, longModelTruck,
                            LCModelCar, LCModelTruck,
                            (typeof LCModelMandatory !== 'undefined')
                                ? LCModelMandatory : null);
                    }
                    if ('density' in kv
                        && typeof road.updateDensity === 'function'
                        && typeof density !== 'undefined') {
                        road.updateDensity(density);
                    }
                    if ('fracTruck' in kv
                        && typeof road.updateTruckFrac === 'function'
                        && typeof fracTruck !== 'undefined') {
                        road.updateTruckFrac(fracTruck, 0.02);
                    }
                }
                // Keep the on-screen sliders in sync with the state we
                // just wrote. This is what a real user would see change.
                for (const s of sliders) {
                    const el = document.getElementById(s.sliderId);
                    if (el) { el.value = s.value; }
                    const lbl = document.getElementById(s.valId);
                    if (lbl) { lbl.innerHTML = s.text; }
                }
            }""",
            {"kv": js_values, 'sliders': lstSliderSync},
        )
