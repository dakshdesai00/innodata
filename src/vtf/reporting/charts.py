"""Generate evaluation charts using matplotlib."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _bar_chart(
    ax: plt.Axes,
    labels: list[str],
    values: list[float],
    title: str,
    xlabel: str,
    ylabel: str = "Accuracy",
    color: str = "#1976D2",
) -> None:
    x = np.arange(len(labels))
    bars = ax.bar(x, values, color=color, alpha=0.85, edgecolor="white", linewidth=0.8)
    ax.set_title(title, fontsize=11, fontweight="bold", pad=10)
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel(ylabel, fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=25, ha="right", fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.yaxis.grid(True, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.02,
            f"{val:.0%}",
            ha="center", va="bottom", fontsize=8,
        )


def generate_charts(metrics: dict, output_dir: Path) -> list[Path]:
    """Generates PNG charts using matplotlib. Returns list of saved paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: list[Path] = []

    # Filter out meta key
    model_names = [k for k in metrics if not k.startswith("_")]

    # ----------------------------------------------------------------
    # 1. Accuracy by tier
    # ----------------------------------------------------------------
    tiers = ["tier1", "tier2", "tier3"]
    tier_labels = ["Tier 1\n(Clean)", "Tier 2\n(Cluttered)", "Tier 3\n(Adversarial)"]
    colors = ["#4CAF50", "#FFC107", "#F44336"]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    n_models = len(model_names)
    group_width = 0.7
    bar_w = group_width / max(n_models, 1)

    for m_idx, model_name in enumerate(model_names):
        tier_data = metrics[model_name].get("by_tier", {})
        vals = [tier_data.get(t, 0.0) for t in tiers]
        x = np.arange(len(tiers))
        offset = (m_idx - n_models / 2 + 0.5) * bar_w
        bars = ax.bar(
            x + offset, vals, bar_w * 0.9,
            label=model_name, alpha=0.85,
        )
        for bar, val in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.015,
                f"{val:.0%}",
                ha="center", va="bottom", fontsize=7,
            )

    ax.set_title("Accuracy by Difficulty Tier", fontsize=11, fontweight="bold", pad=10)
    ax.set_xlabel("Tier", fontsize=9)
    ax.set_ylabel("Accuracy", fontsize=9)
    ax.set_xticks(np.arange(len(tiers)))
    ax.set_xticklabels(tier_labels, fontsize=9)
    ax.set_ylim(0, 1.15)
    ax.yaxis.grid(True, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    if n_models > 1:
        ax.legend(fontsize=8, loc="upper right")
    fig.tight_layout()

    tier_path = output_dir / "chart_tier.png"
    fig.savefig(tier_path, dpi=100, bbox_inches="tight")
    plt.close(fig)
    saved_paths.append(tier_path)

    # ----------------------------------------------------------------
    # 2. Accuracy by task type
    # ----------------------------------------------------------------
    task_types = ["click_grounding", "state_inspection", "clickability_trap", "counterfactual_swap"]
    task_labels = ["Click\nGrounding", "State\nInspection", "Clickability\nTrap", "Counterfactual\nSwap"]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for m_idx, model_name in enumerate(model_names):
        tt_data = metrics[model_name].get("by_task_type", {})
        vals = [tt_data.get(tt, 0.0) for tt in task_types]
        x = np.arange(len(task_types))
        offset = (m_idx - n_models / 2 + 0.5) * bar_w
        bars = ax.bar(x + offset, vals, bar_w * 0.9, label=model_name, alpha=0.85)
        for bar, val in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.015,
                f"{val:.0%}",
                ha="center", va="bottom", fontsize=7,
            )

    ax.set_title("Accuracy by Task Type", fontsize=11, fontweight="bold", pad=10)
    ax.set_xlabel("Task Type", fontsize=9)
    ax.set_ylabel("Accuracy", fontsize=9)
    ax.set_xticks(np.arange(len(task_types)))
    ax.set_xticklabels(task_labels, fontsize=9)
    ax.set_ylim(0, 1.15)
    ax.yaxis.grid(True, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    if n_models > 1:
        ax.legend(fontsize=8, loc="upper right")
    fig.tight_layout()

    tt_path = output_dir / "chart_task_type.png"
    fig.savefig(tt_path, dpi=100, bbox_inches="tight")
    plt.close(fig)
    saved_paths.append(tt_path)

    # ----------------------------------------------------------------
    # 3. Overall accuracy comparison (models + blind baseline)
    # ----------------------------------------------------------------
    overall_labels: list[str] = []
    overall_vals: list[float] = []
    bar_colors: list[str] = []

    for model_name in model_names:
        overall_labels.append(model_name)
        overall_vals.append(metrics[model_name].get("overall", 0.0))
        bar_colors.append("#1976D2")

    # Add blind baseline
    if "_blind_baseline" in metrics:
        overall_labels.append("Blind Baseline")
        overall_vals.append(metrics["_blind_baseline"].get("overall", 0.0))
        bar_colors.append("#9E9E9E")

    fig, ax = plt.subplots(figsize=(max(5, len(overall_labels) * 1.5 + 1), 4.5))
    x = np.arange(len(overall_labels))
    bars = ax.bar(x, overall_vals, color=bar_colors, alpha=0.85, edgecolor="white")
    for bar, val in zip(bars, overall_vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.02,
            f"{val:.0%}",
            ha="center", va="bottom", fontsize=9, fontweight="bold",
        )

    ax.set_title("Overall Accuracy Comparison", fontsize=11, fontweight="bold", pad=10)
    ax.set_xlabel("Model", fontsize=9)
    ax.set_ylabel("Accuracy", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(overall_labels, rotation=20, ha="right", fontsize=8)
    ax.set_ylim(0, 1.15)
    ax.yaxis.grid(True, linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)
    fig.tight_layout()

    overall_path = output_dir / "chart_overall.png"
    fig.savefig(overall_path, dpi=100, bbox_inches="tight")
    plt.close(fig)
    saved_paths.append(overall_path)

    return saved_paths
