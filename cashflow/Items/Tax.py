import cvxpy as cp
import numpy as np

from cashflow.Item import Brackets, Item, Money, per_year
from cashflow.Items.Employer401k import Employer401k
from cashflow.Items.Salary import Salary
from cashflow.TaxTables import TAX_TABLES, read_brackets


class Tax(Item):
    """Estimates the tax on one of your incomes with yearly tax brackets. It works for pay, something you
    sell, or a retirement withdrawal. Add one for each tax, such as federal and state.

    salary: the income it comes out of, entered before tax
    table: a built-in tax table. Leave empty to enter your own brackets
    brackets: yearly income where each rate starts, such as 0: 2%; 10000: 4%.
        For one flat rate, enter 0: 5%
    other: your other income this year, before tax. It fills the lower brackets first, so this income is
        taxed at the right rate. Use it for a one-time sale or withdrawal. Leave it at 0 for your main pay
    deduction: yearly income that isn't taxed, with your own brackets
    credit: yearly amount taken off the tax, with your own brackets
    pretax: a workplace plan whose traditional contributions lower this tax.
        Usually set for income taxes, but not for Social Security or Medicare
    """
    label, group, from_pay = "Tax", "Income and taxes", True

    def __init__(self, name, plan, salary: Salary, table: TAX_TABLES = None, brackets: Brackets = None,
                 other: Money = 0, deduction: Money = 0, credit: Money = 0, pretax: Employer401k = None):
        self.setup()

    def rates(self):
        """([(yearly income, rate from there on), ...], deduction, credit)"""
        return TAX_TABLES[self.table] if self.table else (read_brackets(self.brackets), self.deduction, self.credit)

    def on_income(self, income):
        """The tax on this much yearly income."""
        steps, deduction, credit = self.rates()
        ends = [start for start, _ in steps[1:]] + [float("inf")]
        return max(0, sum(rate * max(0, min(income - deduction, end) - start)
                          for (start, rate), end in zip(steps, ends)) - credit)

    @property
    def usual(self):
        """The tax each time, before any workplace plan lowers it."""
        times = per_year(self.salary.every)
        yearly = times * self.salary.value * self.salary.taxed
        return (self.on_income(self.other + yearly) - self.on_income(self.other)) / times

    def evaluate(self):
        steps, deduction, credit = self.rates()
        paychecks = per_year(self.salary.every)
        pay = self.salary.value * self.salary.taxed * self.salary.due
        if self.pretax is not None:
            pay = pay - self.pretax.traditional
        over = self.other + paychecks * pay - deduction

        already = self.on_income(self.other)
        tax, previous = -credit, 0
        for start, rate in steps:
            tax = tax + (rate - previous) * cp.pos(over - start)
            previous = rate

        if self.pretax is None:
            return -(np.maximum(0, tax.value) - already) / paychecks
        withheld = self.choose()
        self.require(paychecks * withheld >= tax - already)
        return -withheld
