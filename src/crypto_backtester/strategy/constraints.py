from abc import ABC, abstractmethod
from typing import Annotated

import pandas as pd
from pydantic import Field

from crypto_backtester.exceptions import StrategyError
from crypto_backtester.registry import Registry, block

CONSTRAINTS = Registry("constraint")
TOLERANCE = 1e-9


class Constraint(ABC):
    """
    A constraint adjusts the target weights so that the portfolio respects a given rule.
    """

    @abstractmethod
    def apply(self, weights: pd.Series) -> pd.Series:
        """
        Adjust the weights to respect the rule.

        :param weights: one weight per asset, summing to 1
        :type weights: pd.Series
        :return: adjusted weights, still summing to 1
        :rtype: pd.Series
        :raises StrategyError: if the rule cannot be respected
        """


@CONSTRAINTS.register("max_weight")
@block
class MaxWeight(Constraint):
    """
    This constraint limits concentration: no asset can weigh more than a given limit. The
    excess is shared proportionally between the other assets.

    :param limit: highest weight allowed for a single asset
    :type limit: float
    """

    limit: Annotated[float, Field(gt=0, le=1)]

    def apply(self, weights: pd.Series) -> pd.Series:
        held = weights[weights > 0]
        if self.limit * len(held) < 1 - TOLERANCE:
            raise StrategyError(f"{len(held)} assets capped at {self.limit:.0%} cannot sum to 100%")

        result = held.copy()
        capped = pd.Series(False, index=held.index)
        while (result > self.limit + TOLERANCE).any():
            capped |= result > self.limit
            free = held[~capped]
            result[capped] = self.limit
            result[~capped] = free / free.sum() * (1 - self.limit * capped.sum())
        return result
