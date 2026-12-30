import numpy as np
import pandas as pd
import pytest

from crypto_backtester.data import MarketData
from crypto_backtester.exceptions import DataError


def test_view_stops_at_its_date(closes, days):
    view = MarketData(closes).view(days[10])
    assert view.closes.index[-1] == days[10]
    assert view.as_of == days[10]


def test_view_is_correct_when_the_dates_are_not_sorted(closes, days):
    shuffled = closes.sample(frac=1, random_state=3)
    view = MarketData(shuffled).view(days[10])
    pd.testing.assert_frame_equal(view.closes, closes.iloc[:11], check_freq=False)


def test_view_cannot_be_modified(closes, days):
    view = MarketData(closes).view(days[10])
    with pytest.raises(AttributeError):
        view.as_of = days[20]


def test_view_rejects_a_date_without_price(closes):
    with pytest.raises(DataError):
        MarketData(closes).view(pd.Timestamp("2030-01-01"))


def test_restricted_view_keeps_the_date(closes, days):
    view = MarketData(closes).view(days[10]).restrict_to(["B", "A"])
    assert view.assets == ["B", "A"]
    assert view.as_of == days[10]


def test_recent_asset_waits_before_entering_the_universe(closes, days):
    closes.loc[: days[19], "A"] = np.nan
    market = MarketData(closes, min_history=10)
    assert "A" not in market.view(days[28]).assets
    assert "A" in market.view(days[29]).assets


def test_history_starts_again_after_an_interruption(closes, days):
    closes.loc[days[50], "A"] = np.nan
    market = MarketData(closes, min_history=10)
    assert "A" in market.view(days[49]).assets
    assert "A" not in market.view(days[59]).assets
    assert "A" in market.view(days[60]).assets


def test_view_needs_enough_history(closes, days):
    with pytest.raises(DataError):
        MarketData(closes, min_history=30).view(days[10])


def test_market_caps_are_loaded_once_and_only_if_needed(closes, market_caps, days):
    calls = []

    def load():
        calls.append(1)
        return market_caps

    market = MarketData(closes, load_market_caps=load)
    view = market.view(days[10])
    assert calls == []

    pd.testing.assert_series_equal(view.market_caps, market_caps.loc[days[10]])
    assert market.view(days[20]).market_caps.name == days[20]
    assert len(calls) == 1


def test_unknown_market_caps_are_refused(closes, market_caps, days):
    market = MarketData(closes, load_market_caps=lambda: market_caps.loc[days[50] :])
    with pytest.raises(DataError):
        _ = market.view(days[49]).market_caps


def test_day_without_any_price_is_refused(closes, days):
    closes.loc[days[5]] = np.nan
    with pytest.raises(DataError):
        MarketData(closes).prices(days[5])
