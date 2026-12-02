"""Parses DECISIONS.md into typed Pydantic config."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class RenderConfig(BaseModel):
    seed: int = 42
    viewport_width: int = 1280
    viewport_height: int = 720
    total_tasks: int = 30
    difficulty_distribution: Literal["equal", "weighted"] = "equal"
    occlusion_threshold: float = 0.50


class AppsConfig(BaseModel):
    system_settings: bool = True
    file_manager: bool = True
    mini_browser: bool = True
    modal_dialog: bool = True
    terminal_window: bool = False


class TaskTypesConfig(BaseModel):
    click_grounding: bool = True
    state_inspection: bool = True
    clickability_trap: bool = True
    counterfactual_swap: bool = True


class EvalConfig(BaseModel):
    evaluation_mode: Literal["mock_only", "live_only", "mock_if_no_key"] = "mock_if_no_key"
    models: list[str] = Field(default_factory=lambda: ["gemini-2.5-flash", "gpt-4o-mini"])
    run_blind_baseline: bool = True
    max_concurrent: int = 4


class ReportConfig(BaseModel):
    run_mutation_tests: bool = True
    log_rejected_cases: bool = True
    generate_html_report: bool = True
    overlay_bboxes: bool = True
    generate_deck_content: bool = True


class ProjectConfig(BaseModel):
    project_name: str = "DeskBench Factory"
    track: str = "Track 2 — Visual Task Factory"
    hackathon: str = "Innodata AI Hackathon"
    render: RenderConfig = Field(default_factory=RenderConfig)
    apps: AppsConfig = Field(default_factory=AppsConfig)
    task_types: TaskTypesConfig = Field(default_factory=TaskTypesConfig)
    eval: EvalConfig = Field(default_factory=EvalConfig)
    report: ReportConfig = Field(default_factory=ReportConfig)


def _parse_bool(val: str) -> bool:
    return val.strip().lower() in ("true", "yes", "1")


def _parse_viewport(val: str) -> tuple[int, int]:
    m = re.match(r"(\d+)x(\d+)", val.strip())
    if m:
        return int(m.group(1)), int(m.group(2))
    return 1280, 720


def load_config(decisions_path: Path | None = None) -> ProjectConfig:
    """Load config from DECISIONS.md, falling back to defaults."""
    if decisions_path is None:
        candidates = [
            Path("DECISIONS.md"),
            Path(__file__).parent.parent.parent / "DECISIONS.md",
        ]
        decisions_path = next((p for p in candidates if p.exists()), None)

    if not decisions_path or not decisions_path.exists():
        return ProjectConfig()

    text = decisions_path.read_text()
    cfg = ProjectConfig()

    def _extract(pattern: str, default: str = "") -> str:
        m = re.search(pattern, text, re.IGNORECASE)
        return m.group(1).strip() if m else default

    # Project identity
    name = _extract(r"\*\*Project Name:\*\*\s*`([^`]+)`")
    if name:
        cfg.project_name = name

    # Render settings
    seed = _extract(r"\*\*Random Seed:\*\*\s*`(\d+)`")
    if seed:
        cfg.render.seed = int(seed)

    viewport = _extract(r"\*\*Viewport Resolution:\*\*\s*`([^`]+)`")
    if viewport:
        w, h = _parse_viewport(viewport)
        cfg.render.viewport_width = w
        cfg.render.viewport_height = h

    total = _extract(r"\*\*Total Sample Tasks[^:]*:\*\*\s*`(\d+)`")
    if total:
        cfg.render.total_tasks = int(total)

    dist = _extract(r"\*\*Difficulty Distribution:\*\*\s*`([^`]+)`")
    if dist:
        cfg.render.difficulty_distribution = dist  # type: ignore[assignment]

    occ = _extract(r"\*\*Occlusion Threshold:\*\*\s*`([0-9.]+)`")
    if occ:
        cfg.render.occlusion_threshold = float(occ)

    # Apps
    for app in ("system_settings", "file_manager", "mini_browser", "modal_dialog", "terminal_window"):
        m = re.search(rf"`{app}`:\s*`(true|false)`", text, re.IGNORECASE)
        if m:
            setattr(cfg.apps, app, _parse_bool(m.group(1)))

    # Task types
    for tt in ("click_grounding", "state_inspection", "clickability_trap", "counterfactual_swap"):
        m = re.search(rf"`{tt}`:\s*`(true|false)`", text, re.IGNORECASE)
        if m:
            setattr(cfg.task_types, tt, _parse_bool(m.group(1)))

    # Eval
    eval_mode = _extract(r"\*\*Evaluation Mode:\*\*\s*`([^`]+)`")
    if eval_mode:
        cfg.eval.evaluation_mode = eval_mode  # type: ignore[assignment]

    blind = re.search(r"\*\*Run Text-Only Blind Baseline:\*\*\s*`(true|false)`", text, re.IGNORECASE)
    if blind:
        cfg.eval.run_blind_baseline = _parse_bool(blind.group(1))

    conc = _extract(r"\*\*Max Concurrent API Calls:\*\*\s*`(\d+)`")
    if conc:
        cfg.eval.max_concurrent = int(conc)

    # Models
    models: list[str] = []
    for m_name in re.findall(r"-\s*`([a-zA-Z0-9._-]+)`\s*\(`[A-Z_]+`\)", text):
        models.append(m_name)
    if models:
        cfg.eval.models = models

    return cfg
