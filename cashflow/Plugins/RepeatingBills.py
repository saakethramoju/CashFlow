from cashflow.Accounts import close, costs, repeating, transactions, without_transfers
from cashflow.Plugin import Plugin


class RepeatingBills(Plugin):
    """Looks through your transactions for bills and paychecks that repeat, and offers to add them."""
    label, group = "Find repeating bills and pay", "Planning help"

    def __init__(self, db):
        self.setup()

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
