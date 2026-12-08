from pathlib import Path
from typing import Any, Mapping

import re
from dataclasses import dataclass
from sim_framework.paths import DATA_DIR

from sim_framework.explorer.what_if import is_num
PROMPTS_DIR = DATA_DIR / "insights" / "prompts"

@dataclass(frozen= True)
class Prompt:
    name: str
    system: str | None
    user_template: str
    source_path: Path

    def render(self, context):
        bits = context
        if (self.system):
            sys_out = self.system.format_map(_SafeDict(bits))
        else:
            sys_out = None
        user_out = self.user_template.format_map(
            _SafeDict(bits))
        return sys_out, user_out


class _SafeDict(dict):
    def __missing__(self, key):
        missing_token = "{" + key + "}"
        return missing_token

def list_prompts():
    stems = [pth.stem for pth in PROMPTS_DIR.glob("*.txt")]
    return sorted(stems)


def load_prompt(name):
    promptPath = PROMPTS_DIR / f"{name}.txt"
    if not promptPath.exists():
        raise FileNotFoundError(
            f"no prompt {name!r} - have {list_prompts()}"
        )
    text = promptPath.read_text(encoding="utf-8")
    sys_text, user_part = _split_blocks(text)
    return Prompt(
        name=name,
        system=sys_text,
        user_template=user_part,
        source_path=promptPath,
    )


_BLOCK_RE = re.compile(r"^---\s*(system|user)\s*---\s*$", re.IGNORECASE | re.MULTILINE)


def _split_blocks(raw):
    found = list(_BLOCK_RE.finditer(raw))
    if (not found):
        return None, raw.strip()
    sections = {}
    for n, hit in enumerate(found):
        label = hit.group(1).lower()
        s = hit.end()
        e = found[n + 1].start() if n + 1 < len(found) else len(raw)
        sections[label] = raw[s:e].strip()
    return sections.get("system"), sections.get("user", "").strip()


def render_single_scenario_context(
    scenario,
    *,
    simulator_name,
    schema=None,
    metric_labels=None,
    hidden_outputs=(),
):
    nm = scenario.get("name", "<unnamed>")
    parms = scenario.get("params") or {}
    outs = scenario.get("outputs") or {}
    info = scenario.get("metadata") or {}
    shown = _shown_outputs(outs, hidden_outputs)
    defaults = _schema_defaults(schema)
    saved_shown = list(shown)

    out = {
        "simulator_name": simulator_name,
        "scenario_name": str(nm),
        "params_block": _bullet_dict(parms),
        "outputs_block": _bullet_dict(_numeric_only(outs)),
    }
    if info:
        out["metadata_block"] = _bullet_dict(info)
    else:
        out["metadata_block"] = "(none)"
    out["settings_block"] = _labelled_settings(parms, schema)
    if defaults:
        out["changed_from_defaults_block"] = _labelled_changes(defaults, parms, schema)
    else:
        out["changed_from_defaults_block"] = "(no defaults known)"
    out["outputs_labelled_block"] = _labelled_outputs(shown, metric_labels)
    out["run_block"] = _run_block(info)
    return out


def render_comparison_context(
    baseline,
    alternative,
    *,
    simulator_name,
    schema=None,
    metric_labels=None,
    hidden_outputs=(),
    breakdown=None,
):
    base_parms = baseline.get("params") or {}
    alt_parms = alternative.get("params") or {}
    base_outs = _numeric_only(baseline.get("outputs") or {})
    alt_outs = _numeric_only(alternative.get("outputs") or {})
    base_meta = baseline.get("metadata") or {}
    alt_meta = alternative.get("metadata") or {}
    shown = _shown_outputs(base_outs, hidden_outputs)
    shown_alt = _shown_outputs(alt_outs, hidden_outputs)

    res = {
        "simulator_name": simulator_name,
        "baseline_name": str(baseline.get("name", "baseline")),
        "alt_name": str(alternative.get("name", "alternative")),
        "baseline_params_block": _bullet_dict(base_parms),
        "alt_params_block": _bullet_dict(alt_parms),
        "baseline_outputs_block": _bullet_dict(base_outs),
        "alt_outputs_block": _bullet_dict(alt_outs),
        "param_deltas_block": _diff_dict(base_parms, alt_parms, only_changed=True),
        "output_deltas_block": _diff_dict(base_outs, alt_outs, only_changed=False),
        "baseline_metadata_block": _bullet_dict(base_meta) or "(none)",
        "alt_metadata_block": _bullet_dict(alt_meta) or "(none)",
        "param_changes_block": _labelled_changes(base_parms, alt_parms, schema),
        "baseline_settings_block": _labelled_settings(base_parms, schema),
        "output_changes_block": _labelled_output_changes(shown, shown_alt, metric_labels),
        "run_comparability_block": _comparability_block(base_meta, alt_meta),
        "breakdown_block": _breakdown_block(breakdown, schema, metric_labels, hidden_outputs),
    }
    return res

_MAX_BREAKDOWN_OUTPUTS = 8


def _stat(s, reps):
    txt = _num(s["mean"], sign=True)
    lo_val = s.get("lo")
    if reps > 1 and lo_val != None:
        txt += f" (95 % CI {_num(s['lo'], sign=True)} to {_num(s['hi'], sign=True)}"
        same_sign_val = s.get("same_sign")
        if same_sign_val != None:
            txt += f"; same sign in {s['same_sign']} of {s['n']} seeds"
        txt += ")"
    return txt

def _breakdown_block(bd, schema, labels,
                     hidden):
    if not bd or not bd.get("outputs"):
        return ("No breakdown study is saved for this pair, so the effect of each input on its own is not "
                "known. Do not attribute the output changes to individual inputs; say that a breakdown "
                "(Compare tab: \"Run the breakdown\") would be needed.")
    n_reps = int(bd.get("repeats") or 1)
    hidden = set(hidden or ())
    kept = {}
    for out_key, out_val in bd["outputs"].items():
        if out_key not in hidden:
            kept[out_key] = out_val

    def impact(o):
        base = abs(o["base"]["mean"]) or 1.0
        return abs(o['total']["mean"]) / base

    ranked = []
    for out_key in sorted(kept, key=lambda m: -impact(kept[m])):
        out_val = kept[out_key]
        if out_val["total"]["mean"] != 0 or any(effect["mean"] for effect in out_val['effects']):
            ranked.append(out_key)
    top, extra = ranked[:_MAX_BREAKDOWN_OUTPUTS], ranked[_MAX_BREAKDOWN_OUTPUTS:]
    if n_reps > 1:
        seed_txt = ', '.join(map(str, bd.get('seeds') or []))
        basis = (f"means over {n_reps} seeds ({seed_txt}), each effect computed per "
                 f"seed, with 95 % confidence intervals")
    else:
        basis = "one run per configuration"
    rows = [f"Breakdown study {bd['study_id']}: the base run, each change alone, and all changes together, "
            f"all from the same base ({basis}). Effect of a change = its run minus the base run. "
            f"Interaction = all together minus the base minus the sum of the single effects."]
    for out_key in top:
        out_val = kept[out_key]
        rows.append(f"\n{_out_label(out_key, labels)}: base {_num(out_val['base']['mean'])}")
        for chg in out_val["effects"]:
            cause = chg["variant"]
            if len(chg["change"]) == 1:
                pk, pv = next(iter(chg["change"].items()))
                cause = f"{_head(_param(schema, pk), pk)} → {_value(_param(schema, pk), pv)}"
            rows.append(f"- {cause}, alone: {_stat(chg, n_reps)}")
        rows.append(f"- Interaction: {_stat(out_val['interaction'], n_reps)}")
        rows.append(f"- All changes together: {_stat(out_val['total'], n_reps)}")
    if extra:
        # cap keeps the block readable
        names = []
        for extra_key in extra:
            names.append(_out_label(extra_key, labels))
        rows.append(f"\n({len(extra)} further outputs changed less: " + ", ".join(names) + '.)')
    return "\n".join(rows)


_RUN_FIELDS=("scenario", "run_length", "time_unit", "warmup", "seed", "seeds", 'repeats')


def _param(schema, name):
    if schema is None:
        return None
    try:
        schemaNames = schema.names()
        if name in schemaNames:
            return schema.get(name)
        return None
    except Exception:
        return None


def _schema_defaults(schema):
    try:
        if schema is not None:
            out= dict(schema.defaults())
        else:
            out = {}
    except Exception:
        out = {}
    return out


def _value(p, v):
    if p is not None and getattr(p, "dtype", "") == "enum":
        try:
            return p.choice_name(v)
        except Exception:  # choice_name can fail
            return str(v)
    else:
        if isinstance(v, bool):
            return "yes" if v else "no"
        if isinstance(v, (int, float)):
            return _num(v)
        return str(v)


def _num(v, sign=False):
    s = '+' if sign else ""
    if float(v).is_integer():
        return f"{int(v):{s},}"
    av = abs(v)
    if av >= 1000:
        tmp = f"{v:{s},.1f}"
    elif av >= 1:
        tmp = f"{v:{s},.2f}"
    else:
        tmp = f"{v:{s}.4g}"
        if "e" in tmp:
            tmp = f"{v:{s}.10f}"
        else:
            return tmp
    return tmp.rstrip("0").rstrip(".")


def _head(p, name):
    if p is None:
        return name
    display = getattr(p, "label", "") or name
    unit_val = getattr(p, "unit", '') or ""
    if unit_val:
        return f"{display} [{unit_val}]"
    return display


def _labelled_settings(params, schema):
    if not params:
        return '(none)'
    lines = []
    for i, (name, param) in enumerate(params.items()):
        schema_param = _param(schema, name)
        # dash prefix added here so empty names still render as a bullet
        lines.append(f"- {_head(schema_param, name)}: {_value(schema_param, param)}")
    return "\n".join(lines)


def _labelled_changes(a, b, schema):
    rows = []
    keys = sorted(set(a) | set(b))
    idx = 0
    while idx < len(keys):
        field = keys[idx]
        before = a.get(field)
        after = b.get(field)
        if before != after:
            spec = _param(schema, field)
            numeric = is_num(before) and is_num(after)
            if numeric:
                delta_txt = f"  (change {_num(after - before, sign=True)})"
            else:
                delta_txt = ""
            rows.append(
               f"- {_head(spec, field)}: {_value(spec, before)} → {_value(spec, after)}{delta_txt}")
            # schema may omit a description
            if spec is not None:
                note = (getattr(spec, "description", "") or "").strip()
            else:
                note = ""
            if note:
                rows.append(f"  Meaning: {note}")
        idx += 1
    if rows:
        result = "\n".join(rows)
    else:
        result = "(no changes)"
    return result


def _shown_outputs(outputs, hidden):
    if hidden is None:
        hidden = ()
    skip = set(hidden)
    numeric = _numeric_only(outputs)
    kept = {}
    for name in numeric:
        if name not in skip:
            kept[name] = numeric[name]
    return kept


def _out_label(k, labels):
    label_map = labels or {}
    # outVal = labels.get(k) if labels else None
    outVal = label_map.get(k)
    if not outVal: outVal=k
    return outVal


def _labelled_outputs(outputs, labels):
    if not outputs:
        return "(none)"

    lns = [f"- {_out_label(k, labels)}: {_value(None, v)}" for k, v in outputs.items()]
    return "\n".join(lns)


def _labelled_output_changes(a, b, labels):
    row_list = []
    for key in a:
        if key in b:
            row_list.append(key)
    for key in b:
        if key not in a:
            row_list.append(key)
    for key in a:
        if key not in b:
            row_list.append(key)
    lns = []
    for the_row in row_list:
        v = a.get(the_row)
        w = b.get(the_row)
        if v is None or w is None:
            lns.append(f"- {_out_label(the_row, labels)}: {_value(None, v)} → {_value(None, w)}")
            continue
        delta = w - v
        pct = ""
        if v:
            pct = f", {100 * delta / abs(v):+,.1f} %"
        lns.append(f"- {_out_label(the_row, labels)}: {_value(None, v)} → {_value(None, w)}"
                   f"  (change {_num(delta, sign=True)}{pct})")
    if lns:
        return "\n".join(lns)
    return "(none)"


def _run_block(meta):
    fields = {}
    for name in _RUN_FIELDS:
        if meta.get(name) not in (None, "", 0, 0.0):
            fields[name] = meta[name]
    if not fields.get('time_unit'):
        fields.pop("run_length", None)  # meaningless without a time unit
        fields['clock'] = "none (the simulator computes its result without simulated time)"
    parts = []
    idx = 0
    keys = list(fields)
    while idx < len(keys):
        k = keys[idx]
        parts.append(f"- {k}: {_value(None, fields[k])}")
        idx += 1
    return "\n".join(parts)


def _comparability_block(ma, mb):
    changed = []
    for run_field in _RUN_FIELDS:
        if ma.get(run_field) != mb.get(run_field):
            changed.append(run_field)
    if changed:
        lines = ["The two results differ in how they were measured:"]
        for run_field in changed:
            va = _value(None, ma.get(run_field))
            vb = _value(None, mb.get(run_field))
            lines.append(f"- {run_field}: {va} vs {vb}")
        return "\n".join(lines)
    return "Both results were measured under the same conditions:\n" + _run_block(ma)


def _numeric_only(d):
    out = {}
    entries = list(d.items())
    pos = 0
    while pos < len(entries):
        key, val = entries[pos]
        skip = isinstance(val, bool)
        if not skip and isinstance(val, (int, float)):
            out[key] = val
        pos += 1
    return out

def _bullet_dict(d):
    if d:
        lst = []
        for k, v in d.items():
            # floats get trimmed so 0.30000000000004 stays readable
            if isinstance(v, float):
                txt = f"{v:.4g}"
            else:
                txt = str(v)
            lst.append(f"- {k}: {txt}")
        res = "\n".join(lst)
    else:
        res = "(none)"
    return res


def _diff_dict(
    a,b, *, only_changed
):
    lst = sorted(set(a) | set(b))
    out = []
    i = 0
    while i < len(lst):
        k = lst[i]
        p = a.get(k)
        q = b.get(k)
        if not isinstance(p, (int, float)) or not isinstance(q, (int, float)):
            if not (only_changed and p == q):
                out.append(f"- {k}: {p} → {q}")
            i += 1
            continue
        delta = q - p
        if not (only_changed and abs(delta) < 1e-9):
            if isinstance(p, float) or isinstance(q, float):
                # .4g keeps long floats readable
                out.append(f"- {k}: {p:.4g} → {q:.4g}  (Δ {delta:+.4g})")
            else:
                out.append(f"- {k}: {p} → {q}  (Δ {delta:+})")
        i += 1
    if len(out) == 0:
        return "(no changes)"
    return "\n".join(out)
