"""Compare JEV and the agent on the same held-out weather event and decisions."""
from __future__ import annotations

import argparse
from collections import Counter
import random

import numpy as np
import pandas as pd

from .. import config as C
from ..agent import FlightDecisionAgent, FlightSituation
from ..llm.jev_client import JevClient
from ..w01_agents.agents import UtilityBasedAgent
from .backtest import make_scenarios
from .jev_pilot import replay_cost, scores


def observed_weather(store, scenario, step_min):
    """Return whether any checkpoint met minimums, or None if coverage is incomplete."""
    observations = [
        store.actual_below_minimums(scenario.dest, scenario.start + pd.Timedelta(minutes=minute))
        for minute in range(step_min, scenario.holding_fuel_min + 1, step_min)
    ]
    if False in observations:
        return True
    return None if None in observations else False


def eligible_cases(agent, candidates, start, end, seed):
    store, step = agent.store, agent.cfg.hold_step_min
    scenarios = make_scenarios(store, candidates, start, end, seed)
    random.Random(seed).shuffle(scenarios)
    for sc in scenarios:
        last_checkpoint = sc.start + pd.Timedelta(minutes=sc.holding_fuel_min // step * step)
        if last_checkpoint >= pd.Timestamp(end):
            continue
        if store.actual_below_minimums(sc.dest, sc.start) is not True:
            continue
        truth = observed_weather(store, sc, step)
        if truth is not None:
            yield sc, truth


def compare(agent, n, seed, echo=print):
    if pd.Timestamp(agent.hmm.train_end) != pd.Timestamp(C.TRAIN_END):
        raise ValueError("The cached weather model uses another training cutoff. Rebuild it for this split.")
    train = list(eligible_cases(agent, 1000, agent.store.period[0], C.TRAIN_END, seed + 1))
    if not train:
        raise ValueError("No training cases for the base-rate forecast.")
    baseline = float(np.mean([truth for _, truth in train]))
    program = UtilityBasedAgent(agent)
    rows, failures = [], 0
    for sc, truth in eligible_cases(agent, 4 * n, C.TRAIN_END, C.TEST_END, seed):
        d = agent.decide(FlightSituation(sc.dest, sc.start, holding_fuel_min=sc.holding_fuel_min))
        op = agent.ask_jev(d)
        probability = op.get("p_weather_improves") if op else None
        if probability is None or not 0 <= probability <= 1:
            failures += 1
            echo(f"JEV did not return a usable forecast for {sc.dest} at {sc.start}.")
            if failures >= 3:
                break
            continue
        jev_action = op["recommended_action"]
        agent_cost = replay_cost(agent.store, sc, d.action, program)
        jev_cost = None
        if d.permitted.get(jev_action, False) and jev_action in d.q_values:
            jev_cost = agent_cost if jev_action == d.action else replay_cost(agent.store, sc, jev_action, program)
        rows.append({
            "airport": sc.dest, "time_utc": sc.start, "holding_fuel_min": sc.holding_fuel_min,
            "weather_met_minimums": truth, "agent_probability": d.details["forecast"]["p_meets_minimums_within_hold"],
            "jev_probability": probability, "agent_action": d.action, "jev_action": jev_action,
            "agent_replay_usd": agent_cost, "jev_first_replay_usd": jev_cost, "jev_model": op["model"],
        })
        echo(f"{len(rows)}/{n} paired cases")
        if len(rows) == n:
            break
    return pd.DataFrame(rows), len(train), baseline, failures


def write_report(rows, train_n, baseline, failures, requested, seed):
    out = C.REPORTS / "jev_heldout"
    out.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out / "cases.csv", index=False)
    truth = rows["weather_met_minimums"].astype(int)
    lines = [
        "# JEV and flight agent held-out comparison", "",
        f"Scored {len(rows)} of {requested} requested cases from {C.TRAIN_END} through {C.TEST_END} "
        f"(exclusive), sampling seed {seed}. Unusable JEV replies: {failures}.",
        f"Model: {', '.join(sorted(rows['jev_model'].unique()))}. The latest observation at the start "
        "was below minimums in every case.", "",
        "The scored event is at least one 15-minute checkpoint after the decision, within the available "
        "hold, when the reported ceiling and visibility meet minimums. The agent uses its weather forecast "
        "to compute the probability of reaching that state. JEV answers a typed yes/no question on the "
        "same event using archived evidence available at decision time.", "",
        f"Observed event rate: {truth.mean():.1%}. The constant forecast uses {train_n} training cases.", "",
        "| Forecast | Mean predicted | Brier | Log loss |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name, prediction in [
        ("Training base rate", np.full(len(rows), baseline)),
        ("Flight agent", rows["agent_probability"]),
        ("JEV", rows["jev_probability"]),
    ]:
        result = scores(prediction, truth)
        lines.append(f"| {name} | {np.mean(prediction):.1%} | {result['brier']:.4f} | {result['log_loss']:.4f} |")
    lines.extend(["", "## First actions", "",
                  f"Agreed on {(rows['agent_action'] == rows['jev_action']).sum()} of {len(rows)} cases.", "",
                  "| Flight agent | JEV | Cases |", "| --- | --- | ---: |"])
    for (agent, jev), count in sorted(Counter(zip(rows["agent_action"], rows["jev_action"])).items()):
        lines.append(f"| {agent} | {jev} | {count} |")
    replayed = rows.dropna(subset=["jev_first_replay_usd"])
    lines.extend(["", f"Replayed both first actions on {len(replayed)} cases where the rule book and "
                  "decision model allowed JEV's choice. Both policies used the flight agent after the first action."])
    if len(replayed):
        difference = (replayed["jev_first_replay_usd"] - replayed["agent_replay_usd"]).mean()
        lines.append(f"Mean replay cost difference (JEV first minus agent): {difference:+,.0f} USD per case.")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out / "report.md")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=24, help="Number of usable JEV replies to collect")
    parser.add_argument("--seed", type=int, default=21)
    args = parser.parse_args()
    if args.n < 1:
        parser.error("--n must be positive")
    client = JevClient()
    if not client.enabled:
        parser.error("Set JEV_API_KEY to run the held-out comparison.")
    agent = FlightDecisionAgent()
    agent.jev = client
    rows, train_n, baseline, failures = compare(agent, args.n, args.seed)
    if rows.empty:
        parser.exit(1, "No paired forecasts were collected. Check the JEV connection and test window.\n")
    write_report(rows, train_n, baseline, failures, args.n, args.seed)


if __name__ == "__main__":
    main()
