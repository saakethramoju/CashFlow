from cashflow.Item import Rate
from cashflow.Planner import kinds
from cashflow.Plugin import Plugin


class GoodAndBadMarkets(Plugin):
    """Works out each plan two more times, in case your investments do worse or better than you expect.

    It shows how much the result could move, and whether today's steps would change.

    worse: how far below your expected yearly return
    better: how far above it
    """
    label, group = "Good and bad markets", "Planning help"

    def __init__(self, db, worse: Rate = 0.10, better: Rate = 0.05):
        self.setup()

    def cases(self, plan=None):
        if not any(kinds()[i["type"]].risky for i in self.db.items(plan)):
            return {}  # nothing here depends on the market

        def shift(points):
            def change(items):
                for item in items.values():
                    if item.risky:
                        item.rate += points
            return change
        return {f"Investments return {self.worse * 100:g} points less a year": shift(-self.worse),
                f"Investments return {self.better * 100:g} points more a year": shift(self.better)}
