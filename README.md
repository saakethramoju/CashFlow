# CashFlow

Tells you where to put your money today. Enter what you earn, owe, and save, and
an optimizer works out what to pay, move, and keep. The structure is inspired by
[FullFlow](https://github.com/saakethramoju/FullFlow).

## Run it

```
pip3 install -r requirements.txt
streamlit run app.py
```

It opens in your browser and runs only on your computer. The first time, choose the
folder where your data is kept.

1. **My money:** add your checking account, income, bills, debts, and savings, one at a
   time, from an Excel file, or from your bank.
2. **Plan:** check your balances, choose how much cash to keep, and press **Make my
   plan**. It works down a list of priorities (bills, cash cushion, employer match, high-rate
   loans, retirement savings, other loans) and tells you what to pay, move, and keep today.
3. Move the money yourself, then save what you did so your balances stay right.

Every change shows what it saved, with an **Undo** button. For every page, button, and example
situation, read the [guide](GUIDE.md), which is also in the app.

## What-ifs

A what-if is a copy of your plan that you can change freely: add, edit, or leave out
any item, or pick a different goal. Make as many as you like on the **What-ifs**
page, and compare them side by side over any length of time.

A what-if stores only what you changed, so it keeps up with your real balances. If you
go through with one, **Use it for real** puts it in your real plan.

## Plugins

Everything extra is a plugin that you turn on or off on the **Plugins** page. CashFlow
works without any of them.

| Plugin | What it does | Needs |
|---|---|---|
| Bank files | Loads CSV, OFX, QFX, and QBO files from banks and cards | Nothing |
| Bank connections (Plaid) | Fills in balances, loan details, and transactions | Your own free Plaid Trial account, US and Canada |
| US Treasury rates | Daily interest rates | Internet |
| FRED economic data | Thousands of rates, prices, and market indexes | A free FRED key |
| Find repeating bills and pay | Suggests items from your transactions | Transactions |
| Estimate everyday spending | Suggests what to set aside for the rest | 2 full months of transactions |
| Expected savings rates | Lets savings rates change the way the bond market expects | US Treasury rates |
| US stock market history | Every month since 1926, for realistic ups and downs | Internet |
| Good and bad markets | Shows how much each plan depends on investment returns | Nothing |
| Predictions | Adds a **Forecast** page | About 2 years of history for some parts |

The first two work in **My money**, under **Bank data**. Match each outside account to an
item once, and new balances wait there until you accept them. Keys are kept in your computer's own password
store, never in your data file or this repo.

Plaid's Trial allows 10 connections in total, and removing one doesn't free it up. Start
with **Use practice banks** and your Sandbox key.

## Forecasts

The **Forecast** page has three parts:

- **Your net worth:** 2,000 versions of your plan, with ups and downs taken from real stock
  market history and your own spending.
- **Rates, markets, and your own numbers:** exponential smoothing, Theta, ARIMA
  ([StatsForecast](https://github.com/Nixtla/statsforecast)), and a small neural network
  compete on your past data. One is used only if it beats assuming that nothing changes.
  [Chronos-3](https://github.com/amazon-science/chronos-forecasting), a pretrained AI model,
  can join after `pip install "chronos-forecasting>=3.0"` (a few GB).
- **How past plans did:** what each plan expected, next to what happened.

Predictions are for your information and don't change your plan. Markets are mostly
unpredictable, so the range matters more than the middle.

## Your data stays private

This repo holds only code. Everything you enter is saved in one file, `cashflow.db`,
in the folder you chose. Nothing is sent anywhere unless you turn on a plugin marked
**Uses the internet**, and each one says who it contacts.

- **History** keeps every number you change, with its date and where you saved it. You can
  fix or delete any entry. It also keeps each day's latest plan and what you did.
- **My data** lists everything that is saved. It can go back to any of the last 30 days
  you opened the app, or move your data to another folder.
- Only two things are kept outside the folder: its location, in `~/.cashflow/location.txt`,
  and plugin keys, in your computer's password store.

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

## Add your own plugin

Create `cashflow/Plugins/SpendLess.py`, then add `from .SpendLess import SpendLess`
to `cashflow/Plugins/__init__.py`. It appears on the **Plugins** page, turned off.

```python
from cashflow.Item import Rate
from cashflow.Plugin import Plugin


class SpendLess(Plugin):
    """Shows how much further you would get by cutting every bill.

    cut: how much to cut
    """
    label, group = "Spend less", "Get more from your plan"
    where = ("plan", None, "Go to Plan")

    def __init__(self, db, cut: Rate = 0.10):
        self.setup()

    def cases(self, plan=None):
        def spend_less(items):
            for item in items.values():
                if type(item).__name__ == "Expense":
                    item.value *= 1 - self.cut
        return {f"You spend {self.cut:.0%} less": spend_less}
```

`cashflow/Plugin.py` lists everything a plugin can do: bring in data, suggest items,
change items before each plan, or add cases like this one. Label a setting `Secret` to
keep it in the password store. Set `online` to who it contacts if it uses the internet,
and `effect` if it can change your plan.

## Add your own goal

Create `cashflow/Optimizers/less_debt.py`, then add
`from .less_debt import less_debt` to `cashflow/Optimizers/__init__.py`. It returns
the score to maximize, or a list of scores with the most important first. You can pick it
on **Plan**, under **How should it decide?**

```python
import cvxpy as cp

from .max_savings import max_savings


def less_debt(plan, weight=0.002):
    owed = -sum(cp.sum(i.worth) for i in plan.items if i.debt)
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

- The built-in tax tables are for 2027 and cover US federal income and long-term gains,
  Social Security, Medicare, and California. For anything else, type the brackets, such as `0: 10%; 12000: 12%`,
  or one rate, such as `0: 5%`. Update `TaxTables.py` yearly.
- Amounts are shown in dollars.
- Pay and costs don't grow, and expected investment returns are treated as certain.
  Real returns can be lower or negative, so enter cautious ones.
- Something you buy counts as money spent. Its value afterward isn't included.
- It never moves money. You make every payment and transfer yourself.

Not financial advice.
