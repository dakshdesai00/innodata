"""Compose a full desktop HTML scene from windows and theme."""

from __future__ import annotations

import random

from vtf.renderer.apps import APP_BUILDERS, BASE_CSS, WindowConfig, build_window_html
from vtf.renderer.themes import Theme, theme_css_vars


def compose_desktop(
    windows: list[WindowConfig],
    theme: Theme,
    viewport_width: int,
    viewport_height: int,
    rng: random.Random,
) -> str:
    """Returns complete self-contained HTML for the desktop scene."""

    # Build each window's HTML
    window_htmls = []
    for wc in windows:
        builder_fn, _default_title = APP_BUILDERS.get(wc.app_type, (None, wc.title))
        if builder_fn is None:
            inner = f"<div style='padding:10px;'>Unknown app: {wc.app_type}</div>"
        else:
            inner = builder_fn(rng, wc.state_overrides)
        window_htmls.append(build_window_html(wc, inner))

    windows_html = "\n".join(window_htmls)

    # Taskbar buttons
    taskbar_buttons = ""
    for wc in windows:
        taskbar_buttons += f"""
<button class="vtf-taskbar-btn"
        data-vtf-id="taskbar-{wc.app_id}"
        data-vtf-role="taskbar_button"
        data-vtf-label="{wc.title}"
        data-vtf-state="open"
        data-vtf-app="{wc.app_id}">{wc.title}</button>"""

    css_vars = theme_css_vars(theme)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width={viewport_width},initial-scale=1">
<title>DeskBench Desktop</title>
<style>
{css_vars}
{BASE_CSS}
html, body {{
    width: {viewport_width}px;
    height: {viewport_height}px;
    overflow: hidden;
}}
.vtf-desktop {{
    position: relative;
    width: {viewport_width}px;
    height: {viewport_height}px;
    background: var(--desktop-bg);
    overflow: hidden;
}}
</style>
</head>
<body>
<div class="vtf-desktop" id="desktop"
     data-vtf-id="desktop"
     data-vtf-role="desktop"
     data-vtf-label="Desktop"
     data-vtf-state="active"
     data-vtf-app="desktop">
  {windows_html}
  <div class="vtf-taskbar">
    {taskbar_buttons}
    <span class="vtf-taskbar-clock"
          data-vtf-id="taskbar-clock"
          data-vtf-role="clock"
          data-vtf-label="12:34"
          data-vtf-state="visible"
          data-vtf-app="taskbar">12:34</span>
  </div>
</div>
</body>
</html>"""
