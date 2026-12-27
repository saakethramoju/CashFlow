from cashflow.Item import MONTH, Item


class Expense(Item):
    def __init__(self, name, plan, value, every=MONTH, first=None):
        self.setup()

    def evaluate(self):
        return -self.value * self.due
