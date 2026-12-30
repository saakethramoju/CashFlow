from datetime import date

import cvxpy as cp
import numpy as np

from cashflow.Item import MONTH, Every, Item, Money, Rate


class Loan(Item):
    """Any loan, such as for school, a car, or a home. The plan makes the required payment on every due
    date until it is gone, plus extra when that is the best use of your money.

    rate: from your loan statement or the lender's website
    payment: the least you have to pay each time
    first: any due date
    taken: the date you will borrow it, for a loan you don't have yet
    """
    label, group = "Loan", "Debts"
    labels = {"balance": "You owe now", "first": "Due date"}
    debt = fixed_rate = True

    def __init__(self, name, plan, balance: Money, rate: Rate, payment: Money,
                 every: Every = MONTH, first: date = None, taken: date = None):
        self.setup()

    def needs(self, start, end):
        return 0 if self.taken else min(self.balance, self.payment * len(super().dates(start, end)))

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

        self.borrowed = starting + borrowed.sum()

        pay = self.choose()
        owed = self.accrue(starting, self.rate, borrowed - pay)
        slowest = np.maximum(0, self.accrue(starting, self.rate, borrowed - self.payment * due))
        self.require(owed <= slowest)

        # On each due date: pay the required amount, or be paid off
        t = np.flatnonzero(due)
        if len(t):  # none if the plan ends before the first payment
            self.paid_off = cp.Variable(len(t), boolean=True)
            self.require(pay[t] >= self.payment * (1 - self.paid_off))
            self.require(owed[t] <= cp.multiply(slowest[t], 1 - self.paid_off))

        self.worth = -owed
        return -pay
