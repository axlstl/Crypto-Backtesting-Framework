from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from crypto_backtester.metrics import Metrics
from crypto_backtester.portfolio import Suspension


@dataclass(frozen=True, eq=False, repr=False)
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
    :param risk_free_rate: yearly risk-free rate used by the Sharpe ratio
    :type risk_free_rate: float
    """

    track_record: pd.Series
    target_weights: pd.DataFrame
    effective_weights: pd.DataFrame
    suspensions: tuple[Suspension, ...]
    risk_free_rate: float = 0.0

    @property
    def metrics(self) -> Metrics:
        """
        Performance metrics of the track record.

        :rtype: Metrics
        """
        return Metrics.from_track_record(self.track_record, self.risk_free_rate)

    def to_csv(self, folder: Path | str) -> None:
        """
        Write the track record, the weights, the metrics and the suspensions as CSV files.

        :param folder: folder where the files are written, created if needed
        :type folder: Path | str
        """
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.track_record.to_csv(folder / "track_record.csv", index_label="date")
        self.target_weights.to_csv(folder / "target_weights.csv", index_label="date")
        self.effective_weights.to_csv(folder / "effective_weights.csv", index_label="date")
        pd.Series(asdict(self.metrics), name="value").to_csv(
            folder / "metrics.csv", index_label="metric"
        )
        pd.DataFrame(self.suspensions, columns=["asset", "day", "last_price", "weight"]).to_csv(
            folder / "suspensions.csv", index=False
        )

    def __repr__(self) -> str:
        first, last = self.track_record.index[[0, -1]]
        return f"BacktestResult({first:%Y-%m-%d} to {last:%Y-%m-%d})"

    def __str__(self) -> str:
        first, last = self.track_record.index[[0, -1]]
        latest = self.effective_weights.iloc[-1].nlargest(5)
        positions = ", ".join(f"{asset} {weight:.1%}" for asset, weight in latest.items() if weight)
        lines = [
            f"Backtest from {first:%Y-%m-%d} to {last:%Y-%m-%d}",
            f"{self.track_record.iloc[0]:,.2f} became {self.track_record.iloc[-1]:,.2f}",
            "",
            str(self.metrics),
            "",
            f"Rebalancings: {len(self.target_weights)}",
            f"Largest positions: {positions}",
        ]
        for item in self.suspensions:
            stuck = f"{item.weight:.2%} of the portfolio frozen"
            lines.append(f"Suspended: {item.asset} on {item.day:%Y-%m-%d}, {stuck}")
        return "\n".join(lines)
