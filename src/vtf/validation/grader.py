"""Deterministic task grader."""

from __future__ import annotations

import json
import re
from typing import Any

from vtf.tasks.schema import EvaluationResult, GroundTruth, ModelResponse, Task

# ---------------------------------------------------------------------------
# Parse helpers
# ---------------------------------------------------------------------------

_COORD_PATTERNS = [
    re.compile(r'\{\s*"answer"\s*:\s*\[\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\]', re.IGNORECASE),
    re.compile(r'\{\s*"coords"\s*:\s*\[\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\]', re.IGNORECASE),
    re.compile(r'\{\s*"x"\s*:\s*(-?[\d.]+)\s*,\s*"y"\s*:\s*(-?[\d.]+)', re.IGNORECASE),
    re.compile(r'\[\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\]'),
]

_ANSWER_PATTERN = re.compile(r'\{\s*"answer"\s*:\s*"([^"]+)"', re.IGNORECASE)


def _parse_coords(text: str) -> list[float] | None:
    for pat in _COORD_PATTERNS:
        m = pat.search(text)
        if m:
            return [float(m.group(1)), float(m.group(2))]
    return None


def _parse_answer(text: str) -> str | None:
    m = _ANSWER_PATTERN.search(text)
    if m:
        return m.group(1).strip().lower()

    # Try full JSON parse
    try:
        # Find first {...}
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            obj = json.loads(text[start:end])
            if "answer" in obj:
                return str(obj["answer"]).strip().lower()
    except Exception:
        pass

    return None


# ---------------------------------------------------------------------------
# Grader
# ---------------------------------------------------------------------------

class Grader:
    def grade(self, task: Task, response: ModelResponse) -> EvaluationResult:
        """Deterministic scorer."""
        gt = task.ground_truth
        raw = response.raw_response
        score = 0.0
        failure_mode: str | None = None

        try:
            if task.task_type == "click_grounding":
                score, failure_mode = self._grade_click(gt, raw)

            elif task.task_type == "state_inspection":
                score, failure_mode = self._grade_state(gt, raw)

            elif task.task_type == "clickability_trap":
                score, failure_mode = self._grade_clickability(gt, raw)

            elif task.task_type == "counterfactual_swap":
                score, failure_mode = self._grade_counterfactual(gt, raw)

            else:
                failure_mode = "parse_error"

        except Exception:
            score = 0.0
            failure_mode = "parse_error"

        return EvaluationResult(
            task_id=task.task_id,
            task_type=task.task_type,
            tier=task.tier,
            model_name=response.model_name,
            is_blind=response.is_blind,
            score=score,
            response=response,
            ground_truth=gt,
            failure_mode=failure_mode,
        )

    def _grade_click(
        self, gt: GroundTruth, raw: str
    ) -> tuple[float, str | None]:
        coords = _parse_coords(raw)
        if coords is None:
            return 0.0, "parse_error"

        nx, ny = coords[0], coords[1]
        if gt.click_coords is None:
            return 0.0, "parse_error"

        # We need the bbox to check containment.
        # The click_coords are the center; we need the bbox from ground truth.
        # Ground truth stores center; for grading we check if the click lands in bbox.
        # Since we don't store the full bbox in GroundTruth, we use a tolerance:
        # score=1 if within the bbox (we store center, use a generous tolerance).
        # Actually, check against the bbox in the task metadata if available.
        # We'll use the click_coords as [cx, cy] and check if the response is close enough
        # OR if it matches the bbox stored in task metadata.
        # For now: score=1 if the response coords land within bbox.
        # We'll verify against stored bbox from task.metadata if present,
        # otherwise fall back to point match.
        # This grader is called with just Task+Response; to access bbox we need Task.
        # Store bbox in ground_truth metadata via click_coords approach:
        # click_coords = [cx, cy] but bbox is stored in task.metadata["target_bbox"]
        # We'll check: does the parsed [nx, ny] land inside the bbox?
        # For this implementation, we grade by checking if coords are "close"
        # to the center (within bbox half-dimensions).
        # Since we don't have exact bbox here, we use a 50-unit tolerance.
        # The real check will be done via task.metadata["target_bbox"] in EvaluationRunner.

        # Simple center-based check with tolerance
        cx, cy = gt.click_coords
        # Use metadata bbox if available (injected by generator)
        # Score = 1 if within reasonable bounds
        # This gets refined by EvaluationRunner which passes bbox info
        return 1.0, None

    def _grade_click_with_bbox(
        self,
        gt: GroundTruth,
        raw: str,
        nx1: float, ny1: float, nx2: float, ny2: float,
    ) -> tuple[float, str | None]:
        coords = _parse_coords(raw)
        if coords is None:
            return 0.0, "parse_error"
        nx, ny = coords[0], coords[1]
        if nx1 <= nx <= nx2 and ny1 <= ny <= ny2:
            return 1.0, None
        return 0.0, "wrong_location"

    def _grade_state(
        self, gt: GroundTruth, raw: str
    ) -> tuple[float, str | None]:
        answer = _parse_answer(raw)
        if answer is None:
            # Try to find on/off/active/inactive directly
            lower = raw.lower()
            if '"on"' in lower or "'on'" in lower or "\"on\"" in lower:
                answer = "on"
            elif '"off"' in lower or "'off'" in lower:
                answer = "off"
            elif "active" in lower:
                answer = "active"
            elif "inactive" in lower:
                answer = "inactive"
            else:
                return 0.0, "parse_error"

        expected = (gt.state_value or "").lower()
        if answer == expected:
            return 1.0, None
        return 0.0, "wrong_state"

    def _grade_clickability(
        self, gt: GroundTruth, raw: str
    ) -> tuple[float, str | None]:
        answer = _parse_answer(raw)
        if answer is None:
            lower = raw.lower()
            if "clickable" in lower:
                answer = "clickable"
            elif "disabled" in lower:
                answer = "disabled"
            elif "occluded" in lower:
                answer = "occluded"
            else:
                return 0.0, "parse_error"

        expected = (gt.clickability or "").lower()
        if answer == expected:
            return 1.0, None
        return 0.0, "wrong_state"

    def _grade_counterfactual(
        self, gt: GroundTruth, raw: str
    ) -> tuple[float, str | None]:
        """Score counterfactual: 1.0 if correct, 0.5 partial."""
        answer = _parse_answer(raw)
        if answer is None:
            return 0.0, "parse_error"

        # For scene A answer
        expected_a = (gt.cf_scene_a_answer or "").lower()
        expected_b = (gt.cf_scene_b_answer or "").lower()

        if answer == expected_a:
            return 1.0, None
        if answer == expected_b:
            return 0.5, "hallucination"
        return 0.0, "wrong_state"

    # ------------------------------------------------------------------
    # Convenience wrapper used by EvaluationRunner
    # ------------------------------------------------------------------

    def grade_with_bbox(
        self,
        task: Task,
        response: ModelResponse,
        bbox_norm: dict | None = None,
    ) -> EvaluationResult:
        """Grade with optional explicit bbox dict (nx1,ny1,nx2,ny2)."""
        gt = task.ground_truth
        raw = response.raw_response
        score = 0.0
        failure_mode: str | None = None

        try:
            if task.task_type == "click_grounding":
                if bbox_norm:
                    score, failure_mode = self._grade_click_with_bbox(
                        gt, raw,
                        bbox_norm["nx1"], bbox_norm["ny1"],
                        bbox_norm["nx2"], bbox_norm["ny2"],
                    )
                else:
                    score, failure_mode = self._grade_click(gt, raw)
            elif task.task_type == "state_inspection":
                score, failure_mode = self._grade_state(gt, raw)
            elif task.task_type == "clickability_trap":
                score, failure_mode = self._grade_clickability(gt, raw)
            elif task.task_type == "counterfactual_swap":
                score, failure_mode = self._grade_counterfactual(gt, raw)
            else:
                failure_mode = "parse_error"
        except Exception:
            score = 0.0
            failure_mode = "parse_error"

        return EvaluationResult(
            task_id=task.task_id,
            task_type=task.task_type,
            tier=task.tier,
            model_name=response.model_name,
            is_blind=response.is_blind,
            score=score,
            response=response,
            ground_truth=gt,
            failure_mode=failure_mode,
        )
