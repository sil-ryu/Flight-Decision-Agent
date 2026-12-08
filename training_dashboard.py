"""Live dashboard for the course-wide training pipeline (AI Principles weeks 1-12).

    streamlit run training_dashboard.py          # then start a run here, or:
    python -m flight_agent train                 # in a terminal

It reads the JSON-lines progress log that `flight_agent.training.pipeline` writes to
reports/training/<run>.jsonl and refreshes every two seconds while a run is active.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from flight_agent import config as C
from flight_agent.progress import read_events
from flight_agent.training.pipeline import RUN_DIR, STAGES

# validated categorical order (dataviz reference palette, light mode); slots 2-5 sit below 3:1 on
# white, so every multi-series chart carries direct end labels and a table view
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
TEXT_2 = "#666666"
STALE_S = 90                     # no event for this long and no run_end -> process probably stopped
ALGO_LABEL = {"hill_climbing": "hill climbing", "random_restart_hc": "random-restart HC",
              "simulated_annealing": "simulated annealing", "local_beam": "local beam",
              "genetic_algorithm": "genetic algorithm"}
WEEK_NAMES = {"W1": "Intelligent agents", "W2": "Search", "W3": "Beyond classical search",
              "W4": "Adversarial search", "W6": "Propositional logic", "W7": "First-order logic",
              "W9": "Knowledge graphs + RAG", "W10": "Bayesian networks", "W11": "Reasoning over time",
              "W12": "Simple decisions", "-": "Data and saving"}
WORD = {"waiting": "○ waiting", "running": "● running", "done": "✓ done", "failed": "✕ failed"}

st.set_page_config(page_title="Training progress - Flight Decision Agent", layout="wide")


# --------------------------------------------------------------------------- run state
def list_runs() -> list:
    return sorted((p for p in RUN_DIR.glob("*.jsonl")), reverse=True) if RUN_DIR.exists() else []


def default_stages():
    return [{"key": k, "label": l, "week": wk, "kind": kd, "weight": w} for k, l, wk, kd, w in STAGES]


def summarise(events: list) -> dict:
    """Fold the event stream into per-stage status, metrics and logs."""
    start = next((e for e in events if e["kind"] == "run_start"), None)
    defs = start["stages"] if start else default_stages()
    known = {d["key"]: d for d in default_stages()}
    stages = {}
    for d in defs:                      # older runs: no week/kind in the log
        d = {**known.get(d["key"], {"week": "-", "kind": ""}), **d}
        stages[d["key"]] = {**d, "status": "waiting", "done": 0, "total": None, "t0": None, "t1": None, "item": None}
    metrics, logs, end = [], [], None
    for e in events:
        k, s = e["kind"], stages.get(e.get("stage"))
        if k == "start" and s:
            s.update(status="running", t0=e["t"], total=e.get("total"))
        elif k == "step" and s:
            s.update(done=e["done"], total=e["total"], item=e.get("item"))
            if s["status"] == "waiting":
                s.update(status="running", t0=e["t"])
        elif k == "end" and s:
            s.update(status="done", t1=e["t"])
        elif k == "metric":
            metrics.append(e)
        elif k == "log":
            logs.append(e)
        elif k == "run_end":
            end = e
    if end and end.get("status") == "failed":
        for s in stages.values():
            if s["status"] == "running":
                s["status"] = "failed"
    for s in stages.values():
        s["frac"] = 1.0 if s["status"] == "done" else (min(1.0, s["done"] / s["total"]) if s["total"] else 0.0)
    total_w = sum(s["weight"] for s in stages.values()) or 1
    overall = sum(s["weight"] * s["frac"] for s in stages.values()) / total_w
    t_first = events[0]["t"] if events else time.time()
    t_last = events[-1]["t"] if events else time.time()
    if end:
        status = "Finished" if end.get("status") == "done" else "Failed"
    elif time.time() - t_last > STALE_S:
        status = "Stopped?"
    else:
        status = "Running"
    return {"stages": stages, "metrics": metrics, "logs": logs, "end": end, "overall": overall,
            "status": status, "t_first": t_first, "t_last": t_last,
            "config": start.get("config", {}) if start else {}}


def metric_events(state, name, stage=None):
    return [m for m in state["metrics"] if m.get("name") == name and (stage is None or m.get("stage") == stage)]


def fmt_s(sec: float) -> str:
    sec = int(max(sec, 0))
    return f"{sec // 60}m {sec % 60:02d}s" if sec >= 60 else f"{sec}s"


def is_active(path: Path) -> bool:
    ev = read_events(path)
    return bool(ev) and not any(e["kind"] == "run_end" for e in ev) and time.time() - ev[-1]["t"] < STALE_S


def start_run(tune: bool, rebuild: bool) -> None:
    args = [sys.executable, "-m", "flight_agent", "train"] + ([] if tune else ["--no-tune"]) + \
           (["--rebuild-data"] if rebuild else [])
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    out = open(RUN_DIR / "last_launch_console.txt", "w")
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS) if sys.platform == "win32" else 0
    subprocess.Popen(args, cwd=str(C.ROOT), stdout=out, stderr=subprocess.STDOUT, creationflags=flags,
                     start_new_session=sys.platform != "win32")


# --------------------------------------------------------------------------- charts
def line_chart(df, x, y, series, x_title, y_title, y_format, height=260, log_x=False, domain=None):
    x_enc = alt.X(f"{x}:Q", title=x_title, scale=alt.Scale(type="log") if log_x else alt.Undefined)
    tips = [alt.Tooltip(f"{x}:Q", title=x_title), alt.Tooltip(f"{y}:Q", title=y_title, format=y_format)]
    if series:
        domain = domain or list(dict.fromkeys(df[series]))
        color = alt.Color(f"{series}:N", scale=alt.Scale(domain=domain, range=SERIES[:len(domain)]),
                          legend=alt.Legend(orient="top", title=None))
        base = alt.Chart(df).encode(x=x_enc, y=alt.Y(f"{y}:Q", title=y_title, scale=alt.Scale(zero=False)),
                                    color=color, tooltip=[alt.Tooltip(f"{series}:N", title="series")] + tips)
        last = df.sort_values(x).groupby(series, as_index=False).tail(1)
        labels = alt.Chart(last).mark_text(align="left", dx=8, color=TEXT_2).encode(
            x=alt.X(f"{x}:Q", scale=alt.Scale(type="log") if log_x else alt.Undefined), y=f"{y}:Q", text=f"{series}:N")
        layers = base.mark_line(strokeWidth=2) + base.mark_point(size=50, filled=True, opacity=1) + labels
    else:
        base = alt.Chart(df).encode(x=x_enc, y=alt.Y(f"{y}:Q", title=y_title, scale=alt.Scale(zero=False)),
                                    tooltip=tips)
        layers = base.mark_line(strokeWidth=2, color=SERIES[0]) + base.mark_point(size=50, filled=True, opacity=1,
                                                                                  color=SERIES[0])
    return layers.properties(height=height)


def bar_chart(df, cat, val, cat_title, val_title, fmt, sort=None, height=None, rule=None, rule_label=None):
    height = height or max(140, 26 * len(df))
    bars = alt.Chart(df).mark_bar(color=SERIES[0], cornerRadiusEnd=4, size=18).encode(
        y=alt.Y(f"{cat}:N", sort=sort, title=cat_title),
        x=alt.X(f"{val}:Q", title=val_title),
        tooltip=[alt.Tooltip(f"{cat}:N", title=cat_title), alt.Tooltip(f"{val}:Q", title=val_title, format=fmt)])
    chart = bars + bars.mark_text(align="left", dx=4, color=TEXT_2).encode(text=alt.Text(f"{val}:Q", format=fmt))
    if rule is not None:
        r = alt.Chart(pd.DataFrame({"v": [rule], "label": [rule_label]}))
        chart = chart + r.mark_rule(color=TEXT_2, strokeDash=[4, 3], strokeWidth=2).encode(
            x="v:Q", tooltip=[alt.Tooltip("label:N", title=""), alt.Tooltip("v:Q", format=fmt)])
        chart = chart + r.mark_text(align="left", dx=4, dy=-6, color=TEXT_2, baseline="bottom").encode(
            x="v:Q", y=alt.value(0), text="label:N")
    return chart.properties(height=height)


def render_generic(state, key):
    """Headline, tables and charts a course stage emitted."""
    for h in metric_events(state, "headline", key)[-1:]:
        st.markdown(f"**Result:** {h['text']}")
    for c in metric_events(state, "chart", key):
        df = pd.DataFrame(c["rows"])
        if df.empty:
            continue
        st.markdown(f"**{c['title']}**")
        if c.get("caption"):
            st.caption(c["caption"])
        if c["chart_type"] == "bar":
            st.altair_chart(bar_chart(df, c["x"], c["y"], c["x_title"], c["y_title"], c["fmt"], sort=c.get("sort")),
                            width="stretch")
        else:
            st.altair_chart(line_chart(df, c["x"], c["y"], c.get("series"), c["x_title"], c["y_title"], c["fmt"],
                                       log_x=c.get("log_x", False)), width="stretch")
        with st.expander("Table view"):
            st.dataframe(df, width="stretch", hide_index=True)
    for t in metric_events(state, "table", key):
        st.markdown(f"**{t['title']}**")
        if t.get("caption"):
            st.caption(t["caption"])
        st.dataframe(pd.DataFrame(t["rows"]), width="stretch", hide_index=True)


# --------------------------------------------------------------------------- stage-specific panels
def panel_calibration(state):
    cal = pd.DataFrame([{"model": m["model"], "w": m["w"], "log-loss": m["value"]}
                        for m in metric_events(state, "temper_logloss")])
    if cal.empty:
        return
    st.markdown("**TAF weight calibration** - log-loss of the actual category 1-3 h ahead on training "
                "points, per weight on the TAF evidence (lower is better).")
    st.altair_chart(line_chart(cal, "w", "log-loss", "model", "weight on TAF evidence", "log-loss", ".4f",
                               domain=["semi-markov", "markov"]), width="stretch")
    chosen = metric_events(state, "chosen_temper")
    if chosen:
        st.write("Chosen weights: " + ", ".join(f"{k} **{v}**" for k, v in chosen[-1]["value"].items()))
    with st.expander("Table view"):
        st.dataframe(cal.pivot(index="w", columns="model", values="log-loss").round(4), width="stretch")


def panel_durations(state):
    hz = metric_events(state, "hazard")
    if not hz:
        return
    h = hz[-1]
    st.markdown("**Below-minimums spells: chance of ending in the next 15 min, by how long the spell has "
                "lasted.** The dashed line is the Markov model, which ignores age.")
    blm = pd.DataFrame({"spell age": h["buckets"], "P(ends in next 15 min)": h["value"][-1]})
    st.altair_chart(bar_chart(blm, "spell age", "P(ends in next 15 min)", "spell age", "P(ends in next 15 min)",
                              ".3f", sort=h["buckets"], rule=h["markov"][-1], rule_label="Markov (any age)"),
                    width="stretch")
    with st.expander("Table view: all categories"):
        tab = pd.DataFrame(h["value"], index=h["categories"], columns=h["buckets"]).round(3)
        tab.insert(0, "Markov (any age)", np.round(h["markov"], 3))
        st.dataframe(tab, width="stretch")


def panel_taf(state):
    taf = metric_events(state, "taf_accuracy_by_lead")
    if taf:
        t = taf[-1]
        st.markdown(f"**TAF sensor model** - share of hours the TAF category matched the observed one "
                    f"({t['pairs']:,} forecast-hour pairs).")
        st.altair_chart(bar_chart(pd.DataFrame({"lead": t["leads"], "accuracy": t["value"]}), "lead", "accuracy",
                                  "forecast lead", "TAF category accuracy", ".0%", sort=t["leads"]), width="stretch")


def panel_bn(state):
    bn = metric_events(state, "bn_summary")
    if not bn:
        return
    b = bn[-1]
    m1, m2 = st.columns(2)
    m1.metric("Training rows", f"{b['rows']:,}")
    m2.metric("Parameters", f"{b['parameters']:,}")
    pm = pd.DataFrame({"category": b["categories"], "P(missed approach)": b["p_missed_by_category"]})
    st.altair_chart(bar_chart(pm, "category", "P(missed approach)", "category",
                              "P(missed approach | category), no other evidence", ".1%", sort=b["categories"]),
                    width="stretch")


def panel_tuning(state):
    ev = metric_events(state, "search_eval")
    if not ev:
        return
    sd = pd.DataFrame([{"algorithm": ALGO_LABEL.get(e["algorithm"], e["algorithm"]), "evaluation": e["eval"],
                        "best cost $": e["best_cost"], "cost $": e["cost"], "params": str(tuple(e["params"]))}
                       for e in ev])
    dom = [ALGO_LABEL[a] for a in ALGO_LABEL if ALGO_LABEL[a] in set(sd["algorithm"])]
    st.markdown("**Best mean replayed cost on the training scenarios so far**, per algorithm, against the "
                "number of objective evaluations (lower is better).")
    st.altair_chart(line_chart(sd, "evaluation", "best cost $", "algorithm", "objective evaluations",
                               "best training cost ($)", "$,.0f", domain=dom), width="stretch")
    res = metric_events(state, "tuning_result")
    if res:
        r = res[-1]
        st.markdown(f"**Result:** {ALGO_LABEL.get(r['best_algorithm'])} selected -> thresholds (approach p, hold p, "
                    f"max hold min) = {tuple(r['params'])}, training cost ${r['train_cost']:,.0f}; "
                    f"{r['distinct']} distinct policies evaluated.")
    with st.expander("Table view"):
        st.dataframe(sd.groupby("algorithm").agg(evaluations=("evaluation", "max"),
                                                 best_cost=("best cost $", "min")).round(0), width="stretch")


def panel_validation(state):
    val = metric_events(state, "validation")
    if val:
        v = val[-1]
        st.markdown(f"**Held-out forecast check** on {v['points']} LIFR/BLM situations in Feb-Mar (never used "
                    "for training). Lower is better for both scores.")
        st.dataframe(pd.DataFrame(v["overall"]).T.rename(columns={"log_loss": "log-loss",
                                                                 "brier_at_or_above_mins": "Brier (at/above mins)"}),
                     width="stretch")
        with st.expander("By age of the bad-weather spell"):
            st.dataframe(pd.DataFrame(v["by_age"]), width="stretch", hide_index=True)


PANELS = {"hmm_calibration": panel_calibration, "hmm_durations": panel_durations, "hmm_taf": panel_taf,
          "bn": panel_bn, "tuning": panel_tuning, "validation": panel_validation}


def stage_header(s, now, running):
    dur = ""
    if s["t0"]:
        dur = " · " + fmt_s((s["t1"] or (now if running else s["t0"])) - s["t0"])
    st.markdown(f"#### {s['label']}")
    st.caption(f"{WORD[s['status']]} · {s['kind']}{dur}")
    if s["status"] in ("running", "failed"):
        detail = f"{s['done']:,} / {s['total']:,}" if s["total"] else ""
        st.progress(s["frac"], text=(detail + (f" · {s['item']}" if s["item"] else "")) or None)


# --------------------------------------------------------------------------- sidebar
runs = list_runs()
with st.sidebar:
    st.header("Training runs")
    active = next((r for r in runs if is_active(r)), None)
    tune = st.checkbox("Include W3/W1/W12/W4 stages", True, help="Local-search tuning and everything that uses it")
    rebuild = st.checkbox("Re-parse raw data first (slow)", False)
    if st.button("Start new training run", type="primary", disabled=active is not None,
                 help="A run is already in progress" if active else None):
        start_run(tune, rebuild)
        with st.spinner("Starting..."):
            for _ in range(30):
                time.sleep(0.5)
                if list_runs() and list_runs()[0] not in runs:
                    break
        st.session_state.pop("run_choice", None)
        st.rerun()
    runs = list_runs()
    if not runs:
        st.info("No training runs yet. Start one above, or run `python -m flight_agent train`.")
        st.stop()
    choice = st.selectbox("Run", runs, format_func=lambda p: p.stem + ("  (running)" if is_active(p) else ""),
                          key="run_choice")
    auto = st.toggle("Auto-refresh every 2 s", True)
    st.caption(f"Log: `{choice.relative_to(C.ROOT)}`")

st.title("Course training pipeline - AI Principles weeks 1-12")
weeks_in_order = ["W1", "W2", "W3", "W4", "W6", "W7", "W9", "W10", "W11", "W12"]
view_choice = st.segmented_control("View", ["Overview"] + [f"{w} {WEEK_NAMES[w]}" for w in weeks_in_order],
                                   default="Overview", key="view")


# --------------------------------------------------------------------------- main view
@st.fragment(run_every=2 if auto else None)
def view(path: Path, view_name: str):
    state = summarise(read_events(path))
    now = time.time()
    running = state["status"] == "Running"
    elapsed = (now if running else state["t_last"]) - state["t_first"]
    p = state["overall"]

    c1, c2, c3, c4 = st.columns(4)
    icon = {"Running": "●", "Finished": "✓", "Failed": "✕", "Stopped?": "⚠"}[state["status"]]
    c1.metric("Status", f"{icon} {state['status']}")
    c2.metric("Overall progress", f"{p:.0%}")
    c3.metric("Elapsed", fmt_s(elapsed))
    eta = elapsed * (1 - p) / p if running and p > 0.05 else None
    c4.metric("Time left (rough)", fmt_s(eta) if eta is not None else "-")
    st.progress(p)
    if state["status"] == "Stopped?":
        st.warning(f"No update for {fmt_s(now - state['t_last'])} and the run never reported an end. "
                   "The training process was probably stopped or crashed.")
    if state["end"] and state["end"].get("status") == "failed":
        st.error(f"Run failed in stage `{state['end'].get('stage')}`: {state['end'].get('error')}")
        with st.expander("Traceback"):
            st.code(state["end"].get("traceback", ""), language=None)

    stages = list(state["stages"].values())
    if not view_name or view_name == "Overview":
        st.caption(f"Last update {fmt_s(now - state['t_last'])} ago · config: "
                   + ", ".join(f"{k}={v}" for k, v in state["config"].items()))
        st.subheader("Stages")
        for s in stages:
            a, b, c = st.columns([1.1, 5, 5])
            a.markdown(f"**{s['week']}**")
            b.markdown(f"{s['label']}  \n<span style='color:{TEXT_2}'>{WORD[s['status']]} · {s['kind']}</span>",
                       unsafe_allow_html=True)
            detail = f"{s['done']:,} / {s['total']:,}" if s["total"] and s["status"] != "done" else ""
            if s["item"] and s["status"] == "running":
                detail += f" · {s['item']}"
            if s["t0"]:
                detail = (detail + " · " if detail else "") + fmt_s((s["t1"] or (now if running else state["t_last"])) - s["t0"])
            c.progress(s["frac"], text=detail or None)
            h = metric_events(state, "headline", s["key"])
            if h and s["status"] == "done":
                b.caption(h[-1]["text"])
        st.subheader("Log")
        st.code("\n".join(time.strftime("%H:%M:%S", time.localtime(e["t"]))
                          + f"  [{e.get('stage') or 'run'}] {e['msg']}" for e in state["logs"][-20:])
                or "(no messages yet)", language=None)
        return

    week = view_name.split(" ", 1)[0]
    mine = [s for s in stages if s["week"] == week]
    if not mine:
        st.info(f"This run has no {week} stage (for example, tuning was switched off).")
        return
    for s in mine:
        stage_header(s, now, running)
        if s["key"] in PANELS:
            PANELS[s["key"]](state)
        render_generic(state, s["key"])
        if s["status"] == "waiting":
            st.info("Waiting for this stage to start...")
        st.divider()


view(choice, view_choice)
