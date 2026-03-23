"""
llm/claude_client.py
Groq LLM client with token cost tracking per agent call.
Using llama-3.3-70b-versatile — free tier, extremely fast.
"""
import os
import time
from typing import Optional
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# Groq pricing per 1M tokens (llama-3.3-70b-versatile)
COST_PER_1M_INPUT  = 0.59   # USD
COST_PER_1M_OUTPUT = 0.79   # USD

_client: Optional[Groq] = None

def get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    return _client


def call_llm(
    system_prompt: str,
    user_message: str,
    agent_name: str = "unknown",
    max_tokens: int = 2048,
    temperature: float = 0.2,
) -> dict:
    client = get_client()
    start = time.perf_counter()

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        max_tokens=max_tokens,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_message},
        ],
    )

    latency_ms    = (time.perf_counter() - start) * 1000
    input_tokens  = response.usage.prompt_tokens
    output_tokens = response.usage.completion_tokens
    cost_usd = (
        (input_tokens  / 1_000_000) * COST_PER_1M_INPUT +
        (output_tokens / 1_000_000) * COST_PER_1M_OUTPUT
    )

    return {
        "text":       response.choices[0].message.content,
        "usage":      {"input_tokens": input_tokens, "output_tokens": output_tokens},
        "cost_usd":   round(cost_usd, 6),
        "latency_ms": round(latency_ms, 1),
        "agent":      agent_name,
    }
