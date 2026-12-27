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

```python
from cashflow import Optimizer, max_savings, Expense, Loan, Salary, SavingsAccount

plan = Optimizer(name="My plan")

Pay = Salary("Pay", plan, 2300)
Rent = Expense("Rent", plan, 1300)
CarLoan = Loan("Car loan", plan, balance=14_500, rate=0.072, payment=345)
Savings = SavingsAccount("Savings", plan, balance=3_000, rate=0.035, minimum=1_000)

plan.solve(method=max_savings, filename="plan.xlsx", show=True)
```

Each run plans from today, so enter current balances and rerun when something
changes. Anything due today counts as unpaid. Bills and minimum balances come
first; the method only decides what happens to the money left after those.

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
| `self.on(days)` | 1 on the dates you list, 0 otherwise |
| `self.avoid(amount)` | An amount to keep at zero whenever possible |
| `self.limit_per_year(amount, limit, used)` | A cap for each calendar year |
| `self.worth = ...` | What you own (+) or owe (-) on each date |

An Item can also define `summary()`, which returns a sentence to print after
solving.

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

Not financial advice.
