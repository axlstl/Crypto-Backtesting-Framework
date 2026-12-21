from datetime import date


class BacktesterError(Exception):
    """Base exception: catch it to handle any error raised by the package."""


class ConfigError(BacktesterError):
    """The configuration provided by the user is invalid."""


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
