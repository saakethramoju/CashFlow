from cashflow.Item import Rate
from cashflow.Planner import kinds
from cashflow.Plugin import Plugin


class GoodAndBadMarkets(Plugin):
    """Each time you make a plan, also works it out for a bad and a good market. A table under your plan,
    called "If things go differently", shows whether today's steps would change.

    worse: how far below your expected yearly return
    better: how far above it
    """
    label, group = "Good and bad markets", "Get more from your plan"
    where = ("plan", None, "Go to Plan")
    data_from = "The yearly returns you entered for your investments, moved down and up."
    affects = "Nothing. It adds a comparison below your plan."
    updates = "Each time you make a plan."

    def __init__(self, db, worse: Rate = 0.10, better: Rate = 0.05):
        self.setup()

    def status(self):
        return "Working. Look under your plan, once it includes an investment."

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
