import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from difflib import get_close_matches

import pandas as pd

from crypto_backtester.exceptions import DataError

QUOTE = "USDT"


@dataclass(frozen=True)
class Asset:
    """
    An asset links the two names of a same crypto: Binance knows it by its trading pair while
    CoinGecko uses its own identifier.

    :param symbol: ticker of the asset, such as BTC
    :type symbol: str
    :param coingecko_id: identifier on CoinGecko, such as bitcoin
    :type coingecko_id: str
    """

    symbol: str
    coingecko_id: str

    @property
    def pair(self) -> str:
        """
        Trading pair on Binance, such as BTCUSDT.

        :rtype: str
        """
        return f"{self.symbol}{QUOTE}"


class DataSource(ABC):
    """
    A data source provides raw market data. Each subclass decides where the data comes from,
    but they all go through the same checks, so the rest of the framework stays independent
    of the origin of the data.
    """

    @abstractmethod
    def list_assets(self, theme: str | None = None) -> list[Asset]:
        """
        List the assets traded on Binance.

        :param theme: CoinGecko category used to restrict the list, None to keep everything
        :type theme: str | None
        :return: the assets found
        :rtype: list[Asset]
        :raises DataError: if the list cannot be obtained
        """

    @abstractmethod
    def list_themes(self) -> list[str]:
        """
        List the CoinGecko categories that can be used as a theme.

        :return: identifiers of the categories
        :rtype: list[str]
        :raises DataError: if the list cannot be obtained
        """

    @abstractmethod
    def _fetch_closes(
        self, assets: list[Asset], start: pd.Timestamp, end: pd.Timestamp
    ) -> pd.DataFrame:
        """
        Get the raw closing prices, one row per date and one column per symbol.
        """

    @abstractmethod
    def _fetch_market_caps(
        self, assets: list[Asset], start: pd.Timestamp, end: pd.Timestamp
    ) -> pd.DataFrame:
        """
        Get the raw market caps, one row per date and one column per symbol.
        """

    def closes(self, assets: list[Asset], start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
        """
        Give the checked closing prices of some assets.

        :param assets: assets to load
        :type assets: list[Asset]
        :param start: first day of the period
        :type start: pd.Timestamp
        :param end: last day of the period
        :type end: pd.Timestamp
        :return: one row per calendar day and one column per symbol, NaN when there is no price
        :rtype: pd.DataFrame
        :raises DataError: if the data is missing or invalid
        """
        return self._check(self._fetch_closes(assets, start, end), "close", assets, start, end)

    def market_caps(
        self, assets: list[Asset], start: pd.Timestamp, end: pd.Timestamp
    ) -> pd.DataFrame:
        """
        Give the checked market caps of some assets.

        :param assets: assets to load
        :type assets: list[Asset]
        :param start: first day of the period
        :type start: pd.Timestamp
        :param end: last day of the period
        :type end: pd.Timestamp
        :return: one row per calendar day and one column per symbol, NaN when it is unknown
        :rtype: pd.DataFrame
        :raises DataError: if the data is missing or invalid
        """
        raw = self._fetch_market_caps(assets, start, end)
        return self._check(raw, "market cap", assets, start, end)

    def _unknown_theme(self, theme: str) -> DataError:
        themes = self.list_themes()
        similar = [name for name in themes if theme.lower() in name]
        similar = similar or get_close_matches(theme, themes)
        hint = f", did you mean {' or '.join(similar[:3])}?" if similar else ""
        return DataError(f"Unknown or empty theme {theme!r}{hint}")

    @staticmethod
    def _check(
        raw: pd.DataFrame,
        field: str,
        assets: list[Asset],
        start: pd.Timestamp,
        end: pd.Timestamp,
    ) -> pd.DataFrame:
        symbols = [asset.symbol for asset in assets]
        if len(set(symbols)) < len(symbols):
            raise DataError("Some assets are listed several times")
        unknown = [symbol for symbol in symbols if symbol not in raw.columns]
        if unknown:
            raise DataError(f"No {field} found for {', '.join(unknown)}")
        if not raw.index.is_unique:
            raise DataError(f"Some dates appear twice in the {field} data")

        data = raw.reindex(index=pd.date_range(start, end), columns=symbols)
        invalid = data.columns[((data <= 0) | (data == math.inf)).any()]
        if len(invalid) > 0:
            raise DataError(f"Negative, null or infinite {field} for {', '.join(invalid)}")
        return data
