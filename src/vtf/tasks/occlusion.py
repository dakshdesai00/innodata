"""Compute occlusion for UI elements based on window z-index stacking."""

from __future__ import annotations

from vtf.tasks.schema import UIElement


def _intersection_area(
    ax1: float, ay1: float, ax2: float, ay2: float,
    bx1: float, by1: float, bx2: float, by2: float,
) -> float:
    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)
    return max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)


def compute_occlusion(
    elements: list[UIElement],
    windows: list[dict],
    occlusion_threshold: float = 0.5,
) -> list[UIElement]:
    """Returns elements with is_clickable, occlusion_fraction, occlusion_reason updated."""
    updated: list[UIElement] = []

    for el in elements:
        # Disabled state takes priority
        if el.state == "disabled":
            updated.append(el.model_copy(update={
                "is_clickable": False,
                "occlusion_fraction": 0.0,
                "occlusion_reason": "disabled",
            }))
            continue

        el_area = el.bbox.area_px
        if el_area <= 0:
            updated.append(el.model_copy(update={
                "is_clickable": False,
                "occlusion_fraction": 0.0,
                "occlusion_reason": "out_of_viewport",
            }))
            continue

        # Find all windows with higher z_index
        total_occluded = 0.0
        for win in windows:
            win_z = win.get("z_index", 0)
            if win_z <= el.z_index:
                continue

            wb = win.get("bbox", {})
            wx1 = wb.get("x1", 0.0)
            wy1 = wb.get("y1", 0.0)
            wx2 = wb.get("x2", 0.0)
            wy2 = wb.get("y2", 0.0)

            inter = _intersection_area(
                el.bbox.x1, el.bbox.y1, el.bbox.x2, el.bbox.y2,
                wx1, wy1, wx2, wy2,
            )
            total_occluded += inter

        occlusion_frac = min(1.0, total_occluded / el_area)

        if occlusion_frac > occlusion_threshold:
            updated.append(el.model_copy(update={
                "is_clickable": False,
                "occlusion_fraction": occlusion_frac,
                "occlusion_reason": "occluded",
            }))
        else:
            updated.append(el.model_copy(update={
                "is_clickable": True,
                "occlusion_fraction": occlusion_frac,
                "occlusion_reason": None,
            }))

    return updated
