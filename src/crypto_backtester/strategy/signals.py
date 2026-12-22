from abc import ABC, abstractmethod

import pandas as pd

from crypto_backtester.data import MarketView


class Signal(ABC):
    """
    A signal gives a score to every asset at a given date. The higher the score, the more
    attractive the asset.
    """

    @abstractmethod
    def compute(self, view: MarketView) -> pd.Series:
        """
        Compute the score of each asset at the date of the view.

        :param view: market as it is known at the current date
        :type view: MarketView
        :return: one score per asset, NaN when the history is too short
        :rtype: pd.Series
        """


class Momentum(Signal):
    """
    This signal is trend following: it favours the assets that rose the most over a given
    time period.

    :param lookback: length of the time period, in days
    :type lookback: int
    """

    def __init__(self, lookback: int):
        self.lookback = lookback

    def compute(self, view: MarketView) -> pd.Series:
        return view.closes.pct_change(self.lookback, fill_method=None).iloc[-1]


class LowVolatility(Signal):
    """
    This signal is defensive: it favours the assets that moved the least over a given time
    period. The score is the opposite of the volatility, so the calmest assets rank first.

    :param lookback: length of the time period, in days
    :type lookback: int
    """

    def __init__(self, lookback: int):
        self.lookback = lookback

    def compute(self, view: MarketView) -> pd.Series:
        returns = view.closes.pct_change(fill_method=None)
        return -returns.rolling(self.lookback).std().iloc[-1]
