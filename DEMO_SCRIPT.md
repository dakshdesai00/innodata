# DeskBench Factory — Demo Script (2–3 min)

---

## Setup (before recording)
```bash
cd visual-task-factory
source .venv/bin/activate   # or your venv
```

---

## 0:00 — Hook (15 sec)

> "VLMs can describe what they see — but can they actually use a GUI? Click the right button, read the right toggle, notice when something is disabled? DeskBench Factory builds a fully synthetic benchmark to find out."

---

## 0:15 — Single-command demo (30 sec)

```bash
vtf run-all --seed 42 --output-dir outputs/sample_submission
```

> "One command. It generates 30 synthetic desktop screenshots, extracts ground-truth element locations from the DOM, creates four types of tasks, runs evaluation with MockVLM, and produces a full interactive report."

*Watch the terminal output show: scenes generated → validation passed → evaluation complete → report saved*

---

## 0:45 — Open the report (45 sec)

```bash
open outputs/sample_submission/report.html
```

> "The report is 100% self-contained — no CDN, no server. It embeds every screenshot as base64."

Point to:
1. **KPI cards** — Overall accuracy, blind baseline, counterfactual consistency
2. **Tier chart** — Notice the accuracy drops from Tier 1 to Tier 3
3. **Task type chart** — Counterfactual swap is hardest

> "The blind baseline is text-only — no image. The gap between baseline and model accuracy proves the model is genuinely using the visual signal."

---

## 1:30 — Task gallery (30 sec)

Filter to: `Tier 3` + `clickability_trap`

> "Here's a Tier 3 clickability trap. The Delete button is greyed out — disabled. A naive model just tries to click it. DeskBench catches that."

Filter to: `counterfactual_swap`

> "And here's a counterfactual pair. Scene A has the confirm button on the left, scene B on the right. Same question, different answer. We test whether the model notices."

---

## 2:00 — Architecture (20 sec)

```
HTML/CSS apps → Playwright → PNG + DOM bboxes → Tasks → MockVLM/GPT-4o/Gemini → Report
```

> "No image generation. No labels databases. Pure synthetic HTML, rendered by real Chromium, so bounding boxes are always exact."

---

## 2:20 — Closing (10 sec)

> "Fully reproducible by seed. Plug in your OpenAI or Gemini key to run on real models. The MockVLM gives you realistic results without any API cost — ready to benchmark any VLM on GUI grounding."

---

## Commands cheat sheet
```bash
# Individual steps
vtf generate outputs/sample_submission --seed 42
vtf validate outputs/sample_submission
vtf evaluate outputs/sample_submission
vtf report   outputs/sample_submission

# Full pipeline
vtf run-all --seed 42

# Tests
pytest tests/ -v
```
