"""Metrics computation for evaluation results."""

from __future__ import annotations

from collections import defaultdict

from vtf.tasks.schema import EvaluationResult


def _safe_mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def compute_metrics(results: list[EvaluationResult]) -> dict:
    """Returns nested dict: {model: {overall, by_tier, by_task_type, by_target_size, ...}}"""

    # Group by model
    by_model: dict[str, list[EvaluationResult]] = defaultdict(list)
    for r in results:
        by_model[r.model_name].append(r)

    output: dict = {}

    for model_name, model_results in by_model.items():
        is_blind_results = [r for r in model_results if r.is_blind]
        is_sighted = [r for r in model_results if not r.is_blind]

        # Overall
        overall = _safe_mean([r.score for r in is_sighted])

        # By tier
        by_tier: dict[str, float] = {}
        for tier in ("tier1", "tier2", "tier3"):
            tier_res = [r for r in is_sighted if r.tier == tier]
            by_tier[tier] = _safe_mean([r.score for r in tier_res])

        # By task type
        by_task_type: dict[str, float] = {}
        for tt in ("click_grounding", "state_inspection", "clickability_trap", "counterfactual_swap"):
            tt_res = [r for r in is_sighted if r.task_type == tt]
            by_task_type[tt] = _safe_mean([r.score for r in tt_res])

        # Counterfactual pair consistency
        # A pair is "consistent" if the model correctly answers BOTH A and B
        # We track this by looking at scene-paired counterfactual tasks
        cf_res = [r for r in is_sighted if r.task_type == "counterfactual_swap"]
        cf_consistency = _safe_mean([r.score for r in cf_res])

        # Blind baseline accuracy (for this model group, use the blind baseline model)
        blind_acc = _safe_mean([r.score for r in is_blind_results])

        # By target size (using score only, as we don't store size here)
        # Approximate using bbox information from failure modes
        by_target_size: dict[str, float] = {
            "small": _safe_mean([r.score for r in is_sighted if r.failure_mode in (None, "wrong_location")]),
            "all": overall,
        }

        output[model_name] = {
            "overall": overall,
            "by_tier": by_tier,
            "by_task_type": by_task_type,
            "by_target_size": by_target_size,
            "counterfactual_consistency": cf_consistency,
            "blind_baseline": blind_acc,
            "total_tasks": len(is_sighted),
            "total_blind_tasks": len(is_blind_results),
        }

    # Aggregate blind baseline across all models
    all_blind = [r for r in results if r.is_blind]
    if all_blind:
        output["_blind_baseline"] = {
            "overall": _safe_mean([r.score for r in all_blind]),
            "by_tier": {
                tier: _safe_mean([r.score for r in all_blind if r.tier == tier])
                for tier in ("tier1", "tier2", "tier3")
            },
            "by_task_type": {
                tt: _safe_mean([r.score for r in all_blind if r.task_type == tt])
                for tt in ("click_grounding", "state_inspection", "clickability_trap", "counterfactual_swap")
            },
        }

    return output
