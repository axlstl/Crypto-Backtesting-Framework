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
    ValidationError,
    model_validator,
)

from crypto_backtester.data import ApiSource, CsvSource, DataSource
from crypto_backtester.exceptions import ConfigError
from crypto_backtester.registry import Registry
from crypto_backtester.strategy import (
    CONSTRAINTS,
    SELECTIONS,
    SIGNALS,
    WEIGHTINGS,
    Strategy,
)
from crypto_backtester.universe import LONGEST_PERIOD, Universe

CALENDARS = {"daily": "D", "weekly": "W-MON", "monthly": "MS", "quarterly": "QS"}


class Settings(BaseModel):
    """
    Common behaviour of every part of the configuration: it cannot be modified and an unknown
    key is an error, so a typo never goes unnoticed.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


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
    :param transaction_cost: cost of a trade as a share of the traded amount, 0.001 for 0.1%
    :type transaction_cost: float
    :param risk_free_rate: yearly risk-free rate used by the Sharpe ratio
    :type risk_free_rate: float
    :param source: where the data comes from
    :type source: CsvSettings | ApiSettings
    :param universe: assets the strategy can choose from
    :type universe: Universe
    :param strategy: strategy to test
    :type strategy: StrategySettings
    """

    start: date
    end: date
    rebalancing: Literal["daily", "weekly", "monthly", "quarterly"]
    initial_value: PositiveFloat = 100.0
    transaction_cost: Annotated[float, Field(ge=0, le=0.1)] = 0.0
    risk_free_rate: float = 0.0
    source: Annotated[CsvSettings | ApiSettings, Field(discriminator="type")]
    universe: Universe = Universe()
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
        if (self.end - self.start).days > LONGEST_PERIOD:
            raise ValueError(f"the period cannot be longer than {LONGEST_PERIOD} days")
        history = self.strategy.build().history
        if history > self.universe.min_history:
            raise ValueError(
                f"the strategy needs {history} days of prices, but min_history only "
                f"guarantees {self.universe.min_history}"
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
