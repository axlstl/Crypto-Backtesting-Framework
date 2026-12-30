import copy

import pandas as pd
import pytest
from conftest import MemorySource

from crypto_backtester.config import BacktestSettings, UniverseSettings
from crypto_backtester.exceptions import ConfigError
from crypto_backtester.registry import block
from crypto_backtester.strategy import (
    SIGNALS,
    EqualWeight,
    MaxWeight,
    Momentum,
    Signal,
    Strategy,
    TopN,
)

CONFIG = {
    "start": "2026-01-15",
    "end": "2026-04-30",
    "rebalancing": "monthly",
    "source": {"type": "csv", "folder": "data/sample"},
    "strategy": {
        "selection": {"type": "top_n", "n": 10, "signal": {"type": "momentum", "lookback": 30}},
        "weighting": {"type": "equal"},
        "constraints": [{"type": "max_weight", "limit": 0.25}],
    },
}


def change(path, value):
    config = copy.deepcopy(CONFIG)
    *parents, key = path.split(".")
    node = config
    for parent in parents:
        node = node.setdefault(parent, {})
    node[key] = value
    return config


def test_strategy_is_built_from_the_dictionary():
    strategy = BacktestSettings.from_dict(CONFIG).strategy.build()
    assert strategy == Strategy(TopN(Momentum(30), 10), EqualWeight(), (MaxWeight(0.25),))


def test_first_day_is_always_a_rebalancing_day():
    dates = BacktestSettings.from_dict(CONFIG).rebalancing_dates
    expected = ["2026-01-15", "2026-02-01", "2026-03-01", "2026-04-01"]
    assert dates.tolist() == [pd.Timestamp(day) for day in expected]


def test_prices_are_loaded_early_enough_for_the_minimum_history():
    settings = BacktestSettings.from_dict(change("universe.min_history", 40))
    assert (pd.Timestamp("2026-01-15") - settings.history_start).days == 39


@pytest.mark.parametrize(
    "path, value",
    [
        ("start", "2027-01-01"),
        ("rebalancing", "montly"),
        ("initial_value", -5),
        ("initial_value", float("inf")),
        ("risk_free_rate", float("nan")),
        ("end", "9999-12-31"),
        ("universe.min_history", 10**9),
        ("transaction_cost", -0.001),
        ("transaction_cost", 0.5),
        ("typo", 1),
        ("source.type", "excel"),
        ("universe.min_history", 30),
        ("universe", {"symbols": ["BTC"], "theme": "defi"}),
        ("universe", {"symbols": ["BTC", "ETH", "BTC"]}),
        ("strategy.selection.signal.lookback", 120),
        ("strategy.selection.signal.lookback", "120"),
    ],
)
def test_wrong_configuration_is_refused(path, value):
    with pytest.raises(ConfigError):
        BacktestSettings.from_dict(change(path, value))


def test_shortest_history_accepted_is_one_day_more_than_the_lookback():
    assert BacktestSettings.from_dict(change("universe.min_history", 31)).strategy.build()


def test_history_of_a_new_block_is_checked_whatever_its_parameters(monkeypatch):
    monkeypatch.setattr(SIGNALS, "_classes", dict(SIGNALS._classes))

    @SIGNALS.register("slow")
    @block
    class Slow(Signal):
        window: int

        @property
        def history(self):
            return self.window

        def compute(self, view):
            return view.closes.iloc[-1]

    BacktestSettings.from_dict(change("strategy.selection.signal", {"type": "slow", "window": 90}))
    with pytest.raises(ConfigError, match="needs 91 days"):
        BacktestSettings.from_dict(
            change("strategy.selection.signal", {"type": "slow", "window": 91})
        )


def test_every_mistake_is_reported_at_once():
    config = {**CONFIG, "rebalancing": "montly", "initial_value": -5}
    with pytest.raises(ConfigError) as caught:
        BacktestSettings.from_dict(config)
    assert "rebalancing" in str(caught.value)
    assert "initial_value" in str(caught.value)


@pytest.fixture
def source():
    columns = ["BTC", "ETH", "USDC", "PAXG", "APPLE-BSTOCK"]
    closes = pd.DataFrame(1.0, index=pd.date_range("2026-01-01", periods=2), columns=columns)
    themes = {"stablecoins": ["USDC"], "layer-1": ["ETH", "USDC"]}
    return MemorySource(closes, themes=themes)


def symbols(settings, source):
    return [asset.symbol for asset in settings.select(source)]


def test_assets_that_are_not_real_cryptos_are_left_out_by_default(source):
    assert symbols(UniverseSettings(), source) == ["BTC", "ETH"]
    assert symbols(UniverseSettings(theme="layer-1"), source) == ["ETH"]


def test_explicit_symbols_are_taken_as_they_are(source):
    assert symbols(UniverseSettings(symbols=("USDC", "BTC")), source) == ["USDC", "BTC"]
    with pytest.raises(ConfigError, match="FOO"):
        UniverseSettings(symbols=("BTC", "FOO")).select(source)
