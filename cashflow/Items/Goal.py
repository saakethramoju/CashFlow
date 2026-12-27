from cashflow.Item import MONTH, Item


class Goal(Item):
    """Set aside equal amounts for something you will buy on a date, like a trip.

    balance: what you have already set aside
    """

    def __init__(self, name, plan, target, by, balance=0, every=MONTH, first=None):
        self.setup()

    def dates(self, start, end):
        saving = super().dates(start, min(end, self.by))
        return saving + [self.by] * (start <= self.by <= end)

    def evaluate(self):
        dates = self.plan.dates
        saving = super().dates(dates[0], self.by) or [self.by]
        self.times = len(saving)
        self.amount = max(0, self.target - self.balance) / self.times
        put_in = self.amount * self.on(saving)
        saved = self.accrue(self.balance, 0, put_in)
        self.worth = saved * [day < self.by for day in dates]
        return -put_in

    def summary(self):
        return (f"set aside ${self.amount:,.2f}, {self.times} times, "
                f"to have ${self.target:,.0f} by {self.by}")
