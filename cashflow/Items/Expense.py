from datetime import date

from cashflow.Item import MONTH, Every, Item, Money


class Expense(Item):
    """Anything you spend money on: rent, a subscription, groceries, eating out, travel, or one big
    purchase. For everyday spending, a weekly amount works best. If you put it on a credit card you added,
    enter it on the card instead, so it isn't counted twice.

    value: cost each time
    first: any date it happens
    """
    label, group = "Bill or spending", "Bills and spending"

    def __init__(self, name, plan, value: Money, every: Every = MONTH, first: date = None):
        self.setup()

    def needs(self, start, end):
        return max(0, self.value) * len(self.dates(start, end))

    def evaluate(self):
        return -self.value * self.due
