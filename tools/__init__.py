"""
tools/__init__.py
Dynamic tool registry — Planner discovers available tools at runtime.
"""
from .news_tool    import search_news
from .github_tool  import search_repos
from .weather_tool import get_weather
from . import cache

# Registry: maps tool name → callable + description
TOOL_REGISTRY: dict[str, dict] = {
    "NewsTool": {
        "fn":          search_news,
        "description": "Fetch recent news articles for a query topic",
        "params":      ["query: str", "page_size: int (default 5)"],
    },
    "GitHubTool": {
        "fn":          search_repos,
        "description": "Search GitHub repositories by keyword",
        "params":      ["query: str", "sort: str (stars|forks|updated)", "limit: int (default 5)"],
    },
    "WeatherTool": {
        "fn":          get_weather,
        "description": "Get current weather for a city",
        "params":      ["city: str"],
    },
}


def registry_summary() -> str:
    lines = []
    for name, meta in TOOL_REGISTRY.items():
        lines.append(f"- {name}: {meta['description']} | params: {meta['params']}")
    return "\n".join(lines)
