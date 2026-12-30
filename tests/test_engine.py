import numpy as np
import pandas as pd
import pytest

from crypto_backtester.data import MarketData
from crypto_backtester.engine import Backtester
from crypto_backtester.exceptions import DataError
from crypto_backtester.strategy import AllAssets, EqualWeight, Momentum, Strategy, TopN

DAYS = pd.date_range("2026-01-01", periods=3)


@pytest.fixture
def backtester():
    closes = pd.DataFrame({"AAA": [100, 200, 400], "BBB": [50, 50, 50]}, index=DAYS)
    return Backtester(MarketData(closes), Strategy(AllAssets(), EqualWeight()))


def test_weights_drift_without_rebalancing(backtester):
    result = backtester.run([DAYS[0]])
    assert result.track_record.tolist() == pytest.approx([100, 150, 250])
    assert result.effective_weights["AAA"].tolist() == pytest.approx([0.5, 2 / 3, 0.8])


def test_daily_rebalancing_resets_the_weights(backtester):
    result = backtester.run(DAYS)
    assert result.track_record.tolist() == pytest.approx([100, 150, 225])
    assert result.effective_weights["AAA"].tolist() == pytest.approx([0.5, 0.5, 0.5])


def test_new_weights_earn_their_first_return_on_the_next_day():
    closes = pd.DataFrame({"AAA": [100, 300, 300], "BBB": [100, 100, 200]}, index=DAYS)
    strategy = Strategy(TopN(Momentum(1), 1), EqualWeight())
    result = Backtester(MarketData(closes), strategy).run([DAYS[1]])
    assert result.track_record.tolist() == pytest.approx([100, 100])


def test_track_record_matches_an_independent_calculation(closes, days):
    dates = [days[40], days[70], days[100]]
    strategy = Strategy(TopN(Momentum(30), 3), EqualWeight())
    result = Backtester(MarketData(closes, 40), strategy).run(dates)

    value = 100.0
    for start, end in zip(dates, [*dates[1:], days[-1]]):
        position = closes.index.get_loc(start)
        momentum = closes.iloc[position] / closes.iloc[position - 30] - 1
        chosen = momentum.nlargest(3).index
        value *= (closes.loc[end, chosen] / closes.loc[start, chosen]).mean()

    assert result.track_record.iloc[-1] == pytest.approx(value)


def test_weights_always_sum_to_one(closes, days):
    strategy = Strategy(TopN(Momentum(30), 3), EqualWeight())
    result = Backtester(MarketData(closes, 40), strategy).run([days[40], days[70]])
    assert result.target_weights.sum(axis=1).tolist() == pytest.approx([1, 1])
    assert np.allclose(result.effective_weights.sum(axis=1), 1)


def test_unknown_rebalancing_date_is_refused(backtester):
    with pytest.raises(DataError):
        backtester.run([pd.Timestamp("2030-01-01")])
