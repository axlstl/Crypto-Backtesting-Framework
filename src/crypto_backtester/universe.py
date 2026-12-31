from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from crypto_backtester.data import Asset, DataSource
from crypto_backtester.exceptions import ConfigError
from crypto_backtester.registry import block

LONGEST_PERIOD = 7300


@block
class Universe:
    """
    A universe finds the assets the strategy can choose from: either a list of symbols, taken as
    it is, or a whole theme without the assets that are not real cryptos.

    :param symbols: exact list of assets, the exclusions are then ignored
    :type symbols: tuple[str, ...] | None
    :param theme: CoinGecko category, None for everything traded on Binance
    :type theme: str | None
    :param exclude_themes: categories to leave out, stablecoins and copies by default
    :type exclude_themes: tuple[str, ...]
    :param exclude_ids: pieces of CoinGecko identifiers to leave out, tokenized stocks by default
    :type exclude_ids: tuple[str, ...]
    :param exclude_symbols: assets to leave out, copies of gold and of the dollar by default
    :type exclude_symbols: tuple[str, ...]
    :param min_history: number of consecutive days with a price needed to enter the universe
    :type min_history: int
    """

    symbols: tuple[str, ...] | None = None
    theme: str | None = None
    exclude_themes: tuple[str, ...] = ("stablecoins", "wrapped-tokens", "liquid-staking-tokens")
    exclude_ids: tuple[str, ...] = ("bstock",)
    exclude_symbols: tuple[str, ...] = ("PAXG", "XAUT", "RWUSD")
    min_history: Annotated[int, Field(gt=0, le=LONGEST_PERIOD)] = 90

    @model_validator(mode="after")
    def _check_choice(self) -> Universe:
        if self.symbols is not None and self.theme is not None:
            raise ValueError("choose either symbols or theme, not both")
        repeated = {symbol for symbol in self.symbols or () if self.symbols.count(symbol) > 1}
        if repeated:
            raise ValueError(f"symbols listed several times: {', '.join(sorted(repeated))}")
        return self

    def select(self, source: DataSource) -> list[Asset]:
        """
        Find the assets of the universe.

        :param source: source that knows the assets
        :type source: DataSource
        :return: the assets of the universe
        :rtype: list[Asset]
        :raises ConfigError: if a symbol is unknown or if nothing is left
        """
        if self.symbols is not None:
            return self._select_symbols(source)

        excluded = set(self.exclude_symbols)
        for theme in self.exclude_themes:
            excluded.update(asset.symbol for asset in source.list_assets(theme))
        assets = [
            asset
            for asset in source.list_assets(self.theme)
            if asset.symbol not in excluded
            and not any(piece in asset.coingecko_id for piece in self.exclude_ids)
        ]
        if not assets:
            raise ConfigError("The universe is empty once the exclusions are applied")
        return assets

    def _select_symbols(self, source: DataSource) -> list[Asset]:
        known = {asset.symbol: asset for asset in source.list_assets()}
        unknown = [symbol for symbol in self.symbols if symbol not in known]
        if unknown:
            raise ConfigError(f"Unknown assets: {', '.join(unknown)}")
        return [known[symbol] for symbol in self.symbols]
