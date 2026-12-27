import numpy as np

from cashflow.Item import Item


class Employer401k(Item):
    """Traditional and Roth contributions on each payday, plus a match.

    salary: your Salary item, with take-home pay before any 401(k) contribution
    gross: pay per paycheck before tax
    rate: the yearly return you expect
    tax_now, tax_later: your top tax rate today, and your guess for retirement
    match, match_up_to: 0.5 and 0.06 mean 50 cents per dollar on the first 6% of pay
    limit: yearly IRS limit (2027, under 50)    contributed: already put in this year
    most: largest share of gross pay your plan accepts, or you want to put in
    """

    def __init__(self, name, plan, salary, gross, balance, rate, tax_now, tax_later,
                 match=0, match_up_to=0, roth_balance=0, limit=25_500, contributed=0, most=0.5):
        self.setup()

    def evaluate(self):
        pay = self.gross * self.salary.due
        self.traditional, self.roth, self.matched = self.choose(), self.choose(), self.choose()
        total = self.traditional + self.roth
        self.require(total <= self.most * pay)
        self.limit_per_year(total, self.limit, self.contributed)
        self.require(self.matched <= self.match * total)
        self.require(self.matched <= self.match * self.match_up_to * pay)
        taxed_later = self.accrue(self.balance, self.rate, self.traditional + self.matched)
        self.worth = (taxed_later * (1 - self.tax_later)
                      + self.accrue(self.roth_balance, self.rate, self.roth))
        return -(self.traditional * (1 - self.tax_now) + self.roth)

    def summary(self):
        paydays = np.flatnonzero(self.salary.due)
        if len(paydays):
            t = paydays[0]
            a, b, c = (x.value[t] + 0.0 for x in (self.traditional, self.roth, self.matched))
            return (f"on {self.plan.dates[t]}, put in ${a:,.2f} traditional and ${b:,.2f} Roth "
                    f"({(a + b) / self.gross:.1%} of gross pay). Employer adds ${c:,.2f}.")
