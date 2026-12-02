# DeskBench Factory — Technical Report

**Track 2: Visual Task Factory | Innodata AI Hackathon**

---

## 1. Architecture Overview

DeskBench Factory is a fully synthetic desktop GUI benchmark pipeline. It generates pixel-perfect HTML/CSS desktop screenshots using Playwright (headless Chromium), extracts element metadata via DOM queries, and constructs structured evaluation tasks for VLMs.

### Key Design Decisions

**Pure HTML/CSS rendering** — No image generation models, no screenshot databases. Every pixel is deterministically generated from a random seed. This guarantees reproducibility and allows controlled manipulation of visual properties (theme, layout, state).

**Playwright for rendering** — Headless Chromium renders the HTML to a PNG screenshot and extracts bounding boxes for all `data-vtf-*` annotated elements. This gives ground-truth pixel coordinates that are always consistent with what a model sees.

**Data-vtf attribute system** — Every interactive element carries five semantic attributes:
- `data-vtf-id`: unique identifier
- `data-vtf-role`: semantic role (button, toggle, tab, file, folder, dropdown, etc.)
- `data-vtf-label`: human-readable label
- `data-vtf-state`: current state (enabled/disabled/on/off/active/selected)
- `data-vtf-app`: parent application identifier

**Normalized coordinate system (0–1000)** — Coordinates are scaled to a 0–1000 range matching common VLM benchmark conventions while avoiding floating-point precision issues.

---

## 2. Ground-Truth Verification

Ground truth is verified at three levels:

### 2.1 Pixel-Space Verification
Bounding boxes are extracted directly from Playwright's `bounding_box()` API, which reports the rendered position in the browser's coordinate system. This eliminates any discrepancy between "what we drew" and "what the model sees."

### 2.2 Integrity Validation
`IntegrityValidator.validate_scene()` checks:
- Target element exists in the scene's element list
- Target element has non-zero pixel area
- Target element is within the viewport bounds
- For state_inspection: element's `data-vtf-state` matches the ground truth state value
- For clickability_trap: element's computed `is_clickable` / `occlusion_reason` matches the expected clickability answer

### 2.3 Occlusion Verification
Occlusion is computed in pixel space by intersecting element bounding boxes with all windows that have a strictly higher z-index. Cumulative overlap from multiple windows is summed before comparing to the threshold (default 50%).

---

## 3. Difficulty Design

### Tier 1 — Clean
- 1–2 windows, light theme, no overlap
- Tests basic grounding ability
- Expected VLM accuracy: ~90% (MockVLM baseline)

### Tier 2 — Cluttered
- 3–4 windows, mixed themes (light/dark/high_contrast)
- Multiple windows with similar-looking elements (distractor labels)
- Tests attention and disambiguation

### Tier 3 — Adversarial
- 4–5 overlapping windows, dark/low_contrast themes
- Occluded elements create "trap" cases for clickability
- Confirm/cancel button positions are swapped to defeat positional priors
- Expected VLM accuracy: ~35% (MockVLM baseline reflects real degradation)

---

## 4. Task Type Design Rationale

### click_grounding
The simplest spatial task: given a label, return normalized [x, y]. Failure modes include clicking on a similarly-labeled element in a different window, or missing the correct region entirely.

### state_inspection
Tests whether the model can read visual state (toggle on/off, active tab). The challenge in higher tiers is that low-contrast themes make toggle colors nearly identical, and cluttered scenes make it hard to find the right element.

### clickability_trap
Forces the model to reason about UI accessibility, not just position. A greyed-out button at an accessible position should return "disabled," not "clickable." An occluded button should return "occluded." This measures whether the model understands UI semantics.

### counterfactual_swap
The most demanding task: two screenshots that look almost identical, with one visual change. The model must notice the change and answer differently for A vs B. This directly measures robustness to visual prior anchoring.

---

## 5. Failure Modes

| Failure Mode | Description |
|--------------|-------------|
| `wrong_location` | Click coordinates fall outside the target element's bbox |
| `wrong_state` | Model returns incorrect state/clickability answer |
| `parse_error` | Model response does not contain parseable JSON |
| `hallucination` | Model answers correctly for scene B when asked about scene A (counterfactual) |

---

## 6. MockVLM Degradation Model

The MockVLM simulates realistic VLM accuracy degradation:
- Tier 1: 90% base accuracy
- Tier 2: 65% base accuracy
- Tier 3: 35% base accuracy
- Counterfactual tasks: additional 0.70× multiplier
- Blind baseline: additional 0.40× multiplier (text-only, no image)

This calibration is based on published VLM GUI grounding benchmarks and provides a realistic signal even before API keys are configured.

---

## 7. Model Declarations

| Model | Purpose | Key |
|-------|---------|-----|
| `MockVLM` | Always available, tier-calibrated simulation | None required |
| `gpt-4o-mini` | OpenAI vision model | `OPENAI_API_KEY` |
| `gemini-2.5-flash` | Google vision model | `GEMINI_API_KEY` |
| `blind-baseline` | Text-only MockVLM, no image | None required |

All models use a structured JSON prompt template ensuring consistent parsing:
```
You are evaluating a desktop GUI screenshot. Answer ONLY with valid JSON.
Task: {task.prompt}
For click_grounding: {"answer": [x, y]}
For state_inspection: {"answer": "on"} or {"answer": "off"}
For clickability_trap: {"answer": "clickable"|"disabled"|"occluded"}
```

---

## 8. Evaluation Metrics

| Metric | Definition |
|--------|-----------|
| Overall Accuracy | Mean score across all sighted evaluations |
| By Tier | Mean score per tier (tier1/tier2/tier3) |
| By Task Type | Mean score per task type |
| Counterfactual Consistency | Mean score on counterfactual_swap tasks |
| Blind Baseline | Mean score with text-only (no image) evaluation |
| Occlusion Trap Accuracy | Mean score on clickability_trap tasks |

The gap between overall accuracy and blind baseline accuracy demonstrates that models are genuinely using the visual signal (not guessing from prompt structure alone).

---

## 9. Reproducibility

All randomness is seeded. Given the same `--seed` value:
- Window layouts are identical
- App states (toggle on/off, selected files, active tabs) are identical
- Task target elements are identical
- Screenshots are pixel-identical (assuming same Playwright version)

This allows exact reproduction of any benchmark run.
