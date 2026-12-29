"""Turns saved items into a plan, and a plan into things to do today."""
import inspect
import math
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from .Item import Every, Item
from .Items import *
from .Optimizer import Optimizer


# ---- What each kind of Item needs, read from its constructor ----

LABELS = {"value": "Amount", "every": "How often", "first": "Date it happens", "rate": "Yearly rate",
          "taken": "Date you will borrow it", "tax_later": "Tax rate in retirement",
          "most": "Most of each paycheck", "contributed": "Contributed this year",
          "limit": "Yearly limit", "pretax": "401(k) that lowers this tax", "table": "Tax table"}


def words(field):
    return LABELS.get(field) or field.replace("_", " ").capitalize()

def kinds():
    """Every kind of Item, including ones you add to Items/."""
    return {cls.__name__: cls for cls in sorted(Item.__subclasses__(), key=lambda c: c.__name__)
            if not cls.__name__.startswith("_")}


def fields(cls):
    """{argument: (kind of value, default)}; the default is inspect._empty if required."""
    arguments = list(inspect.signature(cls.__init__).parameters.values())[3:]  # self, name, plan
    return {a.name: (a.annotation, a.default) for a in arguments}


def is_item(kind):
    return inspect.isclass(kind) and issubclass(kind, Item)


def to_text(value):
    """A settings value as plain JSON."""
    if isinstance(value, relativedelta):
        return {k: getattr(value, k) for k in ("years", "months", "days") if getattr(value, k)}
    return value.isoformat() if isinstance(value, date) else value


def from_text(kind, value):
    if value is None:
        return None
    if kind is Every:
        return relativedelta(**value)
    return date.fromisoformat(value) if kind is date else value


def required(field, default):
    """The app also insists on dates and minimums, so nothing important is assumed."""
    return default is inspect._empty or field in ("first", "minimum")


def missing(item):
    """Required inputs that are still empty."""
    return [f for f, (_, default) in fields(kinds()[item["type"]]).items()
            if required(f, default) and item["settings"].get(f) is None]


# ---- Build and solve ----

class _Reserve(Item):
    """Keeps enough in the main account today for the bills due soon.

    It doesn't count on paychecks that haven't arrived yet.
    """

    def __init__(self, name, plan, account, amount):
        self.setup()

    def evaluate(self):
        below = self.choose()
        self.require(self.account.worth[0] + below[0] >= self.account.minimum + self.amount)
        self.avoid(100 * below)
        return 0 * self.due


def bills(items, days):
    """Required payments from tomorrow through that many days from now."""
    start, end = date.today() + timedelta(days=1), date.today() + timedelta(days=days)
    total = 0
    for item in items.values():
        if isinstance(item, Loan):
            total += min(item.balance, item.payment * len(Item.dates(item, start, end)))
        elif isinstance(item, Expense):
            total += max(0, item.value) * len(Item.dates(item, start, end))
    return total


def build(db, name="CashFlow"):
    """The Optimizer with every open, complete item. Returns it and {id: Item}."""
    today, plan, made = date.today(), Optimizer(name), {}
    rows = {item["id"]: item for item in db.items() if not missing(item)}
    handled = db.handled(today)

    def make(item_id):
        if item_id in made or item_id not in rows:
            return made.get(item_id)
        row, cls = rows[item_id], kinds()[rows[item_id]["type"]]
        values = {}
        for field, (kind, default) in fields(cls).items():
            value = row["settings"].get(field, to_text(None if default is inspect._empty else default))
            values[field] = make(value) if is_item(kind) else from_text(kind, value)
            if is_item(kind) and default is inspect._empty and values[field] is None:
                return None  # it depends on an item that is closed or incomplete

        since = db.updated(item_id, "balance")
        if values.get("taken") and values["taken"] < today:
            since, values["taken"] = max(since, values["taken"]), None
        if cls.fixed_rate and not values.get("taken"):  # interest since the balance was entered
            values["balance"] *= math.exp(values["rate"] * (today - since).days / 365)
        if "contributed" in values and db.updated(item_id, "contributed").year < today.year:
            values["contributed"] = 0

        made[item_id] = cls(row["name"], plan, **values)
        made[item_id].skip = today if item_id in handled else None
        return made[item_id]

    for item_id in rows:
        make(item_id)
    items = {i: item for i, item in made.items() if item is not None}
    if account := items.get(db.setting("main")):
        _Reserve("Reserve", plan, account, bills(items, db.setting("reserve_days", 14)))
    return plan, items


def scheduled(item):
    return "first" in vars(item)


def due_on(item, day):
    """Whether it happens that day, even if you have already handled it."""
    skip, item.skip = item.skip, None
    due = scheduled(item) and day in Item.dates(item, day, day)
    item.skip = skip
    return due


def short(day):
    return f"{day:%b} {day.day}"


def warnings(db, main):
    """Anything that would make a plan misleading."""
    today, found, rows = date.today(), [], db.items()
    for row in rows:
        if gaps := missing(row):
            found.append(f"**{row['name']}** is left out until you fill in: {', '.join(map(words, gaps)).lower()}.")
    if main:
        since, (_, items) = db.updated(main, "balance"), build(db)
        days = db.setting("reserve_days", 14)
        kept = sum(getattr(i, "minimum", 0) for i in items.values())
        if kept < bills(items, 30):
            found.append(f"Your minimums add up to ${kept:,.2f}, less than a month of bills. "
                         "Extra payments can't easily be undone if something comes up.")
        if (soon := bills(items, days)) > sum(
                i.balance for i in items.values() if isinstance(i, SavingsAccount)):
            found.append(f"You have less in your accounts than the ${soon:,.2f} of bills due in the "
                         f"next {days} days, so you need a paycheck to arrive first.")
        passed = [f"{item.name} ({short(day)})" for item in items.values() if scheduled(item)
                  for day in Item.dates(item, since + timedelta(days=1), today - timedelta(days=1))]
        if passed:
            found.append(f"These came due after you last entered your balances on {short(since)}: "
                         f"{', '.join(passed)}. Check that your balances include them.")
    return found


# ---- Advice ----

def next_due(item, today):
    if not scheduled(item):
        return None
    days = Item.dates(item, today + timedelta(days=1), today + relativedelta(years=2))
    return min(days) if days else None


def advise(items, main, days):
    """One row per item: what to do with it today, and why."""
    today, rows = date.today(), []
    account = items[main]

    for item_id, item in items.items():
        if item_id == main or isinstance(item, (Salary, Tax, Employer401k)):
            continue
        amount = round(float(-item.flow[0]), 2)
        if abs(amount) < 1:
            amount = 0.0
        upcoming = next_due(item, today)
        cost = getattr(item, "payment", getattr(item, "value", 0))
        due = due_on(item, today) and item.skip is None

        if isinstance(item, Loan):
            action = "Pay" if amount else "Nothing today"
            extra = amount - (cost if due else 0)
            why = ("Required payment" if due and extra < 1 else
                   f"Required ${cost:,.2f} plus extra at {item.rate:.2%}" if due else
                   f"Extra: saves {item.rate:.2%} a year" if amount else
                   f"${min(cost, item.balance):,.2f} due {short(upcoming)}" if upcoming else "")
        elif isinstance(item, Expense):
            action = "Pay" if amount > 0 else "Receive" if amount < 0 else "Nothing today"
            why = "Due today" if amount else f"${cost:,.2f} on {short(upcoming)}" if upcoming else ""
        else:
            action = "Move in" if amount > 0 else "Take out" if amount < 0 else "Nothing today"
            low = getattr(item, "minimum", 0) and item.balance < item.minimum - 1
            rate = getattr(item, "rate", None)
            why = ("Filling its minimum first" if amount > 0 and low else
                   "Needed for bills or a better use" if amount < 0 else
                   f"Earns {rate:.2%}" if amount and isinstance(rate, (int, float)) else "")
        rows.append(dict(id=item_id, item=item.name, action=action, amount=abs(amount),
                         signed=amount, why=why))

    # What stays in the main account, and what it is for
    kept, soon = float(account.worth[0] + account.plan.cash[0]), bills(items, days)
    why = [f"${soon:,.0f} of bills soon"] if soon else []
    why += [f"${account.minimum:,.0f} minimum"] if account.minimum else []
    rows.insert(0, dict(id=main, item=account.name, action="Keep", amount=round(kept, 2), signed=0.0,
                        why=" + ".join(why)))
    return rows


def schedule(items, main):
    """Later moves in the plan, one row each."""
    rows = []
    for item_id, item in items.items():
        if item_id == main or isinstance(item, Tax):
            continue
        for day, flow in list(zip(item.plan.dates, item.flow))[1:]:
            if abs(flow) >= 1:
                rows.append(dict(date=day, item=item.name, amount=round(float(flow), 2)))
    return sorted(rows, key=lambda r: (r["date"], r["item"]))


def record(db, run_id, main, fixed, actual):
    """Save what you did: update balances, and mark today's due items as handled.

    fixed: money from pay less taxes today    actual: {item_id: amount you put in}
    """
    today, (_, items) = date.today(), build(db)
    changes = {i: new for i, amount in actual.items() if amount and (new := items[i].after(amount))}
    out = sum(actual.values())
    changes[main] = items[main].after(fixed - out)
    db.update(changes)
    db.save_actual(run_id, actual)
    due = {i for i, item in items.items() if due_on(item, today)}
    db.handle(db.handled(today) | due, today)
