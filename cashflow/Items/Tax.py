import cvxpy as cp
import numpy as np

from cashflow.Item import Brackets, Item, Money, per_year
from cashflow.Items.Employer401k import Employer401k
from cashflow.Items.Salary import Salary
from cashflow.TaxTables import TAX_TABLES, read_brackets


class Tax(Item):
    """Tax withheld from each paycheck. Add one for each tax on your pay stub.

    salary: the income it comes out of, entered as gross pay
    table: a built-in tax table. Leave empty to enter your own brackets
    brackets: yearly income where each rate starts, such as 0: 2%; 10000: 4%.
        For one flat rate, enter 0: 5%
    deduction: yearly income that isn't taxed, with your own brackets
    credit: yearly amount taken off the tax, with your own brackets
    pretax: a workplace plan whose traditional contributions lower this tax.
        Usually set for income taxes, but not for Social Security or Medicare
    """
    label, group, from_pay = "Tax on pay", "Income and taxes", True

    def __init__(self, name, plan, salary: Salary, table: TAX_TABLES = None, brackets: Brackets = None,
                 deduction: Money = 0, credit: Money = 0, pretax: Employer401k = None):
        self.setup()

    def rates(self):
        """([(yearly income, rate from there on), ...], deduction, credit)"""
        return TAX_TABLES[self.table] if self.table else (read_brackets(self.brackets), self.deduction, self.credit)

    @property
    def usual(self):
        """The tax on one paycheck, before any workplace plan lowers it."""
        steps, deduction, credit = self.rates()
        times = per_year(self.salary.every)
        income, ends = times * self.salary.value - deduction, [start for start, _ in steps[1:]] + [float("inf")]
        tax = sum(rate * max(0, min(income, end) - start) for (start, rate), end in zip(steps, ends))
        return max(0, tax - credit) / times

    def evaluate(self):
        steps, deduction, credit = self.rates()
        paychecks = per_year(self.salary.every)
        pay = self.salary.value * self.salary.due
        if self.pretax is not None:
            pay = pay - self.pretax.traditional
        over = paychecks * pay - deduction

        tax, previous = -credit, 0
        for start, rate in steps:
            tax = tax + (rate - previous) * cp.pos(over - start)
            previous = rate

        if self.pretax is None:
            return -np.maximum(0, tax.value) / paychecks
        withheld = self.choose()
        self.require(paychecks * withheld >= tax)
        return -withheld
