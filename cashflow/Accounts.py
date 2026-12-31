"""What plugins bring in: how it matches your items, and what your transactions show."""
import re
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from .Planner import fields, kinds

# (days apart, how it is saved, how many times it must have happened)
RHYTHMS = ((6, 8, "Every week", 4), (13, 15, "Every 2 weeks", 3), (12, 18, "Twice a month", 4),
           (26, 34, "Every month", 3), (87, 95, "Every 3 months", 3), (178, 188, "Every 6 months", 2),
           (358, 372, "Every year", 2))


# ---- New numbers for your items ----

def proposals(db):
    """Numbers from outside accounts that differ from your items."""
    items, found = {i["id"]: i for i in db.items()}, []
    for account in db.accounts():
        item = items.get(account["item_id"])
        if not item or account["used"]:
            continue
        for field in ("balance", "rate", "payment", "first"):
            new, old = account["facts"].get(field), item["settings"].get(field)
            if new is None or field not in fields(kinds()[item["type"]]) or new == old:
                continue
            if field == "first" and old:  # any due date works, so keep yours
                continue
            if old is not None and field != "first" and abs(new - old) < (0.00005 if field == "rate" else 0.005):
                continue
            if field == "balance" and old is not None and \
                    account["time"][:10] < db.updated(item["id"], "balance").isoformat():
                continue  # yours is newer
            found.append(dict(account=account["id"], **{"from": account["name"]}, item_id=item["id"], item=item["name"],
                              field=field, old=old, new=new, time=account["time"]))
    return found


def accept(db, chosen):
    """Put these numbers in your real plan, dated when they were true."""
    for p in chosen:
        day = p["time"][:10]
        db.update({p["item_id"]: {p["field"]: p["new"]}}, f"Bank data, {p['from']}",
                  None if day == date.today().isoformat() else f"{day}T23:59:59")


def dismiss(db, chosen):
    db.write(*[("UPDATE accounts SET used = 1 WHERE id = ?", p["account"]) for p in chosen])


# ---- Transactions ----

def transactions(db):
    """Every transaction, oldest first. + is money into the account."""
    debts = {a["id"]: a["facts"].get("debt", False) for a in db.accounts()}
    rows = db.query("SELECT t.*, a.name AS account FROM transactions t JOIN accounts a "
                    "ON a.id = t.account_id ORDER BY t.date, t.rowid")
    return [row | {"date": date.fromisoformat(row["date"]), "debt": debts[row["account_id"]]} for row in rows]


def without_transfers(rows):
    """Leave out money moved between your own accounts, such as paying a card you also loaded."""
    waiting, moved = defaultdict(list), set()
    for n, row in enumerate(rows):
        match = next((m for m in waiting[-round(row["amount"] * 100)] if m not in moved
                      and rows[m]["account_id"] != row["account_id"]
                      and (row["date"] - rows[m]["date"]).days <= 5), None)
        if match is None:
            waiting[round(row["amount"] * 100)].append(n)
        else:
            moved |= {n, match}
    return [row for n, row in enumerate(rows) if n not in moved]


def spent(db):
    """Purchases, bills, and refunds, without moves between your accounts or payments to a card or loan."""
    return [r for r in without_transfers(transactions(db)) if (r["amount"] < 0 or r["debt"]) and not pays_debt(r)]


def pays_debt(row):
    """Whether this is you paying a card or loan, seen from that account."""
    words = f"{row['name']} {row['category'] or ''}"
    return row["debt"] and row["amount"] > 0 and bool(re.search(r"(?i)\b(payments?|autopay|ach deposit|thank you)\b", words))


def full_months(rows):
    """The first day of each month that every account in these transactions covers, give or take 5 days."""
    if not rows:
        return []
    starts, ends = {}, {}
    for row in rows:
        starts[row["account_id"]] = min(row["date"], starts.get(row["account_id"], row["date"]))
        ends[row["account_id"]] = max(row["date"], ends.get(row["account_id"], row["date"]))
    start, end = max(starts.values()), min(ends.values()) + timedelta(days=5)
    month, found = (start if start.day <= 6 else start.replace(day=1) + timedelta(days=32)).replace(day=1), []
    while (after := (month + timedelta(days=32)).replace(day=1)) <= end + timedelta(days=1):
        found.append(month)
        month = after
    return found


def clean(name):
    """A payee's name without the numbers and codes that change each time."""
    parts = re.sub(r"[^a-z&' ]", " ", name.lower()).split()
    return " ".join([w for w in parts if len(w) > 1][:3]) or name.lower()


def costs(db):
    """Amounts your items already cover, as {how often: [amount]}. Loans due together also count as one."""
    found, together = defaultdict(list), defaultdict(float)
    for item in db.items():
        s = item["settings"]
        amount = s.get("payment") or s.get("value")
        if amount and s.get("every"):
            found[s["every"]].append(amount)
            if s.get("payment") and s.get("first"):
                together[s["every"], s["first"][8:]] += amount
    for (every, _), amount in together.items():
        found[every].append(amount)
    return found


def close(a, b, share=0.03):
    return abs(a - b) <= share * max(abs(a), abs(b))


def repeating(rows):
    """Payments and income that come on a steady schedule."""
    groups, found = defaultdict(list), []
    for row in rows:
        groups[row["account_id"], clean(row["name"]), row["amount"] > 0].append(row)
    latest = {row["account_id"]: row["date"] for row in rows}
    for (account, name, income), group in groups.items():
        days = sorted({row["date"] for row in group})
        gaps = [(b - a).days for a, b in zip(days, days[1:])]
        for low, high, every, needed in RHYTHMS:
            steady = sum(low <= gap <= high for gap in gaps)
            if len(days) < needed or steady < 0.75 * len(gaps):
                continue
            if every == "Every 2 weeks" and len({day.weekday() for day in days}) > 1 + len(days) // 4:
                continue  # paid on set dates instead of a set weekday
            recent = [abs(row["amount"]) for row in group[-3:]]
            if max(recent) - min(recent) > 0.35 * median(recent) or (latest[account] - days[-1]).days > 1.6 * high:
                break  # too different each time, or it has stopped
            found.append(dict(key=name, name=clean(group[-1]["name"]).title(), income=income, every=every,
                              amount=round(median(recent), 2), last=days[-1], times=len(days), rows=group))
            break
    return found


def happened(db, amount, day):
    """Whether a transaction like this posted around that day and is in balances you accepted."""
    accepted = {a["id"] for a in db.accounts() if a["used"] and a["item_id"]
                and a["time"][:10] >= day.isoformat()}
    return any(row["account_id"] in accepted and close(row["amount"], amount, 0.01)
               and day - timedelta(days=1) <= row["date"] <= day for row in transactions(db))
