"""Pydantic schemas for Task, GroundTruth, EvaluationResult."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class BoundingBox(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float
    nx1: float
    ny1: float
    nx2: float
    ny2: float

    @property
    def center_px(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)

    @property
    def center_norm(self) -> tuple[float, float]:
        return ((self.nx1 + self.nx2) / 2, (self.ny1 + self.ny2) / 2)

    @property
    def area_px(self) -> float:
        return max(0.0, self.x2 - self.x1) * max(0.0, self.y2 - self.y1)

    def contains_norm(self, nx: float, ny: float) -> bool:
        return self.nx1 <= nx <= self.nx2 and self.ny1 <= ny <= self.ny2


class UIElement(BaseModel):
    vtf_id: str
    role: str
    label: str
    state: str
    app: str
    bbox: BoundingBox
    z_index: int = 0
    is_clickable: bool = True
    occlusion_fraction: float = 0.0
    occlusion_reason: Optional[Literal["occluded", "disabled", "out_of_viewport"]] = None


class SceneMetadata(BaseModel):
    scene_id: str
    seed: int
    tier: Literal["tier1", "tier2", "tier3"]
    theme: str
    viewport_width: int
    viewport_height: int
    screenshot_path: str
    elements: list[UIElement]
    windows: list[dict[str, Any]] = Field(default_factory=list)


class GroundTruth(BaseModel):
    task_type: Literal["click_grounding", "state_inspection", "clickability_trap", "counterfactual_swap"]
    target_vtf_id: str
    click_coords: Optional[list[float]] = None
    state_value: Optional[str] = None
    clickability: Optional[Literal["clickable", "disabled", "occluded"]] = None
    cf_scene_a_answer: Optional[str] = None
    cf_scene_b_answer: Optional[str] = None


class Task(BaseModel):
    task_id: str
    scene_id: str
    scene_b_id: Optional[str] = None
    task_type: Literal["click_grounding", "state_inspection", "clickability_trap", "counterfactual_swap"]
    tier: Literal["tier1", "tier2", "tier3"]
    prompt: str
    ground_truth: GroundTruth
    screenshot_path: str
    screenshot_b_path: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelResponse(BaseModel):
    model_name: str
    raw_response: str
    parsed_answer: Optional[Any] = None
    parse_error: Optional[str] = None
    latency_ms: float = 0.0
    is_blind: bool = False


class EvaluationResult(BaseModel):
    task_id: str
    task_type: str
    tier: str
    model_name: str
    is_blind: bool
    score: float
    response: ModelResponse
    ground_truth: GroundTruth
    failure_mode: Optional[str] = None
