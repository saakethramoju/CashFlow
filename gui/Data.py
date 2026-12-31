"""What is saved, where, and how to go back."""
import streamlit as st

from cashflow import Location
from cashflow.Database import Database
from cashflow.Location import FILE

from .common import count, database, open_page, saving
from .Welcome import folder_form


def page():
    db = database()
    st.title("My data")
    st.write("Everything you enter is in one file on this computer. It isn't part of the CashFlow code on GitHub, and "
             "nothing leaves this computer unless you turn on a plugin that uses the internet.")
    contents(db)
    backups(db)
    folder(db)


def contents(db):
    def n(table, where="1"):
        return db.query(f"SELECT COUNT(*) AS n FROM {table} WHERE {where}")[0]["n"]

    st.header("What's saved")
    rows = [("Your items", count(n("items", "plan_id IS NULL"), "item"), "You press Save on My money", "My money"),
            ("Every number that changed", count(n("history"), "entry", "entries"),
             "You save a new balance, rate, or amount", "History"),
            ("Plans", count(n("runs"), "plan"), "You press Make my plan. The latest one each day is kept", "History"),
            ("What-ifs", count(n("plans"), "what-if"), "You create or change one", "What-ifs"),
            ("Bank transactions", count(n("transactions"), "transaction"), "You load a bank file or connect a bank",
             "History, under Transactions"),
            ("Rates and markets", count(n("rates"), "value"), "A plugin updates by itself, about once a day",
             "Forecast, once the Predictions plugin is on")]
    lines = ["| What | How much | When it's saved | Where to see or fix it |", "|---|---|---|---|"]
    st.markdown("\n".join(lines + [f"| **{a}** | {b} | {c} | {d} |" for a, b, c, d in rows]))
    st.caption("Plugin keys are the exception. They go in your computer's own password store.")
    if st.button("See and fix saved numbers", icon=":material/history:"):
        open_page("history", "Every saved number")


def backups(db):
    st.header("Go back to an earlier day")
    st.write("CashFlow saves a copy the first time you open it each day, and keeps the last 30.")
    found = db.backups()
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    day = left.selectbox("Copy from the start of", list(found), format_func=lambda d: f"{d:%A, %B} {d.day}, {d.year}")
    with right.popover("Go back to this copy", width="stretch"):
        st.write("This replaces everything you've saved since then. You can undo it right after.")
        if st.button("Replace my data with this copy"):
            with saving(db, f"Your data is back to how it was at the start of {day:%B} {day.day}."):
                db.restore(found[day].read_bytes())
            st.rerun()
    st.download_button("Download a copy of my data now", db.copy(), FILE, icon=":material/download:",
                       help="For keeping somewhere safe. To use it later, put it in a folder by itself and choose "
                            "that folder below.")


def folder(db):
    st.header("Where it's kept")
    st.code(str(db.path), language=None)
    with st.expander("Use a different folder"):
        st.caption("If the folder already has CashFlow data, it is opened. Otherwise your current data "
                   "is copied there, and the old copy stays where it is until you delete it.")
        new = folder_form(db.path.parent, "Switch to this folder")
        if new and new != db.path.parent.resolve():
            if not (new / FILE).exists():
                (new / FILE).write_bytes(db.copy())
            Database(new)
            Location.remember(new)
            for key in list(st.session_state):
                del st.session_state[key]
            st.rerun()
