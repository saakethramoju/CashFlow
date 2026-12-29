"""What to do with your money today."""
import inspect
from datetime import date

import pandas as pd
import streamlit as st

from cashflow import Accounts, Optimizers, Planner

from .common import (CENTS, changed, count, current_plan, database, money, open_page, plan_through, saving, text,
                     what_if_banner)


def page():
    db, plan = database(), current_plan()
    st.title("Plan")
    st.write("Find out exactly what to pay, move, and keep today. CashFlow never moves money itself.")
    what_if_banner(db, plan)
    if not ready(db, plan):
        return
    _, items = Planner.build(db, plan)
    step = iter(range(1, 9))
    if plan is None:
        balances(db, items, next(step))
        due_today(db, items, step)
    make(db, plan, next(step))
    if result := st.session_state.get("results", {}).get(plan):
        show(db, plan, result, step)


def step_title(number, title):
    st.subheader(f":green[{number}.] {title}")


def ready(db, plan):
    """Whether there is enough to plan with. If not, says what to do first."""
    main = Planner.main_account(db, plan)
    if main is None:
        with st.container(border=True):
            st.markdown("**First, tell CashFlow about your money.** Add your checking account, then your income, "
                        "bills, debts, and savings. You can add them one at a time or all at once with Excel.")
            with st.container(horizontal=True):
                if st.button("Add your items", type="primary"):
                    open_page("money", "Items")
                if st.button("Use an Excel file"):
                    open_page("money", "Excel file")
        return False
    account = db.item(main, plan)
    if gaps := Planner.missing(account):
        with st.container(border=True):
            st.markdown(f"**One thing first.** Your main account, **{text(account['name'])}**, needs its "
                        f"{' and '.join(map(Planner.words, gaps)).lower()}. The minimum is the least you want "
                        "left in it after bills.")
            if st.button("Fill it in", type="primary"):
                open_page("money", "Items")
        return False
    return True


# ---- Before planning ----

def balances(db, items, number):
    rows = [i for i in db.items() if "balance" in Planner.fields(Planner.kinds()[i["type"]])]
    entered = {i["id"]: db.updated(i["id"], "balance") if i["settings"].get("balance") is not None else None
               for i in rows}
    age = (date.today() - min((d for d in entered.values() if d), default=date.today())).days
    waiting = len(Accounts.proposals(db))
    with st.container(border=True):
        step_title(number, "Check your balances")
        if waiting:
            left, right = st.columns([5, 2], vertical_alignment="center")
            left.info(f"{count(waiting, 'new number')} came in from your bank data.", icon=":material/sync:")
            if right.button("Review", width="stretch"):
                open_page("money", "Bank data")
        st.write("All checked today." if not age else
                 f"Some were last checked {count(age, 'day')} ago. Compare them with your accounts.")
        with st.expander("Show balances", expanded=age > 0):
            st.caption("Type over anything that changed. Interest since you last checked is already added.")
            table = pd.DataFrame({
                "Item": [i["name"] for i in rows],
                "Balance": [items[i["id"]].balance if i["id"] in items and entered[i["id"]]
                            else i["settings"].get("balance") for i in rows],
                "Rate %": [None if (r := i["settings"].get("rate")) is None else r * 100 for i in rows],
                "Last checked": list(entered.values()),
            }, index=[i["id"] for i in rows]).astype({"Balance": float, "Rate %": float}).round(4)
            table["Balance"] = table["Balance"].round(2)
            version = st.session_state.get("balances-version", 0)
            edited = st.data_editor(
                table, hide_index=True, width="stretch", height="content", disabled=["Item", "Last checked"],
                key=f"balances-{version}", column_config={
                    "Balance": CENTS, "Last checked": st.column_config.DateColumn(),
                    "Rate %": st.column_config.NumberColumn(format="%.2f")})
            new = changes(table, edited)
            if new:
                st.warning(f"You changed {count(sum(map(len, new.values())), 'number')}. Save to use "
                           f"{'it' if sum(map(len, new.values())) == 1 else 'them'} in your plan.", icon=":material/edit:")
            if new or age:
                label = "Save my changes" if new else "Nothing changed. Mark all as checked today"
                if st.button(label, type="primary" if new else "secondary"):
                    names = {i["id"]: i["name"] for i in rows}
                    said = ", ".join(f"{names[i]} {show_new(f)}" for i, f in new.items())
                    everything = changes(table.assign(Balance=None), edited)
                    with saving(db, f"Saved {said}." if new else "All balances are marked as checked today."):
                        db.update(new or {i: {"balance": f["balance"]} for i, f in everything.items() if "balance" in f},
                                  "Plan")
                    st.session_state["balances-version"] = version + 1
                    st.rerun()


def changes(before, after):
    """{item: {field: value}} for every cell that is different."""
    found = {}
    for column, field, size in (("Balance", "balance", 1), ("Rate %", "rate", 100)):
        for item, value in after[column].items():
            if pd.notna(value) and (pd.isna(old := before.at[item, column]) or abs(value - old) > 1e-9):
                found.setdefault(item, {})[field] = round(float(value) / size, 6)
    return found


def show_new(fields):
    return " and ".join(money(v) if f == "balance" else f"{v:.2%}" for f, v in fields.items())


def due_today(db, items, step):
    def cost(item):
        return getattr(item, "payment", getattr(item, "value", 0)) or 0

    due = {i: item for i, item in items.items() if Planner.due_on(item, date.today()) and
           not isinstance(item, Planner.Tax) and cost(item)}
    if not due:
        return
    done = db.handled(date.today())
    seen = {i for i, item in due.items() if Accounts.happened(
        db, (1 if item.from_pay else -1) * cost(item), date.today())}
    with st.container(border=True):
        step_title(next(step), "What has already happened today?")
        st.caption("These are due today. Tick what your balances above already include, so it isn't counted twice. "
                   "The plan assumes the rest still happens today.")
        ticked = {i for i, item in due.items() if st.checkbox(
            f"{text(item.name)}: {money(cost(item))}",
            value=i in done | seen, key=f"due{i}")}
        if ticked != done:
            db.handle(ticked, date.today())
            changed()


# ---- Planning ----

def make(db, plan, number):
    with st.container(border=True):
        step_title(number, "Make your plan")
        until = plan_through(db, plan)
        rules(db, plan)
        pressed = st.button("Make my plan", type="primary", icon=":material/play_arrow:")
        st.caption("This only works out what to do. It doesn't change your balances." + (
            " Today's latest plan is kept in History, so you can check later whether it was right."
            if plan is None else ""))
    if not pressed:
        return
    changed()
    try:
        with st.spinner("Finding the best plan. Long ones can take half a minute."):
            result = Planner.solve(db, until, plan, keep=plan is None)
            result["cases"] = Planner.cases(db, result, plan)
    except RuntimeError as problem:
        st.error(str(problem))
        return
    st.session_state.setdefault("results", {})[plan] = result
    st.rerun()


def rules(db, plan):
    """The choices that shape a plan, next to the button they affect."""
    methods = {name: f for name, f in vars(Optimizers).items() if inspect.isfunction(f)}
    saved = db.setting("method", "max_savings", plan)
    accounts = {i["id"]: i["name"] for i in db.items() if i["type"] == "SavingsAccount"}
    old_main, old_days = Planner.main_account(db), db.setting("reserve_days", 14)
    with st.expander(f"Rules it follows: keep {count(old_days, 'day')} of bills in {text(accounts.get(old_main, ''))}"):
        method = saved
        if len(methods) > 1:
            method = st.selectbox("Goal", methods, format_func=Planner.words, key=f"goal-{plan}",
                                  index=list(methods).index(saved) if saved in methods else 0)
        st.write(f"**Its goal** is to make this as high as possible: {(inspect.getdoc(methods[method]) or '').lower()} "
                 "Bills, required payments, and your minimums always come first.")
        left, right = st.columns(2)
        main = left.selectbox("Main account", list(accounts), index=list(accounts).index(old_main),
                              format_func=accounts.get, help="Your pay arrives here and your bills are paid from here.")
        days = right.number_input("Days of bills to keep in it", 0, 90, old_days,
                                  help="Money for bills due this soon stays put. It doesn't count on paychecks that "
                                       "haven't arrived.")
        if (method, main, days) != (saved, old_main, old_days):
            db.save_setting("method", method, plan)
            db.save_setting("main", main)
            db.save_setting("reserve_days", days)
            changed()
            st.rerun()


# ---- The plan ----

def show(db, plan, result, step):
    if result["day"] != date.today():
        st.warning("This plan is from an earlier day. Make a new one.")
        return
    step_title(next(step), "Do this today")
    if result["short"]:
        day, most = result["short"]
        st.error(f"**Not enough money.** You would be short by up to {money(most)}, starting "
                 f"{Planner.short(day)}.", icon=":material/error:")
    keep, *others = result["rows"]
    moves = sorted((r for r in others if r["action"]), key=lambda r: -r["amount"])
    for r in [*moves, keep]:
        with st.container(border=True):
            left, right = st.columns([2, 7], vertical_alignment="center")
            left.markdown(f"### {money(r['amount'])}")
            right.markdown(f"**{r['action']} {text(r['item'])}**  \n{text(r['why'])}")
    if not moves:
        st.success("Nothing to pay or move today.")
    for name, note in result["notes"]:
        st.info(f"**{name}:** {note}.", icon=":material/work:")
    for warning in result["warnings"]:
        st.warning(text(warning))
    if rest := [r for r in others if not r["action"]]:
        with st.expander(f"Nothing needed today for {count(len(rest), 'other item')}"):
            st.dataframe(pd.DataFrame(rest)[["item", "why"]].rename(columns={"item": "Item", "why": "Next"}),
                         hide_index=True, width="stretch", height="content")
    if plan is None and (moves or result["from_pay"]):
        did_it(db, result, moves, next(step))
    outlook(result)


def did_it(db, result, moves, number):
    with st.container(border=True):
        step_title(number, "Save what you did")
        st.write("After you've moved the money, save it here so your balances stay right. Skip this if you didn't do "
                 "anything yet.")
        with st.expander("I did it"):
            st.caption("Change any amount that was different, or enter 0 if you skipped it.")
            with st.form("did", border=False):
                actual = {r["id"]: (1 if r["signed"] > 0 else -1) * st.number_input(
                    text(f"{r['action']} {r['item']}"), min_value=0.0, value=r["amount"], step=1.0, format="%.2f")
                    for r in moves}
                if st.form_submit_button("Save and update my balances", type="primary"):
                    with saving(db) as note:
                        Planner.record(db, result, actual)
                        touched = [i for i in db.items() if i["id"] in {result["main"], *(k for k, v in actual.items() if v)}
                                   and i["settings"].get("balance") is not None]
                        note["text"] = "Saved. New balances: " + ", ".join(
                            f"{i['name']} {money(i['settings']['balance'])}" for i in touched) + "."
                    st.rerun()


def outlook(result):
    st.header(f"Where this gets you by {Planner.short(result['until'])}")
    a, b, c = st.columns(3)
    now, end = result["own"] - result["owe"], result["end_own"] - result["end_owe"]
    a.metric("Net worth", money(end, 0), money(end - now, 0), help="Everything you own minus everything you owe. The "
             "small number is the change from today.")
    b.metric("You owe", money(result["end_owe"], 0), money(result["end_owe"] - result["owe"], 0), delta_color="inverse")
    c.metric("Interest paid until then", money(result["interest"], 0))
    if result["cases"]:
        st.subheader("If things go differently")
        lines = ["| | Net worth | Today's steps |", "|---|---|---|", f"| What you expect | {money(end, 0)} | |"]
        lines += [f"| {c['name']} | {money(c['net'], 0)} | " + (
            f"Different for {text(', '.join(c['different']))}" if c["different"] else "The same") + " |"
            for c in result["cases"]]
        st.markdown("\n".join(lines))
        st.caption("If today's steps stay the same, they don't depend on the guess. This table comes from a plugin.")
    if result["schedule"]:
        with st.expander("What it expects after today"):
            st.caption("For information only. It changes each time you make a plan, so act only on today's steps. "
                       "Amounts above zero come in, and amounts below zero go out.")
            st.dataframe(pd.DataFrame(result["schedule"]).rename(columns=str.capitalize), hide_index=True,
                         width="stretch", column_config={"Amount": CENTS})
