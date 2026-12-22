import pandas as pd


class Portfolio:
    """
    A portfolio holds quantities of assets, not weights: between two rebalancings the
    quantities stay the same and the weights drift with the prices.

    :param initial_value: cash available before the first purchase
    :type initial_value: float
    """

    def __init__(self, initial_value: float):
        self._value = initial_value
        self._units = pd.Series(dtype=float)
        self._prices = pd.Series(dtype=float)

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

    def mark_to_market(self, prices: pd.Series) -> None:
        """
        Update the value with new prices, without any trade.

        :param prices: one price per held asset
        :type prices: pd.Series
        """
        self._prices = prices
        self._value = (self._units * prices).sum()

    def rebalance(self, weights: pd.Series, prices: pd.Series) -> None:
        """
        Trade to reach the target weights. The total value does not change.

        :param weights: one target weight per asset, summing to 1
        :type weights: pd.Series
        :param prices: one price per asset to hold
        :type prices: pd.Series
        """
        self._prices = prices
        self._units = weights * self._value / prices
