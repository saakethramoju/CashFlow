# CashFlow

Describe your money as Items, add them to a plan, and let an optimizer decide
where each dollar goes. The structure is inspired by
[FullFlow](https://github.com/saakethramoju/FullFlow).

```
pip install -r requirements.txt
```

Put your budget in `main.py`, which git ignores, and run `python main.py`.

- `cashflow/`: the `Item` base class and the `Optimizer`
- `cashflow/Items/`: one file per kind of Item, with its settings explained at the top
- `cashflow/Optimizers/`: one file per `method=` you can solve with

## Split a paycheck

```python
from datetime import date
from cashflow import (MONTH, WEEK, Optimizer, max_purchase, max_savings, CarPurchase, Employer401k,
                      Expense, Goal, Loan, RothIRA, Salary, SavingsAccount)

payday = date.today()
plan = Optimizer(name="My plan")

Pay = Salary("Paycheck", plan, 2500, first=payday)
Rent = Expense("Rent", plan, 1300, first=date(2027, 1, 1))
Spending = Expense("Everyday spending", plan, 450, every=2 * WEEK, first=payday)

StudentLoan = Loan("Student loan", plan, balance=18_000, rate=0.068, payment=208, first=date(2027, 1, 15))
Checking = SavingsAccount("Checking", plan, balance=1_200, minimum=500)
CashManagement = SavingsAccount("Cash management", plan, balance=5_000, rate=0.035, minimum=4_000)
Roth = RothIRA("Roth IRA", plan, balance=5_000, rate=0.06)
Work401k = Employer401k("401(k)", plan, Pay, gross=3_270, balance=12_000, rate=0.06,
                        tax_now=0.27, tax_later=0.18, match=0.5, match_up_to=0.06)
Travel = Goal("Travel", plan, 2_000, by=date(2027, 7, 1), every=2 * WEEK, first=payday)

plan.solve(method=max_savings, filename="plan.xlsx", show=True)
```

The Today column is what to do with this paycheck. Each run plans from today, so
enter current balances and rerun every payday. Anything due today counts as unpaid.

Bills and minimum balances come first. The method only decides what happens to
the money left after those.

## See what an emergency changes

Add it and solve again, then compare the two tables:

```python
Emergency = Expense("Emergency", plan, 1_800, every=None)
plan.solve()
```

If you already paid it from an account, lower that account's balance instead. If
it went on a credit card, add a `Loan` with the card's rate and payment.

## Find how much car you can afford

Leave out `price`, and `max_purchase` finds the highest one that fits:

```python
Car = CarPurchase("New car", plan, rate=0.07, months=60, max_payment=500, down=4_000,
                  insurance=150, sales_tax=0.07, first=date(2027, 6, 1))
plan.solve(method=max_purchase)
```

`max_payment` covers the loan and insurance together. To test one car instead,
set `price` and solve with `max_savings`.

## Set money aside

`Goal` splits a target into equal amounts until a date. For fun money every
paycheck, use an `Expense`.

## Add an Item

Create `cashflow/Items/Gift.py`:

```python
from cashflow.Item import Item

class Gift(Item):
    def __init__(self, name, plan, value, every=None, first=None):
        self.setup()

    def evaluate(self):
        return self.value * self.due
```

Then add `from .Gift import Gift` to `cashflow/Items/__init__.py`. Now
`from cashflow import Gift` works.

`self.setup()` stores the arguments on `self` and adds the Item to the plan, so
every Item needs it. `evaluate()` returns the money in (+) or out (-) on every
plan date at once. Inside it you can use:

| | |
|---|---|
| `self.due` | 1 on dates the Item happens, 0 otherwise |
| `self.choose()` | An amount for each date that the optimizer picks |
| `self.accrue(start, rate, change)` | A balance with interest for the days between dates |
| `self.require(rule)` | A rule the plan must obey |
| `self.avoid(amount)` | An amount to keep at zero whenever possible |
| `self.limit_per_year(amount, limit, used)` | A cap for each calendar year |
| `self.worth = ...` | What you own (+) or owe (-) on each date |

`every` is the time between occurrences: `2 * WEEK`, `6 * MONTH`, or `None` for
something that happens once. `first` is any date it happens.

## Add an optimizer

Create `cashflow/Optimizers/less_debt.py`. It takes the plan and returns the
score to maximize. This one is `max_savings` with extra weight on clearing loans:

```python
import cvxpy as cp

from ..Items import Loan
from .max_savings import max_savings


def less_debt(plan, weight=0.002):
    owed = -sum(cp.sum(i.worth) for i in plan.items if isinstance(i, Loan))
    return max_savings(plan) - weight * owed
```

Then add `from .less_debt import less_debt` to `cashflow/Optimizers/__init__.py`
and solve with `method=less_debt`. A higher weight clears loans sooner.

## Limits

- Pay, costs, rates, and yearly limits stay the same for the whole plan.
- Investment returns are treated as certain. Real ones can be lower or negative,
  so try a few values of `rate`.
- `RothIRA` doesn't check the income limit, and `Employer401k` uses one tax rate.

Not financial advice.
