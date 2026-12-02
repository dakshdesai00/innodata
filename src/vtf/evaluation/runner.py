"""Async evaluation runner with concurrency control."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from vtf.config import ProjectConfig
from vtf.evaluation.models import MockVLM, get_model
from vtf.tasks.schema import EvaluationResult, SceneMetadata, Task
from vtf.validation.grader import Grader


class EvaluationRunner:
    def __init__(self, cfg: ProjectConfig, grader: Grader) -> None:
        self.cfg = cfg
        self.grader = grader

    async def _evaluate_task(
        self,
        task: Task,
        model: object,
        semaphore: asyncio.Semaphore,
        is_blind: bool,
        scenes_map: dict[str, SceneMetadata],
    ) -> EvaluationResult:
        async with semaphore:
            # Support both sync and async evaluate
            if hasattr(model, "evaluate_async"):
                response = await model.evaluate_async(task, is_blind=is_blind)
            elif hasattr(model, "evaluate"):
                fn = model.evaluate  # type: ignore[attr-defined]
                if asyncio.iscoroutinefunction(fn):
                    response = await fn(task, is_blind=is_blind)
                else:
                    response = fn(task, is_blind=is_blind)
            else:
                raise AttributeError("Model has no evaluate method")

        # Find target element bbox for click grounding
        bbox_norm = None
        if task.task_type == "click_grounding":
            scene = scenes_map.get(task.scene_id)
            if scene:
                target = next(
                    (e for e in scene.elements if e.vtf_id == task.ground_truth.target_vtf_id),
                    None,
                )
                if target:
                    bbox_norm = {
                        "nx1": target.bbox.nx1,
                        "ny1": target.bbox.ny1,
                        "nx2": target.bbox.nx2,
                        "ny2": target.bbox.ny2,
                    }

        return self.grader.grade_with_bbox(task, response, bbox_norm=bbox_norm)

    async def run(
        self,
        tasks: list[Task],
        output_dir: Path,
        scenes: list[SceneMetadata] | None = None,
    ) -> list[EvaluationResult]:
        """Runs all models + blind baseline on all tasks. Saves results.jsonl."""
        output_dir.mkdir(parents=True, exist_ok=True)
        semaphore = asyncio.Semaphore(self.cfg.eval.max_concurrent)

        scenes_map: dict[str, SceneMetadata] = {}
        if scenes:
            for s in scenes:
                scenes_map[s.scene_id] = s

        all_results: list[EvaluationResult] = []

        # Determine which models to run
        model_names = list(self.cfg.eval.models)
        if not model_names:
            model_names = ["mock-vlm"]

        for model_name in model_names:
            model = get_model(model_name, self.cfg)

            coros = [
                self._evaluate_task(task, model, semaphore, is_blind=False, scenes_map=scenes_map)
                for task in tasks
            ]
            results = await asyncio.gather(*coros, return_exceptions=True)
            for r in results:
                if isinstance(r, EvaluationResult):
                    all_results.append(r)
                elif isinstance(r, Exception):
                    print(f"[WARN] Evaluation error: {r}")

        # Blind baseline
        if self.cfg.eval.run_blind_baseline:
            blind_model = MockVLM(model_name="blind-baseline")
            coros = [
                self._evaluate_task(task, blind_model, semaphore, is_blind=True, scenes_map=scenes_map)
                for task in tasks
            ]
            results = await asyncio.gather(*coros, return_exceptions=True)
            for r in results:
                if isinstance(r, EvaluationResult):
                    all_results.append(r)
                elif isinstance(r, Exception):
                    print(f"[WARN] Blind evaluation error: {r}")

        # Save results.jsonl
        results_path = output_dir / "results.jsonl"
        with results_path.open("w") as f:
            for res in all_results:
                f.write(res.model_dump_json() + "\n")

        return all_results
