"""Balances and transactions from outside accounts."""
from datetime import date

import pandas as pd
import streamlit as st

from cashflow import Accounts, Planner
from cashflow.Plugin import active, available, save_state, state

from .common import CENTS, count, money, saving, text

NOTHING = "Not matched"


def show(db, edit):
    """edit: opens the form for an item (see Money)."""
    on = [name for name, cls in available().items() if hasattr(cls, "read") or hasattr(cls, "connect")]
    using = [name for name in on if state(db, name)["on"]]
    if not using or st.session_state.get("bank-choose"):
        st.write("Pick how you'd like to do it. You can change this at any time.")
        for name in on:
            cls = available()[name]
            with st.container(border=True):
                left, right = st.columns([5, 1], vertical_alignment="center")
                left.markdown(f"**{cls.label}**  \n{text(Planner.about(cls)[0])}")
                if right.button("Stop using" if name in using else "Use this", key=f"use-{name}", width="stretch"):
                    save_state(db, name, on=name not in using)
                    st.session_state["bank-choose"] = name in using
                    st.rerun()
        if using:
            st.caption("If you stop using one, everything it already brought in stays.")
            if st.button("Back to my bank data", icon=":material/arrow_back:"):
                st.session_state["bank-choose"] = False
                st.rerun()
        return
    if st.button("Choose a different way", icon=":material/arrow_back:",
                 help="Go back to picking between bank files and a bank connection."):
        st.session_state["bank-choose"] = True
        st.rerun()
    st.write("How it works: bring in data, match each account to one of your items once, then accept its new numbers. "
             "Your plan doesn't change until you accept.")
    review(db)
    for plugin in active(db, "read"):
        files(db, plugin)
    for plugin in active(db, "connect"):
        connections(db, plugin)
    accounts(db, edit)
    spending(db)
    recent(db)


def as_words(field, value):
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
                               "In your plan": as_words(p["field"], p["old"]), "New": as_words(p["field"], p["new"]),
                               "As of": date.fromisoformat(p["time"][:10])} for p in waiting])
        chosen = st.data_editor(table, hide_index=True, width="stretch", height="content",
                                disabled=[c for c in table if c != "Use"], key=f"review-{len(waiting)}")
        st.caption("Clear a box to keep your own number.")
        use = [p for p, yes in zip(waiting, chosen["Use"]) if yes]
        if st.button(f"Use {count(len(use), 'new number')}" if use else "Keep all of mine", type="primary"):
            with saving(db, f"Your plan now uses {count(len(use), 'new number')}: " + ", ".join(
                    f"{p['item']} {Planner.words(p['field']).lower()} {as_words(p['field'], p['new'])}" for p in use) + "."
                    if use else "Kept your own numbers."):
                Accounts.accept(db, use)
                Accounts.dismiss(db, waiting)
            st.rerun()


def connections(db, plugin):
    st.subheader(plugin.label)
    try:
        for c in plugin.connections():
            name, again, off = st.columns([5, 2, 2], vertical_alignment="center")
            name.markdown(f"**{text(c['name'])}**" + (f" :red-badge[{c['problem']}]" if c["problem"] else ""))
            if c["problem"] and again.button("Sign in", key=f"again-{c['id']}", width="stretch"):
                st.session_state["sign-in"] = plugin.connect(connection=c)
            with off.popover("Disconnect", width="stretch"):
                st.write("This stops new data from this bank. It doesn't give back a slot on a free plan.")
                if st.button("Disconnect this bank", key=f"off-{c['id']}"):
                    plugin.disconnect(c)  # can't be undone, so no Undo button
                    st.rerun()
        with st.container(horizontal=True, vertical_alignment="bottom"):
            if plugin.connections() and st.button("Update now", type="primary", icon=":material/sync:"):
                with st.spinner("Getting your latest balances and transactions"), saving(db) as note:
                    note["text"] = plugin.update()
                st.rerun()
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
                            plugin.finish()
                        del st.session_state["sign-in"]
                        st.rerun()
    except ValueError as problem:
        st.error(text(str(problem)))


def files(db, plugin):
    st.subheader("Load a bank file")
    st.caption("On your bank's website, look for \"Download activity\" and choose CSV, OFX, or QFX. "
               "Pick CSV to see your spending by category, if your bank gives categories.")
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
                               columns=["Date", "Amount", "Description", "Category"])
        st.dataframe(preview, hide_index=True, width="stretch", column_config={"Amount": CENTS})
        st.caption("Money in is above zero, and spending is below zero. If that's backward here, fix it above.")
        if st.button("Load this file", type="primary"):
            with saving(db) as note:
                new = sum(plugin.save(s) for s in statements)
                note["text"] = f"Loaded {count(new, 'new transaction')} from {file.name}. Repeats were skipped."
            st.session_state["bank-files"] = st.session_state.get("bank-files", 0) + 1
            st.rerun()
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
    kinds = {"Bank account": None, "Credit card": "CreditCard", "Loan": "Loan"}
    old = next((a["facts"] for a in db.accounts() if a["source"] == "File" and a["name"] == name), {})
    looks_like_card = not old and plugin.spending_is_positive(rows, guess)
    was = old.get("kind") or ("CreditCard" if old.get("debt") or looks_like_card else None)
    is_a = right.radio("What is it?", list(kinds), index=list(kinds.values()).index(was), horizontal=True,
                       key=f"kind-{file.file_id}-{name}")
    debt = kinds[is_a] is not None
    with st.expander("Columns", expanded=not guess):
        boxes = st.columns(3)
        names = {"date": "Date", "name": "Description", "amount": "Amount", "out": "Money out",
                 "in": "Money in", "balance": "Balance", "category": "Category"}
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
    statement = plugin.read_csv(rows, chosen, name.strip(), debt, flip, day_first) | {"kind": kinds[is_a]}
    if statement["balance"] is not None:
        last = date.fromisoformat(statement["time"])
        recent = (date.today() - last).days <= 31
        day = st.date_input("When did you download this file?", date.today() if recent else last,
                            min_value=last, max_value=max(last, date.today()), key=f"when-{file.file_id}",
                            help="Its balance counts from this day.")
        statement["time"] = day.isoformat()
    return [statement]


def accounts(db, edit):
    found = db.accounts()
    if not found:
        return
    st.subheader("Match accounts to your items")
    st.caption("Tell CashFlow which item each outside account is, once. After that, its new balances show up above "
               "for you to accept. Press + if it isn't one of your items yet.")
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
                edit(db, None, facts.get("kind") or ("CreditCard" if debt else "SavingsAccount"), None,
                     {"name": a["name"], "settings": facts, "account": a["id"], "source": f"Bank data, {a['name']}"})
            with off.popover("", icon=":material/delete:"):
                st.write("This removes the account and its transactions from CashFlow. Your items stay.")
                if st.button("Remove", key=f"remove-{a['id']}"):
                    with saving(db, f"Removed {a['name']} and its transactions."):
                        db.delete_account(a["id"])
                    st.rerun()


def spending(db):
    """What you spend each month, by category."""
    rows = Accounts.spent(db)
    if not rows:
        return
    st.subheader("Where your money goes")
    names = sorted({r["account"] for r in rows})
    if len(names) > 1:
        picked = st.selectbox("Account", ["All accounts", *names], width=300)
        rows = [r for r in rows if picked in ("All accounts", r["account"])]
    full = Accounts.full_months(rows)[-6:]
    months = full or sorted({r["date"].replace(day=1) for r in rows})[-6:]
    table = pd.DataFrame([dict(Category=r["category"] or "No category", month=r["date"].replace(day=1), spent=-r["amount"])
                          for r in rows]).pivot_table("spent", "Category", "month", "sum", fill_value=0.0)
    late = [m for m in table.columns if full and m > full[-1]]  # not complete yet, so not in the average
    table = table.reindex(columns=[*months, *late], fill_value=0.0)
    table.insert(0, "Average a month", table[months].mean(axis=1))
    table = table[(table.abs() >= 0.005).any(axis=1)].sort_values("Average a month", ascending=False)
    table.columns = ["Average a month"] + [f"{m:%b %Y}" for m in months] + [f"{m:%b %Y} so far" for m in late]
    st.markdown(f"You spend about **{money(table['Average a month'].sum(), 0)} a month**, from {count(len(months), 'month')}"
                f"{'' if full else ' that may not be complete'}.")
    st.dataframe(table.reset_index(), hide_index=True, width="stretch",
                 column_config={name: CENTS for name in table.columns})
    st.caption(("Months marked \"so far\" aren't in the average. " if late else "") +
               "Refunds are subtracted. Card payments and moves between your own accounts are left out. This is only for "
               "you to see. Your plan uses what you enter under Items.")


def recent(db):
    rows = Accounts.transactions(db)
    if not rows:
        return
    with st.expander(f"See all {count(len(rows), 'transaction')}"):
        frame = pd.DataFrame(rows[::-1])[["date", "account", "name", "category", "amount"]]
        st.dataframe(frame.rename(columns={"name": "description"}).rename(columns=str.capitalize),
                     hide_index=True, width="stretch", column_config={"Amount": CENTS})
