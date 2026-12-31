import importlib.util
import json
import sys
from pathlib import Path

import pytest

from crypto_backtester.data import MarketData
from crypto_backtester.strategy import SIGNALS

ROOT = Path(__file__).parents[1]


@pytest.fixture
def example(monkeypatch):
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(SIGNALS, "_classes", dict(SIGNALS._classes))
    path = ROOT / "examples" / "random_portfolios.py"
    spec = importlib.util.spec_from_file_location("random_portfolios", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_same_seed_gives_the_same_scores(example, closes, days):
    view = MarketData(closes).view(days[50])
    first = example.RandomSignal(1).compute(view)
    assert first.equals(example.RandomSignal(1).compute(view))
    assert not first.equals(example.RandomSignal(2).compute(view))


def test_draw_changes_at_each_rebalancing(example, closes, days):
    market = MarketData(closes)
    signal = example.RandomSignal(1)
    first, second = signal.compute(market.view(days[50])), signal.compute(market.view(days[51]))
    assert not first.equals(second)


def test_only_the_signal_is_replaced(example):
    config = json.loads((ROOT / "configs" / "momentum.json").read_text())
    changed = example.with_random_signal(config, seed=7)
    assert changed["strategy"]["selection"].pop("signal") == {"type": "random", "seed": 7}
    assert config["strategy"]["selection"].pop("signal")["type"] == "momentum"
    assert changed == config


def test_example_prints_the_comparison(example, monkeypatch, capsys):
    arguments = ["random_portfolios.py", "configs/momentum.json", "--count", "3"]
    monkeypatch.setattr(sys, "argv", arguments)
    example.main()
    output = capsys.readouterr().out
    assert "13.66" in output
    assert "0.0%" in output


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["missing.json"], "Cannot read missing.json"),
        (["configs/momentum.json", "--count", "0"], "at least 1"),
    ],
)
def test_example_explains_wrong_arguments(example, monkeypatch, capsys, arguments, message):
    monkeypatch.setattr(sys, "argv", ["random_portfolios.py", *arguments])
    with pytest.raises(SystemExit):
        example.main()
    assert message in capsys.readouterr().err


def test_example_explains_a_strategy_that_cannot_be_compared(example, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["random_portfolios.py", "configs/quantum_resistant.json"])
    with pytest.raises(SystemExit):
        example.main()
    assert "signal" in capsys.readouterr().err
