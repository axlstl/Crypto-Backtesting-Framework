from __future__ import annotations

import pandas as pd

from crypto_backtester.exceptions import DataError, MissingDataError


class MarketView:
    """
    A market view shows the market as it was known at a given date. Later prices are cut when
    the view is created, so a strategy can never use an information that was not availible yet.

    :param closes: closing prices, one row per date in ascending order and one column per asset
    :type closes: pd.DataFrame
    :param as_of: last date that can be seen
    :type as_of: pd.Timestamp
    """

    def __init__(self, closes: pd.DataFrame, as_of: pd.Timestamp):
        self._closes = closes.loc[:as_of]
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
    def assets(self) -> list[str]:
        """
        Names of the visible assets.

        :rtype: list[str]
        """
        return self._closes.columns.tolist()

    def restrict_to(self, assets: list[str]) -> MarketView:
        """
        Keep the same date but show fewer assets.

        :param assets: names of the assets to keep
        :type assets: list[str]
        :return: a new view limited to these assets
        :rtype: MarketView
        """
        return MarketView(self._closes[assets], self._as_of)


class MarketData:
    """
    Market data holds the full history of prices, future included. Only the engine should
    handle it: strategies receive a market view instead.

    :param closes: closing prices, one row per date and one column per asset
    :type closes: pd.DataFrame
    """

    def __init__(self, closes: pd.DataFrame):
        self.closes = closes.sort_index()

    def view(self, as_of: pd.Timestamp) -> MarketView:
        """
        Show the market as it was known at a given date.

        :param as_of: last date that can be seen
        :type as_of: pd.Timestamp
        :return: the market without any later price
        :rtype: MarketView
        :raises DataError: if there is no price on this date
        """
        if as_of not in self.closes.index:
            raise DataError(f"No price on {as_of:%Y-%m-%d}")
        return MarketView(self.closes, as_of)

    def prices(self, day: pd.Timestamp, assets: list[str]) -> pd.Series:
        """
        Give the closing prices needed to value or trade some assets on a given day.

        :param day: date of the prices
        :type day: pd.Timestamp
        :param assets: names of the assets
        :type assets: list[str]
        :return: one price per asset
        :rtype: pd.Series
        :raises MissingDataError: if the price of one of the assets is missing
        """
        prices = self.closes.loc[day, assets]
        if prices.isna().any():
            raise MissingDataError("close", prices.isna().idxmax(), day)
        return prices
