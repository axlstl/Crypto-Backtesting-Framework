import sys
from pathlib import Path
from shutil import copyfile

import pandas as pd

RAW = Path("data/raw")
SAMPLE = Path("data/sample")
START = "2025-10-01"


def main() -> None:
    if not (RAW / "assets.csv").exists():
        sys.exit(f"{RAW} is empty, run python scripts/download_data.py first")

    SAMPLE.mkdir(parents=True, exist_ok=True)
    for filename in ("assets.csv", "themes.csv"):
        copyfile(RAW / filename, SAMPLE / filename)

    closes = pd.read_csv(RAW / "closes.csv", index_col="date")
    closes.loc[START:].to_csv(SAMPLE / "closes.csv")
    market_caps = pd.read_csv(RAW / "market_caps.csv", index_col="date")
    market_caps.to_csv(SAMPLE / "market_caps.csv", float_format="%.0f")
    print(f"Sample saved in {SAMPLE}")


if __name__ == "__main__":
    main()
