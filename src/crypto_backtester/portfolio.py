from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Suspension:
    """
    A suspension tells that a held asset stopped trading.

    :param asset: name of the asset
    :type asset: str
    :param day: first day without a price
    :type day: pd.Timestamp
    :param last_price: price at which the position is frozen
    :type last_price: float
    :param weight: share of the portfolio stuck in the position
    :type weight: float
    """

    asset: str
    day: pd.Timestamp
    last_price: float
    weight: float


class Portfolio:
    """
    A portfolio holds quantities of assets, not weights: between two rebalancings the
    quantities stay the same and the weights drift with the prices.

    When a held asset stops trading, its position is frozen at the last known price until the
    next rebalancing. It stays frozen even if the trading resumes in the meantime, because the
    asset that comes back under the same name can be a different one.

    Every rebalancing costs a share of the traded amounts. The first purchase is free, so the
    track record starts exactly at the initial value.

    :param initial_value: cash available before the first purchase
    :type initial_value: float
    :param transaction_cost: cost of a trade, as a share of the traded amount
    :type transaction_cost: float
    """

    def __init__(self, initial_value: float, transaction_cost: float = 0.0):
        self._value = initial_value
        self._transaction_cost = transaction_cost
        self._units = pd.Series(dtype=float)
        self._prices = pd.Series(dtype=float)
        self._frozen = pd.Series(dtype=bool)
        self._suspensions: list[Suspension] = []

    @property
    def value(self) -> float:
        """
        Total value at the last known prices.

        :rtype: float
        """
        return self._value

    @property
    def assets(self) -> list[str]:
        """
        Names of the assets currently held.

        :rtype: list[str]
        """
        return self._units.index.tolist()

    @property
    def weights(self) -> pd.Series:
        """
        Share of each asset in the total value at the last known prices.

        :rtype: pd.Series
        """
        return self._units * self._prices / self._value

    @property
    def suspensions(self) -> tuple[Suspension, ...]:
        """
        Every suspension met so far, in chronological order.

        :rtype: tuple[Suspension, ...]
        """
        return tuple(self._suspensions)

    def mark_to_market(self, day: pd.Timestamp, prices: pd.Series) -> None:
        """
        Update the value with the prices of the day, without any trade.

        :param day: date of the prices
        :type day: pd.Timestamp
        :param prices: one price per asset, NaN for the assets that do not trade
        :type prices: pd.Series
        """
        prices = prices[self.assets]
        stopped = prices.isna() & ~self._frozen
        self._frozen |= stopped
        self._prices = prices.where(~self._frozen, self._prices)
        self._value = (self._units * self._prices).sum()

        weights = self.weights
        for asset in stopped.index[stopped]:
            self._suspensions.append(Suspension(asset, day, self._prices[asset], weights[asset]))

    def rebalance(self, weights: pd.Series, prices: pd.Series) -> None:
        """
        Trade to reach the target weights. The total value only loses the transaction costs,
        which are measured on the difference between the current and the target weights.

        :param weights: one target weight per asset, summing to 1
        :type weights: pd.Series
        :param prices: one price per asset
        :type prices: pd.Series
        """
        if self.assets:
            traded = weights.sub(self.weights, fill_value=0).abs().sum()
            self._value *= 1 - self._transaction_cost * traded
        self._prices = prices[weights.index]
        self._units = weights * self._value / self._prices
        self._frozen = pd.Series(False, index=weights.index)
