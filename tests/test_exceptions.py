from datetime import date

import pytest

from crypto_backtester.exceptions import (
    ApiError,
    BacktesterError,
    ConfigError,
    DataError,
    MissingDataError,
    StrategyError,
)


@pytest.mark.parametrize(
    "error_class", [ConfigError, StrategyError, DataError, ApiError, MissingDataError]
)
def test_every_error_belongs_to_the_package_family(error_class):
    assert issubclass(error_class, BacktesterError)


def test_missing_data_error_is_caught_as_data_error_and_keeps_details():
    with pytest.raises(DataError) as caught:
        raise MissingDataError("market cap", "BTC", date(2024, 1, 31))

    assert caught.value.asset == "BTC"
    assert str(caught.value) == "Missing market cap for BTC on 2024-01-31"
