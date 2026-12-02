"""Modular HTML/CSS synthetic desktop application builders."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

# ---------------------------------------------------------------------------
# BASE CSS
# ---------------------------------------------------------------------------

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; font-size: var(--font-size-base, 13px); background: var(--desktop-bg, #E8EAF6); overflow: hidden; }

/* Window chrome */
.vtf-window { position: absolute; background: var(--window-bg); border: 1px solid var(--window-border); border-radius: 6px; display: flex; flex-direction: column; box-shadow: 0 4px 16px rgba(0,0,0,0.25); }
.vtf-window-header { display: flex; align-items: center; padding: 6px 10px; background: var(--window-header-bg); border-bottom: 1px solid var(--window-border); border-radius: 6px 6px 0 0; gap: 6px; cursor: default; user-select: none; }
.vtf-window-title { flex: 1; color: var(--window-header-text); font-size: 12px; font-weight: 600; }
.vtf-wbtn { width: 12px; height: 12px; border-radius: 50%; border: none; cursor: pointer; flex-shrink: 0; }
.vtf-wbtn-close  { background: #FF5F57; }
.vtf-wbtn-min    { background: #FEBC2E; }
.vtf-wbtn-max    { background: #28C840; }
.vtf-window-body { flex: 1; overflow: hidden; padding: 10px; color: var(--text-primary); }

/* Toolbar */
.vtf-toolbar { display: flex; align-items: center; gap: 6px; padding: 6px 8px; background: var(--window-header-bg); border-bottom: 1px solid var(--window-border); }
.vtf-toolbar-sep { width: 1px; height: 18px; background: var(--window-border); margin: 0 2px; }

/* Buttons */
.vtf-btn { display: inline-flex; align-items: center; gap: 4px; padding: 4px 10px; border: 1px solid var(--window-border); border-radius: 4px; background: var(--button-bg); color: var(--button-text); font-size: 12px; cursor: pointer; white-space: nowrap; }
.vtf-btn:hover { filter: brightness(0.95); }
.vtf-btn-primary { background: var(--button-primary-bg); color: var(--button-primary-text); border-color: var(--button-primary-bg); }
.vtf-btn-danger  { background: #D32F2F; color: #fff; border-color: #B71C1C; }
.vtf-btn[data-vtf-state="disabled"] { opacity: var(--disabled-opacity, 0.38); cursor: not-allowed; pointer-events: none; }

/* Toggle */
.vtf-toggle-row { display: flex; align-items: center; justify-content: space-between; padding: 7px 2px; border-bottom: 1px solid var(--window-border); }
.vtf-toggle-row:last-child { border-bottom: none; }
.vtf-toggle-label { color: var(--text-primary); font-size: 13px; }
.vtf-toggle { position: relative; width: 36px; height: 20px; }
.vtf-toggle input { opacity: 0; width: 0; height: 0; }
.vtf-toggle-track { position: absolute; top: 0; left: 0; right: 0; bottom: 0; border-radius: 10px; cursor: pointer; transition: background .2s; }
.vtf-toggle-track[data-state="on"]  { background: var(--toggle-on); }
.vtf-toggle-track[data-state="off"] { background: var(--toggle-off); }
.vtf-toggle-thumb { position: absolute; top: 2px; width: 16px; height: 16px; border-radius: 50%; background: #fff; transition: left .2s; }
.vtf-toggle-track[data-state="on"]  .vtf-toggle-thumb { left: 18px; }
.vtf-toggle-track[data-state="off"] .vtf-toggle-thumb { left: 2px; }

/* Select */
.vtf-select { padding: 4px 8px; border: 1px solid var(--input-border); border-radius: 4px; background: var(--input-bg); color: var(--text-primary); font-size: 12px; }

/* Input */
.vtf-input { padding: 4px 8px; border: 1px solid var(--input-border); border-radius: 4px; background: var(--input-bg); color: var(--text-primary); font-size: 12px; }

/* Tabs */
.vtf-tabs { display: flex; border-bottom: 1px solid var(--window-border); background: var(--window-header-bg); }
.vtf-tab { padding: 6px 14px; font-size: 12px; cursor: pointer; border-bottom: 2px solid transparent; color: var(--text-secondary); }
.vtf-tab[data-vtf-state="active"] { color: var(--button-primary-bg); border-bottom-color: var(--button-primary-bg); font-weight: 600; }

/* Sidebar + file list */
.vtf-sidebar { width: 130px; min-height: 100%; padding: 6px 0; background: var(--sidebar-bg); border-right: 1px solid var(--window-border); flex-shrink: 0; }
.vtf-sidebar-item { padding: 5px 10px; cursor: pointer; font-size: 12px; color: var(--text-primary); border-radius: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.vtf-sidebar-item[data-vtf-state="selected"] { background: var(--selected-bg); font-weight: 600; }
.vtf-filelist { flex: 1; overflow-y: auto; padding: 4px; }
.vtf-filerow  { display: flex; align-items: center; gap: 8px; padding: 4px 6px; border-radius: 4px; cursor: pointer; font-size: 12px; color: var(--text-primary); }
.vtf-filerow[data-vtf-state="selected"] { background: var(--selected-bg); }

/* Modal overlay */
.vtf-modal-overlay { position: absolute; inset: 0; background: rgba(0,0,0,0.45); display: flex; align-items: center; justify-content: center; z-index: 500; }
.vtf-modal { background: var(--window-bg); border: 1px solid var(--window-border); border-radius: 8px; padding: 20px 24px; min-width: 280px; max-width: 400px; box-shadow: 0 8px 32px rgba(0,0,0,0.4); }
.vtf-modal-title { font-size: 15px; font-weight: 700; color: var(--text-primary); margin-bottom: 8px; }
.vtf-modal-body  { font-size: 13px; color: var(--text-secondary); margin-bottom: 16px; }
.vtf-modal-actions { display: flex; gap: 8px; justify-content: flex-end; }

/* URL bar */
.vtf-urlbar { flex: 1; padding: 4px 10px; border: 1px solid var(--input-border); border-radius: 12px; background: var(--input-bg); color: var(--text-primary); font-size: 12px; }

/* Taskbar */
.vtf-taskbar { position: fixed; bottom: 0; left: 0; right: 0; height: 36px; background: var(--taskbar-bg); display: flex; align-items: center; padding: 0 10px; gap: 6px; z-index: 9999; }
.vtf-taskbar-btn { padding: 3px 10px; border: none; border-radius: 4px; background: rgba(255,255,255,0.12); color: var(--taskbar-text); font-size: 11px; cursor: pointer; white-space: nowrap; }
.vtf-taskbar-clock { margin-left: auto; color: var(--taskbar-text); font-size: 12px; font-variant-numeric: tabular-nums; }

/* Layout helpers */
.vtf-flex   { display: flex; }
.vtf-flex-col { display: flex; flex-direction: column; }
.vtf-gap4   { gap: 4px; }
.vtf-gap8   { gap: 8px; }
.vtf-mb8    { margin-bottom: 8px; }
.vtf-section-label { font-size: 11px; color: var(--text-secondary); text-transform: uppercase; letter-spacing: .05em; margin-bottom: 6px; }
.vtf-form-row { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.vtf-form-label { font-size: 12px; color: var(--text-primary); min-width: 100px; }
"""

# ---------------------------------------------------------------------------
# WindowConfig dataclass
# ---------------------------------------------------------------------------

@dataclass
class WindowConfig:
    app_id: str
    app_type: str
    left: int
    top: int
    width: int
    height: int
    z_index: int
    title: str
    state_overrides: dict | None = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Window chrome builder
# ---------------------------------------------------------------------------

def build_window_html(wc: WindowConfig, inner_html: str) -> str:
    """Renders a window chrome (header with close/min/max buttons, title) wrapping inner content."""
    return f"""
<div class="vtf-window" id="win-{wc.app_id}"
     style="left:{wc.left}px;top:{wc.top}px;width:{wc.width}px;height:{wc.height}px;z-index:{wc.z_index};"
     data-vtf-id="win-{wc.app_id}"
     data-vtf-role="window"
     data-vtf-label="{wc.title}"
     data-vtf-state="open"
     data-vtf-app="{wc.app_id}">
  <div class="vtf-window-header">
    <button class="vtf-wbtn vtf-wbtn-close"
            data-vtf-id="btn-close-{wc.app_id}"
            data-vtf-role="window_control"
            data-vtf-label="close"
            data-vtf-state="enabled"
            data-vtf-app="{wc.app_id}"></button>
    <button class="vtf-wbtn vtf-wbtn-min"
            data-vtf-id="btn-min-{wc.app_id}"
            data-vtf-role="window_control"
            data-vtf-label="minimize"
            data-vtf-state="enabled"
            data-vtf-app="{wc.app_id}"></button>
    <button class="vtf-wbtn vtf-wbtn-max"
            data-vtf-id="btn-max-{wc.app_id}"
            data-vtf-role="window_control"
            data-vtf-label="maximize"
            data-vtf-state="enabled"
            data-vtf-app="{wc.app_id}"></button>
    <span class="vtf-window-title">{wc.title}</span>
  </div>
  <div class="vtf-window-body vtf-flex-col" style="padding:0;overflow:hidden;height:calc(100% - 32px);">
    {inner_html}
  </div>
</div>
"""


# ---------------------------------------------------------------------------
# App builders
# ---------------------------------------------------------------------------

_TOGGLE_NAMES = ["Wi-Fi", "Bluetooth", "Notifications", "Dark Mode", "Auto-Update"]


def system_settings_html(rng: random.Random, state_overrides: dict | None = None) -> str:
    overrides = state_overrides or {}
    app_id = overrides.get("app_id", "sysset")

    toggle_states: dict[str, str] = {}
    for name in _TOGGLE_NAMES:
        key = name.lower().replace(" ", "_").replace("-", "_")
        toggle_states[key] = overrides.get(key, rng.choice(["on", "off"]))

    # dropdown value
    update_freq = overrides.get("update_freq", rng.choice(["Daily", "Weekly", "Monthly", "Never"]))
    update_freq_state = overrides.get("update_freq_state", "enabled")

    rows = ""
    for name in _TOGGLE_NAMES:
        key = name.lower().replace(" ", "_").replace("-", "_")
        st = toggle_states[key]
        rows += f"""
<div class="vtf-toggle-row">
  <span class="vtf-toggle-label">{name}</span>
  <div class="vtf-toggle"
       data-vtf-id="toggle-{key}-{app_id}"
       data-vtf-role="toggle"
       data-vtf-label="{name}"
       data-vtf-state="{st}"
       data-vtf-app="{app_id}">
    <div class="vtf-toggle-track" data-state="{st}">
      <div class="vtf-toggle-thumb"></div>
    </div>
  </div>
</div>"""

    return f"""
<div class="vtf-flex-col" style="height:100%;padding:10px;">
  <div class="vtf-section-label">General Settings</div>
  {rows}
  <div class="vtf-form-row" style="margin-top:12px;">
    <label class="vtf-form-label" style="font-size:12px;">Update Frequency</label>
    <select class="vtf-select"
            data-vtf-id="select-updatefreq-{app_id}"
            data-vtf-role="dropdown"
            data-vtf-label="Update Frequency"
            data-vtf-state="{update_freq_state}"
            data-vtf-app="{app_id}">
      <option {'selected' if update_freq=='Daily' else ''}>Daily</option>
      <option {'selected' if update_freq=='Weekly' else ''}>Weekly</option>
      <option {'selected' if update_freq=='Monthly' else ''}>Monthly</option>
      <option {'selected' if update_freq=='Never' else ''}>Never</option>
    </select>
  </div>
  <div class="vtf-flex" style="gap:8px;margin-top:auto;padding-top:12px;">
    <button class="vtf-btn vtf-btn-primary"
            data-vtf-id="btn-save-{app_id}"
            data-vtf-role="button"
            data-vtf-label="Save"
            data-vtf-state="enabled"
            data-vtf-app="{app_id}">Save</button>
    <button class="vtf-btn"
            data-vtf-id="btn-cancel-{app_id}"
            data-vtf-role="button"
            data-vtf-label="Cancel"
            data-vtf-state="enabled"
            data-vtf-app="{app_id}">Cancel</button>
  </div>
</div>"""


_FOLDER_NAMES = ["Documents", "Downloads", "Desktop", "Pictures", "Music", "Videos", "Projects"]
_FILE_NAMES = [
    ("report_2024.pdf", "pdf"),
    ("screenshot.png", "png"),
    ("notes.txt", "txt"),
    ("budget.xlsx", "xlsx"),
    ("presentation.pptx", "pptx"),
    ("archive.zip", "zip"),
    ("config.json", "json"),
    ("README.md", "md"),
]
_FILE_ICONS = {"pdf": "📄", "png": "🖼", "txt": "📝", "xlsx": "📊", "pptx": "📑", "zip": "🗜", "json": "📋", "md": "📄"}


def file_manager_html(rng: random.Random, state_overrides: dict | None = None) -> str:
    overrides = state_overrides or {}
    app_id = overrides.get("app_id", "filemgr")
    delete_disabled = overrides.get("delete_disabled", rng.choice([True, False]))
    selected_folder = overrides.get("selected_folder", rng.choice(_FOLDER_NAMES))
    search_value = overrides.get("search_value", "")

    # Pick 5-6 files
    files = rng.sample(_FILE_NAMES, min(6, len(_FILE_NAMES)))
    selected_file_idx = overrides.get("selected_file_idx", rng.randint(0, len(files) - 1))

    folder_items = ""
    for fname in _FOLDER_NAMES:
        st = "selected" if fname == selected_folder else "normal"
        folder_items += f"""<div class="vtf-sidebar-item"
         data-vtf-id="folder-{fname.lower()}-{app_id}"
         data-vtf-role="folder"
         data-vtf-label="{fname}"
         data-vtf-state="{st}"
         data-vtf-app="{app_id}">{fname}</div>"""

    file_rows = ""
    for idx, (fname, ftype) in enumerate(files):
        st = "selected" if idx == selected_file_idx else "normal"
        icon = _FILE_ICONS.get(ftype, "📄")
        file_rows += f"""<div class="vtf-filerow"
         data-vtf-id="file-{idx}-{app_id}"
         data-vtf-role="file"
         data-vtf-label="{fname}"
         data-vtf-state="{st}"
         data-vtf-app="{app_id}">{icon} {fname}</div>"""

    del_state = "disabled" if delete_disabled else "enabled"

    return f"""
<div class="vtf-toolbar">
  <button class="vtf-btn"
          data-vtf-id="btn-newfolder-{app_id}"
          data-vtf-role="button"
          data-vtf-label="New Folder"
          data-vtf-state="enabled"
          data-vtf-app="{app_id}">📁 New Folder</button>
  <button class="vtf-btn vtf-btn-danger"
          data-vtf-id="btn-delete-{app_id}"
          data-vtf-role="button"
          data-vtf-label="Delete"
          data-vtf-state="{del_state}"
          data-vtf-app="{app_id}">🗑 Delete</button>
  <button class="vtf-btn"
          data-vtf-id="btn-rename-{app_id}"
          data-vtf-role="button"
          data-vtf-label="Rename"
          data-vtf-state="enabled"
          data-vtf-app="{app_id}">✏ Rename</button>
  <button class="vtf-btn"
          data-vtf-id="btn-export-{app_id}"
          data-vtf-role="button"
          data-vtf-label="Export"
          data-vtf-state="enabled"
          data-vtf-app="{app_id}">⬆ Export</button>
  <div class="vtf-toolbar-sep"></div>
  <input class="vtf-input"
         data-vtf-id="input-search-{app_id}"
         data-vtf-role="search_input"
         data-vtf-label="Search"
         data-vtf-state="enabled"
         data-vtf-app="{app_id}"
         placeholder="Search…" value="{search_value}" style="width:120px;">
</div>
<div class="vtf-flex" style="flex:1;overflow:hidden;">
  <div class="vtf-sidebar">{folder_items}</div>
  <div class="vtf-filelist">{file_rows}</div>
</div>"""


_TAB_TITLES = ["Home", "Settings", "Profile", "Dashboard", "Reports"]
_FORM_FIELDS = [
    ("Username", "text", "jdoe"),
    ("Email", "email", "jdoe@example.com"),
    ("Password", "password", "••••••••"),
]


def mini_browser_html(rng: random.Random, state_overrides: dict | None = None) -> str:
    overrides = state_overrides or {}
    app_id = overrides.get("app_id", "browser")
    active_tab = overrides.get("active_tab", rng.randint(0, 2))
    url = overrides.get("url", rng.choice([
        "https://app.example.com/dashboard",
        "https://portal.internal/settings",
        "https://docs.example.com/guide",
    ]))

    tab_titles = rng.sample(_TAB_TITLES, 3)

    tabs_html = ""
    for idx, ttitle in enumerate(tab_titles):
        st = "active" if idx == active_tab else "inactive"
        tabs_html += f"""<div class="vtf-tab"
       data-vtf-id="tab-{idx}-{app_id}"
       data-vtf-role="tab"
       data-vtf-label="{ttitle}"
       data-vtf-state="{st}"
       data-vtf-app="{app_id}">{ttitle}</div>"""

    form_fields_html = ""
    for fname, ftype, fval in _FORM_FIELDS:
        fid = fname.lower()
        form_fields_html += f"""
<div class="vtf-form-row">
  <label class="vtf-form-label">{fname}</label>
  <input class="vtf-input"
         data-vtf-id="input-{fid}-{app_id}"
         data-vtf-role="input"
         data-vtf-label="{fname}"
         data-vtf-state="enabled"
         data-vtf-app="{app_id}"
         type="{ftype}" value="{fval}" style="flex:1;">
</div>"""

    return f"""
<div class="vtf-tabs">{tabs_html}</div>
<div class="vtf-toolbar">
  <button class="vtf-btn"
          data-vtf-id="btn-back-{app_id}"
          data-vtf-role="button"
          data-vtf-label="Back"
          data-vtf-state="enabled"
          data-vtf-app="{app_id}">◀</button>
  <button class="vtf-btn"
          data-vtf-id="btn-forward-{app_id}"
          data-vtf-role="button"
          data-vtf-label="Forward"
          data-vtf-state="enabled"
          data-vtf-app="{app_id}">▶</button>
  <button class="vtf-btn"
          data-vtf-id="btn-reload-{app_id}"
          data-vtf-role="button"
          data-vtf-label="Reload"
          data-vtf-state="enabled"
          data-vtf-app="{app_id}">↺</button>
  <input class="vtf-urlbar"
         data-vtf-id="input-url-{app_id}"
         data-vtf-role="url_input"
         data-vtf-label="URL"
         data-vtf-state="enabled"
         data-vtf-app="{app_id}"
         value="{url}">
</div>
<div style="flex:1;overflow-y:auto;padding:10px;">
  <div class="vtf-section-label vtf-mb8">Form</div>
  {form_fields_html}
  <div class="vtf-flex vtf-gap8" style="margin-top:12px;">
    <button class="vtf-btn vtf-btn-primary"
            data-vtf-id="btn-submit-{app_id}"
            data-vtf-role="button"
            data-vtf-label="Submit"
            data-vtf-state="enabled"
            data-vtf-app="{app_id}">Submit</button>
    <button class="vtf-btn"
            data-vtf-id="btn-reset-{app_id}"
            data-vtf-role="button"
            data-vtf-label="Reset"
            data-vtf-state="enabled"
            data-vtf-app="{app_id}">Reset</button>
  </div>
</div>"""


_MODAL_TYPES = {
    "Save": {
        "title": "Save Changes",
        "body": "You have unsaved changes. Do you want to save them before closing?",
        "confirm_label": "Save",
        "cancel_label": "Discard",
    },
    "Export": {
        "title": "Export File",
        "body": "Export the selected file to your Downloads folder?",
        "confirm_label": "Export",
        "cancel_label": "Cancel",
    },
    "Delete": {
        "title": "Delete Item",
        "body": "This action cannot be undone. Are you sure you want to delete this item?",
        "confirm_label": "Delete",
        "cancel_label": "Cancel",
    },
}


def modal_dialog_html(rng: random.Random, state_overrides: dict | None = None) -> str:
    overrides = state_overrides or {}
    app_id = overrides.get("app_id", "modal")
    modal_type = overrides.get("modal_type", rng.choice(list(_MODAL_TYPES.keys())))
    confirm_left = overrides.get("confirm_left", rng.choice([True, False]))

    mt = _MODAL_TYPES[modal_type]
    confirm_btn_class = "vtf-btn vtf-btn-danger" if modal_type == "Delete" else "vtf-btn vtf-btn-primary"

    confirm_btn = f"""<button class="{confirm_btn_class}"
        data-vtf-id="btn-confirm-{app_id}"
        data-vtf-role="button"
        data-vtf-label="{mt['confirm_label']}"
        data-vtf-state="enabled"
        data-vtf-app="{app_id}">{mt['confirm_label']}</button>"""

    cancel_btn = f"""<button class="vtf-btn"
        data-vtf-id="btn-cancel-{app_id}"
        data-vtf-role="button"
        data-vtf-label="{mt['cancel_label']}"
        data-vtf-state="enabled"
        data-vtf-app="{app_id}">{mt['cancel_label']}</button>"""

    if confirm_left:
        buttons = confirm_btn + "\n" + cancel_btn
    else:
        buttons = cancel_btn + "\n" + confirm_btn

    # We render the modal as an overlay inside the app body
    return f"""
<div class="vtf-modal-overlay"
     data-vtf-id="overlay-{app_id}"
     data-vtf-role="overlay"
     data-vtf-label="modal-overlay"
     data-vtf-state="open"
     data-vtf-app="{app_id}">
  <div class="vtf-modal">
    <div class="vtf-modal-title"
         data-vtf-id="modal-title-{app_id}"
         data-vtf-role="modal_title"
         data-vtf-label="{mt['title']}"
         data-vtf-state="visible"
         data-vtf-app="{app_id}">{mt['title']}</div>
    <div class="vtf-modal-body">{mt['body']}</div>
    <div class="vtf-modal-actions">{buttons}</div>
  </div>
</div>"""


# ---------------------------------------------------------------------------
# APP_BUILDERS registry
# ---------------------------------------------------------------------------

APP_BUILDERS: dict[str, tuple[Callable, str]] = {
    "system_settings": (system_settings_html, "System Settings"),
    "file_manager":    (file_manager_html,    "File Manager"),
    "mini_browser":    (mini_browser_html,    "Web Browser"),
    "modal_dialog":    (modal_dialog_html,    "Dialog"),
}
