"""Unit tests for occlusion computation."""

from __future__ import annotations

import pytest

from vtf.tasks.occlusion import compute_occlusion
from vtf.tasks.schema import BoundingBox, UIElement


def _make_element(
    vtf_id: str = "el1",
    x1: float = 100, y1: float = 100, x2: float = 200, y2: float = 200,
    z_index: int = 10,
    state: str = "enabled",
) -> UIElement:
    vw, vh = 1280, 720
    return UIElement(
        vtf_id=vtf_id,
        role="button",
        label="Test Button",
        state=state,
        app="test_app",
        bbox=BoundingBox(
            x1=x1, y1=y1, x2=x2, y2=y2,
            nx1=round(x1 / vw * 1000, 2),
            ny1=round(y1 / vh * 1000, 2),
            nx2=round(x2 / vw * 1000, 2),
            ny2=round(y2 / vh * 1000, 2),
        ),
        z_index=z_index,
    )


def _make_window(x1: float, y1: float, x2: float, y2: float, z_index: int) -> dict:
    return {
        "z_index": z_index,
        "bbox": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
    }


class TestComputeOcclusion:
    def test_fully_covered_by_higher_window_is_occluded(self):
        """Element fully covered by higher z-index window → occluded."""
        el = _make_element(x1=100, y1=100, x2=200, y2=200, z_index=10)
        win = _make_window(x1=50, y1=50, x2=250, y2=250, z_index=20)
        result = compute_occlusion([el], [win], occlusion_threshold=0.5)
        assert len(result) == 1
        assert result[0].is_clickable is False
        assert result[0].occlusion_reason == "occluded"
        assert result[0].occlusion_fraction > 0.5

    def test_not_covered_is_clickable(self):
        """Element not covered by any higher window → clickable."""
        el = _make_element(x1=100, y1=100, x2=200, y2=200, z_index=10)
        win = _make_window(x1=400, y1=400, x2=600, y2=600, z_index=20)
        result = compute_occlusion([el], [win], occlusion_threshold=0.5)
        assert result[0].is_clickable is True
        assert result[0].occlusion_reason is None

    def test_half_covered_below_threshold_is_clickable(self):
        """Element 40% covered (< 50% threshold) → clickable."""
        el = _make_element(x1=0, y1=0, x2=100, y2=100, z_index=10)
        # Covers 40x100 = 4000 / 10000 = 40% of element area
        win = _make_window(x1=60, y1=0, x2=200, y2=100, z_index=20)
        result = compute_occlusion([el], [win], occlusion_threshold=0.5)
        assert result[0].is_clickable is True
        assert result[0].occlusion_fraction == pytest.approx(0.4, abs=0.01)

    def test_over_threshold_covered_is_occluded(self):
        """Element 60% covered (> 50% threshold) → occluded."""
        el = _make_element(x1=0, y1=0, x2=100, y2=100, z_index=10)
        # Covers 60x100 = 6000 / 10000 = 60%
        win = _make_window(x1=40, y1=0, x2=200, y2=100, z_index=20)
        result = compute_occlusion([el], [win], occlusion_threshold=0.5)
        assert result[0].is_clickable is False
        assert result[0].occlusion_reason == "occluded"
        assert result[0].occlusion_fraction == pytest.approx(0.6, abs=0.01)

    def test_disabled_element_is_disabled(self):
        """Element with state=disabled → disabled regardless of occlusion."""
        el = _make_element(x1=100, y1=100, x2=200, y2=200, z_index=10, state="disabled")
        win = _make_window(x1=50, y1=50, x2=250, y2=250, z_index=20)
        result = compute_occlusion([el], [win], occlusion_threshold=0.5)
        assert result[0].is_clickable is False
        assert result[0].occlusion_reason == "disabled"

    def test_window_with_lower_z_does_not_occlude(self):
        """Window with LOWER z-index does not occlude element."""
        el = _make_element(x1=100, y1=100, x2=200, y2=200, z_index=20)
        win = _make_window(x1=50, y1=50, x2=250, y2=250, z_index=10)
        result = compute_occlusion([el], [win], occlusion_threshold=0.5)
        assert result[0].is_clickable is True
        assert result[0].occlusion_fraction == 0.0

    def test_multiple_windows_cumulative_occlusion(self):
        """Multiple partial windows combining above threshold → occluded."""
        el = _make_element(x1=0, y1=0, x2=100, y2=100, z_index=5)
        # Two windows each covering 30% → 60% total
        win1 = _make_window(x1=0, y1=0, x2=30, y2=100, z_index=10)
        win2 = _make_window(x1=30, y1=0, x2=60, y2=100, z_index=15)
        result = compute_occlusion([el], [win1, win2], occlusion_threshold=0.5)
        assert result[0].is_clickable is False
        assert result[0].occlusion_reason == "occluded"

    def test_empty_elements(self):
        """Empty element list → empty result."""
        result = compute_occlusion([], [], 0.5)
        assert result == []
