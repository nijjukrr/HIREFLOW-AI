from redis.exceptions import RedisError

from backend.app.invitations.rate_limit import CandidateExchangeRateLimiter


class SharedRedisCounter:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    def eval(self, _script: str, _numkeys: int, key: str, _window: int) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]


class UnavailableRedisCounter:
    def eval(self, _script: str, _numkeys: int, *_args: object) -> int:
        raise RedisError("synthetic outage")


def test_redis_counter_is_shared_across_api_worker_instances():
    redis = SharedRedisCounter()
    first_worker = CandidateExchangeRateLimiter(
        limit=2, window_seconds=60, redis_url="redis://unused", redis_client=redis
    )
    second_worker = CandidateExchangeRateLimiter(
        limit=2, window_seconds=60, redis_url="redis://unused", redis_client=redis
    )

    assert first_worker.allow("192.0.2.10") is True
    assert second_worker.allow("192.0.2.10") is True
    assert first_worker.allow("192.0.2.10") is False
    assert all("192.0.2.10" not in key for key in redis.counts)


def test_redis_outage_falls_back_to_bounded_local_limit():
    limiter = CandidateExchangeRateLimiter(
        limit=2,
        window_seconds=60,
        redis_url="redis://unused",
        redis_client=UnavailableRedisCounter(),
    )

    assert limiter.allow("198.51.100.20") is True
    assert limiter.allow("198.51.100.20") is True
    assert limiter.allow("198.51.100.20") is False
