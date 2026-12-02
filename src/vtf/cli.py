"""CLI entry points for DeskBench Factory."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

console = Console()
app = typer.Typer(name="vtf", help="DeskBench Factory — Synthetic Desktop GUI Task Factory")


def _load_config() -> object:
    from vtf.config import load_config
    return load_config()


@app.command()
def generate(
    output_dir: Path = typer.Argument(Path("outputs/sample_submission")),
    seed: int = typer.Option(42, help="Random seed"),
) -> None:
    """Generate synthetic desktop scenes and tasks."""
    cfg = _load_config()
    cfg.render.seed = seed  # type: ignore[attr-defined]

    from vtf.tasks.generator import TaskGenerator

    console.print(f"[bold cyan]Generating tasks → {output_dir}[/]")
    gen = TaskGenerator(cfg)  # type: ignore[arg-type]
    scenes, tasks = gen.generate_all(output_dir)
    console.print(f"[green]Generated {len(scenes)} scenes, {len(tasks)} tasks[/]")


@app.command()
def validate(
    output_dir: Path = typer.Argument(Path("outputs/sample_submission")),
) -> None:
    """Validate generated tasks for integrity."""
    from vtf.tasks.schema import SceneMetadata, Task
    from vtf.validation.integrity import IntegrityValidator

    tasks_path = output_dir / "tasks.jsonl"
    scenes_path = output_dir / "scenes.jsonl"

    if not tasks_path.exists():
        console.print("[red]tasks.jsonl not found. Run 'vtf generate' first.[/]")
        raise typer.Exit(1)

    tasks = [Task.model_validate_json(line) for line in tasks_path.read_text().splitlines() if line.strip()]
    scenes: list[SceneMetadata] = []
    if scenes_path.exists():
        scenes = [SceneMetadata.model_validate_json(line) for line in scenes_path.read_text().splitlines() if line.strip()]

    validator = IntegrityValidator()
    report = validator.validate_all(scenes, tasks)

    table = Table(title="Validation Results")
    table.add_column("Metric")
    table.add_column("Count")
    for k, v in report.items():
        if k != "failures":
            table.add_row(k.title(), str(v))
    console.print(table)

    if report["failures"]:
        console.print(f"[yellow]Failures:[/]")
        for f in report["failures"][:10]:
            console.print(f"  - {f['task_id']}: {f['reason']}")


@app.command()
def evaluate(
    output_dir: Path = typer.Argument(Path("outputs/sample_submission")),
) -> None:
    """Evaluate tasks using configured VLM models."""
    from vtf.evaluation.runner import EvaluationRunner
    from vtf.tasks.schema import SceneMetadata, Task
    from vtf.validation.grader import Grader

    cfg = _load_config()

    tasks_path = output_dir / "tasks.jsonl"
    scenes_path = output_dir / "scenes.jsonl"

    if not tasks_path.exists():
        console.print("[red]tasks.jsonl not found. Run 'vtf generate' first.[/]")
        raise typer.Exit(1)

    tasks = [Task.model_validate_json(line) for line in tasks_path.read_text().splitlines() if line.strip()]
    scenes: list[SceneMetadata] = []
    if scenes_path.exists():
        scenes = [SceneMetadata.model_validate_json(line) for line in scenes_path.read_text().splitlines() if line.strip()]

    console.print(f"[cyan]Evaluating {len(tasks)} tasks...[/]")

    grader = Grader()
    runner = EvaluationRunner(cfg, grader)  # type: ignore[arg-type]

    results = asyncio.run(runner.run(tasks, output_dir, scenes=scenes))
    console.print(f"[green]Evaluation complete: {len(results)} results saved to {output_dir}/results.jsonl[/]")

    # Print quick summary
    from vtf.evaluation.metrics import compute_metrics
    metrics = compute_metrics(results)
    for model, m in metrics.items():
        if model.startswith("_"):
            continue
        console.print(f"  {model}: overall={m['overall']:.1%}")


@app.command()
def report(
    output_dir: Path = typer.Argument(Path("outputs/sample_submission")),
) -> None:
    """Generate HTML report and charts from evaluation results."""
    from vtf.evaluation.metrics import compute_metrics
    from vtf.reporting.charts import generate_charts
    from vtf.reporting.html_viewer import generate_html_report
    from vtf.tasks.schema import EvaluationResult, Task

    tasks_path = output_dir / "tasks.jsonl"
    results_path = output_dir / "results.jsonl"

    if not tasks_path.exists():
        console.print("[red]tasks.jsonl not found.[/]")
        raise typer.Exit(1)
    if not results_path.exists():
        console.print("[red]results.jsonl not found. Run 'vtf evaluate' first.[/]")
        raise typer.Exit(1)

    tasks = [Task.model_validate_json(line) for line in tasks_path.read_text().splitlines() if line.strip()]
    results = [EvaluationResult.model_validate_json(line) for line in results_path.read_text().splitlines() if line.strip()]

    metrics = compute_metrics(results)

    # Charts
    charts_dir = output_dir / "charts"
    chart_paths = generate_charts(metrics, charts_dir)
    console.print(f"[cyan]Generated {len(chart_paths)} charts in {charts_dir}[/]")

    # HTML report
    report_path = output_dir / "report.html"
    generate_html_report(tasks, results, metrics, chart_paths, report_path)
    console.print(f"[green]Report saved: {report_path}[/]")


@app.command("run-all")
def run_all(
    output_dir: Path = typer.Option(Path("outputs/sample_submission"), help="Output directory"),
    seed: int = typer.Option(42, help="Random seed"),
) -> None:
    """Run the full pipeline: generate → validate → evaluate → report."""
    console.rule("[bold cyan]DeskBench Factory — Full Pipeline[/]")

    # 1. Generate
    console.print("\n[bold]Step 1/4: Generating scenes and tasks...[/]")
    cfg = _load_config()
    cfg.render.seed = seed  # type: ignore[attr-defined]

    from vtf.tasks.generator import TaskGenerator

    gen = TaskGenerator(cfg)  # type: ignore[arg-type]
    scenes, tasks = gen.generate_all(output_dir)
    console.print(f"  [green]✓ {len(scenes)} scenes, {len(tasks)} tasks[/]")

    # 2. Validate
    console.print("\n[bold]Step 2/4: Validating tasks...[/]")
    from vtf.tasks.schema import SceneMetadata, Task as TaskModel
    from vtf.validation.integrity import IntegrityValidator

    validator = IntegrityValidator()
    val_report = validator.validate_all(scenes, tasks)
    console.print(f"  [green]✓ passed={val_report['passed']}, failed={val_report['failed']}, fixed={val_report['fixed']}[/]")

    # 3. Evaluate
    console.print("\n[bold]Step 3/4: Running evaluation...[/]")
    from vtf.evaluation.runner import EvaluationRunner
    from vtf.validation.grader import Grader

    grader = Grader()
    runner = EvaluationRunner(cfg, grader)  # type: ignore[arg-type]
    results = asyncio.run(runner.run(tasks, output_dir, scenes=scenes))
    console.print(f"  [green]✓ {len(results)} evaluation results[/]")

    # 4. Report
    console.print("\n[bold]Step 4/4: Generating report...[/]")
    from vtf.evaluation.metrics import compute_metrics
    from vtf.reporting.charts import generate_charts
    from vtf.reporting.html_viewer import generate_html_report

    metrics = compute_metrics(results)
    charts_dir = output_dir / "charts"
    chart_paths = generate_charts(metrics, charts_dir)
    report_path = output_dir / "report.html"
    generate_html_report(tasks, results, metrics, chart_paths, report_path)

    console.rule("[bold green]Pipeline complete![/]")
    console.print(f"\n  Output directory: {output_dir.resolve()}")
    console.print(f"  Tasks: {output_dir}/tasks.jsonl")
    console.print(f"  Results: {output_dir}/results.jsonl")
    console.print(f"  Report: {report_path}")

    # Print final metrics summary
    console.print("\n[bold]Metrics Summary:[/]")
    for model, m in metrics.items():
        if model.startswith("_"):
            continue
        # Skip models where all results are blind (they appear via _blind_baseline)
        if m["total_tasks"] == 0:
            continue
        console.print(
            f"  {model:30s} overall={m['overall']:.1%}  "
            f"tier1={m['by_tier'].get('tier1', 0):.0%}  "
            f"tier2={m['by_tier'].get('tier2', 0):.0%}  "
            f"tier3={m['by_tier'].get('tier3', 0):.0%}"
        )
    if "_blind_baseline" in metrics:
        b = metrics["_blind_baseline"]
        console.print(f"  {'blind-baseline':30s} overall={b['overall']:.1%}")
