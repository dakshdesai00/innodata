"""Light, Dark, High-Contrast, Low-Contrast theme CSS variables."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Theme:
    name: str
    desktop_bg: str
    taskbar_bg: str
    taskbar_text: str
    window_bg: str
    window_header_bg: str
    window_header_text: str
    window_border: str
    text_primary: str
    text_secondary: str
    button_bg: str
    button_text: str
    button_primary_bg: str
    button_primary_text: str
    input_bg: str
    input_border: str
    toggle_on: str
    toggle_off: str
    sidebar_bg: str
    selected_bg: str
    disabled_opacity: str = "0.38"
    font_size_base: str = "13px"


THEMES: dict[str, Theme] = {
    "light": Theme(
        name="light",
        desktop_bg="#E8EAF6",
        taskbar_bg="#37474F",
        taskbar_text="#ECEFF1",
        window_bg="#FFFFFF",
        window_header_bg="#F5F5F5",
        window_header_text="#212121",
        window_border="#BDBDBD",
        text_primary="#212121",
        text_secondary="#757575",
        button_bg="#EEEEEE",
        button_text="#212121",
        button_primary_bg="#1976D2",
        button_primary_text="#FFFFFF",
        input_bg="#FFFFFF",
        input_border="#9E9E9E",
        toggle_on="#4CAF50",
        toggle_off="#9E9E9E",
        sidebar_bg="#FAFAFA",
        selected_bg="#E3F2FD",
    ),
    "dark": Theme(
        name="dark",
        desktop_bg="#1A1A2E",
        taskbar_bg="#0D0D0D",
        taskbar_text="#E0E0E0",
        window_bg="#1E1E1E",
        window_header_bg="#2D2D2D",
        window_header_text="#E0E0E0",
        window_border="#424242",
        text_primary="#E0E0E0",
        text_secondary="#9E9E9E",
        button_bg="#424242",
        button_text="#E0E0E0",
        button_primary_bg="#1565C0",
        button_primary_text="#FFFFFF",
        input_bg="#2D2D2D",
        input_border="#616161",
        toggle_on="#66BB6A",
        toggle_off="#616161",
        sidebar_bg="#252525",
        selected_bg="#1A3A5C",
    ),
    "high_contrast": Theme(
        name="high_contrast",
        desktop_bg="#000000",
        taskbar_bg="#000000",
        taskbar_text="#FFFFFF",
        window_bg="#000000",
        window_header_bg="#000000",
        window_header_text="#FFFFFF",
        window_border="#FFFFFF",
        text_primary="#FFFFFF",
        text_secondary="#FFFF00",
        button_bg="#000000",
        button_text="#FFFFFF",
        button_primary_bg="#0000FF",
        button_primary_text="#FFFFFF",
        input_bg="#000000",
        input_border="#FFFFFF",
        toggle_on="#00FF00",
        toggle_off="#FF0000",
        sidebar_bg="#000000",
        selected_bg="#000080",
        disabled_opacity="0.5",
    ),
    "low_contrast": Theme(
        name="low_contrast",
        desktop_bg="#D6D6D6",
        taskbar_bg="#BEBEBE",
        taskbar_text="#808080",
        window_bg="#E8E8E8",
        window_header_bg="#D8D8D8",
        window_header_text="#606060",
        window_border="#C8C8C8",
        text_primary="#707070",
        text_secondary="#909090",
        button_bg="#DCDCDC",
        button_text="#707070",
        button_primary_bg="#8080B0",
        button_primary_text="#D0D0D0",
        input_bg="#E0E0E0",
        input_border="#C0C0C0",
        toggle_on="#80A880",
        toggle_off="#A8A8A8",
        sidebar_bg="#E0E0E0",
        selected_bg="#C8D0D8",
    ),
}


def get_theme(name: str) -> Theme:
    return THEMES.get(name, THEMES["light"])


def theme_css_vars(theme: Theme) -> str:
    return f"""
    :root {{
        --desktop-bg: {theme.desktop_bg};
        --taskbar-bg: {theme.taskbar_bg};
        --taskbar-text: {theme.taskbar_text};
        --window-bg: {theme.window_bg};
        --window-header-bg: {theme.window_header_bg};
        --window-header-text: {theme.window_header_text};
        --window-border: {theme.window_border};
        --text-primary: {theme.text_primary};
        --text-secondary: {theme.text_secondary};
        --button-bg: {theme.button_bg};
        --button-text: {theme.button_text};
        --button-primary-bg: {theme.button_primary_bg};
        --button-primary-text: {theme.button_primary_text};
        --input-bg: {theme.input_bg};
        --input-border: {theme.input_border};
        --toggle-on: {theme.toggle_on};
        --toggle-off: {theme.toggle_off};
        --sidebar-bg: {theme.sidebar_bg};
        --selected-bg: {theme.selected_bg};
        --disabled-opacity: {theme.disabled_opacity};
        --font-size-base: {theme.font_size_base};
    }}
    """
