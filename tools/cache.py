"""
tools/cache.py
Simple in-memory TTL cache for API responses.
"""
import time
from typing import Any, Optional

_store: dict[str, tuple[Any, float]] = {}
_TTL = 600  # seconds default


def set_ttl(seconds: int):
    global _TTL
    _TTL = seconds


def get(key: str) -> Optional[Any]:
    if key in _store:
        value, expiry = _store[key]
        if time.time() < expiry:
            return value
        del _store[key]
    return None


def set(key: str, value: Any, ttl: Optional[int] = None) -> None:
    _store[key] = (value, time.time() + (ttl or _TTL))


def stats() -> dict:
    now = time.time()
    live = sum(1 for _, (_, exp) in _store.items() if exp > now)
    return {"total_keys": len(_store), "live_keys": live, "hit_rate_note": "tracked per-tool"}
