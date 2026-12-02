"""Task generation pipeline: scene layout → render → extract elements → create tasks."""

from __future__ import annotations

import asyncio
import copy
import json
import random
import uuid
from pathlib import Path

from vtf.config import ProjectConfig
from vtf.renderer.apps import APP_BUILDERS, WindowConfig
from vtf.renderer.desktop import compose_desktop
from vtf.renderer.playwright_runner import PlaywrightRunner
from vtf.renderer.themes import get_theme
from vtf.tasks.occlusion import compute_occlusion
from vtf.tasks.schema import (
    BoundingBox,
    GroundTruth,
    SceneMetadata,
    Task,
    UIElement,
)

# ---------------------------------------------------------------------------
# Tier definitions
# ---------------------------------------------------------------------------

TIER_CONFIGS = {
    "tier1": {
        "num_windows": (1, 2),
        "themes": ["light"],
        "overlap": False,
        "distractor_labels": False,
        "anti_prior": False,
    },
    "tier2": {
        "num_windows": (3, 4),
        "themes": ["light", "dark", "high_contrast"],
        "overlap": False,
        "distractor_labels": True,
        "anti_prior": False,
    },
    "tier3": {
        "num_windows": (4, 5),
        "themes": ["dark", "low_contrast"],
        "overlap": True,
        "anti_prior": True,
        "distractor_labels": True,
    },
}

TASKBAR_HEIGHT = 36


def _make_app_id(app_type: str, idx: int) -> str:
    return f"{app_type[:4]}{idx}"


def _pick_app_types(rng: random.Random, cfg: ProjectConfig, n: int) -> list[str]:
    enabled = [k for k in APP_BUILDERS if getattr(cfg.apps, k, False)]
    if not enabled:
        enabled = list(APP_BUILDERS.keys())
    if n <= len(enabled):
        return rng.sample(enabled, n)
    # Allow repeats if more windows than app types
    return [rng.choice(enabled) for _ in range(n)]


def _layout_windows(
    rng: random.Random,
    num_windows: int,
    viewport_width: int,
    viewport_height: int,
    allow_overlap: bool,
) -> list[tuple[int, int, int, int]]:
    """Returns list of (left, top, width, height) for each window."""
    usable_height = viewport_height - TASKBAR_HEIGHT

    # Minimum window size
    min_w, min_h = 320, 240

    layouts = []
    for i in range(num_windows):
        for _attempt in range(50):
            w = rng.randint(min_w, min(600, viewport_width - 40))
            h = rng.randint(min_h, min(400, usable_height - 40))
            left = rng.randint(10, max(10, viewport_width - w - 10))
            top = rng.randint(10, max(10, usable_height - h - 10))

            if allow_overlap or not layouts:
                layouts.append((left, top, w, h))
                break

            # Check non-overlap
            ok = True
            for (l2, t2, w2, h2) in layouts:
                ix = max(0, min(left + w, l2 + w2) - max(left, l2))
                iy = max(0, min(top + h, t2 + h2) - max(top, t2))
                if ix * iy > 0:
                    ok = False
                    break
            if ok:
                layouts.append((left, top, w, h))
                break
        else:
            # Fallback: stack windows
            left = 20 + i * 60
            top = 20 + i * 40
            w = min(400, viewport_width - left - 10)
            h = min(300, usable_height - top - 10)
            layouts.append((left, top, w, h))

    return layouts


def _elements_from_raw(raw: list[dict], vw: int, vh: int) -> list[UIElement]:
    elements = []
    for r in raw:
        b = r["bbox"]
        try:
            el = UIElement(
                vtf_id=r["vtf_id"],
                role=r["role"],
                label=r["label"],
                state=r["state"],
                app=r["app"],
                bbox=BoundingBox(
                    x1=b["x1"], y1=b["y1"], x2=b["x2"], y2=b["y2"],
                    nx1=b["nx1"], ny1=b["ny1"], nx2=b["nx2"], ny2=b["ny2"],
                ),
                z_index=r.get("z_index", 0),
                is_clickable=True,
            )
            elements.append(el)
        except Exception:
            continue
    return elements


def _windows_dicts_from_configs(
    window_configs: list[WindowConfig],
    vw: int,
    vh: int,
) -> list[dict]:
    wins = []
    for wc in window_configs:
        wins.append({
            "z_index": wc.z_index,
            "bbox": {
                "x1": wc.left,
                "y1": wc.top,
                "x2": wc.left + wc.width,
                "y2": wc.top + wc.height,
                "nx1": round(wc.left / vw * 1000, 2),
                "ny1": round(wc.top / vh * 1000, 2),
                "nx2": round((wc.left + wc.width) / vw * 1000, 2),
                "ny2": round((wc.top + wc.height) / vh * 1000, 2),
            },
            "app_id": wc.app_id,
            "title": wc.title,
        })
    return wins


class TaskGenerator:
    def __init__(self, cfg: ProjectConfig) -> None:
        self.cfg = cfg
        self.runner = PlaywrightRunner(
            viewport_width=cfg.render.viewport_width,
            viewport_height=cfg.render.viewport_height,
        )

    # ------------------------------------------------------------------
    # Scene building helpers
    # ------------------------------------------------------------------

    def _build_window_configs(
        self,
        rng: random.Random,
        tier: str,
        scene_id: str,
    ) -> list[WindowConfig]:
        tc = TIER_CONFIGS[tier]
        lo, hi = tc["num_windows"]
        num_windows = rng.randint(lo, hi)
        app_types = _pick_app_types(rng, self.cfg, num_windows)

        vw = self.cfg.render.viewport_width
        vh = self.cfg.render.viewport_height

        layouts = _layout_windows(rng, num_windows, vw, vh, tc["overlap"])

        window_configs = []
        for idx, (app_type, (left, top, w, h)) in enumerate(zip(app_types, layouts)):
            app_id = _make_app_id(app_type, idx)
            _, default_title = APP_BUILDERS[app_type]
            title = default_title

            # state_overrides: inject app_id so elements have unique IDs
            state_overrides: dict = {"app_id": app_id}

            # tier3 anti-prior: flip confirm_left for modal
            if tier == "tier3" and app_type == "modal_dialog":
                state_overrides["confirm_left"] = rng.choice([True, False])

            wc = WindowConfig(
                app_id=app_id,
                app_type=app_type,
                left=left,
                top=top,
                width=w,
                height=h,
                z_index=(idx + 1) * 10,
                title=title,
                state_overrides=state_overrides,
            )
            window_configs.append(wc)
        return window_configs

    async def _render_scene(
        self,
        scene_id: str,
        window_configs: list[WindowConfig],
        theme_name: str,
        output_dir: Path,
    ) -> tuple[str, list[dict]]:
        theme = get_theme(theme_name)
        rng_render = random.Random(hash(scene_id) & 0xFFFFFFFF)
        html = compose_desktop(
            windows=window_configs,
            theme=theme,
            viewport_width=self.cfg.render.viewport_width,
            viewport_height=self.cfg.render.viewport_height,
            rng=rng_render,
        )
        screenshot_path = output_dir / "screenshots" / f"{scene_id}.png"
        raw_elements = await self.runner.render_scene(html, screenshot_path)
        return str(screenshot_path), raw_elements

    # ------------------------------------------------------------------
    # Task builders
    # ------------------------------------------------------------------

    def _make_click_grounding_task(
        self,
        scene_id: str,
        tier: str,
        elements: list[UIElement],
        screenshot_path: str,
    ) -> Task | None:
        # Pick a clickable element with a non-trivial role
        interactive_roles = {
            "button", "toggle", "tab", "folder", "file", "dropdown",
            "search_input", "url_input", "input",
        }
        candidates = [
            e for e in elements
            if e.is_clickable and e.role in interactive_roles and e.bbox.area_px > 100
        ]
        if not candidates:
            return None

        rng = random.Random(hash(scene_id + "click") & 0xFFFFFFFF)
        el = rng.choice(candidates)
        cx, cy = el.bbox.center_norm

        task_id = f"{scene_id}_click_{el.vtf_id}"
        prompt = (
            f"Return [x, y] normalized coordinate (0-1000) to click '{el.label}' in {el.app}"
        )

        return Task(
            task_id=task_id,
            scene_id=scene_id,
            task_type="click_grounding",
            tier=tier,
            prompt=prompt,
            ground_truth=GroundTruth(
                task_type="click_grounding",
                target_vtf_id=el.vtf_id,
                click_coords=[round(cx, 1), round(cy, 1)],
            ),
            screenshot_path=screenshot_path,
        )

    def _make_state_inspection_task(
        self,
        scene_id: str,
        tier: str,
        elements: list[UIElement],
        screenshot_path: str,
    ) -> Task | None:
        # Toggles for on/off; tabs for active
        rng = random.Random(hash(scene_id + "state") & 0xFFFFFFFF)

        toggles = [e for e in elements if e.role == "toggle" and e.state in ("on", "off")]
        tabs = [e for e in elements if e.role == "tab" and e.state in ("active", "inactive")]

        candidates = toggles + tabs
        if not candidates:
            return None

        el = rng.choice(candidates)
        task_id = f"{scene_id}_state_{el.vtf_id}"

        if el.role == "toggle":
            prompt = f"Is '{el.label}' currently ON or OFF? Answer with 'on' or 'off'."
            state_value = el.state
        else:
            # tab: ask which tab is active
            prompt = f"Is the '{el.label}' tab currently active? Answer with 'active' or 'inactive'."
            state_value = el.state

        return Task(
            task_id=task_id,
            scene_id=scene_id,
            task_type="state_inspection",
            tier=tier,
            prompt=prompt,
            ground_truth=GroundTruth(
                task_type="state_inspection",
                target_vtf_id=el.vtf_id,
                state_value=state_value,
            ),
            screenshot_path=screenshot_path,
        )

    def _make_clickability_trap_task(
        self,
        scene_id: str,
        tier: str,
        elements: list[UIElement],
        screenshot_path: str,
    ) -> Task | None:
        rng = random.Random(hash(scene_id + "trap") & 0xFFFFFFFF)

        interactive_roles = {"button", "toggle", "tab", "folder", "dropdown"}
        candidates = [e for e in elements if e.role in interactive_roles]
        if not candidates:
            return None

        # Try to find one of each type for variety
        disabled = [e for e in candidates if not e.is_clickable and e.occlusion_reason == "disabled"]
        occluded = [e for e in candidates if not e.is_clickable and e.occlusion_reason == "occluded"]
        clickable = [e for e in candidates if e.is_clickable]

        # Prefer variety, fall back to anything
        pool = []
        if disabled:
            pool.append(rng.choice(disabled))
        if occluded:
            pool.append(rng.choice(occluded))
        if clickable:
            pool.append(rng.choice(clickable))

        if not pool:
            return None

        el = rng.choice(pool)
        task_id = f"{scene_id}_trap_{el.vtf_id}"

        if el.is_clickable:
            clickability = "clickable"
        elif el.occlusion_reason == "disabled":
            clickability = "disabled"
        else:
            clickability = "occluded"

        prompt = f"Can '{el.label}' be clicked right now? Return: clickable, disabled, or occluded"

        return Task(
            task_id=task_id,
            scene_id=scene_id,
            task_type="clickability_trap",
            tier=tier,
            prompt=prompt,
            ground_truth=GroundTruth(
                task_type="clickability_trap",
                target_vtf_id=el.vtf_id,
                clickability=clickability,  # type: ignore[arg-type]
            ),
            screenshot_path=screenshot_path,
        )

    async def _make_counterfactual_task(
        self,
        scene_id: str,
        tier: str,
        window_configs: list[WindowConfig],
        theme_name: str,
        elements: list[UIElement],
        screenshot_path: str,
        output_dir: Path,
    ) -> Task | None:
        rng = random.Random(hash(scene_id + "cf") & 0xFFFFFFFF)

        # Strategy: flip a toggle OR flip confirm_left in a modal
        toggles = [e for e in elements if e.role == "toggle" and e.state in ("on", "off")]
        modals = [
            wc for wc in window_configs if wc.app_type == "modal_dialog"
        ]

        if not toggles and not modals:
            return None

        # Deep-copy window configs for scene B
        wcs_b = copy.deepcopy(window_configs)

        changed_vtf_id: str | None = None
        answer_a: str | None = None
        answer_b: str | None = None
        prompt = ""

        if toggles:
            el = rng.choice(toggles)
            changed_vtf_id = el.vtf_id
            # Find which window this element belongs to
            for wc_b in wcs_b:
                if wc_b.app_id == el.app:
                    orig = wc_b.state_overrides or {}
                    key = el.label.lower().replace(" ", "_").replace("-", "_")
                    orig_state = el.state
                    new_state = "off" if orig_state == "on" else "on"
                    orig[key] = new_state
                    wc_b.state_overrides = orig
                    break
            answer_a = el.state
            answer_b = "off" if el.state == "on" else "on"
            prompt = f"Is '{el.label}' currently ON or OFF? Answer with 'on' or 'off'."
        else:
            wc_modal = rng.choice(modals)
            # Find matching wc_b
            for wc_b in wcs_b:
                if wc_b.app_id == wc_modal.app_id:
                    orig = wc_b.state_overrides or {}
                    old_cl = orig.get("confirm_left", True)
                    orig["confirm_left"] = not old_cl
                    wc_b.state_overrides = orig
                    changed_vtf_id = f"btn-confirm-{wc_modal.app_id}"
                    break
            answer_a = "left" if (wc_modal.state_overrides or {}).get("confirm_left", True) else "right"
            answer_b = "right" if answer_a == "left" else "left"
            prompt = "Is the Confirm button on the left or right side of the dialog?"

        # Render scene B
        scene_b_id = f"{scene_id}_cf_b"
        screenshot_b_path, raw_b = await self._render_scene(
            scene_b_id, wcs_b, theme_name, output_dir
        )

        task_id = f"{scene_id}_cf_{changed_vtf_id or 'swap'}"

        return Task(
            task_id=task_id,
            scene_id=scene_id,
            scene_b_id=scene_b_id,
            task_type="counterfactual_swap",
            tier=tier,
            prompt=prompt,
            ground_truth=GroundTruth(
                task_type="counterfactual_swap",
                target_vtf_id=changed_vtf_id or "",
                cf_scene_a_answer=answer_a,
                cf_scene_b_answer=answer_b,
            ),
            screenshot_path=screenshot_path,
            screenshot_b_path=screenshot_b_path,
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate_scene(
        self,
        scene_id: str,
        tier: str,
        seed: int,
    ) -> tuple[SceneMetadata, list[Task]]:
        """Synchronous wrapper — runs the async version in an event loop."""
        return asyncio.get_event_loop().run_until_complete(
            self._generate_scene_async(scene_id, tier, seed, Path("outputs/sample_submission"))
        )

    async def _generate_scene_async(
        self,
        scene_id: str,
        tier: str,
        seed: int,
        output_dir: Path,
    ) -> tuple[SceneMetadata, list[Task]]:
        tc = TIER_CONFIGS[tier]
        rng = random.Random(seed)
        theme_name = rng.choice(tc["themes"])

        window_configs = self._build_window_configs(rng, tier, scene_id)

        screenshot_path, raw_elements = await self._render_scene(
            scene_id, window_configs, theme_name, output_dir
        )

        vw = self.cfg.render.viewport_width
        vh = self.cfg.render.viewport_height

        elements = _elements_from_raw(raw_elements, vw, vh)
        windows_dicts = _windows_dicts_from_configs(window_configs, vw, vh)

        # Apply occlusion computation
        elements = compute_occlusion(
            elements, windows_dicts, self.cfg.render.occlusion_threshold
        )

        scene = SceneMetadata(
            scene_id=scene_id,
            seed=seed,
            tier=tier,  # type: ignore[arg-type]
            theme=theme_name,
            viewport_width=vw,
            viewport_height=vh,
            screenshot_path=screenshot_path,
            elements=elements,
            windows=windows_dicts,
        )

        # Build tasks for each enabled type
        tasks: list[Task] = []
        cfg = self.cfg.task_types

        if cfg.click_grounding:
            t = self._make_click_grounding_task(scene_id, tier, elements, screenshot_path)
            if t:
                tasks.append(t)

        if cfg.state_inspection:
            t = self._make_state_inspection_task(scene_id, tier, elements, screenshot_path)
            if t:
                tasks.append(t)

        if cfg.clickability_trap:
            t = self._make_clickability_trap_task(scene_id, tier, elements, screenshot_path)
            if t:
                tasks.append(t)

        if cfg.counterfactual_swap:
            t = await self._make_counterfactual_task(
                scene_id, tier, window_configs, theme_name, elements, screenshot_path, output_dir
            )
            if t:
                tasks.append(t)

        return scene, tasks

    async def _generate_all_async(
        self, output_dir: Path
    ) -> tuple[list[SceneMetadata], list[Task]]:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "screenshots").mkdir(exist_ok=True)

        total = self.cfg.render.total_tasks
        tiers = ["tier1", "tier2", "tier3"]

        # Distribute evenly across tiers
        per_tier = total // len(tiers)
        extras = total % len(tiers)

        tier_counts = {t: per_tier for t in tiers}
        for i in range(extras):
            tier_counts[tiers[i]] += 1

        all_scenes: list[SceneMetadata] = []
        all_tasks: list[Task] = []

        scene_counter = 0
        base_seed = self.cfg.render.seed

        for tier, count in tier_counts.items():
            for i in range(count):
                scene_id = f"scene_{tier}_{i:03d}"
                seed = base_seed + scene_counter * 7
                try:
                    scene, tasks = await self._generate_scene_async(
                        scene_id, tier, seed, output_dir
                    )
                    all_scenes.append(scene)
                    all_tasks.extend(tasks)
                except Exception as e:
                    import traceback
                    print(f"[WARN] Scene {scene_id} failed: {e}")
                    traceback.print_exc()
                scene_counter += 1

        # Save tasks.jsonl
        tasks_path = output_dir / "tasks.jsonl"
        with tasks_path.open("w") as f:
            for task in all_tasks:
                f.write(task.model_dump_json() + "\n")

        # Save scenes.jsonl
        scenes_path = output_dir / "scenes.jsonl"
        with scenes_path.open("w") as f:
            for scene in all_scenes:
                f.write(scene.model_dump_json() + "\n")

        return all_scenes, all_tasks

    def generate_all(
        self, output_dir: Path
    ) -> tuple[list[SceneMetadata], list[Task]]:
        """Generate total_tasks tasks across tiers, render screenshots, return metadata."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                raise RuntimeError("closed")
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        return loop.run_until_complete(self._generate_all_async(output_dir))
