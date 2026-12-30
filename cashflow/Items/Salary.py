from datetime import date

from cashflow.Item import WEEK, Every, Item, Money, Rate


class Salary(Item):
    """Money you receive, once or on a schedule: a paycheck, freelance work, something you sell, or a
    withdrawal from a retirement account. Enter it after tax, or before tax with one of the two ways to
    estimate the tax: your own percentage here, or a Tax item, which uses tax tables.

    value: what you receive each time. For a sale or withdrawal, the full amount before tax
    first: any date it happens
    tax: your own estimate of the share that goes to tax. Leave it at 0 if the amount is already after
        tax, or if you add Tax items for it
    taxed: how much of the amount is taxed. For something you sell, that is only the profit: 30% if you
        sell for 1000 what you bought for 700
    out_of: the investment or workplace plan this money comes from, for a sale or withdrawal. Its balance
        goes down by the full amount
    """
    label, group, from_pay = "Income", "Income and taxes", True
    main = "tax",

    def __init__(self, name, plan, value: Money, every: Every = 2 * WEEK, first: date = None, tax: Rate = 0,
                 taxed: Rate = 1, out_of: Item = None):
        self.setup()

    @property
    def cost(self):
        return self.value * (1 - self.tax * self.taxed)

    def evaluate(self):
        return self.cost * self.due
