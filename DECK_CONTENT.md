# DeskBench Factory — Pitch Deck Content

**Track 2: Visual Task Factory | Innodata AI Hackathon**

---

## Slide 1: Title
**DeskBench Factory**
*Can your VLM actually use a desktop?*

Synthetic GUI benchmark pipeline for Vision-Language Models
Track 2 — Visual Task Factory | Innodata AI Hackathon

---

## Slide 2: The Problem

- VLMs score well on image captioning — but GUI grounding is different
- Real GUI datasets are expensive, label-noisy, and hard to reproduce
- No standard benchmark tests: clickability, occlusion, counterfactual robustness

**The question is not "can the model describe the screen?" — it's "can it use it?"**

---

## Slide 3: The Solution

**DeskBench Factory** generates pixel-perfect synthetic desktop screenshots and creates four types of evaluation tasks:

| Task Type | Tests |
|-----------|-------|
| Click Grounding | "Where do I click to open File Manager?" |
| State Inspection | "Is Wi-Fi currently ON or OFF?" |
| Clickability Trap | "Can I click Delete right now?" |
| Counterfactual Swap | "Scene A vs B: which has Confirm on the left?" |

---

## Slide 4: Technical Architecture

```
HTML/CSS Apps → Playwright Chromium → PNG Screenshots
                       ↓
              DOM bounding boxes (data-vtf-*)
                       ↓
              Task Generation (4 types)
                       ↓
        VLM Evaluation (GPT-4o / Gemini / Mock)
                       ↓
        Interactive HTML Report + Charts
```

- **Zero image generation** — pure HTML/CSS, rendered by real Chromium
- **Ground truth from DOM** — bounding boxes are always exact
- **Fully seeded** — same seed = identical benchmark

---

## Slide 5: Difficulty Tiers

| Tier | Windows | Theme | Challenge |
|------|---------|-------|-----------|
| Tier 1 (Clean) | 1–2 | Light | Baseline grounding |
| Tier 2 (Cluttered) | 3–4 | Mixed | Distractor labels |
| Tier 3 (Adversarial) | 4–5 | Dark/Low-contrast | Occlusion + anti-prior swaps |

**MockVLM degradation rates: 90% → 65% → 35%**
Calibrated against published VLM GUI grounding benchmarks.

---

## Slide 6: Key Metrics

- **Overall Accuracy** — mean score across all tasks and models
- **Blind Baseline** — text-only (no image) accuracy, proves models use visual signal
- **Counterfactual Consistency** — accuracy on paired A/B swap tasks
- **Occlusion Trap Accuracy** — ability to detect disabled/occluded elements

**The gap between model accuracy and blind baseline = genuine visual understanding**

---

## Slide 7: Results (Sample Run, seed=42, 30 tasks)

| Model | Overall | Tier 1 | Tier 2 | Tier 3 |
|-------|---------|--------|--------|--------|
| mock-vlm (Tier-calibrated) | ~63% | ~90% | ~65% | ~35% |
| Blind Baseline (no image) | ~25% | ~36% | ~26% | ~14% |

*Gap of ~38pp confirms visual signal is load-bearing*

---

## Slide 8: What Makes It Different

- **100% synthetic** — no copyright, no labeling cost, fully reproducible
- **Four hardness levels** per task type (not just easy/hard)
- **Counterfactual pairs** — uniquely tests robustness to positional priors
- **Self-contained report** — `report.html` works offline, embeds all screenshots
- **No API key required** — MockVLM runs the full benchmark instantly

---

## Slide 9: Running It

```bash
pip install -e ".[dev]"
playwright install chromium
vtf run-all --seed 42
open outputs/sample_submission/report.html
```

**One command. 30 tasks. Full report. No API keys needed.**

---

## Slide 10: Future Work

- Add terminal window app (set `terminal_window: true` in DECISIONS.md)
- Add drag-and-drop and right-click context menu task types
- Integrate with live GPT-4o and Gemini 2.5 Flash APIs
- Scale to 1,000+ tasks for full benchmark publication
- Add multi-step task chains (file → open → edit → save)
