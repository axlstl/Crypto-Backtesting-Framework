import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

from crypto_backtester.backtest import run_backtest
from crypto_backtester.exceptions import BacktesterError, ConfigError


def load_config(path: Path) -> dict[str, Any]:
    """
    Read a configuration saved as a JSON file.

    :param path: path of the file
    :type path: Path
    :return: the configuration
    :rtype: dict[str, Any]
    :raises ConfigError: if the file cannot be read
    """
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise ConfigError(f"Cannot read {path}: {error}") from error


def main() -> int:
    """
    Run the backtest described by a JSON file, print its summary and save it if asked.

    :return: exit code, 0 when everything went well
    :rtype: int
    """
    parser = argparse.ArgumentParser(prog="python -m crypto_backtester")
    parser.add_argument("config", type=Path, help="JSON file that describes the backtest")
    parser.add_argument("--output", type=Path, help="folder where the CSV files are written")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    try:
        result = run_backtest(load_config(arguments.config))
        print(result)
        if arguments.output is not None:
            result.to_csv(arguments.output)
            print(f"\nFiles saved in {arguments.output}")
    except (BacktesterError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
