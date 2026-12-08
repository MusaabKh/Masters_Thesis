import hashlib
import json
import os
import time
from dataclasses import dataclass, field

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from _adapter_worker import AdapterWorker
import _analysis_views as views
from sim_framework.adapter.schema import Parameter, ParameterSchema
from sim_framework.analysis import insight
from sim_framework.analysis.labels import axis_title, wrap
from sim_framework.explorer.what_if import is_num

try:
    from insights import (OllamaBackend, OpenAICompatibleBackend, interpret_comparison,
                          interpret_scenario, list_prompts)
    from insights.breakdown import find_breakdown
    HAVE_INSIGHTS = True
except ImportError:
    HAVE_INSIGHTS = False


@dataclass
class Scenario_UI:
    name: str
    params: dict
    outputs: dict
    metadata: dict = field(default_factory=dict)


def scenario_store_per_sim(prefix):
    return st.session_state['%s_store' % prefix]  # one store per sim, so names can't clash


def scenario_getter(prefix):
    meta_fields = ('run_id', 'baseline', 'adapter', 'saved_at', 'notes')
    scenarios = []
    for scen in scenario_store_per_sim(prefix).list_scenarios():
        meta = {k: scen.get(k) for k in meta_fields}
        meta.update(scen['metadata'])  # saved metadata wins over the fields above
        scenarios.append(Scenario_UI(scen['name'], dict(scen['parameters']), dict(scen['outputs']), meta))
    return scenarios


def scenario_adder(prefix, scen):
    meta = dict(scen.metadata)  # what's left after the pops is stored as extra metadata
    baseline = meta.pop('baseline', '')
    adapter = meta.pop('adapter', '')
    observed = meta.pop('observed', None)
    notes = meta.pop('notes', '') or ''
    run_id = meta.pop('run_id', '') or ''
    tags = meta.pop('tags', None)
    store = scenario_store_per_sim(prefix)
    store.save_scenario(scen.name, baseline=baseline, adapter=adapter, observed=observed, notes=notes,
                        parameters=scen.params, outputs=scen.outputs, run_id=run_id, tags=tags, metadata=meta)


def scenario_deleter(prefix, name):
    scenario_store_per_sim(prefix).delete_scenario(name)


def render_llm_sidebar(key_prefix):
    if not HAVE_INSIGHTS:
        st.sidebar.caption('We dont have LLM insights available here.')
        return
    cfg_key = key_prefix + '_llm_cfg'
    defaults = dict(enabled=True, backend='openai', base_url='http://127.0.0.1:1234/v1',
                    model='qwen/qwen3.5-9b', max_tokens=6000, temperature=0.3)
    defaults['timeout_s'] = 900
    defaults['single_prompt'] = 'scenario_interpret_v2'
    defaults['compare_prompt'] = 'scenario_compare_v3'
    cfg = st.session_state.get(cfg_key, defaults)
    with st.sidebar.expander('LLM insights', expanded=False):
        cfg['enabled'] = st.checkbox('Enabled', value=cfg['enabled'], key='%s_llm_on' % key_prefix,
                                     help='Please turn off to avoid the LLM calls if a local server is not running.')
        bks = ['openai', 'ollama']
        cfg['backend'] = st.radio(
            'Backend', bks, index=bks.index(cfg['backend']),
            key='%s_llm_backend' % key_prefix, horizontal=True,
            help="'openai' = any OpenAI-compatible v1 server. Options: (LM Studio, vLLM, llama-server). "
                 "'ollama' = native Ollama API.")
        base = cfg['base_url']
        if not base:
            if cfg['backend'] == 'openai':
                base = 'http://127.0.0.1:1234/v1'
            else:
                base = 'http://localhost:11434'
        cfg['base_url'] = st.text_input('Base URL', value=base, key='%s_llm_url' % key_prefix)
        cfg['model'] = st.text_input('Model', value=cfg['model'], key='%s_llm_model' % key_prefix,
                                     help='Reasoning models (Qwen 3.x) need large max_tokens.')
        cfg['max_tokens'] = int(st.number_input('Max tokens', min_value=200, max_value=16000,
                                                value=int(cfg['max_tokens']), step=200,
                                                key='%s_llm_maxtok' % key_prefix))
        cfg['temperature'] = float(st.slider('Temperature', 0.0, 1.5, float(cfg['temperature']), 0.05,
                                             key='%s_llm_temp' % key_prefix))
        timeout_help = ('Hard HTTP timeout. Reasoning models on an 8 GB card can take several minutes on longer '
                        'prompts; raise if you see Read-timeout errors.')
        cfg['timeout_s'] = int(st.number_input('Request timeout (seconds)', min_value=30, max_value=3600,
                                               value=int(cfg.get('timeout_s', 900)), step=30,
                                               key='%s_llm_tout' % key_prefix, help=timeout_help))

        all_prompts = list_prompts()
        # fall back to every prompt if none has the word in its name
        singles = [p for p in all_prompts if 'interpret' in p] or all_prompts
        compares = [p for p in all_prompts if 'compare' in p] or all_prompts

        single_prompt = cfg['single_prompt']
        cfg['single_prompt'] = st.selectbox('Single-scenario prompt', singles,
                                            index=singles.index(single_prompt) if single_prompt in singles else 0,
                                            key='%s_llm_sp' % key_prefix)
        compare_prompt = cfg['compare_prompt']
        cfg['compare_prompt'] = st.selectbox('Comparison prompt', compares,
                                             index=compares.index(compare_prompt) if compare_prompt in compares else 0,
                                             key='%s_llm_cp' % key_prefix)
    st.session_state[cfg_key] = cfg


def _get_llm_cfg(key_prefix):
    if not HAVE_INSIGHTS:  # could have failed to import
        return None
    return st.session_state.get(key_prefix + '_llm_cfg')


def _make_backend_from_cfg(cfg):
    timeout = float(cfg.get('timeout_s', 900))
    backend_class = OpenAICompatibleBackend if cfg['backend'] == 'openai' else OllamaBackend
    return backend_class(model=cfg['model'], base_url=cfg['base_url'], timeout_s=timeout)


def _cache(key_prefix):
    cache_key = key_prefix + '_llm_cache'
    if cache_key not in st.session_state:
        st.session_state[cache_key] = dict()
    return st.session_state[cache_key]


def _hash_for(obj):
    text = json.dumps(obj, sort_keys=True, default=str)
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:12]


def _render_insight_result(result):
    extra = result.llm.extra
    st.markdown('**Insight:**')
    st.info(result.text or '_(model returned empty content - raise max_tokens)_')
    reasoning = (extra.get('reasoning_content') or '').strip()
    reasoning_toks = extra.get('reasoning_tokens')  # not every backend sends this
    output_toks = extra.get('completion_tokens')
    caption = "'%s' | prompt '%s' | %.1fs" % (result.model, result.prompt_name, result.llm.latency_s)
    if output_toks:
        caption += ' | %s tokens' % (output_toks,)
    if reasoning_toks:
        caption += ' (of which %s reasoning)' % (reasoning_toks,)
    st.caption(caption)
    if reasoning:
        with st.expander('Model reasoning trace'):
            st.text(reasoning)
    with st.expander('Full prompt sent'):
        if result.rendered_system:
            st.markdown('**system**')
            st.code(result.rendered_system)
        st.markdown('**user**')
        st.code(result.rendered_user)


def _meaning_kw(key_prefix, schema, metric_labels):
    hidden = set(st.session_state.get('%s_setup_outputs' % key_prefix) or ())
    return {'schema': schema, 'metric_labels': dict(metric_labels), 'hidden_outputs': hidden}


def _execute_insight(cfg, cache, cache_key, spinner_text, interpret):
    try:
        backend = _make_backend_from_cfg(cfg)
        ok, msg = backend.is_ready()
        if not ok:
            st.error(msg)
            return False
        with st.spinner(spinner_text()):
            res = interpret(backend)
        cache[cache_key] = res
    except Exception as e:
        st.error('LLM call failed: %s' % (e,))
        return False
    return True


def _single_insight_button(key_prefix, scen_dict, simulator_name, schema=None, metric_labels=None):
    cfg = _get_llm_cfg(key_prefix)
    if not cfg or not cfg.get('enabled'):
        return
    st.divider()
    st.subheader('Generate insight for this scenario')
    # anything that changes the answer has to go into the key, prompt and model included
    sig = {'kind': 'single'}
    for k in ('name', 'params', 'outputs'):
        sig[k] = scen_dict.get(k)
    sig['prompt'] = cfg['single_prompt']
    sig['model'] = cfg['model']
    reskey = _hash_for(sig)
    results = _cache(key_prefix)

    def do_interpret(backend):
        return interpret_scenario(scen_dict, backend=backend, simulator_name=simulator_name,
                                  prompt_name=cfg['single_prompt'], max_tokens=int(cfg['max_tokens']),
                                  temperature=float(cfg['temperature']),
                                  **_meaning_kw(key_prefix, schema, metric_labels or {}))

    clicked = st.button('Interpret this scenario', key='%s_llm_single_btn' % key_prefix, type='primary')
    if clicked and not _execute_insight(cfg, results, reskey, lambda: 'Asking %s ...' % (cfg['model'],),
                                        do_interpret):
        return
    if reskey in results:
        _render_insight_result(results[reskey])


def _compare_insight_button(key_prefix, baseline, alternative, simulator_name, schema=None, metric_labels=None):
    cfg = _get_llm_cfg(key_prefix)
    if not cfg or not cfg.get('enabled'):
        return
    st.divider()
    st.subheader('Explain this comparison')
    a = {'name': baseline.name, 'params': baseline.params, 'outputs': baseline.outputs,
         'metadata': baseline.metadata}
    b = {'name': alternative.name, 'params': alternative.params, 'outputs': alternative.outputs,
         'metadata': alternative.metadata}
    breakdown = find_breakdown(scenario_store_per_sim(key_prefix).root, baseline.name, alternative.name,
                               baseline.params, alternative.params, baseline.metadata.get('run_length'),
                               warmup=_warmup_of(key_prefix, baseline.metadata),
                               default_warmup=st.session_state.get('%s_default_warmup' % key_prefix))
    if not breakdown:
        st.caption('No breakdown study saved for this pair: the explanation will not attribute effects to '
                   'single inputs. "Run the breakdown" above saves one.')
    elif breakdown['repeats'] > 1:
        st.caption("Effects of each change: breakdown study '%s' (%s seeds)"
                   % (breakdown['study_id'], breakdown['repeats']))
    else:
        st.caption("Effects of each change: breakdown study '%s'" % (breakdown['study_id'],))
    reskey = _hash_for({'kind': 'compare', 'a': a, 'b': b, 'prompt': cfg['compare_prompt'],
                        'model': cfg['model'], 'breakdown': breakdown['study_id'] if breakdown else None})
    results = _cache(key_prefix)

    def do_interpret(backend):
        return interpret_comparison(a, b, backend=backend, simulator_name=simulator_name,
                                    prompt_name=cfg['compare_prompt'], max_tokens=int(cfg['max_tokens']),
                                    temperature=float(cfg['temperature']), breakdown=breakdown,
                                    **_meaning_kw(key_prefix, schema, metric_labels or {}))

    def waiting_msg():
        return 'Asking %s to compare %s vs %s ...' % (cfg['model'], baseline.name, alternative.name)

    if st.button('Interpret this comparison', key='%s_llm_compare_btn' % key_prefix, type='primary'):
        if not _execute_insight(cfg, results, reskey, waiting_msg, do_interpret):
            return
    if reskey in results:
        _render_insight_result(results[reskey])


def _widget_for(p, *, key, initial):
    label = p.label or p.name
    if p.unit:
        label += ' [%s]' % (p.unit,)
    tip = p.description or None
    # streamlit complains if a widget with state already gets value= or index= again
    fresh = key not in st.session_state

    if p.dtype == 'enum':
        if p.choices:
            options = list(p.choices)
        else:
            options = [] if p.default is None else [p.default]
        start = initial if initial in options else p.default
        kw = {}
        if fresh:
            kw['index'] = options.index(start) if start in options else 0
        return st.selectbox(label, options, format_func=p.choice_name, **kw, key=key, help=tip)
    if p.dtype == 'bool':
        start = initial if isinstance(initial, bool) else bool(p.default)
        kw = {'value': start} if fresh else {}
        return bool(st.checkbox(label, **kw, key=key, help=tip))

    start = initial if isinstance(initial, (int, float)) else (p.default or 0.0)
    kw = {}
    if p.dtype == 'int':
        lo = -2_147_483_647 if p.minimum is None else int(p.minimum)
        hi = 2_147_483_647 if p.maximum is None else int(p.maximum)
        if fresh:
            kw['value'] = int(start)
        return int(st.slider(label, min_value=lo, max_value=hi, **kw, step=1, key=key, help=tip))
    if p.minimum is not None and p.maximum is not None:
        lo, hi = float(p.minimum), float(p.maximum)
        step = max(float(p.tolerance), (hi - lo) / 200.0)
        if fresh:
            kw['value'] = float(start)
        return float(st.slider(label, min_value=lo, max_value=hi, **kw, step=step, key=key, help=tip))
    # no bounds: a number box, so people can go past the usual range
    if fresh:
        kw['value'] = float(start)
    return float(st.number_input(label, **kw, step=max(float(p.tolerance), 0.01), key=key, help=tip))


def _render_param_block(schema, live_values, *, key_prefix, sections=None):
    values = {}
    if not sections:
        for p in schema.parameters:
            values[p.name] = _widget_for(p, key='%s_%s' % (key_prefix, p.name), initial=live_values.get(p.name))
        return values

    for n, (title, names) in enumerate(sections.items()):
        params = [p for p in schema.parameters if p.name in names]
        if not params:
            continue
        nchanged = sum(1 for p in params if live_values.get(p.name, p.default) != p.default)
        header = '%s (%d)' % (title, len(params))
        if nchanged:
            header += ' | %d changed' % nchanged
        with st.expander(header, expanded=(n == 0)):  # just the first one open
            for p in params:
                values[p.name] = _widget_for(p, key='%s_%s' % (key_prefix, p.name), initial=live_values.get(p.name))
    return values


def invalidate_live(key_prefix):
    st.session_state.pop('%s_live_cache' % key_prefix, None)


def forget_live_widgets(key_prefix):
    start = '%s_live_' % key_prefix
    for k in [k for k in st.session_state if str(k).startswith(start)]:
        del st.session_state[k]


def set_live(key_prefix, values):
    if _cache_live_on(key_prefix):
        st.session_state['%s_live_cache' % key_prefix] = dict(values)


def _after_study(key_prefix, schema, res):
    restored = res['restored']
    if restored.get('applicable') and restored.get('ok'):
        set_live(key_prefix, schema.defaults())
    else:
        invalidate_live(key_prefix)


def _vary_first(df, cols):
    def relSpread(col):
        vals = pd.to_numeric(df[col], errors='coerce').dropna()
        if vals.empty:
            return 0.
        return float((vals.max() - vals.min()) / max(abs(vals.mean()), 1e-12))

    # sorted is stable, ties stay in the order given
    return sorted(cols, key=relSpread, reverse=True)


def _cache_live_on(key_prefix):
    on = st.session_state.get('%s_cache_live' % key_prefix) if key_prefix else None
    return bool(on)


def _read_live(worker, schema, key_prefix=None):
    cache_key = '%s_live_cache' % key_prefix
    if _cache_live_on(key_prefix) and cache_key in st.session_state:
        return dict(st.session_state[cache_key])
    defaults = {}
    for p in schema.parameters:
        defaults[p.name] = p.default
    if not defaults:
        return dict()
    try:
        live = worker.call('verify_applied', defaults)
    except Exception:
        return dict()
    if _cache_live_on(key_prefix):
        st.session_state[cache_key] = dict(live)
    return live


def _numeric_output_keys(outputs):
    keys = []
    for k, v in outputs.items():
        if isinstance(v, bool):  # bools are ints too, skip them first
            continue
        if isinstance(v, (int, float)):
            keys.append(k)
    return keys


def _label_for_metric(key, metric_labels):
    return metric_labels.get(key, key)


def _shown(key_prefix, data):
    hidden = set(st.session_state.get('%s_setup_outputs' % key_prefix) or ())
    if not hidden:
        return data
    if not isinstance(data, pd.DataFrame):
        return {k: v for k, v in data.items() if k not in hidden}
    if 'metric' in data.columns:
        return data[~data['metric'].isin(hidden)]
    to_drop = []
    for col in data.columns:
        if col.removesuffix('_abs').removesuffix('_rel') in hidden:
            to_drop.append(col)
    return data.drop(columns=to_drop)


def _run_length(key_prefix):
    if st.session_state.get('%s_time_unit' % key_prefix) is None:
        return None
    return float(st.session_state['%s_run_length' % key_prefix])


def _warmup(key_prefix):
    # the sidebar's warm-up (simulators with a clock), else None = the adapter's default
    if st.session_state.get('%s_time_unit' % key_prefix) is None:
        return None
    return float(st.session_state['%s_warmup' % key_prefix])


def _warmup_of(key_prefix, meta):
    # the warm-up a saved scenario or study was measured after; one saved before the warm-up was
    # kept in its metadata ran with the adapter's default
    w = meta.get('warmup')
    if w is None:
        return st.session_state.get('%s_default_warmup' % key_prefix)
    return float(w)


def _evaluation_mode(worker, key_prefix):
    with st.sidebar.expander('Developer: evaluation mode'):
        checks_off = st.checkbox('Checks off (experiment E2)', value=False, key='%s_checks_off' % key_prefix,
                                 help='Runs without validating the read-back and without the settle checks '
                                      '(exact stop, stable readout), as a naive automation would. For the '
                                      'reliability experiment only: results are marked and never cached.')
    applied_key = '%s_checks_applied_%s' % (key_prefix, id(worker))
    want = not checks_off
    if st.session_state.get(applied_key, True) != want:
        st.session_state[applied_key] = worker.call('set_checks', want)
    if checks_off:
        st.warning('Evaluation mode: checks are OFF. Results are not trustworthy; they are kept only '
                   'to measure what the checks prevent (experiment E2).')


def _repeats(key_prefix):
    return int(st.session_state.get('%s_repeats' % key_prefix, 1))  # 1 is fine for deterministic sims


def _seeds(key_prefix):
    if not st.session_state.get('%s_fixed_seeds' % key_prefix):
        return None
    first = int(st.session_state['%s_first_seed' % key_prefix])
    return list(range(first, first + _repeats(key_prefix)))


def _study_kw(key_prefix):
    return {'run_length': _run_length(key_prefix), 'warmup': _warmup(key_prefix),
            'repeats': _repeats(key_prefix), 'seeds': _seeds(key_prefix)}


def _elsewhere(key_prefix, worker, *saved):
    # saved scenarios that were run from another simulator scenario
    current = _scenario_name(key_prefix, worker)
    names = []
    for scen in saved:
        where = scen.metadata.get('scenario')
        if where is not None and where != current:
            names.append(scen.name)
    return names


def _scenario_name(key_prefix, worker):
    name = st.session_state.get('%s_scenario' % key_prefix)
    if name:
        return name
    return (worker.scenarios or [''])[0]


def long_call(worker, method, *args, status_text='Working...', timeout_s=6 * 3600, **kwargs):
    placeholder = st.empty()
    t0 = time.time()
    worker.progress = dict()

    def show_status():
        progress = dict(worker.progress)
        total = progress.get('total')
        done = progress.get('done', 0)
        with placeholder.container():
            if total:
                st.progress(min(done / total, 1.0),
                            text='%s %s/%s run(s) | %.0f s' % (status_text, done, total, time.time() - t0))
            else:
                st.caption('%s %.0f s' % (status_text, time.time() - t0))
            lines = worker.log_tail(8)
            if lines:
                st.code('\n'.join(lines), language=None)

    try:
        return worker.call(method, *args, _timeout=timeout_s, _on_wait=show_status, **kwargs)
    finally:
        placeholder.empty()


def _fmt(v):
    if isinstance(v, float):
        return '%g' % v
    return str(v)


def _show(p, v):
    if p is not None and p.dtype == 'enum':
        return p.choice_name(v)  # enum choices have their own labels
    return _fmt(v)


def _tab_live(*, worker, schema, metric_labels, key_prefix, sections, simulator_name):
    live = _read_live(worker, schema, key_prefix)
    values = _render_param_block(schema, live, key_prefix='%s_live' % key_prefix, sections=sections)

    def _reset_widgets():
        for p in schema.parameters:
            st.session_state['%s_live_%s' % (key_prefix, p.name)] = p.default
    st.button('Reset all to baseline values', key='%s_reset_widgets' % key_prefix, on_click=_reset_widgets,
              help="Sets every parameter widget back to its baseline value (doesn't run anything).")
    col_run, col_reset, col_name = st.columns([1, 1, 2])
    run_clicked = col_run.button(
        'Run', type='primary', use_container_width=True, key='%s_apply' % key_prefix,
        help='Runs this configuration through the framework runner (reset -> apply all inputs -> '
             'verify -> prepare -> run -> read), with provenance and, for deterministic simulators, '
             'the result cache.',
    )
    reset_clicked = col_reset.button('Reset simulator', use_container_width=True, key='%s_reset_sim' % key_prefix,
                                     help="Puts the simulator back to the scenario's start (reset(scenario)); doesn't measure.")
    save_name = col_name.text_input('Save as scenario', value='', key='%s_scen_name' % key_prefix,
                                    placeholder='e.g. recycled-concrete, windows-50a')

    outputs = None
    if run_clicked:
        try:
            res = long_call(worker, 'run', _scenario_name(key_prefix, worker), values,
                            run_length=_run_length(key_prefix), warmup=_warmup(key_prefix),
                            seed=(_seeds(key_prefix) or [None])[0], status_text='Running')
            from_cache = res['cache_hit']
            if res['status'] == 'OK' and not from_cache:
                set_live(key_prefix, res['observed'])
            elif not from_cache:
                invalidate_live(key_prefix)
            if res['status'] != 'OK':
                st.error('Run %s ended with %s: ' % (res['run_id'], res['status']) + '; '.join(res['notes']))
            else:
                outputs = res['outputs']
                st.session_state['%s_last_outputs' % key_prefix] = outputs
                st.session_state['%s_last_params' % key_prefix] = dict(res['parameters'])
                st.session_state['%s_last_run_meta' % key_prefix] = {
                    'run_id': res['run_id'], 'observed': res['observed'],
                    'adapter': worker.adapter_name, 'baseline': outputs.get('baseline', ''),
                    'cache_hit': from_cache, 'duration_s': round(res['duration_s'], 1),
                    'run_length': res['run_length'], 'warmup': res['warmup'], 'time_unit': worker.time_unit,
                    'scenario': _scenario_name(key_prefix, worker),
                }
                st.toast('From the result cache.' if from_cache else 'Done in %.0f s.' % res['duration_s'])
        except Exception as e:
            st.error('Run failed: %s' % (e,))
    else:
        outputs = st.session_state.get('%s_last_outputs' % key_prefix)
        if reset_clicked:
            try:
                long_call(worker, 'reset', _scenario_name(key_prefix, worker), status_text='Resetting...')
                invalidate_live(key_prefix)
                st.toast("Simulator reset to the scenario's start.")
            except Exception as e:
                st.error('Reset failed: %s' % (e,))

    if save_name and st.button("Save as '%s'" % save_name, key='%s_save' % key_prefix, use_container_width=True):
        params = st.session_state.get('%s_last_params' % key_prefix, dict(values))
        outs = outputs or st.session_state.get('%s_last_outputs' % key_prefix) or dict()
        # the run_length in here is what compare uses to warn about mismatches
        meta = dict(st.session_state.get('%s_last_run_meta' % key_prefix, dict()))
        scenario_adder(key_prefix, Scenario_UI(save_name, dict(params), dict(outs), meta))
        st.success('Saved "%s" to disk.' % save_name)

    if outputs is None:
        return outputs
    st.subheader('Live outputs')
    meta = st.session_state.get('%s_last_run_meta' % key_prefix, dict())
    if meta.get('run_id'):
        line = "Run '%s'" % (meta['run_id'],)
        if meta.get('cache_hit'):
            line += ' | from the result cache (the simulator was not touched)'
        else:
            line += ' | %.0f s' % meta.get('duration_s', 0)
        if meta.get('time_unit'):
            line += ' | warm-up %s, run length %s %s' % (_fmt(meta.get('warmup')), _fmt(meta['run_length']),
                                                         meta['time_unit'])
        changed = []
        for name, v in st.session_state.get('%s_last_params' % key_prefix, dict()).items():
            if name in schema.names() and v != schema.get(name).default:
                changed.append('%s = %s' % (schema.get(name).label, _show(schema.get(name), v)))
        st.caption(line + ' | changed from baseline: ' + (', '.join(changed) or 'nothing (baseline)'))
    _render_outputs_panel(_shown(key_prefix, outputs), metric_labels)
    params = st.session_state.get('%s_last_params' % key_prefix, dict(values))
    meta = st.session_state.get('%s_last_run_meta' % key_prefix, dict())
    scen = {'name': save_name or '(unsaved)', 'params': dict(params), 'outputs': dict(outputs)}
    scen['metadata'] = dict(meta)
    _single_insight_button(key_prefix, scen, simulator_name, schema, metric_labels)
    return outputs


def _render_outputs_panel(outputs, metric_labels):
    num_keys = _numeric_output_keys(outputs)
    if num_keys:
        cols = st.columns(min(4, len(num_keys)) or 1)
        for n, name in enumerate(num_keys):
            value = outputs[name]
            if not isinstance(value, float):
                text = format(value, ',')
            elif abs(value) < 1000:
                text = '%.3f' % value
            else:
                text = format(value, ',.2f')
            cols[n % len(cols)].metric(_label_for_metric(name, metric_labels), text)
    rest = {k: v for k, v in outputs.items() if k not in num_keys}
    if rest:
        with st.expander('Full outputs (raw)'):
            st.json(rest)

def _tab_compare(*, worker, schema, metric_labels, key_prefix, simulator_name):
    scenarios = scenario_getter(key_prefix)
    if len(scenarios) < 2:
        st.info('Save at least two scenarios on the **Live** tab (give each '
                "a name and click 'Save as ...') to compare them here.")
        return

    names = [s.name for s in scenarios]
    left, right = st.columns(2)
    base_name = left.selectbox('Baseline', names, key='%s_cmp_a' % key_prefix)
    alt_name = right.selectbox('Alternative', names, index=min(1, len(names) - 1), key='%s_cmp_b' % key_prefix)
    base = scenarios[names.index(base_name)]
    alt = scenarios[names.index(alt_name)]
    meta1, meta2 = base.metadata, alt.metadata

    unit = meta1.get('time_unit') or meta2.get('time_unit')
    if unit and meta1.get('run_length') != meta2.get('run_length'):
        st.warning('Measured over different run lengths: %s %s, %s %s (%s). Their outputs are not directly comparable.'
                   % (base_name, _fmt(meta1.get('run_length')), alt_name, _fmt(meta2.get('run_length')), unit))
    warm1, warm2 = _warmup_of(key_prefix, meta1), _warmup_of(key_prefix, meta2)
    if unit and warm1 != warm2:
        st.warning('Measured after different warm-ups: %s %s, %s %s (%s). Their outputs are not directly comparable.'
                   % (base_name, _fmt(warm1), alt_name, _fmt(warm2), unit))
    where1, where2 = meta1.get('scenario'), meta2.get('scenario')
    if where1 and where2 and where1 != where2:
        st.warning("Measured on different scenarios: %s on '%s', %s on '%s'. Their outputs are not directly comparable."
                   % (base_name, where1, alt_name, where2))
    if meta1 or meta2:
        st.subheader('Run metadata')
        meta_rows = []
        for k in sorted(set(meta1) | set(meta2)):
            if isinstance(meta1.get(k, meta2.get(k)), dict):  # nested, too big for the table
                continue
            row = {'field': k}
            for col, meta in ((base_name, meta1), (alt_name, meta2)):
                v = meta.get(k)
                row[col] = None if v is None else _fmt(v)
            meta_rows.append(row)
        st.dataframe(pd.DataFrame(meta_rows), use_container_width=True)

    st.subheader('Parameter diff')
    all_names = set(base.params) | set(alt.params)
    param_names = sorted(all_names)
    if st.checkbox('Show only parameters that differ', value=True, key='%s_cmp_only' % key_prefix):
        param_names = [n for n in param_names if base.params.get(n) != alt.params.get(n)]
        st.caption('%d of %d parameters differ.' % (len(param_names), len(all_names)))
    rows = []
    for name in param_names:
        param = None
        for p in schema.parameters:
            if p.name == name:
                param = p
                break
        x, y = base.params.get(name), alt.params.get(name)
        if is_num(x) and is_num(y):
            delta = _fmt(y - x)
        else:
            delta = '' if x == y else 'changed'
        rows.append({'parameter': (param.label if param else name) or name,
                     base_name: _show(param, x), alt_name: _show(param, y), 'delta': delta})
    st.dataframe(pd.DataFrame(rows), use_container_width=True)

    st.subheader('Output diff')
    outs1 = _shown(key_prefix, base.outputs)
    outs2 = _shown(key_prefix, alt.outputs)
    out_rows = []
    for k in sorted(set(_numeric_output_keys(outs1)) | set(_numeric_output_keys(outs2))):
        x, y = outs1.get(k), outs2.get(k)
        both = isinstance(x, (int, float)) and isinstance(y, (int, float))
        out_rows.append({'metric': _label_for_metric(k, metric_labels), base_name: x, alt_name: y,
                         'delta': y - x if both else None, 'delta %': insight.pct_change(y, x)})
    st.dataframe(pd.DataFrame(out_rows), use_container_width=True)

    _compare_scorecard(scenarios, base, metric_labels, key_prefix)
    _compare_breakdown(worker, schema, base, alt, metric_labels, key_prefix)

    if base_name != alt_name:
        st.caption('Record this comparison as a study: both configurations are run again with the '
                   'current run length (results.csv on disk, runs from the cache where possible, '
                   'baseline restored afterwards for restorable simulators).')
        away = _elsewhere(key_prefix, worker, base, alt)
        if away:
            st.caption('Not available here: %s was measured on another scenario than "%s".'
                       % (', '.join(away), _scenario_name(key_prefix, worker)))
        elif st.button('Save comparison as study', key='%s_cmp_study' % key_prefix):
            changes = {k: v for k, v in alt.params.items() if base.params.get(k) != v}
            try:
                res = long_call(worker, 'study_compare', _scenario_name(key_prefix, worker), dict(base.params),
                                [(alt_name, changes)], list(metric_labels), label='%s_vs_%s' % (base_name, alt_name),
                                **_study_kw(key_prefix))
                _after_study(key_prefix, schema, res)
                _study_summary(res, key_prefix)
            except Exception as e:
                st.error('Study failed: %s' % (e,))

    _compare_insight_button(key_prefix, base, alt, simulator_name, schema, metric_labels)


def _noise_note(worker):
    if 'deterministic' in worker.capabilities:
        return
    # one run of a stochastic sim is just one sample
    st.caption("A simulator that isn't deterministic: with one run per configuration, small effects "
               "and interactions can be run-to-run noise. Use Repeats (sidebar) for means with a 95 % CI.")


def _compare_scorecard(scenarios, a, metric_labels, key_prefix):
    st.subheader('Scorecard')
    others = [s for s in scenarios if s.name != a.name]
    other_names = [s.name for s in others]
    selected = st.multiselect('Scenarios', other_names, default=other_names[:8], key='%s_cmp_score' % key_prefix)
    chosen = [s for s in others if s.name in selected]
    if not chosen:
        return
    base_outs = _shown(key_prefix, a.outputs)
    outs_by_name = {}
    for s in chosen:
        outs_by_name[s.name] = _shown(key_prefix, s.outputs)
    keys = set(_numeric_output_keys(base_outs))
    for outs in outs_by_name.values():
        keys = keys.union(_numeric_output_keys(outs))
    # known metrics in their usual order, anything else after
    ordered = [m for m in metric_labels if m in keys] + sorted(keys - set(metric_labels))
    pct = views.scenario_pct(base_outs, outs_by_name, ordered)
    views.scorecard(pct, base_outs, metric_labels, title="% change from '" + a.name + "'")

    other_length = []
    unit = a.metadata.get('time_unit')
    for s in chosen:
        if s.metadata.get('run_length') != a.metadata.get('run_length'):
            other_length.append(s.name)
    for s in chosen:
        if not unit and s.metadata.get('time_unit'):
            unit = s.metadata.get('time_unit')
    # with no time unit at all the run length means nothing
    if other_length and unit:
        st.warning('Measured over a different run length than %s: %s.' % (a.name, ', '.join(other_length)))
    other_warmup = [s.name for s in chosen if _warmup_of(key_prefix, s.metadata) != _warmup_of(key_prefix, a.metadata)]
    if other_warmup and unit:
        st.warning('Measured after a different warm-up than %s: %s.' % (a.name, ', '.join(other_warmup)))
    other_scen = []
    if a.metadata.get('scenario'):
        for s in chosen:
            if s.metadata.get('scenario') and s.metadata['scenario'] != a.metadata['scenario']:
                other_scen.append(s.name)
    if other_scen:
        st.warning('Measured on a different scenario than %s: %s.' % (a.name, ', '.join(other_scen)))


def _compare_breakdown(worker, schema, a, b, metric_labels, key_prefix):
    st.subheader('Contribution of each change')
    away = _elsewhere(key_prefix, worker, a, b)
    if away:
        st.caption("Not available here: %s was measured on another scenario than '%s'."
                   % (', '.join(away), _scenario_name(key_prefix, worker)))
        return
    changes = {}
    for name, value in b.params.items():
        if a.params.get(name) != value:
            changes[name] = value
    if not 2 <= len(changes) <= 8:
        st.caption('Needs two scenarios that differ in 2 to 8 inputs (%d differ).' % len(changes))
        return
    # one variant per changed input, then all of them together
    variants = []
    for name, value in changes.items():
        param = schema.get(name) if name in schema.names() else None
        short = views.short_label((param.label if param else name) or name)
        variants.append(('%s -> %s' % (short, _show(param, value)), {name: value}))
    variants.append((views.COMBINED, dict(changes)))
    nruns = len(variants) + 1
    st.caption('Runs "%s" with each of the %d changes alone and with all of them '
               '(%d runs incl. the base, from the cache where possible), saved as a study.'
               % (a.name, len(changes), nruns))
    state_key = '%s_cmp_breakdown' % key_prefix
    if st.button('Run the breakdown (%d runs)' % nruns, key='%s_run' % state_key):
        try:
            res = long_call(worker, 'study_compare', _scenario_name(key_prefix, worker),
                            dict(a.params), variants, list(metric_labels),
                            label='%s_vs_%s_breakdown' % (a.name, b.name), **_study_kw(key_prefix))
            _after_study(key_prefix, schema, res)
            st.session_state[state_key] = {
                'pair': (a.name, b.name), 'table': res['table'], 'study': res,
                'names': [label for label, _ in variants[:-1]], 'inputs': list(changes),
            }
        except Exception as e:
            st.error('Breakdown failed: %s' % (e,))
    saved = st.session_state.get(state_key)
    if saved and tuple(saved['pair']) == (a.name, b.name):
        _study_summary(saved['study'], key_prefix)
        views.breakdown(
            _shown(key_prefix, pd.DataFrame(saved['table'])), saved['names'], saved['inputs'],
            metric_labels, '%s_v' % state_key,
            base_name=a.name, combined_name='%s (all changes)' % (b.name,),
        )
        _noise_note(worker)


def _axis_values(p, key, title, n_default, n_max):
    if p.dtype == 'enum':
        choices = list(p.choices or [])
        return st.multiselect('%s values' % title, choices, default=choices, format_func=p.choice_name,
                              key='%s_vals' % key)
    if p.dtype == 'bool':
        return [False, True]
    lo = 0.0 if p.minimum is None else float(p.minimum)
    hi = lo + 1. if p.maximum is None else float(p.maximum)
    cols = st.columns(3)
    vmin = cols[0].number_input('%s min' % title, value=lo, key='%s_lo' % key)
    vmax = cols[1].number_input('%s max' % title, value=hi, key='%s_hi' % key)
    npoints = cols[2].number_input('%s points' % title, min_value=2, max_value=n_max,
                                   value=n_default, step=1, key='%s_n' % key)
    values = np.linspace(float(vmin), float(vmax), int(npoints)).tolist()
    if p.dtype == 'int':
        # after rounding some points can be the same, so there may be fewer than asked for
        values = list(dict.fromkeys(int(round(v)) for v in values))
    return values


def _base_params(worker, schema, key_prefix, where):
    options = ['baseline (schema defaults)', 'current values']
    choice = st.radio('Other parameters', options, horizontal=True, index=0, key='%s_%s_base' % (key_prefix, where))
    if choice == options[0]:
        return schema.defaults()
    return dict(_read_live(worker, schema, key_prefix))


def _study_summary(res, key_prefix):
    restored = res['restored']
    cache = res['cache']
    line = "Study '%s' saved in '%s'" % (res['study_id'], res['folder'])
    if cache.get('hits') is not None:
        line += ' | cache hits/misses so far: %s/%s' % (cache['hits'], cache['misses'])
    st.caption(line)
    rows = res.get('table') or []
    failed = [row for row in rows if row.get('status') != 'OK']
    if failed:
        labels = ['%s (%s)' % (row['label'], row['status']) for row in failed[:8]]
        more = ' ...' if len(failed) > 8 else ''
        st.warning('%d of %d run(s) failed and are left out of the charts: ' % (len(failed), len(rows))
                   + ', '.join(labels) + more + '. Their reasons are in the run records.')
    if res.get('summary'):
        _summary_table(_shown(key_prefix, pd.DataFrame(res['summary'])))
    if not restored.get('applicable'):
        return
    if restored.get('ok'):
        text = 'Baseline restored after the study'
        if restored.get('compared'):
            text += '; its %s recorded baseline outputs are reproduced.' % (restored['compared'],)
        else:
            text += ' (no recorded baseline outputs to compare with).'
        st.success(text)
    else:
        details = []
        for name, (ref, now) in (restored.get('mismatch') or {}).items():
            details.append('%s %s (recorded %s)' % (name, format(now, ',.4f'), format(ref, ',.4f')))
        problem = '; '.join(details) or restored.get('error') or restored
        st.error('Baseline not confirmed after the study: %s. ' % (problem,)
                 + 'Use **Restore baseline** in the sidebar.')


def _summary_table(summary):
    with st.expander('Repeats: mean +/- 95 % confidence interval per configuration', expanded=True):
        st.dataframe(summary, width='stretch', hide_index=True)


def _plot_heatmap(pivot, xlabel, ylabel, title):
    xticks = [wrap(_fmt(c), 14) for c in pivot.columns]
    yticks = [wrap(_fmt(r), 18) for r in pivot.index]
    # make room for the longest tick label on each axis
    widest = 0
    for tick in yticks:
        for part in tick.split('\n'):
            widest = max(widest, len(part))
    nlines = 1
    for tick in xticks:
        nlines = max(nlines, tick.count('\n') + 1)
    fig, ax = plt.subplots(
        figsize=(max(6.0, 1.3 * len(xticks) + 2.5 + 0.06 * widest), 4.5 + 0.15 * nlines))
    data = pivot.values.astype(float)
    im = ax.imshow(data, aspect='auto', origin='lower', cmap='viridis')
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels(xticks, fontsize=8)
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels(yticks, fontsize=8)
    if data.size <= 64:  # numbers in the cells only if there's space
        lo = np.nanmin(data)
        hi = np.nanmax(data)
        for (r, c), val in np.ndenumerate(data):
            if not np.isfinite(val):
                continue
            light = hi > lo and (val - lo) / (hi - lo) > 0.6  # viridis is bright at the top end
            ax.text(c, r, '%.5g' % val, ha='center', va='center', fontsize=7,
                    color='black' if light else 'white')
    ax.set_xlabel(axis_title(xlabel))
    ax.set_ylabel(axis_title(ylabel, 30))
    ax.set_title(axis_title(title))
    fig.colorbar(im, ax=ax)
    fig.tight_layout()
    return fig


def _chart_1d(cells, xcol, order, metric, *, categorical, xlabel, show, metric_labels):
    import altair as alt
    ytitle = axis_title(_label_for_metric(metric, metric_labels), 30).split('\n')
    by_x = cells.drop_duplicates(xcol).set_index(xcol)[metric]
    present = set(by_x.index)
    data = []
    for x in order:
        if x in present:
            data.append([x, by_x.loc[x]])
    df = pd.DataFrame(data, columns=['x', 'value'])
    yaxis = alt.Y('value:Q', title=ytitle, scale=alt.Scale(zero=False))
    xtitle = axis_title(xlabel).split('\n')
    if categorical:
        df['x'] = [show(x) for x in df['x']]
        chart = alt.Chart(df).mark_bar().encode(
            x=alt.X('x:N', title=xtitle, sort=None, axis=alt.Axis(labelAngle=-30, labelLimit=260)),
            y=yaxis,
        )
    else:
        chart = alt.Chart(df).mark_line(point=True).encode(x=alt.X('x:Q', title=xtitle), y=yaxis)
    st.altair_chart(chart.encode(tooltip=['x', 'value']), use_container_width=True)


def _chart_2d(cells, px, py, xs, ys, metric, *, xlabel, ylabel, show_x, show_y, metric_labels):
    grid = cells.pivot_table(index=py, columns=px, values=metric, aggfunc='first')
    rows = [y for y in ys if y in grid.index]
    cols = [x for x in xs if x in grid.columns]
    grid = grid.reindex(index=rows, columns=cols).rename(columns=show_x, index=show_y)
    fig = _plot_heatmap(grid, xlabel, ylabel, _label_for_metric(metric, metric_labels))
    st.pyplot(fig)
    plt.close(fig)
    return grid


def tab_definition_1d(*, worker, schema, metric_labels, key_prefix):
    params = list(schema.parameters)
    if not params:
        st.info('The schema has no parameters.')
        return

    labels = {}
    for p in params:
        labels[p.name] = p.label

    pname = st.selectbox('Parameter to vary', [p.name for p in params],
                         format_func=lambda n: labels.get(n, n), key='%s_1d_param' % key_prefix)
    for p in params:
        if p.name == pname:
            param = p
            break
    values = _axis_values(param, '%s_1d_%s' % (key_prefix, pname), param.label or pname,
                          n_default=5, n_max=25)
    base = _base_params(worker, schema, key_prefix, '1d')
    label = st.text_input('Study label', value=pname, key='%s_1d_label_%s' % (key_prefix, pname))

    if st.button('Run sweep (%d points)' % len(values), key='%s_1d_run' % key_prefix,
                 type='primary', disabled=not values):
        try:
            res = long_call(worker, 'study_sweep', _scenario_name(key_prefix, worker), base,
                            [(pname, values)], list(metric_labels), label=label, **_study_kw(key_prefix))
            _after_study(key_prefix, schema, res)
            st.session_state['%s_1d_results' % key_prefix] = {
                'pname': pname, 'label': param.label or pname, 'dtype': param.dtype,
                'values': values, 'rows': res['table'], 'study': res,
            }
        except Exception as e:
            st.error('Sweep failed because of : %s' % (e,))

    saved = st.session_state.get('%s_1d_results' % key_prefix)
    if not saved:
        return
    table = _shown(key_prefix, pd.DataFrame(saved['rows']))
    st.subheader('Sweep: %s' % (saved['label'],))
    _study_summary(saved['study'], key_prefix)
    st.dataframe(table, use_container_width=True)
    xcol = saved['pname']
    rows = table
    if 'label' in table.columns:
        rows = table[table['label'] != 'base']
    if 'status' in rows.columns:
        rows = rows[rows['status'] == 'OK']
    skip = (xcol, '_error', 'label', 'status', 'run_id', 'seed')
    metrics = []
    for col in rows.columns:
        if col in skip or col.endswith(('_abs', '_rel')):
            continue
        if rows[col].dtype.kind not in 'if':
            continue
        metrics.append(col)
    if not metrics or rows.empty:
        return
    metric = st.selectbox('Chart which metric?', _vary_first(rows, metrics),
                          format_func=lambda k: _label_for_metric(k, metric_labels),
                          key='%s_1d_metric' % key_prefix)
    xparam = schema.get(xcol) if xcol in schema.names() else None
    categorical = saved.get('dtype') in ('enum', 'bool')
    _chart_1d(rows, xcol, saved['values'], metric, categorical=categorical, xlabel=saved['label'],
              show=lambda v: _show(xparam, v), metric_labels=metric_labels)
    views.outputs_pct_1d(table, xcol, saved['values'], categorical=categorical, xlabel=saved['label'],
                         show=lambda v: _show(xparam, v), metric_labels=metric_labels,
                         key='%s_1d' % key_prefix)
    _noise_note(worker)


def tab_definition_2d(*, worker, schema, metric_labels, key_prefix):
    params = list(schema.parameters)
    if len(params) < 2:
        st.info('Need at least two parameters.')
        return

    names = []
    labels = {}
    for p in params:
        names.append(p.name)
        labels.setdefault(p.name, p.label)

    col_x, col_y = st.columns(2)
    xname = col_x.selectbox('X axis', names, format_func=lambda n: labels.get(n, n),
                            key='%s_2d_x' % key_prefix)
    yname = col_y.selectbox('Y axis', names, index=1 if len(names) > 1 else 0,
                            format_func=lambda n: labels.get(n, n), key='%s_2d_y' % key_prefix)
    if xname == yname:
        st.warning('Pick two different parameters.')
        return

    xparam = yparam = None
    for p in params:
        if p.name == xname:
            xparam = p
        if p.name == yname:
            yparam = p

    xs = _axis_values(xparam, '%s_2d_x_%s' % (key_prefix, xname), 'X: %s' % (xparam.label or xname,),
                      n_default=3, n_max=8)
    ys = _axis_values(yparam, '%s_2d_y_%s' % (key_prefix, yname), 'Y: %s' % (yparam.label or yname,),
                      n_default=3, n_max=8)
    base = _base_params(worker, schema, key_prefix, '2d')
    label = st.text_input('Study label', value='%s_x_%s' % (xname, yname),
                          key='%s_2d_label_%s_%s' % (key_prefix, xname, yname))

    if st.button('Run %dx%d sweep (%d cells)' % (len(xs), len(ys), len(xs) * len(ys)),
                 key='%s_2d_run' % key_prefix, type='primary', disabled=not (xs and ys)):
        try:
            res = long_call(worker, 'study_sweep', _scenario_name(key_prefix, worker), base,
                            [(xname, xs), (yname, ys)], list(metric_labels),
                            label=label, **_study_kw(key_prefix))
            _after_study(key_prefix, schema, res)
            st.session_state['%s_2d_results' % key_prefix] = {
                'px': xname, 'py': yname, 'xlabel': xparam.label or xname, 'ylabel': yparam.label or yname,
                'xs': xs, 'ys': ys, 'rows': res['table'], 'study': res,
            }
        except Exception as e:
            st.error('Sweep failed because of : %s' % (e,))

    saved = st.session_state.get('%s_2d_results' % key_prefix)
    if not saved:
        return
    table = _shown(key_prefix, pd.DataFrame(saved['rows']))
    _study_summary(saved['study'], key_prefix)
    rows = table[table['label'] != 'base'] if 'label' in table.columns else table
    if 'status' in rows.columns:
        rows = rows[rows['status'] == 'OK']
    px, py = saved['px'], saved['py']
    metrics = [c for c in rows.columns
               if c not in (px, py, '_error', 'label', 'status', 'run_id')
               and not c.endswith(('_abs', '_rel')) and rows[c].dtype.kind in 'if']
    if not metrics:
        st.warning('No numeric outputs captured for this sweep.')
        return
    metric = st.selectbox(
        'Heatmap which metric?', _vary_first(rows, metrics),
        format_func=lambda k: _label_for_metric(k, metric_labels),
        key='%s_2d_metric' % key_prefix,
    )
    known = schema.names()
    xparam = schema.get(px) if px in known else None
    yparam = schema.get(py) if py in known else None

    def show_x(v):
        return _show(xparam, v)

    def show_y(v):
        return _show(yparam, v)

    kw = dict(xlabel=saved['xlabel'], ylabel=saved['ylabel'], show_x=show_x, show_y=show_y,
              metric_labels=metric_labels)
    grid = _chart_2d(rows, px, py, saved['xs'], saved['ys'], metric, **kw)
    views.slices_2d(table, px, py, saved['xs'], saved['ys'], metric, **kw)
    views.cell_waterfall_2d(table, px, py, saved['xs'], saved['ys'], metric,
                            key='%s_2d' % key_prefix, **kw)
    _noise_note(worker)
    with st.expander('Raw grid'):
        st.dataframe(grid, use_container_width=True)
    with st.expander('All rows'):
        st.dataframe(table, use_container_width=True)


def plot_study_chart(table, spec, schema, metric_labels, key_prefix):
    axes = [(n, list(v)) for n, v in spec['axes']]
    custom_labels = spec.get('choice_labels') or dict()

    # leave out the base row, it's the reference
    rows = table
    if 'label' in table.columns:
        rows = table[table['label'] != 'base']
    if 'status' in rows.columns:
        rows = rows[rows['status'] == 'OK']

    skip = {n for n, _ in axes} | {'label', 'status', 'run_id', 'seed', '_error'}
    metrics = []
    for col in rows.columns:
        if col not in skip and not col.endswith(('_abs', '_rel')) and rows[col].dtype.kind in 'if':
            metrics.append(col)
    if not metrics or rows.empty:
        return

    metric = st.selectbox('Chart which metric?', _vary_first(rows, metrics),
                          format_func=lambda k: _label_for_metric(k, metric_labels),
                          key='%s_study_metric' % key_prefix)

    def fmt_for(axis):
        param = schema.get(axis) if axis in schema.names() else None

        def render(val):
            return custom_labels.get(axis, {}).get(str(val)) or _show(param, val)
        return render

    def title_for(axis):
        if axis in schema.names():
            return schema.get(axis).label or axis
        return axis

    if len(axes) == 1:
        (x, xs), = axes
        categorical = rows[x].dtype.kind not in 'if'
        _chart_1d(rows, x, xs, metric, categorical=categorical, xlabel=title_for(x),
                  show=fmt_for(x), metric_labels=metric_labels)
        views.outputs_pct_1d(table, x, xs, categorical=categorical, xlabel=title_for(x),
                             show=fmt_for(x), metric_labels=metric_labels,
                             key='%s_study' % key_prefix)
        return
    (x, xs), (y, ys) = axes
    kw = dict(xlabel=title_for(x), ylabel=title_for(y), show_x=fmt_for(x), show_y=fmt_for(y),
              metric_labels=metric_labels)
    _chart_2d(rows, x, y, xs, ys, metric, **kw)
    views.slices_2d(table, x, y, xs, ys, metric, **kw)
    views.cell_waterfall_2d(table, x, y, xs, ys, metric, key='%s_study' % key_prefix, **kw)


def tab_definition_for_studies(*, schema, metric_labels, key_prefix):
    store = scenario_store_per_sim(key_prefix)
    ids = list(reversed(store.list_studies()))  # newest first
    if not ids:
        st.info('Please run some studies. Comparison along with sweeps are saved here as studies.')
        return
    sid = st.selectbox('Study', ids, key='%s_study_sel' % key_prefix)
    study = store.load_study(sid)
    folder = store.folder(sid)
    restored = study.get('restored') or {}
    caption = '**%s** | created %s | status %s' % (study.get('kind'), study.get('created'), study.get('status'))
    if study.get('cache'):
        caption += ' | cache %s' % (study['cache'],)
    if restored.get('applicable'):
        caption += ' | baseline restored: ' + ('yes' if restored.get('ok') else 'NO')
    st.caption(caption)
    with st.expander('Definition'):
        st.json(study['spec'])

    with st.expander('Delete this study'):
        st.caption('Removes the study folder (definition, results.csv, charts). Runs are expected to stay in the'
                   ' provenance store and the cache.')
        sure = st.checkbox('Yes, delete %s' % (sid,), key='%s_study_del_ok_%s' % (key_prefix, sid))
        if st.button('Delete study', key='%s_study_del' % key_prefix, type='primary',
                     disabled=not sure or study.get('status') == 'running'):
            store.delete_study(sid)
            st.session_state.pop('%s_study_sel' % key_prefix, None)
            # drop sweep results on other tabs that point at the deleted study
            for k in ('%s_1d_results' % key_prefix, '%s_2d_results' % key_prefix):
                entry = st.session_state.get(k) or {}
                if (entry.get('study') or {}).get('study_id') == sid:
                    del st.session_state[k]
            st.rerun()

    results_csv = os.path.join(folder, 'results.csv')
    if os.path.exists(results_csv):
        table = _shown(key_prefix, pd.read_csv(results_csv))
        st.dataframe(table, use_container_width=True)
        summary_csv = os.path.join(folder, 'summary.csv')
        if os.path.exists(summary_csv):
            _summary_table(_shown(key_prefix, pd.read_csv(summary_csv)))
        spec = study['spec']
        if str(study.get('kind', '')).startswith('sweep') and spec.get('axes'):
            plot_study_chart(table, spec, schema, metric_labels, key_prefix)
        elif study.get('kind') == 'compare' and spec.get('variants'):
            pairs = [(n, dict(c)) for n, c in spec['variants']]
            views.compare_study(table, pairs, metric_labels, key='%s_study_cmp' % key_prefix)

    hidden = st.session_state.get('%s_setup_outputs' % key_prefix) or set()
    pngs = []
    for fname in sorted(os.listdir(folder)):
        # chart files are named <something>_<metric>.png
        if fname.endswith('.png') and fname.split('_', 1)[-1].removesuffix('.png') not in hidden:
            pngs.append(fname)
    if pngs:
        with st.expander('Charts that were saved with the study'):
            png = st.selectbox('Chart', pngs, key='%s_study_png' % key_prefix)
            st.image(os.path.join(folder, png))
    ok_rows = [r for r in study['rows'] if r.get('status') == 'OK']
    if not ok_rows:
        return
    cols = st.columns([2, 2, 1])
    row_label = cols[0].selectbox('Row', [r['label'] for r in ok_rows], key='%s_study_row' % key_prefix)
    scen_name = cols[1].text_input('Save row as scenario', value='', key='%s_study_scen' % key_prefix)
    if cols[2].button('Save', key='%s_study_save' % key_prefix, disabled=not scen_name):
        row = None
        for r in ok_rows:
            if r['label'] == row_label:
                row = r
                break
        meta = {'run_id': row.get('run_id') or '', 'notes': 'from study %s, row %s' % (sid, row_label)}
        meta['run_length'] = study['spec'].get('run_length')
        meta['warmup'] = study['spec'].get('warmup')
        meta['scenario'] = study['spec'].get('scenario')
        meta['time_unit'] = st.session_state.get('%s_time_unit' % key_prefix)
        scenario_adder(key_prefix, Scenario_UI(scen_name, dict(row['parameters']), dict(row['outputs']), meta))
        st.success('Saved "%s".' % scen_name)


def render(*, worker, schema, metric_labels, key_prefix, simulator_name, sections=None, cache_live=False,
           scenario=None):
    st.session_state['%s_cache_live' % key_prefix] = cache_live
    st.session_state['%s_scenario' % key_prefix] = scenario
    st.session_state['%s_setup_outputs' % key_prefix] = set(worker.setup_outputs)
    unit = worker.time_unit
    st.session_state['%s_time_unit' % key_prefix] = unit
    st.session_state['%s_default_warmup' % key_prefix] = float(worker.default_warmup)
    tab_kw = dict(worker=worker, schema=schema, metric_labels=metric_labels, key_prefix=key_prefix)
    if unit is not None:
        st.sidebar.subheader('Warm-up and run length')
        default_length = float(worker.default_run_length)
        st.sidebar.number_input(
            'Warm-up [%s]' % (unit,), min_value=0.0, value=float(worker.default_warmup),
            step=max(1.0, default_length / 10), key='%s_warmup' % key_prefix,
            help='Every run and study first advances the simulator by this much and discards it, so the '
                 'start-up is not measured; the outputs cover only the run length after it. Keep it the '
                 'same across scenarios you compare.')
        st.sidebar.number_input(
            'Run length [%s]' % (unit,), min_value=0.0, value=default_length, step=max(1.0, default_length / 10),
            key='%s_run_length' % key_prefix,
            help='Every run and study advances the simulator by this much, in its own time unit, after '
                 'the inputs are applied, then reads the outputs. Keep it the same across scenarios '
                 'you compare.')
    if 'deterministic' not in worker.capabilities:
        st.sidebar.subheader('Repeats and seeds')
        st.sidebar.number_input(
            'Repeats per configuration',
            min_value=1, max_value=30, value=1, step=1,
            key='%s_repeats' % key_prefix,
            help='Studies run every configuration this many times; tables and charts show the means, and a '
                 'table shows n, mean, SD and the 95 % confidence interval.')
        st.sidebar.checkbox('Fixed seeds (reproducible)', value=True, key='%s_fixed_seeds' % key_prefix,
                            help='Repeat i of every configuration uses seed first + i, so a configuration and '
                                 'its comparison see the same random draws. Off: unseeded runs.')
        fixed = st.session_state.get('%s_fixed_seeds' % key_prefix, True)
        st.sidebar.number_input('First seed', min_value=0, value=1, step=1,
                                key='%s_first_seed' % key_prefix, disabled=not fixed)

    busy_with = worker.busy
    if busy_with:
        # a long job from an earlier page load is still going
        progress = dict(worker.progress)
        msg = 'The simulator is still busy with **%s**' % (busy_with,)
        if progress.get('total'):
            msg += ' (%s/%s run(s) done)' % (progress.get('done', 0), progress['total'])
        st.warning(msg + '. Its results are saved when it finishes; refresh to check.')
        st.code('\n'.join(worker.log_tail(12)), language=None)
        st.button('Refresh', key='%s_busy_refresh' % key_prefix)
        return

    if '%s_store' % key_prefix not in st.session_state:
        from sim_framework.provenance.scenario_store import ScenarioStore
        stack = worker.call('run_stack_info')
        st.session_state['%s_store' % key_prefix] = ScenarioStore(stack['root'])

    _evaluation_mode(worker, key_prefix)

    tabs = st.tabs(['Live', 'Compare', '1-D sweep', '2-D sweep', 'Studies'],
                   key='%s_tabs' % key_prefix, on_change='rerun')
    with tabs[0]:
        _tab_live(sections=sections, simulator_name=simulator_name, **tab_kw)
    with tabs[1]:
        _tab_compare(simulator_name=simulator_name, **tab_kw)
    with tabs[2]:
        tab_definition_1d(**tab_kw)
    with tabs[3]:
        tab_definition_2d(**tab_kw)
    with tabs[4]:
        tab_definition_for_studies(schema=schema, metric_labels=metric_labels, key_prefix=key_prefix)

    scenarios = scenario_getter(key_prefix)
    if not scenarios:
        return
    with st.sidebar.expander('Saved scenarios (%d, on disk)' % len(scenarios), expanded=False):
        for scen in scenarios:
            caption = '**%s**' % (scen.name,)
            if scen.metadata.get('run_id'):
                caption += " | run '%s'" % (scen.metadata['run_id'],)
            st.caption(caption)
            outs = _shown(key_prefix, scen.outputs)
            st.json({k: v for k, v in outs.items() if is_num(v)}, expanded=False)
        to_delete = st.selectbox('Delete scenario', [''] + [s.name for s in scenarios],
                                 key='%s_del_sel' % key_prefix)
        if to_delete and st.button("Delete '%s'" % to_delete, key='%s_del_btn' % key_prefix):
            scenario_deleter(key_prefix, to_delete)
            st.rerun()
