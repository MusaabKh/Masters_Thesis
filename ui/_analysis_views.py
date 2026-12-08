import re
from typing import Any, Callable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from sim_framework.analysis import insight
from sim_framework.analysis.labels import axis_title, wrap

# takes an axis value, gives back the text to show for it
Show = Callable[[Any], str]

LOWER, HIGHER, NEUTRAL = "#3a86ff", "#fb8500", "#6c757d"

COMBINED = "all changes together"

def short_label(label, limit=30):
    if len(label) <= limit:
        return label
    # drop anything in round brackets, that's mix detail nobody needs on a chart
    txt = re.sub(r"\s*\([^()]*\)", "", label).strip()
    return txt if txt else label

def compare_study(table, variants, metric_labels, key):
    base, rows = insight.split_base(table)
    if base is None or rows.empty:
        return
    inputs = set()
    for _, cols in variants:
        inputs.update(cols)
    inputs = sorted(inputs)
    outputs = insight.output_columns(table, exclude=inputs)

    st.markdown('**Scorecard**')
    scorecard(insight.pct_table(rows.set_index('label'), base, outputs), base, metric_labels,
              title="% change from the base run")
    names = [v[0] for v in variants]
    if len(names) > 2 and names[-1] == COMBINED:
        st.markdown('**Contribution of each change**')
        breakdown(table, names[:-1], inputs, metric_labels, key)

def _axis_wrapped():
    import altair as alt
    # labels carry \n, split them so altair draws one line each
    return alt.Axis(labelAngle=0, labelExpr="split(datum.label, '\\n')", labelLimit=0, labelPadding=4)

def _short_num(v):
    if abs(v) < 1e4:
        return format(v, ",.4g")  # can go exponential for very small numbers
    return format(v, ",.0f")

def _slice(cells, x, line, metric, order_x, order_line, *,
           cat_x, show_x, show_line, xlabel, linelabel, metric_labels):
    import altair as alt
    df = cells[[x, line, metric]].dropna(subset=[metric]).copy()
    df['value'] = df[metric].astype(float)

    lines_in_df = set(df[line])
    lines = [l for l in order_line if l in lines_in_df]
    df['series'] = df[line].map(show_line)
    line_sort = [show_line(l) for l in lines]

    legend = alt.Legend(title=wrap(axis_title(linelabel, 30), 30).split("\n"), orient='bottom', columns=2)
    color = alt.Color("series:N", sort=line_sort, legend=legend)
    y = alt.Y('value:Q', title=axis_title(_label(metric, metric_labels), 30).split("\n"),
              scale=alt.Scale(zero=False))
    x_title = axis_title(xlabel).split("\n")

    if cat_x:
        x_in_df = set(df[x])
        df["xv"] = df[x].map(lambda xv: _tick(show_x(xv)))
        xticks = [_tick(show_x(xv)) for xv in order_x if xv in x_in_df]
        plot = alt.Chart(df[["xv", "series", "value"]]).mark_bar().encode(
            x=alt.X("xv:N", title=x_title, sort=xticks, axis=_axis_wrapped()),
            xOffset=alt.XOffset("series:N", sort=line_sort), y=y, color=color)
    else:
        df["xv"] = df[x].astype(float)
        plot = alt.Chart(df[["xv", "series", "value"]]).mark_line(point=True)
        plot = plot.encode(x=alt.X("xv:Q", title=x_title), y=y, color=color)

    plot = plot.encode(tooltip=["xv", "series", "value:Q"]).properties(height=320)
    st.altair_chart(plot, use_container_width=True)

def show_waterfall(wf, step_names, metric_label, *,
                   base_name='Base run', combined_name="All changes together"):
    fig, note = _waterfall_figure(wf, step_names, metric_label, base_name=base_name, combined_name=combined_name)
    st.pyplot(fig)
    plt.close(fig)
    st.caption(note)

def cell_waterfall_2d(table, px, py, xs, ys, metric, *,
                      xlabel, ylabel, show_x, show_y, metric_labels, key):
    base, others = insight.split_base(table)
    if base is None or others.empty or metric not in others.columns:
        return
    st.markdown("**Contribution of each input (one cell)**")
    base_x, base_y = base.get(px), base.get(py)
    x_in_df, y_in_df = set(others[px]), set(others[py])
    xvalues = [v for v in xs if v != base_x and v in x_in_df]
    yvalues = [v for v in ys if v != base_y and v in y_in_df]

    if base_x not in x_in_df or base_y not in y_in_df or not xvalues or not yvalues:
        st.caption('Needs the base values of both inputs among the swept values '
                   '(%s: %s, %s: %s), so each change can also be read alone.'
                   % (xlabel, show_x(base_x), ylabel, show_y(base_y)))
        return

    c1, c2 = st.columns(2)
    xvalue = c1.selectbox(wrap(xlabel, 60), xvalues, format_func=show_x, key="%s_wf_x" % key)
    yvalue = c2.selectbox(wrap(ylabel, 60), yvalues, format_func=show_y, key="%s_wf_y" % key)
    result = insight.grid_waterfall(others, px, py, base, xvalue, yvalue, metric)
    if result is None:
        st.caption('This cell or one of its single-change cells has no result.')
        return
    step_names = ["%s -> %s" % (short_label(xlabel), show_x(xvalue)),
                  "%s -> %s" % (short_label(ylabel), show_y(yvalue))]
    show_waterfall(result, step_names, _label(metric, metric_labels),
                   base_name="Base run (%s, %s)" % (show_x(base_x), show_y(base_y)),
                   combined_name="Both changes together")

def scenario_pct(base_outputs, others, outputs):
    res = {}
    for col in outputs:
        res[col] = [insight.pct_change(other.get(col), base_outputs.get(col)) for other in others.values()]
    # float dtype so missing cells stay NaN
    return pd.DataFrame(res, index=list(others), dtype=float)

def _label(metric, metric_labels):
    return metric_labels.get(metric, metric)

def slices_2d(table, px, py, xs, ys, metric, *,
              xlabel, ylabel, show_x, show_y, metric_labels):
    _, rows = insight.split_base(table)
    if rows.empty or metric not in rows.columns:
        return

    def is_cat(col):
        return rows[col].dtype.kind not in 'if'  # anything that isn't int or float

    st.markdown("**Slices**")
    st.caption("Parallel lines (or equal steps between bars): the two inputs act independently. Lines that "
               "converge, spread or cross: the effect of one input depends on the other.")
    _slice(rows, px, py, metric, xs, ys, cat_x=is_cat(px), show_x=show_x,
           show_line=show_y, xlabel=xlabel, linelabel=ylabel, metric_labels=metric_labels)
    _slice(rows, py, px, metric, ys, xs, cat_x=is_cat(py), show_x=show_y,
           show_line=show_x, xlabel=ylabel, linelabel=xlabel, metric_labels=metric_labels)

def _tick(name):
    # x tick label, wrapped so it doesn't run into its neighbours
    return wrap(name, 18, max_lines=3)

def scorecard(pct, base, metric_labels, *, title="% change from the base"):
    pct = pct[[c for c in pct.columns if pct[c].notna().any()]]
    if pct.empty:
        st.caption("No numeric outputs to compare.")
        return
    data = pct.T  # one row per output
    vals = data.values.astype(float)
    # colour range from the 95th percentile of |change|
    range_ = 1.
    if np.isfinite(vals).any():
        range_ = float(np.nanpercentile(np.abs(vals), 95)) or 1.

    ylab = []
    for col in data.index:
        s = _label(col, metric_labels)
        if pd.notna(base.get(col)):
            s += "  (base %s)" % _short_num(float(base[col]))
        ylab.append(s)
    xlab = [wrap(str(c), 20, max_lines=4) for c in data.columns]

    width = 0.06 * max(len(s) for s in ylab) + 1.7 * len(xlab) + 1.5
    header_lines = max(s.count("\n") for s in xlab) + 1
    fig, ax = plt.subplots(figsize=(max(6.0, width), 0.42 * len(ylab) + 0.3 * header_lines + 0.8))
    cmap = plt.get_cmap("PuOr_r").copy()
    cmap.set_bad("#eeeeee")
    ax.imshow(np.ma.masked_invalid(vals), cmap=cmap, vmin=-range_, vmax=range_, aspect="auto")
    ax.set_xticks(range(len(xlab)), xlab, fontsize=9)
    ax.set_yticks(range(len(ylab)), ylab, fontsize=9)
    ax.xaxis.tick_top()
    for (i, j), v in np.ndenumerate(vals):
        if np.isfinite(v):
            textcolour = "white" if abs(v) > 0.6 * range_ else "black"
            ax.text(j, i, "%+.1f %%" % v, ha="center", va="center", fontsize=9, color=textcolour)
    ax.set_title(title + "\n(purple = lower, orange = higher; not better or worse)", fontsize=10)
    fig.tight_layout()
    st.pyplot(fig, use_container_width=False)
    plt.close(fig)

def breakdown(table, names, inputs, metric_labels, key, *, base_name="Base run", combined_name='All changes together'):
    base, others = insight.split_base(table)
    if base is None:
        return
    others = others.set_index("label")
    if any(v not in others.index for v in [*names, COMBINED]):
        return

    # only outputs with a base value, the ones that move most first
    outputs = [c for c in insight.output_columns(table, exclude=inputs) if pd.notna(base.get(c))]
    if not outputs:
        return
    change = {c: abs(insight.pct_change(others.loc[COMBINED, c], base[c]) or 0.0) for c in outputs}
    outputs.sort(key=lambda c: -change[c])
    chosen = st.selectbox('Output', outputs, format_func=lambda c: _label(c, metric_labels),
                          key="%s_wf_metric" % key)

    changes = [(name, float(others.loc[name, chosen])) for name in names]
    wf = insight.waterfall(float(base[chosen]), changes, float(others.loc[COMBINED, chosen]))
    show_waterfall(wf, list(names), _label(chosen, metric_labels),
                   base_name=base_name, combined_name=combined_name)

def outputs_pct_1d(table, xcol, order, *, categorical, xlabel,
                   show, metric_labels, key):
    import altair as alt
    base_run, data = insight.split_base(table)
    if base_run is None or data.empty:
        return
    pct = insight.pct_table(data, base_run, insight.output_columns(table, exclude=[xcol]))
    changed = insight.changing(pct)
    st.markdown("**All outputs: % change from the base run**")
    if not changed:
        st.caption("No output changes along this sweep.")
        return
    chosen = st.multiselect("Outputs", changed, default=changed,
                            format_func=lambda c: _label(c, metric_labels), key="%s_pct_outs" % key)
    target = st.number_input("Target line (% change, optional)", value=None, step=1.0,
                             placeholder="none", key="%s_pct_target" % key)
    if not chosen:
        return

    names = {c: _label(c, metric_labels) for c in chosen}
    long = pct[chosen].assign(x=data[xcol].values)
    long = long.melt(id_vars="x", var_name="output", value_name="pct")
    long["output"] = long["output"].map(names)
    long = long.dropna(subset=["pct"])

    common = dict(y=alt.Y("pct:Q", title="% change from base"), color=alt.Color("output:N", title=None),
                  tooltip=["x", "output", alt.Tooltip("pct:Q", format="+.2f")])
    title = axis_title(xlabel).split("\n")
    if categorical:
        in_data = [v for v in order if v in set(data[xcol])]
        long["x"] = long["x"].map(lambda v: _tick(show(v)))
        x = alt.X("x:N", title=title, sort=[_tick(show(v)) for v in in_data], axis=_axis_wrapped())
        chart = alt.Chart(long).mark_bar().encode(x=x, xOffset=alt.XOffset("output:N"), **common)
    else:
        chart = alt.Chart(long).mark_line(point=True).encode(x=alt.X("x:Q", title=title), **common)
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="black", size=.6).encode(y="y:Q")
    layers = [chart, zero]
    if target is not None:
        rule = alt.Chart(pd.DataFrame({"y": [target]})).mark_rule(color="red", strokeDash=[6, 4])
        layers.append(rule.encode(y="y:Q"))
    st.altair_chart(alt.layer(*layers).properties(height=340), use_container_width=True)
    if target is None:
        return

    reaches, doesnt_reach = [], []
    for c in chosen:
        if not categorical:
            crosses = insight.crossings(data[xcol].astype(float), pct[c], target)
            if crosses:
                reaches.append("%s (at %s)" % (names[c], ", ".join(format(xc, ".4g") for xc in crosses)))
            else:
                doesnt_reach.append(names[c])
            continue
        xs = []
        for xv, p in zip(data[xcol], pct[c]):
            if pd.isna(p):
                continue
            # a negative target counts as reached from above
            if (target >= 0 and p >= target) or (target < 0 and p <= target):
                xs.append(show(xv))
        if xs:
            reaches.append("%s (%s)" % (names[c], ", ".join(xs)))
        else:
            doesnt_reach.append(names[c])
    text = "**Reach %s %%:** %s" % (format(target, "+g"), "; ".join(reaches) if reaches else "none")
    if doesnt_reach:
        text += "  \n**Don't reach it in the swept range:** %s" % ", ".join(doesnt_reach)
    st.caption(text)

def _waterfall_figure(wf, step_names, metric_label, *, base_name, combined_name):
    base_val, final_val = wf["base"], wf["combined"]
    interaction = insight.interaction_is_material(wf)
    small = 1e-9 * max(abs(base_val), 1.)

    def clean(x):
        # float noise shouldn't show up as a tiny change
        if abs(x) < small:
            return 0.0
        return x

    labels = [base_name]
    step_changes = []
    for name, (_, change) in zip(step_names, wf["steps"]):
        labels.append(name)
        step_changes.append(clean(change))
    if interaction:
        labels.append("Extra effect of combining them")
        step_changes.append(wf["interaction"])
    labels.append(combined_name)

    fig, ax = plt.subplots(figsize=(max(7.0, 2.3 * len(labels)), 4.6))
    ax.bar(0, base_val, color=NEUTRAL, width=.6)
    ax.text(0, base_val, _short_num(base_val), ha="center", va="bottom", fontsize=9)
    height = base_val
    bar_tops = [base_val]
    for i, change in enumerate(step_changes, start=1):
        ax.bar(i, change, bottom=height, color=LOWER if change < 0 else HIGHER, width=.6)
        pct_of_base = " (%+.1f %%)" % (change / abs(base_val) * 100) if base_val else ""
        ax.text(i, max(height, height + change), format(change, "+,.4g") + pct_of_base,
                ha="center", va="bottom", fontsize=9)
        height += change
        bar_tops.append(height)
    lastbar = len(labels) - 1
    ax.bar(lastbar, final_val, color=NEUTRAL, width=.6)
    ax.text(lastbar, final_val, _short_num(final_val), ha="center", va="bottom", fontsize=9)
    bar_tops.append(final_val)

    ax.set_xticks(range(len(labels)), [wrap(s, 24, max_lines=6) for s in labels], fontsize=8)
    lo, hi = min(bar_tops), max(bar_tops)
    margin = (hi - lo) or abs(hi) * 0.05 or 1.0
    ax.set_ylim(lo - .6 * margin, hi + 0.35 * margin)
    ax.set_ylabel(axis_title(metric_label, 30))
    ax.set_title(axis_title(
        "%s: contribution of each change (blue = lower, orange = higher)" % metric_label, 70))
    fig.tight_layout()

    if interaction:
        note = ("Combining the changes adds %s beyond the sum of their single effects."
                % format(wf['interaction'], "+,.4g"))
    else:
        total_of_steps = clean(sum(change for _, change in wf["steps"]))
        total_change = clean(final_val - base_val)
        note = ("The changes add up: their single effects sum to %s, together %s."
                % (format(total_of_steps, "+,.4g"), format(total_change, "+,.4g")))
    return fig, note + " The axis doesn't start at 0."
