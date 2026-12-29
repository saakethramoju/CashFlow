from datetime import date

import cvxpy as cp
import numpy as np

from cashflow.Item import Item, Rate
from cashflow.Items.Employer401k import Employer401k
from cashflow.Items.Salary import Salary
from cashflow.TaxTables import TAX_TABLES


class Tax(Item):
    """Tax withheld from each paycheck.

    table: a table from TaxTables.py. Leave empty to use a flat rate
    pretax: a 401(k) whose traditional contributions lower this tax. Leave empty
        for Social Security, Medicare, and state disability
    """

    def __init__(self, name, plan, salary: Salary, table: TAX_TABLES = None, rate: Rate = 0,
                 pretax: Employer401k = None):
        self.setup()

    def evaluate(self):
        brackets, deduction, credit = TAX_TABLES[self.table] if self.table else ([(0, self.rate)], 0, 0)
        day = date(2027, 1, 1)
        paychecks = round(365.25 / (day + self.salary.every - day).days) if self.salary.every else 1

        pay = self.salary.value * self.salary.due
        if self.pretax is not None:
            pay = pay - self.pretax.traditional
        over = paychecks * pay - deduction

        tax, previous = -credit, 0
        for start, rate in brackets:
            tax = tax + (rate - previous) * cp.pos(over - start)
            previous = rate

        if self.pretax is None:
            return -np.maximum(0, tax.value) / paychecks
        withheld = self.choose()
        self.require(paychecks * withheld >= tax)
        return -withheld
