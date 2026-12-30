from abc import abstractmethod

import pandas as pd
from pydantic import PositiveInt

from crypto_backtester.data import MarketView
from crypto_backtester.exceptions import MissingDataError, StrategyError
from crypto_backtester.registry import Registry, block
from crypto_backtester.strategy.reader import MarketReader

WEIGHTINGS = Registry("weighting")


class Weighting(MarketReader):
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
@block
class EqualWeight(Weighting):
    """
    This scheme makes no bet on size or risk: every asset receives the same weight.
    """

    def compute(self, view: MarketView) -> pd.Series:
        return pd.Series(1 / len(view.assets), index=view.assets)


@WEIGHTINGS.register("market_cap")
@block
class MarketCapWeight(Weighting):
    """
    This scheme follows the market: the larger the asset, the larger its weight.
    """

    def compute(self, view: MarketView) -> pd.Series:
        market_caps = view.market_caps
        if market_caps.isna().any():
            raise MissingDataError("market cap", market_caps.isna().idxmax(), view.as_of)
        return market_caps / market_caps.sum()


@WEIGHTINGS.register("inverse_volatility")
@block
class InverseVolatility(Weighting):
    """
    This scheme balances the risk instead of the capital: the calmer the asset, the larger its
    weight, so that no nervous asset drives the whole portfolio.

    :param lookback: length of the time period used to measure the volatility, in days
    :type lookback: int
    """

    lookback: PositiveInt

    @property
    def history(self) -> int:
        return self.lookback + 1

    def compute(self, view: MarketView) -> pd.Series:
        volatility = view.volatility(self.lookback)
        invalid = volatility.index[~(volatility > 0)]
        if len(invalid) > 0:
            raise StrategyError(f"No usable volatility for {', '.join(invalid)}")
        inverse = 1 / volatility
        return inverse / inverse.sum()
