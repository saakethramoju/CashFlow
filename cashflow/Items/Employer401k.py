from cashflow.Item import Item, Money, Rate
from cashflow.Items.Salary import Salary


class Employer401k(Item):
    """Traditional and Roth contributions, taken from each paycheck.

    Choose it as pretax in your income Tax items, so that traditional
    contributions lower those taxes.

    rate: the yearly return you expect. A guess, so stay cautious
    tax_later: your guess at the tax rate on traditional money in retirement
    most: largest share of each paycheck to contribute
    limit: yearly IRS limit (2027, under 50)
    contributed: already put in this calendar year
    """

    def __init__(self, name, plan, salary: Salary, balance: Money = 0, roth_balance: Money = 0,
                 rate: Rate = 0.05, tax_later: Rate = 0.20, most: Rate = 0.10,
                 limit: Money = 25_500, contributed: Money = 0):
        self.setup()

    def evaluate(self):
        self.traditional, self.roth = self.choose(), self.choose()
        total = self.traditional + self.roth
        self.require(total <= self.most * self.salary.value * self.salary.due)
        self.limit_per_year(total, self.limit, self.contributed)
        self.worth = (self.accrue(self.balance, self.rate, self.traditional) * (1 - self.tax_later)
                      + self.accrue(self.roth_balance, self.rate, self.roth))
        return -total

    def summary(self):
        if not self.salary.due.any():
            return None
        t = self.salary.due.argmax()
        pre, post = (100 * x.value[t] / self.salary.value for x in (self.traditional, self.roth))
        return f"on {self.plan.dates[t]}, contribute {pre:.1f}% traditional and {post:.1f}% Roth"
