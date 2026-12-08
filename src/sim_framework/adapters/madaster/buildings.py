import os
import json
import yaml
from ...paths import DATA_DIR, RUNS_DIR

DATA = os.path.join(DATA_DIR, 'madaster')
RUNS = os.path.join(RUNS_DIR, 'madaster')
BASELINES = os.path.join(DATA, 'baselines')
REGISTRY = os.path.join(DATA, 'buildings.yaml')


def registry():
    """The list of onboarded buildings, or an empty one if there's no file yet"""
    reg = None
    if os.path.exists(REGISTRY):
        with open(REGISTRY, encoding="utf-8") as fp:
            reg = yaml.safe_load(fp)
    return reg or {"baselines": {}, "default": None}


def save_registry(reg):
    os.makedirs(DATA, exist_ok=True)
    with open(REGISTRY, "w", encoding="utf-8") as fp:
        yaml.safe_dump(reg, fp, sort_keys=False, allow_unicode=True)


def protected_objects():
    # buildings we must never write to
    ids = set()
    for info in registry().get('baselines', {}).values():
        ids |= set(info.get('protected') or [])
    return ids


def baseline(name=None):
    reg = registry()
    name = name or reg.get('default')
    if name and name in reg.get('baselines', {}):
        return {"name": name, **reg['baselines'][name]}
    raise KeyError("Baseline %r not in %s; "
                   "onboard it first (python -m sim_framework.adapters.madaster.onboard)" % (name, REGISTRY))


def default_baseline():
    return baseline(None)


def paths(name):
    res = {}
    for kind, ext in [('manifest', 'json'), ('snapshot', 'json.gz'), ('levers', 'yaml'), ('schema', 'yaml')]:
        res[kind] = os.path.join(BASELINES, "%s.%s.%s" % (name, kind, ext))
    return res


# names of the KPIs on the platform, and what we call them
PLATFORM_KPI_KEYS = {'Mass': 'mass_t', 'Circularity (MCI)': 'mci_pct', 'Detachability': 'detachability_pct'}
for phase in ('A1-A3', 'A4-A5', 'B1-B5', 'C1-C4', 'A-C', 'D', 'A-D'):
    PLATFORM_KPI_KEYS['GWP-total ' + phase] = 'gwp_' + phase.replace('-', '') + '_t'
PLATFORM_KPI_KEYS['GWP-total A-C (module sum)'] = 'gwp_AC_module_sum_t'
del phase


def reference_outputs(name):
    kpis = json.load(open(paths(name)['manifest'], encoding="utf-8"))['reference_kpis']
    return {PLATFORM_KPI_KEYS.get(k, k): v for k, v in kpis.items()}
