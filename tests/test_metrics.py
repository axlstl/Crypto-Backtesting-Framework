import math

import pandas as pd
import pytest

from crypto_backtester.metrics import Metrics


def track_record(values, end):
    return pd.Series(values, index=pd.date_range("2025-01-01", end, periods=len(values)))


def test_return_over_exactly_one_year():
    metrics = Metrics.from_track_record(track_record([100, 90, 120], "2026-01-01"))
    assert metrics.total_return == pytest.approx(0.20)
    assert metrics.annual_return == pytest.approx(0.20)


def test_annual_return_compounds_over_two_years():
    metrics = Metrics.from_track_record(track_record([100, 110, 121], "2027-01-01"))
    assert metrics.annual_return == pytest.approx(0.10)


def test_max_drawdown_is_measured_from_the_previous_peak():
    metrics = Metrics.from_track_record(track_record([100, 200, 80, 150, 90], "2026-01-01"))
    assert metrics.max_drawdown == pytest.approx(-0.60)


def test_volatility_uses_365_days():
    metrics = Metrics.from_track_record(track_record([100, 110, 99], "2025-01-03"))
    expected = pd.Series([0.10, -0.10]).std() * math.sqrt(365)
    assert metrics.annual_volatility == pytest.approx(expected)


def test_sharpe_ratio_subtracts_the_risk_free_rate():
    values = track_record([100, 90, 120], "2026-01-01")
    free = Metrics.from_track_record(values)
    paid = Metrics.from_track_record(values, risk_free_rate=0.05)
    assert free.sharpe_ratio == pytest.approx(0.20 / free.annual_volatility)
    assert paid.sharpe_ratio == pytest.approx(0.15 / free.annual_volatility)


def test_sharpe_ratio_is_unknown_when_nothing_moves():
    metrics = Metrics.from_track_record(track_record([100, 100, 100], "2026-01-01"))
    assert math.isnan(metrics.sharpe_ratio)
