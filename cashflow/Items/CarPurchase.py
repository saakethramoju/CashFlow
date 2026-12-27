import cvxpy as cp
import numpy as np

from cashflow.Item import MONTH, Item


class CarPurchase(Item):
    """A car bought on `first` with cash down and a loan.

    price: leave out to let method=max_purchase find the most you can pay
    rate, months: the loan's yearly interest and length
    max_payment: the most you want to pay per month, loan plus insurance
    down: the most cash you want to put down
    insurance: per month    sales_tax: 0.07 means 7%
    """
    every = MONTH

    def __init__(self, name, plan, rate, months, max_payment=None, price=None, down=None,
                 insurance=0, sales_tax=0, first=None):
        self.setup()

    def evaluate(self):
        start = self.first or self.plan.dates[0]
        due = [start + n * MONTH for n in range(1, self.months + 1)]
        per_dollar = 1 / sum(np.exp(-self.rate * (day - start).days / 365) for day in due)
        bought, paying = self.on([start]), self.on(due)

        self.cash_down, self.borrowed = cp.Variable(nonneg=True), cp.Variable(nonneg=True)
        self.cost = (self.cash_down + self.borrowed) / (1 + self.sales_tax)
        self.payment = self.borrowed * per_dollar
        if self.price is not None:
            self.require(self.cost == self.price)
        if self.down is not None:
            self.require(self.cash_down <= self.down)
        if self.max_payment is not None:
            self.require(self.payment + self.insurance <= self.max_payment)

        owed_per_dollar = self.accrue(0, self.rate, bought - per_dollar * paying)
        self.worth = -self.borrowed * np.maximum(0, owed_per_dollar)
        return -(self.cash_down * bought + self.payment * paying + self.insurance * self.due)

    def summary(self):
        return (f"${self.cost.value:,.0f} car, ${self.cash_down.value:,.0f} down, then "
                f"${self.payment.value:,.2f}/month for {self.months} months "
                f"plus ${self.insurance:,.2f}/month insurance")
