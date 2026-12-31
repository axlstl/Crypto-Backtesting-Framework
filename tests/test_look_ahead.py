import numpy as np
import pandas as pd
import pytest

from crypto_backtester.data import MarketData
from crypto_backtester.strategy import (
    AllAssets,
    EqualWeight,
    InverseVolatility,
    LowVolatility,
    MarketCap,
    MarketCapWeight,
    MaxWeight,
    MeanReversion,
    Momentum,
    Strategy,
    TopN,
)

STRATEGIES = [
    Strategy(AllAssets(), EqualWeight()),
    Strategy(TopN(Momentum(30), 3), EqualWeight()),
    Strategy(TopN(MeanReversion(30), 3), EqualWeight()),
    Strategy(TopN(LowVolatility(30), 3), InverseVolatility(30)),
    Strategy(TopN(MarketCap(), 4), MarketCapWeight(), (MaxWeight(0.4),)),
    Strategy(TopN(Momentum(30), 4), MarketCapWeight(), (MaxWeight(0.5),)),
]


def scramble(data, rows):
    noise = np.random.default_rng(seed=2).uniform(1, 1e6, size=data.shape)
    return data.where(~rows, noise)


@pytest.mark.parametrize("strategy", STRATEGIES, ids=str)
def test_future_values_never_change_a_decision(strategy, days, closes, market_caps):
    today = days[60]
    future = pd.DataFrame(
        np.repeat((days > today)[:, None], closes.shape[1], axis=1),
        index=days,
        columns=closes.columns,
    )
    honest = MarketData(closes, 60, lambda: market_caps)
    scrambled = MarketData(scramble(closes, future), 60, lambda: scramble(market_caps, future))

    expected = strategy.target_weights(honest.view(today))
    pd.testing.assert_series_equal(strategy.target_weights(scrambled.view(today)), expected)


@pytest.mark.parametrize("strategy", STRATEGIES[1:], ids=str)
def test_past_values_do_change_a_decision(strategy, days, closes, market_caps):
    today = days[60]
    past = pd.DataFrame(
        np.repeat((days <= today)[:, None], closes.shape[1], axis=1),
        index=days,
        columns=closes.columns,
    )
    honest = MarketData(closes, 60, lambda: market_caps)
    scrambled = MarketData(scramble(closes, past), 60, lambda: scramble(market_caps, past))

    expected = strategy.target_weights(honest.view(today))
    assert not strategy.target_weights(scrambled.view(today)).equals(expected)
