from dataclasses import dataclass

import pandas as pd

from crypto_backtester.portfolio import Suspension


@dataclass(frozen=True, eq=False)
class BacktestResult:
    """
    A backtest result gathers everything the engine produced during a run.

    :param track_record: portfolio value at each close
    :type track_record: pd.Series
    :param target_weights: weights asked by the strategy, one row per rebalancing date
    :type target_weights: pd.DataFrame
    :param effective_weights: weights really held at each close, one row per day
    :type effective_weights: pd.DataFrame
    :param suspensions: held assets that stopped trading during the run
    :type suspensions: tuple[Suspension, ...]
    """

    track_record: pd.Series
    target_weights: pd.DataFrame
    effective_weights: pd.DataFrame
    suspensions: tuple[Suspension, ...]
