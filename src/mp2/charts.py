"""Stage 4: the six required charts, as PNG files in <run>/visualizations/.

Colour follows the job: fit level is ordered, so it uses one blue ramp from light
(excellent) to dark (mismatch); drafting style and niche are identities, so they use
the categorical palette in fixed order; the correlation matrix is diverging (blue,
grey midpoint, red); the validation heatmap is sequential. Four categorical colours sit
below 3:1 contrast on white, so every bar carries its value as a label and the numbers
behind every chart are in failure_stats_*.json and schema_failure_modes_*.json.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from mp2.labels import FLAGS

INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
FIT_ORDER = ["excellent", "good", "partial", "poor", "mismatch"]
FIT_RAMP = ["#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#0f4a96"]
SEQUENTIAL = LinearSegmentedColormap.from_list("seq", ["#f4f8fd", "#84b9f3", "#1757ac"])
DIVERGING = LinearSegmentedColormap.from_list("div", ["#1757ac", "#efefef", "#c93a3b"])
FLAG_LABELS = {
    "low_overlap": "Low clause\noverlap",
    "insurance_shortfall": "Insurance\nshortfall",
    "risk_mismatch": "Risk\nmismatch",
    "missing_core_clauses": "Missing core\nclauses",
    "implausible_commitment": "Implausible\ncommitment",
    "vague_language": "Vague\nlanguage",
}


STRONG_CORRELATION = 0.5  # outlined in the correlation matrix
VALIDATION_TARGET = 0.90  # the course's schema-validation target

PLANNED_BANDS = {  # planned clause-overlap band per fit level (mp2.plan.TARGET_BANDS)
    "excellent": "0.82-1.00", "good": "0.63-0.77", "partial": "0.43-0.57",
    "poor": "0.23-0.37", "mismatch": "0.05-0.17",
}


def rule_lines(cfg: dict[str, Any] | None) -> dict[str, str]:
    """One short line per flag stating the threshold that fires it (from the labels config)."""
    if not cfg:
        return {}
    imp, vag = cfg["implausible"], cfg["vague"]
    return {
        "low_overlap": f"Jaccard < {cfg['overlap']['low_overlap_below']:.2f}",
        "insurance_shortfall": f"PL < {cfg['insurance']['shortfall_ratio_below']:.0%} of min.",
        "risk_mismatch": f"gap > {cfg['risk']['max_level_gap']} level",
        "missing_core_clauses": "any of first 3 absent",
        "implausible_commitment": (f"{imp['absolute_obligations_at_least']}+ absolute,"
                                   "\nguarantee or date"),
        "vague_language": (f"{vag['phrases_at_least']}+ phrases or word"
                           f"\nx{vag['repeat_word_times']} in {vag['repeat_window_words']}"),
    }


def _style(ax: plt.Axes, title: str, subtitle: str | None = None) -> None:
    ax.set_title(title, loc="left", fontsize=13, color=INK, pad=22 if subtitle else 10)
    if subtitle:
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9, color=INK_2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2, labelsize=9)
    ax.yaxis.label.set_color(INK_2)
    ax.xaxis.label.set_color(INK_2)


def _grouped(
    ax: plt.Axes, table: pd.DataFrame, colors: list[str], legend_title: str,
    rules: dict[str, str] | None = None, labels: list[str] | None = None,
) -> None:
    """table: rows = flags, columns = groups. Bars per flag, one colour per group.

    rules: the threshold that fires each flag, printed under its name.
    """
    n = len(table.columns)
    width = 0.8 / n
    x = np.arange(len(table.index))
    for i, (group, color) in enumerate(zip(table.columns, colors, strict=False)):
        values = table[group].to_numpy()
        bars = ax.bar(x + (i - (n - 1) / 2) * width, values, width * 0.9, color=color,
                      label=labels[i] if labels else str(group), edgecolor="white",
                      linewidth=1, zorder=3)
        for bar, v in zip(bars, values, strict=True):
            if v > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, v + 0.01, f"{v:.0%}",
                        ha="center", va="bottom", fontsize=6.5, color=INK_2, rotation=90)
    ax.set_xticks(x, [FLAG_LABELS[f] for f in table.index], fontsize=8.5)
    if rules:
        for xi, flag in zip(x, table.index, strict=True):
            ax.annotate(f"rule: {rules[flag]}", (xi, 0), xytext=(0, -34),
                        textcoords="offset points", ha="center", va="top", fontsize=6.5,
                        color=INK_2, annotation_clip=False)
    ax.set_ylim(0, 1.12)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.set_ylabel("Share of pairs flagged")
    ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
    ax.legend(title=legend_title, frameon=False, fontsize=8, title_fontsize=8,
              ncols=min(n, 5), loc="upper left",
              bbox_to_anchor=(0, -0.26 if rules else -0.16))


def _save(fig: plt.Figure, path: Path) -> Path:
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def correlation(df: pd.DataFrame, out: Path) -> Path:
    corr = df[list(FLAGS)].corr()
    fig, ax = plt.subplots(figsize=(7.5, 6.2))
    im = ax.imshow(corr.fillna(0).to_numpy(), cmap=DIVERGING, vmin=-1, vmax=1)
    labels = [FLAG_LABELS[f].replace("\n", " ") for f in FLAGS]
    ax.set_xticks(range(len(FLAGS)), labels, rotation=35, ha="right")
    ax.set_yticks(range(len(FLAGS)), labels)
    for i in range(len(FLAGS)):
        for j in range(len(FLAGS)):
            v = corr.iloc[i, j]
            text = "n/a" if pd.isna(v) else f"{v:.2f}"
            ax.text(j, i, text, ha="center", va="center", fontsize=8,
                    color="white" if not pd.isna(v) and abs(v) > 0.6 else INK)
            if i != j and not pd.isna(v) and abs(v) >= STRONG_CORRELATION:
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False,
                                           edgecolor=INK, linewidth=1.4))
    _style(ax, "Which failure modes occur together?",
           f"Pearson correlation of the six flags across all labeled pairs; outlined: "
           f"|r| >= {STRONG_CORRELATION}; n/a = a flag that never fired")
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02).outline.set_visible(False)
    return _save(fig, out / "failure_correlation_matrix.png")


def by_fit_level(df: pd.DataFrame, out: Path, rules: dict[str, str] | None = None) -> Path:
    order = [f for f in FIT_ORDER if f in set(df["fit_level"])]
    table = df.groupby("fit_level")[list(FLAGS)].mean().T[order]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    _grouped(ax, table, FIT_RAMP[: len(order)],
             "Fit level (planned clause overlap)", rules,
             labels=[f"{f} ({PLANNED_BANDS[f]})" if f in PLANNED_BANDS else f for f in order])
    _style(ax, "Do poorer-fit agreements fail more?",
           "Share of pairs flagged by each failure mode, by the agreement's planned fit level")
    return _save(fig, out / "failure_rates_by_fit_level.png")


def by_style(df: pd.DataFrame, out: Path, rules: dict[str, str] | None = None) -> Path:
    styles = sorted(df["drafting_style"].unique())
    table = df.groupby("drafting_style")[list(FLAGS)].mean().T[styles]
    table.columns = [s.replace("_", " ") for s in table.columns]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    _grouped(ax, table, CATEGORICAL, "Drafting style (prompt template)", rules)
    _style(ax, "Which drafting styles cause the most issues?",
           "Share of pairs flagged by each failure mode, by drafting style")
    return _save(fig, out / "failure_rates_by_template.png")


def niche(df: pd.DataFrame, out: Path, rules: dict[str, str] | None = None) -> Path:
    table = df.groupby("is_niche_project")[list(FLAGS)].mean().T
    table = table.rename(columns={False: "standard project", True: "niche project"})
    counts = df["is_niche_project"].value_counts()
    fig, ax = plt.subplots(figsize=(10, 5.2))
    _grouped(ax, table, CATEGORICAL[:2], "Project type", rules)
    _style(ax, "Do niche projects fail differently?",
           f"Share of pairs flagged; standard n={counts.get(False, 0)}, "
           f"niche n={counts.get(True, 0)}")
    return _save(fig, out / "failure_rates_niche_vs_standard.png")


def validation_heatmap(schema_report: dict[str, Any], out: Path) -> Path:
    rows = schema_report["overall"]["errors_by_field_and_category"]
    rate = schema_report["overall"]["validation_rate"]
    title = "Which fields fail schema validation?"
    verdict = "met" if rate > VALIDATION_TARGET else "missed"
    subtitle = (f"Errors by field and category; validation rate {rate:.1%} against the "
                f"{VALIDATION_TARGET:.0%} target ({verdict}; "
                f"{schema_report['overall']['records']} records)")
    if not rows:
        fig, ax = plt.subplots(figsize=(8, 3))
        ax.text(0.5, 0.5, "No schema errors in this run", ha="center", va="center",
                fontsize=12, color=INK_2, transform=ax.transAxes)
        ax.set_xticks([])
        ax.set_yticks([])
        _style(ax, title, subtitle)
        for spine in ax.spines.values():
            spine.set_visible(False)
        return _save(fig, out / "schema_validation_heatmap.png")
    table = (pd.DataFrame(rows).pivot_table(index="field", columns="category", values="count",
                                            aggfunc="sum", fill_value=0))
    table = table.loc[table.sum(axis=1).sort_values(ascending=False).index[:20]]
    fig, ax = plt.subplots(figsize=(8, 0.4 * len(table) + 2.5))
    im = ax.imshow(table.to_numpy(), cmap=SEQUENTIAL, aspect="auto")
    ax.set_xticks(range(len(table.columns)),
                  [c.replace("_", " ") for c in table.columns], rotation=20, ha="right")
    ax.set_yticks(range(len(table.index)), table.index, fontsize=8)
    peak = table.to_numpy().max()
    for i in range(table.shape[0]):
        for j in range(table.shape[1]):
            v = int(table.iat[i, j])
            if v:
                ax.text(j, i, str(v), ha="center", va="center", fontsize=8,
                        color="white" if v > peak * 0.6 else INK)
    _style(ax, title, subtitle)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02).outline.set_visible(False)
    return _save(fig, out / "schema_validation_heatmap.png")


def implausible_by_risk(df: pd.DataFrame, out: Path,
                        rules: dict[str, str] | None = None) -> Path:
    names = {0: "0 minimal", 1: "1 balanced", 2: "2 elevated", 3: "3 high", 4: "4 severe"}
    counts = (df.groupby("agreement_risk_level")["implausible_commitment"]
              .agg(flagged="sum", total="count"))
    counts["not flagged"] = counts["total"] - counts["flagged"]
    x = np.arange(len(counts))
    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.bar(x, counts["not flagged"], 0.6, color=CATEGORICAL[0], label="not flagged",
           edgecolor="white", linewidth=2, zorder=3)
    ax.bar(x, counts["flagged"], 0.6, bottom=counts["not flagged"], color=CATEGORICAL[1],
           label="implausible commitment flagged", edgecolor="white", linewidth=2, zorder=3)
    top = int(counts["total"].max())
    for xi, (f, t) in zip(x, zip(counts["flagged"], counts["total"], strict=True), strict=True):
        ax.text(xi, t + top * 0.02, f"{f}/{t} ({f / t:.0%})", ha="center", va="bottom",
                fontsize=8, color=INK_2)
    overall = df["implausible_commitment"].mean()
    ax.text(0.99, 0.98, f"all pairs: {overall:.0%} flagged"
            + (f"\nrule: {rules['implausible_commitment'].replace(chr(10), ' ')}" if rules else ""),
            transform=ax.transAxes, ha="right", va="top", fontsize=8, color=INK_2)
    ax.set_ylim(0, top * 1.15)
    ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.set_xticks(x, [names.get(int(i), str(i)) for i in counts.index])
    ax.set_xlabel("Risk level the agreement carries (the course's seniority ladder)")
    ax.set_ylabel("Pairs")
    ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
    ax.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, -0.14), ncols=2)
    _style(ax, "Do higher-risk agreements make more implausible commitments?",
           "Pairs by agreement risk level, split by the implausible-commitment flag")
    return _save(fig, out / "implausible_by_risk_level.png")


def make_charts(df: pd.DataFrame, schema_report: dict[str, Any], out: Path,
                thresholds: dict[str, Any] | None = None) -> list[Path]:
    """thresholds: the labels config the run was labeled with, for the rule annotations."""
    out.mkdir(parents=True, exist_ok=True)
    rules = rule_lines(thresholds)
    return [
        correlation(df, out),
        by_fit_level(df, out, rules),
        by_style(df, out, rules),
        niche(df, out, rules),
        validation_heatmap(schema_report, out),
        implausible_by_risk(df, out, rules),
    ]
