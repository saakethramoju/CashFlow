"""Your private data: one SQLite file in the folder you choose.

items     your real items (plan_id empty), plus items that exist only in a what-if
changes   what a what-if changes about your real items
history   every number that changes in your real plan, with the time and where it was saved
runs      your latest plan of each day, any other you acted on, and the net worth each expected
advice    what each run told you to do, and what you said you did
accounts  outside accounts that plugins found, and the item each one matches
transactions, rates   what plugins brought in
"""
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime

from .Location import FILE

TABLES = """
CREATE TABLE IF NOT EXISTS plans (id INTEGER PRIMARY KEY, name TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY, name TEXT, type TEXT, settings TEXT, closed INTEGER DEFAULT 0,
    plan_id INTEGER);
CREATE TABLE IF NOT EXISTS changes (
    plan_id INTEGER, item_id INTEGER, settings TEXT, closed INTEGER, UNIQUE (plan_id, item_id));
CREATE TABLE IF NOT EXISTS history (time TEXT, item_id INTEGER, field TEXT, value REAL, source TEXT);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY, time TEXT, until TEXT, method TEXT, forecast TEXT);
CREATE TABLE IF NOT EXISTS advice (run_id INTEGER, item_id INTEGER, amount REAL, actual REAL);
CREATE TABLE IF NOT EXISTS handled (item_id INTEGER, date TEXT, UNIQUE (item_id, date));
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY, source TEXT, key TEXT, name TEXT, facts TEXT, time TEXT,
    item_id INTEGER, used INTEGER DEFAULT 0, UNIQUE (source, key));
CREATE TABLE IF NOT EXISTS transactions (
    account_id INTEGER, key TEXT, date TEXT, amount REAL, name TEXT, category TEXT,
    UNIQUE (account_id, key));
CREATE TABLE IF NOT EXISTS rates (name TEXT, date TEXT, value REAL, UNIQUE (name, date));
"""


PLAN_SETTINGS = "horizon", "way", "cushion", "cushion_skip", "cushion_extra", "line"  # what each what-if can have its own version of


def now():
    return datetime.now().isoformat(timespec="seconds")


class Database:
    def __init__(self, folder):
        self.path = folder / FILE
        self._upgrade()
        with closing(sqlite3.connect(self.path)) as connection:
            connection.executescript(TABLES)
        self.path.chmod(0o600)  # only your user account can read it

    def _upgrade(self):
        """Bring a file from an earlier version of the app up to date."""
        runs = [c["name"] for c in self.query("PRAGMA table_info(runs)")]
        if runs and "forecast" not in runs:
            self.write(("ALTER TABLE runs ADD COLUMN forecast TEXT",))
        history = [c["name"] for c in self.query("PRAGMA table_info(history)")]
        if history and "source" not in history:
            self.write(("ALTER TABLE history ADD COLUMN source TEXT",))
        rows = [c["name"] for c in self.query("PRAGMA table_info(transactions)")]
        if rows and "category" not in rows:
            self.write(("ALTER TABLE transactions ADD COLUMN category TEXT",))
        columns = [c["name"] for c in self.query("PRAGMA table_info(items)")]
        if columns and "plan_id" not in columns:
            with closing(sqlite3.connect(self.path)) as connection:
                connection.executescript(
                    "BEGIN; ALTER TABLE items RENAME TO old_items;" + TABLES +
                    "INSERT INTO items SELECT id, name, type, settings, closed, NULL FROM old_items;"
                    "UPDATE items SET type = 'Investment' WHERE type = 'RothIRA';"
                    "DROP TABLE old_items; COMMIT;")
            repeats = {"days7": "Every week", "days14": "Every 2 weeks", "months1": "Every month",
                       "months3": "Every 3 months", "months6": "Every 6 months", "years1": "Every year"}
            for row in self.query("SELECT id, settings FROM items"):
                settings = json.loads(row["settings"])
                if "every" in settings:
                    old = "".join(f"{k}{v}" for k, v in (settings["every"] or {}).items())
                    settings["every"] = repeats.get(old, "Once")
                    self.write(("UPDATE items SET settings = ? WHERE id = ?", json.dumps(settings), row["id"]))

    def query(self, sql, *values):
        with closing(sqlite3.connect(self.path)) as connection:
            connection.row_factory = sqlite3.Row
            return [dict(row) for row in connection.execute(sql, values)]

    def write(self, *steps):
        """Run (sql, *values) steps together: all of them happen, or none."""
        with closing(sqlite3.connect(self.path)) as connection, connection:
            return [connection.execute(sql, values).lastrowid for sql, *values in steps]

    def copy(self):
        """The whole file, as bytes."""
        with closing(sqlite3.connect(self.path)) as connection:
            return connection.serialize()

    def restore(self, copy):
        """Put back a copy of the whole file, from copy() or a backup."""
        with closing(sqlite3.connect(":memory:")) as old, closing(sqlite3.connect(self.path)) as connection:
            old.deserialize(copy)
            old.execute("SELECT COUNT(*) FROM items")  # fails here, before anything changes, if it isn't ours
            old.backup(connection)
        Database(self.path.parent)  # it may be from an earlier version

    def backups(self):
        """{date: file}, newest first."""
        files = sorted((self.path.parent / "backups").glob("cashflow ????-??-??.db"), reverse=True)
        return {date.fromisoformat(f.stem[-10:]): f for f in files}

    def back_up(self, keep=30):
        """Save today's copy in a backups folder, once a day, and keep the latest ones."""
        folder = self.path.parent / "backups"
        today = folder / f"cashflow {date.today()}.db"
        if not today.exists():
            folder.mkdir(exist_ok=True)
            today.write_bytes(self.copy())
            today.chmod(0o600)
            for old in list(self.backups().values())[keep:]:
                old.unlink()

    # ---- Items. plan is None for your real plan, or the id of a what-if ----

    def items(self, plan=None, closed=False):
        rows = self.query("SELECT * FROM items WHERE plan_id IS NULL OR plan_id = ? ORDER BY id", plan)
        changes = {c["item_id"]: c for c in self.query("SELECT * FROM changes WHERE plan_id = ?", plan)}
        for row in rows:
            row["settings"] = json.loads(row["settings"])
            row["status"] = "new" if row["plan_id"] else ""
            if change := changes.get(row["id"]):
                row["settings"] |= json.loads(change["settings"])
                row["closed"] = change["closed"]
                row["status"] = "changed"
        return [row for row in rows if closed or not row["closed"]]

    def item(self, item_id, plan=None):
        return next(i for i in self.items(plan, closed=True) if i["id"] == item_id)

    def save_item(self, name, kind, settings, item_id=None, plan=None, source="My money"):
        """source: where its numbers came from, for the history. Or {input: source}, if they differ."""
        if any(i["name"].lower() == name.lower() and i["id"] != item_id
               for i in self.items(plan, closed=True)):
            raise ValueError(f"There is already an item named {name}.")
        text, old = json.dumps(settings), {} if item_id is None else self.item(item_id, plan)["settings"]
        if item_id is None:
            item_id, = self.write(("INSERT INTO items (name, type, settings, plan_id) VALUES (?, ?, ?, ?)",
                                   name, kind, text, plan))
        elif plan is None or self.item(item_id, plan)["plan_id"]:
            self.write(("UPDATE items SET name = ?, settings = ? WHERE id = ?", name, text, item_id))
        else:
            self._change(plan, item_id, settings, self.item(item_id, plan)["closed"])
        if plan is None:
            self.write(*self._log(item_id, {k: v for k, v in settings.items() if v != old.get(k)}, source))
        return item_id

    def close_item(self, item_id, closed=True, plan=None):
        item = self.item(item_id, plan)
        if plan is None or item["plan_id"]:
            self.write(("UPDATE items SET closed = ? WHERE id = ?", int(closed), item_id))
            if plan is None:
                self.write(*self._log(item_id, {"closed": int(closed)}, "My money"))
        else:
            self._change(plan, item_id, item["settings"], int(closed))

    def delete_item(self, item_id):
        self.write(*[(f"DELETE FROM {table} WHERE {column} = ?", item_id) for table, column in (
            ("items", "id"), ("changes", "item_id"), ("history", "item_id"),
            ("advice", "item_id"), ("handled", "item_id"))],
                   ("UPDATE accounts SET item_id = NULL WHERE item_id = ?", item_id))

    def update(self, changes, source, time=None):
        """Your real plan. changes: {item_id: {field: value}}. time: when they were true, if not now.

        Saving the same balance again records that you checked it.
        """
        settings = {item["id"]: item["settings"] for item in self.items()}
        steps = []
        for item_id, new in changes.items():
            steps.append(("UPDATE items SET settings = ? WHERE id = ?",
                          json.dumps(settings[item_id] | new), item_id))
            steps += self._log(item_id, {k: v for k, v in new.items() if k in ("balance", "roth_balance")
                                         or v != settings[item_id].get(k)}, source, time)
        self.write(*steps)

    def _log(self, item_id, settings, source, time=None):
        from .Planner import link_fields
        steps = [("INSERT INTO history VALUES (?, ?, ?, ?, ?)", time or now(), item_id, field, value,
                  source.get(field, "My money") if isinstance(source, dict) else source)
                 for field, value in settings.items() if isinstance(value, (int, float))
                 and not isinstance(value, bool) and field not in link_fields()]
        if "balance" in settings:  # newer than anything a plugin found earlier
            steps.append(("UPDATE accounts SET used = 1 WHERE item_id = ?", item_id))
        return steps

    def fix_history(self, fixes):
        """Correct what was saved. fixes: {entry: {"value": x, "time": t, "source": s}, or None to delete it}.

        An item always uses its latest entry, so fixing that one also fixes the item.
        """
        touched = set()
        with closing(sqlite3.connect(self.path)) as connection, connection:
            for entry, fix in fixes.items():
                touched.add(connection.execute("SELECT item_id, field FROM history WHERE rowid = ?", (entry,)).fetchone())
                if fix is None:
                    connection.execute("DELETE FROM history WHERE rowid = ?", (entry,))
                for column, value in (fix or {}).items():
                    connection.execute(f"UPDATE history SET {column} = ? WHERE rowid = ?", (value, entry))
            for item_id, field in touched:
                latest = connection.execute("SELECT value FROM history WHERE item_id = ? AND field = ? "
                                            "ORDER BY time DESC, rowid DESC LIMIT 1", (item_id, field)).fetchone()
                if not latest:
                    raise ValueError("That is the only entry for its number, so it can't be deleted. Change it instead.")
                settings, = connection.execute("SELECT settings FROM items WHERE id = ?", (item_id,)).fetchone()
                connection.execute("UPDATE items SET settings = ? WHERE id = ?",
                                   (json.dumps(json.loads(settings) | {field: latest[0]}), item_id))

    def updated(self, item_id, field):
        """The date a number was last entered."""
        row, = self.query("SELECT MAX(time) AS time FROM history WHERE item_id = ? AND field = ?",
                          item_id, field)
        return datetime.fromisoformat(row["time"]).date() if row["time"] else date.today()

    # ---- What-ifs: only their differences from your real plan are stored ----

    def plans(self):
        return self.query("SELECT * FROM plans ORDER BY id")

    def _change(self, plan, item_id, settings, closed):
        real = self.item(item_id)
        different = {k: v for k, v in settings.items() if v != real["settings"].get(k)}
        self.write(("DELETE FROM changes WHERE plan_id = ? AND item_id = ?", plan, item_id))
        if different or closed != real["closed"]:
            self.write(("INSERT INTO changes VALUES (?, ?, ?, ?)",
                        plan, item_id, json.dumps(different), closed))

    def undo_change(self, plan, item_id):
        self.write(("DELETE FROM changes WHERE plan_id = ? AND item_id = ?", plan, item_id))

    def add_plan(self, name, like=None):
        """A new what-if, starting from your real plan or from another what-if."""
        if any(p["name"].lower() == name.lower() for p in self.plans()):
            raise ValueError(f"There is already a what-if named {name}.")
        plan, = self.write(("INSERT INTO plans (name, created) VALUES (?, ?)", name, now()))
        if like is not None:
            own = [i for i in self.items(like, closed=True) if i["plan_id"]]
            ids = {i["id"]: self.write(("INSERT INTO items (name, type, settings, closed, plan_id) "
                                        "VALUES (?, ?, ?, ?, ?)", i["name"], i["type"], "{}",
                                        i["closed"], plan))[0] for i in own}

            def relink(settings):  # point copies at each other, not at the originals
                from .Planner import link_fields
                return {k: ids.get(v, v) if k in link_fields() else v for k, v in settings.items()}
            self.write(*[("UPDATE items SET settings = ? WHERE id = ?",
                          json.dumps(relink(i["settings"])), ids[i["id"]]) for i in own],
                       *[("INSERT INTO changes VALUES (?, ?, ?, ?)", plan, c["item_id"],
                          json.dumps(relink(json.loads(c["settings"]))), c["closed"])
                         for c in self.query("SELECT * FROM changes WHERE plan_id = ?", like)])
            for key in PLAN_SETTINGS:
                if (value := self.setting(key, plan=like)) is not None:
                    self.save_setting(key, value, plan)
        return plan

    def delete_plan(self, plan):
        self.write(("DELETE FROM plans WHERE id = ?", plan), ("DELETE FROM items WHERE plan_id = ?", plan),
                   ("DELETE FROM changes WHERE plan_id = ?", plan),
                   *[("DELETE FROM settings WHERE key = ?", f"{key}:{plan}") for key in PLAN_SETTINGS])

    def make_real(self, plan):
        """Turn a what-if into your real plan."""
        steps = []
        for item in self.items(plan, closed=True):
            if item["status"]:
                steps.append(("UPDATE items SET settings = ?, closed = ?, plan_id = NULL WHERE id = ?",
                              json.dumps(item["settings"]), item["closed"], item["id"]))
                old = {} if item["status"] == "new" else self.item(item["id"])["settings"]
                steps += self._log(item["id"], {k: v for k, v in item["settings"].items()
                                                if v != old.get(k)} | {"closed": item["closed"]}, "What-if")
        self.write(*steps)
        for key in PLAN_SETTINGS:
            if (value := self.setting(key, plan=plan)) is not None:
                self.save_setting(key, value)
        self.delete_plan(plan)

    # ---- Things already handled, so a plan doesn't count them again ----

    def handled(self, day):
        return {r["item_id"] for r in
                self.query("SELECT item_id FROM handled WHERE date = ?", day.isoformat())}

    def handled_from(self, day):
        """{item_id: dates that are already done}, from this day on."""
        found = {}
        for row in self.query("SELECT * FROM handled WHERE date >= ?", day.isoformat()):
            found.setdefault(row["item_id"], set()).add(date.fromisoformat(row["date"]))
        return found

    def handle_one(self, item_id, day):
        self.write(("INSERT OR IGNORE INTO handled VALUES (?, ?)", item_id, day.isoformat()))

    def handle(self, item_ids, day):
        self.write(("DELETE FROM handled WHERE date = ?", day.isoformat()),
                   *[("INSERT INTO handled VALUES (?, ?)", i, day.isoformat()) for i in item_ids])

    # ---- Past plans ----

    def save_run(self, until, method, amounts, forecast):
        """forecast: [(date, net worth)]. Replaces today's earlier plans, except any you acted on."""
        stale = [r["id"] for r in self.query(
            "SELECT id FROM runs WHERE time LIKE ? AND id NOT IN "
            "(SELECT run_id FROM advice WHERE actual IS NOT NULL)", f"{date.today()}%")]
        for run_id in stale:
            self.delete_run(run_id)
        run_id, = self.write(("INSERT INTO runs (time, until, method, forecast) VALUES (?, ?, ?, ?)",
                              now(), until, method, json.dumps(forecast)))
        self.write(*[("INSERT INTO advice (run_id, item_id, amount) VALUES (?, ?, ?)",
                      run_id, item_id, amount) for item_id, amount in amounts.items()])
        return run_id

    def delete_run(self, run_id):
        self.write(("DELETE FROM runs WHERE id = ?", run_id), ("DELETE FROM advice WHERE run_id = ?", run_id))

    def save_actual(self, run_id, amounts):
        self.write(*[("UPDATE advice SET actual = ? WHERE run_id = ? AND item_id = ?",
                      amount, run_id, item_id) for item_id, amount in amounts.items()])

    # ---- What plugins bring in ----

    def accounts(self):
        rows = self.query("SELECT * FROM accounts ORDER BY source, name")
        return [row | {"facts": json.loads(row["facts"])} for row in rows]

    def save_account(self, source, key, name, facts, time=None):
        """Add an outside account, or update it. Returns its id.

        facts: whether it is a debt, plus any of balance, rate, payment, first, and the kind of item it suits
        """
        old = self.query("SELECT * FROM accounts WHERE source = ? AND key = ?", source, key)
        if not old:
            return self.write(("INSERT INTO accounts (source, key, name, facts, time) VALUES (?, ?, ?, ?, ?)",
                               source, key, name, json.dumps(facts), time or now()))[0]
        if (time or now()) >= old[0]["time"]:
            self.write(("UPDATE accounts SET name = ?, facts = ?, time = ?, used = 0 WHERE id = ?", name,
                        json.dumps(json.loads(old[0]["facts"]) | facts), time or now(), old[0]["id"]))
        return old[0]["id"]

    def link_account(self, account_id, item_id):
        self.write(("UPDATE accounts SET item_id = ?, used = 0 WHERE id = ?", item_id, account_id))

    def delete_account(self, account_id):
        self.write(("DELETE FROM accounts WHERE id = ?", account_id),
                   ("DELETE FROM transactions WHERE account_id = ?", account_id))

    def save_transactions(self, account_id, rows):
        """rows: [(key, date, amount, name, category)], + for money into the account. Returns how many are new."""
        count = "SELECT COUNT(*) AS n FROM transactions"
        before = self.query(count)[0]["n"]
        self.write(*[("INSERT OR REPLACE INTO transactions VALUES (?, ?, ?, ?, ?, ?)", account_id, *(*row, None)[:5])
                     for row in rows])
        return self.query(count)[0]["n"] - before

    def save_rates(self, rows):
        """rows: [(name, date, value)]."""
        self.write(*[("INSERT OR REPLACE INTO rates VALUES (?, ?, ?)", *row) for row in rows])

    # ---- Settings. A what-if uses the real plan's unless it has its own ----

    def setting(self, key, default=None, plan=None):
        for name in ([f"{key}:{plan}"] if plan else []) + [key]:
            if rows := self.query("SELECT value FROM settings WHERE key = ?", name):
                return json.loads(rows[0]["value"])
        return default

    def save_setting(self, key, value, plan=None):
        self.write(("INSERT OR REPLACE INTO settings VALUES (?, ?)",
                    f"{key}:{plan}" if plan else key, json.dumps(value)))
