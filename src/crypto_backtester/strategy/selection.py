from abc import abstractmethod

from pydantic import PositiveInt

from crypto_backtester.data import MarketView
from crypto_backtester.exceptions import StrategyError
from crypto_backtester.registry import Registry, block
from crypto_backtester.strategy.reader import MarketReader
from crypto_backtester.strategy.signals import Signal

SELECTIONS = Registry("selection")


class Selection(MarketReader):
    """
    A selection rule decides which assets of the universe are held at a given date.
    """

    @abstractmethod
    def select(self, view: MarketView) -> list[str]:
        """
        Choose the assets to hold at the date of the view.

        :param view: market as it is known at the current date
        :type view: MarketView
        :return: names of the selected assets
        :rtype: list[str]
        :raises StrategyError: if no asset can be selected
        """


@SELECTIONS.register("all")
@block
class AllAssets(Selection):
    """
    This rule does not filter anything: the whole universe is held.
    """

    def select(self, view: MarketView) -> list[str]:
        return view.assets


@SELECTIONS.register("top_n")
@block
class TopN(Selection):
    """
    This rule ranks the assets with a signal and holds the best ones. Assets without a valid
    score are ignored, so fewer than n assets may be held.

    :param signal: signal used to rank the assets
    :type signal: Signal
    :param n: maximum number of assets to hold
    :type n: int
    """

    signal: Signal
    n: PositiveInt

    @property
    def history(self) -> int:
        return self.signal.history

    def select(self, view: MarketView) -> list[str]:
        scores = self.signal.compute(view).dropna()
        if scores.empty:
            raise StrategyError(f"No asset has a valid {type(self.signal).__name__} score")
        return scores.nlargest(self.n).index.tolist()
