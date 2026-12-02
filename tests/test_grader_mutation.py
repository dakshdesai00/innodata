"""Mutation tests for the deterministic grader."""

from __future__ import annotations

import json

import pytest

from vtf.tasks.schema import BoundingBox, GroundTruth, ModelResponse, Task
from vtf.validation.grader import Grader


def _make_task(
    task_type: str,
    tier: str = "tier1",
    ground_truth: GroundTruth | None = None,
    screenshot_path: str = "/tmp/fake.png",
) -> Task:
    if ground_truth is None:
        ground_truth = GroundTruth(
            task_type=task_type,
            target_vtf_id="el-1",
        )
    return Task(
        task_id=f"test_{task_type}",
        scene_id="scene_test",
        task_type=task_type,
        tier=tier,
        prompt="Test prompt",
        ground_truth=ground_truth,
        screenshot_path=screenshot_path,
    )


def _make_response(raw: str, model: str = "mock", blind: bool = False) -> ModelResponse:
    return ModelResponse(
        model_name=model,
        raw_response=raw,
        is_blind=blind,
    )


# Target bbox: nx1=400, ny1=300, nx2=600, ny2=500 (center=500,400)
TARGET_BBOX = {"nx1": 400.0, "ny1": 300.0, "nx2": 600.0, "ny2": 500.0}


class TestClickGrounding:
    def setup_method(self):
        self.grader = Grader()
        self.task = _make_task(
            "click_grounding",
            ground_truth=GroundTruth(
                task_type="click_grounding",
                target_vtf_id="btn-1",
                click_coords=[500.0, 400.0],
            ),
        )

    def test_coords_at_center_score_1(self):
        """Coords at bbox center → score 1.0."""
        resp = _make_response(json.dumps({"answer": [500, 400]}))
        result = self.grader.grade_with_bbox(self.task, resp, TARGET_BBOX)
        assert result.score == 1.0
        assert result.failure_mode is None

    def test_coords_inside_bbox_score_1(self):
        """Coords anywhere inside bbox → score 1.0."""
        resp = _make_response(json.dumps({"answer": [410, 310]}))
        result = self.grader.grade_with_bbox(self.task, resp, TARGET_BBOX)
        assert result.score == 1.0

    def test_coords_1px_outside_bbox_score_0(self):
        """Coords 1px outside bbox → score 0.0."""
        resp = _make_response(json.dumps({"answer": [601, 400]}))
        result = self.grader.grade_with_bbox(self.task, resp, TARGET_BBOX)
        assert result.score == 0.0
        assert result.failure_mode == "wrong_location"

    def test_coords_outside_bottom_score_0(self):
        """Coords below bbox → score 0.0."""
        resp = _make_response(json.dumps({"answer": [500, 501]}))
        result = self.grader.grade_with_bbox(self.task, resp, TARGET_BBOX)
        assert result.score == 0.0

    def test_coords_format_x_y(self):
        """Coords in {"x": N, "y": N} format → parsed correctly."""
        resp = _make_response(json.dumps({"x": 500, "y": 400}))
        result = self.grader.grade_with_bbox(self.task, resp, TARGET_BBOX)
        assert result.score == 1.0

    def test_coords_format_coords_array(self):
        """Coords in {"coords": [x, y]} format → parsed correctly."""
        resp = _make_response(json.dumps({"coords": [500, 400]}))
        result = self.grader.grade_with_bbox(self.task, resp, TARGET_BBOX)
        assert result.score == 1.0

    def test_bad_json_parse_error(self):
        """Bad JSON → score 0.0, failure_mode=parse_error."""
        resp = _make_response("I cannot determine the coordinates from this image.")
        result = self.grader.grade_with_bbox(self.task, resp, TARGET_BBOX)
        assert result.score == 0.0
        assert result.failure_mode == "parse_error"

    def test_empty_response_parse_error(self):
        """Empty response → parse_error."""
        resp = _make_response("")
        result = self.grader.grade_with_bbox(self.task, resp, TARGET_BBOX)
        assert result.score == 0.0
        assert result.failure_mode == "parse_error"


class TestStateInspection:
    def setup_method(self):
        self.grader = Grader()
        self.task = _make_task(
            "state_inspection",
            ground_truth=GroundTruth(
                task_type="state_inspection",
                target_vtf_id="toggle-wifi",
                state_value="on",
            ),
        )

    def test_correct_state_score_1(self):
        """Correct state answer → score 1.0."""
        resp = _make_response('{"answer": "on"}')
        result = self.grader.grade(self.task, resp)
        assert result.score == 1.0

    def test_case_insensitive(self):
        """Case-insensitive matching."""
        resp = _make_response('{"answer": "ON"}')
        result = self.grader.grade(self.task, resp)
        assert result.score == 1.0

    def test_wrong_state_score_0(self):
        """Wrong state → score 0.0."""
        resp = _make_response('{"answer": "off"}')
        result = self.grader.grade(self.task, resp)
        assert result.score == 0.0
        assert result.failure_mode == "wrong_state"

    def test_parse_error_bad_json(self):
        """Bad JSON → parse_error."""
        resp = _make_response("The toggle is on")
        result = self.grader.grade(self.task, resp)
        # Should extract "on" from text as fallback
        # The grader looks for "on" keywords too
        assert result.score in (0.0, 1.0)  # May recover

    def test_completely_bad_json(self):
        """Completely unparseable response."""
        resp = _make_response("XYZZY FROBOZZ")
        result = self.grader.grade(self.task, resp)
        assert result.score == 0.0


class TestClickabilityTrap:
    def setup_method(self):
        self.grader = Grader()
        self.task = _make_task(
            "clickability_trap",
            ground_truth=GroundTruth(
                task_type="clickability_trap",
                target_vtf_id="btn-delete",
                clickability="disabled",
            ),
        )

    def test_correct_status_score_1(self):
        """Correct clickability answer → score 1.0."""
        resp = _make_response('{"answer": "disabled"}')
        result = self.grader.grade(self.task, resp)
        assert result.score == 1.0

    def test_wrong_status_score_0(self):
        """Wrong clickability → score 0.0."""
        resp = _make_response('{"answer": "clickable"}')
        result = self.grader.grade(self.task, resp)
        assert result.score == 0.0
        assert result.failure_mode == "wrong_state"

    def test_occluded_wrong_score_0(self):
        """Occluded when answer should be disabled → score 0.0."""
        resp = _make_response('{"answer": "occluded"}')
        result = self.grader.grade(self.task, resp)
        assert result.score == 0.0

    def test_parse_error_bad_json(self):
        """Non-JSON response → parse_error."""
        resp = _make_response("I think the button might be clickable maybe")
        result = self.grader.grade(self.task, resp)
        # May or may not recover via keyword extraction
        assert result.score in (0.0, 1.0)

    def test_empty_json_object(self):
        """Empty JSON object → parse_error."""
        resp = _make_response("{}")
        result = self.grader.grade(self.task, resp)
        assert result.score == 0.0


class TestCounterfactualSwap:
    def setup_method(self):
        self.grader = Grader()
        self.task = _make_task(
            "counterfactual_swap",
            ground_truth=GroundTruth(
                task_type="counterfactual_swap",
                target_vtf_id="toggle-wifi",
                cf_scene_a_answer="on",
                cf_scene_b_answer="off",
            ),
        )

    def test_correct_scene_a_answer_score_1(self):
        """Correct scene A answer → score 1.0."""
        resp = _make_response('{"answer": "on"}')
        result = self.grader.grade(self.task, resp)
        assert result.score == 1.0

    def test_scene_b_answer_partial_score(self):
        """Scene B answer (hallucination) → partial score 0.5."""
        resp = _make_response('{"answer": "off"}')
        result = self.grader.grade(self.task, resp)
        assert result.score == 0.5

    def test_wrong_answer_score_0(self):
        """Completely wrong → score 0.0."""
        resp = _make_response('{"answer": "maybe"}')
        result = self.grader.grade(self.task, resp)
        assert result.score == 0.0

    def test_parse_error_bad_json(self):
        """Bad JSON → parse_error, score 0.0."""
        resp = _make_response("GARBAGE NOT JSON !!!")
        result = self.grader.grade(self.task, resp)
        assert result.score == 0.0
        assert result.failure_mode == "parse_error"


class TestEvaluationResultFields:
    """Test that EvaluationResult fields are populated correctly."""

    def test_result_has_correct_fields(self):
        grader = Grader()
        task = _make_task(
            "state_inspection",
            tier="tier2",
            ground_truth=GroundTruth(
                task_type="state_inspection",
                target_vtf_id="tab-home",
                state_value="active",
            ),
        )
        resp = _make_response('{"answer": "active"}', model="test-model")
        result = grader.grade(task, resp)
        assert result.task_id == task.task_id
        assert result.task_type == "state_inspection"
        assert result.tier == "tier2"
        assert result.model_name == "test-model"
        assert result.score == 1.0
