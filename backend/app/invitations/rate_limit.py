import hashlib
import threading
import time
from collections import defaultdict, deque
from typing import Protocol

from redis import Redis
from redis.exceptions import RedisError


class RedisCounter(Protocol):
    def eval(self, script: str, numkeys: int, *keys_and_args: object) -> object: ...


_INCREMENT_WITH_EXPIRY = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


class CandidateExchangeRateLimiter:
    """Shared Redis limiter with a bounded process-local fallback during Redis outages."""

    def __init__(
        self,
        *,
        limit: int,
        window_seconds: int,
        redis_url: str,
        redis_client: RedisCounter | None = None,
    ) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._redis = redis_client or Redis.from_url(
            redis_url,
            socket_connect_timeout=0.2,
            socket_timeout=0.2,
            decode_responses=True,
        )
        self._local: dict[str, deque[float]] = defaultdict(deque)
        self._local_lock = threading.Lock()
        self._redis_retry_after = 0.0

    @staticmethod
    def _key(client_key: str) -> str:
        digest = hashlib.sha256(client_key.encode("utf-8")).hexdigest()
        return f"hireflow:candidate-exchange:{digest}"

    def _allow_local(self, key: str, now: float) -> bool:
        with self._local_lock:
            attempts = self._local[key]
            cutoff = now - self.window_seconds
            while attempts and attempts[0] <= cutoff:
                attempts.popleft()
            if len(attempts) >= self.limit:
                return False
            attempts.append(now)
            return True

    def allow(self, client_key: str) -> bool:
        key = self._key(client_key)
        now = time.monotonic()
        if now >= self._redis_retry_after:
            try:
                count = int(
                    self._redis.eval(
                        _INCREMENT_WITH_EXPIRY,
                        1,
                        key,
                        self.window_seconds,
                    )
                )
                return count <= self.limit
            except (RedisError, OSError, ValueError, TypeError):
                # Avoid a Redis connection attempt on every abusive request while preserving
                # per-process protection until the shared backend is reachable again.
                self._redis_retry_after = now + min(5, self.window_seconds)
        return self._allow_local(key, now)
