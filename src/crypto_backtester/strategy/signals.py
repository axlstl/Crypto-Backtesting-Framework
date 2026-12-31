from abc import abstractmethod

import pandas as pd
from pydantic import PositiveInt

from crypto_backtester.data import MarketView
from crypto_backtester.registry import Registry, block
from crypto_backtester.strategy.reader import MarketReader

SIGNALS = Registry("signal")


class Signal(MarketReader):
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
@block
class Momentum(Signal):
    """
    This signal compares the assets with each other: it favours those that rose the most over a
    given time period, even if the whole market falls.

    :param lookback: length of the time period, in days
    :type lookback: int
    """

    lookback: PositiveInt

    @property
    def history(self) -> int:
        return self.lookback + 1

    def compute(self, view: MarketView) -> pd.Series:
        return view.closes.pct_change(self.lookback, fill_method=None).iloc[-1]


@SIGNALS.register("mean_reversion")
@block
class MeanReversion(Signal):
    """
    This signal bets on a return to normal: it favours the assets whose price is the furthest
    below its recent average. The distance is measured in standard deviations, so a calm asset
    and a nervous one can be compared.

    :param lookback: number of daily prices in the average
    :type lookback: int
    """

    lookback: PositiveInt

    @property
    def history(self) -> int:
        return self.lookback

    def compute(self, view: MarketView) -> pd.Series:
        window = view.closes.tail(self.lookback).rolling(self.lookback)
        return ((window.mean() - view.closes) / window.std()).iloc[-1]


@SIGNALS.register("low_volatility")
@block
class LowVolatility(Signal):
    """
    This signal is defensive: it favours the assets that moved the least over a given time
    period. The score is the opposite of the volatility, so the calmest assets rank first.

    :param lookback: length of the time period, in days
    :type lookback: int
    """

    lookback: PositiveInt

    @property
    def history(self) -> int:
        return self.lookback + 1

    def compute(self, view: MarketView) -> pd.Series:
        return -view.volatility(self.lookback)


@SIGNALS.register("market_cap")
@block
class MarketCap(Signal):
    """
    This signal ranks the assets by size: it favours the largest market caps, as a market
    index does.
    """

    def compute(self, view: MarketView) -> pd.Series:
        return view.market_caps
