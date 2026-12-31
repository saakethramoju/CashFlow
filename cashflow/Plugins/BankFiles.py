import csv
import hashlib
import re
from collections import Counter
from datetime import datetime

from dateutil import parser

from cashflow.Plugin import Plugin

# What banks call each column, best match first
COLUMNS = {
    "date": ("posting date", "posted date", "post date", "transaction date", "run date", "trans. date", "date"),
    "name": ("description", "merchant", "payee", "name", "details", "memo", "action"),
    "amount": ("amount",),
    "out": ("debit", "withdrawal", "money out", "paid out"),
    "in": ("credit", "deposit", "money in", "paid in"),
    "balance": ("balance",),
    "category": ("category",),
}


class BankFiles(Plugin):
    """Reads the transaction files you can download from your bank or card's website (CSV, OFX, QFX, or
    QBO). It updates balances and gives other plugins transactions to learn from.
    """
    label, group = "Bank files", "Bring in your bank data"
    effect, where = "Asks you first", ("money", "Bank data", "Open Bank data")
    data_from = "The files you download from your bank and load here."
    affects = "Balances, but only the ones you accept on Bank data."
    updates = "When you load a newer file."

    def __init__(self, db):
        self.setup()

    def status(self):
        row, = self.db.query("SELECT COUNT(*) AS n, MAX(t.date) AS last FROM transactions t JOIN accounts a "
                             "ON a.id = t.account_id WHERE a.source = 'File'")
        return f"{row['n']:,} transactions loaded, through {row['last']}." if row["n"] else "Ready for your first file."

    # Both kinds of file become statements:
    # dict(key, name, debt, balance, time, rows=[(key, date, amount, name, category)]), + is money into the account

    def read(self, filename, data):
        """The accounts in an OFX, QFX, or QBO file, or None for a CSV, which needs its columns chosen."""
        text = decode(data)
        if "<OFX>" in text.upper():
            return self.read_ofx(text)
        if filename.lower().endswith((".ofx", ".qfx", ".qbo")):
            raise ValueError("That file has no account data that CashFlow can read.")

    def save(self, statement):
        """Returns how many transactions are new."""
        facts = {"debt": statement["debt"], "kind": statement.get("kind")}
        if statement["balance"] is not None:
            facts["balance"] = statement["balance"]
        account = self.db.save_account("File", statement["key"], statement["name"], facts, statement["time"])
        return self.db.save_transactions(account, statement["rows"])

    # ---- OFX ----

    def read_ofx(self, text):
        found = []
        for block in re.split(r"(?i)<(?=(?:CC)?STMTRS>)", text)[1:]:
            block = re.split(r"(?i)</(?:CC)?STMTRS>", block)[0]
            number, debt = tag(block, "ACCTID") or "", block[:2].upper() == "CC"
            debt = debt or (tag(block, "ACCTTYPE") or "").upper() == "CREDITLINE"
            rows = []
            for entry in re.split(r"(?i)<STMTTRN>", block)[1:]:
                day, amount = tag(entry, "DTPOSTED"), tag(entry, "TRNAMT")
                name = tag(entry, "NAME") or tag(entry, "MEMO") or tag(entry, "TRNTYPE") or "Unnamed"
                if day and amount:
                    rows.append((tag(entry, "FITID"), iso(day), number_from(amount), name, None))
            ledger = re.search(r"(?is)<LEDGERBAL>.*", block)
            balance = ledger and tag(ledger[0], "BALAMT")
            when = ledger and tag(ledger[0], "DTASOF") or tag(block, "DTEND")
            when = iso(when) if when else max((row[1] for row in rows), default=None)
            if not when:
                continue
            found.append(dict(
                key=hashlib.sha256(number.encode()).hexdigest()[:16], debt=debt, rows=unique(rows), time=when,
                kind="CreditCard" if block[:2].upper() == "CC" else "Loan" if debt else None,
                name=f"{'Card' if debt else (tag(block, 'ACCTTYPE') or 'Account').capitalize()} ending {number[-4:]}",
                balance=None if not balance else number_from(balance) * (-1 if debt else 1)))
        if not found:
            raise ValueError("That file has no bank or card account in it. Investment files aren't "
                             "supported, so update those balances by hand.")
        return found

    # ---- CSV ----

    def table(self, data):
        """(column names, rows, best guess at which column is which). Skips anything above the table."""
        text = decode(data)
        first = next((line for line in text.splitlines() if len(re.findall(r"[,;\t|]", line)) > 1), "")
        mark = max(",;\t|", key=first.count)
        lines = [row for row in csv.reader(text.splitlines(), delimiter=mark) if any(x.strip() for x in row)]
        for n, header in enumerate(lines):
            guess = guess_columns(header)
            if "date" in guess and ("amount" in guess or "out" in guess):
                break
        else:
            n = next((n for n, row in enumerate(lines) if len(row) > 2), None)
            if n is None:
                raise ValueError("That file has no table CashFlow can read.")
            header, guess = lines[n], {}
        header = [h.strip() or f"Column {i + 1}" for i, h in enumerate(header)]
        rows = [row for row in lines[n + 1:] if len(row) >= len(header) - 1]
        return header, [row + [""] * (len(header) - len(row)) for row in rows], guess

    def read_csv(self, rows, columns, name, debt, flip=False, day_first=False):
        """columns: {"date": 0, "name": 2, "amount": 3} and so on. flip: amounts above zero are spending."""
        def cell(row, what):
            return row[columns[what]].strip() if columns.get(what) is not None else ""

        found, balances = [], []
        for row in rows:
            try:
                day = cell(row, "date")
                day = parser.parse(day, dayfirst=day_first and not re.match(r"\d{4}", day)).date().isoformat()
                amount = number_from(cell(row, "amount")) if columns.get("amount") is not None else \
                    abs(number_from(cell(row, "in"))) - abs(number_from(cell(row, "out")))
            except (ValueError, OverflowError):
                continue  # totals and notes
            if not amount:
                continue
            found.append((None, day, amount * (-1 if flip else 1), cell(row, "name") or "Unnamed",
                          cell(row, "category") or None))
            if cell(row, "balance"):
                balances.append((day, number_from(cell(row, "balance"))))
        if not found:
            raise ValueError("None of the rows have a date and an amount. Check the columns.")
        if balances and balances[0][0] < balances[-1][0]:
            balances.reverse()  # newest first
        return dict(key=name.lower(), name=name, debt=debt, rows=unique(found),
                    balance=balances[0][1] * (-1 if debt and balances[0][1] < 0 else 1) if balances else None,
                    time=max(row[1] for row in found))

    def day_first(self, rows, column):
        return is_day_first([row[column] for row in rows])

    def spending_is_positive(self, rows, columns):
        """Whether this file writes purchases as amounts above zero, judged by most rows of a card."""
        if columns.get("amount") is None:
            return False
        signs = []
        for row in rows:
            try:
                amount = number_from(row[columns["amount"]])
            except ValueError:
                continue
            if re.search(r"(?i)\b(purchase|sale|debit)\b", " ".join(row)):
                signs.append(amount > 0)
        return sum(signs) > len(signs) / 2 if signs else False


def decode(data):
    for coding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(coding)
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1")


def tag(text, name):
    """The value after an OFX tag. The older form of OFX doesn't close its tags."""
    found = re.search(rf"(?i)<{name}>([^<\r\n]*)", text)
    if not found or not found[1].strip():
        return None
    value = found[1].strip()
    for code, letter in (("&lt;", "<"), ("&gt;", ">"), ("&nbsp;", " "), ("&amp;", "&")):
        value = value.replace(code, letter)
    return value


def iso(stamp):
    return datetime.strptime(stamp[:8], "%Y%m%d").date().isoformat()


def number_from(text):
    """12.34 from "$12.34", "(12.34)", "12,34", or "12.34-". Empty means zero."""
    kept = re.sub(r"[^\d.,()+-]", "", text)
    if not kept:
        return 0.0
    if not re.search(r"\d", kept):
        raise ValueError(f"{text} isn't an amount")
    negative = "-" in kept or "(" in kept
    kept = re.sub(r"[()+-]", "", kept)
    if re.search(r",\d{1,2}$", kept):  # 1.234,56
        kept = kept.replace(".", "").replace(",", ".")
    return float(kept.replace(",", "")) * (-1 if negative else 1)


def is_day_first(dates):
    parts = [re.match(r"(\d{1,2})\D(\d{1,2})\D", d) for d in dates]
    return any(int(p[1]) > 12 for p in parts if p)


def guess_columns(header):
    guess = {}
    for what, names in COLUMNS.items():
        for name in names:
            match = next((i for i, h in enumerate(header) if name in h.lower() and i not in guess.values()
                          and len(h) < 40), None)
            if match is not None:
                guess[what] = match
                break
    if "amount" in guess:  # one signed column is enough
        guess.pop("out", None)
        guess.pop("in", None)
    return guess


def unique(rows):
    """Give every row a key that stays the same when its day is loaded again."""
    seen, found = Counter(), []
    for key, day, amount, name, category in rows:
        if not key:
            seen[day, amount, name] += 1
            text = f"{day}|{amount:.2f}|{name}|{seen[day, amount, name]}"
            key = hashlib.sha256(text.encode()).hexdigest()[:20]
        found.append((key, day, amount, name, category))
    return found
