# Project Decisions & Configuration Control Panel

> **HOW TO USE THIS FILE:**
> Edit any setting below whenever you want to change the project's direction, scale, models, or features.
> Then tell Claude Code: **"Read `DECISIONS.md` and update the project and outputs to match."**
>
> Anything left as `AUTO` will be chosen by Claude Code using its best engineering judgment and logged at the bottom.

---

## 1. Project Identity
- **Project Name:** `DeskBench Factory` *(change to whatever you want)*
- **Track:** `Track 2 — Visual Task Factory`
- **Target Hackathon:** `Innodata AI Hackathon`

---

## 2. Dataset & Rendering Settings
- **Random Seed:** `42`
- **Viewport Resolution:** `1280x720` *(options: `1280x720`, `1920x1080`, `1440x900`)*
- **Total Sample Tasks to Generate:** `30` *(recommended: `24`–`60` for fast demo; `100+` for full benchmark)*
- **Difficulty Distribution:** `equal` *(equal split across Tier 1 Clean, Tier 2 Cluttered, Tier 3 Adversarial)*
- **Occlusion Threshold:** `0.50` *(fraction of element area covered by a higher window to count as occluded)*

---

## 3. Enabled Synthetic Desktop Apps
*(Set to `true` or `false` to include/exclude)*
- `system_settings`: `true`
- `file_manager`: `true`
- `mini_browser`: `true`
- `modal_dialog`: `true`
- `terminal_window`: `false` *(set `true` if you want a 5th app)*

---

## 4. Enabled Task Types
- `click_grounding`: `true` *(predict `[x, y]` normalized coordinate of target UI element)*
- `state_inspection`: `true` *(read toggle ON/OFF, active tab, or focused window)*
- `clickability_trap`: `true` *(detect whether an element is `clickable`, `disabled`, or `occluded`)*
- `counterfactual_swap`: `true` *(paired A/B screenshots where one visual swap flips the answer)*

---

## 5. VLM Evaluation Settings
- **Evaluation Mode:** `mock_if_no_key` *(options: `mock_only`, `live_only`, `mock_if_no_key`)*
- **Target Models to Evaluate (when API keys exist in `.env`):**
  - `gemini-2.5-flash` (`GEMINI_API_KEY`)
  - `gpt-4o-mini` (`OPENAI_API_KEY`)
- **Run Text-Only Blind Baseline:** `true` *(proves models cannot cheat without seeing the image)*
- **Max Concurrent API Calls:** `4`

---

## 6. Validation & Reporting Options
- **Run Grader Mutation Tests:** `true`
- **Log Rejected/Fixed Render Edge Cases:** `true`
- **Generate Standalone Interactive `report.html`:** `true`
- **Overlay Bounding Boxes & Model Clicks in Viewer:** `true`
- **Generate Pitch Deck Summary Bullets (`DECK_CONTENT.md`):** `true`

---

## 7. Custom Notes / Overrides
*(Write any extra ideas or changes here in plain English — Claude Code will follow them)*
- None yet.

---

## Auto-Resolved Defaults

The following decisions were auto-resolved by Claude Code during the initial build:

- **`terminal_window` defaulted to `false`** per DECISIONS.md setting. The terminal app module is not included in the build; set to `true` and re-run to enable it.
- **Charts use `matplotlib`** (auto-resolved since the charting library was not explicitly specified). Matplotlib was selected as the most portable, dependency-light option that requires no server or browser.
- **MockVLM tier degradation rates** are set as follows to simulate realistic VLM performance decay across difficulty levels:
  - `tier1` (Clean): 90% accuracy
  - `tier2` (Cluttered): 65% accuracy
  - `tier3` (Adversarial): 35% accuracy
  - Counterfactual tasks apply an additional 0.70× noise factor on top of the tier rate.
- **Counterfactual swap strategy**: toggle flip is preferred when toggles are present in the scene; button position swap (confirm_left) is used for modal dialogs as a fallback.
- **Occlusion uses pixel-space intersection** of element bbox vs. all windows with strictly higher z-index. Cumulative overlap from multiple windows is summed before comparing to threshold.
- **Normalized coordinates use 0–1000 scale** (not 0–1) to match common VLM benchmark conventions.
- **Window z-index is derived from computed CSS z-index** of the nearest positioned ancestor, extracted via Playwright `page.evaluate`.
- **Report HTML is fully self-contained** (no CDN): all chart PNGs are base64-inlined, screenshots are base64-inlined, no external JS/CSS dependencies.
