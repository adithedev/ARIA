"""
main.py — AI Operations Assistant
FastAPI backend with SSE streaming, thought logs, request history.
"""
import asyncio
import json
import time
import os
from functools import partial
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

from agents import planner, executor, verifier
from tools  import cache as cache_store
from tools.news_tool    import get_cache_stats as news_stats
from tools.github_tool  import get_cache_stats as github_stats
from tools.weather_tool import get_cache_stats as weather_stats

app = FastAPI(title="AI Ops Assistant", version="2.0.0")
app.mount("/static", StaticFiles(directory="static"), name="static")

_pool = ThreadPoolExecutor(max_workers=4)

# In-memory request history (last 10 runs)
_history: list[dict] = []


class TaskRequest(BaseModel):
    task: str


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def in_thread(fn, *args, **kwargs):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(_pool, partial(fn, *args, **kwargs))


@app.post("/run")
async def run_task(req: TaskRequest):
    task = req.task.strip()

    async def clean_stream():
        total_cost   = 0.0
        all_llm_meta = []
        start_wall   = time.perf_counter()

        # ── PLANNER ──────────────────────────────────────────────────────────
        yield sse("agent_start", {"agent": "Planner", "message": "Analyzing task and generating execution plan…"})
        try:
            planner_result = await asyncio.wait_for(in_thread(planner.run, task), timeout=60)
        except asyncio.TimeoutError:
            yield sse("error", {"agent": "Planner", "message": "Planner timed out after 60s"})
            return
        except Exception as e:
            yield sse("error", {"agent": "Planner", "message": str(e)})
            return

        plan    = planner_result["plan"]
        thought = planner_result.get("thought", "")
        meta    = planner_result["llm_meta"]
        total_cost += meta["cost_usd"]
        all_llm_meta.append(meta)

        # Stream planner's chain-of-thought
        if thought:
            yield sse("thought", {"agent": "Planner", "text": thought})

        yield sse("agent_done", {
            "agent":    "Planner",
            "plan":     plan,
            "llm_meta": meta,
            "message":  f"Plan ready — {len(plan.get('steps', []))} steps",
        })

        # ── EXECUTOR ─────────────────────────────────────────────────────────
        yield sse("agent_start", {"agent": "Executor", "message": "Executing plan steps…"})
        steps = plan.get("steps", [])
        step_results = []
        i = 0

        while i < len(steps):
            step = steps[i]

            if step.get("parallel", False):
                batch = [step]
                j = i + 1
                while j < len(steps) and steps[j].get("parallel", False):
                    batch.append(steps[j])
                    j += 1

                yield sse("step_batch_start", {
                    "steps":   [s["step"] for s in batch],
                    "message": f"Running {len(batch)} steps in parallel",
                })

                results = await asyncio.gather(*[executor._execute_step(s) for s in batch])
                for r in results:
                    step_results.append(r)
                    yield sse("step_done", {
                        "step":       r["step"],
                        "tool":       r["tool"],
                        "status":     r["status"],
                        "latency_ms": r["latency_ms"],
                        "cache_hit":  r.get("cache_hit", False),
                        "retries":    r.get("retries", 0),
                    })
                i = j

            else:
                yield sse("step_start", {
                    "step":    step["step"],
                    "tool":    step["tool"],
                    "message": f"Calling {step['tool']}…",
                })
                r = await executor._execute_step(step)
                step_results.append(r)
                yield sse("step_done", {
                    "step":       r["step"],
                    "tool":       r["tool"],
                    "status":     r["status"],
                    "latency_ms": r["latency_ms"],
                    "cache_hit":  r.get("cache_hit", False),
                    "retries":    r.get("retries", 0),
                })
                i += 1

        successful = sum(1 for r in step_results if r["status"] == "success")
        failed     = sum(1 for r in step_results if r["status"] == "failed")
        execution_result = {
            "step_results": step_results,
            "total_steps":  len(steps),
            "successful":   successful,
            "failed":       failed,
        }
        yield sse("agent_done", {
            "agent":   "Executor",
            "message": f"{successful}/{len(steps)} steps succeeded",
        })

        # ── VERIFIER ─────────────────────────────────────────────────────────
        yield sse("agent_start", {"agent": "Verifier", "message": "Validating and formatting final output…"})
        try:
            verifier_result = await asyncio.wait_for(
                in_thread(verifier.run, plan, execution_result, task),
                timeout=60
            )
        except asyncio.TimeoutError:
            yield sse("error", {"agent": "Verifier", "message": "Verifier timed out after 60s"})
            return
        except Exception as e:
            yield sse("error", {"agent": "Verifier", "message": str(e)})
            return

        meta = verifier_result["llm_meta"]
        total_cost += meta["cost_usd"]
        all_llm_meta.append(meta)
        yield sse("agent_done", {
            "agent":    "Verifier",
            "llm_meta": meta,
            "message":  "Verification complete ✓",
        })

        # ── FINAL ────────────────────────────────────────────────────────────
        wall_ms = round((time.perf_counter() - start_wall) * 1000, 1)
        final_payload = {
            "output":      verifier_result["output"],
            "cost_usd":    round(total_cost, 6),
            "wall_ms":     wall_ms,
            "llm_details": all_llm_meta,
            "cache_stats": {
                "news":    news_stats(),
                "github":  github_stats(),
                "weather": weather_stats(),
            },
        }

        # Save to history
        _history.append({
            "task":       task,
            "timestamp":  time.strftime("%H:%M:%S"),
            "cost_usd":   round(total_cost, 6),
            "wall_ms":    wall_ms,
            "complete":   round((verifier_result["output"].get("completeness_score", 0)) * 100),
        })
        if len(_history) > 10:
            _history.pop(0)

        yield sse("final", final_payload)

    return StreamingResponse(
        clean_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/stats")
async def get_stats():
    return {
        "cache":   cache_store.stats(),
        "tools":   {"news": news_stats(), "github": github_stats(), "weather": weather_stats()},
        "history": _history,
    }


@app.get("/history")
async def get_history():
    return JSONResponse(_history)


@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    with open("static/index.html", encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)), reload=True)
