"""
tools/weather_tool.py
Fetches current weather via OpenWeatherMap with caching.
"""
import os
import hashlib
import httpx
from . import cache

BASE_URL = "https://api.openweathermap.org/data/2.5/weather"
_cache_hits = 0
_cache_misses = 0


async def get_weather(city: str) -> dict:
    global _cache_hits, _cache_misses

    key = hashlib.md5(f"weather:{city.lower()}".encode()).hexdigest()
    cached = cache.get(key)
    if cached:
        _cache_hits += 1
        cached["_cache_hit"] = True
        return cached

    _cache_misses += 1
    api_key = os.getenv("OPENWEATHER_API_KEY", "")

    params = {"q": city, "appid": api_key, "units": "metric"}

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(BASE_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    result = {
        "city":        data.get("name", city),
        "country":     data.get("sys", {}).get("country", ""),
        "temp_c":      data.get("main", {}).get("temp", 0),
        "feels_like":  data.get("main", {}).get("feels_like", 0),
        "condition":   data.get("weather", [{}])[0].get("description", "").title(),
        "humidity":    data.get("main", {}).get("humidity", 0),
        "wind_kmh":    round(data.get("wind", {}).get("speed", 0) * 3.6, 1),
        "_cache_hit":  False,
    }
    cache.set(key, result)
    return result


def get_cache_stats() -> dict:
    return {"hits": _cache_hits, "misses": _cache_misses}
