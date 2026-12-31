import pandas as pd
import pytest
from binance.exceptions import BinanceAPIException

from crypto_backtester.data import ApiSource, Asset
from crypto_backtester.exceptions import ApiError, DataError

TODAY = pd.Timestamp("2026-12-21")
BTC = Asset("BTC", "bitcoin")


def stamp(day):
    return pd.Timestamp(day).value // 10**6


class FakeBinance:
    def get_historical_klines(self, pair, interval, start, end):
        if pair != "BTCUSDT":
            raise BinanceAPIException(None, 400, '{"code": -1121, "msg": "Invalid symbol."}')
        days = pd.date_range("2026-12-01", "2026-12-21")
        return [
            [stamp(day), "0", "0", "0", str(day.day)] for day in days if start <= stamp(day) <= end
        ]


class FakeCoinGecko:
    def get_exchanges_tickers_by_id(self, id, page, order):
        pages = {
            1: [("BTC", "USDT", False), ("BTC", "EUR", False), ("OLD", "USDT", True)],
            2: [("UNI", "USDT", False)],
        }
        return {
            "tickers": [
                {"base": base, "target": target, "coin_id": base.lower(), "is_stale": stale}
                for base, target, stale in pages.get(page, [])
            ]
        }

    def get_coins_categories_list(self):
        return [
            {"category_id": "decentralized-finance-defi", "name": "Decentralized Finance (DeFi)"},
            {"category_id": "layer-1", "name": "Layer 1 (L1)"},
        ]

    def get_coins_markets(self, vs_currency, category, per_page, page):
        return [{"id": "uni"}, {"id": "elsewhere"}] if category == "defi" else []

    def get_coin_market_chart_by_id(self, id, vs_currency, days):
        if id == "unknown":
            raise ValueError({"error": "coin not found"})
        points = [[stamp(f"2026-12-{day}"), 1000.0 + day] for day in range(10, 22)]
        return {"market_caps": [*points, [stamp(TODAY) + 5_000_000, 9999.0]]}


@pytest.fixture
def source(monkeypatch):
    source = ApiSource()
    source._binance = FakeBinance()
    source._coingecko = FakeCoinGecko()
    monkeypatch.setattr(source, "_today", lambda: TODAY)
    monkeypatch.setattr("crypto_backtester.data.throttle.time.sleep", lambda seconds: None)
    return source


def test_only_active_pairs_in_usdt_are_listed(source):
    assert [asset.symbol for asset in source.list_assets()] == ["BTC", "UNI"]


def test_theme_keeps_the_assets_traded_on_binance(source):
    assert source.list_assets("defi") == [Asset("UNI", "uni")]
    with pytest.raises(DataError):
        source.list_assets("unknown")


def test_themes_are_listed_and_a_typo_gets_a_suggestion(source):
    assert source.list_themes() == ["decentralized-finance-defi", "layer-1"]
    with pytest.raises(DataError, match="did you mean layer-1"):
        source.list_assets("layer1")


def test_unfinished_candle_is_ignored(source):
    closes = source.closes([BTC], pd.Timestamp("2026-12-18"), TODAY)
    assert closes["BTC"].tolist()[:-1] == [18, 19, 20]
    assert pd.isna(closes["BTC"].iloc[-1])


def test_midnight_market_cap_belongs_to_the_day_before(source):
    start, end = pd.Timestamp("2026-12-18"), pd.Timestamp("2026-12-20")
    market_caps = source.market_caps([BTC], start, end)
    assert market_caps["BTC"].tolist() == [1019, 1020, 1021]


def test_market_caps_older_than_a_year_are_refused(source):
    with pytest.raises(DataError, match="2025-12-21"):
        source.market_caps([BTC], pd.Timestamp("2025-12-20"), pd.Timestamp("2026-12-20"))


def test_refused_requests_raise_an_api_error(source):
    start, end = pd.Timestamp("2026-12-18"), pd.Timestamp("2026-12-20")
    with pytest.raises(ApiError):
        source.closes([Asset("BAD", "bad")], start, end)
    with pytest.raises(ApiError):
        source.market_caps([Asset("BAD", "unknown")], start, end)


@pytest.mark.parametrize("answer", [None, {}, {"error": "maintenance"}, []], ids=str)
def test_unexpected_answers_raise_an_api_error(source, monkeypatch, answer):
    start, end = pd.Timestamp("2026-12-18"), pd.Timestamp("2026-12-20")
    for method in ("get_exchanges_tickers_by_id", "get_coin_market_chart_by_id"):
        monkeypatch.setattr(source._coingecko, method, lambda **params: answer, raising=False)
    with pytest.raises(ApiError, match="CoinGecko"):
        source.list_assets()
    with pytest.raises(ApiError, match="CoinGecko"):
        source.market_caps([BTC], start, end)

    broken = [[stamp("2026-12-18"), "0", "0", "0", "not a price"]]
    monkeypatch.setattr(source._binance, "get_historical_klines", lambda *params: broken)
    with pytest.raises(ApiError, match="Binance"):
        source.closes([BTC], start, end)


def test_too_many_calls_are_retried(source):
    answers = [ValueError({"status": {"error_code": 429}}), {"tickers": []}]

    def method():
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert source._ask_coingecko(method) == {"tickers": []}


def test_a_long_download_announces_its_length(source, caplog):
    assets = [Asset(f"BTC{number}", "btc") for number in range(12)]
    with caplog.at_level("INFO"):
        source.market_caps(assets, pd.Timestamp("2026-12-18"), pd.Timestamp("2026-12-20"))
    assert "12 calls to CoinGecko needed, about 3 minutes" in caplog.messages
