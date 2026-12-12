"""Streamlit dashboard for the Flight Decision Agent.

    streamlit run app.py
"""
from __future__ import annotations

import json

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from flight_agent import config as C
from flight_agent.__main__ import COURSE_MAP

SERIES_1, SERIES_2 = "#257de0", "#f47230"      # validated categorical slots 1-2 (dataviz palette)
TEXT_2 = "#666666"

st.set_page_config(page_title="Flight Decision Agent", layout="wide")


@st.cache_resource
def load_agent():
    from flight_agent.agent import FlightDecisionAgent
    from flight_agent.data.store import WeatherStore
    return FlightDecisionAgent(WeatherStore.load())


agent = load_agent()

with st.sidebar:
    st.header("Situation")
    dest = st.selectbox("Destination", C.STATIONS, index=C.STATIONS.index("KBOS"))
    # The archive holds winters only (Nov-Mar), so pick the winter first, then a date inside it.
    first, last = agent.store.period
    winters = list(range(C.winter_of(first), C.winter_of(last) + 1))
    winter = st.selectbox("Winter", winters[::-1], format_func=lambda y: f"{y}-{(y + 1) % 100:02d}")
    lo = max(pd.Timestamp(f"{winter}-11-01"), first.normalize()).date()
    hi = min(pd.Timestamp(f"{winter + 1}-03-31"), last.normalize()).date()
    date = st.date_input("Date (UTC)", min(max(pd.Timestamp(f"{winter + 1}-02-07").date(), lo), hi),
                         min_value=lo, max_value=hi, key=f"date_{winter}")
    if pd.Timestamp(date) < pd.Timestamp(C.TRAIN_END):
        st.caption("Training period: the models have seen this weather. Held-out test months start "
                   f"{pd.Timestamp(C.TRAIN_END):%d %b %Y}.")
    hhmm = st.text_input("Time (UTC, HH:MM)", "17:30")
    fuel = st.slider("Discretionary holding fuel (min)", 0, 120, 60, 5)
    alt_fuel = st.slider("Fuel to alternate (min)", 20, 90, 45, 5)
    eta = st.slider("Minutes until approach fix", 0, 60, 0, 15)
    durations = st.radio("Weather durations (W11)", ["semi-markov", "markov"], horizontal=True,
                         help="semi-Markov: the chance that fog/snow ends depends on how long it has lasted")
    full = st.checkbox("Run all teaching cross-checks", True)
    brief = st.checkbox("Briefing + JEV second opinion", True,
                        help="JEV (TypeSafe decision model) is asked only if JEV_API_KEY is set in .env")
    go = st.button("Decide", type="primary")

st.title("Flight Decision Agent - wait or reroute?")
tabs = st.tabs(["Decision", "Weather model (W11)", "Approach risk (W10)", "Logic (W6/W7)",
                "Route (W2)", "Planning (W3/W4/W12)", "Knowledge & briefing (W9)", "Backtest", "Course map"])

if go or "decision" not in st.session_state:
    from flight_agent.agent import FlightSituation
    sit = FlightSituation(dest, pd.Timestamp(f"{date} {hhmm}"), holding_fuel_min=fuel,
                          alternate_fuel_min=alt_fuel, eta_min=eta)
    agent.durations = durations
    with st.spinner("Reasoning..."):
        st.session_state.decision = agent.decide(sit, full=full, briefing=brief)
d = st.session_state.decision
det = d.details

with tabs[0]:
    c1, c2, c3 = st.columns(3)
    c1.metric("Recommendation", {"APPROACH": "PROCEED", "HOLD": "WAIT", "DIVERT": "REROUTE"}[d.action])
    c2.metric("Alternate", det["route"]["alternate"])
    out = det["decision_model"]["outcomes"][d.action]
    c3.metric("P(land at destination)", f"{out['p_land_destination']:.0%}")
    st.write(f"**{d.label}**")
    st.code(f"METAR  {det['percepts']['metar']}\nTAF@ETA {det['percepts']['taf_at_eta']}", language=None)
    ce = pd.DataFrame({"action": list(d.certainty_equivalent_cost),
                       "cost": list(d.certainty_equivalent_cost.values())}).sort_values("cost")
    st.subheader("Certainty-equivalent cost by first action (lower is better)")
    bars = alt.Chart(ce).mark_bar(color=SERIES_1, cornerRadiusEnd=4, size=22).encode(
        x=alt.X("cost:Q", title="USD"), y=alt.Y("action:N", sort=None, title=None),
        tooltip=["action", alt.Tooltip("cost:Q", format="$,.0f")])
    labels = bars.mark_text(align="left", dx=4, color=TEXT_2).encode(text=alt.Text("cost:Q", format="$,.0f"))
    st.altair_chart((bars + labels).properties(height=160), width="stretch")
    st.dataframe(pd.DataFrame(det["decision_model"]["outcomes"]).T, width="stretch")

with tabs[1]:
    f = det["forecast"]
    b, p = np.array(f["beliefs"]), np.array(f["prediction_without_taf"])
    times = pd.to_datetime(f["times"])
    df = pd.concat([pd.DataFrame({"time": times, "P": 1 - b[:, -1], "series": "HMM + TAF evidence"}),
                    pd.DataFrame({"time": times, "P": 1 - p[:, -1], "series": "HMM prediction only"})])
    st.subheader(f"P({dest} at or above landing minimums)")
    color = alt.Color("series:N", scale=alt.Scale(domain=["HMM + TAF evidence", "HMM prediction only"],
                                                    range=[SERIES_1, SERIES_2]), legend=alt.Legend(orient="top"))
    lines = alt.Chart(df).mark_line(strokeWidth=2).encode(
        x=alt.X("time:T", title="UTC"), y=alt.Y("P:Q", scale=alt.Scale(domain=[0, 1]), title="probability"),
        color=color, tooltip=["series", alt.Tooltip("time:T", format="%d %H:%M"), alt.Tooltip("P:Q", format=".2f")])
    ends = alt.Chart(df[df["time"] == df["time"].max()]).mark_text(align="left", dx=6, color=TEXT_2).encode(
        x="time:T", y="P:Q", text="series:N")
    st.altair_chart((lines + ends).properties(height=320), width="stretch")
    st.write("Viterbi most likely sequence: " + " - ".join(f["viterbi"]))

    cur = int(np.argmax(b[0]))
    age = f.get("current_category_age_min", 0)
    st.subheader(f"Will a window open? P({dest} reaches LIFR or better within the hold | "
                 f"{C.CATEGORIES[cur]} for ~{age:.0f} min, no TAF)")
    if cur >= 3:
        k = np.arange(17)
        curves = pd.concat([
            pd.DataFrame({"minutes": 15 * k, "P": agent.hmm.clearing_curve(cur, "semi-markov", int(age // 15)),
                          "series": "semi-Markov (age-aware)"}),
            pd.DataFrame({"minutes": 15 * k, "P": agent.hmm.clearing_curve(cur, "markov"),
                          "series": "Markov (memoryless)"})])
        ccol = alt.Color("series:N", scale=alt.Scale(domain=["semi-Markov (age-aware)", "Markov (memoryless)"],
                                                     range=[SERIES_1, SERIES_2]), legend=alt.Legend(orient="top"))
        cl = alt.Chart(curves).mark_line(strokeWidth=2, interpolate="step-after").encode(
            x=alt.X("minutes:Q", title="minutes of holding"),
            y=alt.Y("P:Q", scale=alt.Scale(domain=[0, 1]), title="probability"), color=ccol,
            tooltip=["series", "minutes", alt.Tooltip("P:Q", format=".2f")])
        cend = alt.Chart(curves[curves["minutes"] == curves["minutes"].max()]).mark_text(
            align="left", dx=6, color=TEXT_2).encode(x="minutes:Q", y="P:Q", text="series:N")
        st.altair_chart((cl + cend).properties(height=280), width="stretch")
        hz = pd.DataFrame(agent.hmm.hazard, index=C.CATEGORIES,
                          columns=["< 1 h", "1-2 h", "2-4 h", ">= 4 h"]).round(3)
        hz.insert(0, "Markov (any age)", np.round(agent.hmm.markov_hazard(), 3))
        with st.expander("Table view: learned P(category ends in the next 15 min | how long it has lasted)"):
            st.dataframe(hz)
    else:
        st.caption("Destination is above LIFR at the decision time; the clearing curve applies to LIFR/BLM.")
    with st.expander("Table view: full belief over categories"):
        st.dataframe(pd.DataFrame(b, columns=C.CATEGORIES, index=times).round(3))
    if "kalman" in det:
        st.write("Kalman visibility trend:", det["kalman"])
    if "particle_filter" in det:
        st.write("Particle filter vs exact filtering:", det["particle_filter"])

with tabs[2]:
    st.json(det["bayes_net"])
    if "inference_comparison" in det:
        st.write("P(Missed | evidence) by inference method (Gibbs mixes slowly here because "
                 "P(BelowMins | Category) is near-deterministic):")
        st.json(det["inference_comparison"])
    if "fuzzy" in det:
        st.write("Fuzzy description (vagueness, not probability):", det["fuzzy"])

with tabs[3]:
    st.subheader("Propositional rule book (forward chaining)")
    st.json({"percepts": det["rules"]["percepts"], "permitted": det["rules"]["permitted"]})
    st.code("\n".join(det["rules"]["trace"]), language=None)
    if "resolution_proofs" in det["rules"]:
        st.write("Resolution refutation proof per action, and truth-table model check:")
        st.json({"proofs": det["rules"]["resolution_proofs"], "model_check": det["rules"]["model_check"]})
    st.subheader("First-order KB: suitable alternates")
    st.json(det["alternates"])

with tabs[4]:
    st.json({k: v for k, v in det["route"].items() if k != "algorithm_comparison"})
    if "algorithm_comparison" in det["route"]:
        st.dataframe(pd.DataFrame(det["route"]["algorithm_comparison"]), width="stretch")

with tabs[5]:
    st.subheader("Optimal contingency policy (expectimax)")
    st.code("\n".join(det["decision_model"]["policy_tree"]), language=None)
    upd = det["week12"].get("wait_for_update")
    if upd:
        st.subheader("Wait for the next weather update? (information gathering, W12)")
        names = {"PROCEED": "approach now", "REROUTE": "divert now", "WAIT": "hold, then approach",
                 "WAIT_FOR_UPDATE": "wait for the next update, then decide"}
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Expected wait for the update", f"{upd['expected_wait_min']:.0f} min")
        c2.metric("P(update at or above minimums)", f"{upd['p_update_at_or_above_minimums']:.0%}")
        c3.metric("Value of perfect information", f"${upd['vpi_usd']:,.0f}")
        c4.metric("Cost of waiting", f"${upd['information_cost_usd']:,.0f}")
        st.write(f"Choice with the update as an option: **{names.get(upd['choice'], upd['choice'])}**"
                 + (f" (net value of waiting ${upd['net_value_of_waiting_usd']:,.0f})"
                    if upd["net_value_of_waiting_usd"] is not None else " (not enough fuel to wait)")
                 + f". Myopic rule VPI > cost: {names.get(upd['myopic_choice'], upd['myopic_choice'])}.")
    st.subheader("Week 12 analyses")
    st.json(det["week12"], expanded=False)
    if "cross_checks" in det:
        st.subheader("Cross-checks: minimax + alpha-beta, MCTS, AND-OR plan, belief sets")
        cc = det["cross_checks"]
        st.json({k: v for k, v in cc.items() if k != "and_or_plan"}, expanded=False)
        st.code("\n".join(cc["and_or_plan"]), language=None)

with tabs[6]:
    st.json(det["knowledge_graph"], expanded=False)
    if "global_graphrag" in det:
        st.write("Global GraphRAG:", det["global_graphrag"])
    if d.briefing:
        st.subheader(f"Briefing - {d.briefing['generator']}")
        st.write(d.briefing["text"])
        st.write("Citation check:", d.briefing["check"])
        with st.expander("Evidence given to the writer"):
            st.code("\n".join(d.briefing["evidence"]), language=None)

with tabs[7]:
    path = C.REPORTS / "backtest_summary.json"
    if path.exists():
        rep = json.loads(path.read_text())
        res = pd.DataFrame(rep["results"]).T
        res.index.name = "agent"
        res = res.reset_index()
        st.subheader("Mean replayed cost on test scenarios (Feb-Mar 2026)")
        chart = alt.Chart(res).mark_bar(color=SERIES_1, cornerRadiusEnd=4, size=22).encode(
            x=alt.X("mean_cost_usd:Q", title="USD per flight"), y=alt.Y("agent:N", sort="x", title=None),
            tooltip=["agent", alt.Tooltip("mean_cost_usd:Q", format="$,.0f"), "landed_at_destination_%", "emergency_%"])
        st.altair_chart(chart.properties(height=220), width="stretch")
        st.dataframe(res, width="stretch")
        st.write("Local-search tuning of the learning agent:")
        st.dataframe(pd.DataFrame(rep["tuning"]["table"]), width="stretch")
    else:
        st.info("Run `python -m flight_agent backtest` to generate results.")

with tabs[8]:
    st.table(pd.DataFrame(COURSE_MAP, columns=["Week", "Module", "Used for"]))
