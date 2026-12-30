from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated, Any, Literal

import pandas as pd
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveFloat,
    PositiveInt,
    ValidationError,
    model_validator,
)

from crypto_backtester.data import ApiSource, Asset, CsvSource, DataSource
from crypto_backtester.exceptions import ConfigError
from crypto_backtester.registry import Registry
from crypto_backtester.strategy import (
    CONSTRAINTS,
    SELECTIONS,
    SIGNALS,
    WEIGHTINGS,
    Strategy,
)

CALENDARS = {"daily": "D", "weekly": "W-MON", "monthly": "MS", "quarterly": "QS"}


class Settings(BaseModel):
    """
    Common behaviour of every part of the configuration: it cannot be modified and an unknown
    key is an error, so a typo never goes unnoticed.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")


class CsvSettings(Settings):
    """
    Read the data from local files.

    :param folder: folder that contains the files
    :type folder: Path
    """

    type: Literal["csv"]
    folder: Path

    def build(self) -> DataSource:
        return CsvSource(self.folder)


class ApiSettings(Settings):
    """
    Download the data from Binance and CoinGecko.
    """

    type: Literal["api"]

    def build(self) -> DataSource:
        return ApiSource.from_env()


class BlockSettings(Settings):
    """
    Describe any building block: its registered name, then its own parameters. The parameters
    are checked by the block itself, so a new block needs no change here.

    :param type: name of the block in its registry
    :type type: str
    """

    model_config = ConfigDict(extra="allow")

    type: str

    def build(self, registry: Registry) -> Any:
        """
        Build the block.

        :param registry: registry of the family of the block
        :type registry: Registry
        :return: the block
        :rtype: Any
        :raises ConfigError: if the name or the parameters are wrong
        """
        return registry.create(self.type, self.model_extra)


class SelectionSettings(BlockSettings):
    """
    Describe a selection rule, which may contain a signal.

    :param signal: signal used by the rule
    :type signal: BlockSettings | None
    """

    signal: BlockSettings | None = None

    def build(self, registry: Registry) -> Any:
        params = dict(self.model_extra)
        if self.signal is not None:
            params["signal"] = self.signal.build(SIGNALS)
        return registry.create(self.type, params)


class StrategySettings(Settings):
    """
    Describe a strategy as an assembly of blocks.

    :param selection: rule that chooses the assets
    :type selection: SelectionSettings
    :param weighting: scheme that splits the capital
    :type weighting: BlockSettings
    :param constraints: rules applied to the weights, in the given order
    :type constraints: tuple[BlockSettings, ...]
    """

    selection: SelectionSettings
    weighting: BlockSettings
    constraints: tuple[BlockSettings, ...] = ()

    def build(self) -> Strategy:
        """
        Assemble the strategy.

        :return: the strategy
        :rtype: Strategy
        :raises ConfigError: if one of the blocks is wrong
        """
        return Strategy(
            selection=self.selection.build(SELECTIONS),
            weighting=self.weighting.build(WEIGHTINGS),
            constraints=tuple(constraint.build(CONSTRAINTS) for constraint in self.constraints),
        )


class UniverseSettings(Settings):
    """
    Describe which assets the strategy can choose from: either a list of symbols, taken as it
    is, or a whole theme without the assets that are not real cryptos.

    :param symbols: exact list of assets, the exclusions are then ignored
    :type symbols: tuple[str, ...] | None
    :param theme: CoinGecko category, None for everything traded on Binance
    :type theme: str | None
    :param exclude_themes: categories to leave out, stablecoins and copies by default
    :type exclude_themes: tuple[str, ...]
    :param exclude_ids: pieces of CoinGecko identifiers to leave out, tokenized stocks by default
    :type exclude_ids: tuple[str, ...]
    :param exclude_symbols: assets to leave out, tokenized gold by default
    :type exclude_symbols: tuple[str, ...]
    :param min_history: number of consecutive days with a price needed to enter the universe
    :type min_history: int
    """

    symbols: tuple[str, ...] | None = None
    theme: str | None = None
    exclude_themes: tuple[str, ...] = ("stablecoins", "wrapped-tokens", "liquid-staking-tokens")
    exclude_ids: tuple[str, ...] = ("bstock",)
    exclude_symbols: tuple[str, ...] = ("PAXG", "XAUT")
    min_history: PositiveInt = 90

    @model_validator(mode="after")
    def _check_choice(self) -> UniverseSettings:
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


class BacktestSettings(Settings):
    """
    Describe a whole backtest.

    :param start: first day of the track record, also the first rebalancing
    :type start: date
    :param end: last day of the track record
    :type end: date
    :param rebalancing: how often the strategy is asked for its weights
    :type rebalancing: str
    :param initial_value: value of the portfolio on the first day
    :type initial_value: float
    :param risk_free_rate: yearly risk-free rate used by the Sharpe ratio
    :type risk_free_rate: float
    :param source: where the data comes from
    :type source: CsvSettings | ApiSettings
    :param universe: assets the strategy can choose from
    :type universe: UniverseSettings
    :param strategy: strategy to test
    :type strategy: StrategySettings
    """

    start: date
    end: date
    rebalancing: Literal["daily", "weekly", "monthly", "quarterly"]
    initial_value: PositiveFloat = 100.0
    risk_free_rate: float = 0.0
    source: Annotated[CsvSettings | ApiSettings, Field(discriminator="type")]
    universe: UniverseSettings = UniverseSettings()
    strategy: StrategySettings

    @classmethod
    def from_dict(cls, config: dict[str, Any]) -> BacktestSettings:
        """
        Check a configuration written as a dictionary.

        :param config: configuration given by the user
        :type config: dict[str, Any]
        :return: the checked configuration
        :rtype: BacktestSettings
        :raises ConfigError: if anything is wrong, with one line per mistake
        """
        try:
            return cls.model_validate(config)
        except ValidationError as error:
            raise ConfigError.from_validation("configuration", error) from error

    @model_validator(mode="after")
    def _check_consistency(self) -> BacktestSettings:
        if self.start >= self.end:
            raise ValueError("start must be before end")
        lookback = max(_lookbacks(self.strategy.model_dump()), default=0)
        if lookback >= self.universe.min_history:
            raise ValueError(
                f"min_history ({self.universe.min_history}) must be greater than the longest "
                f"lookback of the strategy ({lookback})"
            )
        return self

    @property
    def rebalancing_dates(self) -> pd.DatetimeIndex:
        """
        Dates on which the strategy is asked for its weights, the first day included.

        :rtype: pd.DatetimeIndex
        """
        dates = pd.date_range(self.start, self.end, freq=CALENDARS[self.rebalancing])
        return dates.union([pd.Timestamp(self.start)])

    @property
    def history_start(self) -> pd.Timestamp:
        """
        First day of prices needed to know the eligible assets on the first day.

        :rtype: pd.Timestamp
        """
        return pd.Timestamp(self.start) - pd.Timedelta(days=self.universe.min_history - 1)


def _lookbacks(node: Any) -> list[int]:
    """
    Find every lookback of a nested description, whatever the block that uses it.
    """
    if isinstance(node, dict):
        found = [node["lookback"]] if isinstance(node.get("lookback"), int) else []
        return found + [value for child in node.values() for value in _lookbacks(child)]
    if isinstance(node, (list, tuple)):
        return [value for child in node for value in _lookbacks(child)]
    return []
