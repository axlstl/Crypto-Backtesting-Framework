import pandas as pd
import pytest
from conftest import MemorySource

from crypto_backtester.exceptions import ConfigError
from crypto_backtester.universe import Universe


@pytest.fixture
def source():
    columns = ["BTC", "ETH", "USDC", "PAXG", "RWUSD", "APPLE-BSTOCK"]
    closes = pd.DataFrame(1.0, index=pd.date_range("2026-01-01", periods=2), columns=columns)
    themes = {"stablecoins": ["USDC"], "layer-1": ["ETH", "USDC"]}
    return MemorySource(closes, themes=themes)


def symbols(universe, source):
    return [asset.symbol for asset in universe.select(source)]


def test_assets_that_are_not_real_cryptos_are_left_out_by_default(source):
    assert symbols(Universe(), source) == ["BTC", "ETH"]
    assert symbols(Universe(theme="layer-1"), source) == ["ETH"]


def test_explicit_symbols_are_taken_as_they_are(source):
    assert symbols(Universe(symbols=("USDC", "BTC")), source) == ["USDC", "BTC"]
    with pytest.raises(ConfigError, match="FOO"):
        Universe(symbols=("BTC", "FOO")).select(source)
