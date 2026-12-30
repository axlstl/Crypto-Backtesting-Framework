import sys
from pathlib import Path

from crypto_backtester.data import ApiSource, Asset, Recorder

FOLDER = Path("data/raw")


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Usage: python scripts/add_asset.py SOL solana")
    asset = Asset(symbol=sys.argv[1], coingecko_id=sys.argv[2])
    Recorder(ApiSource(), FOLDER).add(asset)
    print(f"{asset.symbol} saved in {FOLDER}")


if __name__ == "__main__":
    main()
