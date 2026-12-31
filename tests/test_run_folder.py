import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]


def run_folder(*arguments):
    command = [sys.executable, "examples/run_folder.py", *map(str, arguments)]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)


def test_a_wrong_file_does_not_stop_the_others(tmp_path):
    text = (ROOT / "configs" / "momentum.json").read_text()
    config = json.loads(text)
    (tmp_path / "good.json").write_text(text)
    (tmp_path / "typo.json").write_text(json.dumps({**config, "rebalancing": "yearly"}))
    (tmp_path / "missing.json").write_text(
        json.dumps({**config, "source": {"type": "csv", "folder": "nowhere"}})
    )

    answer = run_folder(tmp_path, "--output", tmp_path / "results")
    assert "typo failed" in answer.stdout
    assert "missing failed" in answer.stdout
    assert "13.66" in answer.stdout
    assert [folder.name for folder in (tmp_path / "results").iterdir()] == ["good"]


def test_an_empty_folder_is_explained(tmp_path):
    answer = run_folder(tmp_path)
    assert answer.returncode != 0
    assert "no JSON file" in answer.stderr
