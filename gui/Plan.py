"""Where to put your money today."""
from datetime import date

import pandas as pd
import streamlit as st

from cashflow import Accounts, Planner
from cashflow.Plugin import active

from .common import (CENTS, changed, current_plan, database, money, plan_through, text,
                     what_if_banner)


def page():
    db, plan = database(), current_plan()
    st.title("Where to put your money")
    what_if_banner(db, plan)
    if not ready(db, plan):
        return
    optimizer, items = Planner.build(db, plan)

    if plan is None and (waiting := Accounts.proposals(db)):
        left, right = st.columns([5, 1], vertical_alignment="center")
        left.info(f"{len(waiting)} new number{'s' * (len(waiting) != 1)} came in from your accounts. Check "
                  "before you optimize.", icon=":material/sync:")
        if right.button("Check", width="stretch"):
            st.session_state["go_page"] = "import"
            st.rerun()

    edited, ticked = None, set()
    if plan is None:
        edited = balances(db, items)
        ticked = due_today(db, items)
    with st.container(border=True):
        until = plan_through(db, plan)
        pressed = st.button("Optimize now", type="primary", icon=":material/play_arrow:")
    if pressed:
        if plan is None:
            save_balances(db, edited)
            db.handle(ticked, date.today())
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

    if result := st.session_state.get("results", {}).get(plan):
        show(db, plan, result)


def ready(db, plan):
    main = Planner.main_account(db, plan)
    if main is None:
        st.info("Add the account your pay goes into, then your income, bills, and debts.")
        if st.button("Add your items", type="primary"):
            st.session_state["go_page"] = "items"
            st.rerun()
        return False
    account = db.item(main, plan)
    if gaps := Planner.missing(account):
        st.info(f"Your main account, **{account['name']}**, still needs its "
                f"{' and '.join(map(Planner.words, gaps)).lower()}. A minimum is the least you want "
                "left in the account after bills.")
        if st.button("Fill it in", type="primary"):
            st.session_state["go_page"] = "items"
            st.rerun()
        return False
    return True


def balances(db, items):
    rows = [i for i in db.items() if "balance" in Planner.fields(Planner.kinds()[i["type"]])]
    entered = {i["id"]: db.updated(i["id"], "balance") if i["settings"].get("balance") is not None else None
               for i in rows}
    oldest = min((d for d in entered.values() if d), default=date.today())
    age = (date.today() - oldest).days
    title = "Balances: entered today" if not age else f"Balances: some are {age} day{'s' * (age > 1)} old"
    with st.expander(f"**{title}**", expanded=age > 0, icon=":material/account_balance:"):
        st.caption("Type over anything that changed. Interest since you last entered a number is "
                   "already added.")
        table = pd.DataFrame({
            "Item": [i["name"] for i in rows],
            "Balance": [items[i["id"]].balance if i["id"] in items and entered[i["id"]]
                        else i["settings"].get("balance") for i in rows],
            "Rate %": [None if (r := i["settings"].get("rate")) is None else r * 100 for i in rows],
            "Entered": list(entered.values()),
        }, index=[i["id"] for i in rows]).astype({"Balance": float, "Rate %": float}).round(4)
        table["Balance"] = table["Balance"].round(2)
        return st.data_editor(table, hide_index=True, width="stretch", height="content",
                              disabled=["Item", "Entered"],
                              column_config={"Balance": CENTS, "Entered": st.column_config.DateColumn(),
                                             "Rate %": st.column_config.NumberColumn(format="%.2f")})


def save_balances(db, edited):
    db.update({i: {field: round(float(row[column]) / size, 6)
                   for field, column, size in (("balance", "Balance", 1), ("rate", "Rate %", 100))
                   if pd.notna(row[column])}
               for i, row in edited.iterrows()})


def due_today(db, items):
    due = {i: item for i, item in items.items() if Planner.due_on(item, date.today()) and
           not isinstance(item, Planner.Tax)}
    if not due:
        return set()
    done = db.handled(date.today()) | {i for i, item in due.items() if Accounts.happened(
        db, (1 if item.from_pay else -1) * (getattr(item, "payment", getattr(item, "value", 0)) or 0), date.today())}
    with st.container(border=True):
        st.markdown("**Due today.** Tick anything your balances already include, so it isn't counted "
                    "twice. The rest is assumed to happen today.")
        return {i for i, item in due.items() if st.checkbox(
            f"{item.name}: {money(getattr(item, 'payment', getattr(item, 'value', 0)) or 0)}",
            value=i in done, key=f"due{i}")}


def show(db, plan, result):
    if result["day"] != date.today():
        st.warning("This plan is from an earlier day. Optimize again.")
        return
    st.header("Today")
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
        with st.expander(f"Nothing needed today for {len(rest)} other item{'s' * (len(rest) > 1)}"):
            st.dataframe(pd.DataFrame(rest)[["item", "why"]].rename(columns={"item": "Item", "why": "Next"}),
                         hide_index=True, width="stretch", height="content")

    if plan is None and (moves or result["from_pay"]):
        did_it(db, result, moves)

    st.header(f"By {Planner.short(result['until'])}")
    a, b, c = st.columns(3)
    now, end = result["own"] - result["owe"], result["end_own"] - result["end_owe"]
    a.metric("Net worth", money(end, 0), money(end - now, 0))
    b.metric("You owe", money(result["end_owe"], 0), money(result["end_owe"] - result["owe"], 0),
             delta_color="inverse")
    c.metric("Interest paid", money(result["interest"], 0))
    if result["cases"]:
        st.subheader("If things go differently")
        lines = ["| | Net worth | Today's steps |", "|---|---|---|", f"| What you expect | {money(end, 0)} | |"]
        lines += [f"| {c['name']} | {money(c['net'], 0)} | " + (
            f"Different for {text(', '.join(c['different']))}" if c["different"] else "The same") + " |"
            for c in result["cases"]]
        st.markdown("\n".join(lines))
        st.caption("Each row is planned as if you knew it in advance. If today's steps stay the same, they "
                   "don't depend on the guess.")
    if result["schedule"]:
        with st.expander("Everything planned after today"):
            st.caption("Positive amounts come in, negative amounts go out. This can change each time "
                       "you optimize, so only act on today's list.")
            st.dataframe(pd.DataFrame(result["schedule"]).rename(columns=str.capitalize), hide_index=True,
                         width="stretch", column_config={"Amount": CENTS})


def did_it(db, result, moves):
    with st.expander("**Did it?** Save what you actually did", icon=":material/check:"):
        st.caption("This updates your balances and your history. Change any amount that was "
                   "different, or enter 0 if you skipped it.")
        with st.form("did", border=False):
            actual = {r["id"]: (1 if r["signed"] > 0 else -1) * st.number_input(
                f"{r['action']} {r['item']}", min_value=0.0, value=r["amount"], step=1.0, format="%.2f")
                for r in moves}
            if st.form_submit_button("Save", type="primary"):
                Planner.record(db, result, actual)
                changed()
                st.toast("Saved. Your balances are updated.")
                st.rerun()
