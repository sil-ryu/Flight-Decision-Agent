"""Streamlit dashboard for the Flight Decision Agent.

    streamlit run app.py
"""
from __future__ import annotations

import json
from datetime import datetime

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from flight_agent import config as C
from flight_agent.__main__ import COURSE_MAP
from flight_agent.data.report_codes import explain_report
from flight_agent.visuals import bayes_network_dot, search_tree_dot

SERIES_1, SERIES_2 = "#257de0", "#f47230"      # validated categorical slots 1-2 (dataviz palette)
TEXT_2 = "#666666"
ACTION_NAMES = {"APPROACH": "Try to land", "HOLD": "Wait 15 minutes", "DIVERT": "Fly to another airport"}
STEPS = (
    ("Reports", "Read the weather reports"),
    ("Forecast", "Estimate how the weather could change"),
    ("Landing risk", "Estimate the chance of a go-around"),
    ("Rules and alternate", "Check the rules and find a backup airport"),
    ("Compare options", "Look ahead from each possible choice"),
    ("Recommendation", "See the recommended first action"),
)
DECISION_TAB = "Decision"
STEP_TABS = [f"{i}. {label}" for i, (label, _) in enumerate(STEPS, start=1)]

st.set_page_config(page_title="Flight Decision Agent", layout="wide")
st.html("<style>.stAppDeployButton { display: none; }</style>")


@st.cache_resource
def load_agent():
    from flight_agent.agent import FlightDecisionAgent
    from flight_agent.data.store import WeatherStore
    return FlightDecisionAgent(WeatherStore.load())


def destination_label(station: str) -> str:
    name = agent.store.airports["name"].get(station)
    return f"{station} ({name})" if pd.notna(name) and name else station


agent = load_agent()

with st.sidebar:
    st.header("Flight scenario")
    dest = st.selectbox("Destination", C.STATIONS, index=C.STATIONS.index("KBOS"),
                        format_func=destination_label)
    # The archive holds winters only (Nov-Mar), so pick the winter first, then a date inside it.
    first, last = agent.store.period
    winters = list(range(C.winter_of(first), C.winter_of(last) + 1))
    winter = st.selectbox("Winter", winters[::-1], format_func=lambda y: f"{y}-{(y + 1) % 100:02d}")
    lo = max(pd.Timestamp(f"{winter}-11-01"), first.normalize()).date()
    hi = min(pd.Timestamp(f"{winter + 1}-03-31"), last.normalize()).date()
    date = st.date_input("Date (UTC)", min(max(pd.Timestamp(f"{winter + 1}-02-07").date(), lo), hi),
                         min_value=lo, max_value=hi, key=f"date_{winter}")
    hhmm = st.text_input("Time (UTC, HH:MM)", "17:30")
    fuel = st.slider("Fuel available for waiting (minutes)", 0, 120, 60, 5,
                     help="Extra fuel beyond what is set aside for diversion and final reserve.")
    alt_fuel = st.slider("Fuel for reaching a backup airport (minutes)", 20, 90, 45, 5)
    eta = st.slider("Minutes until the plane can begin its landing approach", 0, 60, 0, 15)
    with st.expander("Model settings"):
        durations = st.radio(
            "Use the age of the current weather spell?", ["semi-markov", "markov"],
            format_func={"semi-markov": "Yes", "markov": "No"}.get,
            help="With this on, fog that has lasted 4 hours can have a different chance of clearing "
                 "than fog that began 15 minutes ago.",
        )
        full = st.checkbox("Run course cross-checks", True)
        brief = st.checkbox("Generate a briefing", True)
    go = st.button("Analyze flight", type="primary")
    ask_jev = st.button("Ask JEV", help="Send the analyzed flight and its archived weather reports to JEV.")

try:
    decision_time = pd.Timestamp(datetime.strptime(f"{date} {hhmm.strip()}", "%Y-%m-%d %H:%M"))
except ValueError:
    st.sidebar.error("Enter a UTC time in HH:MM format, for example 17:30.")
    if "decision" not in st.session_state:
        st.stop()
    decision_time = None

scenario = (dest, decision_time, fuel, alt_fuel, eta, durations, full, brief)
if decision_time is not None and (go or "decision" not in st.session_state):
    from flight_agent.agent import FlightSituation

    sit = FlightSituation(dest, decision_time, holding_fuel_min=fuel, alternate_fuel_min=alt_fuel, eta_min=eta)
    agent.durations = durations
    with st.spinner("Analyzing the flight…"):
        st.session_state.decision = agent.decide(sit, full=full, briefing=brief, briefing_jev=False)
        st.session_state.analyzed_scenario = scenario
    st.session_state.flight_tab = DECISION_TAB
if decision_time is not None and scenario != st.session_state.get("analyzed_scenario"):
    st.sidebar.info("Click Analyze flight to apply your changes.")

d = st.session_state.decision
det = d.details
situation = det["situation"]
time = pd.Timestamp(situation["time"])
arrival = time + pd.Timedelta(minutes=situation["eta_min"])

st.title("How a flight decision is made")
st.caption(f"{destination_label(situation['dest'])} • {time:%b %d, %Y at %H:%M} UTC • "
           f"{situation['holding_fuel_min']} minutes available to wait")

def render_outcome_chart(outcomes: dict, action_names: dict[str, str]) -> None:
    outcome_types = {"p_land_destination": "Land at destination", "p_divert": "Divert",
                     "p_emergency": "Fuel emergency"}
    outcome_frame = pd.DataFrame([
        {"action": action_names[action], "outcome": label, "probability": values[field], "order": i,
         "rulebook": "Permitted" if d.permitted.get(action, True) else "Restricted"}
        for action, values in outcomes.items()
        for i, (field, label) in enumerate(outcome_types.items())
    ])
    outcome_chart = alt.Chart(outcome_frame).mark_bar(size=22).encode(
        x=alt.X("probability:Q", title="Modeled probability",
                axis=alt.Axis(format=".0%", values=[0, 0.25, 0.5, 0.75, 1]),
                scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("action:N", sort=list(action_names.values()), title=None, axis=alt.Axis(labelLimit=160)),
        color=alt.Color("outcome:N", title=None, scale=alt.Scale(domain=list(outcome_types.values()),
                        range=["#237F72", "#4081B4", "#A94732"]), legend=alt.Legend(orient="top")),
        order=alt.Order("order:Q"),
        tooltip=[alt.Tooltip("action:N", title="First action"), alt.Tooltip("outcome:N", title="Outcome"),
                 alt.Tooltip("probability:Q", format=".2%", title="Probability"),
                 alt.Tooltip("rulebook:N", title="Rulebook")],
    )
    st.altair_chart(
        outcome_chart.properties(height=alt.Step(36), autosize=alt.AutoSizeParams(type="fit-x")),
        width="stretch",
    )


@st.dialog("JEV’s second opinion", width="large")
def show_jev_opinion() -> None:
    from flight_agent.llm.jev_advisor import TO_ACTION

    st.caption(f"{destination_label(situation['dest'])} · {time:%b %d, %Y at %H:%M} UTC")
    with st.spinner("Asking JEV…"):
        opinion = agent.ask_jev(d)
    if opinion is None:
        st.info("Set JEV_API_KEY in .env to ask JEV.")
        return
    if "error" in opinion:
        st.error("JEV couldn’t return an opinion. Close this window and click Ask JEV to retry.")
        return

    st.caption(f"Model {opinion['model']}")
    action = opinion["recommended_action"]
    recommendation = ACTION_NAMES.get(action, opinion["recommendation"])
    weather = opinion["p_weather_improves"]
    risk = opinion["approach_risk"]
    choice, improvement, forecast, approach = st.columns(4)
    choice.metric("JEV recommends", recommendation)
    improvement.metric("JEV · Weather meets minimums within hold",
                       f"{weather:.0%}" if weather is not None else "Unavailable")
    agent_weather = det["forecast"].get("p_meets_minimums_within_hold")
    forecast.metric("Agent · Weather meets minimums within hold",
                    f"{agent_weather:.0%}" if agent_weather is not None else "Run Analyze flight")
    approach.metric("JEV · Approach risk", risk.capitalize() if risk else "Unavailable")

    if opinion["agrees"]:
        st.write("JEV and the flight agent recommend the same action.")
    else:
        st.write(f"Flight agent recommends **{ACTION_NAMES[d.action]}**. JEV recommends **{recommendation}**.")
        p_agent_action = opinion.get("p_agent_action")
        if p_agent_action is not None:
            st.write(f"JEV gave the flight agent’s choice {p_agent_action:.0%} probability.")
    if action is not None and not d.permitted.get(action, True):
        st.warning("The flight agent’s rules restrict the action JEV recommends.")

    if opinion["probabilities"]:
        st.dataframe(
            [{"Action": ACTION_NAMES.get(TO_ACTION.get(option), option), "JEV probability": f"{probability:.0%}"}
             for option, probability in opinion["probabilities"].items()],
            hide_index=True,
        )


def restriction_reasons():
    facts = det["rules"]["percepts"]
    reports_missing = det["percepts"]["metar"] is None
    reasons = {
        "APPROACH": [
            reason for condition, reason in [
                (reports_missing, "No airport observation available"),
                (not facts["ObsAboveMins"] and not reports_missing, "Observed weather is below the landing minimums"),
                (facts["FreezingRain"], "Freezing precipitation was reported"),
                (facts["SevereIcing"], "A nearby pilot reported severe icing"),
                (not facts.get("MissedApproachFuel", True), "Less than 15 minutes of fuel for a possible missed approach"),
            ] if condition
        ],
        "HOLD": [
            reason for condition, reason in [
                (not facts["HoldFuel"], "Less than 15 minutes of fuel available to wait"),
                (not facts["AltAvailable"], "No backup airport meets the requirements"),
            ] if condition
        ],
        "DIVERT": [
            reason for condition, reason in [
                (not facts["DivertFuel"], "Insufficient diversion fuel"),
                (not facts["AltAvailable"], "No backup airport meets the requirements"),
            ] if condition
        ],
    }
    return reasons

def render_update_panel():
    """Week 12 information gathering: is it worth holding for the next weather report before deciding?"""
    upd = det["week12"].get("wait_for_update")
    if not upd:
        return
    st.subheader("Wait for the next weather report?")
    st.caption("Holding until the next report arrives costs time and fuel; the report may show the airport "
               "is landable. The value of perfect information says what knowing it is worth.")
    names = {"PROCEED": "Approach now", "REROUTE": "Divert now", "WAIT": "Hold, then approach",
             "WAIT_FOR_UPDATE": "Wait for the next report, then decide"}
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Expected wait for the report", f"{upd['expected_wait_min']:.0f} min")
    c2.metric("Chance the report is at or above minimums", f"{upd['p_update_at_or_above_minimums']:.0%}")
    c3.metric("Value of perfect information", f"${upd['vpi_usd']:,.0f}")
    c4.metric("Cost of waiting", f"${upd['information_cost_usd']:,.0f}")
    net = upd["net_value_of_waiting_usd"]
    st.write(f"Best choice with waiting for the report as an option: **{names.get(upd['choice'], upd['choice'])}**"
             + (f" (net value of waiting ${net:,.0f})." if net is not None else " (not enough fuel to wait).")
             + f" The simple rule (wait only if the value of information exceeds its cost) says: "
               f"{names.get(upd['myopic_choice'], upd['myopic_choice']).lower()}.")



def render_alternatives():
    st.subheader("Why not the other two?")
    if det["rules"].get("best_effort"):
        st.warning("The agent selected a fallback because no available choice met all rule-book checks.")
    reasons = restriction_reasons()
    costs = d.certainty_equivalent_cost
    for action, label in ACTION_NAMES.items():
        if action == d.action:
            continue
        if not d.permitted[action]:
            explanation = ". ".join(reasons[action]) or "Restricted by the rule book"
        elif action not in costs:
            explanation = "Unavailable in this decision state"
        else:
            extra = costs[action] - costs[d.action]
            explanation = (f"Allowed, with ${extra:,.0f} higher modeled risk-adjusted cost"
                           if extra > 0 else "Allowed, with the same modeled risk-adjusted cost")
        st.write(f"**{label}** · {explanation}.")


if ask_jev:
    show_jev_opinion()

decision_tab, *step_tabs, replay, course = st.tabs(
    [DECISION_TAB, *STEP_TABS, "Replay results", "Course reference"],
    key="flight_tab",
    on_change="rerun",
)


def render_weather_report(label: str, kind: str, report: str | None, unavailable: str) -> None:
    with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
        st.markdown(label, width="content")
        explain = st.toggle(f"Explain {kind}", key=f"explain_{kind.lower()}", disabled=not report,
                            label_visibility="collapsed")

    if explain and report:
        fields = pd.DataFrame(explain_report(report), columns=["Code", "Meaning"])
        st.table(fields.set_index("Code"), border="horizontal")
    else:
        st.code(report or unavailable, language=None)


def render_step(step: int):
    st.subheader(f"Step {step + 1} of {len(STEPS)} · {STEPS[step][1]}")

    if step == 0:
        reports = det["percepts"]
        st.write("The agent starts with the weather reports available at the selected time. "
                 "It uses the airport observation to check current conditions, the airport forecast "
                 "to look ahead, and nearby pilot reports to look for hazards.")
        col1, col2, col3 = st.columns(3)
        observed = {True: "Below minimums", False: "Meets minimums", None: "No observation"}
        col1.metric("Observed weather", observed[reports["below_minimums"]])
        col2.metric("Expected approach time (UTC)", f"{arrival:%H:%M}")
        col3.metric("Nearby pilot reports", reports["pireps_nearby"])
        st.caption("Landing minimums are the cloud-height and visibility limits used by this simulator.")
        with st.expander("Original weather reports"):
            render_weather_report("Airport observation (METAR)", "METAR", reports["metar"],
                                  "No observation available.")
            render_weather_report("Airport forecast at the approach time (TAF)", "TAF", reports["taf_at_eta"],
                                  "No forecast available for this time.")

    elif step == 1:
        f = det["forecast"]
        st.write("The model combines patterns from past winters with the airport forecast. "
                 "It estimates how likely the cloud height and visibility are to meet the landing threshold.")
        b, p = np.array(f["beliefs"]), np.array(f["prediction_without_taf"])
        times = pd.to_datetime(f["times"])
        arrival_index = situation["eta_min"] // d.model.step_min
        at_arrival, after_waiting = st.columns(2)
        at_arrival.metric("Meets threshold at the approach time", f"{1 - b[arrival_index, -1]:.0%}")
        after_waiting.metric("Meets threshold 15 minutes later", f"{1 - b[arrival_index + 1, -1]:.0%}")
        df = pd.concat([pd.DataFrame({"time": times, "P": 1 - b[:, -1], "series": "With airport forecast"}),
                        pd.DataFrame({"time": times, "P": 1 - p[:, -1], "series": "Historical patterns only"})])
        st.subheader("Chance the weather meets the threshold at each time")
        color = alt.Color("series:N", scale=alt.Scale(domain=["With airport forecast", "Historical patterns only"],
                                                        range=[SERIES_1, SERIES_2]), legend=alt.Legend(orient="top"))
        lines = alt.Chart(df).mark_line(strokeWidth=2).encode(
            x=alt.X("time:T", title="UTC"), y=alt.Y("P:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%"), title="Chance"),
            color=color, tooltip=["series", alt.Tooltip("time:T", format="%d %H:%M"), alt.Tooltip("P:Q", format=".0%")])
        st.altair_chart(lines.properties(height=300), width="stretch")

        cur = int(np.argmax(b[0]))
        age = f.get("current_category_age_min", 0)
        if cur == C.CATEGORIES.index("BLM"):
            st.subheader("Chance a window opens while waiting")
            st.caption(f"The model estimates this spell has lasted about {age:.0f} minutes. "
                       "These curves show the chance of reaching the threshold at least once, using historical patterns.")
            k = np.arange(17)
            curves = pd.concat([
                pd.DataFrame({"minutes": 15 * k, "P": agent.hmm.clearing_curve(cur, "semi-markov", int(age // 15)),
                              "series": "Uses spell length"}),
                pd.DataFrame({"minutes": 15 * k, "P": agent.hmm.clearing_curve(cur, "markov"),
                              "series": "Ignores spell length"})])
            ccol = alt.Color("series:N", scale=alt.Scale(domain=["Uses spell length", "Ignores spell length"],
                                                         range=[SERIES_1, SERIES_2]), legend=alt.Legend(orient="top"))
            cl = alt.Chart(curves).mark_line(strokeWidth=2, interpolate="step-after").encode(
                x=alt.X("minutes:Q", title="Minutes of waiting"),
                y=alt.Y("P:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%"), title="Chance"), color=ccol,
                tooltip=["series", "minutes", alt.Tooltip("P:Q", format=".0%")])
            st.altair_chart(cl.properties(height=260), width="stretch")
        with st.expander("Weather model details"):
            st.write("Most likely sequence (Viterbi): " + " → ".join(f["viterbi"]))
            st.caption("BLM means below landing minimums.")
            st.dataframe(pd.DataFrame(b, columns=C.CATEGORIES, index=times).round(3))
            if cur == C.CATEGORIES.index("BLM"):
                st.write("Chance each weather category ends in the next 15 minutes, by spell length")
                hz = pd.DataFrame(agent.hmm.hazard, index=C.CATEGORIES,
                                  columns=["< 1 h", "1-2 h", "2-4 h", ">= 4 h"]).round(3)
                hz.insert(0, "Markov (any age)", np.round(agent.hmm.markov_hazard(), 3))
                st.dataframe(hz)
            if "kalman" in det:
                st.write("Kalman visibility trend:", det["kalman"])
            if "particle_filter" in det:
                st.write("Particle filter vs exact filtering:", det["particle_filter"])

    elif step == 2:
        risk = det["bayes_net"]
        st.metric("Estimated chance of a go-around", f"{risk['p_missed_at_eta']:.0%}")
        st.write("An approach is the final part of the flight before landing. If the plane starts its "
                 "approach and has to climb away, that's a go-around. The model uses the expected weather "
                 "and reports of hazards such as icing to estimate that chance.")

        st.subheader("What goes into the risk estimate?")
        st.caption("Green boxes show what was reported. White boxes show what the model estimates. "
                   "Follow the arrows to see what affects the chance of a go-around.")
        st.graphviz_chart(bayes_network_dot(agent.bn.bn, risk), width="stretch")

        st.subheader("How reports change the risk")
        st.caption("Each row is a weather category. Compare the two dots to see how today’s reports "
                   "change the chance of a go-around. BLM means below landing minimums.")
        category_risk = pd.DataFrame({
            "category": C.CATEGORIES,
            "Category only": risk["p_missed_by_category_later"],
            "With current reports": risk["p_missed_by_category_now"],
        }).melt("category", var_name="evidence", value_name="probability")
        risk_chart = alt.Chart(category_risk).encode(
            x=alt.X("probability:Q", title="Chance of a go-around", axis=alt.Axis(format="%"),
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
                     alt.Tooltip("probability:Q", format=".1%", title="Chance of a go-around")],
        )
        st.altair_chart((connectors + points).properties(height=200), width="stretch")
        with st.expander("Risk model calculations"):
            st.json(risk)
            if "inference_comparison" in det:
                st.write("Missed-approach probability estimated by each inference method")
                st.json(det["inference_comparison"])
            if "fuzzy" in det:
                st.write("Fuzzy description of weather conditions")
                st.json(det["fuzzy"])

    elif step == 3:
        rules = det["rules"]
        facts = rules["percepts"]
        reasons = restriction_reasons()
        st.write("The agent checks which choices the rule book allows and looks for a backup airport "
                 "with a suitable runway, weather, and distance.")
        action_checks = pd.DataFrame([
            {"Choice": label, "Rule book": "Allowed" if d.permitted[action] else "Restricted",
             "Reason for restriction": ". ".join(reasons[action])}
            for action, label in ACTION_NAMES.items()
        ])
        st.dataframe(action_checks, hide_index=True, width="stretch")
        if rules.get("best_effort"):
            st.warning("The agent used a fallback because no available choice met all the rule-book checks.")
        if facts["Windshear"]:
            st.caption("The rule book flags wind shear, a sudden change in wind speed or direction, as a caution.")

        route = det["route"]
        st.markdown(f"**Backup airport** {destination_label(route['alternate'])}")
        if route["meets_alternate_minimums"]:
            st.write(f"The modeled route takes about {route['flight_minutes']:.0f} minutes. "
                     f"The agent estimates a {route['p_alternate_usable']:.0%} chance the airport will be usable.")
        else:
            st.warning("The app shows a fallback airport because none passed all the backup-airport checks.")
        if route["path"]:
            st.caption("Route: " + " → ".join(route["path"]))
        if det["alternates"]["suitable"]:
            st.write("Airports that passed the checks")
            st.caption(" • ".join(destination_label(code) for code in det["alternates"]["suitable"]))
        with st.expander("Rule checks and route details"):
            st.code("\n".join(rules["trace"]), language=None)
            st.json({"Rules": rules, "Airports": det["alternates"],
                     "Route": {k: v for k, v in route.items() if k != "algorithm_comparison"}}, expanded=False)
            if "algorithm_comparison" in route:
                st.dataframe(pd.DataFrame(route["algorithm_comparison"]), width="stretch")

    elif step == 4:
        st.subheader("Explore the outcome tree")
        st.caption("The tree starts from the most likely weather category and its most likely duration. "
                   "The recommendation weighs the full starting weather belief and applies the rulebook.")
        model = d.model
        root = model.likely_state()
        methods, actions, levels = st.columns([1.6, 1, 1])
        method = methods.radio("How to compare outcomes", ["Weigh outcomes by chance", "Worst-case stress test"],
                               horizontal=True)
        first_actions = model.actions(root)
        first_action = actions.selectbox(
            "First action to explore", first_actions, index=first_actions.index(d.action),
            format_func=lambda action: ACTION_NAMES[action] if d.permitted.get(action, True)
            else f"{ACTION_NAMES[action]} (rulebook restricts)",
        )
        depth = levels.slider("Decisions to show", min_value=1, max_value=3, value=2)
        if method == "Weigh outcomes by chance":
            st.caption("Each edge shows the chance of that outcome after its parent action. "
                       "The tree shows the two most likely outcomes at each step and groups the rest.")
        else:
            st.caption("Orange lines show the worst outcome the stress test considers after each choice. "
                       "The preview also shows one other outcome when available.")
        tree, preferred = search_tree_dot(
            model, root, first_action, depth,
            minimax_eval=agent._eval_fn(model) if method == "Worst-case stress test" else None,
        )
        st.markdown(f"**Choice from this starting state: {ACTION_NAMES[preferred]}**")
        st.graphviz_chart(tree, width="stretch")
        st.caption("BLM means below landing minimums. The first-action selector includes restricted actions for comparison.")

        ce = pd.DataFrame([
            {"action": ACTION_NAMES[action], "cost": cost,
             "status": "Allowed" if d.permitted[action] else "Restricted"}
            for action, cost in d.certainty_equivalent_cost.items()
        ])
        st.subheader("Cost with extra weight on serious outcomes")
        st.caption("Lower is better among the choices the agent can recommend. "
                   "The dollar scores use the simulator’s costs for delay, diversion, and fuel emergencies.")
        bars = alt.Chart(ce).mark_bar(cornerRadiusEnd=4, size=22).encode(
            x=alt.X("cost:Q", title="USD"), y=alt.Y("action:N", sort="x", title=None),
            color=alt.Color("status:N", title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=["Allowed", "Restricted"], range=[SERIES_1, "#888888"])),
            tooltip=["action", alt.Tooltip("status:N", title="Rule book"), alt.Tooltip("cost:Q", format="$,.0f")])
        labels = bars.mark_text(align="left", dx=4, color=TEXT_2).encode(text=alt.Text("cost:Q", format="$,.0f"))
        st.altair_chart((bars + labels).properties(height=160), width="stretch")
        st.subheader("Possible outcomes after each choice")
        st.caption("Waiting uses 15 minutes of fuel. If conditions still look poor after waiting, the plane may divert anyway.")
        outcomes = det["decision_model"]["outcomes"]
        render_outcome_chart(outcomes, ACTION_NAMES)
        with st.expander("Outcome data by first choice"):
            st.dataframe(pd.DataFrame(outcomes).T.rename(index=ACTION_NAMES), width="stretch")
        render_update_panel()
        with st.expander("Planning calculations"):
            st.code("\n".join(det["decision_model"]["policy_tree"]), language=None)
            st.json(det["week12"], expanded=False)
            if "cross_checks" in det:
                cc = det["cross_checks"]
                st.json({k: v for k, v in cc.items() if k != "and_or_plan"}, expanded=False)
                st.code("\n".join(cc["and_or_plan"]), language=None)

    else:
        explanations = {
            "APPROACH": "Begin the approach to the original airport.",
            "HOLD": "Wait one 15-minute interval, then check conditions and fuel again.",
            "DIVERT": f"Head to {destination_label(d.alternate)}.",
        }
        st.markdown(f"### {ACTION_NAMES[d.action]}")
        st.write(explanations[d.action])
        out = det["decision_model"]["outcomes"][d.action]
        col1, col2 = st.columns(2)
        col1.metric("Chance of landing at the destination", f"{out['p_land_destination']:.0%}")
        col2.metric("Chance of diverting", f"{out['p_divert']:.0%}")
        render_alternatives()
        if d.briefing:
            st.subheader("Flight briefing")
            st.write(d.briefing["text"])
            st.write("Citation check:", d.briefing["check"])
            with st.expander("Evidence given to the writer"):
                st.code("\n".join(d.briefing["evidence"]), language=None)
        with st.expander("How the agent linked evidence"):
            st.json(det["knowledge_graph"], expanded=False)
            if "global_graphrag" in det:
                st.json(det["global_graphrag"], expanded=False)

    with st.container(horizontal=True):
        st.button("Previous step", disabled=step == 0,
                  on_click=lambda: st.session_state.update(flight_tab=STEP_TABS[step - 1]))
        st.button("Next step", type="primary", disabled=step == len(STEPS) - 1,
                  on_click=lambda: st.session_state.update(flight_tab=STEP_TABS[step + 1]))


if decision_tab.open:
    with decision_tab:
        c1, c2, c3 = st.columns(3)
        c1.metric("Recommendation", {"APPROACH": "PROCEED", "HOLD": "WAIT", "DIVERT": "REROUTE"}[d.action])
        c2.metric("Alternate", det["route"]["alternate"])
        out = det["decision_model"]["outcomes"][d.action]
        c3.metric("P(land at destination)", f"{out['p_land_destination']:.0%}")
        st.write(f"**{d.label}**")
        render_alternatives()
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
        render_outcome_chart(outcomes, {"APPROACH": "Approach", "HOLD": "Hold", "DIVERT": "Divert"})
        with st.expander("Outcome data and weather reports"):
            st.dataframe(pd.DataFrame(outcomes).T, width="stretch")
            st.code(f"METAR  {det['percepts']['metar']}\nTAF@ETA {det['percepts']['taf_at_eta']}", language=None)


for step, tab in enumerate(step_tabs):
    if tab.open:
        with tab:
            render_step(step)

with replay:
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
    jev_report = C.REPORTS / "jev_heldout" / "report.md"
    if jev_report.exists():
        with st.expander("JEV held-out comparison"):
            st.markdown(jev_report.read_text(encoding="utf-8").partition("\n")[2])

with course:
    st.table(pd.DataFrame(COURSE_MAP, columns=["Week", "Module", "Used for"]))
