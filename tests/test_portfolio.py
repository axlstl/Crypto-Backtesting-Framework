import numpy as np
import pandas as pd
import pytest

from crypto_backtester.portfolio import Portfolio

DAYS = pd.date_range("2022-05-13", periods=3)


@pytest.fixture
def portfolio():
    portfolio = Portfolio(100.0)
    portfolio.rebalance(
        pd.Series({"LUNA": 0.5, "BTC": 0.5}), pd.Series({"LUNA": 0.01, "BTC": 100.0})
    )
    return portfolio


def test_rebalancing_does_not_change_the_value(portfolio):
    assert portfolio.value == pytest.approx(100)
    assert portfolio.weights.to_dict() == pytest.approx({"LUNA": 0.5, "BTC": 0.5})


def test_weights_drift_with_the_prices(portfolio):
    portfolio.mark_to_market(DAYS[0], pd.Series({"LUNA": 0.03, "BTC": 100.0}))
    assert portfolio.value == pytest.approx(200)
    assert portfolio.weights["LUNA"] == pytest.approx(0.75)


def test_suspended_position_is_frozen_and_reported(portfolio):
    portfolio.mark_to_market(DAYS[0], pd.Series({"LUNA": np.nan, "BTC": 200.0}))

    assert portfolio.value == pytest.approx(150)
    (suspension,) = portfolio.suspensions
    assert suspension.asset == "LUNA"
    assert suspension.day == DAYS[0]
    assert suspension.last_price == pytest.approx(0.01)
    assert suspension.weight == pytest.approx(1 / 3)


def test_frozen_position_ignores_an_asset_that_comes_back(portfolio):
    portfolio.mark_to_market(DAYS[0], pd.Series({"LUNA": np.nan, "BTC": 100.0}))
    portfolio.mark_to_market(DAYS[1], pd.Series({"LUNA": np.nan, "BTC": 100.0}))
    portfolio.mark_to_market(DAYS[2], pd.Series({"LUNA": 8.87, "BTC": 100.0}))

    assert portfolio.value == pytest.approx(100)
    assert len(portfolio.suspensions) == 1


def test_rebalancing_releases_a_frozen_position(portfolio):
    portfolio.mark_to_market(DAYS[0], pd.Series({"LUNA": np.nan, "BTC": 100.0}))
    portfolio.rebalance(pd.Series({"BTC": 1.0}), pd.Series({"LUNA": np.nan, "BTC": 100.0}))

    assert portfolio.assets == ["BTC"]
    assert portfolio.value == pytest.approx(100)


def test_costs_are_paid_on_the_traded_amounts_only():
    portfolio = Portfolio(100.0, transaction_cost=0.01)
    prices = pd.Series({"A": 1.0, "B": 1.0, "C": 1.0})
    portfolio.rebalance(pd.Series({"A": 0.5, "B": 0.5}), prices)
    assert portfolio.value == pytest.approx(100)

    portfolio.rebalance(pd.Series({"A": 0.5, "B": 0.5}), prices)
    assert portfolio.value == pytest.approx(100)

    portfolio.rebalance(pd.Series({"A": 0.5, "C": 0.5}), prices)
    assert portfolio.value == pytest.approx(99)
    assert portfolio.weights.to_dict() == pytest.approx({"A": 0.5, "C": 0.5})


def test_costs_take_the_drift_into_account():
    portfolio = Portfolio(100.0, transaction_cost=0.01)
    target = pd.Series({"A": 0.5, "B": 0.5})
    portfolio.rebalance(target, pd.Series({"A": 1.0, "B": 1.0}))
    portfolio.mark_to_market(DAYS[0], pd.Series({"A": 3.0, "B": 1.0}))
    portfolio.rebalance(target, pd.Series({"A": 3.0, "B": 1.0}))
    assert portfolio.value == pytest.approx(200 - 0.01 * (50 + 50))
