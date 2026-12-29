from datetime import date

import cvxpy as cp
import numpy as np

from cashflow.Item import MONTH, Every, Item, Money, Rate


class Loan(Item):
    """The required payment on every due date until it is gone, plus any extra.

    Works for a credit card balance too.

    first: any due date
    taken: the date you will borrow it, for a loan you don't have yet
    """
    label, group = "Loan or card balance", "Debts"
    debt = fixed_rate = True

    def __init__(self, name, plan, balance: Money, rate: Rate, payment: Money,
                 every: Every = MONTH, first: date = None, taken: date = None):
        self.setup()

    def after(self, amount):
        return {"balance": max(0, self.balance - amount)}

    def dates(self, start, end):
        due = super().dates(start, end)
        return due + [self.taken] if self.taken and start <= self.taken <= end else due

    def evaluate(self):
        due = self.on(super().dates(self.plan.dates[0], self.plan.dates[-1]))
        starting, borrowed = self.balance, 0 * due
        if self.taken:
            starting, borrowed = 0, self.balance * self.on([self.taken])

        pay = self.choose()
        owed = self.accrue(starting, self.rate, borrowed - pay)
        slowest = np.maximum(0, self.accrue(starting, self.rate, borrowed - self.payment * due))
        self.require(owed <= slowest)

        # On each due date: pay the required amount, or be paid off
        t = np.flatnonzero(due)
        if len(t):  # none if the plan ends before the first payment
            paid_off = cp.Variable(len(t), boolean=True)
            self.require(pay[t] >= self.payment * (1 - paid_off))
            self.require(owed[t] <= cp.multiply(slowest[t], 1 - paid_off))

        self.worth = -owed
        return -pay
