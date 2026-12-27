from cashflow.Item import Item


class SavingsAccount(Item):
    def __init__(self, name, plan, balance, rate):
        self.setup()

    def evaluate(self):
        deposit, withdraw = self.choose(), self.choose()
        self.worth = self.accrue(self.balance, self.rate, deposit - withdraw)
        return withdraw - deposit
