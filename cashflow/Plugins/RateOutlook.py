from datetime import date

from dateutil.relativedelta import relativedelta

from cashflow.Item import Rate
from cashflow.Items import SavingsAccount
from cashflow.Plugin import Plugin

STEPS = {"3 months": 0.25, "6 months": 0.5, "1 year": 1, "2 years": 2, "3 years": 3}


class RateOutlook(Plugin):
    """Without this, your plan assumes your savings rates never change. With it, they rise or fall in
    the plan the way the bond market expects. It is a guess, and it only matters for plans longer than
    a few months.

    follows: how much of a market change your savings rates copy. 100% means all of it
    """
    label, group = "Expected savings rates", "Get more from your plan"
    effect, where, needs = "Changes your plan", ("plan", None, "Go to Plan"), "Treasury"
    data_from = "The US Treasury rates plugin."
    affects = "What your checking and savings accounts earn on later dates in a plan. The rates you saved stay the same."
    updates = "Whenever US Treasury rates does."

    def __init__(self, db, follows: Rate = 1):
        self.setup()

    def changes(self):
        """{date: how far short rates are expected to have moved from today}"""
        rows = {r["name"]: r["value"] / 100 for r in self.db.query(
            "SELECT name, value FROM rates WHERE date = (SELECT MAX(date) FROM rates "
            "WHERE name = 'Treasury 3 months')")}
        curve = [(years, rows.get(f"Treasury {name}")) for name, years in STEPS.items()]
        if any(rate is None for _, rate in curve):
            return {}
        (t, y), now, found = curve[0], curve[0][1], {date.today(): 0.0}
        for t2, y2 in curve[1:]:  # the rate between t and t2 that makes both rates fair
            found[date.today() + relativedelta(months=int(12 * t))] = (y2 * t2 - y * t) / (t2 - t) - now
            t, y = t2, y2
        return found

    def adjust(self, items):
        changes = self.changes()
        for item in items.values():
            if changes and isinstance(item, SavingsAccount) and item.rate:
                item.rate = {day: max(0, item.rate + self.follows * x) for day, x in changes.items()}

    def status(self):
        changes = list(self.changes().items())
        if not changes:
            return ""
        return "Expected change in short rates: " + ", ".join(
            f"{x * 100:+.2f} points by {day:%b %Y}" for day, x in changes[2:]) + "."
