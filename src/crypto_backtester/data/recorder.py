import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from crypto_backtester.data.csv_source import CsvSource
from crypto_backtester.data.source import Asset, DataSource
from crypto_backtester.exceptions import DataError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Recorder:
    """
    A recorder copies any data source into the files read by CsvSource, so the data is
    downloaded once and every backtest can then run offline.

    :param source: source to copy
    :type source: DataSource
    :param folder: folder where the files are written
    :type folder: Path
    """

    source: DataSource
    folder: Path

    def record(
        self,
        themes: list[str],
        start: pd.Timestamp,
        end: pd.Timestamp,
        market_cap_start: pd.Timestamp,
    ) -> dict[str, str]:
        """
        Save the whole universe. An asset that cannot be downloaded is left out of the files
        instead of stopping everything, and the reason is returned.

        :param themes: CoinGecko categories to save
        :type themes: list[str]
        :param start: first day of the prices
        :type start: pd.Timestamp
        :param end: last day of the prices and the market caps
        :type end: pd.Timestamp
        :param market_cap_start: first day of the market caps, whose history is shorter
        :type market_cap_start: pd.Timestamp
        :return: the reason of the failure for each asset left out
        :rtype: dict[str, str]
        :raises DataError: if a theme is unknown or if no asset can be saved
        """
        members = {theme: self.source.list_assets(theme) for theme in themes}
        assets = self.source.list_assets()
        closes, failures = self._collect("closes", self.source.closes, assets, start, end)

        assets = [asset for asset in assets if asset.symbol not in failures]
        market_caps, more_failures = self._collect(
            "market caps", self.source.market_caps, assets, market_cap_start, end
        )
        failures |= more_failures

        assets = [asset for asset in assets if asset.symbol not in failures]
        if not assets:
            raise DataError("No asset could be saved, the existing files are left unchanged")

        symbols = [asset.symbol for asset in assets]
        self.folder.mkdir(parents=True, exist_ok=True)
        self._write_names(
            "assets.csv",
            ["symbol", "coingecko_id"],
            [(asset.symbol, asset.coingecko_id) for asset in assets],
        )
        self._write_names(
            "themes.csv",
            ["theme", "symbol"],
            [(theme, asset.symbol) for theme in themes for asset in members[theme]],
        )
        closes[symbols].to_csv(self.folder / "closes.csv", index_label="date")
        market_caps[symbols].to_csv(self.folder / "market_caps.csv", index_label="date")
        return failures

    def add(self, asset: Asset) -> None:
        """
        Add one asset to the existing files, or update it, over the period they already cover.

        :param asset: asset to add
        :type asset: Asset
        :raises DataError: if the asset cannot be downloaded, the files are then left unchanged
        """
        loaders = {"closes.csv": self.source.closes, "market_caps.csv": self.source.market_caps}
        histories = {}
        for filename, load in loaders.items():
            path = self.folder / filename
            history = pd.read_csv(path, index_col="date", parse_dates=["date"])
            column = load([asset], history.index[0], history.index[-1])
            others = history.drop(columns=asset.symbol, errors="ignore")
            histories[filename] = pd.concat([others, column], axis=1)

        assets = [known for known in CsvSource(self.folder).list_assets() if known != asset]
        rows = [(known.symbol, known.coingecko_id) for known in [*assets, asset]]
        self._write_names("assets.csv", ["symbol", "coingecko_id"], rows)
        for filename, history in histories.items():
            history.to_csv(self.folder / filename, index_label="date")

    def _collect(
        self,
        label: str,
        load: Callable[..., pd.DataFrame],
        assets: list[Asset],
        start: pd.Timestamp,
        end: pd.Timestamp,
    ) -> tuple[pd.DataFrame, dict[str, str]]:
        columns = {}
        failures = {}
        for position, asset in enumerate(assets, start=1):
            try:
                columns[asset.symbol] = load([asset], start, end)[asset.symbol]
            except DataError as error:
                failures[asset.symbol] = str(error)
            if position % 25 == 0 or position == len(assets):
                logger.info("%s: %d/%d", label, position, len(assets))
        return pd.DataFrame(columns), failures

    def _write_names(self, filename: str, columns: list[str], rows: list[tuple]) -> None:
        pd.DataFrame(rows, columns=columns).to_csv(self.folder / filename, index=False)
