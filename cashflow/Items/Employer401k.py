from cashflow.Item import Item, Money, Rate
from cashflow.Items.Salary import Salary


class Employer401k(Item):
    """Retirement contributions taken from each paycheck: traditional, Roth, or both.

    Choose it in your income Tax items too, so that traditional contributions
    lower those taxes.

    salary: the income it comes out of, entered as gross pay
    balance: traditional money, including any employer match. Planned withdrawals come from here
    rate: the yearly return you expect. A guess, so stay cautious
    match: what your employer adds per dollar. 50% means 50 cents
    match_up_to: the share of your pay that gets matched
    tax_later: your guess at the tax rate on traditional money in retirement
    most: the largest share of each paycheck to contribute. 0% means none
    limit: yearly limit (2027 US limit, under 50)
    contributed: already put in this calendar year
    """
    label, group, from_pay = "401(k) or workplace plan", "Investments", True
    risky = True

    def __init__(self, name, plan, salary: Salary, balance: Money = 0, roth_balance: Money = 0,
                 rate: Rate = 0.05, match: Rate = 0, match_up_to: Rate = 0, most: Rate = 0.10,
                 tax_later: Rate = 0.20, limit: Money = 25_500, contributed: Money = 0):
        self.setup()

    def evaluate(self):
        pay = self.salary.value * self.salary.due
        self.traditional, self.roth, matched = self.choose(), self.choose(), self.choose()
        total = self.traditional + self.roth
        self.require(total <= self.most * pay)
        self.limit_per_year(total, self.limit, self.contributed)
        self.require(matched <= self.match * total)
        self.require(matched <= self.match * self.match_up_to * pay)
        self.matched = matched
        self.worth = (self.accrue(self.balance, self.rate, self.traditional + matched - self.withdrawn)
                      * (1 - self.tax_later)
                      + self.accrue(self.roth_balance, self.rate, self.roth))
        return -total

    def summary(self):
        if not self.salary.due.any() or not self.most:
            return None
        t = self.salary.due.argmax()
        pre, post = (100 * x.value[t] / self.salary.value + 0.0 for x in (self.traditional, self.roth))
        return f"set your contribution to {pre:.1f}% traditional and {post:.1f}% Roth for the next paycheck"
