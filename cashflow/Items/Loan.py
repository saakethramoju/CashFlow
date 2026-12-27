import cvxpy as cp
import numpy as np

from cashflow.Item import MONTH, Item


class Loan(Item):
    """The required payment on every due date until it is gone, plus any extra.

    Works for a credit card balance too.
    """

    def __init__(self, name, plan, balance, rate, payment, every=MONTH, first=None):
        self.setup()

    def evaluate(self):
        pay = self.choose()
        owed = self.accrue(self.balance, self.rate, -pay)
        slowest = np.maximum(0, self.accrue(self.balance, self.rate, -self.payment * self.due))
        self.require(owed <= slowest)

        # On each due date: pay the required amount, or be paid off
        t = np.flatnonzero(self.due)
        paid_off = cp.Variable(len(t), boolean=True)
        self.require(pay[t] >= self.payment * (1 - paid_off))
        self.require(owed[t] <= cp.multiply(slowest[t], 1 - paid_off))

        self.worth = -owed
        return -pay
