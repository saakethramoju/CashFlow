from cashflow.Item import Item, Money, Rate


class Investment(Item):
    """A brokerage account, IRA, or anything else you put money into and leave there.

    rate: the yearly return you expect. It is your own guess, not market data, so stay cautious
    limit: the most you may put in each calendar year, such as an IRA limit
    contributed: already put in this calendar year
    """
    label, group = "Investment or IRA", "Investments"
    risky = True

    def __init__(self, name, plan, balance: Money, rate: Rate, limit: Money = None,
                 contributed: Money = 0):
        self.setup()

    def evaluate(self):
        deposit = self.choose()
        if self.limit is not None:
            self.limit_per_year(deposit, self.limit, self.contributed)
        self.worth = self.accrue(self.balance, self.rate, deposit - self.withdrawn)
        return -deposit

    def after(self, amount):
        return {"balance": self.balance + amount, "contributed": self.contributed + amount}
