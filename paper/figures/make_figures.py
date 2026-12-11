"""Figures for the paper.  Run from the repository root:

    .venv/Scripts/python.exe paper/figures/make_figures.py

Every number comes from the committed reports (reports/final_eval, reports/rolling_origin,
reports/stacking, reports/blm_hazard.md, reports/learning_curve.json).  The example-flight figure also
reads the local weather store (dataset/data/processed/store_v*.pkl), which is not in git.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REP = ROOT / "reports"
OUT = Path(__file__).resolve().parent
FOLDS = ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25"]

# Validated categorical palette (dataviz reference, light mode), fixed order.  Slots 2-4 sit below 3:1
# contrast on white, so every series also gets a marker and a direct label or legend entry.
AGENT, C2, C3, C4, C5 = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BASELINES = [("simple reflex", "Simple reflex", C2, "s"),
             ("model-based reflex", "Model-based reflex", C5, "v"),
             ("goal-based (TAF)", "Goal-based (TAF)", C3, "^"),
             ("learning (tuned thresholds)", "Learning (tuned thresholds)", C4, "D")]
FULL = "utility-based (full agent)"

COL_W, PAGE_W = 3.25, 6.875  # figure widths, inches (scaled to the IEEE column and page width in the paper)
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
    "mathtext.fontset": "stix", "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
    "lines.linewidth": 1.5, "legend.frameon": False, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    "pdf.fonttype": 42,
})


def harness(fold: str) -> dict:
    return json.loads((REP / "final_eval" / fold / "evaluation_harness.json").read_text())


def agent_row(h: dict, name: str) -> dict:
    return next(a for a in h["agents"] if a["agent"] == name)


def paired(h: dict, name: str) -> tuple[float, float, float]:
    p = next(p for p in h["paired_vs_reference"] if p["agent"] == name)["regret_diff_usd"]
    return p["mean"], p["ci95"][0], p["ci95"][1]


def save(fig, name: str) -> None:
    fig.savefig(OUT / f"{name}.pdf")
    plt.close(fig)
    print("wrote", name)


# ------------------------------------------------------------------ Fig: regret by test winter
def fig_winters() -> None:
    """Baseline minus agent cost on the scenarios where no agent had a fuel emergency (paper/figures/robustness.py)."""
    rob = json.loads((OUT / "robustness.json").read_text())
    folds = FOLDS + ["headline", "pooled"]
    labels = ["20–21", "21–22", "22–23", "23–24", "24–25", "Feb–Mar\n2026", "Pooled\n20–25"]
    x = np.arange(len(folds))
    fig, ax = plt.subplots(figsize=(COL_W, 2.15))
    offs = np.linspace(-0.27, 0.27, len(BASELINES))
    for (name, lab, col, mk), dx in zip(BASELINES, offs):
        for xi, f in zip(x, folds):
            r = (rob["pooled"] if f == "pooled" else rob["per_fold"][f])["baseline_minus_agent_common"][name]
            lo, hi = r["ci95"]
            ax.plot([xi + dx] * 2, [lo / 1e3, hi / 1e3], color=col, lw=1.1, solid_capstyle="round")
            ax.plot(xi + dx, r["mean"] / 1e3, mk, color=col, ms=4.2, mec="white", mew=0.5,
                    label=lab if f == "pooled" else None, zorder=3)
    ax.axhline(0, color=INK, lw=0.6)
    ax.axvline(4.5, color=INK2, lw=0.5, ls=":")
    ax.axvline(5.5, color=INK2, lw=0.5, ls=":")
    ax.text(-0.45, 4.3, "agent cheaper ↑", fontsize=6.2, color=INK2, va="top")
    ax.text(-0.45, -2.2, "baseline cheaper ↓", fontsize=6.2, color=INK2, va="bottom")
    ax.set_xticks(x, labels)
    ax.set_ylabel("Baseline − agent cost, k\\$/flight")
    ax.set_ylim(-2.3, 4.7)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=2, handletextpad=0.2, columnspacing=1.0)
    save(fig, "fig_winters")


# ------------------------------------------------------------------ Fig: cost tail (pooled)
def fig_tail() -> None:
    eps = pd.concat([pd.read_csv(REP / "final_eval" / f / "backtest_episodes.csv") for f in FOLDS])
    fig, ax = plt.subplots(figsize=(COL_W, 2.0))
    series = [(n, lab, col, ls) for (n, lab, col, _), ls in zip(BASELINES, ["-", "-.", "--", ":"])]
    for name, lab, col, ls in series + [(FULL, "Utility-based agent", AGENT, "-")]:
        c = np.sort(eps.loc[eps["agent"] == name, "cost"].to_numpy())
        n = len(c)
        surv = 1.0 - np.arange(n) / n           # share of flights costing at least c
        keep = c > 0
        ax.step(c[keep] / 1e3, surv[keep], where="post", color=col, ls=ls,
                lw=1.8 if name == FULL else 1.2, label=lab, zorder=4 if name == FULL else 3)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(1, 3e3)
    ax.set_ylim(8e-4, 0.5)
    ax.set_xlabel("Cost of the scenario, k\\$ (log scale)")
    ax.set_ylabel("Share of scenarios costing more")
    ax.annotate("5 fuel emergencies\n(\\$2M placeholder each)", xy=(2000, 6.6e-3), xytext=(1300, 2.4e-2),
                fontsize=6.5, ha="right", color=INK2, arrowprops=dict(arrowstyle="->", color=INK2, lw=0.6))
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.25), ncol=2, handlelength=2.2, columnspacing=1.0)
    save(fig, "fig_tail")


# ------------------------------------------------------------------ Fig: refinement effects by fold
def fig_refinements() -> None:
    folds = FOLDS + ["headline"]
    rows = ["2020–21", "2021–22", "2022–23", "2023–24", "2024–25", "Feb–Mar 2026", "Pooled 2020–25"]
    pooled = json.loads((REP / "rolling_origin" / "summary.json").read_text())["pooled_rolling"]
    # (ablation agent name, panel title, sign): sign converts "ablation - full" into "with - without".
    panels = [("utility-based, age-only durations (ablation)", "Covariate BLM hazard (on)", -1),
              ("utility-based, Markov durations (ablation)", "Duration modelling (on)", -1),
              ("utility-based, calibrated (ablation)", "Recalibrated P(land | hold) (off)", +1),
              ("utility-based, airport weather models (ablation)", "Per-airport models (off)", +1)]
    fig, axes = plt.subplots(1, 4, figsize=(PAGE_W, 1.85), sharey=True)
    y = np.arange(len(rows))[::-1]
    for ax, (name, title, sign) in zip(axes, panels):
        vals = [paired(harness(f), name) for f in folds] + [paired(pooled, name)]
        for yi, (m, lo, hi), r in zip(y, vals, rows):
            m, (lo, hi) = sign * m, sorted([sign * lo, sign * hi])
            pooled_row = r.startswith("Pooled")
            col = AGENT if pooled_row else INK2
            ax.plot([lo, hi], [yi, yi], color=col, lw=1.0 if not pooled_row else 1.6, solid_capstyle="round")
            ax.plot([m], [yi], "D" if pooled_row else "o", color=col, ms=4.2 if pooled_row else 3.2,
                    mec="white", mew=0.4, zorder=3)
        ax.axvline(0, color=INK, lw=0.6)
        ax.axhline(0.5, color=GRID, lw=0.8)
        ax.set_title(title, pad=3)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("Cost with − without, \\$/flight")
    axes[0].set_yticks(y, rows)
    axes[0].tick_params(axis="y", length=0)
    save(fig, "fig_refinements")


# ------------------------------------------------------------------ Fig: reliability of P(land | hold)
def _platt_fit(z: np.ndarray, t: np.ndarray, iters: int = 50) -> np.ndarray:
    w = np.zeros(2)
    X = np.column_stack([np.ones_like(z), z])
    for _ in range(iters):  # Newton steps with a tiny ridge for stability
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - t) + 1e-6 * w
        H = (X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(2)
        w -= np.linalg.solve(H, g)
    return w


def _logloss(p: np.ndarray, t: np.ndarray) -> float:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(t * np.log(p) + (1 - t) * np.log(1 - p)))


def fig_reliability() -> dict:
    d = pd.read_csv(REP / "stacking" / "stacking_rows.csv")
    t = d["truth"].to_numpy(float)
    raw = np.clip(d["hmm"].to_numpy(float), 1e-4, 1 - 1e-4)
    z = np.log(raw / (1 - raw))
    days = d["day"].to_numpy()
    uniq = np.array(sorted(set(days)))
    cal = np.zeros_like(raw)
    seeds = range(5)
    for s in seeds:  # storm-day-grouped 5-fold CV, averaged over 5 shuffles (as in reports/stacking)
        perm = np.random.default_rng(s).permutation(uniq)
        fold_of = {day: i % 5 for i, day in enumerate(perm)}
        f = np.array([fold_of[x] for x in days])
        for k in range(5):
            w = _platt_fit(z[f != k], t[f != k])
            cal[f == k] += 1 / (1 + np.exp(-(w[0] + w[1] * z[f == k]))) / len(seeds)
    stats = {"n": len(t), "base_rate": t.mean(), "raw": _logloss(raw, t), "platt": _logloss(cal, t)}
    fig, ax = plt.subplots(figsize=(COL_W, 2.25))
    ax.plot([0, 1], [0, 1], color=INK2, lw=0.6, ls="--")
    bins = np.linspace(0, 1, 6)
    for p, lab, col, mk, dx, dy, ha in [(raw, f"Agent's model as is (log-loss {stats['raw']:.3f})", C2, "s", 0.0, -0.075, "center"),
                                        (cal, f"Platt-recalibrated, CV (log-loss {stats['platt']:.3f})", AGENT, "o", -0.03, -0.01, "right")]:
        idx = np.clip(np.digitize(p, bins) - 1, 0, 4)
        xs, ys, ns = [], [], []
        for b in range(5):
            m = idx == b
            if m.sum() >= 5:
                xs.append(p[m].mean()); ys.append(t[m].mean()); ns.append(m.sum())
        ax.plot(xs, ys, "-", color=col, lw=1.2, marker=mk, ms=4.5, mec="white", mew=0.5, label=lab)
        print("  reliability bins", lab[:12], ns)
    ax.axhline(stats["base_rate"], color=GRID, lw=1.0, zorder=0)
    ax.text(0.99, stats["base_rate"] + 0.015, "base rate", ha="right", fontsize=6, color=INK2)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.set_aspect("equal")
    ax.set_xlabel("Predicted P(landable before fuel runs out)")
    ax.set_ylabel("Observed share landable")
    ax.legend(loc="upper left", handlelength=1.6, frameon=True, facecolor="white", edgecolor="none",
              framealpha=1.0)
    save(fig, "fig_reliability")
    return stats


# ------------------------------------------------------------------ Fig: hazard model
def fig_hazard() -> None:
    txt = (REP / "blm_hazard.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (\S+) \(per SD = [\d.]+\) \| (-?[\d.]+) \| ([\d.]+) \| - \|$", txt, flags=re.M)
    names = {"vis_vs_minimums": "Visibility above minimums", "ceiling_vs_minimums": "Ceiling above minimums",
             "vis_trend_1h": "Visibility trend, 1 h", "ceiling_trend_1h": "Ceiling trend, 1 h",
             "dewpoint_spread_f": "Dew-point spread", "wind_kt": "Wind speed", "rain": "Rain", "snow": "Snow",
             "freezing": "Freezing precipitation", "hour_sin": "Hour of day (sin)", "hour_cos": "Hour of day (cos)",
             "taf_lifts_within_1h": "TAF lifts within 1 h"}
    rows = sorted([(names[k], float(o)) for k, c, o in rows if k in names], key=lambda r: r[1])
    inter = re.findall(r"^\| age (.+?) \(intercept\) \| (-?[\d.]+) \| - \| ([\d.]+) \|$", txt, flags=re.M)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(PAGE_W * 0.62, 1.95), gridspec_kw={"width_ratios": [1.7, 1]})
    y = np.arange(len(rows))
    a1.hlines(y, 1, [r[1] for r in rows], color=INK2, lw=0.8)
    a1.plot([r[1] for r in rows], y, "o", color=AGENT, ms=4, mec="white", mew=0.4)
    a1.axvline(1, color=INK, lw=0.6)
    a1.set_yticks(y, [r[0] for r in rows])
    a1.tick_params(axis="y", length=0)
    a1.grid(axis="y", visible=False)
    a1.set_xlabel("Odds ratio of BLM ending, per SD")
    a1.set_title("(a) Covariates", pad=3)
    labs = [s.replace(" h", "").replace(">=", "≥").replace("-", "–") for s, _, _ in inter]
    hz = [float(h) for _, _, h in inter]
    a2.bar(range(len(hz)), hz, color=AGENT, width=0.6)
    for i, h in enumerate(hz):
        a2.text(i, h + 0.003, f"{h:.3f}", ha="center", fontsize=6.2, color=INK)
    a2.set_xticks(range(len(hz)), labs)
    a2.set_ylim(0, 0.13)
    a2.grid(axis="x", visible=False)
    a2.set_xlabel("Hours already below minimums")
    a2.set_ylabel("15-min chance of lifting")
    a2.set_title("(b) Baseline hazard by dwell", pad=3)
    fig.tight_layout(w_pad=1.2)
    save(fig, "fig_hazard")


# ------------------------------------------------------------------ Fig: learning curve
def fig_learning() -> None:
    lc = pd.DataFrame(json.loads((REP / "learning_curve.json").read_text()))
    fig, axes = plt.subplots(1, 2, figsize=(PAGE_W * 0.36, 1.95), sharey=False)
    for ax, test in zip(axes, ["winter 2024-25", "Feb-Mar 2026"]):
        g = lc[lc["test"] == test].sort_values("winters")
        ax.plot(g["winters"], g["semi_log_loss"], "-o", color=AGENT, ms=3.5, lw=1.2, label="Semi-Markov")
        ax.plot(g["winters"], g["markov_log_loss"], "--s", color=C2, ms=3.2, lw=1.0, label="Markov")
        ax.set_title(("(c) test " if test.startswith("winter") else "test ")
                     + test.replace("winter ", "").replace("-", "–"), pad=3)
        ax.set_xlabel("Training winters")
        ax.set_xticks(g["winters"])
    axes[0].set_ylabel("Forecast log-loss")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, bbox_to_anchor=(0.55, -0.06), handlelength=1.8)
    fig.tight_layout(w_pad=0.8, rect=(0, 0.08, 1, 1))
    save(fig, "fig_learning")


# ------------------------------------------------------------------ Fig: one flight replayed
def fig_episode() -> None:
    sys.path.insert(0, str(ROOT))
    from flight_agent import config as C
    from flight_agent.data.store import WeatherStore
    from flight_agent.w10_bayes.flight_bn import CROSSWIND_LIMIT_KT, crosswind_kt

    store = WeatherStore.load()
    dest, t0 = "KPVD", pd.Timestamp("2026-02-23 12:52")
    stations = ["KPVD", "KORH", "KACK", "KBOS"]
    cruise = C.AgentConfig().cruise_speed_kt   # the replay environment's diversion speed
    times = pd.date_range("2026-02-23 10:00", "2026-02-23 16:00", freq="5min")
    cats = ["VFR", "MVFR", "IFR", "LIFR", "BLM"]
    ccol = {0: "#cfe3f7", 1: "#9cc5ee", 2: "#5f9fe3", 3: "#2a6fc0", 4: "#191919"}
    fig, ax = plt.subplots(figsize=(PAGE_W, 1.55))
    for i, st in enumerate(stations):
        yi = len(stations) - 1 - i
        for t in times:
            m = store.latest_metar(st, t, max_age_min=90)
            if m is None:
                continue
            ok = not (bool(m["below_mins"]) or int(m["precip"]) == 3)
            if ok:
                hd = store.airports.loc[st, "rwy_headings"]
                ok = crosswind_kt(m["drct"], m["gust_kt"], hd) < CROSSWIND_LIMIT_KT + 10
            ax.barh(yi, 5 / 60, left=(t - times[0]).total_seconds() / 3600, height=0.62,
                    color=ccol[int(m["category"])], edgecolor="none")
            if not ok:
                ax.plot((t - times[0]).total_seconds() / 3600 + 2.5 / 60, yi - 0.42, "|", color="#ec4647",
                        ms=3, mew=0.8)
    x0 = (t0 - times[0]).total_seconds() / 3600
    ax.axvline(x0, color=INK, lw=0.8)
    ax.text(x0 + 0.03, 3.48, "decision 12:52Z, 20 min of holding fuel", fontsize=6.5, va="bottom")
    for alt, who, col in [("KORH", "baselines → KORH: below minimums on arrival, second diversion", C2),
                          ("KACK", "agent → KACK: lands", AGENT)]:
        mins = store.distance_nm(dest, alt) / cruise * 60
        xa = x0 + mins / 60
        ya = len(stations) - 1 - stations.index(alt)
        ax.annotate("", xy=(xa, ya), xytext=(x0, 3),
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=1.4, mutation_scale=7,
                                    connectionstyle="arc3,rad=0.25" if alt == "KACK" else "arc3,rad=0"))
        arr = (t0 + pd.Timedelta(minutes=mins)).strftime("%H:%MZ")
        ax.text(xa + 0.06, ya, f"{who} ({arr})", fontsize=6.5, color=INK, va="center",
                bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.9))
    ax.set_yticks(range(len(stations)), stations[::-1])
    hrs = np.arange(0, 6.01, 1)
    ax.set_xticks(hrs, [(times[0] + pd.Timedelta(hours=h)).strftime("%H:%MZ") for h in hrs])
    ax.set_xlim(0, 6)
    ax.set_ylim(-0.6, 3.9)
    ax.grid(False)
    ax.tick_params(axis="y", length=0)
    handles = [plt.Rectangle((0, 0), 1, 1, color=ccol[k]) for k in range(5)]
    handles.append(plt.Rectangle((0, 0), 1, 1, fc="white", ec=INK2, lw=0.5))
    handles.append(plt.Line2D([], [], color="#ec4647", marker="|", ls="", ms=6, mew=1))
    ax.legend(handles, cats + ["no report (90 min)", "approach would fail"], loc="upper left", bbox_to_anchor=(1.0, 1.0), ncol=1,
              handlelength=1.0)
    save(fig, "fig_episode")


# ------------------------------------------------------------------ Fig: JEV second-opinion pilot
def fig_jev() -> None:
    """From the cached pilot answers only (reports/jev_pilot): no JEV calls are made here."""
    from matplotlib.colors import LinearSegmentedColormap

    d = pd.read_csv(REP / "jev_pilot" / "pilot_rows.csv")
    summ = json.loads((REP / "jev_pilot" / "pilot_summary.json").read_text())
    rep = (REP / "jev_pilot" / "pilot_report.md").read_text(encoding="utf-8")
    m = re.search(r"\+\$([\d,]+) per hard flight\*\* \(bootstrap 95% CI \+\$([\d,]+) to \+\$([\d,]+)\)", rep)
    diff, lo, hi = (int(x.replace(",", "")) for x in m.groups())

    fig = plt.figure(figsize=(PAGE_W, 1.95))
    gs = fig.add_gridspec(1, 4, width_ratios=[0.52, 0.52, 1.0, 1.0], wspace=0.42)
    cmap = LinearSegmentedColormap.from_list("blue", ["#f3f7fd", "#1a5fb0"])
    order = ["HOLD", "DIVERT"]
    for k, (col, who) in enumerate([("agent", "Agent"), ("jev_rec", "JEV")]):
        ax = fig.add_subplot(gs[0, k])
        cm = pd.crosstab(d["label"], d[col]).reindex(index=order, columns=order, fill_value=0).to_numpy()
        ax.imshow(cm, cmap=cmap, vmin=0, vmax=65)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, str(cm[i, j]), ha="center", va="center", fontsize=8,
                        color="white" if cm[i, j] > 35 else INK, fontweight="bold" if i == j else "normal")
        ax.set_xticks([0, 1], ["hold", "divert"])
        ax.set_yticks([0, 1], ["hold", "divert"] if k == 0 else [])
        ax.tick_params(length=0)
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_xlabel(f"{who} chose")
        if k == 0:
            ax.set_ylabel("Best in hindsight")
        acc = np.trace(cm)
        ax.set_title(f"{'(a) ' if k == 0 else ''}{who}: {acc}% right", pad=3)

    ax = fig.add_subplot(gs[0, 2])
    for truth, lab, col, mk in [(False, "not landable in time", INK2, "o"), (True, "landable in time", C2, "^")]:
        g = d[d["truth_landable"] == truth]
        ax.plot(g["agent_p_land_if_hold"], g["jev_p_improve"], mk, color=col, ms=3.6, mec="white", mew=0.3,
                alpha=0.9, label=f"{lab} ({len(g)})")
    fs = summ["forecast_skill"]
    a, j = fs["agent P(land | hold now)"], fs["JEV P(weather improves in time)"]
    ax.text(0.98, 0.97, f"AUC   agent {a['auc']:.2f}  JEV {j['auc']:.2f}\nlog-loss  agent {a['log_loss']:.2f}  "
            f"JEV {j['log_loss']:.2f}\n(constant 35%: {0.647:.2f})", transform=ax.transAxes, ha="right", va="top",
            fontsize=5.8, color=INK, linespacing=1.3)
    ax.set_xlim(-0.03, 1.0)
    ax.set_ylim(0, 1.0)
    ax.set_xlabel("Agent: P(land if it holds)")
    ax.set_ylabel("JEV: P(landable in time)")
    ax.set_title("(b) Probability of landing in time", pad=3)
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.72), handletextpad=0.2, fontsize=6)

    ax = fig.add_subplot(gs[0, 3])
    pol = summ["policies"]
    rows = [("Agent decides", pol["agent"]["mean_cost_usd"], AGENT),
            ("JEV's first move, then the agent", pol["JEV first, then agent"]["mean_cost_usd"], C2),
            ("Agent + JEV blend first, then the agent", pol["LOO blend first, then agent"]["mean_cost_usd"], C4)]
    y = np.arange(len(rows))[::-1] * 1.25
    for yi, (lab, v, col) in zip(y, rows):
        ax.barh(yi, v / 1e3, color=col, height=0.42)
        ax.text(0.3, yi + 0.36, lab, va="bottom", fontsize=6.5, color=INK)
        ax.text(v / 1e3 + 0.6, yi, f"\\${v / 1e3:.1f}k", va="center", fontsize=6.5, color=INK)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 52)
    ax.set_ylim(-0.45, y[0] + 0.85)
    ax.set_xlabel("Mean cost per hard flight, k\\$")
    ax.set_title("(c) Cost of following JEV", pad=3)
    save(fig, "fig_jev")


if __name__ == "__main__":
    fig_jev()
    fig_winters()
    fig_tail()
    fig_refinements()
    print("reliability", fig_reliability())
    fig_hazard()
    fig_learning()
    if "--no-episode" not in sys.argv:
        fig_episode()
