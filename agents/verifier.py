"""
agents/verifier.py
Verifier Agent — validates results, formats final output.
Trims payload to stay within Groq's 12k TPM limit.
"""
import json
import re
from llm.claude_client import call_llm

SYSTEM_PROMPT = """You are the Verifier Agent. Output ONLY valid JSON — no markdown, no explanation.

Review execution results and produce a clean final answer.

Output schema:
{"summary":"1-2 sentence answer","data":{...results by topic...},"failed_steps":[{"step":int,"tool":"str","reason":"str"}],"verified":true,"completeness_score":0.0,"insights":["observation 1","observation 2"]}

Rules:
- Output ONLY JSON. No fences. No preamble.
- In "data", use clear keys like "top_repos", "ai_news", "weather_london".
- completeness_score = fraction of successful steps (e.g. 2/3 = 0.67).
- insights: 2-3 cross-data observations connecting the results.
- If a step failed, include it in failed_steps with the reason."""


def _trim_result(tool: str, result: dict) -> dict:
    """Trim API results to only essential fields to reduce token count."""
    if result is None:
        return {}

    # News: keep only 3 articles, minimal fields
    if "articles" in result:
        trimmed = []
        for a in result["articles"][:3]:
            trimmed.append({
                "title":  a.get("title", "")[:120],
                "source": a.get("source", ""),
                "url":    a.get("url", ""),
            })
        return {"articles": trimmed}

    # GitHub: keep only 5 repos, minimal fields
    if "repos" in result:
        trimmed = []
        for r in result["repos"][:5]:
            trimmed.append({
                "name":        r.get("name", ""),
                "stars":       r.get("stars", 0),
                "description": r.get("description", "")[:100],
                "language":    r.get("language", ""),
                "url":         r.get("url", ""),
            })
        return {"repos": trimmed}

    # Weather: already small, pass through
    if "temp_c" in result:
        return {k: v for k, v in result.items() if k != "_cache_hit"}

    return result


def run(plan: dict, execution: dict, task: str) -> dict:
    step_results = execution.get("step_results", [])

    # Build trimmed payload
    payload = {
        "task": task[:200],
        "results": [
            {
                "step":   r["step"],
                "tool":   r["tool"],
                "status": r["status"],
                "data":   _trim_result(r["tool"], r.get("result")) if r["status"] == "success" else None,
                "error":  str(r.get("error", ""))[:100] if r.get("error") else None,
            }
            for r in step_results
        ],
    }

    result = call_llm(
        system_prompt=SYSTEM_PROMPT,
        user_message=json.dumps(payload),
        agent_name="Verifier",
        max_tokens=900,
        temperature=0.1,
    )

    raw = result["text"].strip()
    raw = re.sub(r"^```json\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        verified_output = json.loads(raw)
    except json.JSONDecodeError:
        verified_output = {
            "summary":            "Verification completed.",
            "data":               {r["tool"]: r.get("result") for r in step_results if r["status"] == "success"},
            "failed_steps":       [{"step": r["step"], "tool": r["tool"], "reason": r.get("error", "")} for r in step_results if r["status"] != "success"],
            "verified":           execution["failed"] == 0,
            "completeness_score": execution["successful"] / max(execution["total_steps"], 1),
            "insights":           [],
        }

    # Re-attach full data for UI rendering (not sent to LLM)
    for r in step_results:
        if r["status"] == "success" and r.get("result"):
            tool = r["tool"]
            key_map = {"NewsTool": "ai_news", "GitHubTool": "top_repos", "WeatherTool": "weather"}
            # Only fill in if verifier left it sparse
            for key, val in key_map.items():
                if tool == key and val in verified_output.get("data", {}):
                    existing = verified_output["data"][val]
                    # If verifier returned minimal data, inject full result
                    if isinstance(existing, list) and len(existing) <= 2:
                        if "articles" in r["result"]:
                            verified_output["data"][val] = r["result"]["articles"]
                        elif "repos" in r["result"]:
                            verified_output["data"][val] = r["result"]["repos"]

    return {
        "output":   verified_output,
        "llm_meta": {k: v for k, v in result.items() if k != "text"},
    }
