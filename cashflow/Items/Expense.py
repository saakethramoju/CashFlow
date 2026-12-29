from datetime import date

from cashflow.Item import MONTH, Every, Item, Money


class Expense(Item):
    """Any bill or planned purchase.

    value: cost each time
    first: any date it happens
    """
    label, group = "Bill or purchase", "Bills and purchases"

    def __init__(self, name, plan, value: Money, every: Every = MONTH, first: date = None):
        self.setup()

    def needs(self, start, end):
        return max(0, self.value) * len(self.dates(start, end))

    def evaluate(self):
        return -self.value * self.due
