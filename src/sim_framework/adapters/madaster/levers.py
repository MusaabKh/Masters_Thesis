import json
import math
from dataclasses import dataclass, field as dc_field

import yaml

from .platform import PERCENT_FIELDS
from .state import edit_records, read_items


@dataclass
class Lever:
    name: str
    action: str
    selector: dict
    baseline_value: object
    field: str = None
    cast: str = 'float'  # int or float, for edit levers
    api_scale: float = 1.0  # multiply by this before sending to the platform
    values: dict = dc_field(default_factory=dict)
    patterns: dict = dc_field(default_factory=dict)
    section: str = ""
    label: str = ""
    keys: list = dc_field(default_factory=list)

    def fields(self):
        """Fields of the elements/layers that this lever changes"""
        if self.action == 'relink':
            return ['commodityId']
        if self.action == 'exclude':
            return ['isExcluded']
        if self.action != 'edit_pattern':
            return [self.field]
        names = set()
        for pattern in self.patterns.values():
            names.update(pattern)
        return sorted(names)


def load_spec(path):
    spec = yaml.safe_load(open(path, encoding="utf-8")) or {}
    if 'levers' not in spec:
        raise ValueError("%s: not a generated lever file (no 'levers' key)" % path)
    return spec.get('meta') or {}, spec['levers'] or {}


ACTIONS = ('relink', 'edit', 'edit_pattern', 'scale', 'exclude')


def choice_labels(path):
    """Readable names of the alternatives for each relink lever"""
    labels = {}
    for key, item in load_spec(path)[1].items():
        alternatives = (item.get('source') or {}).get('alternatives') or {}
        if item.get('action') != 'relink' or not alternatives:
            continue
        # stored as "name [database] (search ...)", we only want the name
        labels[key] = {k: " ".join(str(v).split(" [")[0].split()) for k, v in alternatives.items()}
    return labels


def _matches(a, b):
    if isinstance(a, bool):  # True == 1, so check bools first
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=1e-6, abs_tol=1e-9)
    return a == b


class LeverSet:
    def __init__(self, snapshot, spec_path):
        self.snapshot = snapshot
        self.levers = {}
        for name, cfg in load_spec(spec_path)[1].items():
            if cfg.get('enabled') is False:
                continue
            if cfg['action'] not in ACTIONS:
                raise ValueError("lever %s: don't know action %r" % (name, cfg['action']))
            lever = Lever(name, cfg['action'], cfg['selector'], cfg['baseline_value'], cfg.get('field'),
                          cfg.get('cast', 'float'), float(cfg.get('api_scale', 1.0)),
                          dict(cfg.get('values') or {}), dict(cfg.get('patterns') or {}),
                          cfg.get('section', ''), cfg.get('label', name))
            if lever.action == 'edit' and lever.field in PERCENT_FIELDS and lever.api_scale != 0.01:
                raise ValueError("Lever %s: %s is a fraction in the API; the lever is in percent "
                                 "and needs api_scale: 0.01 (regenerate the lever file)" % (name, lever.field))
            if lever.action == 'edit_pattern':
                bad = set(lever.fields()) & set(PERCENT_FIELDS)
                if bad:
                    raise ValueError("Lever %s: patterns can't set fraction fields "
                                     "%s; use an edit lever with api_scale: 0.01" % (name, sorted(bad)))
            keys = self._resolve(lever.selector)
            if lever.action == 'scale':
                # can't scale a missing or zero quantity
                keys = [key for key in keys if snapshot.items[key]['fields'].get(lever.field) not in (None, 0)]
            lever.keys = keys
            if not keys:
                raise ValueError("Lever %s: selector matches no element in snapshot %s" % (name, snapshot.name))
            self.levers[name] = lever
        self._check_overlaps()

    def _resolve(self, sel):
        products = set(sel.get('baseline_product') or [])
        want_layers = sel.get('level', 'element') == 'layer'
        files = sel.get('file')
        if isinstance(files, str):  # one file given as a plain string
            files = {files}
        else:
            files = set(files or [])
        selected = []
        for key, item in self.snapshot.items.items():
            if files and item['file'] not in files:
                continue
            if item['layer'] != want_layers:
                continue
            if not products or item['fields']['commodityId'] in products:
                selected.append(key)
        return sorted(selected)

    def _check_overlaps(self):
        # two levers writing the same field of the same element would fight each other
        used_by = {}
        for lever in self.levers.values():
            for fld in lever.fields():
                for key in lever.keys:
                    if (key, fld) in used_by:
                        raise ValueError("%s and %s clash: both write %s on %s"
                                         % (used_by[key, fld], lever.name, fld, key))
                    used_by[key, fld] = lever.name

    def describe(self):
        res = {}
        for key, lever in self.levers.items():
            choices = None
            if lever.action == 'relink':
                choices = list(lever.values)
            elif lever.action == 'edit_pattern':
                choices = list(lever.patterns)
            res[key] = {"label": lever.label, "section": lever.section, "action": lever.action,
                        "field": ", ".join(lever.fields()), "elements": len(lever.keys), "choices": choices}
        return res

    def targets(self, values):
        """For a dict of lever settings, work out the wanted fields of every affected element and layer"""
        targets = {}
        for name, lever in self.levers.items():
            value = values.get(name, lever.baseline_value)
            is_baseline = _matches(value, lever.baseline_value)
            action = lever.action
            for key in lever.keys:
                existing = self.snapshot.items[key]['fields']
                change = targets.setdefault(key, {})
                if action == 'exclude':
                    change['isExcluded'] = True if value else existing['isExcluded']
                elif action == 'relink':
                    change['commodityId'] = existing['commodityId'] if is_baseline else lever.values[str(value)]
                elif action == 'scale':
                    quantity = existing[lever.field]
                    change[lever.field] = quantity if is_baseline else round(quantity * float(value), 6)
                elif action == 'edit':
                    new_value = int(round(float(value))) if lever.cast == 'int' else float(value)
                    if lever.api_scale != 1.0:
                        new_value = round(new_value * lever.api_scale, 8)
                    change[lever.field] = existing[lever.field] if is_baseline else new_value
                elif action == 'edit_pattern':
                    if is_baseline:
                        for fld in lever.fields():
                            change[fld] = existing[fld]
                        continue
                    pattern = lever.patterns[str(value)]
                    for fld in lever.fields():
                        change[fld] = pattern.get(fld, existing[fld])
        return targets

    def all_keys(self):
        keys = set()
        for lever in self.levers.values():
            keys.update(lever.keys)
        return sorted(keys)

    def apply(self, client, journal, values, log=print, current=None):
        """Put the building into the given lever settings, only touching what differs"""
        snap = self.snapshot
        wanted = self.targets(values)
        if current is None:
            current = read_items(client, snap, wanted)
        relinks, excludes, edits = {}, {}, {}
        changed = set()
        for key, target in wanted.items():
            now = current[key]['fields']
            elem = snap.items[key]
            link = (elem['id'], elem['top'])
            if 'commodityId' in target and now.get('commodityId') != target['commodityId']:
                relinks.setdefault((elem['file'], target['commodityId']), []).append(link)
                changed.add(key)
            if 'isExcluded' in target:
                is_excluded = bool(target['isExcluded'])
                if bool(now.get('isExcluded')) != is_excluded:
                    excludes.setdefault((elem['file'], is_excluded), []).append(link)
                    changed.add(key)
            edit = {}
            for fld, val in target.items():
                if fld not in ('commodityId', 'isExcluded') and not _matches(now.get(fld), val):
                    edit[fld] = val
            if edit:
                edits.setdefault(json.dumps(edit, sort_keys=True), []).append(key)
                changed.add(key)
        if not changed:
            return {"changed": 0}
        changed = sorted(changed)
        entry = journal.begin(snap.object_id, 'apply', changed, {"values": dict(values)})
        for (fname, parentid), links in relinks.items():
            client.relink(snap.object_id, snap.files[fname], links, parentid)
        for (fname, excluded), links in excludes.items():
            client.set_excluded(snap.object_id, snap.files[fname], links, excluded)
        for blob, keys in edits.items():
            for fname, records in edit_records(client, snap, keys).items():
                client.edit(snap.object_id, snap.files[fname], records, json.loads(blob))
        nrelink = sum(len(v) for v in relinks.values())
        nexcl = sum(len(v) for v in excludes.values())
        nedit = sum(len(v) for v in edits.values())
        journal.done(entry, relinked=nrelink, excluded=nexcl, edited=nedit)
        log("  applied: %d element(s) changed (%d relinked, %d in/excluded, %d edited)"
            % (len(changed), nrelink, nexcl, nedit))
        return {"changed": len(changed), "keys": changed}

    def observe(self, items):
        """Look at the elements of each lever and work out which setting it is at now"""
        out = {}
        for lever_id, lever in self.levers.items():
            action = lever.action
            seen = set()
            for key in lever.keys:
                now, then = items[key]['fields'], self.snapshot.items[key]['fields']
                if action == 'exclude':
                    seen.add(bool(now['isExcluded']) and not bool(then['isExcluded']))
                elif action == 'scale':
                    quantity = now[lever.field]
                    seen.add(None if quantity is None else round(quantity / then[lever.field], 4))
                elif action == 'relink':
                    parentid = now['commodityId']
                    if parentid == then['commodityId']:
                        seen.add(lever.baseline_value)
                        continue
                    names = [opt for opt, pid in lever.values.items() if pid == parentid]
                    seen.add(names[0] if names else "unknown:%s" % parentid)
                elif action == 'edit':
                    value = now[lever.field]
                    if _matches(value, then[lever.field]):
                        seen.add(lever.baseline_value)
                    elif isinstance(value, (int, float)):
                        seen.add(round(value / lever.api_scale, 6))
                    else:
                        seen.add(value)
                elif action == 'edit_pattern':
                    now_vals = {fld: now[fld] for fld in lever.fields()}
                    if all(_matches(now_vals[fld], then[fld]) for fld in now_vals):
                        seen.add(lever.baseline_value)
                        continue
                    label = "unknown"
                    for pname, pattern in lever.patterns.items():
                        if all(_matches(now_vals[fld], pattern.get(fld, then[fld])) for fld in now_vals):
                            label = pname
                            break
                    seen.add(label)
            # elements disagree, so no single setting
            out[lever_id] = seen.pop() if len(seen) == 1 else None
        return out
