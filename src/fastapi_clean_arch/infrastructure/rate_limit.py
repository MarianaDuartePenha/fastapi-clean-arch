"""Token bucket em memória para rate limiting.

Limitações documentadas no README: estado é por processo; em várias réplicas o
limite efetivo é ``réplicas x capacidade``. Para produção multi-instância, trocar
por Redis (mesma porta ``RateLimiter``).
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass

from fastapi_clean_arch.application.ports import RateLimitDecision


@dataclass(slots=True)
class _Bucket:
    tokens: float
    updated_at: float


class InMemoryTokenBucketRateLimiter:
    def __init__(self, *, max_buckets: int = 10_000) -> None:
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()
        self._max_buckets = max_buckets

    def check(self, key: str, *, capacity: int, refill_per_second: float) -> RateLimitDecision:
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                if len(self._buckets) >= self._max_buckets:
                    self._evict_stale(now)
                bucket = _Bucket(tokens=float(capacity), updated_at=now)
                self._buckets[key] = bucket

            elapsed = max(0.0, now - bucket.updated_at)
            bucket.tokens = min(float(capacity), bucket.tokens + elapsed * refill_per_second)
            bucket.updated_at = now

            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return RateLimitDecision(allowed=True, retry_after_seconds=0)

            missing = 1.0 - bucket.tokens
            retry = max(1, math.ceil(missing / refill_per_second))
            return RateLimitDecision(allowed=False, retry_after_seconds=retry)

    def _evict_stale(self, now: float) -> None:
        stale_keys = [
            key for key, bucket in self._buckets.items() if now - bucket.updated_at > 3600
        ]
        for key in stale_keys:
            del self._buckets[key]
