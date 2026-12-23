from dataclasses import dataclass

import pandas as pd

from crypto_backtester.data import MarketView
from crypto_backtester.strategy.constraints import Constraint
from crypto_backtester.strategy.selection import Selection
from crypto_backtester.strategy.weighting import Weighting


@dataclass(frozen=True)
class Strategy:
    """
    A strategy is an assembly of independent blocks: a selection rule chooses the assets, a
    weighting scheme splits the capital between them, then the constraints adjust the result
    one after the other.

    :param selection: rule that chooses the assets to hold
    :type selection: Selection
    :param weighting: scheme that splits the capital between the selected assets
    :type weighting: Weighting
    :param constraints: rules applied to the weights, in the given order
    :type constraints: tuple[Constraint, ...]
    """

    selection: Selection
    weighting: Weighting
    constraints: tuple[Constraint, ...] = ()

    def target_weights(self, view: MarketView) -> pd.Series:
        """
        Compute the weights the portfolio should have at the date of the view.

        :param view: market as it is known at the current date
        :type view: MarketView
        :return: one weight per held asset, summing to 1
        :rtype: pd.Series
        :raises StrategyError: if no valid portfolio can be built
        """
        selected = self.selection.select(view)
        weights = self.weighting.compute(view.restrict_to(selected))
        for constraint in self.constraints:
            weights = constraint.apply(weights)
        return weights
