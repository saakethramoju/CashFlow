from cashflow.Item import Item, Money, Rate


class SavingsAccount(Item):
    """Checking, savings, or cash management: money moves in and out freely.

    rate: interest it pays per year, from your bank's website. It doesn't update by itself, so
        change it when your bank does
    minimum: filled first if the balance starts below it, then kept
    priority: when several are below their minimums, higher numbers fill first
    """
    label, group = "Checking or savings", "Accounts"
    fixed_rate = True

    def __init__(self, name, plan, balance: Money, rate: Rate = 0, minimum: Money = 0,
                 priority: int = 1):
        self.setup()

    def evaluate(self):
        deposit, withdraw, below = self.choose(), self.choose(), self.choose()
        self.worth = self.accrue(self.balance, self.rate, deposit - withdraw)
        self.require(self.worth + below >= self.minimum)
        self.avoid(self.priority * below)
        broken = self.choose()  # don't break one minimum just to fill another
        self.require(self.worth + broken >= min(self.balance, self.minimum))
        self.avoid(0.1 * broken)
        return withdraw - deposit

    def after(self, amount):
        return {"balance": self.balance + amount}

    def summary(self):
        low = [day for day, x in zip(self.plan.dates, self.worth) if x < self.minimum - 1]
        if low:
            return f"below its ${self.minimum:,.0f} minimum, last on {low[-1]}"
