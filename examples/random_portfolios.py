import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from crypto_backtester import BacktesterError, run_backtest
from crypto_backtester.__main__ import load_config
from crypto_backtester.data import MarketView
from crypto_backtester.registry import block
from crypto_backtester.strategy import SIGNALS, Signal


@SIGNALS.register("random")
@block
class RandomSignal(Signal):
    """
    This signal knows nothing about the market: every asset gets a random score. It gives the
    result of pure luck, which any real signal should be able to beat.

    :param seed: number that identifies the draw, the same seed always gives the same scores
    :type seed: int
    """

    seed: int

    def compute(self, view: MarketView) -> pd.Series:
        generator = np.random.default_rng([self.seed, view.as_of.toordinal()])
        return pd.Series(generator.random(len(view.assets)), index=view.assets)


def with_random_signal(config: dict[str, Any], seed: int) -> dict[str, Any]:
    """
    Replace the signal of a configuration by a random one and keep everything else, so the
    comparison only measures the value of the signal.

    :param config: configuration whose selection uses a signal
    :type config: dict[str, Any]
    :param seed: number that identifies the draw
    :type seed: int
    :return: a new configuration
    :rtype: dict[str, Any]
    """
    strategy = config["strategy"]
    selection = {**strategy["selection"], "signal": {"type": "random", "seed": seed}}
    return {**config, "strategy": {**strategy, "selection": selection}}


def final_value(config: dict[str, Any]) -> float:
    """
    Run a backtest and keep its last value only.

    :param config: configuration of the backtest
    :type config: dict[str, Any]
    :return: value of the portfolio on the last day
    :rtype: float
    """
    return run_backtest(config).track_record.iloc[-1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare a strategy with random portfolios")
    parser.add_argument("config", type=Path)
    parser.add_argument("--count", type=int, default=200)
    arguments = parser.parse_args()

    if arguments.count < 1:
        parser.error("--count must be at least 1")

    try:
        config = load_config(arguments.config)
        value = final_value(config)
        draws = pd.Series(
            [final_value(with_random_signal(config, seed)) for seed in range(arguments.count)]
        )
    except BacktesterError as error:
        parser.error(str(error))
    print(f"Strategy                {value:>8.2f}")
    print(f"Random, median          {draws.median():>8.2f}")
    print(f"Random, 5% to 95%       {draws.quantile(0.05):>8.2f} to {draws.quantile(0.95):.2f}")
    print(f"Random portfolios beaten {(draws < value).mean():>7.1%}")


if __name__ == "__main__":
    main()
