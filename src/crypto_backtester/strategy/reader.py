from abc import ABC


class MarketReader(ABC):
    """
    A market reader is a block that looks at the market to take its decision. It announces how
    much history it needs, so a period that is too short is refused before the backtest starts.
    """

    @property
    def history(self) -> int:
        """
        Number of consecutive days of prices needed, the current day included. A block that
        looks at the past must override it.

        :rtype: int
        """
        return 1
