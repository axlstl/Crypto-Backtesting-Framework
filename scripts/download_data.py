import logging
from pathlib import Path

import pandas as pd

from crypto_backtester.data import ApiSource, Recorder

FOLDER = Path("data/raw")
START = pd.Timestamp("2022-01-01")
THEMES = [
    "layer-1",
    "decentralized-finance-defi",
    "artificial-intelligence",
    "stablecoins",
    "wrapped-tokens",
    "liquid-staking-tokens",
]


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    today = pd.Timestamp.now("UTC").tz_localize(None).normalize()

    failures = Recorder(ApiSource.from_env(), FOLDER).record(
        themes=THEMES,
        start=START,
        end=today - pd.Timedelta(days=1),
        market_cap_start=today - pd.Timedelta(days=364),
    )

    print(f"Files saved in {FOLDER}")
    print(f"{len(failures)} assets left out")
    for symbol, reason in failures.items():
        print(f"  {symbol}: {reason}")


if __name__ == "__main__":
    main()
