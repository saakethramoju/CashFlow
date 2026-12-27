# CashFlow

Describe your money as Items, add them to a plan, and let an optimizer decide
where each dollar goes. The structure is inspired by
[FullFlow](https://github.com/saakethramoju/FullFlow).

```
pip install -r requirements.txt
python main.py
```

- `main.py`: your budget; `filename="plan.xlsx"` saves every date to Excel
- `cashflow/`: the `Item` base class and the `Optimizer`
- `cashflow/Items/`: one file per kind of Item

Each run plans from today. Enter your current balances, follow the next few
steps, and run it again when something changes. Anything due today counts as
unpaid.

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
| `self.worth = ...` | What you own (+) or owe (-) on each date |

`every` is the time between occurrences: `2 * WEEK`, `6 * MONTH`, or `None` for
something that happens once. `first` is any date it happens.

Not financial advice. Rates are fixed for the whole plan, and real investment
returns can be lower or negative.
