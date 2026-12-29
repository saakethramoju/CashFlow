from datetime import date

import cvxpy as cp
import numpy as np

from cashflow.Item import DAY, MONTH, Item, Money, Rate


class CreditCard(Item):
    """What you owe on one card, and when it's due. You can pay it on any day, in any amount: just
    update what you owe.

    balance: everything you owe on it right now
    first: the next due date, not the day you usually pay. It repeats every month
    in_full: no interest is charged this way. Untick it if you're paying the card off over time
    spending: about how much you'll put on this card each month from now on, so the plan sets it
        aside. Leave it empty if you don't know, or if other items already cover it
    rate: only used if you don't pay in full
    payment: the smallest payment allowed each month. Only used if you don't pay in full
    """
    label, group = "Credit card", "Debts"
    labels = {"balance": "You owe now", "first": "Due date", "payment": "Minimum payment"}
    main = "in_full", "spending"
    debt = fixed_rate = True
    every = MONTH

    def __init__(self, name, plan, balance: Money, first: date = None, in_full: bool = True,
                 spending: Money = 0, rate: Rate = 0, payment: Money = 0):
        self.setup()

    @property
    def cost(self):
        return self.balance if self.in_full else min(self.payment, self.balance)

    def needs(self, start, end):
        times, paid = len(self.dates(start, end)), bool(self.dates(start - DAY, start - DAY))
        if not self.in_full:
            return self.payment * times if self.spending else min(self.balance, self.payment * times)
        return self.spending * times if paid or not times else self.balance + self.spending * (times - 1)

    def after(self, amount):
        return {"balance": max(0, self.balance - amount)}

    def evaluate(self):
        # A month of new charges is added on each due date, and is due on the next one
        due, t = self.due, np.flatnonzero(self.due)
        charges = self.spending * due
        self.borrowed = self.balance + charges.sum()

        if self.in_full:
            pay = charges.copy()
            pay[t[:1]] = self.balance
            self.worth = -self.accrue(self.balance, 0, charges - pay)
            return -pay

        growth = np.append(1, np.exp(self.yearly(self.rate) * self.plan.days / 365))
        slowest, owed = [], self.balance
        for g, d, new in zip(growth, due, charges):  # paying only the minimum
            owed = max(0, owed * g - self.payment * d)
            slowest.append(owed)
            owed += new
        slowest = np.array(slowest)

        pay = self.choose()
        owed = self.accrue(self.balance, self.rate, charges - pay)
        self.require(owed <= slowest + charges)
        if len(t):  # pay the minimum, or everything
            paid_off = cp.Variable(len(t), boolean=True)
            self.require(pay[t] >= self.payment * (1 - paid_off))
            self.require(owed[t] - charges[t] <= cp.multiply(slowest[t], 1 - paid_off))
        self.worth = -owed
        return -pay
