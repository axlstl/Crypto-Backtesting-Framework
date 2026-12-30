import numpy as np
import pandas as pd
import pytest
from conftest import MemorySource

from crypto_backtester.data import Asset, CsvSource, Recorder
from crypto_backtester.exceptions import ApiError, DataError


@pytest.fixture
def folder(tmp_path, closes, market_caps, days):
    source = MemorySource(closes, market_caps, {"defi": ["B", "C"]})
    Recorder(source, tmp_path).record(["defi"], days[0], days[-1], days[0])
    return tmp_path


def test_recorded_data_is_read_back_unchanged(folder, closes, days):
    source = CsvSource(folder)
    loaded = source.closes(source.list_assets(), days[0], days[-1])
    pd.testing.assert_frame_equal(loaded, closes, check_freq=False)


def test_theme_restricts_the_assets(folder):
    assert CsvSource(folder).list_assets("defi") == [Asset("B", "b"), Asset("C", "c")]


def test_themes_are_listed_and_a_partial_name_gets_a_suggestion(folder):
    assert CsvSource(folder).list_themes() == ["defi"]
    with pytest.raises(DataError, match="did you mean defi"):
        CsvSource(folder).list_assets("def")


def test_missing_day_becomes_an_empty_row(folder, closes, days):
    closes.drop(days[5]).to_csv(folder / "closes.csv", index_label="date")
    source = CsvSource(folder)
    loaded = source.closes(source.list_assets(), days[0], days[-1])
    assert len(loaded) == len(days)
    assert loaded.loc[days[5]].isna().all()


@pytest.mark.parametrize(
    "content",
    [
        "",
        "date;A\n2026-01-01;1\n",
        "date,A\n01/02/2026,1\n",
        "date,A\n2026-01-01,abc\n",
        "date,A\n2026-01-01,-1\n",
        "date,A\n2026-01-01,inf\n",
        "date,A\n2026-01-01,1\n2026-01-01,2\n",
        "date,B\n2026-01-01,1\n",
    ],
    ids=[
        "empty",
        "separator",
        "date format",
        "text",
        "negative",
        "infinite",
        "duplicate",
        "unknown asset",
    ],
)
def test_broken_file_raises_a_data_error(folder, content, days):
    (folder / "closes.csv").write_text(content)
    with pytest.raises(DataError):
        CsvSource(folder).closes([Asset("A", "a")], days[0], days[-1])


def test_asset_listed_twice_is_refused(folder, days):
    (folder / "assets.csv").write_text("symbol,coingecko_id\nA,a\nA,other\n")
    source = CsvSource(folder)
    with pytest.raises(DataError, match="several times"):
        source.closes(source.list_assets(), days[0], days[-1])


def test_missing_file_and_unknown_theme_raise_a_data_error(tmp_path, folder):
    with pytest.raises(DataError):
        CsvSource(tmp_path / "nowhere").list_assets()
    with pytest.raises(DataError):
        CsvSource(folder).list_assets("unknown")


def test_recorder_leaves_out_an_asset_that_fails(tmp_path, closes, market_caps, days):
    class PartlyBroken(MemorySource):
        def _fetch_closes(self, assets, start, end):
            if assets[0].symbol == "C":
                raise ApiError("refused")
            return super()._fetch_closes(assets, start, end)

    source = PartlyBroken(closes, market_caps)
    failures = Recorder(source, tmp_path).record([], days[0], days[-1], days[0])

    assert failures == {"C": "refused"}
    assert Asset("C", "c") not in CsvSource(tmp_path).list_assets()


def test_recorder_adds_one_asset_to_existing_files(folder, days):
    history = pd.DataFrame({"NEW": np.arange(1.0, len(days) + 1)}, index=days)
    Recorder(MemorySource(history, history), folder).add(Asset("NEW", "new"))

    source = CsvSource(folder)
    assert len(source.list_assets()) == 7
    loaded = source.closes([Asset("NEW", "new")], days[0], days[-1])
    assert loaded["NEW"].tolist() == history["NEW"].tolist()
