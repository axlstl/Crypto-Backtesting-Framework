from abc import ABC, abstractmethod

import pandas as pd


class Weighting(ABC):
    """
    A weighting scheme decides how the capital is split between the selected assets.
    """

    @abstractmethod
    def compute(self, history: pd.DataFrame) -> pd.Series:
        """
        Compute the weight of each asset from the prices known so far.

        :param history: closing prices, one row per date and one column per asset
        :type history: pd.DataFrame
        :return: one weight per asset, summing to 1
        :rtype: pd.Series
        """


class EqualWeight(Weighting):
    """
    This scheme makes no bet on size or risk: every asset recieves the same weight.
    """

    def compute(self, history: pd.DataFrame) -> pd.Series:
        assets = history.columns
        return pd.Series(1 / len(assets), index=assets)
