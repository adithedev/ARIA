"""
tools/news_tool.py
Fetches top news headlines via NewsAPI.org with caching.
"""
import os
import hashlib
import httpx
from . import cache

BASE_URL = "https://newsapi.org/v2/everything"
_cache_hits = 0
_cache_misses = 0


async def search_news(query: str, page_size: int = 5) -> dict:
    global _cache_hits, _cache_misses

    key = hashlib.md5(f"news:{query}:{page_size}".encode()).hexdigest()
    cached = cache.get(key)
    if cached:
        _cache_hits += 1
        cached["_cache_hit"] = True
        return cached

    _cache_misses += 1
    api_key = os.getenv("NEWS_API_KEY", "")

    params = {
        "q": query,
        "pageSize": page_size,
        "sortBy": "publishedAt",
        "language": "en",
        "apiKey": api_key,
    }

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(BASE_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    articles = [
        {
            "title":       a.get("title", ""),
            "source":      a.get("source", {}).get("name", ""),
            "published_at": a.get("publishedAt", ""),
            "url":         a.get("url", ""),
            "description": a.get("description", ""),
        }
        for a in data.get("articles", [])
    ]

    result = {"articles": articles, "total_results": data.get("totalResults", 0), "_cache_hit": False}
    cache.set(key, result)
    return result


def get_cache_stats() -> dict:
    return {"hits": _cache_hits, "misses": _cache_misses}
