from collections.abc import Iterable

import pandas as pd

from crypto_backtester.data import MarketData
from crypto_backtester.portfolio import Portfolio
from crypto_backtester.result import BacktestResult
from crypto_backtester.strategy import Strategy


class Backtester:
    """
    The backtester moves time forward: it asks the strategy for its weights on rebalancing
    dates and follows the portfolio every day in between.

    :param market: full price history
    :type market: MarketData
    :param strategy: strategy to test
    :type strategy: Strategy
    :param initial_value: value of the portfolio on the first day
    :type initial_value: float
    :param transaction_cost: cost of a trade, as a share of the traded amount
    :type transaction_cost: float
    """

    def __init__(
        self,
        market: MarketData,
        strategy: Strategy,
        initial_value: float = 100.0,
        transaction_cost: float = 0.0,
    ):
        self.market = market
        self.strategy = strategy
        self.initial_value = initial_value
        self.transaction_cost = transaction_cost

    def run(self, rebalancing_dates: Iterable[pd.Timestamp]) -> BacktestResult:
        """
        Run the strategy from the first rebalancing date to the end of the price history.

        A decision taken at a close is traded at this same close, so the new weights earn
        their first return on the next day.

        :param rebalancing_dates: dates on which the strategy is asked for its weights
        :type rebalancing_dates: Iterable[pd.Timestamp]
        :return: everything produced during the run
        :rtype: BacktestResult
        :raises DataError: if the market has no price at all on one of the days
        :raises StrategyError: if the strategy cannot build a valid portfolio
        """
        targets = {
            day: self.strategy.target_weights(self.market.view(day)) for day in rebalancing_dates
        }
        portfolio = Portfolio(self.initial_value, self.transaction_cost)
        values = {}
        effective_weights = {}

        for day in self.market.closes.loc[min(targets) :].index:
            prices = self.market.prices(day)
            if portfolio.assets:
                portfolio.mark_to_market(day, prices)
            if day in targets:
                portfolio.rebalance(targets[day], prices)
            values[day] = portfolio.value
            effective_weights[day] = portfolio.weights

        return BacktestResult(
            track_record=pd.Series(values, name="track_record"),
            target_weights=pd.DataFrame(targets).T.fillna(0.0),
            effective_weights=pd.DataFrame(effective_weights).T.fillna(0.0),
            suspensions=portfolio.suspensions,
        )
