import csv
import json
import math
import os

from sim_framework.explorer.what_if import is_num, t975


def _same(x, y):
    if is_num(x) and is_num(y):
        fx, fy = float(x), float(y)
        return abs(fx - fy) <= 1e-9 * max(1.0, abs(fx))
    return x == y


def _rows(folder):
    for fn in ("runs.csv", "results.csv"):
        path = os.path.join(folder, fn)
        if os.path.exists(path):
            with open(path, encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))
    return []


CHECKS_OFF_MARK = "checks off"


def _checks_off(runs_root, run_ids):
    # None if a provenance file is missing, then we just don't know
    for rid in run_ids:
        path = os.path.join(runs_root, 'provenance', '%s.json' % rid)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            notes = json.load(f).get("notes") or []
        if not isinstance(notes, list):
            notes = [notes]
        if CHECKS_OFF_MARK in ' '.join(map(str, notes)):
            return True
    return False


def _stats(xs):
    n = len(xs)
    mean = sum(xs) / n
    ret = {'mean': mean, "n": n}
    if n > 1:
        sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1))
        half = t975(n - 1) * sd / math.sqrt(n)
        ret['lo'], ret['hi'] = mean - half, mean + half
        # how many seeds go the same way as the mean
        ret['same_sign'] = len([x for x in xs if x != 0 and (x > 0) == (mean > 0)]) if mean else None
    return ret


def find_breakdown(runs_root, base_name, alt_name, base_params, alt_params, run_length=None, warmup=None,
                   default_warmup=None):
    # a study matches only at the same run length and warm-up; one saved without a warm-up ran with
    # the adapter's default (default_warmup)
    root = os.path.join(runs_root, 'studies')
    if not os.path.isdir(root):
        return None
    changes = {k: v for k, v in alt_params.items() if not _same(base_params.get(k), v)}
    if len(changes) < 2:  # need two or more to split into singles + interaction
        return None
    label = '%s_vs_%s_breakdown' % (base_name, alt_name)
    best = None
    for sid in sorted(os.listdir(root)):
        folder = os.path.join(root, sid)
        fn = os.path.join(folder, "study.json")
        if not os.path.exists(fn):
            continue
        with open(fn, encoding='utf-8') as f:
            study = json.load(f)
        spec = study['spec']
        if study.get('label') != label or study.get("status") != "done" or study.get('failed') \
                or not spec.get('variants'):
            continue
        # the study's base can't disagree with the base we were asked about
        study_base = spec.get("base") or {}
        if any(k in study_base and not _same(study_base[k], v) for k, v in base_params.items()):
            continue
        variants = [(str(n), dict(d)) for n, d in spec['variants']]
        final = variants[-1][1]
        # last variant = the whole alt change, nothing more, nothing less
        if set(final) != set(changes):
            continue
        if not all(_same(final[k], changes[k]) for k in changes):
            continue
        if (spec.get("run_length") or 0) != (run_length or 0):
            continue
        spec_warmup = spec["warmup"] if spec.get("warmup") is not None else default_warmup
        if (spec_warmup or 0) != (warmup or 0):
            continue
        rows = [r for r in _rows(folder) if r.get("status", 'OK') == "OK"]
        ids = [r['run_id'] for r in rows if r.get("run_id")]
        # only runs that had the checks on
        if not rows or _checks_off(runs_root, ids) is not False:
            continue
        key = (int(spec.get("repeats") or 1), sid)  # most repeats, then the newest study
        if best is None or key > best[0]:
            best = (key, sid, spec, variants, rows)
    if best is None:
        return None
    return _effects(*best[1:])


def _float(v):
    if v in (None, "") or isinstance(v, bool):
        return None
    if str(v) in ("True", "False"):  # numpy.bool_ isn't a bool
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _effects(sid, spec, variants, rows):
    singles = variants[:-1]
    combined = variants[-1][0]
    used = set()
    for _, d in variants:
        used.update(d)
    metrics = [m for m in (spec.get("metrics") or []) if m not in used]
    if not metrics:
        exclude = used | {"label", "status", "run_id", "seed", "rep"}
        metrics = [c for c in rows[0] if c not in exclude]

    data = {(r["label"], r.get('seed')): r for r in rows}

    def seed_key(s):
        return (True, 0) if s is None else (False, _float(s) or 0)
    seeds = sorted({s for _, s in data}, key=seed_key)
    labels = ["base"] + [n for n, _ in singles] + [combined]

    ret = {}
    for metric in metrics:
        base_vals, interactions, totals = [], [], []
        single_effects = {n: [] for n, _ in singles}
        for seed in seeds:
            vals = {lb: _float(data.get((lb, seed), {}).get(metric)) for lb in labels}
            if None in vals.values():
                continue
            base = vals["base"]
            base_vals.append(base)
            tol = 1e-9 * max(1., abs(base))
            effs = {}
            for n, _ in singles:
                d = vals[n] - base
                effs[n] = 0.0 if abs(d) < tol else d
                single_effects[n].append(effs[n])
            total = vals[combined] - base
            rest = total - sum(effs.values())
            totals.append(0.0 if abs(total) < tol else total)
            interactions.append(0.0 if abs(rest) < tol else rest)
        if base_vals:
            ret[metric] = {"base": _stats(base_vals),
                           "effects": [{"variant": n, "change": d, **_stats(single_effects[n])}
                                       for n, d in singles],
                           "interaction": _stats(interactions), "total": _stats(totals)}
    return {"study_id": sid, "repeats": int(spec.get("repeats") or 1),
            "seeds": spec.get("seeds"), "outputs": ret}
