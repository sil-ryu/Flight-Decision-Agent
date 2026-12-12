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
from flight_agent.visuals import bayes_network_dot, search_tree_dot

SERIES_1, SERIES_2 = "#257de0", "#f47230"      # validated categorical slots 1-2 (dataviz palette)
TEXT_2 = "#666666"
ACTION_NAMES = {"APPROACH": "Approach", "HOLD": "Hold", "DIVERT": "Divert"}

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
tabs = st.tabs(["Decision", "Weather model (W11)", "Bayesian approach risk", "Logic (W6/W7)",
                "Route (W2)", "Search trees", "Knowledge & briefing (W9)", "Backtest", "Course map"])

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
    ce = pd.DataFrame({"action": list(d.certainty_equivalent_cost),
                       "cost": list(d.certainty_equivalent_cost.values())}).sort_values("cost")
    st.subheader("Certainty-equivalent cost by first action (lower is better)")
    bars = alt.Chart(ce).mark_bar(color=SERIES_1, cornerRadiusEnd=4, size=22).encode(
        x=alt.X("cost:Q", title="USD"), y=alt.Y("action:N", sort=None, title=None),
        tooltip=["action", alt.Tooltip("cost:Q", format="$,.0f")])
    labels = bars.mark_text(align="left", dx=4, color=TEXT_2).encode(text=alt.Text("cost:Q", format="$,.0f"))
    st.altair_chart((bars + labels).properties(height=160), width="stretch")
    st.subheader("Where each first action leads")
    outcomes = det["decision_model"]["outcomes"]
    outcome_types = {"p_land_destination": "Land at destination", "p_divert": "Divert",
                     "p_emergency": "Fuel emergency"}
    outcome_frame = pd.DataFrame([
        {"action": ACTION_NAMES[action], "outcome": label, "probability": values[field], "order": i,
         "rulebook": "Permitted" if d.permitted.get(action, True) else "Restricted"}
        for action, values in outcomes.items()
        for i, (field, label) in enumerate(outcome_types.items())
    ])
    outcome_chart = alt.Chart(outcome_frame).mark_bar(size=22).encode(
        x=alt.X("probability:Q", title="Modeled probability", axis=alt.Axis(format="%"),
                scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("action:N", sort=list(ACTION_NAMES.values()), title=None),
        color=alt.Color("outcome:N", title=None, scale=alt.Scale(domain=list(outcome_types.values()),
                        range=["#237F72", "#4081B4", "#A94732"]), legend=alt.Legend(orient="top")),
        order=alt.Order("order:Q"),
        tooltip=[alt.Tooltip("action:N", title="First action"), alt.Tooltip("outcome:N", title="Outcome"),
                 alt.Tooltip("probability:Q", format=".2%", title="Probability"),
                 alt.Tooltip("rulebook:N", title="Rulebook")],
    )
    st.altair_chart(outcome_chart.properties(height=120), width="stretch")
    with st.expander("Outcome data and weather reports"):
        st.dataframe(pd.DataFrame(outcomes).T, width="stretch")
        st.code(f"METAR  {det['percepts']['metar']}\nTAF@ETA {det['percepts']['taf_at_eta']}", language=None)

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
    risk = det["bayes_net"]
    st.subheader("How the model estimates a missed approach")
    st.caption("Green nodes show evidence from reports. White nodes show hazards the network estimates. "
               "Arrows show which variables the model uses to estimate each result.")
    st.graphviz_chart(bayes_network_dot(agent.bn.bn, risk), width=1040)

    st.subheader("How reports change the risk")
    st.caption("Each row holds the weather category fixed. The two points show missed-approach risk "
               "with and without the current reports.")
    category_risk = pd.DataFrame({
        "category": C.CATEGORIES,
        "Category only": risk["p_missed_by_category_later"],
        "With current reports": risk["p_missed_by_category_now"],
    }).melt("category", var_name="evidence", value_name="probability")
    risk_chart = alt.Chart(category_risk).encode(
        x=alt.X("probability:Q", title="Chance of a missed approach", axis=alt.Axis(format="%"),
                scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("category:N", title="Weather category", sort=list(C.CATEGORIES)),
    )
    connectors = risk_chart.mark_line(color="#8DA8B7", strokeWidth=2).encode(detail="category:N")
    points = risk_chart.mark_point(filled=True, size=95, stroke="white", strokeWidth=1).encode(
        color=alt.Color("evidence:N", title=None, scale=alt.Scale(
            domain=["Category only", "With current reports"], range=["#607C91", "#237F72"]),
            legend=alt.Legend(orient="top")),
        shape=alt.Shape("evidence:N", legend=None, scale=alt.Scale(
            domain=["Category only", "With current reports"], range=["circle", "diamond"])),
        tooltip=[alt.Tooltip("category:N", title="Weather"), alt.Tooltip("evidence:N", title="Evidence"),
                 alt.Tooltip("probability:Q", format=".1%", title="Missed approach")],
    )
    st.altair_chart((connectors + points).properties(height=200), width="stretch")
    with st.expander("Bayesian values and inference methods"):
        st.json(risk)
        if "inference_comparison" in det:
            st.write("Missed-approach probability estimated by each inference method")
            st.json(det["inference_comparison"])
        if "fuzzy" in det:
            st.write("Fuzzy description of weather conditions")
            st.json(det["fuzzy"])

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
    st.subheader("What can happen after the first action?")
    st.caption("The tree starts from the most likely weather category and its most likely duration. "
               "The recommendation weighs the full starting weather belief and applies the rulebook.")
    model = d.model
    root = model.likely_state()
    methods, actions, levels = st.columns([1.6, 1, 1])
    method = methods.radio("Search", ["Expectimax", "Minimax stress test"], horizontal=True)
    first_actions = model.actions(root)
    first_action = actions.selectbox(
        "First action to explore", first_actions, index=first_actions.index(d.action),
        format_func=lambda action: ACTION_NAMES[action] if d.permitted.get(action, True)
        else f"{ACTION_NAMES[action]} (rulebook restricts)",
    )
    depth = levels.slider("Decisions to show", min_value=1, max_value=3, value=2)
    if method == "Expectimax":
        st.caption("Each edge shows the chance of that outcome after its parent action. "
                   "The tree shows the two most likely outcomes at each step and groups the rest.")
    else:
        st.caption("Orange edges mark the worst branches among the outcomes minimax considers. "
                   "Alpha–beta speeds up the search. The preview shows the worst outcome and one other when available.")
    tree, preferred = search_tree_dot(
        model, root, first_action, depth,
        minimax_eval=agent._eval_fn(model) if method == "Minimax stress test" else None,
    )
    st.markdown(f"**{method} favors {ACTION_NAMES[preferred].lower()} from this starting state.**")
    st.graphviz_chart(tree, width=1120)
    st.caption("BLM means below landing minimums. The first-action selector includes restricted actions for comparison.")
    with st.expander("Policy trace and additional planning analyses"):
        st.code("\n".join(det["decision_model"]["policy_tree"]), language=None)
        st.json(det["week12"], expanded=False)
        if "cross_checks" in det:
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
