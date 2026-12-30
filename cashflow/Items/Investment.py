from cashflow.Item import Item, Money, Rate


class Investment(Item):
    """A brokerage account, IRA, or anything else you put money into and leave there.

    rate: the yearly return you expect. It is your own guess, not market data, so stay cautious
    goal: build the balance up to at least this much before making extra payments on debt. Bills,
        required payments, and your accounts' minimums still come first. Leave it at 0 to add money
        only when it beats everything else
    limit: the most you may put in each calendar year, such as an IRA limit
    contributed: already put in this calendar year
    """
    label, group = "Investment or IRA", "Investments"
    risky = True
    main = "rate", "goal"

    def __init__(self, name, plan, balance: Money, rate: Rate, limit: Money = None,
                 contributed: Money = 0, goal: Money = 0):
        self.setup()

    def evaluate(self):
        deposit = self.choose()
        if self.limit is not None:
            self.limit_per_year(deposit, self.limit, self.contributed)
        self.worth = self.accrue(self.balance, self.rate, deposit - self.withdrawn)
        below = self.choose()
        self.require(self.worth + below >= self.goal)
        self.avoid(0.5 * below)  # cash minimums count more
        return -deposit

    def after(self, amount):
        return {"balance": self.balance + amount, "contributed": self.contributed + amount}
