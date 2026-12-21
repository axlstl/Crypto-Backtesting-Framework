from abc import ABC, abstractmethod

import pandas as pd

from crypto_backtester.exceptions import StrategyError
from crypto_backtester.strategy.signals import Signal


class Selection(ABC):
    """
    A selection rule decides which assets of the universe are held at a given date.
    """

    @abstractmethod
    def select(self, history: pd.DataFrame) -> list[str]:
        """
        Choose the assets to hold from the prices known so far.

        :param history: closing prices, one row per date and one column per asset
        :type history: pd.DataFrame
        :return: names of the selected assets
        :rtype: list[str]
        :raises StrategyError: if no asset can be selected
        """


class AllAssets(Selection):
    """
    This rule does not filter anything: the whole universe is held.
    """

    def select(self, history: pd.DataFrame) -> list[str]:
        return history.columns.tolist()


class TopN(Selection):
    """
    This rule ranks the assets with a signal and holds the best ones. Assets without a valid
    score are ignored, so fewer than n assets may be held.

    :param signal: signal used to rank the assets
    :type signal: Signal
    :param n: maximum number of assets to hold
    :type n: int
    """

    def __init__(self, signal: Signal, n: int):
        self.signal = signal
        self.n = n

    def select(self, history: pd.DataFrame) -> list[str]:
        scores = self.signal.compute(history).dropna()
        if scores.empty:
            raise StrategyError(f"No asset has a valid {type(self.signal).__name__} score")
        return scores.nlargest(self.n).index.tolist()
