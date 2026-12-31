import logging
from dataclasses import replace
from functools import partial
from typing import Any

import pandas as pd

from crypto_backtester.config import BacktestSettings
from crypto_backtester.data import MarketData
from crypto_backtester.engine import Backtester
from crypto_backtester.result import BacktestResult

logger = logging.getLogger(__name__)


def run_backtest(config: dict[str, Any]) -> BacktestResult:
    """
    Run a backtest from its configuration. This is the only entry point of the package.

    :param config: description of the backtest, see the README for every key
    :type config: dict[str, Any]
    :return: track record, weights, metrics and suspensions
    :rtype: BacktestResult
    :raises BacktesterError: if the configuration, the data or the strategy is not valid
    """
    settings = BacktestSettings.from_dict(config)
    strategy = settings.strategy.build()
    source = settings.source.build()
    assets = settings.universe.select(source)

    logger.info("Loading the prices of %d assets", len(assets))
    start, end = pd.Timestamp(settings.start), pd.Timestamp(settings.end)
    market = MarketData(
        closes=source.closes(assets, settings.history_start, end),
        min_history=settings.universe.min_history,
        load_market_caps=partial(source.market_caps, assets, start, end),
    )
    backtester = Backtester(market, strategy, settings.initial_value, settings.transaction_cost)
    result = backtester.run(settings.rebalancing_dates)
    return replace(result, risk_free_rate=settings.risk_free_rate)
