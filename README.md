# DeskBench Factory

**Track 2 — Visual Task Factory | Innodata AI Hackathon**

A synthetic desktop GUI benchmark generator for evaluating Vision-Language Models (VLMs) on GUI grounding, state inspection, clickability detection, and counterfactual reasoning.

---

## Quickstart

```bash
# Install
pip install -e ".[dev]"
playwright install chromium

# Run the full pipeline in one command
vtf run-all --seed 42 --output-dir outputs/sample_submission
```

This generates 30 tasks, validates them, runs mock evaluation, and produces an interactive HTML report.

---

## Setup

1. Copy `.env.example` to `.env` and add API keys (optional — MockVLM runs without keys):
   ```bash
   cp .env.example .env
   ```

2. Install dependencies:
   ```bash
   pip install -e ".[dev]"
   playwright install chromium
   ```

---

## CLI Usage

| Command | Description |
|---------|-------------|
| `vtf generate [OUTPUT_DIR]` | Render synthetic scenes and generate task JSONL |
| `vtf validate [OUTPUT_DIR]` | Integrity-check all tasks (bbox in viewport, state matches) |
| `vtf evaluate [OUTPUT_DIR]` | Run VLM evaluation (mock or live), save results.jsonl |
| `vtf report [OUTPUT_DIR]` | Generate charts + standalone `report.html` |
| `vtf run-all` | Run all four steps in sequence |

**Options:**
- `--seed INT` — random seed (default: 42)
- `--output-dir PATH` — output directory (default: `outputs/sample_submission`)

---

## Architecture

```
src/vtf/
├── config.py               # Pydantic config, parses DECISIONS.md
├── tasks/
│   ├── schema.py           # Task, UIElement, BoundingBox, GroundTruth, EvaluationResult
│   ├── occlusion.py        # Pixel-space occlusion computation
│   └── generator.py        # Scene layout → Playwright render → task creation
├── renderer/
│   ├── themes.py           # Theme dataclass + 4 built-in themes (light/dark/high_contrast/low_contrast)
│   ├── apps.py             # HTML/CSS app builders (system_settings, file_manager, mini_browser, modal_dialog)
│   ├── desktop.py          # Full HTML desktop composer
│   └── playwright_runner.py # Headless Chrome renderer + data-vtf-* element extractor
├── validation/
│   ├── integrity.py        # Scene/task integrity validator
│   └── grader.py           # Deterministic task scorer
├── evaluation/
│   ├── models.py           # MockVLM, OpenAIAdapter, GeminiAdapter, get_model()
│   ├── runner.py           # Async evaluation runner with semaphore concurrency
│   └── metrics.py          # Metrics computation (overall, by_tier, by_task_type, etc.)
├── reporting/
│   ├── charts.py           # Matplotlib chart generation
│   └── html_viewer.py      # Standalone self-contained report.html generator
└── cli.py                  # Typer CLI (generate, validate, evaluate, report, run-all)
```

### Pipeline Flow

```
DECISIONS.md
     │
     ▼
 load_config()
     │
     ▼
TaskGenerator.generate_all()
  ├── Build WindowConfigs (tier-specific layout)
  ├── compose_desktop() → HTML string
  ├── PlaywrightRunner.render_scene() → PNG + UIElements
  ├── compute_occlusion() → update is_clickable
  └── Create tasks (click_grounding, state_inspection, clickability_trap, counterfactual_swap)
     │
     ▼
IntegrityValidator.validate_all()
     │
     ▼
EvaluationRunner.run()
  ├── MockVLM (always) / OpenAI / Gemini (if keys present)
  └── Blind baseline (text-only)
     │
     ▼
compute_metrics() → nested dict
     │
     ├── generate_charts() → PNG files
     └── generate_html_report() → standalone report.html
```

### Task Types

| Type | Description | Ground Truth |
|------|-------------|--------------|
| `click_grounding` | "Click element X" | `[nx, ny]` normalized coords (0–1000) |
| `state_inspection` | "Is toggle X on or off?" | `"on"` / `"off"` / `"active"` |
| `clickability_trap` | "Can element X be clicked?" | `"clickable"` / `"disabled"` / `"occluded"` |
| `counterfactual_swap` | Paired A/B with one visual change | Different answers for scene A vs B |

### Difficulty Tiers

| Tier | Windows | Theme | Overlap | Challenge |
|------|---------|-------|---------|-----------|
| Tier 1 | 1–2 | Light | No | Baseline |
| Tier 2 | 3–4 | Mixed | No | Clutter + distractors |
| Tier 3 | 4–5 | Dark/Low-contrast | Yes | Occlusion + anti-prior swaps |

---

## Running Tests

```bash
pytest tests/ -v
```

Tests cover:
- `test_occlusion.py` — 8 unit tests for occlusion logic
- `test_grader_mutation.py` — 20+ mutation tests for the grader
- `test_pipeline_e2e.py` — end-to-end seeded smoke test (seed=42, 6 tasks)
