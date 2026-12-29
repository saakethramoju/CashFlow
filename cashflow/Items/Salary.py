from datetime import date

from cashflow.Item import WEEK, Every, Item, Money


class Salary(Item):
    """Money you receive, once or on a schedule.

    value: each paycheck. Use gross pay if you add Tax items, otherwise take-home pay
    first: any payday
    """
    label, group, from_pay = "Income", "Income and taxes", True

    def __init__(self, name, plan, value: Money, every: Every = 2 * WEEK, first: date = None):
        self.setup()

    def evaluate(self):
        return self.value * self.due
