import numpy as np
import pandas as pd
import pytest

from crypto_backtester.data import MarketData
from crypto_backtester.exceptions import MissingDataError, StrategyError
from crypto_backtester.strategy import (
    AllAssets,
    Constraint,
    EqualWeight,
    InverseVolatility,
    LowVolatility,
    MarketCap,
    MarketCapWeight,
    MaxWeight,
    MeanReversion,
    Momentum,
    Selection,
    Strategy,
    TopN,
    Weighting,
)


@pytest.fixture
def view():
    days = pd.date_range("2026-01-01", periods=3)
    closes = pd.DataFrame(
        {"BTC": [100, 105, 110], "ETH": [50, 60, 52], "SOL": [20, 30, 40]}, index=days
    )
    market_caps = pd.DataFrame({"BTC": 600.0, "ETH": 300.0, "SOL": 100.0}, index=days)
    return MarketData(closes, load_market_caps=lambda: market_caps).view(days[-1])


def test_momentum_is_the_return_over_the_lookback(view):
    scores = Momentum(2).compute(view)
    assert scores.to_dict() == pytest.approx({"BTC": 0.10, "ETH": 0.04, "SOL": 1.0})


def test_momentum_is_unknown_without_enough_history(view):
    assert Momentum(5).compute(view).isna().all()


def test_mean_reversion_is_the_distance_below_the_average_in_standard_deviations(view):
    scores = MeanReversion(3).compute(view)
    assert scores.to_dict() == pytest.approx({"BTC": -1.0, "ETH": 2 / 28**0.5, "SOL": -1.0})


def test_mean_reversion_is_unknown_without_enough_history(view):
    assert MeanReversion(4).compute(view).isna().all()


def test_low_volatility_ranks_the_calmest_asset_first(view):
    assert LowVolatility(2).compute(view).idxmax() == "BTC"


def test_top_n_keeps_the_best_scores_in_order(view):
    assert TopN(Momentum(2), 2).select(view) == ["SOL", "BTC"]
    assert TopN(MarketCap(), 2).select(view) == ["BTC", "ETH"]


def test_top_n_needs_at_least_one_valid_score(view):
    with pytest.raises(StrategyError):
        TopN(Momentum(5), 2).select(view)


def test_equal_weight(view):
    assert EqualWeight().compute(view).tolist() == pytest.approx([1 / 3] * 3)


def test_market_cap_weight(view):
    assert MarketCapWeight().compute(view).tolist() == pytest.approx([0.6, 0.3, 0.1])


def test_market_cap_weight_names_the_missing_asset(closes, market_caps, days):
    market_caps["C"] = np.nan
    view = MarketData(closes, load_market_caps=lambda: market_caps).view(days[10])
    with pytest.raises(MissingDataError) as caught:
        MarketCapWeight().compute(view)
    assert caught.value.asset == "C"


def test_inverse_volatility_gives_every_asset_the_same_risk(closes, days):
    view = MarketData(closes).view(days[60])
    weights = InverseVolatility(30).compute(view)
    risk = weights * view.volatility(30)
    assert weights.sum() == pytest.approx(1)
    assert risk.tolist() == pytest.approx([risk.iloc[0]] * len(risk))


def test_inverse_volatility_refuses_a_price_that_never_moves(closes, days):
    closes["A"] = 1.0
    with pytest.raises(StrategyError):
        InverseVolatility(30).compute(MarketData(closes).view(days[60]))


def test_max_weight_shares_the_excess_until_nobody_exceeds_the_limit():
    weights = pd.Series({"BTC": 0.6, "ETH": 0.3, "SOL": 0.1})
    assert MaxWeight(0.4).apply(weights).tolist() == pytest.approx([0.4, 0.4, 0.2])


def test_max_weight_does_not_modify_its_input():
    weights = pd.Series({"BTC": 0.6, "ETH": 0.3, "SOL": 0.1})
    MaxWeight(0.4).apply(weights)
    assert weights.tolist() == [0.6, 0.3, 0.1]


def test_max_weight_refuses_an_impossible_limit():
    with pytest.raises(StrategyError):
        MaxWeight(0.25).apply(pd.Series({"BTC": 0.6, "ETH": 0.3, "SOL": 0.1}))


@pytest.mark.parametrize("seed", range(50))
def test_max_weight_holds_on_random_portfolios(seed):
    generator = np.random.default_rng(seed)
    size = int(generator.integers(2, 30))
    weights = pd.Series(generator.pareto(1, size) + 1e-6)
    weights /= weights.sum()
    limit = float(generator.uniform(1 / size, 1))

    capped = MaxWeight(limit).apply(weights)

    assert capped.sum() == pytest.approx(1)
    assert capped.max() <= limit + 1e-6
    free = capped[capped < limit - 1e-6]
    ratios = free / weights[free.index]
    assert ratios.tolist() == pytest.approx([ratios.mean()] * len(ratios))


def test_strategy_weights_only_the_selected_assets(view):
    strategy = Strategy(TopN(Momentum(2), 2), EqualWeight(), (MaxWeight(0.6),))
    assert strategy.target_weights(view).to_dict() == pytest.approx({"SOL": 0.5, "BTC": 0.5})


@pytest.mark.parametrize(
    "weights, message",
    [
        ([1.5, -0.5, 0.0], "Negative or missing weight on 2026-01-03: ETH"),
        ([0.5, 0.5, np.nan], "Negative or missing weight on 2026-01-03: SOL"),
        ([0.2, 0.2, 0.1], "sum to 50.00%"),
        ([1.0, 1.0, 1.0], "sum to 300.00%"),
    ],
    ids=["short", "missing", "too low", "leverage"],
)
def test_new_block_cannot_break_the_long_only_rule(view, weights, message):
    class Broken(Weighting):
        def compute(self, view):
            return pd.Series(weights, index=view.assets)

    with pytest.raises(StrategyError, match=message):
        Strategy(AllAssets(), Broken()).target_weights(view)


@pytest.mark.parametrize("selected", [[], ["DOGE"], ["BTC", "BTC"]], ids=str)
def test_wrong_selection_is_refused(view, selected):
    class Broken(Selection):
        def select(self, view):
            return selected

    with pytest.raises(StrategyError):
        Strategy(Broken(), EqualWeight()).target_weights(view)


@pytest.mark.parametrize(
    "weights",
    [None, {"BTC": 1.0}, pd.Series({"BTC": "1"}), pd.Series({"DOGE": 1.0}), pd.Series(dtype=float)],
    ids=["none", "dictionary", "text", "unknown asset", "empty"],
)
def test_block_that_does_not_return_weights_is_refused(view, weights):
    class Broken(Constraint):
        def apply(self, weights_before):
            return weights

    with pytest.raises(StrategyError):
        Strategy(AllAssets(), EqualWeight(), (Broken(),)).target_weights(view)


def test_strategy_needs_the_history_of_its_most_demanding_block():
    assert Strategy(AllAssets(), EqualWeight()).history == 1
    assert Strategy(TopN(Momentum(60), 5), InverseVolatility(30)).history == 61
    assert Strategy(TopN(LowVolatility(20), 5), InverseVolatility(30)).history == 31
    assert Strategy(TopN(MeanReversion(40), 5), InverseVolatility(30)).history == 40


def test_strategy_describes_itself():
    strategy = Strategy(AllAssets(), InverseVolatility(30), (MaxWeight(0.25),))
    assert str(strategy) == (
        "Strategy(selection=AllAssets(), weighting=InverseVolatility(lookback=30), "
        "constraints=(MaxWeight(limit=0.25),))"
    )
