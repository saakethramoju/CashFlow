from cashflow.Item import Item, Money, Rate


class RothIRA(Item):
    """After-tax money in, up to a yearly limit. Nothing comes out.

    rate: the yearly return you expect. A guess, so stay cautious
    limit: yearly IRS limit (2026 and 2027, under 50)
    contributed: already put in this calendar year
    """

    def __init__(self, name, plan, balance: Money, rate: Rate, limit: Money = 7_500,
                 contributed: Money = 0):
        self.setup()

    def evaluate(self):
        deposit = self.choose()
        self.limit_per_year(deposit, self.limit, self.contributed)
        self.worth = self.accrue(self.balance, self.rate, deposit)
        return -deposit

    def after(self, amount):
        return {"balance": self.balance + amount, "contributed": self.contributed + amount}
