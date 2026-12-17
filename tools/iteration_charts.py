"""Draw the iteration log as charts: results/iteration_charts.png.

Four small panels, one measure each, from the figures recorded in ITERATION_LOG.md (the
entry each value comes from is named on the panel). No panel shares an axis with another.

    uv run python tools/iteration_charts.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "iteration_charts.png"
BEFORE, AFTER, TARGET = "#a0aec0", "#2b6cb0", "#2f855a"


def bars(ax, labels, values, colors, fmt, title, ylabel, target=None, target_label=None, ymax=None):
    b = ax.bar(range(len(values)), values, color=colors)
    for bar, v in zip(b, values):
        ax.text(bar.get_x() + bar.get_width() / 2, v * 1.02 + (ymax or max(values)) * 0.01, fmt(v),
                ha="center", fontsize=8)
    if target is not None:
        ax.axhline(target, color=TARGET, linestyle="--", linewidth=1.3, label=target_label)
        ax.legend(loc="upper left", fontsize=7, frameon=False)
    ax.set_xticks(range(len(labels)), labels, fontsize=7.5)
    ax.set_title(title, fontsize=9.5)
    ax.set_ylabel(ylabel, fontsize=8)
    ax.set_ylim(0, (ymax or max(values)) * 1.25)
    ax.spines[["top", "right"]].set_visible(False)


def main() -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.5), dpi=150)
    bars(axes[0][0], ["run-001\n(agreement_v1)", "run-002\n(agreement_v2)"], [177 / 295 * 100, 12 / 292 * 100],
         [BEFORE, AFTER], lambda v: f"{v:.0f}%",
         "Iteration 2: false implausible-commitment flags\non agreements with no planted flaw (177/295 -> 12/292)",
         "Flagged (%)")
    bars(axes[0][1], ["Round 1,\nlabels_v2", "Round 1,\nlabels_v3", "Round 2 (new pairs),\nlabels_v3 frozen"],
         [0.50, 0.80, 0.80], [BEFORE, AFTER, AFTER], lambda v: f"{v:.2f}",
         "Iterations 3 and 5: rules' pair agreement with\nthe human spot check (10 pairs per round)",
         "Pair agreement", target=0.80, target_label="Target 0.80", ymax=1.0)
    bars(axes[1][0], ["Qwen3.5-122B\njudge_v1", "Qwen3.6-35B\njudge_v1", "Qwen3.6, thinking\n(reverted)",
                      "Qwen3.6\njudge_v2", "Round 2 (new pairs)\njudge_v2"],
         [8, 6, 6, 9, 10], [BEFORE, BEFORE, BEFORE, AFTER, AFTER], lambda v: f"{v:.0f}/10",
         "Iterations 4 and 5: judge agrees with the human\non vague language (of 10 pairs)",
         "Pairs in agreement", ymax=10)
    bars(axes[1][1], ["Qwen3.5-122B", "Qwen3.6-35B-A3B", "Final, round of\n10 requests"], [36.3, 3.9, 4.0],
         [BEFORE, AFTER, AFTER], lambda v: f"{v:.1f} s",
         "Iteration 4a: review API with the judge,\nmedian time per request",
         "Seconds", target=10, target_label="Target: under 10 s")
    fig.suptitle("Mini Project 2: what each iteration changed, in figures (grey = before, blue = after)", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()