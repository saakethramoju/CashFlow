from datetime import date

import cvxpy as cp
import numpy as np

from cashflow.Item import DAY, MONTH, Item, Money, Rate


class CreditCard(Item):
    """What you owe on one card, and when it's due. You can pay it on any day, in any amount: just
    update what you owe.

    balance: everything you owe on it right now, including charges since your last statement
    statement: your last statement's balance, minus what you've already paid of it. Paying this much by
        the due date is what avoids interest. Newer charges are due a month later. Leave it empty to plan
        on paying everything you owe
    first: the next due date, not the day you usually pay. It repeats every month
    in_full: no interest is charged this way. Untick it if you're paying the card off over time
    spending: about how much you'll put on this card each month from now on, so the plan sets it
        aside. Leave it empty if you don't know, or if other items already cover it
    rate: only used if you don't pay in full
    payment: the smallest payment allowed each month. Only used if you don't pay in full
    """
    label, group = "Credit card", "Bills and spending"
    labels = {"balance": "You owe now", "statement": "Statement balance", "first": "Due date", "payment": "Minimum payment"}
    main = "statement", "in_full", "spending"
    debt = fixed_rate = True
    every = MONTH

    def __init__(self, name, plan, balance: Money, statement: Money = None, first: date = None, in_full: bool = True,
                 spending: Money = 0, rate: Rate = 0, payment: Money = 0):
        self.setup()

    @property
    def cost(self):
        return self.bill(0) if self.in_full else min(self.payment, self.balance)

    def bill(self, n):
        """What is due on the nth due date from now, when paid in full."""
        now = self.balance if self.statement is None else min(self.statement, self.balance)
        return now if n == 0 else max(self.balance - now, self.spending) if n == 1 else self.spending

    def needs(self, start, end):
        times, paid = len(self.dates(start, end)), bool(self.dates(start - DAY, start - DAY))
        if not self.in_full:
            return self.payment * times if self.spending else min(self.balance, self.payment * times)
        return sum(self.bill(n + paid) for n in range(times))

    def after(self, amount):
        left = {"balance": max(0, self.balance - amount)}
        return left if self.statement is None else left | {"statement": max(0, self.statement - amount)}

    def evaluate(self):
        # A month of new charges is added on each due date, and is due on the next one
        due, t = self.due, np.flatnonzero(self.due)
        charges = self.spending * due
        self.borrowed = self.balance + charges.sum()

        if self.in_full:
            pay = charges.copy()
            pay[t[:2]] = [self.bill(n) for n in range(len(t[:2]))]
            charges[t[:1]] = max(0, self.spending - (self.balance - self.bill(0)))  # some of it is charged already
            self.borrowed = self.balance + charges.sum()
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
            self.paid_off = cp.Variable(len(t), boolean=True)
            self.require(pay[t] >= self.payment * (1 - self.paid_off))
            self.require(owed[t] - charges[t] <= cp.multiply(slowest[t], 1 - self.paid_off))
        self.worth = -owed
        return -pay
