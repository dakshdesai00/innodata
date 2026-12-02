"""End-to-end seeded smoke test for the full pipeline."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def tmp_output(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("e2e_output")


@pytest.fixture(scope="module")
def cfg():
    from vtf.config import ProjectConfig, RenderConfig, TaskTypesConfig, EvalConfig, AppsConfig

    c = ProjectConfig(
        render=RenderConfig(
            seed=42,
            total_tasks=6,
            viewport_width=1280,
            viewport_height=720,
        ),
        apps=AppsConfig(
            system_settings=True,
            file_manager=True,
            mini_browser=True,
            modal_dialog=True,
            terminal_window=False,
        ),
        task_types=TaskTypesConfig(
            click_grounding=True,
            state_inspection=True,
            clickability_trap=True,
            counterfactual_swap=False,  # skip CF to speed up E2E
        ),
        eval=EvalConfig(
            evaluation_mode="mock_only",
            models=["mock-vlm"],
            run_blind_baseline=True,
            max_concurrent=4,
        ),
    )
    return c


@pytest.fixture(scope="module")
def generated(cfg, tmp_output):
    """Generate 6 tasks (2 per tier) and return (scenes, tasks)."""
    from vtf.tasks.generator import TaskGenerator
    gen = TaskGenerator(cfg)
    scenes, tasks = gen.generate_all(tmp_output)
    return scenes, tasks


class TestGeneration:
    def test_tasks_jsonl_exists(self, generated, tmp_output):
        tasks_path = tmp_output / "tasks.jsonl"
        assert tasks_path.exists(), "tasks.jsonl must be created"

    def test_scenes_jsonl_exists(self, generated, tmp_output):
        scenes_path = tmp_output / "scenes.jsonl"
        assert scenes_path.exists(), "scenes.jsonl must be created"

    def test_generates_nonzero_tasks(self, generated):
        scenes, tasks = generated
        assert len(tasks) > 0, "Should generate at least one task"

    def test_generates_all_tiers(self, generated):
        scenes, tasks = generated
        tiers = {t.tier for t in tasks}
        assert "tier1" in tiers, "Should have tier1 tasks"
        assert "tier2" in tiers, "Should have tier2 tasks"
        assert "tier3" in tiers, "Should have tier3 tasks"

    def test_screenshots_exist(self, generated):
        scenes, tasks = generated
        for task in tasks[:3]:  # check first 3
            p = Path(task.screenshot_path)
            assert p.exists(), f"Screenshot {task.screenshot_path} must exist"

    def test_tasks_have_valid_types(self, generated):
        scenes, tasks = generated
        valid_types = {"click_grounding", "state_inspection", "clickability_trap", "counterfactual_swap"}
        for task in tasks:
            assert task.task_type in valid_types

    def test_tasks_jsonl_parseable(self, generated, tmp_output):
        from vtf.tasks.schema import Task
        tasks_path = tmp_output / "tasks.jsonl"
        lines = tasks_path.read_text().splitlines()
        assert len(lines) > 0
        for line in lines:
            if line.strip():
                t = Task.model_validate_json(line)
                assert t.task_id


class TestValidation:
    def test_validation_runs(self, generated, tmp_output):
        from vtf.validation.integrity import IntegrityValidator
        scenes, tasks = generated
        validator = IntegrityValidator()
        report = validator.validate_all(scenes, tasks)
        assert "passed" in report
        assert "failed" in report
        assert report["total"] == len(tasks)

    def test_validation_passes_majority(self, generated, tmp_output):
        from vtf.validation.integrity import IntegrityValidator
        scenes, tasks = generated
        validator = IntegrityValidator()
        report = validator.validate_all(scenes, tasks)
        # At least 50% should pass validation
        total = report["total"]
        ok = report["passed"] + report["fixed"]
        if total > 0:
            assert ok / total >= 0.5, f"Too many validation failures: {report}"


class TestEvaluation:
    @pytest.fixture(scope="class")
    def eval_results(self, cfg, generated, tmp_output):
        from vtf.evaluation.runner import EvaluationRunner
        from vtf.tasks.schema import SceneMetadata
        from vtf.validation.grader import Grader

        scenes, tasks = generated
        grader = Grader()
        runner = EvaluationRunner(cfg, grader)

        results = asyncio.run(runner.run(tasks, tmp_output, scenes=scenes))
        return results

    def test_all_mock_results_have_scores(self, eval_results):
        """All mock evaluation results must have a score (0.0 or 1.0)."""
        assert len(eval_results) > 0, "Should have at least one result"
        for r in eval_results:
            assert isinstance(r.score, float), f"Score must be float, got {type(r.score)}"
            assert 0.0 <= r.score <= 1.0, f"Score must be in [0,1], got {r.score}"

    def test_results_jsonl_exists(self, eval_results, tmp_output):
        results_path = tmp_output / "results.jsonl"
        assert results_path.exists(), "results.jsonl must be created"

    def test_results_jsonl_parseable(self, eval_results, tmp_output):
        from vtf.tasks.schema import EvaluationResult
        results_path = tmp_output / "results.jsonl"
        lines = results_path.read_text().splitlines()
        assert len(lines) > 0
        for line in lines:
            if line.strip():
                r = EvaluationResult.model_validate_json(line)
                assert r.task_id

    def test_blind_baseline_results_exist(self, eval_results):
        """Blind baseline results should be present."""
        blind = [r for r in eval_results if r.is_blind]
        assert len(blind) > 0, "Should have blind baseline results"

    def test_mock_model_results_exist(self, eval_results):
        """Mock VLM results should be present."""
        sighted = [r for r in eval_results if not r.is_blind]
        assert len(sighted) > 0, "Should have sighted model results"


class TestReport:
    def test_report_html_created(self, cfg, generated, tmp_output):
        """report.html must exist after running the report step."""
        from vtf.evaluation.metrics import compute_metrics
        from vtf.evaluation.runner import EvaluationRunner
        from vtf.reporting.charts import generate_charts
        from vtf.reporting.html_viewer import generate_html_report
        from vtf.tasks.schema import EvaluationResult
        from vtf.validation.grader import Grader

        scenes, tasks = generated

        # Load or reuse results
        results_path = tmp_output / "results.jsonl"
        if results_path.exists():
            results = [
                EvaluationResult.model_validate_json(line)
                for line in results_path.read_text().splitlines()
                if line.strip()
            ]
        else:
            grader = Grader()
            runner = EvaluationRunner(cfg, grader)
            results = asyncio.run(runner.run(tasks, tmp_output, scenes=scenes))

        metrics = compute_metrics(results)
        charts_dir = tmp_output / "charts"
        chart_paths = generate_charts(metrics, charts_dir)
        report_path = tmp_output / "report.html"
        generate_html_report(tasks, results, metrics, chart_paths, report_path)

        assert report_path.exists(), "report.html must be created"
        content = report_path.read_text()
        assert "DeskBench" in content, "Report must contain project name"
        assert len(content) > 1000, "Report must have substantial content"
