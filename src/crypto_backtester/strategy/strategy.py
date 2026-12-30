from collections.abc import Collection
from dataclasses import dataclass

import pandas as pd
from pandas.api.types import is_numeric_dtype

from crypto_backtester.data import MarketView
from crypto_backtester.exceptions import StrategyError
from crypto_backtester.strategy.constraints import TOLERANCE, Constraint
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

    @property
    def history(self) -> int:
        """
        Number of consecutive days of prices needed by the most demanding block.

        :rtype: int
        """
        return max(self.selection.history, self.weighting.history)

    def target_weights(self, view: MarketView) -> pd.Series:
        """
        Compute the weights the portfolio should have at the date of the view. The result is
        always checked, so a new block cannot break the long-only rule without an error.

        :param view: market as it is known at the current date
        :type view: MarketView
        :return: one weight per held asset, summing to 1
        :rtype: pd.Series
        :raises StrategyError: if no valid portfolio can be built
        """
        selected = self.selection.select(view)
        self._check_assets(selected, view.assets, "selection")

        weights = self.weighting.compute(view.restrict_to(list(selected)))
        self._check_weights(weights, selected, view)
        for constraint in self.constraints:
            weights = constraint.apply(weights)
            self._check_weights(weights, selected, view)
        return weights

    @staticmethod
    def _check_assets(assets: Collection[str], allowed: Collection[str], step: str) -> None:
        unknown = [asset for asset in assets if asset not in allowed]
        if unknown:
            raise StrategyError(f"The {step} uses unavailable assets: {unknown[:5]}")
        if len(assets) == 0 or len(set(assets)) < len(assets):
            raise StrategyError(f"The {step} must contain each asset once, and at least one")

    def _check_weights(
        self, weights: pd.Series, selected: Collection[str], view: MarketView
    ) -> None:
        if not isinstance(weights, pd.Series) or not is_numeric_dtype(weights):
            raise StrategyError("The weights must be a series of numbers")
        self._check_assets(weights.index, selected, "weighting")
        invalid = weights.index[~(weights >= 0)]
        if len(invalid) > 0:
            names = ", ".join(invalid[:5])
            raise StrategyError(f"Negative or missing weight on {view.as_of:%Y-%m-%d}: {names}")
        if not abs(weights.sum() - 1) <= TOLERANCE:
            raise StrategyError(
                f"The weights sum to {weights.sum():.2%} on {view.as_of:%Y-%m-%d} instead of 100%"
            )
