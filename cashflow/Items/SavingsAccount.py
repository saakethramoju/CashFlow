from cashflow.Item import Item


class SavingsAccount(Item):
    """Checking, savings, or cash management: money moves in and out freely.

    minimum: filled first if the balance starts below it, then kept.
    """

    def __init__(self, name, plan, balance, rate=0, minimum=0):
        self.setup()

    def evaluate(self):
        deposit, withdraw, below = self.choose(), self.choose(), self.choose()
        self.worth = self.accrue(self.balance, self.rate, deposit - withdraw)
        self.require(self.worth + below >= self.minimum)
        self.avoid(below)
        return withdraw - deposit

    def summary(self):
        low = [day for day, x in zip(self.plan.dates, self.worth) if x < self.minimum - 1]
        if low:
            return f"below its ${self.minimum:,.0f} minimum, last on {low[-1]}"
