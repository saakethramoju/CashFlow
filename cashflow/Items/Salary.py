from cashflow.Item import WEEK, Item


class Salary(Item):
    """Take-home pay."""

    def __init__(self, name, plan, value, every=2 * WEEK, first=None):
        self.setup()

    def evaluate(self):
        return self.value * self.due
