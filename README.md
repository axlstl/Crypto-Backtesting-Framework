# crypto-backtester

Backtests long-only crypto strategies described in a JSON file. Project carried out as part of the OOP in Python course at Dauphine-PSL. Built as a group of two.

```
pip install -e ".[dev]"
python -m crypto_backtester configs/market_index.json
python -m crypto_backtester configs/momentum.json --output results/momentum
python examples/run_folder.py configs --output results
pytest
```

`run_folder.py` runs every configuration of a folder, one process per core.

Python 3.11 or later. `data/sample` contains real prices since October 2025, so you can run a backtest right away: no API key, no internet connection.

Full documentation, made with Zensical: https://axel.sottile.fr/python-oop/

From Python:

```python
from crypto_backtester import run_backtest

result = run_backtest({
    "start": "2026-01-01",
    "end": "2026-12-20",
    "rebalancing": "monthly",
    "source": {"type": "csv", "folder": "data/sample"},
    "universe": {"theme": "decentralized-finance-defi"},
    "strategy": {
        "selection": {"type": "top_n", "n": 10, "signal": {"type": "market_cap"}},
        "weighting": {"type": "equal"},
    },
})
print(result)
result.to_csv("results/defi")
```

`result` also holds `track_record`, `target_weights`, `effective_weights`, `metrics` and `suspensions`.

## Configuration

| Key | Value |
|---|---|
| `start`, `end` | dates, `YYYY-MM-DD` |
| `rebalancing` | `daily`, `weekly`, `monthly` or `quarterly` |
| `source` | `{"type": "csv", "folder": ...}` or `{"type": "api"}` |
| `universe` | optional, `{"theme": ...}` or `{"symbols": ["BTC", "ETH"]}`, by default all of Binance |
| `strategy.selection` | `all`, or `top_n` with `n` and a `signal` |
| `signal` | `market_cap`, or `momentum`, `mean_reversion` and `low_volatility` with a `lookback` in days |
| `strategy.weighting` | `equal`, `market_cap`, or `inverse_volatility` with a `lookback` |
| `strategy.constraints` | optional, `[{"type": "max_weight", "limit": 0.2}]` |
| `initial_value` | 100 by default |
| `risk_free_rate` | 0 by default, 0.03 means 3% a year |
| `transaction_cost` | 0 by default, 0.001 means 0.1% of the traded amount |

A configuration can be a dictionary or a JSON file. For example, `configs/layer1_momentum.json` buys, every month, the 10 layer 1 assets that rose the most over 60 days, weighted by market cap, with 20% at most in each:

```json
{
  "start": "2026-01-01",
  "end": "2026-12-20",
  "rebalancing": "monthly",
  "source": {"type": "csv", "folder": "data/sample"},
  "universe": {"theme": "layer-1"},
  "strategy": {
    "selection": {"type": "top_n", "n": 10, "signal": {"type": "momentum", "lookback": 60}},
    "weighting": {"type": "market_cap"},
    "constraints": [{"type": "max_weight", "limit": 0.2}]
  }
}
```

The other files of `configs/` follow the same format.

Some rules apply to every strategy:

- An asset needs 90 days of prices in a row before it can be bought. This can be changed with `min_history` in `universe`.
- Stablecoins, wrapped tokens, tokenized stocks and gold are excluded by default, because they follow the price of another asset.
- CoinGecko only gives the market caps of the last 365 days. If a strategy needs an older one, the backtest stops with an error.

Prices come from Binance, market caps & categories are queried from CoinGecko. Themes are based on CoinGecko categories, and you can search them with `python scripts/list_themes.py defi`. We provide 3 themes in the sample: `layer-1`, `decentralized-finance-defi` and `artificial-intelligence`.

To download fresh data, use `"source": {"type": "api"}`. No key is needed, but CoinGecko only allows 5 calls a minute. With a free Demo key it allows 100: copy `.env.example` to `.env`, at the root of the project, and write your key after `COINGECKO_API_KEY=`.

## How it works

`run_backtest` receives the configuration and goes through five steps.

```
1. configuration -> 2. strategy -> 3. data -> 4. engine -> 5. result
```

### 1. The configuration is checked

`config.py` reads the dictionary with Pydantic, so if there is a typo, a missing key or a wrong date, the user gets a clear error before anything else runs.

### 2. The strategy is built

A strategy is made of small classes that we call blocks, and each type of block has one job:

| Block | Job | Example |
|---|---|---|
| signal | gives a score to every asset | `Momentum` |
| selection | keeps the assets to buy | `TopN` |
| weighting | decides how much of each | `EqualWeight` |
| constraint | adjusts the weights, optional | `MaxWeight` |

The configuration only contains names, for example `"momentum"`, so we need a way to go from this name to the right class. To do that, we use a registry (`registry.py`), which is basically a dictionary:

```python
{
    "momentum": Momentum,
    "mean_reversion": MeanReversion,
    "low_volatility": LowVolatility,
    "market_cap": MarketCap,
}
```

The decorator `@SIGNALS.register("momentum")`, written above the class, adds it to this dictionary. Then, when the configuration says `"momentum"`, we look for this name in the dictionary, get the class and create the object with its parameters.

We chose this because the blocks can be mixed freely from the configuration. With 4 signals, 3 weightings and an optional cap, we already have 24 strategies, while writing one class per strategy would have required 24 classes with a lot of repeated code.

### 3. The data is loaded

`universe.py` builds the list of assets the strategy can choose from. A `DataSource` then gives their prices, either from the API (`ApiSource`) or from files (`CsvSource`). Both go through the same checks, so the rest of the project works the same way no matter where the data comes from. As market caps take a lot of API calls, they are only loaded if the strategy uses them.

### 4. The engine runs day by day

On a rebalancing date, the engine (`engine.py`) gives the strategy a `MarketView`, which only contains the prices and market caps up to that date, so the strategy cannot use future prices by mistake. The strategy returns the weights, and the portfolio (`portfolio.py`) converts them into quantities.

Between two rebalancing dates, we keep the same quantities, so the weights change every day with the prices. This is why the result contains both the target weights and the effective weights.

If an asset stops trading, we keep its last price until the next rebalancing, even if the price comes back in the meantime. We added this rule because of LUNA, which stopped trading in May 2022 before a new coin was listed under the same symbol 18 days later. Without this rule, our code treated them as the same coin, and a portfolio of 100 became 47,831.

### 5. The result is returned

The user gets a `BacktestResult` (`result.py`) with the track record, the weights and the metrics (`metrics.py`), which can be printed or exported to CSV.

## How to add...

**A signal**: all you have to do is add a class in `strategy/signals.py`.

```python
@SIGNALS.register("reversal")
@block
class Reversal(Signal):
    lookback: PositiveInt

    @property
    def history(self) -> int:
        return self.lookback + 1

    def compute(self, view: MarketView) -> pd.Series:
        return -view.closes.pct_change(self.lookback, fill_method=None).iloc[-1]
```

`{"type": "reversal", "lookback": 7}` will then work in any configuration.

**A weighting, a selection or a constraint**: same thing in the matching file. The weights are checked after each block, so a block that goes short or forgets half of the money raises a `StrategyError`.

**A data source**: a class with four methods, the checks are inherited from `DataSource`.

```python
class DatabaseSource(DataSource):
    def __init__(self, path): ...
    def list_assets(self, theme=None): ...
    def list_themes(self): ...
    def _fetch_closes(self, assets, start, end): ...
    def _fetch_market_caps(self, assets, start, end): ...
```

Then its settings in `config.py`, and `DatabaseSettings` next to `CsvSettings | ApiSettings` in `BacktestSettings`:

```python
class DatabaseSettings(Settings):
    type: Literal["database"]
    path: Path

    def build(self) -> DataSource:
        return DatabaseSource(self.path)
```

## Strategies and results

2026, base 100, no costs, rebalanced every month. The last column compares a strategy with 1,000 portfolios whose assets are drawn at random (`examples/random_portfolios.py`). They follow the same rules as the strategy, with a new draw every month. We did not compute it for the strategies weighted by market cap. The 20% cap is the one used by the CoinDesk 20 index, except for its largest asset.

| Strategy | How it works | Final value | Random portfolios beaten |
|---|---|---|---|
| DeFi, equal weight | 10 largest DeFi assets, same weight | 77.0 | 91% |
| DeFi index | 10 largest DeFi assets, weighted by market cap, 20% at most | 66.4 | |
| Bitcoin | for comparison | 52.3 | |
| Top 10 index | 10 largest assets, weighted by market cap, 20% at most | 51.5 | |
| Layer 1 momentum | 10 best layer 1 assets over 60 days, weighted by market cap, 20% at most | 39.9 | |
| Low volatility | 10 calmest assets over 30 days, weighted by inverse volatility | 39.2 | 23% |
| Mean reversion | 10 assets the furthest below their 30-day average, same weight | 32.3 | 9% |
| Momentum | 10 best assets over 30 days, same weight | 13.7 | 0% |

Every random draw does better than momentum, so the market drop alone does not explain its result. One possible reason is that the ten best performers of a month are often short spikes, but we did not test it.

## Limitations

- **The list of assets is the current one.** CoinGecko only gives the assets that are listed on Binance today, so the ones that were delisted during the year are missing from our data. This is a problem because our strategies never had the chance to buy an asset that ended up failing, which makes the results look better than they would have been in real life.
- **The themes are also the current ones.** CoinGecko gives the members of a theme today, but not the date when they joined it. For example, if a coin was added to the DeFi category in June, our DeFi strategy can already buy it in January, even though it was not considered a DeFi asset at the time. This means that we still use some information from the future (look-ahead bias).
- **A strategy does not know its own performance.** When it computes the weights, it only receives the market data (prices & market caps), and not the positions or the value of the portfolio. Because of that, it cannot react to its own losses, so for example we cannot add a stop-loss.
- **With the API, one refused asset stops the whole backtest.** If Binance or CoinGecko refuses a single asset, we raise an error and there is no result at all, even if all the others were downloaded correctly. We kept it this way because removing the asset silently could give a wrong result, for example an index without Bitcoin, but it makes the API less practical when the universe is large.
- **Downloading the whole market is slow.** Without a key, CoinGecko only allows 5 calls a minute and we need one call per asset to get its market caps, so it takes almost two hours. This is why we recommend using `scripts/download_data.py` once, and then working with the CSV files.
- **Trades are too optimistic.** We buy and sell at the closing price without any bid-ask spread, and we assume that our orders do not move the price. This is acceptable for Bitcoin, but much less for the small coins that the momentum strategy often buys.
