"""Playwright-based HTML renderer and element extractor."""

from __future__ import annotations

from pathlib import Path

from playwright.async_api import async_playwright


class PlaywrightRunner:
    def __init__(self, viewport_width: int = 1280, viewport_height: int = 720) -> None:
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height

    async def render_scene(self, html: str, output_path: Path) -> list[dict]:
        """Renders HTML to PNG, extracts all data-vtf-* elements, returns element list."""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page(
                viewport={"width": self.viewport_width, "height": self.viewport_height}
            )
            await page.set_content(html, wait_until="networkidle")

            # Take screenshot
            await page.screenshot(path=str(output_path), full_page=False)

            # Extract all data-vtf-* elements
            elements: list[dict] = []

            handles = await page.query_selector_all("[data-vtf-id]")
            for handle in handles:
                try:
                    bbox = await handle.bounding_box()
                    if bbox is None:
                        continue

                    # Gather data-vtf-* attributes
                    vtf_id = await handle.get_attribute("data-vtf-id") or ""
                    role = await handle.get_attribute("data-vtf-role") or ""
                    label = await handle.get_attribute("data-vtf-label") or ""
                    state = await handle.get_attribute("data-vtf-state") or ""
                    app = await handle.get_attribute("data-vtf-app") or ""

                    x1 = bbox["x"]
                    y1 = bbox["y"]
                    x2 = bbox["x"] + bbox["width"]
                    y2 = bbox["y"] + bbox["height"]

                    # Normalized coordinates 0-1000
                    nx1 = round(x1 / self.viewport_width * 1000, 2)
                    ny1 = round(y1 / self.viewport_height * 1000, 2)
                    nx2 = round(x2 / self.viewport_width * 1000, 2)
                    ny2 = round(y2 / self.viewport_height * 1000, 2)

                    # Get z_index from computed style of nearest positioned ancestor
                    z_index = await page.evaluate(
                        """(el) => {
                            let cur = el;
                            while (cur && cur !== document.body) {
                                const style = window.getComputedStyle(cur);
                                const pos = style.position;
                                if (pos !== 'static') {
                                    const z = parseInt(style.zIndex);
                                    if (!isNaN(z)) return z;
                                }
                                cur = cur.parentElement;
                            }
                            return 0;
                        }""",
                        handle,
                    )

                    elements.append({
                        "vtf_id": vtf_id,
                        "role": role,
                        "label": label,
                        "state": state,
                        "app": app,
                        "bbox": {
                            "x1": x1, "y1": y1, "x2": x2, "y2": y2,
                            "nx1": nx1, "ny1": ny1, "nx2": nx2, "ny2": ny2,
                        },
                        "z_index": z_index if isinstance(z_index, int) else 0,
                    })
                except Exception:
                    continue

            await browser.close()

        return elements
