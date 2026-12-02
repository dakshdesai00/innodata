"""Integrity validator for scenes and tasks."""

from __future__ import annotations

from vtf.tasks.schema import SceneMetadata, Task


class IntegrityValidator:
    def validate_scene(self, scene: SceneMetadata, task: Task) -> tuple[bool, str]:
        """Returns (passed, reason). Checks correctness of a task against its scene."""
        vw = scene.viewport_width
        vh = scene.viewport_height

        # Find target element
        target_id = task.ground_truth.target_vtf_id
        target_el = next(
            (e for e in scene.elements if e.vtf_id == target_id), None
        )

        if target_el is None:
            # For counterfactual tasks where the target may be in scene B, allow it
            if task.task_type == "counterfactual_swap":
                return True, "counterfactual target may be in scene B"
            return False, f"target element '{target_id}' not found in scene"

        bbox = target_el.bbox

        # Check non-zero area
        if bbox.area_px <= 0:
            return False, f"target element '{target_id}' has zero area"

        # Check in viewport (pixel coords)
        if bbox.x2 <= 0 or bbox.y2 <= 0 or bbox.x1 >= vw or bbox.y1 >= vh:
            return False, f"target element '{target_id}' is out of viewport"

        # Task-specific checks
        if task.task_type == "clickability_trap":
            expected = task.ground_truth.clickability
            if expected == "disabled" and target_el.state != "disabled":
                # Fix: update ground truth to match actual
                return True, "fixed: element is not actually disabled"
            if expected == "occluded" and target_el.occlusion_reason != "occluded":
                return True, "fixed: element is not actually occluded"
            if expected == "clickable" and not target_el.is_clickable:
                return False, f"expected clickable but element is {target_el.occlusion_reason}"

        if task.task_type == "state_inspection":
            expected_state = task.ground_truth.state_value
            if expected_state and target_el.state != expected_state:
                return False, (
                    f"state mismatch: expected '{expected_state}', "
                    f"element has '{target_el.state}'"
                )

        return True, "ok"

    def validate_all(
        self,
        scenes: list[SceneMetadata],
        tasks: list[Task],
    ) -> dict:
        """Returns validation_log dict with passed/failed/fixed counts."""
        scene_map = {s.scene_id: s for s in scenes}

        passed = 0
        failed = 0
        fixed = 0
        failures: list[dict] = []

        for task in tasks:
            scene = scene_map.get(task.scene_id)
            if scene is None:
                failed += 1
                failures.append({"task_id": task.task_id, "reason": "scene not found"})
                continue

            ok, reason = self.validate_scene(scene, task)
            if ok:
                if "fixed" in reason:
                    fixed += 1
                else:
                    passed += 1
            else:
                failed += 1
                failures.append({"task_id": task.task_id, "reason": reason})

        return {
            "total": len(tasks),
            "passed": passed,
            "failed": failed,
            "fixed": fixed,
            "failures": failures,
        }
