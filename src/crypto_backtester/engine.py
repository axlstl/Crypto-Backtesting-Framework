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
    """

    def __init__(self, market: MarketData, strategy: Strategy, initial_value: float = 100.0):
        self.market = market
        self.strategy = strategy
        self.initial_value = initial_value

    def run(self, rebalancing_dates: Iterable[pd.Timestamp]) -> BacktestResult:
        """
        Run the strategy from the first rebalancing date to the end of the price history.

        A decision taken at a close is traded at this same close, so the new weights earn
        their first return on the next day.

        :param rebalancing_dates: dates on which the strategy is asked for its weights
        :type rebalancing_dates: Iterable[pd.Timestamp]
        :return: track record, target weights and effective weights
        :rtype: BacktestResult
        :raises DataError: if a price needed by the backtest is missing
        :raises StrategyError: if the strategy cannot build a valid portfolio
        """
        targets = {
            day: self.strategy.target_weights(self.market.view(day)) for day in rebalancing_dates
        }
        portfolio = Portfolio(self.initial_value)
        values = {}
        effective_weights = {}

        for day in self.market.closes.loc[min(targets) :].index:
            if portfolio.assets:
                portfolio.mark_to_market(self.market.prices(day, portfolio.assets))
            if day in targets:
                weights = targets[day]
                portfolio.rebalance(weights, self.market.prices(day, weights.index.tolist()))
            values[day] = portfolio.value
            effective_weights[day] = portfolio.weights

        return BacktestResult(
            track_record=pd.Series(values, name="track_record"),
            target_weights=pd.DataFrame(targets).T.fillna(0.0),
            effective_weights=pd.DataFrame(effective_weights).T.fillna(0.0),
        )
