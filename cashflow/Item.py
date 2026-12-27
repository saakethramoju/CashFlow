"""An Item is anything that moves money: its inputs, plus one evaluate()."""
import sys
from abc import ABC, abstractmethod
from datetime import date

import cvxpy as cp
import numpy as np
from dateutil.relativedelta import relativedelta

DAY, WEEK = relativedelta(days=1), relativedelta(weeks=1)
MONTH, YEAR = relativedelta(months=1), relativedelta(years=1)


class Item(ABC):
    every = None  # time between occurrences, e.g. 2 * WEEK (None = happens once)
    first = None  # any date it happens, past or future (None = today)
    worth = None  # set in evaluate() if it holds money (+) or debt (-)

    def setup(self):
        """Store the constructor's arguments on self and join the plan."""
        frame = sys._getframe(1)
        code = frame.f_code
        for arg in code.co_varnames[1:code.co_argcount + code.co_kwonlyargcount]:
            setattr(self, arg, frame.f_locals[arg])
        self.plan.add(self)

    @abstractmethod
    def evaluate(self):
        """Return the money in (+) or out (-) on each plan date."""

    def summary(self):
        """Optional sentence to print after solving."""

    # ---- Building blocks for evaluate() ----

    @property
    def due(self):
        """1 on the plan dates when this item happens, 0 on the others."""
        return self.on(self.dates(self.plan.dates[0], self.plan.dates[-1]))

    def on(self, days):
        """1 on the plan dates that are in days, 0 on the others."""
        return np.array([float(day in days) for day in self.plan.dates])

    def choose(self):
        """An amount (zero or more) on each date, picked by the optimizer."""
        return cp.Variable(len(self.plan.dates), nonneg=True)

    def require(self, rule):
        """A rule the plan must obey."""
        self.plan.rules.append(rule)

    def avoid(self, amount):
        """An amount on each date to keep at zero whenever that is possible."""
        self.plan.avoided.append(amount)

    def limit_per_year(self, amount, limit, used=0):
        """Cap the total in each calendar year. used: already used this year."""
        years = np.array([day.year for day in self.plan.dates])
        for year in np.unique(years):
            room = limit - used if year == years[0] else limit
            self.require((years == year).astype(float) @ amount <= room)

    def accrue(self, start, rate, change):
        """Balance on each date: start + changes + interest for the days between."""
        growth = np.exp(rate * self.plan.days / 365)
        if isinstance(change, np.ndarray):  # fixed amounts
            balance = [start + change[0]]
            for g, c in zip(growth, change[1:]):
                balance.append(balance[-1] * g + c)
            return np.array(balance)
        balance = self.choose()             # amounts the optimizer picks
        self.require(balance[0] == start + change[0])
        self.require(balance[1:] == cp.multiply(growth, balance[:-1]) + change[1:])
        return balance

    def dates(self, start, end):
        """When this item happens, from start to end."""
        first, found, n = self.first or start, [], 0
        while (day := first + n * (self.every or DAY)) <= end:
            if day >= start:
                found.append(day)
            if self.every is None:
                break
            n += 1
        return found
