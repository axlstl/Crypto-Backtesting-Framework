import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from crypto_backtester import run_backtest
from crypto_backtester.__main__ import main
from crypto_backtester.exceptions import DataError
from crypto_backtester.registry import block
from crypto_backtester.strategy import SIGNALS, Momentum, Signal

ROOT = Path(__file__).parents[1]
CONFIGS = sorted((ROOT / "configs").glob("*.json"))


@pytest.fixture(autouse=True)
def run_from_the_project_folder(monkeypatch):
    monkeypatch.chdir(ROOT)


@pytest.fixture
def config():
    return json.loads((ROOT / "configs" / "market_index.json").read_text())


@pytest.mark.parametrize("path", CONFIGS, ids=lambda path: path.stem)
def test_every_example_runs(path):
    result = run_backtest(json.loads(path.read_text()))
    assert result.track_record.iloc[0] == 100
    assert len(result.track_record) == 354
    assert len(result.target_weights) == 12


def test_market_index_respects_its_limit_and_its_reference_value(config):
    result = run_backtest(config)
    assert result.target_weights.max().max() == pytest.approx(0.25)
    assert result.track_record.iloc[-1] == pytest.approx(51.7159, abs=1e-3)


def test_initial_value_and_risk_free_rate_come_from_the_configuration(config):
    reference = run_backtest(config)
    result = run_backtest({**config, "initial_value": 1000, "risk_free_rate": 0.04})
    assert result.track_record.iloc[0] == 1000
    assert result.metrics.total_return == pytest.approx(reference.metrics.total_return)
    assert result.metrics.sharpe_ratio < reference.metrics.sharpe_ratio


def test_costs_reduce_the_result_but_not_the_first_value(config):
    reference = run_backtest(config)
    result = run_backtest({**config, "transaction_cost": 0.01})
    assert result.track_record.iloc[0] == 100
    assert result.track_record.iloc[-1] < reference.track_record.iloc[-1]
    pd.testing.assert_frame_equal(result.target_weights, reference.target_weights)


def test_new_signal_works_without_touching_the_package(config, monkeypatch):
    monkeypatch.setattr(SIGNALS, "_classes", dict(SIGNALS._classes))

    @SIGNALS.register("reversal")
    @block
    class Reversal(Signal):
        lookback: int

        def compute(self, view):
            return -Momentum(self.lookback).compute(view)

    config["strategy"]["selection"]["signal"] = {"type": "reversal", "lookback": 7}
    config["strategy"]["weighting"] = {"type": "equal"}
    assert len(run_backtest(config).track_record) == 354


@pytest.mark.parametrize(
    "end, missing", [("2026-12-25", "2026-12-21"), ("2027-06-01", "2027-01-01")]
)
def test_period_longer_than_the_data_is_explained(config, end, missing):
    with pytest.raises(DataError, match=f"No price on {missing}"):
        run_backtest({**config, "end": end})


def test_result_is_exported(config, tmp_path):
    result = run_backtest(config)
    result.to_csv(tmp_path / "out")

    saved = pd.read_csv(tmp_path / "out" / "track_record.csv", index_col="date", parse_dates=True)
    assert saved["track_record"].tolist() == pytest.approx(result.track_record.tolist())
    assert {path.name for path in (tmp_path / "out").iterdir()} == {
        "track_record.csv",
        "target_weights.csv",
        "effective_weights.csv",
        "metrics.csv",
        "suspensions.csv",
    }


def test_command_line_prints_the_summary(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["crypto_backtester", "configs/market_index.json"])
    assert main() == 0
    assert "Max drawdown" in capsys.readouterr().out


def test_command_line_explains_a_wrong_configuration(monkeypatch, capsys, config, tmp_path):
    path = tmp_path / "wrong.json"
    path.write_text(json.dumps({**config, "rebalancing": "montly"}))
    monkeypatch.setattr(sys, "argv", ["crypto_backtester", str(path)])
    assert main() == 1
    assert "rebalancing" in capsys.readouterr().err


def test_command_line_reads_a_file_saved_by_windows_notepad(monkeypatch, capsys, tmp_path):
    path = tmp_path / "notepad.json"
    text = (ROOT / "configs" / "market_index.json").read_text()
    path.write_text(text, encoding="utf-8-sig")
    monkeypatch.setattr(sys, "argv", ["crypto_backtester", str(path)])
    assert main() == 0


def test_command_line_explains_an_impossible_output(monkeypatch, capsys, tmp_path):
    path = tmp_path / "taken"
    path.write_text("")
    arguments = ["crypto_backtester", "configs/market_index.json", "--output", str(path)]
    monkeypatch.setattr(sys, "argv", arguments)
    assert main() == 1
    assert "taken" in capsys.readouterr().err
