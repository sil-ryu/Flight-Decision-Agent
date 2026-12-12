"""Graphviz views of the solved flight model and the approach-risk network."""
from __future__ import annotations

import json
from typing import Callable

from .config import CATEGORIES
from .planning.flight_model import FState, FlightDecisionModel
from .w04_games.games import (FLIGHT_MINIMAX_DEPTH, FLIGHT_MINIMAX_EPS, FlightGame,
                              alphabeta_search)
from .w10_bayes.bayesnet import BayesNet


GRAPH_STYLE = """
    graph [bgcolor="#F3F7FA", pad=0.24, nodesep=0.26, ranksep=0.56]
    node [shape=box, style="rounded,filled", margin="0.17,0.12", fontname="Helvetica",
          fontsize=13, fontcolor="#142C40", color="#A6BCCB", fillcolor="#FFFFFF"]
    edge [fontname="Helvetica", fontsize=11, fontcolor="#284D64", color="#66879B", arrowsize=0.7]
"""

OUTCOMES = {
    "LANDED": ("Land at destination", "#D6EFE8"),
    "DIVERTED": ("Land at alternate", "#E1EBF6"),
    "DIVERTED2": ("Second diversion", "#F7E5CB"),
    "EMERGENCY": ("Fuel emergency", "#F8DDDA"),
}

BAYES_LABELS = {
    "Category": "Weather category",
    "BelowMins": "Below minimums",
    "Precip": "Precipitation",
    "Crosswind": "Crosswind ≥ 25 kt",
    "Icing": "Moderate or worse icing",
    "RunwayContam": "Runway contamination",
    "Windshear": "Windshear",
    "Missed": "Missed approach",
}
PRECIPITATION = ("None", "Rain", "Snow", "Freezing precipitation")


def probability_label(probability: float) -> str:
    return f"{probability:.2%}" if 0 < probability < 0.01 else f"{probability:.1%}"


def search_tree_dot(
    model: FlightDecisionModel,
    root: FState,
    first_action: str,
    depth: int,
    minimax_eval: Callable | None = None,
) -> tuple[str, str]:
    """Expand a first action and then follow the solver's contingent policy."""
    graph = ["digraph search {", GRAPH_STYLE, "rankdir=LR"]
    game = FlightGame(model, adversarial=True, eps=FLIGHT_MINIMAX_EPS)
    node_count = 0

    def node(label: str, fill: str = "#FFFFFF", shape: str = "box") -> str:
        nonlocal node_count
        node_count += 1
        name = f"n{node_count}"
        graph.append(f'{name} [label={json.dumps(label)}, fillcolor="{fill}", shape={shape}]')
        return name

    def search(state: tuple, ply: int):
        return alphabeta_search(game, state, cutoff=lambda _, d: ply + d >= FLIGHT_MINIMAX_DEPTH,
                                eval_fn=minimax_eval)[1]

    def preferred_action(state: FState, level: int) -> str:
        if minimax_eval is None:
            return model.best_action(state)
        return search(("AGENT", state), 2 * level)

    def walk(state: FState, action: str, level: int) -> str:
        if state.terminal:
            title, fill = OUTCOMES[state.terminal]
            return node(title, fill)
        weather = CATEGORIES[state.cat]
        if state.dwell:
            age = state.dwell * model.step_min
            weather += f" for {age}{'+' if state.dwell >= 16 else ''} min"
        state_label = f"+{state.step * model.step_min} min | {weather}\n{state.fuel} min holding fuel"
        if state.missed:
            state_label += f" | {state.missed} missed"
        heading = action if level < depth else f"Next: {action}"
        current = node(f"{heading}\n{state_label}", "#E1EBF6")
        if level == depth:
            return current

        nature = ("NATURE", state, action)
        outcomes = sorted(model.outcomes(state, action), key=lambda outcome: -outcome[0])
        worst = None
        if minimax_eval is not None:
            retained = set(game.actions(nature))
            outcomes = [(p, result) for p, result in outcomes if result in retained]
            worst = search(nature, 2 * level + 1)
            outcomes.sort(key=lambda outcome: outcome[1] != worst)

        for probability, result in outcomes[:2]:
            next_action = "" if result.terminal else preferred_action(result, level + 1)
            child = walk(result, next_action, level + 1)
            if minimax_eval is None:
                label = probability_label(probability)
            elif len(outcomes) == 1:
                label = "Only branch"
            else:
                label = "Worst branch" if result == worst else ""
            attrs = f'label={json.dumps(label)}'
            if result == worst and len(outcomes) > 1:
                attrs += ', color="#AA4F19", fontcolor="#8B3E14", penwidth=2.5'
            graph.append(f"{current} -> {child} [{attrs}]")
        omitted = outcomes[2:]
        if omitted:
            other = node(f"{len(omitted)} more", "#F3F7FA", "ellipse")
            label = probability_label(sum(p for p, _ in omitted)) if minimax_eval is None else ""
            graph.append(f'{current} -> {other} [label="{label}", style=dashed]')
        return current

    walk(root, first_action, 0)
    return "\n".join([*graph, "}"]), preferred_action(root, 0)


def bayes_network_dot(network: BayesNet, risk: dict) -> str:
    """Draw actual network dependencies and distinguish observations from beliefs."""
    graph = ["digraph approach_risk {", GRAPH_STYLE, "rankdir=LR"]
    evidence = risk["evidence_now"]
    for name in network.order:
        fill = "#FFFFFF"
        if name == "Category":
            value, fill = "Forecast at approach fix", "#E1EBF6"
        elif name == "Missed":
            value, fill = probability_label(risk["p_missed_at_eta"]), "#F7E5CB"
        elif name in evidence:
            if name == "Precip":
                value = PRECIPITATION[evidence[name]]
            else:
                value = "Present" if evidence[name] else "Absent"
            value, fill = f"Observed: {value}", "#D6EFE8"
        elif name in risk["cause_posteriors"]:
            value = f"Estimated: {probability_label(risk['cause_posteriors'][name])}"
        else:
            value = "Unobserved"
        label = f"{BAYES_LABELS.get(name, name)}\n{value}"
        graph.append(f'{json.dumps(name)} [label={json.dumps(label, ensure_ascii=False)}, fillcolor="{fill}"]')
        for parent in network.nodes[name].parents:
            graph.append(f"{json.dumps(parent)} -> {json.dumps(name)}")
    return "\n".join([*graph, "}"])
