from abc import ABC, abstractmethod
from dataclasses import dataclass

import pandas as pd

from crypto_backtester.data import MarketView
from crypto_backtester.registry import Registry

SIGNALS = Registry("signal")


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


@SIGNALS.register("momentum")
@dataclass(frozen=True)
class Momentum(Signal):
    """
    This signal is trend following: it favours the assets that rose the most over a given
    time period.

    :param lookback: length of the time period, in days
    :type lookback: int
    """

    lookback: int

    def compute(self, view: MarketView) -> pd.Series:
        return view.closes.pct_change(self.lookback, fill_method=None).iloc[-1]


@SIGNALS.register("low_volatility")
@dataclass(frozen=True)
class LowVolatility(Signal):
    """
    This signal is defensive: it favours the assets that moved the least over a given time
    period. The score is the opposite of the volatility, so the calmest assets rank first.

    :param lookback: length of the time period, in days
    :type lookback: int
    """

    lookback: int

    def compute(self, view: MarketView) -> pd.Series:
        returns = view.closes.pct_change(fill_method=None)
        return -returns.rolling(self.lookback).std().iloc[-1]
