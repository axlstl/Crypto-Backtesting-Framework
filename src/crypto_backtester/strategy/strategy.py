from collections.abc import Sequence

import pandas as pd

from crypto_backtester.data import MarketView
from crypto_backtester.strategy.constraints import Constraint
from crypto_backtester.strategy.selection import Selection
from crypto_backtester.strategy.weighting import Weighting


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
    :type constraints: Sequence[Constraint]
    """

    def __init__(
        self,
        selection: Selection,
        weighting: Weighting,
        constraints: Sequence[Constraint] = (),
    ):
        self.selection = selection
        self.weighting = weighting
        self.constraints = tuple(constraints)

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
