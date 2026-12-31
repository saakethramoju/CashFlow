"""Record money you moved, or plan to move, from one item to another."""
from datetime import date, timedelta

import streamlit as st

from cashflow import Planner

from .common import money, saving, text

NOW, LATER = "Now, or it already happened", "Later"


def button(db):
    if len(db.items()) > 1 and st.button("Record a transfer", icon=":material/swap_horiz:",
                                         help="Money going from one item to another: a paycheck that arrived, a bill you "
                                              "paid, an extra loan payment, or a move between accounts."):
        record(db)


def plain(amount):
    """Dollars for a list of choices, where nothing needs to be escaped."""
    return f"${amount:,.2f}"


def occurrence(item):
    """The next time it happens that isn't done yet, or None if it has no dates."""
    if not Planner.scheduled(item) or getattr(item, "in_full", False):
        return None
    if item.every is None:
        return item.first
    return date.today() if Planner.due_on(item, date.today()) and date.today() not in item.skip else Planner.next_due(item)


def arrives(items, item):
    """What an income brings in after its taxes."""
    return item.cost - sum(t.usual for t in items.values() if isinstance(t, Planner.Tax) and t.salary is item)


def describe(items, i):
    item = items[i]
    if hasattr(item, "balance"):
        return f"{item.name} ({'owe ' * item.debt}{plain(item.balance)})"
    return f"{item.name} ({plain(arrives(items, item) if item.from_pay else item.cost)})"


@st.dialog("Record a transfer", width="medium")
def record(db):
    _, items = Planner.build(db)
    accounts = [i for i, x in items.items() if hasattr(x, "balance") and not x.debt and not x.from_pay]
    incomes = [i for i, x in items.items() if isinstance(x, Planner.Salary)]
    debts = [i for i, x in items.items() if x.debt and not getattr(x, "taken", None)]
    bills = [i for i, x in items.items() if isinstance(x, Planner.Expense)]
    st.write("CashFlow doesn't move any money. This only keeps your numbers right.")
    later = st.radio("When", [NOW, LATER], horizontal=True) == LATER
    if later:  # incomes, bills, and cards paid in full already have their own dates
        incomes, bills, debts = [], [], [i for i in debts if not getattr(items[i], "in_full", False)]

    def name(i):
        return describe(items, i)

    source = st.selectbox("From", accounts + incomes, None, name, placeholder="An account, or income that arrived")
    ends = [i for i in accounts + ([] if source in incomes else debts + bills) if i != source]
    target = st.selectbox("To", ends, None, name, placeholder="An account, loan, card, or bill")
    if source is None or target is None:
        return
    # The income, bill, or loan payment that this might be
    planned = next((i for i in (source, target) if not later and occurrence(items[i])), None)
    usual = None if planned is None else arrives(items, items[planned]) if planned == source else items[planned].cost
    amount = st.number_input("Amount, $", 0.0, None, None if usual is None else round(float(usual), 2), 50.0, format="%.2f",
                             key=f"amount {source} {target}")
    day, done = None, None
    if later:
        day = st.date_input("Date", date.today() + timedelta(days=1), min_value=date.today() + timedelta(days=1))
    elif planned is not None:
        due = occurrence(items[planned])
        close = items[planned].every is None or (due - date.today()).days <= 5
        if st.checkbox(f"This is the one planned for {Planner.short(due)}, so don't count it again", close,
                       key=f"done {planned}"):
            done = planned, due
    if not amount:
        return
    try:
        changes = Planner.transfer_changes(items, source, target, amount, covers=bool(done) and planned == source)
    except ValueError as problem:
        if not later:  # there is time to add money before a later one
            st.error(text(str(problem)))
            return
        changes = {}
    if later:
        st.caption("Your plan sets this aside and makes it happen that day. Your balances change when you say it happened.")
    else:
        st.markdown("\n".join(f"- **{text(items[i].name)}:** {money(items[i].balance)} → {money(new['balance'])}"
                              for i, new in changes.items()))
    if st.button("Plan it" if later else "Record it", type="primary"):
        said = f"{money(amount)} from {items[source].name} to {items[target].name}"
        if later:
            with saving(db, f"Planned {said} on {Planner.short(day)}."):
                Planner.plan_transfers(db, Planner.transfers(db) + [dict(source=source, target=target, amount=amount, day=day)])
        else:
            with saving(db, f"Recorded {said}."):
                Planner.transfer(db, source, target, amount, done)
            refresh()
        st.rerun()


def refresh():
    """Show the new numbers, not what was typed or ticked before."""
    st.session_state["balances-version"] = st.session_state.get("balances-version", 0) + 1
    for key in [k for k in st.session_state if str(k).startswith("due")]:
        del st.session_state[key]


def planned(db):
    """The transfers you planned, and whether each one has happened."""
    _, items = Planner.build(db)
    everything = Planner.transfers(db)
    if not any(t["source"] in items and t["target"] in items for t in everything):
        return
    with st.container(border=True):
        st.markdown("**Transfers you planned**")
        for n, t in enumerate(everything):
            if t["source"] not in items or t["target"] not in items:
                continue
            what, happened, remove = st.columns([7, 3, 2], vertical_alignment="center")
            said = f"{money(t['amount'])} from {items[t['source']].name} to {items[t['target']].name}"
            late = t["day"] <= date.today()
            what.markdown(f"{text(said)}  \n:small[:gray[{Planner.short(t['day'])}{'. Did this happen?' if late else ''}]]")
            rest = everything[:n] + everything[n + 1:]
            if happened.button("It happened", key=f"happened{n}", type="primary" if late else "secondary", width="stretch"):
                try:
                    with saving(db, f"Recorded {said}."):
                        Planner.transfer(db, t["source"], t["target"], t["amount"])
                        Planner.plan_transfers(db, rest)
                except ValueError as problem:
                    st.error(text(str(problem)))
                else:
                    refresh()
                    st.rerun()
            if remove.button("Remove", key=f"unplan{n}", width="stretch"):
                with saving(db, f"Removed the planned transfer of {said}."):
                    Planner.plan_transfers(db, rest)
                st.rerun()
