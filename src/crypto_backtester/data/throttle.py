import logging
import time
from collections import deque
from collections.abc import Callable
from functools import wraps
from typing import Any

from crypto_backtester.exceptions import ApiError

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    This decorator keeps a function under the speed limit of an API. It remembers the time of
    the latest calls and, when the limit is reached, waits until the oldest one is far enough.

    :param calls: number of calls allowed per period
    :type calls: int
    :param period: length of the period, in seconds
    :type period: float
    """

    def __init__(self, calls: int, period: float = 60.0):
        self.calls = calls
        self.period = period
        self._recent: deque[float] = deque(maxlen=calls)

    def __call__(self, func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            self._wait_for_slot()
            return func(*args, **kwargs)

        return wrapper

    def _wait_for_slot(self) -> None:
        if len(self._recent) == self._recent.maxlen:
            elapsed = time.monotonic() - self._recent[0]
            if elapsed < self.period:
                pause = self.period - elapsed
                logger.info("Call limit reached, waiting %.0f seconds", pause)
                time.sleep(pause)
        self._recent.append(time.monotonic())


def reads_answer_of(service: str) -> Callable:
    """
    This decorator protects a function that reads the answer of an API. An answer that does not
    have the expected shape becomes an error of the package.

    :param service: name of the service, used in the error message
    :type service: str
    :return: the decorator to apply to the function
    :rtype: Callable
    :raises ApiError: if the answer cannot be read
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return func(*args, **kwargs)
            except (LookupError, TypeError, ValueError) as error:
                raise ApiError(f"Unexpected answer from {service}: {error!r}") from error

        return wrapper

    return decorator


def retry(times: int, wait: float, errors: tuple[type[Exception], ...]) -> Callable:
    """
    This decorator gives a function several chances to succeed. The pause doubles after each
    failure, so a busy server gets more and more time to recover.

    :param times: maximum number of attempts
    :type times: int
    :param wait: pause after the first failure, in seconds
    :type wait: float
    :param errors: errors worth another attempt, the others are raised immediately
    :type errors: tuple[type[Exception], ...]
    :return: the decorator to apply to the function
    :rtype: Callable
    :raises ApiError: if every attempt failed
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except errors as error:
                    if attempt == times:
                        raise ApiError(f"Gave up after {times} attempts: {error}") from error
                    pause = wait * 2 ** (attempt - 1)
                    logger.warning("%s, new attempt in %.0f seconds", error, pause)
                    time.sleep(pause)

        return wrapper

    return decorator
