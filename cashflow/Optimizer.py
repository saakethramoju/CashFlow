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

from .Optimizers import max_savings


class Optimizer:
    line = 0.06  # for next_best_step: pay extra on loans at this rate or higher before retirement savings

    def __init__(self, name):
        self.name = name
        self.items = []

    def add(self, item):
        if item not in self.items:
            self.items.append(item)

    def solve(self, method=max_savings, filename=None, show=True, until=None):
        """method(plan) returns the score to maximize, or a list of scores, most important first.

        until defaults to 10 years out.
        """
        today = date.today()
        until = until or today + relativedelta(years=10)
        self.dates = sorted({today, until}.union(*(i.dates(today, until) for i in self.items)))
        self.days = np.array([d.days for d in np.diff(self.dates)])
        self.rules, self.avoided, self.rates = [], [], {}

        # Unspent cash carries over; short is how far it falls below zero
        self.cash = cp.Variable(len(self.dates))
        self.short = cp.Variable(len(self.dates), nonneg=True)

        # Collect the items
        for item in self.items:
            item.flow = item.evaluate()
        change = sum(i.flow for i in self.items)
        self.rules += [self.cash[0] == change[0],
                       self.cash[1:] == self.cash[:-1] + change[1:],
                       self.cash >= -self.short]

        # 1. Pay the bills, then keep the minimums, as well as the money allows
        years = np.append(self.days, 1) / 365
        trouble = years @ (10 * self.short + sum(self.avoided))
        least = self._best(-trouble)
        self.rules += [trouble <= -least + 0.001, self.short <= self.short.value + 0.001]

        # 2. With what is left, maximize the method. Each score only gets what the ones before it leave
        # (avoid idle cash, and transfers that gain less than about $1 per $1,000)
        tie = 0.01 * years @ self.cash + 5e-4 * sum(cp.norm1(i.flow) for i in self.items)
        scores = method(self)
        *first, last = scores if isinstance(scores, list) else [scores]
        for score in first:
            if isinstance(score, cp.Expression):  # it is a plain 0 when there is nothing to do
                self.rules.append(score >= self._best(score) - 0.001)
                used = {v.id for v in score.variables()}
                for item in self.items:  # keep the payoff dates this score decided
                    done = getattr(item, "paid_off", None)
                    if done is not None and item.worth is not None and used & {v.id for v in item.worth.variables()}:
                        self.rules.append(done == np.round(done.value))
        self._best(last - tie)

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

    def _best(self, score):
        settled = []
        for _ in range(2):  # settle the yes/no choices first, then refine the amounts
            problem = cp.Problem(cp.Maximize(score), self.rules + settled)
            exact = {"mip_rel_gap": 1e-9, "mip_abs_gap": 1e-6} if settled else {}  # to the cent, once they are settled
            problem.solve(solver=cp.HIGHS, highs_options=exact)
            if problem.status != cp.OPTIMAL:
                raise RuntimeError(f"No plan found ({problem.status}). Check your Items' rules.")
            settled = [v == np.round(v.value) for v in problem.variables()
                       if v.attributes["boolean"]]
            if not settled:
                break
        return problem.value

    def show(self):
        def money(x):
            return f"{x:,.2f}" if abs(x) >= 0.01 else "-"

        table = Table(title=f"{self.name}: {self.dates[0]} to {self.dates[-1]}",
                      caption="+ comes in to spend or move, - goes out")
        table.add_column("Item")
        for column in ("Today", "Next 30 days", "Next 12 months", "Final balance"):
            table.add_column(column, justify="right")
        passed = np.array([(day - self.dates[0]).days for day in self.dates])
        for item in self.items:
            table.add_row(item.name, *(money(item.flow[passed <= n].sum()) for n in (0, 30, 365)),
                          "" if item.worth is None else money(item.worth[-1]))
        table.add_row("Unspent cash", "", "", "", money(self.cash[-1]))
        console = Console(highlight=False)
        console.print(table)
        for item in self.items:
            if text := item.summary():
                console.print(f"[bold]{item.name}:[/] {text}")
        if self.short.max() > 1:
            when = self.dates[int(np.argmax(self.short > 1))]
            console.print(f"[bold red]Not enough money: short by up to "
                          f"${self.short.max():,.2f}, starting {when}")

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
