import pytest

from crypto_backtester.exceptions import ConfigError
from crypto_backtester.registry import Registry
from crypto_backtester.strategy import CONSTRAINTS, SELECTIONS, SIGNALS, MaxWeight, Momentum


def test_registry_builds_a_block_from_its_name():
    assert SIGNALS.create("momentum", {"lookback": 90}) == Momentum(90)
    assert CONSTRAINTS.create("max_weight", {"limit": 0.25}) == MaxWeight(0.25)


def test_unknown_name_lists_the_available_ones():
    with pytest.raises(ConfigError, match="low_volatility, market_cap, mean_reversion, momentum"):
        SIGNALS.create("momentun", {"lookback": 90})


@pytest.mark.parametrize(
    "registry, name, params",
    [
        (SIGNALS, "momentum", {}),
        (SIGNALS, "momentum", {"lookback": -3}),
        (SIGNALS, "momentum", {"lookback": 90, "window": 3}),
        (SELECTIONS, "top_n", {"n": 3, "signal": "momentum"}),
        (CONSTRAINTS, "max_weight", {"limit": 25}),
    ],
)
def test_wrong_parameters_are_refused(registry, name, params):
    with pytest.raises(ConfigError):
        registry.create(name, params)


def test_a_name_cannot_be_registered_twice():
    registry = Registry("signal")
    registry.register("same")(Momentum)
    with pytest.raises(ValueError):
        registry.register("same")(Momentum)


def test_blocks_cannot_change_and_can_be_compared():
    block = Momentum(90)
    assert block == Momentum(90)
    assert len({block, Momentum(90), Momentum(30)}) == 2
    with pytest.raises(AttributeError):
        block.lookback = 30
