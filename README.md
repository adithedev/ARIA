# ⚡ AI Ops Assistant — CodeWar 2.0
> Team Eunoia · Track: Generative AI & Agentic Systems

A production-grade multi-agent AI system that accepts natural-language tasks, decomposes them into plans, executes real API calls in parallel, and returns verified structured outputs — with a live streaming dashboard.

---

## Architecture

```
User Task (natural language)
        │
        ▼
┌─────────────────┐
│  Planner Agent  │  ← LLM: produces structured JSON plan
│  (agents/planner.py) │     dynamically discovers tools from registry
└────────┬────────┘
         │ JSON Plan
         ▼
┌─────────────────┐
│ Executor Agent  │  ← Iterates steps, calls real APIs
│ (agents/executor.py) │     parallel execution + retry logic
└────────┬────────┘
         │ Raw results
         ▼
┌─────────────────┐
│ Verifier Agent  │  ← LLM: validates, formats, auto-heals
│ (agents/verifier.py) │     cross-data insights generation
└────────┬────────┘
         │ Verified JSON
         ▼
  Streaming Dashboard (SSE)
```

## Features

### Mandatory (PS Requirements)
- ✅ Three distinct independently-prompted agents (Planner / Executor / Verifier)
- ✅ Planner constrained to valid JSON output only
- ✅ Three real third-party APIs: NewsAPI + GitHub + OpenWeatherMap
- ✅ Graceful failure handling with retry logic (3 attempts per step)
- ✅ Proper project structure: `agents/`, `tools/`, `llm/`, `main.py`

### Bonus Points (All 4)
- ✅ **Caching** — TTL-based in-memory cache for all API responses (10 min default)
- ✅ **Cost tracking** — USD cost per agent call + total per request
- ✅ **Parallel execution** — Independent steps run concurrently via `asyncio.gather`
- ✅ **UI Dashboard** — Live streaming dashboard with agent pipeline visualization

### Bonus Features (Beyond PS)
- 🧠 **Adaptive Re-planning** — Planner dynamically discovers available tools from a registry
- 📊 **Chain-of-thought visibility** — Live per-step status streamed via SSE
- ⚡ **Live progress bars** — Per-tool execution progress bars animate in real time
- 💰 **Per-agent cost breakdown** — Cost bar charts per Planner / Executor / Verifier
- 🎯 **Task templates** — 4 one-click demo scenarios
- 🔌 **Dynamic tool registry** — Tools self-register; Planner picks at runtime
- 📁 **Export** — One-click JSON export of verified output
- ✨ **Cross-data insights** — Verifier generates observations across data sources

---

## Setup

### 1. Clone and install
```bash
cd ai_ops_assistant
pip install -r requirements.txt
```

### 2. Configure API keys
```bash
cp .env.example .env
# Edit .env with your keys:
```

| Key | Where to get it | Free tier |
|-----|----------------|-----------|
| `ANTHROPIC_API_KEY` | console.anthropic.com | — |
| `NEWS_API_KEY` | newsapi.org | 100 req/day |
| `GITHUB_TOKEN` | github.com/settings/tokens | 60 req/hr unauth, 5000 auth |
| `OPENWEATHER_API_KEY` | openweathermap.org | 1000 req/day |

### 3. Run
```bash
python main.py
# Open http://localhost:8000
```

---

## Example

**Input:**
```
Find the top 5 trending AI repositories on GitHub, get the latest AI news, 
and tell me the weather in San Francisco
```

**Planner output (JSON):**
```json
{
  "task_summary": "Fetch trending AI repos, latest AI news, SF weather",
  "steps": [
    { "step": 1, "tool": "GitHubTool", "action": "search_repos",
      "parallel": true, "params": { "query": "artificial intelligence", "sort": "stars", "limit": 5 } },
    { "step": 2, "tool": "NewsTool", "action": "search_news",
      "parallel": true, "params": { "query": "AI artificial intelligence", "page_size": 5 } },
    { "step": 3, "tool": "WeatherTool", "action": "get_weather",
      "parallel": false, "params": { "city": "San Francisco" } }
  ]
}
```

**Steps 1 & 2 run in parallel. Step 3 runs after.**

**Verifier output:**
```json
{
  "summary": "Retrieved 5 trending AI repos, 5 news articles, and current SF weather.",
  "data": {
    "top_ai_repos": [...],
    "ai_news": [...],
    "weather_san_francisco": { "temp_c": 14, "condition": "Partly Cloudy", ... }
  },
  "insights": [
    "LLM-related repos dominate trending, matching the surge in AI news coverage",
    "San Francisco weather is mild — ideal conditions for the tech hub driving most of these projects"
  ],
  "verified": true,
  "completeness_score": 1.0
}
```

---

## Project Structure

```
ai_ops_assistant/
├── agents/
│   ├── __init__.py
│   ├── planner.py      ← LLM-powered plan generation
│   ├── executor.py     ← Parallel API execution with retries
│   └── verifier.py     ← LLM-powered validation & formatting
├── tools/
│   ├── __init__.py     ← Dynamic tool registry
│   ├── cache.py        ← TTL in-memory cache
│   ├── news_tool.py    ← NewsAPI.org integration
│   ├── github_tool.py  ← GitHub API integration
│   └── weather_tool.py ← OpenWeatherMap integration
├── llm/
│   ├── __init__.py
│   └── claude_client.py ← Anthropic Claude with cost tracking
├── static/
│   └── index.html      ← Live streaming dashboard
├── main.py             ← FastAPI app with SSE endpoint
├── requirements.txt
└── .env.example
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/`  | Dashboard UI |
| `POST` | `/run` | Execute task (SSE stream) |
| `GET`  | `/stats` | Cache & tool stats |

---

Built with ❤️ by Team Eunoia for CodeWar 2.0
