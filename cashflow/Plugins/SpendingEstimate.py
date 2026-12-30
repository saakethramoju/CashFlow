from datetime import date, timedelta
from statistics import median

from cashflow.Accounts import close, costs, repeating, transactions, without_transfers
from cashflow.Plugin import Plugin

NAME = "Everyday spending"


class SpendingEstimate(Plugin):
    """Works out what you usually spend on everything that isn't a regular bill, from your last 6 months
    of bank transactions, and offers to add it as an item. Your plan then sets that money aside.
    """
    label, group = "Estimate everyday spending", "Get more from your plan"
    effect, where = "Asks you first", ("money", "Items", "See suggestions")
    data_from = "The bank transactions you loaded or connected."
    affects = "Nothing until you press Add on a suggestion. Then it is an item like any other."
    updates = "When new transactions come in."

    def __init__(self, db):
        self.setup()

    def monthly(self, months=6):
        """{month: spent}, for the latest months (None: all) that every account with transactions covers fully."""
        rows = transactions(self.db)
        if not rows:
            return {}
        starts, ends = {}, {}
        for row in rows:
            starts.setdefault(row["account_id"], row["date"])
            ends[row["account_id"]] = row["date"]
        rows = without_transfers(rows)
        regular = {(row["account_id"], row["key"]) for r in repeating(rows) for row in r["rows"]}
        known = [x for amounts in costs(self.db).values() for x in amounts]

        start, end = max(starts.values()), min(ends.values())
        month = start if start.day <= 3 else (start.replace(day=1) + timedelta(days=32))
        month, spent = month.replace(day=1), {}
        while month < min(end, date.today()).replace(day=1):
            spent[month] = 0.0
            month = (month + timedelta(days=32)).replace(day=1)
        for row in rows:
            when = row["date"].replace(day=1)
            refund = row["amount"] > 0 and row["debt"]
            if when in spent and (row["account_id"], row["key"]) not in regular and (row["amount"] < 0 or refund) \
                    and not any(close(-row["amount"], x) for x in known):
                spent[when] -= row["amount"]
        return dict(list(spent.items())[-months if months else None:])

    def suggest(self):
        spent = self.monthly()
        if len(spent) < 2:
            return []
        planned = sum(i["settings"].get("spending") or 0 for i in self.db.items())  # already set aside for cards
        weekly = round((median(spent.values()) - planned) * 12 / 52, 2)
        item = next((i for i in self.db.items(closed=True) if i["name"].lower() == NAME.lower()), None)
        if weekly < 1 or item and (item["closed"] or close(item["settings"]["value"] or 0, weekly, 0.1)):
            return []
        return [dict(name=NAME, type="Expense", item_id=item and item["id"],
                     settings=dict(value=weekly, every="Every week",
                                   first=(date.today() + timedelta(days=7)).isoformat()),
                     why=f"The middle of your last {len(spent)} full months. Skip it if a bill you already "
                         "added covers this spending")]

    def status(self):
        spent = self.monthly()
        if len(spent) < 2:
            return "Waiting for at least 2 full months of transactions."
        return f"About \\${median(spent.values()):,.0f} a month, from {len(spent)} full months."
