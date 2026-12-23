"""Create English research figures from an audited runner directory.

Install the optional dependencies with
python -m pip install -r experiments/requirements-figures.txt
then run python -m experiments.figures RESULTS --output FIGURES.
"""

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator, PercentFormatter


INK, MUTED, GRID = "#152C3B", "#425D6B", "#DCE4E8"
COLORS = {"twin": "#00796E", "B1": "#B65B1C", "B2": "#5068A1"}
LABELS = {"twin": "Random Forest + SimPy", "B1": "B1   Historical mean + buffer",
          "B2": "B2   Static capacity"}
SCENARIOS = tuple(f"{load}_{stress}" for load in ("low", "medium", "high")
                  for stress in ("normal", "high"))


def read_study(source):
    info = json.loads((source / "run.json").read_text(encoding="utf-8"))
    design = info["design"]
    reps, orders = design["replications"], design["orders"]
    groups, errors = defaultdict(dict), defaultdict(Counter)
    with (source / "replications.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            group = groups[row["scenario"], row["method"]]
            rep = int(row["replication"])
            if rep in group or int(row["orders"]) != orders:
                raise ValueError("Duplicate replication or inconsistent sample size.")
            group[rep] = {k: float(row[k]) for k in ("mae", "bias", "on_time_share")}
    with (source / "orders.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            errors[row["method"]][int(row["error"])] += 1
    if (set(groups) != {(s, m) for s in SCENARIOS for m in COLORS}
            or any(set(group) != set(range(1, reps + 1)) for group in groups.values())
            or set(errors) != set(COLORS)
            or any(e.total() != len(SCENARIOS) * reps * orders for e in errors.values())):
        raise ValueError("Incomplete study tables. Run python -m experiments.audit first.")
    return info, groups, errors


def _frame(info, title, detail, legend=True):
    fig = plt.figure(figsize=(13.2, 8.4))
    design = info["design"]
    prefix = "PILOT RUN     /     " if info["quick"] else ""
    fig.text(.045, .943, f"{prefix}SYLVA TWIN     /     SYNTHETIC CHAIR ORDERS",
             color=COLORS["twin"], weight="bold", fontsize=10)
    fig.text(.045, .881, title, color=INK, weight="bold", fontsize=23)
    fig.text(.045, .837, detail, color=MUTED, fontsize=12)
    if legend:
        handles = [Patch(facecolor=COLORS[m], label=LABELS[m]) for m in COLORS]
        fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.045, .806), ncol=3,
                   borderaxespad=0, frameon=False, labelcolor=INK, borderpad=0,
                   handlelength=1.3, handleheight=.85, columnspacing=2.5, fontsize=11)
    reps, orders = design["replications"], design["orders"]
    sample = f"6 scenarios  ×  {reps} replications  ×  {orders} orders"
    fig.text(.045, .033, f"{sample}     /     {6 * reps * orders:,} simulated orders per method",
             fontsize=10, color=MUTED)
    return fig


def _axis(ax, grid):
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(axis="both", length=0, pad=8, colors=MUTED)
    ax.grid(axis=grid, color=GRID, linewidth=.8)


def _scenario_label(info, scenario):
    load, disturbance = scenario.split("_")
    rate = info["design"]["loads"][load]
    return f"{rate:.0%} load\n{disturbance.capitalize()} disruption"


def error_boxes(info, groups):
    fig = _frame(info, "Forecast error by workload and disruption level",
                 "Each box shows the distribution across replications. The two panels share the same order samples.")
    for i, (metric, heading) in enumerate((("mae", "Mean absolute error"), ("bias", "Signed bias"))):
        ax = fig.add_axes([.18 + i * .405, .164, .368, .53])
        _axis(ax, "x")
        ax.set_title(heading, loc="left", fontsize=14, fontweight="bold", pad=13, color=INK)
        for boundary in range(1, len(SCENARIOS)):
            ax.axhline(boundary - .5, color=GRID, lw=.8)
        if metric == "bias":
            ax.axvline(0, color=INK, linewidth=1.1)
        for index, (method, color) in enumerate(COLORS.items()):
            values = [[r[metric] for r in groups[s, method].values()] for s in SCENARIOS]
            ax.boxplot(values, positions=[loc + .255 * (index - 1) for loc in range(6)],
                       vert=False, manage_ticks=False, widths=.176, patch_artist=True,
                       medianprops=dict(color=INK, lw=1.4),
                       boxprops=dict(facecolor=matplotlib.colors.to_rgba(color, .56), edgecolor=color),
                       capprops=dict(color=color), whiskerprops=dict(color=color),
                       flierprops=dict(marker="o", markeredgecolor=color, markersize=3,
                                       markerfacecolor="white"))
        ax.set_ylim(5.5, -.5)
        ax.xaxis.set_major_locator(MaxNLocator(7, integer=True))
        if metric == "mae":
            ax.set_yticks(range(6), [_scenario_label(info, s) for s in SCENARIOS])
            ax.set_xlim(left=0)
        else:
            ax.set_yticks([])
        ax.set_xlabel("Working days", labelpad=8, color=MUTED)
    fig.text(.045, .073, "Boxes span the middle 50%. Lines show medians. Whiskers reach the last observation within 1.5 × IQR. Circles mark outliers.",
             fontsize=10, color=MUTED)
    fig.text(.955, .033, "Negative bias means an early promise.", ha="right", fontsize=10, color=INK)
    return fig


def on_time(info, groups):
    fig = _frame(info, "Orders completed by the promised date",
                 "A higher share means fewer late orders. A later promise can also raise this measure.")
    ax = fig.add_axes([.092, .207, .875, .498])
    _axis(ax, "y")
    for index, (method, color) in enumerate(COLORS.items()):
        values = [fmean(r["on_time_share"] for r in groups[s, method].values()) for s in SCENARIOS]
        bars = ax.bar([loc + .272 * (index - 1) for loc in range(6)], values, width=.244, color=color)
        ax.bar_label(bars, labels=[f"{value:.1%}" for value in values], padding=6,
                     fontsize=9, color=INK, weight="bold")
    ax.set_ylim(0, 1.055)
    ax.set_xlim(-.49, 5.49)
    ax.set_xticks(range(6), [_scenario_label(info, s) for s in SCENARIOS])
    ax.set_yticks([i / 5 for i in range(6)])
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.axhline(0, color=MUTED, lw=1.0)
    fig.text(.045, .081, "Bars show mean on-time share across replications. Load is the arrival target as a fraction of nominal capacity.",
             color=MUTED, fontsize=10.5)
    return fig


def distribution(info, errors):
    fig = _frame(info, "How early or late were the promised dates?",
                 "Signed error is the promised date minus simulated completion. Negative values mean the order finished late.",
                 legend=False)
    low = min(min(e) for e in errors.values())
    high = max(max(e) for e in errors.values())
    left, right = min(low, -1), max(high, 1)
    bins = range(left, right + 1)
    ceiling = max(max(e.values()) / e.total() for e in errors.values())
    ymax = max(.2, math.ceil(ceiling * 5) / 5)
    for index, (method, color) in enumerate(COLORS.items()):
        counts = errors[method]
        share = [counts[k] / counts.total() for k in bins]
        ax = fig.add_axes([.101, .585 - index * .22, .614, .174])
        _axis(ax, "y")
        ax.set_xlim(left - .6, right + .6)
        ax.set_ylim(0, ymax)
        ax.axvspan(-.50, .50, color="#E9EFF1", zorder=0)
        ax.bar(bins, share, width=.76, color=color)
        ax.set_yticks([0, ymax / 2, ymax])
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.axhline(0, color=MUTED, lw=.9)
        if index == 2:
            ax.xaxis.set_major_locator(MaxNLocator(12, integer=True))
            ax.set_xlabel("Signed error in working days", labelpad=9, color=MUTED)
        else:
            ax.set_xticks([])
        title_y = .728 - index * .22
        fig.text(.752, title_y, LABELS[method], color=color, fontsize=12, weight="bold")
        for line, (label, value) in enumerate((
            ("Finished late", sum(v for k, v in counts.items() if k < 0)),
            ("Exact date", counts[0]),
            ("Finished early", sum(v for k, v in counts.items() if k > 0)),
        )):
            y = title_y - (line + 1) * .038
            fig.text(.752, y, label, fontsize=10.5, color=MUTED)
            fig.text(.951, y, f"{value / counts.total():.1%}", ha="right",
                     color=INK, fontsize=11, weight="bold")
    fig.text(.955, .033, "Shading marks zero error.", ha="right", fontsize=10, color=INK)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    info, groups, errors = read_study(args.results)
    args.output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "pdf.fonttype": 42, "figure.facecolor": "white"})
    for stem, plot, data in (("01-error-by-scenario", error_boxes, groups),
                             ("02-on-time-share", on_time, groups),
                             ("03-signed-error", distribution, errors)):
        figure = plot(info, data)
        figure.savefig(args.output / f"{stem}.png", dpi=220)
        figure.savefig(args.output / f"{stem}.pdf", metadata={"CreationDate": None})
        plt.close(figure)


if __name__ == "__main__":
    main()
