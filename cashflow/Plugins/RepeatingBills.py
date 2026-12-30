from cashflow.Accounts import close, costs, repeating, transactions, without_transfers
from cashflow.Plugin import Plugin


class RepeatingBills(Plugin):
    """Looks through your bank transactions for bills and paychecks that repeat, and offers to add them
    to your items. You approve each one."""
    label, group = "Find repeating bills and pay", "Get more from your plan"
    effect, where = "Asks you first", ("money", "Items", "See suggestions")
    data_from = "The bank transactions you loaded or connected."
    affects = "Nothing until you press Add on a suggestion. Then it is an item like any other."
    updates = "When new transactions come in."

    def __init__(self, db):
        self.setup()

    def status(self):
        if not transactions(self.db):
            return "Waiting for transactions. Load a bank file or connect a bank first."
        n = len(self.suggest())
        return f"{n} suggestion{'s' * (n != 1)} found."

    def suggest(self):
        known, items = costs(self.db), self.db.items(closed=True)
        paid = {i["settings"].get("every") for i in items if i["type"] == "Salary" and not i["closed"]}
        names, found = {i["name"].lower() for i in items}, []
        for r in repeating(without_transfers(transactions(self.db))):
            covered = r["every"] in paid if r["income"] else any(close(r["amount"], x) for x in known[r["every"]])
            if covered or r["name"].lower() in names:
                continue
            found.append(dict(
                name=r["name"], type="Salary" if r["income"] else "Expense",
                settings=dict(value=r["amount"], every=r["every"], first=r["last"].isoformat()),
                why=f"Seen {r['times']} times, last on {r['last']:%b} {r['last'].day}"))
        return found
