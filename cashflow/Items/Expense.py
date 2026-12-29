from datetime import date

from cashflow.Item import MONTH, Every, Item, Money


class Expense(Item):
    """Any bill or planned purchase.

    value: cost each time
    first: any date it happens
    """

    def __init__(self, name, plan, value: Money, every: Every = MONTH, first: date = None):
        self.setup()

    def evaluate(self):
        return -self.value * self.due
