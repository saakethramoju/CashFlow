"""Your private data, in a SQLite file outside this repo.

Default location: ~/.cashflow/cashflow.db
Set the CASHFLOW_DATA environment variable to keep it in another folder.
"""
import json
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

TABLES = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE, type TEXT, settings TEXT, closed INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS history (
    time TEXT, item_id INTEGER, field TEXT, value REAL);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY, time TEXT, until TEXT, method TEXT);
CREATE TABLE IF NOT EXISTS advice (
    run_id INTEGER, item_id INTEGER, amount REAL, actual REAL);
CREATE TABLE IF NOT EXISTS handled (
    item_id INTEGER, date TEXT, UNIQUE (item_id, date));
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, value TEXT);
"""


class Database:
    def __init__(self):
        folder = Path(os.environ.get("CASHFLOW_DATA") or Path.home() / ".cashflow").expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "cashflow.db"
        with closing(sqlite3.connect(self.path)) as connection:
            connection.executescript(TABLES)
        self.path.chmod(0o600)  # only your user account can read it

    def query(self, sql, *values):
        with closing(sqlite3.connect(self.path)) as connection:
            connection.row_factory = sqlite3.Row
            return [dict(row) for row in connection.execute(sql, values)]

    def write(self, *steps):
        """Run (sql, values) steps together: all of them happen, or none."""
        with closing(sqlite3.connect(self.path)) as connection, connection:
            return [connection.execute(sql, values).lastrowid for sql, values in steps]

    # ---- Items ----

    def items(self, closed=False):
        rows = self.query("SELECT * FROM items WHERE closed <= ? ORDER BY id", int(closed))
        return [{**row, "settings": json.loads(row["settings"])} for row in rows]

    def save_item(self, name, kind, settings, item_id=None):
        text = json.dumps(settings)
        if item_id is None:
            item_id, = self.write(("INSERT INTO items (name, type, settings) VALUES (?, ?, ?)",
                                   (name, kind, text)))
        else:
            self.write(("UPDATE items SET name = ?, settings = ? WHERE id = ?",
                        (name, text, item_id)))
        self.write(*self._log(item_id, settings))
        return item_id

    def update(self, changes):
        """changes: {item_id: {field: value}}. Every number is added to the history."""
        settings = {item["id"]: item["settings"] for item in self.items()}
        steps = []
        for item_id, new in changes.items():
            steps.append(("UPDATE items SET settings = ? WHERE id = ?",
                          (json.dumps({**settings[item_id], **new}), item_id)))
            steps += self._log(item_id, new)
        self.write(*steps)

    def close_item(self, item_id, closed=True):
        self.write(("UPDATE items SET closed = ? WHERE id = ?", (int(closed), item_id)))

    def _log(self, item_id, settings):
        now = datetime.now().isoformat(timespec="seconds")
        return [("INSERT INTO history VALUES (?, ?, ?, ?)", (now, item_id, field, value))
                for field, value in settings.items()
                if isinstance(value, (int, float)) and not isinstance(value, bool)]

    def updated(self, item_id, field):
        """The date a number was last entered."""
        row, = self.query("SELECT MAX(time) AS time FROM history WHERE item_id = ? AND field = ?",
                          item_id, field)
        return datetime.fromisoformat(row["time"]).date() if row["time"] else date.today()

    # ---- Things already handled, so a plan doesn't count them again ----

    def handled(self, day):
        return {r["item_id"] for r in
                self.query("SELECT item_id FROM handled WHERE date = ?", day.isoformat())}

    def handle(self, item_ids, day):
        self.write(("DELETE FROM handled WHERE date = ?", (day.isoformat(),)),
                   *[("INSERT INTO handled VALUES (?, ?)", (i, day.isoformat())) for i in item_ids])

    # ---- Plans ----

    def save_run(self, until, method, amounts):
        run_id, = self.write(("INSERT INTO runs (time, until, method) VALUES (?, ?, ?)",
                              (datetime.now().isoformat(timespec="seconds"), until, method)))
        self.write(*[("INSERT INTO advice (run_id, item_id, amount) VALUES (?, ?, ?)",
                      (run_id, item_id, amount)) for item_id, amount in amounts.items()])
        return run_id

    def save_actual(self, run_id, amounts):
        self.write(*[("UPDATE advice SET actual = ? WHERE run_id = ? AND item_id = ?",
                      (amount, run_id, item_id)) for item_id, amount in amounts.items()])

    # ---- Settings and backup ----

    def setting(self, key, default=None):
        rows = self.query("SELECT value FROM settings WHERE key = ?", key)
        return json.loads(rows[0]["value"]) if rows else default

    def save_setting(self, key, value):
        self.write(("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, json.dumps(value))))

    NAMES = ("items", "history", "runs", "advice", "handled", "settings")

    def export(self):
        return json.dumps({name: self.query(f"SELECT * FROM {name}") for name in self.NAMES}, indent=1)

    def restore(self, text):
        """Replace everything with a backup made by export()."""
        data = json.loads(text)
        if not isinstance(data, dict) or "items" not in data:
            raise ValueError("This is not a CashFlow backup.")
        steps = []
        for name in self.NAMES:
            steps.append((f"DELETE FROM {name}", ()))
            columns = [c["name"] for c in self.query(f"PRAGMA table_info({name})")]
            for row in data.get(name, []):
                marks = ", ".join("?" * len(columns))
                steps.append((f"INSERT INTO {name} VALUES ({marks})",
                              tuple(row.get(c) for c in columns)))
        self.write(*steps)
