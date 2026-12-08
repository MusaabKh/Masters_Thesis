import argparse
import collections
import datetime as dt
import hashlib
import os
import re
import sys
from functools import partial
from operator import itemgetter

import yaml

from . import buildings, enums
from .catalogue import alternatives, product_facts
from .platform import PERCENT_FIELDS, MadasterClient
from .state import Snapshot

TEMPLATES = os.path.join(buildings.DATA, 'lever_templates.yaml')
DETACH_FIELDS = list(enums.FIELD_OF.values())


def slug(s, n=40):
    s = re.sub(r'[^a-z0-9]+', '_', s.lower()).strip('_')[:n]
    return s or 'x'


def groups_of(snap):
    groups = {}
    for item in snap.items.values():
        fields = item['fields']
        pid = fields.get('commodityId')
        if not pid:
            continue
        level = 'layer' if item['layer'] else 'element'
        key = item['file'], level, pid
        if key not in groups:
            groups[key] = dict(file=item['file'], level=level, product=pid, n=0,
                               volume=0.0, area=0.0, length=0.0, rated=0)
        grp = groups[key]
        grp['n'] += 1
        grp['volume'] += fields.get('volume') or 0
        grp['area'] += fields.get('area') or 0
        grp['length'] += fields.get('length') or 0
        # counts as rated once any detach field has a real value
        if any(fields.get(f) not in (None, 0) for f in DETACH_FIELDS):
            grp['rated'] += 1
    return list(groups.values())


def _prepare_groups(all_groups, unit_map, tmpl_cfg, client):
    for grp in all_groups:
        facts = product_facts(client, grp['product'])
        grp['facts'] = facts
        grp['unit'] = unit_map.get(facts['unit_type'], str(facts['unit_type']))

    def qty_of(grp):
        return dict(Volume=grp['volume'], Area=grp['area'], Length=grp['length']).get(grp['unit'], grp['n'])

    total_by_unit = collections.Counter()
    for grp in all_groups:
        total_by_unit[grp['unit']] += qty_of(grp)

    # share of each group in the total for its unit
    for grp in all_groups:
        total = total_by_unit[grp['unit']]
        grp['share'] = qty_of(grp) / total if total else 0.0

    min_share = tmpl_cfg['groups']['min_share']
    min_items = tmpl_cfg['groups']['min_items']
    big_groups = [g for g in all_groups if g['share'] >= min_share and g['n'] >= min_items]
    big_groups.sort(key=itemgetter('share'), reverse=True)
    return all_groups, big_groups


def make_qty(grp, t, *, make_name, blurb, pick_args):
    fieldname = t['unit_fields'].get(grp['unit'])
    if grp['level'] not in t['levels'] or not fieldname or not grp.get(fieldname):
        return
    lo, hi = t['range']
    name = '%s: %s factor' % (grp['facts']['name'], fieldname)
    source = dict(group=blurb(grp), baseline_total=round(grp[fieldname], 3))
    spec = dict(action='scale', section=t['section'], label=name, selector=pick_args(grp),
                field=fieldname, baseline_value=1.0, source=source)
    description = 'Scale the %s of %s; 1 = as built (%.1f in total).' % (
        fieldname, blurb(grp), grp[fieldname])
    param = dict(label=name, dtype='float', minimum=lo, maximum=hi, default=1.0,
                 tolerance=0.001, unit=u'×', description=description)
    return make_name('qty', grp), spec, param


def make_remove(grp, t, *, make_name, blurb, pick_args, keyword_hit):
    if grp['level'] not in t['levels'] or not keyword_hit(grp, t['keywords']):
        return
    name = 'Leave out: ' + grp['facts']['name']
    spec = dict(action='exclude', section=t['section'], label=name, selector=pick_args(grp),
                baseline_value=False, source=dict(group=blurb(grp)))
    param = dict(label=name, dtype='bool', default=False,
                 description='Exclude %s from the calculation.' % blurb(grp))
    return make_name('remove', grp), spec, param


def _build_levers(shot, all_groups, big_groups, tmpl_cfg, file_paths,
                  bldg_life, client, search, log):
    at_element_level = set(g['product'] for g in all_groups if g['level'] == 'element')
    also_layer = set(g['product'] for g in all_groups
                     if g['level'] == 'layer' and g['product'] in at_element_level)

    def make_name(prefix, grp):
        name = prefix + '__' + slug(grp['facts']['name'])
        if grp['product'] in also_layer:
            name += '__' + grp['level']
        if grp['file'] != 'IFC':
            name += '__' + slug(grp['file'])
        return name

    def blurb(grp):
        return "%s (%ss in %s: %s, %.1f %% of the building's %s products)" % (
            grp['facts']['name'], grp['level'], grp['file'], grp['n'],
            grp['share'] * 100, grp['unit'].lower())

    def pick_args(grp):
        return dict(file=grp['file'], level=grp['level'], baseline_product=[grp['product']])

    def keyword_hit(grp, words):
        name = grp['facts']['name'].lower()
        return any(w in name for w in words)

    levers = {}
    parameters = []

    def register(name, spec, param):
        levers[name] = spec
        parameters.append(dict(name=name, **param))

    def make_swap(grp, t):
        if grp['level'] not in t['levels'] or not search:
            return
        same_db = [grp['facts']['database']] if t.get('prefer_same_database') else None
        choices = alternatives(client, shot.object_id,
                               shot.files[grp['file']],
                               grp['product'],
                               families=t.get('families'),
                               exclude_words=t.get('exclude_words'),
                               prefer_databases=same_db,
                               max_results=t['max_choices'])
        if not choices:
            return
        values, descriptions, short_names = {}, {}, {}
        for choice in choices:
            key = slug(choice['name'], 30)
            while key in values or key == 'baseline':  # keep keys unique
                key += '_'
            values[key] = choice['id']
            descriptions[key] = "%s [%s] (search '%s')" % (choice['name'], choice['database'], choice['query'])
            short_names[key] = ' '.join(choice['name'].split())  # squash runs of spaces
        name = grp['facts']['name'] + ': product'
        spec = dict(action='relink', section=t['section'], label=name, selector=pick_args(grp),
                    baseline_value='baseline', values=values)
        spec['source'] = dict(group=blurb(grp), alternatives=descriptions)
        param = dict(label=name, dtype='enum', choices=['baseline'] + list(values), default='baseline',
                     choice_labels=short_names,
                     description='Relink %s to a validated alternative (active, EN 15804+A2, '
                                 'same unit type).' % blurb(grp))
        return make_name('swap', grp), spec, param

    def make_reuse_factory(prefix, what):
        # same lever for both reuse fields, only the name and wording differ
        def builder(grp, t):
            if grp['level'] not in t['levels'] or not keyword_hit(grp, t['keywords']):
                return
            name = '%s: %s' % (grp['facts']['name'], what)
            spec = dict(action='edit', section=t['section'], label=name, selector=pick_args(grp),
                        field=t['field'], baseline_value=0.0, source=dict(group=blurb(grp)))
            if t['field'] in PERCENT_FIELDS:
                # lever is a percent, the API wants a fraction
                spec['api_scale'] = 0.01
            lo, hi = t['range']
            param = dict(label=name, dtype='float', minimum=lo, maximum=hi, default=0.0,
                         tolerance=0.01, unit=t.get('unit'),
                         description="%s on %s, in %% as in Madaster's Edit dialog. "
                                     "0 = as built (field empty)." % (what.capitalize(), blurb(grp)))
            return make_name(prefix, grp), spec, param
        return builder

    def make_life(grp, t):
        life = grp['facts']['lifespan']
        if grp['level'] not in t['levels'] or not life:
            return
        if t.get('only_below_building_lifespan') and bldg_life and life >= bldg_life:
            return
        factor_lo, factor_hi = t['range_factor'][0], t['range_factor'][1]
        lo = max(1, int(round(life * factor_lo)))
        hi = int(round(life * factor_hi))
        if t.get('cap_at_building_lifespan') and bldg_life:
            hi = min(hi, int(bldg_life))
        years = int(life)
        name = grp['facts']['name'] + ': lifespan'
        spec = dict(action='edit', section=t['section'], label=name, selector=pick_args(grp),
                    field=t['field'], cast=t.get('cast', 'float'), baseline_value=years,
                    source=dict(group=blurb(grp), product_lifespan=life, building_lifespan=bldg_life))
        param = dict(label=name, dtype='int', minimum=lo, maximum=hi, default=years,
                     tolerance=0.5, unit=t.get('unit'))
        param['description'] = ("Element lifespan of %s. %d = as built "
                                 "(the product's own lifespan; field empty)." % (blurb(grp), years))
        return make_name('life', grp), spec, param

    enum_data = enums.load()

    def make_detach(grp, t):
        if grp['level'] not in t['levels']:
            return
        if t.get('requires_ratings') and not grp['rated']:
            return
        patterns = {}
        for pk, pattern in t['patterns'].items():
            patterns[pk] = {enum_data['fields'][code]: enum_data['enums'][code][v]
                            for code, v in pattern.items()}
        name = grp['facts']['name'] + ': detachability'
        spec = dict(action='edit_pattern', section=t['section'], label=name, selector=pick_args(grp),
                    baseline_value='baseline', patterns=patterns,
                    source=dict(group=blurb(grp), patterns=t['patterns']))
        param = dict(label=name, dtype='enum', choices=['baseline'] + list(patterns), default='baseline',
                     description='Detachability ratings of %s set to one pattern for all.' % blurb(grp))
        return make_name('detach', grp), spec, param

    args = dict(make_name=make_name, blurb=blurb, pick_args=pick_args)
    builders = dict(
        product_swap=make_swap,
        quantity=partial(make_qty, **args),
        removal=partial(make_remove, keyword_hit=keyword_hit, **args),
        input_reuse=make_reuse_factory('reuse_in', 'reused share (input)'),
        eol_reuse=make_reuse_factory('reuse_eol', 'available for reuse (end of life)'),
        lifespan=make_life, detachability=make_detach)

    custom_file = file_paths['levers'].replace('.levers.yaml', '.levers.custom.yaml')
    custom = {}
    if os.path.exists(custom_file):
        custom = yaml.safe_load(open(custom_file, encoding='utf-8')) or {}

    def locate_group(product, level=None):
        needle = product.lower()
        matches = [g for g in all_groups if g['facts']['name'].lower() == needle]
        if not matches:  # fall back to a partial match
            matches = [g for g in all_groups if needle in g['facts']['name'].lower()]
        if level:
            matches = [g for g in matches if g['level'] == level]
        if not matches:
            raise ValueError('custom include %r: no such product group' % (product,))
        return max(matches, key=itemgetter('share'))  # biggest share wins

    for kind, builder in builders.items():
        template = tmpl_cfg['templates'][kind]
        # removal goes over every group, everything else just the big ones
        groups = all_groups if kind == 'removal' else big_groups
        count = 0
        for grp in groups:
            if count >= template['max_levers']:
                break
            res = builder(grp, template)
            if res:
                register(*res)
                count += 1
        # plus anything asked for by name in the custom file
        for inc in custom.get('include') or []:
            if inc.get('template') != kind:
                continue
            res = builder(locate_group(inc['product'], inc.get('level')), template)
            if not res:
                log("custom include %s: the group doesn't qualify for template %s" % (inc, kind))
            elif res[0] not in levers:
                register(*res)
                levers[res[0]]['source']['included_by'] = 'custom'

    return levers, parameters, custom, custom_file


def _merge_overrides(lever_specs, param_list, custom_data, custom_file, log):
    for lever, mod in (custom_data.get('levers') or {}).items():
        mod = dict(mod)  # copy, the pops below shouldn't touch the loaded yaml
        param = mod.pop('parameter', None)
        keep_choices = mod.pop('keep_choices', None)
        drop_choices = mod.pop('drop_choices', None)
        if lever not in lever_specs and not param:
            log('custom override for unknown lever %s ignored' % lever)
            continue
        if mod.get('enabled') is False:
            lever_specs.pop(lever, None)
            param_list[:] = [p for p in param_list if p['name'] != lever]
            continue
        lever_specs[lever] = {**lever_specs.get(lever, {}), **mod}

        if keep_choices is not None or drop_choices is not None:
            # trim 'values' (relink) or 'patterns' down to the wanted choices
            lvr = lever_specs[lever]
            key = 'values' if lvr['action'] == 'relink' else 'patterns'
            alts = (lvr.get('source') or {}).get('alternatives') or {}

            def word_match(name, words):
                return any(w == name or w.lower() in str(alts.get(name, '')).lower() for w in words)

            keep = {}
            for name, val in lvr[key].items():
                if keep_choices is not None and not word_match(name, keep_choices):
                    continue
                if drop_choices is not None and word_match(name, drop_choices):
                    continue
                keep[name] = val
            lvr[key] = keep
            if 'alternatives' in lvr.get('source', {}):
                old = lvr['source']['alternatives']
                lvr['source']['alternatives'] = dict((n, d) for n, d in old.items() if n in keep)
            lvr.setdefault('source', {})['choices_filtered_by'] = 'custom'
            for p in param_list:
                if p['name'] != lever:
                    continue
                p['choices'] = ['baseline'] + list(keep)
                if p.get('choice_labels'):
                    p['choice_labels'] = dict((n, l) for n, l in p['choice_labels'].items() if n in keep)

        if param:
            param_list[:] = [p for p in param_list if p['name'] != lever] + [dict(name=lever, **param)]
    if custom_data:
        log('merged %s' % custom_file)


def _write_files(name, shot, all_groups, file_paths, lever_specs, param_list, log):
    sha = hashlib.sha256(open(TEMPLATES, 'rb').read()).hexdigest()
    meta = dict(baseline=name, generated=dt.datetime.now().isoformat(timespec='seconds'),
                templates_sha256=sha, snapshot_fingerprint=shot.fingerprint,
                groups=len(all_groups),
                note='Generated by sim_framework.adapters.madaster.generate; edit freely (enabled: false '
                     'disables a lever) or put overrides into the .levers.custom.yaml file and regenerate.')
    kwargs = dict(sort_keys=False, allow_unicode=True, width=120)
    yaml.safe_dump(dict(meta=meta, levers=lever_specs), open(file_paths['levers'], 'w', encoding='utf-8'), **kwargs)
    yaml.safe_dump(dict(parameters=param_list), open(file_paths['schema'], 'w', encoding='utf-8'), **kwargs)

    sections = collections.Counter()
    for lever in lever_specs.values():
        if lever.get('enabled') is not False:
            sections[lever['section']] += 1
    log('wrote %s and %s: %d parameters %s' % (file_paths['levers'], file_paths['schema'],
                                              len(param_list), dict(sections)))
    return dict(levers=lever_specs, parameters=param_list)


def generate(name, search=True, log=print):
    templates = yaml.safe_load(open(TEMPLATES, encoding='utf-8'))
    paths = buildings.paths(name)
    shot = Snapshot.load(paths['snapshot'])
    bldg_life = (shot.building or {}).get('expectedLifespanBuilding')
    units = dict((label, code) for code, label in enums.load()['enums']['unit_type'].items())
    groups = groups_of(shot)
    with MadasterClient(shot.object_id, browser='own', login_timeout_s=900, log=log) as client:
        groups, big_groups = _prepare_groups(groups, units, templates, client)
        log('%d product groups, %d significant' % (len(groups), len(big_groups)))
        levers, parameters, custom, custom_file = _build_levers(
            shot, groups, big_groups, templates, paths, bldg_life, client, search, log)

    _merge_overrides(levers, parameters, custom, custom_file, log)
    return _write_files(name, shot, groups, paths, levers, parameters, log)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline', nargs='?')
    parser.add_argument('--no-search', action='store_true', help='skip catalogue search (no product swaps)')
    args = parser.parse_args()
    generate(buildings.baseline(args.baseline)['name'], search=not args.no_search)
