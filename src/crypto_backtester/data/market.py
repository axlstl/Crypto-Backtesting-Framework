from __future__ import annotations

import logging
from collections.abc import Callable
from functools import cached_property

import pandas as pd

from crypto_backtester.exceptions import DataError

logger = logging.getLogger(__name__)


class MarketView:
    """
    A market view shows the market as it was known at a given date. Later values are cut when
    the view is created, so a strategy can never use information that was not available yet.

    :param closes: closing prices, one row per date in ascending order and one column per asset
    :type closes: pd.DataFrame
    :param load_market_caps: function that gives the market caps known so far, only called if a
        strategy asks for them
    :type load_market_caps: Callable[[], pd.DataFrame]
    :param as_of: last date that can be seen
    :type as_of: pd.Timestamp
    """

    def __init__(
        self,
        closes: pd.DataFrame,
        load_market_caps: Callable[[], pd.DataFrame],
        as_of: pd.Timestamp,
    ):
        self._closes = closes.loc[:as_of]
        self._load_market_caps = load_market_caps
        self._as_of = as_of

    @property
    def as_of(self) -> pd.Timestamp:
        """
        Last date that can be seen.

        :rtype: pd.Timestamp
        """
        return self._as_of

    @property
    def closes(self) -> pd.DataFrame:
        """
        Closing prices known so far, one row per date and one column per asset.

        :rtype: pd.DataFrame
        """
        return self._closes

    @property
    def market_caps(self) -> pd.Series:
        """
        Market cap of each asset at the date of the view, NaN when it is unknown.

        :rtype: pd.Series
        :raises DataError: if no market cap is known at this date
        """
        market_caps = self._load_market_caps().iloc[-1]
        if market_caps.isna().all():
            raise DataError(f"No market cap is known on {self._as_of:%Y-%m-%d}")
        return market_caps

    @property
    def assets(self) -> list[str]:
        """
        Names of the visible assets.

        :rtype: list[str]
        """
        return self._closes.columns.tolist()

    def volatility(self, lookback: int) -> pd.Series:
        """
        Measure the daily volatility of each asset over the latest returns.

        :param lookback: number of daily returns used
        :type lookback: int
        :return: one volatility per asset, NaN when the history is too short
        :rtype: pd.Series
        """
        returns = self._closes.pct_change(fill_method=None)
        return returns.rolling(lookback).std().iloc[-1]

    def restrict_to(self, assets: list[str]) -> MarketView:
        """
        Keep the same date but show fewer assets.

        :param assets: names of the assets to keep
        :type assets: list[str]
        :return: a new view limited to these assets
        :rtype: MarketView
        """
        return MarketView(
            self._closes[assets], lambda: self._load_market_caps()[assets], self._as_of
        )


class MarketData:
    """
    Market data holds the full history of the market, future included. Only the engine should
    handle it: strategies receive a market view instead.

    It also decides which assets can enter the universe. An asset needs a price on each of the
    latest days, so a new asset has to wait and an asset whose trading stopped has to start
    again from zero.

    :param closes: closing prices, one row per day and one column per asset
    :type closes: pd.DataFrame
    :param min_history: number of consecutive days with a price needed to enter the universe
    :type min_history: int
    :param load_market_caps: function that loads the market caps, called once and only if a
        strategy asks for them
    :type load_market_caps: Callable[[], pd.DataFrame]
    """

    def __init__(
        self,
        closes: pd.DataFrame,
        min_history: int = 1,
        load_market_caps: Callable[[], pd.DataFrame] = pd.DataFrame,
    ):
        self.closes = closes.sort_index()
        self.min_history = min_history
        self._load_market_caps = load_market_caps

    @cached_property
    def market_caps(self) -> pd.DataFrame:
        """
        Market caps with the same rows and columns as the prices, NaN when they are unknown.

        :rtype: pd.DataFrame
        """
        logger.info("Loading the market caps of %d assets", len(self.closes.columns))
        market_caps = self._load_market_caps()
        return market_caps.reindex(index=self.closes.index, columns=self.closes.columns)

    def view(self, as_of: pd.Timestamp) -> MarketView:
        """
        Show the market as it was known at a given date, limited to the eligible assets.

        :param as_of: last date that can be seen
        :type as_of: pd.Timestamp
        :return: the market without any later value
        :rtype: MarketView
        :raises DataError: if there is no price on this date or if no asset is eligible
        """
        self._check_day(as_of)
        window = self.closes.loc[:as_of].tail(self.min_history)
        eligible = window.columns[window.notna().all()]
        if len(window) < self.min_history or eligible.empty:
            raise DataError(f"No asset has {self.min_history} days of prices on {as_of:%Y-%m-%d}")
        return MarketView(
            self.closes[eligible], lambda: self.market_caps.loc[:as_of, eligible], as_of
        )

    def prices(self, day: pd.Timestamp) -> pd.Series:
        """
        Give the closing prices of a day. One missing price means that an asset does not trade,
        but a day without any price means that the data itself is incomplete.

        :param day: date of the prices
        :type day: pd.Timestamp
        :return: one price per asset, NaN for the assets that do not trade
        :rtype: pd.Series
        :raises DataError: if there is no price at all on this day
        """
        self._check_day(day)
        return self.closes.loc[day]

    def _check_day(self, day: pd.Timestamp) -> None:
        if day not in self.closes.index or self.closes.loc[day].isna().all():
            raise DataError(f"No price on {day:%Y-%m-%d}")
