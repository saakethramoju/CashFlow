# CashFlow

Tells you where to put your money today. Enter what you earn, owe, and save, and
an optimizer works out what to pay, move, and keep. The structure is inspired by
[FullFlow](https://github.com/saakethramoju/FullFlow).

## Run it

```
pip install -r requirements.txt
streamlit run app.py
```

It opens in your browser and runs only on your computer. The first time, choose the
folder where your data is kept.

1. **Items:** add your checking account, income, bills, debts, and savings, one at a
   time or from an Excel file (in **Settings**).
2. **Plan:** choose how far ahead to plan, then press **Optimize now**. It lists what
   to pay, move, and keep today. Do it any day you like.
3. Save what you actually did, and your balances and history update.

## What-ifs

A what-if is a copy of your plan that you can change freely: add, edit, or leave out
any item, or pick a different goal. Make as many as you like, and **Compare** shows
them side by side over any length of time.

A what-if stores only what you changed, so it keeps up with your real balances. If you
go through with one, **Make real** applies it to your real plan.

## Your data stays private

This repo holds only code. Everything you enter is saved in one file, `cashflow.db`,
in the folder you chose. Nothing is sent anywhere.

- Every balance, rate, and amount you save is kept with its date, along with what each
  plan advised and what you did. **History** charts it and exports it to Excel.
- **Settings** shows the folder, moves you to another one, and saves backup copies.
- The only thing kept outside the folder is its location, in `~/.cashflow/location.txt`.

## How it decides

1. Pay everything due, and keep enough for the bills due in the next 14 days
   (adjustable) without counting on paychecks that haven't arrived.
2. Fill the minimum balances you set.
3. Put what is left wherever it leaves you with the most.

## Add your own kind of Item

Create `cashflow/Items/Gift.py`, then add `from .Gift import Gift` to
`cashflow/Items/__init__.py`. It shows up in the app by itself.

```python
from datetime import date

from cashflow.Item import Every, Item, Money


class Gift(Item):
    """Money someone gives you.

    value: the amount
    """
    label, group = "Gift", "Income and taxes"

    def __init__(self, name, plan, value: Money, every: Every = None, first: date = None):
        self.setup()

    def evaluate(self):
        return self.value * self.due
```

- The labels (`Money`, `Rate`, `Every`, `date`, or another Item) tell the app which
  box to show. The docstring becomes its help text.
- `label` is its name in the app, and `group` is the section it is listed under.
- `self.setup()` stores the arguments and adds the Item to the plan. Always call it.
- `evaluate()` returns the money in (+) or out (-) on every plan date at once.

| Inside `evaluate()` | Meaning |
|---|---|
| `self.due` | 1 on dates the Item happens, 0 otherwise |
| `self.on(days)` | 1 on the dates you list, 0 otherwise |
| `self.choose()` | An amount for each date that the optimizer picks |
| `self.accrue(start, rate, change)` | A balance with interest for the days between dates |
| `self.require(rule)` | A rule the plan must obey |
| `self.avoid(amount)` | An amount to keep at zero whenever possible |
| `self.limit_per_year(amount, limit, used)` | A cap for each calendar year |
| `self.worth = ...` | What you own (+) or owe (-) on each date |

## Add your own goal

Create `cashflow/Optimizers/less_debt.py`, then add
`from .less_debt import less_debt` to `cashflow/Optimizers/__init__.py`. It returns
the score to maximize, and you can pick it in **Settings**.

```python
import cvxpy as cp

from ..Items import Loan
from .max_savings import max_savings


def less_debt(plan, weight=0.002):
    owed = -sum(cp.sum(i.worth) for i in plan.items if isinstance(i, Loan))
    return max_savings(plan) - weight * owed
```

## Use it without the app

```python
from cashflow import Optimizer, max_savings, Expense, Loan, Salary, SavingsAccount

plan = Optimizer(name="My plan")
Pay = Salary("Pay", plan, 2300)
Rent = Expense("Rent", plan, 1200)
CarLoan = Loan("Car loan", plan, balance=14_500, rate=0.072, payment=345)
Savings = SavingsAccount("Savings", plan, balance=3_000, rate=0.035, minimum=1_000)
plan.solve(method=max_savings, filename="plan.xlsx", show=True)
```

## Limits

- The built-in tax tables are for 2027 and cover US federal, Social Security, Medicare,
  and California. For anything else, type the brackets, such as `0: 10%; 12000: 12%`,
  or one rate, such as `0: 5%`. Update `TaxTables.py` yearly.
- Amounts are shown in dollars.
- Pay and costs don't grow, and expected investment returns are treated as certain.
  Real returns can be lower or negative, so enter cautious ones.
- Something you buy counts as money spent. Its value afterward isn't included.
- It never moves money. You make every payment and transfer yourself.

Not financial advice.
