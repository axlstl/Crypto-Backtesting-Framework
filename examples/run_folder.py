import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from crypto_backtester import BacktesterError, BacktestResult, run_backtest
from crypto_backtester.__main__ import load_config


def run_file(path: Path) -> BacktestResult | str:
    """
    Run one backtest. An error is returned as a text instead of being raised, so a wrong file
    does not stop the others.

    :param path: configuration of the backtest
    :type path: Path
    :return: the result, or the reason of the failure
    :rtype: BacktestResult | str
    """
    try:
        return run_backtest(load_config(path))
    except BacktesterError as error:
        return str(error)


def run_files(paths: list[Path]) -> dict[str, BacktestResult | str]:
    """
    Run several backtests at the same time, one process per core. Processes are used instead
    of threads because a backtest is a calculation, it does not wait for anything.

    :param paths: configurations of the backtests
    :type paths: list[Path]
    :return: the result of each file, or the reason of its failure
    :rtype: dict[str, BacktestResult | str]
    """
    with ProcessPoolExecutor() as pool:
        return dict(zip([path.stem for path in paths], pool.map(run_file, paths), strict=True))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run every configuration of a folder")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, help="folder where the CSV files are written")
    arguments = parser.parse_args()

    paths = sorted(arguments.folder.glob("*.json"))
    if not paths:
        parser.error(f"no JSON file in {arguments.folder}")

    rows = {}
    for name, result in run_files(paths).items():
        if isinstance(result, str):
            print(f"{name} failed: {result}")
            continue
        rows[name] = {"final value": result.track_record.iloc[-1], **vars(result.metrics)}
        if arguments.output is not None:
            result.to_csv(arguments.output / name)
    if rows:
        print(pd.DataFrame(rows).T.round(2).to_string())


if __name__ == "__main__":
    main()
