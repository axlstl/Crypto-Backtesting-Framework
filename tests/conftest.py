import numpy as np
import pandas as pd
import pytest

from crypto_backtester.data import Asset, DataSource


class MemorySource(DataSource):
    def __init__(self, closes, market_caps=None, themes=None):
        self.raw_closes = closes
        self.raw_market_caps = market_caps
        self.themes = themes or {}

    def list_assets(self, theme=None):
        symbols = self.raw_closes.columns if theme is None else self.themes.get(theme, [])
        return [Asset(symbol, symbol.lower()) for symbol in symbols]

    def list_themes(self):
        return list(self.themes)

    def _fetch_closes(self, assets, start, end):
        return self.raw_closes

    def _fetch_market_caps(self, assets, start, end):
        return self.raw_market_caps


@pytest.fixture
def days():
    return pd.date_range("2026-01-01", periods=120)


@pytest.fixture
def closes(days):
    generator = np.random.default_rng(seed=1)
    returns = generator.normal(0, 0.04, size=(len(days), 6))
    return pd.DataFrame(100 * np.exp(returns.cumsum(axis=0)), index=days, columns=list("ABCDEF"))


@pytest.fixture
def market_caps(closes):
    return closes * [1e9, 5e9, 2e10, 3e8, 7e9, 4e9]
