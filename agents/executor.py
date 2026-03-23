"""
agents/executor.py
Executor Agent — runs each plan step, calling real tools/APIs.
Supports parallel execution of independent steps and retry logic.
"""
import asyncio
import time
from typing import Any
from tools import TOOL_REGISTRY

MAX_RETRIES = 3
RETRY_DELAY = 1.5  # seconds


async def _execute_step(step: dict) -> dict:
    """Execute a single plan step with retries."""
    tool_name  = step.get("tool", "")
    action     = step.get("action", "")
    params     = step.get("params", {})
    step_num   = step.get("step", 0)
    rationale  = step.get("rationale", "")

    if tool_name not in TOOL_REGISTRY:
        return {
            "step":    step_num,
            "tool":    tool_name,
            "action":  action,
            "status":  "error",
            "error":   f"Tool '{tool_name}' not found in registry",
            "result":  None,
            "retries": 0,
            "latency_ms": 0,
        }

    fn = TOOL_REGISTRY[tool_name]["fn"]
    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            start = time.perf_counter()
            result = await fn(**params)
            latency_ms = round((time.perf_counter() - start) * 1000, 1)
            return {
                "step":       step_num,
                "tool":       tool_name,
                "action":     action,
                "rationale":  rationale,
                "status":     "success",
                "result":     result,
                "retries":    attempt - 1,
                "latency_ms": latency_ms,
                "cache_hit":  result.get("_cache_hit", False),
            }
        except Exception as e:
            last_error = str(e)
            if attempt < MAX_RETRIES:
                await asyncio.sleep(RETRY_DELAY)

    return {
        "step":       step_num,
        "tool":       tool_name,
        "action":     action,
        "rationale":  rationale,
        "status":     "failed",
        "error":      last_error,
        "result":     None,
        "retries":    MAX_RETRIES,
        "latency_ms": 0,
    }


async def run(plan: dict) -> dict:
    """
    Execute the plan. Parallel steps run concurrently.
    Returns list of step results.
    """
    steps = plan.get("steps", [])

    # Group steps: collect consecutive parallel batches
    results = []
    i = 0
    while i < len(steps):
        step = steps[i]
        if step.get("parallel", False):
            # Collect all consecutive parallel steps
            batch = [step]
            j = i + 1
            while j < len(steps) and steps[j].get("parallel", False):
                batch.append(steps[j])
                j += 1
            # Run batch concurrently
            batch_results = await asyncio.gather(*[_execute_step(s) for s in batch])
            results.extend(batch_results)
            i = j
        else:
            result = await _execute_step(step)
            results.append(result)
            i += 1

    return {
        "step_results": results,
        "total_steps":  len(steps),
        "successful":   sum(1 for r in results if r["status"] == "success"),
        "failed":       sum(1 for r in results if r["status"] == "failed"),
    }
