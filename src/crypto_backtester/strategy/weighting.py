from abc import ABC, abstractmethod
from dataclasses import dataclass

import pandas as pd

from crypto_backtester.data import MarketView
from crypto_backtester.registry import Registry

WEIGHTINGS = Registry("weighting")


class Weighting(ABC):
    """
    A weighting scheme decides how the capital is split between the selected assets.
    """

    @abstractmethod
    def compute(self, view: MarketView) -> pd.Series:
        """
        Compute the weight of each asset at the date of the view.

        :param view: market as it is known at the current date
        :type view: MarketView
        :return: one weight per asset, summing to 1
        :rtype: pd.Series
        """


@WEIGHTINGS.register("equal")
@dataclass(frozen=True)
class EqualWeight(Weighting):
    """
    This scheme makes no bet on size or risk: every asset recieves the same weight.
    """

    def compute(self, view: MarketView) -> pd.Series:
        return pd.Series(1 / len(view.assets), index=view.assets)
