from __future__ import annotations

from datetime import date

from pydantic import ValidationError


class BacktesterError(Exception):
    """Base exception: catch it to handle any error raised by the package."""


class ConfigError(BacktesterError):
    """The configuration provided by the user is invalid."""

    @classmethod
    def from_validation(cls, subject: str, error: ValidationError) -> ConfigError:
        """
        Build a readable error from the report of Pydantic, with one line per mistake.

        :param subject: what was being checked
        :type subject: str
        :param error: report of Pydantic
        :type error: ValidationError
        :return: the error to raise
        :rtype: ConfigError
        """
        lines = [f"Invalid {subject}"]
        for mistake in error.errors():
            location = ".".join(str(part) for part in mistake["loc"])
            lines.append(f"  {location}: {mistake['msg']}" if location else f"  {mistake['msg']}")
        return cls("\n".join(lines))


class StrategyError(BacktesterError):
    """The strategy cannot produce valid weights on this date."""


class DataError(BacktesterError):
    """Data problem, whatever the source."""


class ApiError(DataError):
    """Binance or CoinGecko could not answer."""


class MissingDataError(DataError):
    """
    A required value is missing for an asset on a given date.

    :param field: name of the missing value
    :type field: str
    :param asset: asset concerned
    :type asset: str
    :param day: date concerned
    :type day: date
    """

    def __init__(self, field: str, asset: str, day: date):
        self.field = field
        self.asset = asset
        self.day = day
        super().__init__(f"Missing {field} for {asset} on {day:%Y-%m-%d}")
