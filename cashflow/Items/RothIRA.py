from cashflow.Item import Item


class RothIRA(Item):
    """After-tax money in, up to a yearly limit. Nothing comes out.

    rate: the yearly return you expect from the index you pick
    limit: yearly IRS limit (2027, under 50)    contributed: already put in this year
    """

    def __init__(self, name, plan, balance, rate, limit=7_500, contributed=0):
        self.setup()

    def evaluate(self):
        deposit = self.choose()
        self.limit_per_year(deposit, self.limit, self.contributed)
        self.worth = self.accrue(self.balance, self.rate, deposit)
        return -deposit
