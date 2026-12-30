from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from crypto_backtester.data.source import Asset, DataSource
from crypto_backtester.exceptions import DataError


@dataclass(frozen=True)
class CsvSource(DataSource):
    """
    This source reads local files, so a backtest can run offline and always gives the same
    result. The folder must contain:

    - assets.csv, with the columns symbol and coingecko_id
    - themes.csv, with the columns theme and symbol, one row per member
    - closes.csv and market_caps.csv, with a date column and one column per symbol

    :param folder: folder that contains the files
    :type folder: Path
    """

    folder: Path

    def list_assets(self, theme: str | None = None) -> list[Asset]:
        assets = self._read_names("assets.csv", ["symbol", "coingecko_id"])
        if theme is not None:
            themes = self._read_names("themes.csv", ["theme", "symbol"])
            members = themes.loc[themes["theme"] == theme, "symbol"]
            if members.empty:
                raise self._unknown_theme(theme)
            assets = assets[assets["symbol"].isin(members)]
        return [Asset(row.symbol, row.coingecko_id) for row in assets.itertuples()]

    def list_themes(self) -> list[str]:
        return self._read_names("themes.csv", ["theme", "symbol"])["theme"].unique().tolist()

    def _fetch_closes(
        self, assets: list[Asset], start: pd.Timestamp, end: pd.Timestamp
    ) -> pd.DataFrame:
        return self._read_history("closes.csv")

    def _fetch_market_caps(
        self, assets: list[Asset], start: pd.Timestamp, end: pd.Timestamp
    ) -> pd.DataFrame:
        return self._read_history("market_caps.csv")

    def _read_names(self, filename: str, columns: list[str]) -> pd.DataFrame:
        return self._read(filename, usecols=columns, dtype=str, keep_default_na=False)

    def _read_history(self, filename: str) -> pd.DataFrame:
        data = self._read(filename, index_col="date", converters={"date": datetime.fromisoformat})
        text = data.select_dtypes(exclude="number").columns
        if len(text) > 0:
            raise DataError(f"Some values are not numbers in {filename} for {', '.join(text)}")
        return data

    def _read(self, filename: str, **options: Any) -> pd.DataFrame:
        path = Path(self.folder) / filename
        try:
            return pd.read_csv(path, **options)
        except (OSError, ValueError) as error:
            raise DataError(f"Cannot read {path}: {error}") from error
