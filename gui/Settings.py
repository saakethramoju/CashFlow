"""Your goal, your data folder, and Excel files."""
import inspect
import io

import streamlit as st

from cashflow import Location, Optimizers, Planner, Workbook
from cashflow.Database import Database
from cashflow.Location import FILE

from .common import changed, current_plan, database, plan_name, what_if_banner
from .Welcome import folder_form


def page():
    db, plan = database(), current_plan()
    st.title("Settings")
    what_if_banner(db, plan)
    how_it_decides(db, plan)
    excel(db)
    folder(db)


def how_it_decides(db, plan):
    st.header("How it decides")
    methods = [name for name, f in vars(Optimizers).items() if inspect.isfunction(f)]
    saved = db.setting("method", "max_savings", plan)
    method = st.selectbox(f"Goal for {plan_name(db, plan)}", methods, format_func=Planner.words,
                          index=methods.index(saved) if saved in methods else 0,
                          help=inspect.getdoc(getattr(Optimizers, saved)) if saved in methods else None)
    if method != saved:
        db.save_setting("method", method, plan)
        changed()

    accounts = {i["id"]: i["name"] for i in db.items() if i["type"] == "SavingsAccount"}
    if accounts:
        ids, old = list(accounts), Planner.main_account(db)
        main = st.selectbox("Main account", ids, index=ids.index(old), format_func=accounts.get,
                            help="Where your pay arrives and your bills are paid from.")
        if main != old:
            db.save_setting("main", main)
            changed()
    old = db.setting("reserve_days", 14)
    days = st.number_input("Days of bills to always keep in the main account", 0, 90, old,
                           help="This doesn't count on paychecks that haven't arrived yet.")
    if days != old:
        db.save_setting("reserve_days", days)
        changed()


def excel(db):
    st.header("Add or edit items in Excel")
    st.write("Download the file, fill it in, and load it back. Each kind of item has its own sheet, "
             "and pointing at a column title explains it. Loading updates items with the same name and "
             "adds new ones. It never removes any.")
    st.download_button("Download my items (Excel)", Workbook.write(db.items()), "CashFlow items.xlsx",
                       icon=":material/download:")
    file = st.file_uploader("Load an Excel file", type="xlsx", key=f"file{st.session_state.get('loads', 0)}")
    if file and st.button("Load these items", type="primary"):
        try:
            added, updated = Workbook.load(db, io.BytesIO(file.getvalue()))
        except ValueError as problem:
            st.error(f"Nothing was changed. {problem}")
        else:
            changed()
            st.session_state["loads"] = st.session_state.get("loads", 0) + 1
            st.session_state["loaded"] = f"Added {added} and updated {updated}."
            st.rerun()
    if done := st.session_state.pop("loaded", None):
        st.success(done)


def folder(db):
    st.header("Where your data is kept")
    st.write("Your items, what-ifs, and history are in one file on this computer. The code never "
             "includes them, and nothing is sent anywhere unless you turn on a plugin that says so.")
    st.code(str(db.path), language=None)
    st.caption("A copy is saved in its backups folder each day you open CashFlow, and the last 30 are kept.")
    st.download_button("Save a backup copy", db.copy(), "cashflow.db", icon=":material/save:",
                       help="To use a backup, put it in a folder by itself and choose that folder below.")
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
