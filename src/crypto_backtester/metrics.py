from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

DAYS_PER_YEAR = 365


@dataclass(frozen=True)
class Metrics:
    """
    Metrics sum up a track record in a few numbers. A year has 365 days because crypto markets
    never close.

    :param total_return: gain or loss over the whole period
    :type total_return: float
    :param annual_return: constant yearly return that gives the same final value
    :type annual_return: float
    :param annual_volatility: standard deviation of the daily returns, scaled to one year, NaN
        when there is a single return
    :type annual_volatility: float
    :param sharpe_ratio: annual return above the risk-free rate per unit of volatility, NaN when
        the value never moves
    :type sharpe_ratio: float
    :param max_drawdown: largest fall from a previous peak, as a negative number
    :type max_drawdown: float
    """

    total_return: float
    annual_return: float
    annual_volatility: float
    sharpe_ratio: float
    max_drawdown: float

    @classmethod
    def from_track_record(cls, track_record: pd.Series, risk_free_rate: float = 0.0) -> Metrics:
        """
        Compute the metrics of a track record.

        :param track_record: portfolio value at each close
        :type track_record: pd.Series
        :param risk_free_rate: yearly risk-free rate
        :type risk_free_rate: float
        :return: the metrics
        :rtype: Metrics
        """
        growth = track_record.iloc[-1] / track_record.iloc[0]
        years = (track_record.index[-1] - track_record.index[0]).days / DAYS_PER_YEAR
        annual_return = growth ** (1 / years) - 1
        volatility = track_record.pct_change().std() * math.sqrt(DAYS_PER_YEAR)
        sharpe_ratio = (annual_return - risk_free_rate) / volatility if volatility > 0 else math.nan
        return cls(
            total_return=growth - 1,
            annual_return=annual_return,
            annual_volatility=volatility,
            sharpe_ratio=sharpe_ratio,
            max_drawdown=(track_record / track_record.cummax() - 1).min(),
        )

    def __str__(self) -> str:
        return "\n".join(
            [
                f"Total return       {self.total_return:>10.2%}",
                f"Annual return      {self.annual_return:>10.2%}",
                f"Annual volatility  {self.annual_volatility:>10.2%}",
                f"Sharpe ratio       {self.sharpe_ratio:>10.2f}",
                f"Max drawdown       {self.max_drawdown:>10.2%}",
            ]
        )
