"""Generate a standalone self-contained HTML evaluation report."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from vtf.tasks.schema import EvaluationResult, Task


def _b64_image(path: Path | str | None) -> str:
    """Return a base64 data URI for a PNG image, or empty string on error."""
    if not path:
        return ""
    try:
        p = Path(path)
        if not p.exists():
            return ""
        data = p.read_bytes()
        b64 = base64.b64encode(data).decode()
        return f"data:image/png;base64,{b64}"
    except Exception:
        return ""


def _safe_json(obj: Any) -> str:
    try:
        return json.dumps(obj)
    except Exception:
        return "null"


def generate_html_report(
    tasks: list[Task],
    results: list[EvaluationResult],
    metrics: dict,
    chart_paths: list[Path],
    output_path: Path,
) -> None:
    """Generates standalone self-contained report.html."""

    # Build lookups
    task_map: dict[str, Task] = {t.task_id: t for t in tasks}
    results_by_task: dict[str, list[EvaluationResult]] = {}
    for r in results:
        results_by_task.setdefault(r.task_id, []).append(r)

    # Compute KPI values
    model_names = [k for k in metrics if not k.startswith("_")]
    all_sighted = [r for r in results if not r.is_blind]
    all_blind = [r for r in results if r.is_blind]

    overall_acc = sum(r.score for r in all_sighted) / max(1, len(all_sighted))
    blind_acc = sum(r.score for r in all_blind) / max(1, len(all_blind))
    cf_res = [r for r in all_sighted if r.task_type == "counterfactual_swap"]
    cf_acc = sum(r.score for r in cf_res) / max(1, len(cf_res))
    trap_res = [r for r in all_sighted if r.task_type == "clickability_trap"]
    trap_acc = sum(r.score for r in trap_res) / max(1, len(trap_res))

    # Encode charts as base64
    chart_imgs = []
    for cp in chart_paths:
        b64 = _b64_image(cp)
        if b64:
            chart_imgs.append((cp.stem, b64))

    # Build task cards JSON for JS
    task_cards = []
    for task in tasks:
        task_results = results_by_task.get(task.task_id, [])
        cards_for_task = []
        for res in task_results:
            cards_for_task.append({
                "model": res.model_name,
                "score": res.score,
                "is_blind": res.is_blind,
                "failure_mode": res.failure_mode,
                "raw_response": res.response.raw_response[:200],
            })

        # Ground truth bbox for overlay
        gt = task.ground_truth
        bbox_norm = None
        if task.task_type == "click_grounding" and gt.click_coords:
            # We need the bbox from the task metadata - use click_coords as center
            # Approximate a 50x50 normalized box around the center
            cx, cy = gt.click_coords
            bbox_norm = {"nx1": cx - 25, "ny1": cy - 25, "nx2": cx + 25, "ny2": cy + 25}

        task_cards.append({
            "task_id": task.task_id,
            "scene_id": task.scene_id,
            "task_type": task.task_type,
            "tier": task.tier,
            "prompt": task.prompt,
            "ground_truth": gt.model_dump(),
            "screenshot_b64": _b64_image(task.screenshot_path),
            "bbox_norm": bbox_norm,
            "results": cards_for_task,
            "pass_count": sum(1 for c in cards_for_task if c["score"] >= 1.0),
            "total_evals": len(cards_for_task),
        })

    tasks_json = _safe_json(task_cards)

    # Metrics JSON for display
    metrics_json = _safe_json(metrics)

    chart_divs = ""
    for name, b64 in chart_imgs:
        title = name.replace("chart_", "").replace("_", " ").title()
        chart_divs += f'<div class="chart-box"><h3>{title}</h3><img src="{b64}" alt="{title}" style="max-width:100%;"></div>\n'

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DeskBench Factory — Evaluation Report</title>
<style>
*{{ box-sizing:border-box; margin:0; padding:0; }}
body{{ font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; font-size:14px; background:#F5F5F5; color:#212121; }}
.header{{ background:#1976D2; color:#fff; padding:16px 24px; }}
.header h1{{ font-size:22px; font-weight:700; }}
.header p{{ font-size:13px; opacity:0.85; margin-top:4px; }}
.container{{ max-width:1400px; margin:0 auto; padding:20px 16px; }}

/* KPI cards */
.kpi-row{{ display:flex; gap:12px; flex-wrap:wrap; margin-bottom:24px; }}
.kpi-card{{ flex:1; min-width:160px; background:#fff; border-radius:8px; padding:14px 16px;
           box-shadow:0 1px 4px rgba(0,0,0,0.1); text-align:center; }}
.kpi-value{{ font-size:28px; font-weight:800; color:#1976D2; }}
.kpi-label{{ font-size:11px; color:#757575; margin-top:4px; text-transform:uppercase; letter-spacing:.05em; }}

/* Charts */
.charts-section{{ display:flex; gap:16px; flex-wrap:wrap; margin-bottom:24px; }}
.chart-box{{ background:#fff; border-radius:8px; padding:14px 16px; box-shadow:0 1px 4px rgba(0,0,0,0.1); flex:1; min-width:280px; }}
.chart-box h3{{ font-size:13px; font-weight:600; color:#424242; margin-bottom:8px; }}

/* Filters */
.filter-row{{ display:flex; gap:10px; flex-wrap:wrap; margin-bottom:16px; align-items:center; }}
.filter-row select{{ padding:5px 10px; border:1px solid #BDBDBD; border-radius:4px; background:#fff; font-size:12px; }}
.filter-row label{{ font-size:12px; color:#616161; }}

/* Task gallery */
.task-card{{ background:#fff; border-radius:8px; margin-bottom:14px; box-shadow:0 1px 4px rgba(0,0,0,0.1); overflow:hidden; }}
.task-card-header{{ display:flex; align-items:center; gap:10px; padding:10px 14px; background:#FAFAFA; border-bottom:1px solid #EEEEEE; }}
.task-card-header .badge{{ padding:2px 8px; border-radius:10px; font-size:11px; font-weight:700; }}
.badge-tier1{{ background:#E8F5E9; color:#2E7D32; }}
.badge-tier2{{ background:#FFF3E0; color:#E65100; }}
.badge-tier3{{ background:#FCE4EC; color:#C62828; }}
.badge-pass{{ background:#E8F5E9; color:#2E7D32; }}
.badge-fail{{ background:#FCE4EC; color:#C62828; }}
.task-card-body{{ display:flex; gap:0; }}
.task-screenshot{{ position:relative; flex-shrink:0; }}
.task-screenshot img{{ display:block; max-width:320px; max-height:220px; object-fit:contain; }}
.task-screenshot canvas{{ position:absolute; top:0; left:0; }}
.task-info{{ padding:12px 14px; flex:1; overflow:hidden; }}
.task-info h4{{ font-size:12px; font-weight:700; color:#1976D2; margin-bottom:6px; }}
.task-info .prompt{{ font-size:12px; color:#424242; margin-bottom:8px; background:#F5F5F5; border-radius:4px; padding:6px 8px; }}
.task-info .gt{{ font-size:11px; color:#616161; margin-bottom:8px; }}
.model-results{{ display:flex; flex-wrap:wrap; gap:6px; }}
.model-result{{ font-size:11px; border:1px solid #EEEEEE; border-radius:4px; padding:3px 8px; background:#FAFAFA; }}
.model-result .score-1{{ color:#2E7D32; font-weight:700; }}
.model-result .score-0{{ color:#C62828; font-weight:700; }}

/* Pagination */
.pagination{{ display:flex; gap:6px; justify-content:center; margin-top:16px; align-items:center; }}
.pagination button{{ padding:4px 10px; border:1px solid #BDBDBD; border-radius:4px; background:#fff; cursor:pointer; font-size:12px; }}
.pagination button:disabled{{ opacity:0.4; cursor:default; }}
.pagination span{{ font-size:12px; color:#616161; }}

/* Section title */
.section-title{{ font-size:16px; font-weight:700; color:#212121; margin:0 0 12px 0; }}

/* Metrics table */
.metrics-table{{ width:100%; border-collapse:collapse; font-size:12px; margin-bottom:24px; background:#fff; border-radius:8px; overflow:hidden; box-shadow:0 1px 4px rgba(0,0,0,0.1); }}
.metrics-table th{{ background:#1976D2; color:#fff; padding:8px 12px; text-align:left; font-weight:600; }}
.metrics-table td{{ padding:7px 12px; border-bottom:1px solid #EEEEEE; }}
.metrics-table tr:last-child td{{ border-bottom:none; }}
.metrics-table tr:hover td{{ background:#F5F5F5; }}

</style>
</head>
<body>
<div class="header">
  <h1>DeskBench Factory — Evaluation Report</h1>
  <p>Synthetic Desktop GUI Benchmark | Visual Task Factory</p>
</div>
<div class="container">

  <!-- KPI Cards -->
  <div class="kpi-row">
    <div class="kpi-card">
      <div class="kpi-value">{overall_acc:.0%}</div>
      <div class="kpi-label">Overall Accuracy</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-value">{blind_acc:.0%}</div>
      <div class="kpi-label">Blind Baseline</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-value">{cf_acc:.0%}</div>
      <div class="kpi-label">Counterfactual Consistency</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-value">{trap_acc:.0%}</div>
      <div class="kpi-label">Occlusion Trap Accuracy</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-value">{len(tasks)}</div>
      <div class="kpi-label">Total Tasks</div>
    </div>
  </div>

  <!-- Charts -->
  <h2 class="section-title">Performance Charts</h2>
  <div class="charts-section">{chart_divs}</div>

  <!-- Metrics Table -->
  <h2 class="section-title">Metrics by Model</h2>
  <table class="metrics-table" id="metrics-table">
    <thead>
      <tr>
        <th>Model</th>
        <th>Overall</th>
        <th>Tier 1</th>
        <th>Tier 2</th>
        <th>Tier 3</th>
        <th>Click Grounding</th>
        <th>State Inspection</th>
        <th>Click Trap</th>
        <th>CF Swap</th>
        <th>Blind Baseline</th>
      </tr>
    </thead>
    <tbody id="metrics-body"></tbody>
  </table>

  <!-- Task Gallery -->
  <h2 class="section-title">Task Gallery</h2>
  <div class="filter-row">
    <label>Model: <select id="filter-model"><option value="">All</option></select></label>
    <label>Tier: <select id="filter-tier">
      <option value="">All</option>
      <option value="tier1">Tier 1</option>
      <option value="tier2">Tier 2</option>
      <option value="tier3">Tier 3</option>
    </select></label>
    <label>Task Type: <select id="filter-type">
      <option value="">All</option>
      <option value="click_grounding">Click Grounding</option>
      <option value="state_inspection">State Inspection</option>
      <option value="clickability_trap">Clickability Trap</option>
      <option value="counterfactual_swap">Counterfactual Swap</option>
    </select></label>
    <label>Result: <select id="filter-result">
      <option value="">All</option>
      <option value="pass">Pass</option>
      <option value="fail">Fail</option>
    </select></label>
    <label>Show: <select id="filter-page-size">
      <option value="10">10</option>
      <option value="25">25</option>
      <option value="50">50</option>
    </select> per page</label>
  </div>
  <div id="gallery"></div>
  <div class="pagination" id="pagination"></div>
</div>

<script>
const TASKS = {tasks_json};
const METRICS = {metrics_json};

// Populate metrics table
(function() {{
  const tbody = document.getElementById('metrics-body');
  if (!tbody) return;
  for (const [model, m] of Object.entries(METRICS)) {{
    if (model.startsWith('_')) continue;
    const r = document.createElement('tr');
    const bt = m.by_tier || {{}};
    const btt = m.by_task_type || {{}};
    r.innerHTML = `
      <td><b>${{model}}</b></td>
      <td>${{(m.overall*100).toFixed(1)}}%</td>
      <td>${{((bt.tier1||0)*100).toFixed(1)}}%</td>
      <td>${{((bt.tier2||0)*100).toFixed(1)}}%</td>
      <td>${{((bt.tier3||0)*100).toFixed(1)}}%</td>
      <td>${{((btt.click_grounding||0)*100).toFixed(1)}}%</td>
      <td>${{((btt.state_inspection||0)*100).toFixed(1)}}%</td>
      <td>${{((btt.clickability_trap||0)*100).toFixed(1)}}%</td>
      <td>${{((btt.counterfactual_swap||0)*100).toFixed(1)}}%</td>
      <td>${{(m.blind_baseline*100).toFixed(1)}}%</td>
    `;
    tbody.appendChild(r);
  }}
}})();

// Populate model filter
(function() {{
  const sel = document.getElementById('filter-model');
  const models = new Set();
  TASKS.forEach(t => t.results.forEach(r => models.add(r.model)));
  models.forEach(m => {{
    const opt = document.createElement('option');
    opt.value = m; opt.textContent = m;
    sel.appendChild(opt);
  }});
}})();

// Gallery
let currentPage = 0;

function getFiltered() {{
  const model = document.getElementById('filter-model').value;
  const tier = document.getElementById('filter-tier').value;
  const type = document.getElementById('filter-type').value;
  const result = document.getElementById('filter-result').value;
  return TASKS.filter(t => {{
    if (tier && t.tier !== tier) return false;
    if (type && t.task_type !== type) return false;
    if (model) {{
      const mr = t.results.filter(r => r.model === model);
      if (mr.length === 0) return false;
    }}
    if (result === 'pass') {{
      const mr = model ? t.results.filter(r => r.model === model) : t.results;
      if (!mr.some(r => r.score >= 1.0)) return false;
    }}
    if (result === 'fail') {{
      const mr = model ? t.results.filter(r => r.model === model) : t.results;
      if (!mr.some(r => r.score < 1.0)) return false;
    }}
    return true;
  }});
}}

function renderGallery() {{
  const filtered = getFiltered();
  const pageSize = parseInt(document.getElementById('filter-page-size').value) || 10;
  const totalPages = Math.ceil(filtered.length / pageSize) || 1;
  if (currentPage >= totalPages) currentPage = totalPages - 1;
  const slice = filtered.slice(currentPage * pageSize, (currentPage + 1) * pageSize);

  const gallery = document.getElementById('gallery');
  gallery.innerHTML = '';

  slice.forEach(t => {{
    const allPass = t.results.length > 0 && t.results.every(r => r.score >= 1.0);
    const hasPass = t.results.some(r => r.score >= 1.0);
    const tierBadge = `badge-${{t.tier}}`;

    const resultsHtml = t.results.map(r => {{
      const cls = r.score >= 1.0 ? 'score-1' : 'score-0';
      return `<span class="model-result"><b>${{r.model}}</b>: <span class="${{cls}}">${{r.score >= 1.0 ? 'PASS' : 'FAIL'}}</span>${{r.failure_mode ? ' ('+r.failure_mode+')' : ''}}</span>`;
    }}).join('');

    const gt = t.ground_truth;
    const gtStr = gt.click_coords ? `Click: [${{gt.click_coords.join(', ')}}]` :
                  gt.state_value ? `State: ${{gt.state_value}}` :
                  gt.clickability ? `Clickability: ${{gt.clickability}}` :
                  gt.cf_scene_a_answer ? `Scenario A: ${{gt.cf_scene_a_answer}}` : 'N/A';

    const imgHtml = t.screenshot_b64
      ? `<img src="${{t.screenshot_b64}}" alt="screenshot" style="max-width:280px;max-height:200px;display:block;">`
      : '<div style="width:280px;height:160px;background:#E0E0E0;display:flex;align-items:center;justify-content:center;font-size:11px;color:#9E9E9E;">No screenshot</div>';

    const passFailBadge = allPass ? '<span class="badge badge-pass">ALL PASS</span>' :
                          hasPass ? '<span class="badge badge-pass">PARTIAL</span>' :
                          '<span class="badge badge-fail">FAIL</span>';

    gallery.innerHTML += `
<div class="task-card" data-tier="${{t.tier}}" data-type="${{t.task_type}}">
  <div class="task-card-header">
    <span class="badge ${{tierBadge}}">${{t.tier.toUpperCase()}}</span>
    <span style="font-size:11px;font-weight:600;color:#424242;">${{t.task_type.replace(/_/g,' ')}}</span>
    <span style="font-size:11px;color:#9E9E9E;flex:1;">#${{t.task_id}}</span>
    ${{passFailBadge}}
  </div>
  <div class="task-card-body">
    <div class="task-screenshot">${{imgHtml}}</div>
    <div class="task-info">
      <h4>Prompt</h4>
      <div class="prompt">${{t.prompt}}</div>
      <div class="gt"><b>Ground Truth:</b> ${{gtStr}}</div>
      <div class="model-results">${{resultsHtml}}</div>
    </div>
  </div>
</div>`;
  }});

  // Pagination
  const pag = document.getElementById('pagination');
  pag.innerHTML = `
    <button onclick="gotoPage(0)" ${{currentPage===0?'disabled':''}}>«</button>
    <button onclick="gotoPage(${{currentPage-1}})" ${{currentPage===0?'disabled':''}}>‹</button>
    <span>Page ${{currentPage+1}} / ${{totalPages}} (${{filtered.length}} tasks)</span>
    <button onclick="gotoPage(${{currentPage+1}})" ${{currentPage>=totalPages-1?'disabled':''}}>›</button>
    <button onclick="gotoPage(${{totalPages-1}})" ${{currentPage>=totalPages-1?'disabled':''}}>»</button>
  `;
}}

function gotoPage(p) {{
  currentPage = p;
  renderGallery();
}}

function resetPage() {{
  currentPage = 0;
  renderGallery();
}}

document.getElementById('filter-model').addEventListener('change', resetPage);
document.getElementById('filter-tier').addEventListener('change', resetPage);
document.getElementById('filter-type').addEventListener('change', resetPage);
document.getElementById('filter-result').addEventListener('change', resetPage);
document.getElementById('filter-page-size').addEventListener('change', resetPage);

renderGallery();
</script>
</body>
</html>"""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
