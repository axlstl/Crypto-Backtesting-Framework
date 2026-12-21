from abc import ABC, abstractmethod

import pandas as pd


class Signal(ABC):
    """
    A signal gives a score to every asset at a given date. The higher the score, the more
    attractive the asset.
    """

    @abstractmethod
    def compute(self, history: pd.DataFrame) -> pd.Series:
        """
        Compute the score of each asset from the prices known so far.

        :param history: closing prices, one row per date and one column per asset
        :type history: pd.DataFrame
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

    def compute(self, history: pd.DataFrame) -> pd.Series:
        return history.pct_change(self.lookback, fill_method=None).iloc[-1]


class LowVolatility(Signal):
    """
    This signal is defensive: it favours the assets that moved the least over a given time
    period. The score is the opposite of the volatility, so the calmest assets rank first.

    :param lookback: length of the time period, in days
    :type lookback: int
    """

    def __init__(self, lookback: int):
        self.lookback = lookback

    def compute(self, history: pd.DataFrame) -> pd.Series:
        returns = history.pct_change(fill_method=None)
        return -returns.rolling(self.lookback).std().iloc[-1]
