import pytest

from crypto_backtester.data.throttle import RateLimiter, retry
from crypto_backtester.exceptions import ApiError


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.pauses = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.pauses.append(seconds)
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr("crypto_backtester.data.throttle.time", clock)
    return clock


def test_rate_limiter_never_exceeds_the_limit(clock):
    calls = []

    @RateLimiter(calls=5, period=60)
    def call():
        calls.append(clock.now)
        clock.now += 1

    for _ in range(12):
        call()

    assert all(calls[i + 5] - calls[i] >= 60 for i in range(len(calls) - 5))


def test_a_wait_is_announced(clock, caplog):
    @RateLimiter(calls=1, period=60)
    def call():
        return None

    with caplog.at_level("INFO"):
        call()
        assert caplog.messages == []
        call()
    assert caplog.messages == ["Call limit reached, waiting 60 seconds"]


def test_retry_doubles_the_pause_until_success(clock):
    answers = [ConnectionError(), ConnectionError(), "ok"]

    @retry(times=4, wait=5, errors=(ConnectionError,))
    def call():
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert call() == "ok"
    assert clock.pauses == [5, 10]


def test_retry_gives_up_with_an_api_error(clock):
    @retry(times=3, wait=5, errors=(ConnectionError,))
    def call():
        raise ConnectionError("busy")

    with pytest.raises(ApiError, match="3 attempts"):
        call()


def test_retry_does_not_insist_on_other_errors(clock):
    @retry(times=3, wait=5, errors=(ConnectionError,))
    def call():
        raise KeyError("unknown")

    with pytest.raises(KeyError):
        call()
    assert clock.pauses == []


def test_every_attempt_goes_through_the_limiter(clock):
    attempts = []

    @retry(times=3, wait=1, errors=(ConnectionError,))
    @RateLimiter(calls=2, period=60)
    def call():
        attempts.append(clock.now)
        raise ConnectionError

    with pytest.raises(ApiError):
        call()
    assert attempts[2] - attempts[0] >= 60
