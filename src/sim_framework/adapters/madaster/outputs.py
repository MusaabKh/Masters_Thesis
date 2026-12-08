import math
import re
from urllib.parse import quote

from .platform import BASE

COMPLIANCE = "EN 15978 A2"

# kpiType on the Performance card -> (our key, scale factor)
PERFORMANCE_KPIS = {5: ("mass_t", 1e-3),
                    3: ("mci_pct", 100),  # fraction -> %
                    4: ("detachability_pct", 100),  # fraction -> %
                    7: ("input_secondary_kg_m2", 1)}

# "phase" values of globalWarmingPotentialTotal on the environmental overview
GWP_MODULES = {p: p.replace("-", "") for p in "A1-A3 A4-A5 B1-B5 C1-C4 A-C D A-D".split()}

METRIC_LABELS = {"mass_t": "Mass (t)",
                 "mci_pct": "Circularity, MCI (%)",
                 "detachability_pct": "Detachability (%)",
                 "input_secondary_kg_m2": "Secondary input (kg/m² GFA)"}
METRIC_LABELS.update({"gwp_%s_t" % GWP_MODULES[p]: "GWP-total %s (t CO2e)" % p
                      for p in "A1-A3 A4-A5 B1-B5 C1-C4".split()})
METRIC_LABELS["gwp_AC_t"] = "GWP-total A-C, platform (t CO2e)"
METRIC_LABELS["gwp_AC_module_sum_t"] = "GWP-total A-C, sum of modules (t CO2e)"
METRIC_LABELS["gwp_D_t"] = "GWP-total D (t CO2e)"
METRIC_LABELS["gwp_AD_t"] = "GWP-total A-D (t CO2e)"
METRIC_LABELS["npv_eur"] = "NPV end of life (€, screen value, rounded)"

PLAUSIBLE_RANGES = {  # (min, max) we'd expect to see
    "mci_pct": (0.0, 100.0),
    "detachability_pct": (0.0, 100.0),
    "mass_t": (0.0, None),
    "input_secondary_kg_m2": (0.0, None),
}

_EPS = 1e-6


def implausible(outputs):
    problems = []
    for name, value in outputs.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if not math.isfinite(value):
            problems.append("%s = %s (not a finite number)" % (name, value))
            continue
        lo, hi = PLAUSIBLE_RANGES.get(name, (None, None))
        if lo is not None and value < lo - _EPS:
            problems.append("%s = %s < %s" % (name, format(value, ".6g"), format(lo, "g")))
        if hi is not None and value > hi + _EPS:
            problems.append("%s = %s > %s" % (name, format(value, ".6g"), format(hi, "g")))
    return problems


# how many reads in a row must agree before we trust the NPV; a 0/missing value
# might just be the card still loading, so that one has to hold for longer
NPV_STABLE_READS = 3
NPV_ZERO_STABLE_READS = 40


def _money(text):
    text = text.replace("−", "-")  # unicode minus
    m = re.search(r"(-?)€\s*(-?[\d.,]+)\s*([KM]?)", text)
    if not m:
        return None
    val = float(m.group(2).replace(",", ""))
    val *= {"K": 1e3, "M": 1e6}.get(m.group(3), 1)
    if m.group(1) == "-":
        val = -abs(val)
    return val


def read_kpis(client, bid, *, with_npv=True):
    res = {}
    perf = client.get("building/%s/performance" % bid)
    for kpi in perf.get("performanceData", []):
        if kpi.get("kpiType") in PERFORMANCE_KPIS and kpi.get("value") is not None:
            key, scale = PERFORMANCE_KPIS[kpi["kpiType"]]
            res[key] = kpi["value"] * scale
    account = client.building(bid)["accountId"]
    env = client.get("building/environmentaloverview/%s/%s/%s" % (bid, account, quote(COMPLIANCE)))
    totals = {}
    for kpi in env["total"]["kpis"].get("globalWarmingPotentialTotal", []):
        ph = kpi["phase"]
        totals[ph] = totals.get(ph, 0.0) + (kpi.get("val") or 0.0)
    for phase, key in GWP_MODULES.items():
        if phase in totals:
            res["gwp_%s_t" % key] = totals[phase] / 1000
    modules = "A1-A3 A4-A5 B1-B5 C1-C4".split()
    if all(p in totals for p in modules):
        res["gwp_AC_module_sum_t"] = sum(totals[p] for p in modules) / 1000
    if with_npv:
        res["npv_eur"] = read_npv(client, bid)
    res["metric_source"] = "madaster-api:%s:%s" % (bid, COMPLIANCE)
    return res


def read_npv(client, bid):
    page = client.tab
    page.goto("%s/building/%s/financial" % (BASE, bid), wait_until="domcontentloaded")
    try:
        page.wait_for_load_state("networkidle", timeout=30_000)  # takes a while on this page
    except Exception:
        pass
    last, n_settled = None, 0
    for _ in range(120):  # 120 x 0.5 s = give up after a minute
        text = page.locator("main").inner_text() if page.locator("main").count() else ""
        m = re.search(r"Net Present Value \(NPV\)\s*End of life\s*([^\n]*€[^\n]*)", text)
        val = _money(m.group(1)) if m else None
        if val is not None and val == last:
            n_settled += 1
        else:
            n_settled = 0
        if n_settled >= (NPV_STABLE_READS if val else NPV_ZERO_STABLE_READS):
            return val
        last = val
        page.wait_for_timeout(500)
    raise TimeoutError("NPV card never settled (60s), last %r" % (last,))
