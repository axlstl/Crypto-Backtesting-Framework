import numpy as np
import pandas as pd
import pytest

from crypto_backtester.data import MarketData
from crypto_backtester.engine import Backtester
from crypto_backtester.strategy import (
    AllAssets,
    EqualWeight,
    InverseVolatility,
    LowVolatility,
    MaxWeight,
    MeanReversion,
    Momentum,
    Strategy,
    TopN,
)

STRATEGIES = [
    Strategy(AllAssets(), EqualWeight()),
    Strategy(TopN(Momentum(5), 3), EqualWeight(), (MaxWeight(0.5),)),
    Strategy(TopN(MeanReversion(5), 3), EqualWeight()),
    Strategy(TopN(LowVolatility(5), 4), InverseVolatility(5), (MaxWeight(0.4),)),
]


def draw_market(generator):
    days = pd.date_range("2026-01-01", periods=80)
    returns = generator.normal(0, 0.05, size=(80, 10))
    closes = pd.DataFrame(np.exp(returns.cumsum(axis=0)), index=days, columns=list("ABCDEFGHIJ"))
    closes *= 10.0 ** generator.uniform(-6, 5, size=10)
    closes.loc[: days[generator.integers(20, 60)], "A"] = np.nan
    closes.loc[days[generator.integers(20, 60)] :, "B"] = np.nan
    stop = generator.integers(20, 60)
    closes.loc[days[stop] : days[stop + 6], "C"] = np.nan
    return closes


def recompute(closes, targets, value, cost):
    held = {}
    ends = [*targets.index[1:], closes.index[-1]]
    for start, end in zip(targets.index, ends, strict=True):
        wanted = {name: value * weight for name, weight in targets.loc[start].items() if weight}
        if held:
            names = {*held, *wanted}
            value -= cost * sum(abs(wanted.get(name, 0) - held.get(name, 0)) for name in names)
        weights = targets.loc[start]
        held = {}
        for name in wanted:
            prices = closes.loc[start:end, name]
            stopped = prices.isna()
            last = prices.iloc[stopped.argmax() - 1] if stopped.any() else prices.iloc[-1]
            held[name] = value * weights[name] * last / prices.iloc[0]
        value = sum(held.values())
    return value


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize(
    "strategy", STRATEGIES, ids=["equal", "momentum", "mean reversion", "low volatility"]
)
def test_engine_matches_an_independent_calculation(strategy, seed):
    closes = draw_market(np.random.default_rng(seed))
    dates = closes.index[[15, 30, 45, 60]]
    market = MarketData(closes, min_history=10)
    result = Backtester(market, strategy, 100.0, transaction_cost=0.002).run(dates)

    expected = recompute(closes, result.target_weights, 100.0, 0.002)
    assert result.track_record.iloc[-1] == pytest.approx(expected)
    assert result.track_record.notna().all()
    assert result.effective_weights.sum(axis=1).tolist() == pytest.approx([1] * 65)
    assert (result.effective_weights >= 0).all().all()
