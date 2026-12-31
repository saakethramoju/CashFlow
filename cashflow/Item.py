"""An Item is anything that moves money: its inputs, plus one evaluate()."""
import sys
from abc import ABC, abstractmethod
from datetime import date
from typing import NewType

import cvxpy as cp
import numpy as np
from dateutil.relativedelta import relativedelta

DAY, WEEK = relativedelta(days=1), relativedelta(weeks=1)
MONTH, YEAR = relativedelta(months=1), relativedelta(years=1)

# Labels for constructor arguments, so the app knows which kind of box to show
Money = NewType("Money", float)
Rate = NewType("Rate", float)    # yearly, 0.05 means 5%
Brackets = NewType("Brackets", str)  # "0: 10%; 12000: 12%"
Secret = NewType("Secret", str)  # a key, kept in the computer's password store
SEMIMONTHLY = "twice a month"
Every = relativedelta | str | None


def per_year(every):
    """About how many times a year something happens."""
    if every in (None, SEMIMONTHLY):
        return 24 if every else 1
    day = date(2027, 1, 1)
    return round(365.25 / (day + every - day).days)


def arguments(frame):
    """{name: value} of the arguments a constructor was called with."""
    code = frame.f_code
    names = code.co_varnames[1:code.co_argcount + code.co_kwonlyargcount]  # all but self
    return {name: frame.f_locals[name] for name in names}


class Item(ABC):
    every = None  # time between occurrences, e.g. 2 * WEEK (None = happens once)
    first = None  # any date it happens, past or future (None = today)
    worth = None  # set in evaluate() if it holds money (+) or debt (-)
    skip = ()     # dates that have already been handled

    # For the app
    label, group = None, "Other"  # what to call it, and where to list it
    labels = {}                   # {input: what to call it}, where the usual name doesn't fit
    main = "rate", "table"        # optional inputs worth showing right away, not under More options
    debt = False                  # True if the balance is owed
    fixed_rate = False            # True if the balance surely grows at its rate
    from_pay = False              # True if it is part of a paycheck
    risky = False                 # True if its return is a guess

    def setup(self):
        """Store the constructor's arguments on self and join the plan."""
        vars(self).update(arguments(sys._getframe(1)))
        self.plan.add(self)

    @abstractmethod
    def evaluate(self):
        """Return the money in (+) or out (-) on each plan date."""

    def summary(self):
        """Optional sentence to print after solving."""

    def after(self, amount):
        """Optional: the settings that change once you put this amount in."""
        return {}

    @property
    def cost(self):
        """How much moves on its next date."""
        return getattr(self, "payment", getattr(self, "value", 0)) or 0

    def needs(self, start, end):
        """Money that has to be set aside for it between two dates."""
        return 0

    @property
    def withdrawn(self):
        """What planned sales and withdrawals take out of it on each plan date."""
        return sum(i.value * i.due for i in self.plan.items if getattr(i, "out_of", None) is self)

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
        """Balance on each date: start + changes + interest for the days between.

        rate: a yearly rate, {date: rate} for one that changes, or a function
        with no arguments that returns either
        """
        growth = np.exp(self.yearly(rate) * self.plan.days / 365)
        if isinstance(change, np.ndarray):  # fixed amounts
            balance = [start + change[0]]
            for g, c in zip(growth, change[1:]):
                balance.append(balance[-1] * g + c)
            return np.array(balance)
        balance = self.choose()             # amounts the optimizer picks
        self.require(balance[0] == start + change[0])
        self.require(balance[1:] == cp.multiply(growth, balance[:-1]) + change[1:])
        return balance

    def yearly(self, rate):
        """The yearly rate between each pair of plan dates."""
        if callable(rate):  # look it up once per solve
            if rate not in self.plan.rates:
                self.plan.rates[rate] = rate()
            rate = self.plan.rates[rate]
        if not isinstance(rate, dict):
            return rate
        changes = sorted(rate)  # each rate lasts until the next date

        def on(day):
            return rate[max((c for c in changes if c <= day), default=changes[0])]
        return np.array([np.mean([on(day + n * DAY) for n in range(gap)])
                         for day, gap in zip(self.plan.dates, self.plan.days)])

    def dates(self, start, end):
        """When this item happens, from start to end."""
        first, found, n = self.first or start, [], 0
        while (day := self._occurrence(first, n)) <= end:
            if day >= start and day not in self.skip:
                found.append(day)
            if self.every is None:
                break
            n += 1
        return found

    def _occurrence(self, first, n):
        if self.every is None:
            return first
        if self.every != SEMIMONTHLY:
            return first + n * self.every
        # 15th and last day, 1st and 15th, or any two days about 15 apart
        day = first.day
        if day == 15 or day >= 28:
            low, high = 15, 31
        elif day < 15:
            low, high = day, day + (14 if day == 1 else 15)
        else:
            low, high = day - 15, day
        half = n + (day != low)
        month = first.replace(day=1) + (half // 2) * MONTH
        return month + relativedelta(day=high if half % 2 else low)
