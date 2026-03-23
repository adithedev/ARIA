"""
tools/github_tool.py
Searches GitHub repositories with caching.
"""
import os
import hashlib
import httpx
from . import cache

BASE_URL = "https://api.github.com/search/repositories"
_cache_hits = 0
_cache_misses = 0


async def search_repos(query: str, sort: str = "stars", limit: int = 5) -> dict:
    global _cache_hits, _cache_misses

    key = hashlib.md5(f"github:{query}:{sort}:{limit}".encode()).hexdigest()
    cached = cache.get(key)
    if cached:
        _cache_hits += 1
        cached["_cache_hit"] = True
        return cached

    _cache_misses += 1
    token = os.getenv("GITHUB_TOKEN", "")
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    params = {"q": query, "sort": sort, "order": "desc", "per_page": limit}

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(BASE_URL, params=params, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    repos = [
        {
            "name":        r.get("full_name", ""),
            "stars":       r.get("stargazers_count", 0),
            "description": r.get("description", ""),
            "url":         r.get("html_url", ""),
            "language":    r.get("language", ""),
            "forks":       r.get("forks_count", 0),
        }
        for r in data.get("items", [])
    ]

    result = {"repos": repos, "total_count": data.get("total_count", 0), "_cache_hit": False}
    cache.set(key, result)
    return result


def get_cache_stats() -> dict:
    return {"hits": _cache_hits, "misses": _cache_misses}
