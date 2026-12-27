"""Collects every Item's evaluate() and finds the best plan."""
from datetime import date
from pathlib import Path

import cvxpy as cp
import numpy as np
from dateutil.relativedelta import relativedelta
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from rich.console import Console
from rich.table import Table


def max_savings(plan):
    """Everything you own minus everything you owe, on the last date."""
    return plan.cash[-1] + sum(i.worth[-1] for i in plan.items if i.worth is not None)


class Optimizer:
    def __init__(self, name):
        self.name = name
        self.items = []

    def add(self, item):
        if item not in self.items:
            self.items.append(item)

    def solve(self, method=max_savings, filename=None, show=True, until=None):
        """method(plan) returns the score to maximize. until defaults to 10 years out."""
        today = date.today()
        until = until or today + relativedelta(years=10)
        self.dates = sorted({today, until}.union(*(i.dates(today, until) for i in self.items)))
        self.days = np.array([d.days for d in np.diff(self.dates)])
        self.rules = []

        # Collect the items
        for item in self.items:
            item.flow = item.evaluate()

        # Unspent cash carries over and cannot go below zero
        self.cash = cp.Variable(len(self.dates), nonneg=True)
        self.short = cp.Variable(len(self.dates), nonneg=True)
        change = sum(i.flow for i in self.items) + self.short
        self.rules += [self.cash[0] == change[0],
                       self.cash[1:] == self.cash[:-1] + change[1:]]

        # Maximize the method; run short only if unavoidable, as late as possible
        penalty = np.linspace(1001, 1000, len(self.dates)) @ self.short
        tie = 1e-4 * self.cash[-1]  # all else equal, leave money in its account
        problem = cp.Problem(cp.Maximize(method(self) - penalty - tie), self.rules)
        problem.solve(solver=cp.HIGHS)
        if problem.status != cp.OPTIMAL:
            raise RuntimeError(f"No plan found ({problem.status}). Check your Items' rules.")

        # Replace the solved expressions with plain numbers
        def numbers(x):
            return x.value if isinstance(x, cp.Expression) else x
        self.cash, self.short = numbers(self.cash), numbers(self.short)
        for item in self.items:
            item.flow, item.worth = numbers(item.flow), numbers(item.worth)

        if show:
            self.show()
        if filename:
            self.save(filename)

    def show(self):
        table = Table(title=f"{self.name}: {self.dates[0]} to {self.dates[-1]}")
        table.add_column("Item")
        for column in ("Next date", "Next amount", "Total", "Final balance"):
            table.add_column(column, justify="right")
        for item in self.items:
            moves = np.flatnonzero(np.abs(item.flow) >= 0.01)
            upcoming = (str(self.dates[moves[0]]), f"{item.flow[moves[0]]:,.2f}"
                        ) if len(moves) else ("", "")
            table.add_row(item.name, *upcoming, f"{item.flow.sum():,.2f}",
                          "" if item.worth is None else f"{item.worth[-1] + 0.0:,.2f}")
        table.add_row("Unspent cash", "", "", "", f"{self.cash[-1]:,.2f}")
        Console().print(table)
        if self.short.sum() > 0.01:
            when = self.dates[int(np.argmax(self.short > 0.01))]
            Console().print(f"[bold red]Short by ${self.short.sum():,.2f}, starting {when}")

    def save(self, filename):
        """Excel file with one row per date: money moved, and balances."""
        book = Workbook()
        amounts, balances = book.active, book.create_sheet("Balances")
        amounts.title = "Amounts"
        held = [i for i in self.items if i.worth is not None]
        columns = {
            amounts: {i.name: i.flow for i in self.items},
            balances: {**{i.name: i.worth for i in held}, "Unspent cash": self.cash},
        }
        for sheet, data in columns.items():
            sheet.append(["Date", *data])
            for t, day in enumerate(self.dates):
                sheet.append([day, *(round(float(x[t]), 2) + 0.0 for x in data.values())])
            for row in sheet.iter_rows(min_row=2, min_col=2):
                for cell in row:
                    cell.number_format = "#,##0.00;[Red]-#,##0.00;-"
            for cell in sheet[1]:
                cell.font = Font(bold=True)
                cell.alignment = Alignment(horizontal="right" if cell.column > 1 else "left")
                sheet.column_dimensions[cell.column_letter].width = max(13, len(cell.value) + 2)
            sheet.freeze_panes = "B2"
        book.save(Path(filename).with_suffix(".xlsx"))
