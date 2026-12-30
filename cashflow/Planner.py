"""Turns saved items into a plan, and a plan into things to do today."""
import inspect
import json
import math
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from . import Optimizers
from .Item import MONTH, SEMIMONTHLY, Every, Item
from .Items import *
from .Optimizer import Optimizer
from .Plugin import active

REPEATS = {"Once": None, "Every week": relativedelta(days=7), "Every 2 weeks": relativedelta(days=14),
           "Twice a month": SEMIMONTHLY, "Every month": relativedelta(months=1),
           "Every 3 months": relativedelta(months=3), "Every 6 months": relativedelta(months=6),
           "Every year": relativedelta(years=1)}

LABELS = {"value": "Amount", "every": "How often", "first": "Date it happens", "rate": "Yearly rate",
          "taken": "Date you will borrow it", "tax_later": "Tax rate in retirement",
          "most": "Most of each paycheck", "contributed": "Contributed this year",
          "limit": "Yearly limit", "pretax": "Plan that lowers this tax", "goal": "Build it up to at least", "tax": "Taken out for tax", "taxed": "Part that is taxed",
          "out_of": "Comes out of", "other": "Your other income this year", "table": "Tax table",
          "in_full": "I pay it in full every month", "spending": "New charges each month",
          "client_id": "Client ID", "practice": "Use practice banks", "series": "Series to follow",
          "follows": "How closely your rates follow", "worse": "Bad market, points below",
          "better": "Good market, points above", "years": "Years of history",
          "neural_network": "Neural network", "chronos": "Chronos-3 AI model", "salary": "Comes out of", "match": "Employer match", "payment": "Required payment"}


def words(field, cls=None):
    """What to call an input. cls: the kind of item it belongs to."""
    return getattr(cls, "labels", {}).get(field) or LABELS.get(field) or field.replace("_", " ").capitalize()


def short(day):
    return f"{day:%b} {day.day}" + (f", {day.year}" if day.year != date.today().year else "")


# ---- What each kind of Item needs, read from its constructor ----

def kinds():
    """Every kind of Item, including ones you add to Items/."""
    return {cls.__name__: cls for cls in Item.__subclasses__() if not cls.__name__.startswith("_")}


def label(kind):
    return kinds()[kind].label or kind


def fields(cls):
    """{argument: (kind of value, default)}; the default is inspect._empty if there is none."""
    return {a.name: (a.annotation, a.default) for a in inspect.signature(cls.__init__).parameters.values()
            if a.name not in ("self", "name", "plan", "db")}


def is_item(kind):
    return inspect.isclass(kind) and issubclass(kind, Item)


def link_fields():
    """Names of the inputs that point at another item."""
    return {f for cls in kinds().values() for f, (kind, _) in fields(cls).items() if is_item(kind)}


def required(field, default):
    """The app also insists on dates and minimums, so nothing important is assumed."""
    return default is inspect._empty or field in ("first", "minimum")


def missing(item):
    """Required inputs that are still empty."""
    return [f for f, (_, default) in fields(kinds()[item["type"]]).items()
            if required(f, default) and item["settings"].get(f) is None]


def about(cls):
    """The general description and {input: explanation}, from the class docstring."""
    general, notes, last = [], {}, None
    for line in inspect.getdoc(cls).splitlines():
        name = line.split(":")[0]
        if ":" in line and name in fields(cls):
            last, notes[name] = name, line.split(":", 1)[1].strip()
        elif last and line.startswith("    "):
            notes[last] += " " + line.strip()
        elif line:
            general.append(line.strip())
    return " ".join(general), notes


def to_text(value):
    """A settings value in a form the database can store."""
    if isinstance(value, relativedelta):
        return next((name for name, every in REPEATS.items() if every == value), None)
    if value == SEMIMONTHLY:
        return "Twice a month"
    return value.isoformat() if isinstance(value, date) else value


def from_text(kind, value):
    if kind is Every:
        return REPEATS[value or "Once"]
    return date.fromisoformat(value) if kind is date and value else value


# ---- Build ----

class _Dates:
    """Just enough of an Item to list its dates."""
    skip, _occurrence = None, Item._occurrence

    def __init__(self, first, every):
        self.first, self.every = first, every


class _Reserve(Item):
    """Keeps enough in the main account today for the bills due soon.

    It doesn't count on paychecks that haven't arrived yet.
    """

    def __init__(self, name, plan, account, amount):
        self.setup()

    def evaluate(self):
        below = self.choose()
        kept = self.account.worth[0] + self.plan.cash[0]
        self.require(kept + below[0] >= self.account.minimum + self.amount)
        self.avoid(100 * below)
        return 0 * self.due


def bills(items, days):
    """Required payments from tomorrow through that many days from now."""
    start, end = date.today() + timedelta(days=1), date.today() + timedelta(days=days)
    return sum(item.needs(start, end) for item in items.values())


def main_account(db, plan=None):
    """The id of the account pay arrives in and bills are paid from, or None."""
    accounts = [i["id"] for i in db.items(plan) if i["type"] == "SavingsAccount"]
    chosen = db.setting("main")
    return chosen if chosen in accounts else next(iter(accounts), None)


def build(db, plan=None):
    """An Optimizer with every open, complete item. Returns it and {id: Item}."""
    today, optimizer, made = date.today(), Optimizer("CashFlow"), {}
    rows = {item["id"]: item for item in db.items(plan) if not missing(item)}
    real = {item["id"]: item for item in db.items()} if plan is not None else {}
    handled = db.handled(today)

    def make(item_id):
        """The Item, or None if it can't be used. An item that ends up depending on itself can't."""
        if item_id in made or item_id not in rows:
            return made.get(item_id)
        made[item_id] = None
        row, cls = rows[item_id], kinds()[rows[item_id]["type"]]
        values = {}
        for field, (kind, default) in fields(cls).items():
            value = row["settings"].get(field)
            if value is None and default is not inspect._empty:
                value = to_text(default)
            values[field] = make(value) if is_item(kind) else from_text(kind, value)
            if is_item(kind) and values[field] is None and (default is inspect._empty or field == "out_of" and value):
                return None  # it depends on an item that is closed or incomplete

        since = db.updated(item_id, "balance")
        if item_id in real and row["settings"].get("balance") != real[item_id]["settings"].get("balance"):
            since = today  # a balance that this what-if changed
        if values.get("taken") and values["taken"] < today:
            since, values["taken"] = max(since, values["taken"]), None
        if cls.fixed_rate and not values.get("taken") and not values.get("in_full"):  # interest since the balance was entered
            values["balance"] *= math.exp((values["rate"] or 0) * (today - since).days / 365)
        if values.get("statement") is not None:  # it is only for the first due date after you entered it
            entered = db.updated(item_id, "statement")
            due = values["first"] and min(Item.dates(_Dates(values["first"], cls.every), entered, entered + 2 * MONTH))
            if due and (due < today or due == today and item_id in handled):
                values["statement"] = None
        if "contributed" in values and db.updated(item_id, "contributed").year < today.year:
            values["contributed"] = 0

        made[item_id] = cls(row["name"], optimizer, **values)
        made[item_id].skip = today if item_id in handled else None
        return made[item_id]

    for item_id in rows:
        make(item_id)
    items = {i: item for i, item in made.items() if item is not None}
    if account := items.get(main_account(db, plan)):
        _Reserve("Reserve", optimizer, account, bills(items, db.setting("reserve_days", 14)))
    for plugin in active(db, "adjust"):
        plugin.adjust(items)
    return optimizer, items


def scheduled(item):
    return "first" in vars(item)


def due_on(item, day):
    """Whether it happens that day, even if you have already handled it."""
    skip, item.skip = item.skip, None
    due = scheduled(item) and day in Item.dates(item, day, day)
    item.skip = skip
    return due


def next_due(item):
    if not scheduled(item):
        return None
    tomorrow = date.today() + timedelta(days=1)
    days = Item.dates(item, tomorrow, tomorrow + relativedelta(years=2))
    return min(days) if days else None


# ---- Solve ----

def solve(db, until, plan=None, keep=False, change=None):
    """The best plan, as plain numbers. keep: add it to the history. change: function(items) to run first."""
    optimizer, items = build(db, plan)
    if change:
        change(items)
    main, method = main_account(db, plan), db.setting("method", "max_savings", plan)
    try:
        optimizer.solve(method=getattr(Optimizers, method), show=False, until=until)
    except RuntimeError:
        for item in items.values():
            planned = sum(i.value * len(Item.dates(i, date.today(), until)) for i in items.values()
                          if getattr(i, "out_of", None) is item)
            if planned > item.balance if hasattr(item, "balance") else False:
                raise RuntimeError(f"You plan to take ${planned:,.2f} out of {item.name}, but it has ${item.balance:,.2f}. "
                                   "Lower the amount, or change which account it comes out of.") from None
        raise
    days = optimizer.dates
    rows = advise(items, main, db.setting("reserve_days", 14))

    own = sum(i.worth for i in items.values() if i.worth is not None and not i.debt) + optimizer.cash
    owe = -sum((i.worth for i in items.values() if i.debt), 0 * optimizer.cash)
    cash = sum(i.worth for i in items.values() if isinstance(i, SavingsAccount)) + optimizer.cash
    interest = sum(-i.flow.sum() - i.worth[-1] - i.borrowed for i in items.values() if i.debt)
    lasting = -sum((i.worth for i in items.values() if i.debt and not getattr(i, "in_full", False)), 0 * optimizer.cash)
    clear = [d for d, x in zip(days, lasting) if x > 1]
    late = [d for d, x in zip(days, optimizer.short) if x > 1]
    return dict(
        day=date.today(), until=until, main=main, rows=rows,
        run=db.save_run(until.isoformat(), method, {r["id"]: r["signed"] for r in rows},
                        [(d.isoformat(), round(float(x), 2)) for d, x in zip(days, own - owe)]) if keep else None,
        risky=[dict(worth=[float(x) for x in i.worth], growth=[float(x) for x in i.yearly(i.rate) * optimizer.days / 365])
               for i in items.values() if i.risky and i.worth is not None],
        from_pay=float(sum(i.flow[0] for i in items.values() if i.from_pay)),
        notes=[(i.name, text) for i in items.values() if i.from_pay and (text := i.summary())],
        warnings=warnings(db, plan, items, main, until), schedule=schedule(items, main),
        totals={i.name: float((sum(x.flow for x in items.values()) - i.flow if n == main else -i.flow).sum())
                for n, i in items.items()},
        worth=holdings(items, optimizer.cash[-1]), days=days, net=[float(x) for x in own - owe],
        own=float(now_worth(items, False)), owe=float(now_worth(items, True)),
        end_own=float(own[-1]), end_owe=float(owe[-1]), interest=float(interest),
        lowest=float(cash.min()), lowest_day=days[int(cash.argmin())],
        debt_free=days[0] if not clear else None if clear[-1] == days[-1]
        else days[days.index(clear[-1]) + 1],
        short=(late[0], float(optimizer.short.max())) if late else None)


def cases(db, result, plan=None):
    """The same plan under each case that a plugin adds: how it ends, and what would change today."""
    today, found = {r["item"]: r["signed"] for r in result["rows"]}, []
    for plugin in active(db, "cases"):
        for name, change in plugin.cases(plan).items():
            other = solve(db, result["until"], plan, change=change)
            moves = {r["item"]: r["signed"] for r in other["rows"]}
            found.append(dict(name=name, net=other["end_own"] - other["end_owe"],
                              different=[i for i in today if abs(today[i] - moves[i]) >= 5]))
    return found


def now_worth(items, debt):
    return sum(i.balance * (1 - getattr(i, "tax_later", 0)) + getattr(i, "roth_balance", 0) for i in items.values()
               if hasattr(i, "balance") and i.debt == debt and not getattr(i, "taken", None))


def holdings(items, unspent):
    """What you have (+) and owe (-) in each item, today and on the last day."""
    rows = [dict(item=i.name, today=(-1 if i.debt else 1) * float(now_worth({0: i}, i.debt)), later=float(i.worth[-1]))
            for i in items.values() if i.worth is not None]
    if abs(unspent) >= 1:
        rows.append(dict(item="Not put anywhere yet", today=0.0, later=float(unspent)))
    return rows


def advise(items, main, days):
    """One row per item: what to do with it today, and why."""
    today, rows, account = date.today(), [], items[main]
    for item_id, item in items.items():
        if item_id == main or item.from_pay:
            continue
        amount = round(float(-item.flow[0]), 2)
        if abs(amount) < 1:
            amount = 0.0
        upcoming, cost = next_due(item), item.cost
        due = due_on(item, today) and item.skip is None
        rate = getattr(item, "rate", None)
        rate = rate[min(rate)] if isinstance(rate, dict) else rate
        rate = f"{rate:.2%}" if isinstance(rate, (int, float)) else ""

        if item.debt:
            extra = amount - (cost if due else 0)
            action = "Pay" if amount else ""
            why = ("Due today. Paying this much avoids interest" if due and getattr(item, "in_full", False) else
                   "Required payment" if due and extra < 1 else
                   f"${cost:,.2f} required, plus extra to save {rate} interest" if due else
                   f"Extra payment, saves {rate} interest" if amount else
                   f"You borrow this on {short(item.taken)}" if getattr(item, "taken", None) else
                   "Nothing due right now" if not cost else
                   f"${min(cost, item.balance):,.2f} due {short(upcoming)}" if upcoming else "")
        elif hasattr(item, "balance"):
            action = "Move into" if amount > 0 else "Take out of" if amount < 0 else ""
            low = item.balance < (getattr(item, "minimum", 0) or 0) - 1
            goal = getattr(item, "goal", 0) or 0
            why = ("Fills its minimum" if amount > 0 and low else
                   f"Builds toward your ${goal:,.0f} goal" if amount > 0 and item.balance < goal - 1 else
                   f"Best use of what is left, at {rate}" if amount > 0 and rate else
                   "Needed for bills or a better use" if amount < 0 else
                   "Below its minimum" if low else
                   f"Below your ${goal:,.0f} goal. Bills and minimums come first" if item.balance < goal - 1 else "")
        else:
            action = "Pay" if amount > 0 else "Receive from" if amount < 0 else ""
            why = "Due today" if amount else f"${abs(cost):,.2f} on {short(upcoming)}" if upcoming else ""
        rows.append(dict(id=item_id, item=item.name, action=action, amount=abs(amount), signed=amount, why=why))

    # Say why an account gets nothing today
    def earns(item_id):
        rate = getattr(items[item_id], "rate", 0)
        return rate[min(rate)] if isinstance(rate, dict) else rate or 0
    used = [r for r in rows if r["signed"] > 0 and hasattr(items[r["id"]], "balance")
            and r["signed"] > (items[r["id"]].cost if items[r["id"]].debt and due_on(items[r["id"]], today) else 0) + 1]
    best = max(used, key=lambda r: earns(r["id"]), default=None)
    for r in rows:
        if not r["why"]:
            mine = earns(r["id"])
            r["why"] = (f"Earns {mine:.2%}. {best['item']} comes first, at {earns(best['id']):.2%}"
                        if best and mine < earns(best["id"]) else "Nothing to add today")

    # What stays in the main account, and what it is for
    kept, soon = float(account.worth[0] + account.plan.cash[0]), bills(items, days)
    why = [f"${soon:,.0f} of bills in the next {days} days"] if soon else []
    why += [f"${account.minimum:,.0f} minimum"] if account.minimum else []
    extra = kept - soon - account.minimum
    why += [f"${extra:,.0f} left over for later"] if extra >= 1 else []
    rows.insert(0, dict(id=main, item=account.name, action="Keep in", amount=round(kept, 2), signed=0.0,
                        why=" + ".join(why)))
    return rows


def schedule(items, main):
    """Later moves in the plan, one row each. sure: whether it happens anyway, whatever you do today."""
    rows = []
    for item_id, item in items.items():
        if item_id == main or isinstance(item, Tax):
            continue
        due = Item.dates(item, item.plan.dates[0], item.plan.dates[-1]) if scheduled(item) else []
        for day, flow in list(zip(item.plan.dates, item.flow))[1:]:
            if abs(flow) >= 1:
                held = hasattr(item, "balance")
                action = ("Contribute to" if item.from_pay and flow < 0 else "Receive" if item.from_pay else
                          "Pay" if item.debt or not held and flow < 0 else "Receive" if not held else
                          "Move into" if flow < 0 else "Take out of")
                sure = not held or item.debt and day in due and (
                    getattr(item, "in_full", False) or -flow <= item.cost + 1)
                rows.append(dict(date=day, action=action, item=item.name, amount=round(float(flow), 2),
                                 income=item.from_pay and flow > 0, sure=bool(sure)))
    return sorted(rows, key=lambda r: (r["date"], not r["income"], r["item"]))


def warnings(db, plan, items, main, until):
    """Anything that would make a plan misleading."""
    today, found = date.today(), []
    for row in db.items(plan):
        if gaps := missing(row):
            found.append(f"**{row['name']}** is left out until you fill in: "
                         f"{', '.join(words(g, kinds()[row['type']]) for g in gaps).lower()}.")
        elif row["id"] not in items:
            found.append(f"**{row['name']}** is left out because an item it depends on is.")
    found += [f"**{name}** has both a percentage taken out for tax and a Tax item, so tax is counted twice. Use only one."
              for name in dict.fromkeys(t.salary.name for t in items.values() if isinstance(t, Tax) and t.salary.tax)]
    after = until + timedelta(days=1)
    missed = [f"{i.name} (${i.cost:,.2f} on {short(i.first)})" for i in items.values()
              if scheduled(i) and i.first and i.every is None and i.needs(after, after + relativedelta(years=1))]
    if missed:
        found.append(f"This plan ends before {', '.join(missed)}, so it doesn't save for that. Plan through that date to "
                     "include it.")
    days, since = db.setting("reserve_days", 14), db.updated(main, "balance")
    kept = sum(getattr(i, "minimum", 0) or 0 for i in items.values())
    if kept < bills(items, 30):
        found.append(f"Your minimums add up to ${kept:,.2f}, less than a month of bills. "
                     "Extra payments can't easily be undone if something comes up.")
    soon = bills(items, days)
    if soon > sum(i.balance for i in items.values() if isinstance(i, SavingsAccount)):
        found.append(f"You have less in your accounts than the ${soon:,.2f} of bills due in the "
                     f"next {days} days, so you need a paycheck to arrive first.")
    passed = [f"{item.name} ({short(day)})" for item in items.values() if scheduled(item)
              for day in Item.dates(item, since + timedelta(days=1), today - timedelta(days=1))]
    if passed and plan is None:
        found.append(f"These came due after you last entered your balances on {short(since)}: "
                     f"{', '.join(passed)}. Check that your balances include them.")
    return found


def after_doing(db, result, actual):
    """Your balances once you have done something. Saves nothing.

    actual: {item_id: amount you put in}. Returns the changed settings and the balances as rows.
    """
    main, (_, items) = result["main"], build(db)
    changes = {main: items[main].after(result["from_pay"] - sum(actual.values()))}
    changes |= {i: new for i, amount in actual.items() if amount and (new := items[i].after(amount))}
    for i, item in items.items():  # planned sales and withdrawals that happen today
        if out := sum(x.value * sum(d == date.today() for d in Item.dates(x, date.today(), date.today()))
                      for x in items.values() if getattr(x, "out_of", None) is item):
            now = changes.setdefault(i, {}).get("balance", item.balance)
            changes[i] = changes[i] | {"balance": max(0, now - out)}
    return changes, [dict(item=items[i].name, now=float(items[i].balance), after=float(new["balance"]))
                     for i, new in changes.items() if "balance" in new]


def record(db, result, actual):
    """Save what you did in your real plan: update balances, and mark today's due items as handled."""
    today, (_, items) = date.today(), build(db)
    db.update(after_doing(db, result, actual)[0], "What you did")
    db.save_actual(result["run"], actual)
    db.handle(db.handled(today) | {i for i, item in items.items() if due_on(item, today) and actual.get(i, 1)}, today)


def past_forecasts(db):
    """What earlier plans expected your net worth to be by your latest balances, next to what it was."""
    actual = {date.fromisoformat(d): x["You own"] - x["You owe"] for d, x in worth_history(db).items()}
    found = {}
    for run in db.query("SELECT * FROM runs WHERE forecast IS NOT NULL ORDER BY id"):
        path = {date.fromisoformat(d): x for d, x in json.loads(run["forecast"])}
        start, end = min(path), max(path)
        known = [d for d in actual if d <= start]
        later = [d for d in actual if start + timedelta(days=7) <= d <= end]
        if known and later:
            before = [d for d in path if d <= later[-1]]
            found[start] = dict(planned=start, by=later[-1], actual=actual[later[-1]],
                                expected=actual[known[-1]] + path[before[-1]] - path[start])
    return list(found.values())


# ---- Where numbers come from ----

SOURCES = {"My money": "You typed it on My money", "Plan": "You typed it on Plan",
           "What you did": "The steps you said you did", "Excel file": "Your Excel file",
           "History": "You corrected it on History", "What-if": "A what-if you used for real", "Transactions": "A suggestion you accepted",
           "Bank data": "Your bank", "": "An earlier version of the app"}


def source_words(source):
    """How a number got here, in plain words."""
    if source.startswith("Bank data, "):
        return f"Your bank ({source[11:]})"
    return SOURCES.get(source, source)


def sources(db, plan=None):
    """Every number a plan starts from: where it came from, and when."""
    latest = {(h["id"], h["field"]): h for h in history(db)}
    real, found = {i["id"]: i for i in db.items()}, []
    for item in db.items(plan):
        for field, value in item["settings"].items():
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not value or field in link_fields():
                continue
            entry = latest.get((item["id"], field))
            if value == fields(kinds()[item["type"]]).get(field, (None, None))[1]:
                entry = dict(source="The app's usual setting. You can change it", time=None)
            if plan is not None and (item["id"] not in real or real[item["id"]]["settings"].get(field) != value):
                entry = dict(source="You changed it in this what-if", time=None)
            found.append(dict(id=item["id"], item=item["name"], type=item["type"], field=field, value=value,
                              source=source_words(entry["source"]) if entry else SOURCES[""],
                              day=date.fromisoformat(entry["time"][:10]) if entry and entry["time"] else None))
    return found


# ---- History ----

def history(db):
    """Every number saved in your real plan, oldest first."""
    items = {i["id"]: i for i in db.items(closed=True)}
    return [dict(entry=h["entry"], time=h["time"], id=h["item_id"], item=items[h["item_id"]]["name"],
                 field=h["field"], value=h["value"], source=h["source"] or "", debt=kinds()[items[h["item_id"]]["type"]].debt)
            for h in db.query("SELECT rowid AS entry, * FROM history ORDER BY time, rowid")
            if h["item_id"] in items and h["field"] not in link_fields()]


def worth_history(db):
    """What you owned and owed each time a balance changed."""
    latest, closed, points = {}, set(), {}
    future = {i["id"]: i["settings"].get("taken") or "" for i in db.items(closed=True)}
    for h in history(db):
        if h["field"] == "closed":
            (closed.add if h["value"] else closed.discard)(h["id"])
        elif h["field"] in ("balance", "roth_balance") and future.get(h["id"], "") <= h["time"][:10]:
            latest[h["id"], h["field"]] = (h["value"], h["debt"])
        else:
            continue
        totals = [sum(v for (i, _), (v, debt) in latest.items() if debt == side and i not in closed)
                  for side in (False, True)]
        points[h["time"][:10]] = dict(zip(("You own", "You owe"), totals))
    return points
