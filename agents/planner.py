"""
agents/planner.py
Planner Agent — decomposes task into JSON plan with chain-of-thought log.
"""
import json
import re
from llm.claude_client import call_llm
from tools import registry_summary

SYSTEM_PROMPT = """You are the Planner Agent in a multi-agent AI system. Output ONLY valid JSON.

Available tools:
{tools}

Rules:
1. Output ONLY valid JSON. No markdown fences. No explanation outside JSON.
2. Mark independent steps "parallel": true so Executor runs them concurrently.
3. Use minimum steps needed.
4. In "thought", briefly explain your reasoning (1-2 sentences).

Schema:
{{"thought":"your reasoning here","task_summary":"brief summary","steps":[{{"step":1,"tool":"ToolName","action":"action","parallel":false,"params":{{"key":"value"}},"rationale":"why"}}]}}"""


def run(task: str) -> dict:
    tools_desc = registry_summary()
    system = SYSTEM_PROMPT.format(tools=tools_desc)

    result = call_llm(
        system_prompt=system,
        user_message=f"Task: {task}",
        agent_name="Planner",
        max_tokens=600,
        temperature=0.1,
    )

    raw = result["text"].strip()
    raw = re.sub(r"^```json\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        plan = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"Planner produced invalid JSON: {e}\nRaw:\n{raw}")

    return {
        "plan":     plan,
        "thought":  plan.pop("thought", ""),
        "llm_meta": {k: v for k, v in result.items() if k != "text"},
    }
