"""Balances and transactions from outside accounts."""
from datetime import date

import pandas as pd
import streamlit as st

from cashflow import Accounts, Planner
from cashflow.Plugin import active

from .common import CENTS, changed, database, money, text
from .Items import edit

NOTHING = "Not matched"


def page():
    db = database()
    st.title("Import")
    st.write("Bring in balances and transactions, then match each account to one of your items. Nothing in "
             "your plan changes until you accept it.")
    if done := st.session_state.pop("imported", None):
        st.success(text(done))
    review(db)
    for plugin in active(db, "connect"):
        connections(plugin)
    for plugin in active(db, "read"):
        files(db, plugin)
    accounts(db)
    recent(db)


def finish(message):
    st.session_state["imported"] = message
    changed()
    st.rerun()


def show(field, value):
    if value is None:
        return "Empty"
    return f"{value:.2%}" if field == "rate" else str(value) if field == "first" else f"${value:,.2f}"


def review(db):
    waiting = Accounts.proposals(db)
    if not waiting:
        return
    with st.container(border=True):
        st.subheader("New numbers to check")
        table = pd.DataFrame([{"Use": True, "Item": p["item"], "What": Planner.words(p["field"]),
                               "In your plan": show(p["field"], p["old"]), "New": show(p["field"], p["new"]),
                               "As of": date.fromisoformat(p["time"][:10])} for p in waiting])
        chosen = st.data_editor(table, hide_index=True, width="stretch", height="content",
                                disabled=[c for c in table if c != "Use"], key=f"review-{len(waiting)}")
        st.caption("Clear a box to keep your own number.")
        if st.button("Save", type="primary"):
            use = [p for p, yes in zip(waiting, chosen["Use"]) if yes]
            Accounts.accept(db, use)
            Accounts.dismiss(db, waiting)
            finish(f"Updated {len(use)} number{'s' * (len(use) != 1)} in your plan.")


def connections(plugin):
    st.header(plugin.label)
    try:
        for c in plugin.connections():
            name, again, off = st.columns([5, 2, 2], vertical_alignment="center")
            name.markdown(f"**{text(c['name'])}**" + (f" :red-badge[{c['problem']}]" if c["problem"] else ""))
            if c["problem"] and again.button("Sign in", key=f"again-{c['id']}", width="stretch"):
                st.session_state["sign-in"] = plugin.connect(connection=c)
            with off.popover("Disconnect", width="stretch"):
                st.write("This stops new data from this bank. It doesn't give back a slot on a free plan.")
                if st.button("Disconnect this bank", key=f"off-{c['id']}"):
                    plugin.disconnect(c)
                    finish(f"{c['name']} is disconnected.")
        with st.container(horizontal=True, vertical_alignment="bottom"):
            if plugin.connections() and st.button("Update now", type="primary", icon=":material/sync:"):
                with st.spinner("Getting your latest balances and transactions"):
                    finish(plugin.update())
            kind = st.selectbox("Add a connection", list(plugin.kinds), width=220)
            if st.button("Connect", icon=":material/add_link:"):
                st.session_state["sign-in"] = plugin.connect(kind)
        if address := st.session_state.get("sign-in"):
            with st.container(border=True):
                st.write("1. Open the sign-in page and connect your account there. CashFlow never sees your "
                         "bank password.\n2. Come back here and press **I'm done**.")
                with st.container(horizontal=True):
                    st.link_button("Open the sign-in page", address, icon=":material/open_in_new:")
                    if st.button("I'm done", type="primary"):
                        with st.spinner("Getting your accounts"):
                            message = plugin.finish()
                        del st.session_state["sign-in"]
                        finish(message)
    except ValueError as problem:
        st.error(text(str(problem)))


def files(db, plugin):
    st.header(plugin.label)
    file = st.file_uploader("File from your bank or card", type=["csv", "ofx", "qfx", "qbo"],
                            key=f"bank{st.session_state.get('bank-files', 0)}")
    if not file:
        return
    try:
        statements = plugin.read(file.name, file.getvalue()) or columns(db, plugin, file)
        if not statements:
            return
        for s in statements:
            st.markdown(f"**{text(s['name'])}**: {len(s['rows'])} transactions"
                        + ("" if s["balance"] is None else f", {money(s['balance'])}"
                           f"{' owed' if s['debt'] else ''} on {Planner.short(date.fromisoformat(s['time']))}"))
        preview = pd.DataFrame([row[1:] for s in statements for row in s["rows"][:5]],
                               columns=["Date", "Amount", "Description"])
        st.dataframe(preview, hide_index=True, width="stretch", column_config={"Amount": CENTS})
        st.caption("Money in is above zero, and spending is below zero. If that's backward here, fix it above.")
        if st.button("Load this file", type="primary"):
            new = sum(plugin.save(s) for s in statements)
            st.session_state["bank-files"] = st.session_state.get("bank-files", 0) + 1
            finish(f"Loaded {new} new transaction{'s' * (new != 1)}.")
    except ValueError as problem:
        st.error(text(str(problem)))


def columns(db, plugin, file):
    """A CSV doesn't say which account it is or what its columns mean, so check with the user.

    Returns [statement], or None until the questions are answered.
    """
    header, rows, guess = plugin.table(file.getvalue())
    known = [a["name"] for a in db.accounts() if a["source"] == "File"]
    left, right = st.columns(2)
    name = left.selectbox("Which account is this?", known, index=None, accept_new_options=True,
                          placeholder="Choose one, or type a new name", key=f"account-{file.file_id}")
    old = next((a["facts"]["debt"] for a in db.accounts() if a["name"] == name), False)
    debt = right.radio("What is it?", [False, True], index=int(old), horizontal=True, key=f"debt-{file.file_id}-{name}",
                       format_func=lambda d: "Card or loan" if d else "Bank account")
    with st.expander("Columns", expanded=not guess):
        boxes = st.columns(3)
        names = {"date": "Date", "name": "Description", "amount": "Amount", "out": "Money out",
                 "in": "Money in", "balance": "Balance"}
        chosen = {what: boxes[n % 3].selectbox(label, range(len(header)), index=guess.get(what),
                                               format_func=header.__getitem__, placeholder="None",
                                               key=f"{what}-{file.file_id}")
                  for n, (what, label) in enumerate(names.items())}
        flip = st.checkbox("Spending is written as amounts above zero", key=f"flip-{file.file_id}-{debt}",
                           value=debt and plugin.spending_is_positive(rows, chosen))
        day_first = st.checkbox("Dates start with the day, like 31/12/2026", key=f"day-{file.file_id}",
                                value=chosen["date"] is not None and plugin.day_first(rows, chosen["date"]))
    if chosen["date"] is None or (chosen["amount"] is None and chosen["out"] is None):
        raise ValueError("Choose which columns hold the date and the amount.")
    if not name:
        st.info("Say which account this is to continue.")
        return None
    statement = plugin.read_csv(rows, chosen, name.strip(), debt, flip, day_first)
    if statement["balance"] is not None:
        last = date.fromisoformat(statement["time"])
        recent = (date.today() - last).days <= 31
        day = st.date_input("When did you download this file?", date.today() if recent else last,
                            min_value=last, max_value=max(last, date.today()), key=f"when-{file.file_id}",
                            help="Its balance counts from this day.")
        statement["time"] = day.isoformat()
    return [statement]


def accounts(db):
    found = db.accounts()
    if not found:
        return
    st.header("Your accounts")
    st.caption("Match each one to an item, so its balance can update your plan.")
    items = {i["id"]: i for i in db.items() if "balance" in Planner.fields(Planner.kinds()[i["type"]])}
    kinds = Planner.kinds()
    with st.container(border=True):
        for a in found:
            facts, debt = a["facts"], a["facts"].get("debt", False)
            name, match, add, off = st.columns([5, 4, 1, 1], vertical_alignment="center")
            balance = f"{money(facts['balance'])} on {Planner.short(date.fromisoformat(a['time'][:10]))}" \
                if facts.get("balance") is not None else "No balance given"
            item = items.get(a["item_id"])
            if item and facts.get("balance") is not None and item["settings"].get("balance") is not None \
                    and a["time"][:10] < db.updated(item["id"], "balance").isoformat():
                balance += ". Older than the one in your plan, so it isn't used"
            name.markdown(f"**{text(a['name'])}**  \n:gray[{balance}]")
            fits = [None, *(i for i, item in items.items() if kinds[item["type"]].debt == debt)]
            picked = match.selectbox("Item", fits, index=fits.index(a["item_id"]) if a["item_id"] in fits else 0,
                                     format_func=lambda i: items[i]["name"] if i else NOTHING,
                                     key=f"match-{a['id']}-{a['item_id']}", label_visibility="collapsed")
            if picked != a["item_id"]:
                db.link_account(a["id"], picked)
                st.rerun()
            if not a["item_id"] and add.button("", icon=":material/add:", key=f"new-{a['id']}",
                                               help="Add it as a new item"):
                edit(db, None, facts.get("kind") or ("Loan" if debt else "SavingsAccount"), None,
                     {"name": a["name"], "settings": facts, "account": a["id"]})
            with off.popover("", icon=":material/delete:"):
                st.write("This removes the account and its transactions from CashFlow. Your items stay.")
                if st.button("Remove", key=f"remove-{a['id']}"):
                    db.delete_account(a["id"])
                    st.rerun()


def recent(db):
    rows = Accounts.transactions(db)
    if not rows:
        return
    with st.expander(f"Transactions ({len(rows):,})"):
        frame = pd.DataFrame(rows[::-1])[["date", "account", "name", "amount"]]
        st.dataframe(frame.rename(columns={"name": "description"}).rename(columns=str.capitalize),
                     hide_index=True, width="stretch", column_config={"Amount": CENTS})
