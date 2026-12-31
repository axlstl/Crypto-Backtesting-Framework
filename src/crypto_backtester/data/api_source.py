from __future__ import annotations

import logging
import math
import os
from collections.abc import Callable
from functools import cached_property
from typing import Any

import pandas as pd
from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException
from dotenv import load_dotenv
from pycoingecko import CoinGeckoAPI

from crypto_backtester.data.source import QUOTE, Asset, DataSource
from crypto_backtester.data.throttle import RateLimiter, reads_answer_of, retry
from crypto_backtester.exceptions import ApiError, DataError

logger = logging.getLogger(__name__)

ONE_DAY = pd.Timedelta(days=1)
CALLS_WITHOUT_KEY = 5
CALLS_WITH_KEY = 100
MARKET_CAP_DAYS = 365
MEMBERS_PER_PAGE = 250


class ApiSource(DataSource):
    """
    This source asks the exchanges directly: prices come from Binance while the universe, the
    themes and the market caps come from CoinGecko.

    :param api_key: CoinGecko Demo key, leave it empty to use the slower public access
    :type api_key: str
    """

    def __init__(self, api_key: str = ""):
        self._binance = Client(ping=False)
        self._coingecko = CoinGeckoAPI()
        if api_key:
            self._coingecko.session.headers["x-cg-demo-api-key"] = api_key
        self._limiter = RateLimiter(CALLS_WITH_KEY if api_key else CALLS_WITHOUT_KEY)

    @classmethod
    def from_env(cls) -> ApiSource:
        """
        Build the source with the key stored in the COINGECKO_API_KEY variable, which can be
        written in a .env file.

        :return: a source that uses the key, or the public access if there is none
        :rtype: ApiSource
        """
        load_dotenv()
        return cls(os.getenv("COINGECKO_API_KEY", ""))

    def list_assets(self, theme: str | None = None) -> list[Asset]:
        if theme is None:
            return self._listed_assets
        members = self._theme_members(theme)
        if not members:
            raise self._unknown_theme(theme)
        assets = [asset for asset in self._listed_assets if asset.coingecko_id in members]
        if not assets:
            raise DataError(f"No asset of the theme {theme!r} is traded on Binance")
        return assets

    @reads_answer_of("CoinGecko")
    def list_themes(self) -> list[str]:
        categories = self._ask_coingecko(self._coingecko.get_coins_categories_list)
        return [category["category_id"] for category in categories]

    @cached_property
    @reads_answer_of("CoinGecko")
    def _listed_assets(self) -> list[Asset]:
        assets = {}
        page = 1
        logger.info("CoinGecko allows %d calls a minute", self._limiter.calls)
        while tickers := self._ask_coingecko(
            self._coingecko.get_exchanges_tickers_by_id,
            id="binance",
            page=page,
            order="base_target",
        )["tickers"]:
            logger.info("Downloaded page %d of the assets traded on Binance", page)
            for ticker in tickers:
                if ticker["target"] == QUOTE and not ticker["is_stale"] and ticker.get("coin_id"):
                    assets[ticker["base"]] = Asset(ticker["base"], ticker["coin_id"])
            page += 1
        return list(assets.values())

    @reads_answer_of("CoinGecko")
    def _theme_members(self, theme: str) -> set[str]:
        members: set[str] = set()
        page = 1
        while True:
            coins = self._ask_coingecko(
                self._coingecko.get_coins_markets,
                vs_currency="usd",
                category=theme,
                per_page=MEMBERS_PER_PAGE,
                page=page,
            )
            members.update(coin["id"] for coin in coins)
            if len(coins) < MEMBERS_PER_PAGE:
                return members
            page += 1

    def _fetch_closes(
        self, assets: list[Asset], start: pd.Timestamp, end: pd.Timestamp
    ) -> pd.DataFrame:
        last = min(end, self._today() - ONE_DAY)
        return pd.DataFrame(
            {asset.symbol: self._download_closes(asset, start, last) for asset in assets}
        )

    def _fetch_market_caps(
        self, assets: list[Asset], start: pd.Timestamp, end: pd.Timestamp
    ) -> pd.DataFrame:
        oldest = self._today() - pd.Timedelta(days=MARKET_CAP_DAYS)
        if start < oldest:
            raise DataError(
                f"CoinGecko gives no market cap before {oldest:%Y-%m-%d}, "
                f"the period cannot start on {start:%Y-%m-%d}"
            )
        if len(assets) > self._limiter.calls:
            minutes = math.ceil(len(assets) / self._limiter.calls)
            logger.info("%d calls to CoinGecko needed, about %d minutes", len(assets), minutes)
        return pd.DataFrame({asset.symbol: self._download_market_caps(asset) for asset in assets})

    @retry(times=4, wait=5, errors=(OSError, BinanceRequestException))
    @reads_answer_of("Binance")
    def _download_closes(self, asset: Asset, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
        try:
            candles = self._binance.get_historical_klines(
                asset.pair,
                Client.KLINE_INTERVAL_1DAY,
                start.value // 10**6,
                (end + ONE_DAY).value // 10**6 - 1,
            )
        except BinanceAPIException as error:
            raise ApiError(f"Binance refused {asset.pair}: {error}") from error
        closes = {candle[0]: candle[4] for candle in candles}
        days = pd.to_datetime(list(closes), unit="ms")
        return pd.Series(list(closes.values()), index=days, dtype=float)

    @reads_answer_of("CoinGecko")
    def _download_market_caps(self, asset: Asset) -> pd.Series:
        """
        CoinGecko stamps a daily value at midnight, when the day it describes has just ended.
        Binance names a candle after the day it opens. Moving the CoinGecko dates back by one
        day makes both sources talk about the same close.
        """
        chart = self._ask_coingecko(
            self._coingecko.get_coin_market_chart_by_id,
            id=asset.coingecko_id,
            vs_currency="usd",
            days=MARKET_CAP_DAYS,
        )
        points = pd.DataFrame(chart["market_caps"], columns=["stamp", "value"])
        points["day"] = pd.to_datetime(points["stamp"], unit="ms").dt.normalize() - ONE_DAY
        values = points.drop_duplicates("day").set_index("day")["value"].astype(float)
        return values.where(values > 0)

    @retry(times=4, wait=20, errors=(OSError,))
    def _ask_coingecko(self, method: Callable, **params: Any) -> Any:
        try:
            return self._limiter(method)(**params)
        except ValueError as error:
            if "429" in str(error):
                raise ConnectionError("CoinGecko received too many calls") from error
            raise ApiError(f"CoinGecko refused the request: {error}") from error

    @staticmethod
    def _today() -> pd.Timestamp:
        return pd.Timestamp.now("UTC").tz_localize(None).normalize()
