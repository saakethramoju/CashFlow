import numpy as np

from cashflow.Item import MONTH, Item


class Loan(Item):
    """Never behind schedule, and free to pay extra.

    After paying ahead, it may skip payments. Some lenders don't allow that.
    """

    def __init__(self, name, plan, balance, rate, payment, every=MONTH, first=None):
        self.setup()

    def evaluate(self):
        pay = self.choose()
        owed = self.accrue(self.balance, self.rate, -pay)
        minimum = self.accrue(self.balance, self.rate, -self.payment * self.due)
        self.require(owed <= np.maximum(0, minimum))
        self.worth = -owed
        return -pay
