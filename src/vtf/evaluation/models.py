"""VLM evaluation adapters: MockVLM, OpenAI, Gemini."""

from __future__ import annotations

import json
import os
import random
import time
from typing import Any

from vtf.tasks.schema import ModelResponse, Task

# ---------------------------------------------------------------------------
# Prompt template
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are evaluating a desktop GUI screenshot. Answer ONLY with valid JSON.

For click_grounding: {"answer": [x, y]} where x,y are 0-1000 normalized coordinates
For state_inspection: {"answer": "on"} or {"answer": "off"} or {"answer": "<value>"}
For clickability_trap: {"answer": "clickable"} or {"answer": "disabled"} or {"answer": "occluded"}
For counterfactual_swap: {"answer": "<your answer>"}"""


def _build_prompt(task: Task) -> str:
    return f"""{SYSTEM_PROMPT}

Task: {task.prompt}"""


# ---------------------------------------------------------------------------
# MockVLM
# ---------------------------------------------------------------------------

_TIER_ACCURACY = {
    "tier1": 0.90,
    "tier2": 0.65,
    "tier3": 0.35,
}

_CF_NOISE_FACTOR = 0.7  # additional noise for counterfactual


class MockVLM:
    """Simulates tier-dependent degradation without an API key."""

    def __init__(self, model_name: str = "mock-vlm", seed: int = 0) -> None:
        self.model_name = model_name
        self._rng = random.Random(seed)

    def _base_accuracy(self, task: Task) -> float:
        acc = _TIER_ACCURACY.get(task.tier, 0.5)
        if task.task_type == "counterfactual_swap":
            acc *= _CF_NOISE_FACTOR
        return acc

    def _correct_answer(self, task: Task) -> str:
        gt = task.ground_truth
        if task.task_type == "click_grounding":
            if gt.click_coords:
                return json.dumps({"answer": gt.click_coords})
            return '{"answer": [500, 400]}'

        if task.task_type == "state_inspection":
            return json.dumps({"answer": gt.state_value or "on"})

        if task.task_type == "clickability_trap":
            return json.dumps({"answer": gt.clickability or "clickable"})

        if task.task_type == "counterfactual_swap":
            return json.dumps({"answer": gt.cf_scene_a_answer or "on"})

        return '{"answer": "unknown"}'

    def _wrong_answer(self, task: Task) -> str:
        gt = task.ground_truth
        if task.task_type == "click_grounding":
            # Return coords off-target
            jitter = self._rng.randint(100, 400)
            cx = max(0, min(1000, (gt.click_coords[0] if gt.click_coords else 500) + jitter))
            cy = max(0, min(1000, (gt.click_coords[1] if gt.click_coords else 400) + jitter))
            return json.dumps({"answer": [cx, cy]})

        if task.task_type == "state_inspection":
            current = (gt.state_value or "on").lower()
            wrong = "off" if current == "on" else "on"
            return json.dumps({"answer": wrong})

        if task.task_type == "clickability_trap":
            options = ["clickable", "disabled", "occluded"]
            current = gt.clickability or "clickable"
            wrong = self._rng.choice([o for o in options if o != current])
            return json.dumps({"answer": wrong})

        if task.task_type == "counterfactual_swap":
            # Return scene B answer (wrong for A)
            return json.dumps({"answer": gt.cf_scene_b_answer or "off"})

        return '{"answer": "wrong"}'

    def evaluate(self, task: Task, is_blind: bool = False) -> ModelResponse:
        t0 = time.time()
        acc = self._base_accuracy(task)
        if is_blind:
            acc *= 0.4  # blind baseline much worse

        correct = self._rng.random() < acc
        raw = self._correct_answer(task) if correct else self._wrong_answer(task)

        latency_ms = self._rng.uniform(50, 200)
        # Don't append -blind suffix if model_name already indicates blindness
        suffix = "-blind" if (is_blind and "blind" not in self.model_name.lower()) else ""
        return ModelResponse(
            model_name=self.model_name + suffix,
            raw_response=raw,
            parsed_answer=None,
            latency_ms=latency_ms,
            is_blind=is_blind,
        )

    async def evaluate_async(self, task: Task, is_blind: bool = False) -> ModelResponse:
        return self.evaluate(task, is_blind)


# ---------------------------------------------------------------------------
# OpenAI adapter
# ---------------------------------------------------------------------------

class OpenAIAdapter:
    def __init__(self, model: str = "gpt-4o-mini", api_key: str | None = None) -> None:
        self.model = model
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")

    async def evaluate(self, task: Task, is_blind: bool = False) -> ModelResponse:
        import base64
        import httpx

        t0 = time.time()
        prompt = _build_prompt(task)

        messages: list[dict] = []
        if not is_blind and task.screenshot_path:
            try:
                with open(task.screenshot_path, "rb") as f:
                    img_b64 = base64.b64encode(f.read()).decode()
                messages.append({
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
                        {"type": "text", "text": prompt},
                    ],
                })
            except Exception:
                messages.append({"role": "user", "content": prompt})
        else:
            messages.append({"role": "user", "content": prompt})

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={"model": self.model, "messages": messages, "max_tokens": 200},
                )
                resp.raise_for_status()
                raw = resp.json()["choices"][0]["message"]["content"]
        except Exception as e:
            raw = f'{{"answer": "error", "error": "{str(e)[:80]}"}}'

        latency_ms = (time.time() - t0) * 1000
        return ModelResponse(
            model_name=self.model + ("-blind" if is_blind else ""),
            raw_response=raw,
            latency_ms=latency_ms,
            is_blind=is_blind,
        )


# ---------------------------------------------------------------------------
# Gemini adapter
# ---------------------------------------------------------------------------

class GeminiAdapter:
    def __init__(self, model: str = "gemini-2.5-flash", api_key: str | None = None) -> None:
        self.model = model
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")

    async def evaluate(self, task: Task, is_blind: bool = False) -> ModelResponse:
        import base64
        import httpx

        t0 = time.time()
        prompt = _build_prompt(task)

        parts: list[dict] = []
        if not is_blind and task.screenshot_path:
            try:
                with open(task.screenshot_path, "rb") as f:
                    img_b64 = base64.b64encode(f.read()).decode()
                parts.append({
                    "inline_data": {"mime_type": "image/png", "data": img_b64}
                })
            except Exception:
                pass

        parts.append({"text": prompt})

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    url,
                    json={"contents": [{"parts": parts}]},
                )
                resp.raise_for_status()
                data = resp.json()
                raw = data["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            raw = f'{{"answer": "error", "error": "{str(e)[:80]}"}}'

        latency_ms = (time.time() - t0) * 1000
        return ModelResponse(
            model_name=self.model + ("-blind" if is_blind else ""),
            raw_response=raw,
            latency_ms=latency_ms,
            is_blind=is_blind,
        )


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_model(name: str, cfg: Any) -> Any:
    """Factory: returns appropriate adapter based on name and env vars."""
    eval_mode = getattr(cfg.eval, "evaluation_mode", "mock_if_no_key")

    if eval_mode == "mock_only" or name == "mock-vlm":
        return MockVLM(model_name=name)

    if "gpt" in name.lower() or "openai" in name.lower():
        api_key = os.getenv("OPENAI_API_KEY", "")
        if eval_mode == "mock_if_no_key" and not api_key:
            return MockVLM(model_name=name)
        return OpenAIAdapter(model=name, api_key=api_key)

    if "gemini" in name.lower():
        api_key = os.getenv("GEMINI_API_KEY", "")
        if eval_mode == "mock_if_no_key" and not api_key:
            return MockVLM(model_name=name)
        return GeminiAdapter(model=name, api_key=api_key)

    # Default fallback
    return MockVLM(model_name=name)
