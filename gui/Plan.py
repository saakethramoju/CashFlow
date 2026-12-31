"""What to do with your money today."""
import inspect
from datetime import date

import pandas as pd
import streamlit as st

from cashflow import Accounts, Optimizers, Planner
from cashflow.Item import Money, Rate
from cashflow.Plugin import active

from . import Transfers
from .common import (CENTS, changed, count, current_plan, database, go_to, money, open_page, plan_through, saving, text,
                     what_if_banner)


def page():
    db, plan = database(), current_plan()
    st.title("Plan")
    st.write("Find out exactly what to pay, move, and keep today. Use it any day you like. CashFlow never moves money "
             "itself.")
    what_if_banner(db, plan)
    if not ready(db, plan):
        return
    _, items = Planner.build(db, plan)
    step = iter(range(1, 9))
    if plan is None:
        balances(db, items, next(step))
        Transfers.planned(db)
        due_today(db, items, step)
    make(db, plan, next(step))
    if result := st.session_state.get("results", {}).get(plan):
        show(db, plan, result, step)


def step_title(number, title):
    st.subheader(f":primary[{number}.] {title}")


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
                if st.button("Read the guide"):
                    open_page("guide", "Start here")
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
        st.write("These balances and rates are the last ones you saved, plus interest since then. They don't update by "
                 "themselves, so correct any that are different at your bank now.")
        st.write("All checked today." if not age else
                 f"Some were last checked {count(age, 'day')} ago. Compare them with your accounts.")
        Transfers.button(db)
        with st.expander("Show balances", expanded=age > 0):
            st.caption("Type over anything that changed. Nothing is saved until you press a button below.")
            came = {n["id"]: n["source"] for n in Planner.sources(db) if n["field"] == "balance"}
            table = pd.DataFrame({
                "Item": [i["name"] for i in rows],
                "Balance": [items[i["id"]].balance if i["id"] in items and entered[i["id"]]
                            else i["settings"].get("balance") for i in rows],
                "Rate %": [None if (r := i["settings"].get("rate")) is None else r * 100 for i in rows],
                "Where it came from": [came.get(i["id"], "Nothing in it") for i in rows],
                "Last checked": list(entered.values()),
            }, index=[i["id"] for i in rows]).astype({"Balance": float, "Rate %": float}).round(4)
            table["Balance"] = table["Balance"].round(2)
            version = st.session_state.get("balances-version", 0)
            edited = st.data_editor(
                table, hide_index=True, width="stretch", height="content", disabled=["Item", "Where it came from", "Last checked"],
                key=f"balances-{version}", column_config={
                    "Balance": CENTS, "Last checked": st.column_config.DateColumn(),
                    "Rate %": st.column_config.NumberColumn(format="%.2f")})
            new = changes(table, edited)
            if new:
                st.warning(f"You changed {count(sum(map(len, new.values())), 'number')}. Save to use "
                           f"{'it' if sum(map(len, new.values())) == 1 else 'them'} in your plan.", icon=":material/edit:")
            buttons = st.container(horizontal=True)
            if new and buttons.button("Try these without saving", help="Makes a what-if with these numbers. Your saved "
                                                                       "balances stay as they are."):
                try_out(db, rows, new)
            if new or age:
                label = "Save my changes" if new else "Nothing changed. Mark all as checked today"
                if buttons.button(label, type="primary" if new else "secondary"):
                    names = {i["id"]: i["name"] for i in rows}
                    said = ", ".join(f"{names[i]} {show_new(f)}" for i, f in new.items())
                    everything = changes(table.assign(Balance=None), edited)
                    with saving(db, f"Saved {said}." if new else "All balances are marked as checked today."):
                        db.update(new or {i: {"balance": f["balance"]} for i, f in everything.items() if "balance" in f},
                                  "Plan")
                    st.session_state["balances-version"] = version + 1
                    st.rerun()


def try_out(db, rows, new):
    """Put different balances in a new what-if and switch to it."""
    taken, name, n = {p["name"] for p in db.plans()}, "Different balances", 2
    while name in taken:
        name, n = f"Different balances {n}", n + 1
    with saving(db, f"Made a what-if called {name}. Your saved balances didn't change."):
        plan = db.add_plan(name)
        for item in rows:
            if item["id"] in new:
                db.save_item(item["name"], item["type"], item["settings"] | new[item["id"]], item["id"], plan)
    go_to(plan)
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
    due = {i: item for i, item in items.items() if Planner.due_on(item, date.today()) and
           not isinstance(item, Planner.Tax) and item.cost}
    if not due:
        return
    done = db.handled(date.today())
    seen = {i for i, item in due.items() if Accounts.happened(
        db, (1 if item.from_pay else -1) * item.cost, date.today())}
    with st.container(border=True):
        step_title(next(step), "What has already happened today?")
        st.caption("These are due today. Tick what your balances above already include, so it isn't counted twice. "
                   "The plan assumes the rest still happens today.")
        ticked = {i for i, item in due.items() if st.checkbox(
            f"{text(item.name)}: {money(item.cost)}",
            value=i in done | seen, key=f"due{i}")}
        if ticked != done:
            db.handle(ticked, date.today())
            changed()


# ---- Planning ----

WAYS = {"next_best_step": "Works down a list of priorities: bills, a cash cushion, any employer match, high-rate loans, "
                          "retirement savings, then the other loans. Best if you want to decide as you go.",
        "max_savings": "Finds the moves that leave you with the most by one date. Best for testing a purchase or a "
                       "deadline. The date you pick can change the answer."}


def make(db, plan, number):
    with st.container(border=True):
        step_title(number, "Make your plan")
        way = choose_way(db, plan)
        until = None if way == "next_best_step" else plan_through(db, plan)
        rules(db, plan, way)
        pressed = st.button("Make my plan", type="primary", icon=":material/play_arrow:")
        st.caption("This only works out what to do. It doesn't change your balances." + (
            " Today's latest plan is kept in History, so you can check later whether it was right."
            if plan is None else ""))
    if not pressed:
        return
    changed()
    try:
        with st.spinner("Finding the best plan. Long ones can take a minute."):
            until = until or Planner.look_ahead(Planner.build(db, plan)[1])
            result = Planner.solve(db, until, plan, keep=plan is None)
            result["cases"] = Planner.cases(db, result, plan)
    except RuntimeError as problem:
        st.error(str(problem))
        return
    st.session_state.setdefault("results", {})[plan] = result
    st.rerun()


def choose_way(db, plan):
    ways = sorted((n for n, f in vars(Optimizers).items() if inspect.isfunction(f)), key=lambda n: n != "next_best_step")
    saved = Planner.way(db, plan)
    way = st.segmented_control("How should it decide?", ways, default=saved, format_func=Planner.words, required=True,
                               key=f"way-{plan}")
    if about := WAYS.get(way) or inspect.getdoc(getattr(Optimizers, way)):
        st.caption(about)
    if way != saved:
        db.save_setting("way", way, plan)
        changed()
        st.rerun()
    return way


def rules(db, plan, way):
    """The choices that shape a plan, next to the button they affect."""
    if way == "next_best_step":
        old = db.setting("cushion", 1, plan), db.setting("line", 0.06, plan)
        left, right = st.columns(2)
        months = left.number_input("Cash cushion, in months of bills", 0.0, 24.0, float(old[0]), 0.5, format="%.1f",
                                   help="Cash to always keep, across all your accounts. It fills before any extra loan "
                                        "payment. Choose what counts under What's in your cushion.")
        line = right.number_input("Pay extra on loans at this rate or more, %", 0.0, 100.0, round(old[1] * 100, 4), 0.5,
                                  format="%.2f",
                                  help="These get extra money before retirement savings. Loans below it get only their "
                                       "regular payment until your savings are full. 6% is a common rule of thumb. Lower "
                                       "it to be debt-free sooner, or raise it to save sooner.")
        if (months, round(line / 100, 6)) != old:
            db.save_setting("cushion", months, plan)
            db.save_setting("line", round(line / 100, 6), plan)
            changed()
            st.rerun()
        items = Planner.build(db, plan)[1]
        left.caption(f"Your cushion is **{text(money(Planner.cushion(db, items, plan), 0))}** right now.")
        in_cushion(db, plan, items)
    accounts = {i["id"]: i["name"] for i in db.items() if i["type"] == "SavingsAccount"}
    old_main, old_days = Planner.main_account(db), db.setting("reserve_days", 14)
    shared = "Change this in your real plan. What-ifs follow it." if plan is not None else None
    place = st.expander("More options") if way == "next_best_step" else st.container()
    if way == "next_best_step":
        place.caption("These only decide where your cash sits, unless your cushion is very small.")
    left, right = place.columns(2)
    main = left.selectbox("Main account", list(accounts), index=list(accounts).index(old_main),
                          format_func=accounts.get, disabled=plan is not None,
                          help=shared or "The account your pay goes into and your bills are paid from. Pick any of "
                                         "your accounts.")
    days = right.number_input("Days of bills to keep in it", 0, 90, old_days, disabled=plan is not None,
                              help=shared or "Money for bills due this soon stays put. It doesn't count on paychecks "
                                             "that haven't arrived. Enter 0 to turn this off.")
    if (main, days) != (old_main, old_days):
        db.save_setting("main", main)
        db.save_setting("reserve_days", days)
        changed()
        st.rerun()


def in_cushion(db, plan, items):
    """Tick exactly what the cushion adds up."""
    parts, extra = Planner.cushion_parts(db, items, plan), float(db.setting("cushion_extra", 0, plan))
    with st.expander("What's in your cushion"):
        st.caption("Your cushion is the total of everything ticked, plus any extra. Unticking something only makes the "
                   "cushion smaller. Bills still get paid, and minimums are still kept.")
        ticked, columns = set(), st.columns(2)
        for column, kind, title in zip(columns, ("bill", "minimum"), ("Bills due in that time", "Account minimums")):
            column.markdown(f"**{title}**")
            group = [p for p in parts if p["kind"] == kind]
            for p in group:
                if column.checkbox(f"{text(p['name'])}: {text(money(p['amount'], 0))}", p["counts"],
                                   key=f"cushion {plan} {p['key']}"):
                    ticked.add(p["key"])
            if not group:
                column.caption("None")
        more = columns[1].number_input("Extra to keep, $", 0.0, None, extra, 100.0, format="%.2f", key=f"cushion {plan} extra",
                                       help="For anything else, such as a rainy day fund. It can sit in any of your "
                                            "accounts. To keep it in one account, set that account's minimum instead.")
    if ticked != {p["key"] for p in parts if p["counts"]} or more != extra:
        hidden = set(db.setting("cushion_skip", [], plan)) - {p["key"] for p in parts}  # not due in this time
        db.save_setting("cushion_skip", sorted(hidden | {p["key"] for p in parts} - ticked), plan)
        db.save_setting("cushion_extra", more, plan)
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
    moves = sorted((r for r in others if r["action"]), key=lambda r: (r["signed"] > 0, -r["amount"]))  # money in first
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
    if result["steps"]:
        ladder(result["steps"])
    if rest := [r for r in others if not r["action"]]:
        with st.expander(f"Nothing needed today for {count(len(rest), 'other item')}"):
            st.dataframe(pd.DataFrame(rest)[["item", "why"]].rename(columns={"item": "Item", "why": "Why, or what's next"}),
                         hide_index=True, width="stretch", height="content")
    if plan is None and (moves or result["from_pay"]):
        did_it(db, result, moves, next(step))
    coming_up(result)
    outlook(result)
    numbers_used(db, plan)


MARKS = {"done": ":primary[:material/check_circle:]", "now": ":primary[:material/arrow_circle_right:]",
         "later": ":gray[:material/circle:]", "you": ":orange[:material/error:]", "skip": ":gray[:material/remove:]"}


def ladder(steps):
    """Where you are in the list of priorities."""
    with st.container(border=True):
        now = next((s for s in steps if s["state"] == "now"), None)
        st.markdown(f"**You're on: {text(now['name'])}**" if now else "**Every step is done.** What's left is yours to use.")
        st.markdown("\n".join(["| | Step | After today's moves |", "|---|---|---|"] + [
            f"| {MARKS[s['state']]} | {'**' * (s is now)}{text(s['name'])}{'**' * (s is now)} | {text(s['detail'])} |"
            for s in steps]))
        st.caption("Extra money goes to the first step that isn't finished, then to the next.")


def did_it(db, result, moves, number):
    with st.container(border=True):
        step_title(number, "After you've moved the money, update your balances")
        st.write("CashFlow can't see what you do at your bank. Enter what you really did, so your next plan starts from "
                 "the right numbers. If you didn't do anything, leave this alone.")
        boxes = st.columns(2)
        actual = {r["id"]: (1 if r["signed"] > 0 else -1) * boxes[n % 2].number_input(
            text(f"{r['action']} {r['item']}, $"), min_value=0.0, value=r["amount"], step=1.0, format="%.2f",
            help="Change it if you moved a different amount. Enter 0 if you didn't do it.") for n, r in enumerate(moves)}
        if moves and not any(actual.values()) and not result["from_pay"]:
            st.caption("All zeros, so there is nothing to save.")
            return
        _, rows = Planner.after_doing(db, result, actual)
        if result["from_pay"]:
            st.caption(f"This includes {money(result['from_pay'])} of pay that arrives today.")
        st.markdown("\n".join(["| Your saved balances | Now | After |", "|---|---|---|"] + [
            f"| {text(r['item'])} | {money(r['now'])} | **{money(r['after'])}** |" for r in rows]))
        if st.button("Save these balances", type="primary"):
            with saving(db, "Saved. New balances: " + ", ".join(
                    f"{r['item']} {money(r['after'])}" for r in rows) + "."):
                Planner.record(db, result, actual)
            st.rerun()


def coming_up(result):
    """What the plan expects later, and when to come back."""
    st.header("What's coming next")
    later = result["schedule"]
    if not later:
        st.write(f"Nothing else until {Planner.short(result['until'])}.")
        return
    pay = next((r for r in later if r["income"]), None)
    back = pay or next((r for r in later if not r["sure"]), later[0])
    st.write(f"Make your next plan around **{Planner.short(back['date'])}**"
             + (f", when {text(pay['item'])} arrives" if pay else "") + ", or sooner if something changes. Until then, only "
             "today's steps matter. These are here so nothing surprises you.")
    table = pd.DataFrame([{"Date": r["date"], "What": f"{r['action']} {r['item']}", "Amount": abs(r["amount"]),
                           "How sure": "Scheduled" if r["sure"] else "May change"} for r in later])
    st.dataframe(table, hide_index=True, width="stretch", height="content" if len(table) <= 10 else 390,
                 column_config={"Date": st.column_config.DateColumn(format="MMM D, YYYY"), "Amount": CENTS})
    st.caption("**Scheduled** comes from the dates you entered. **May change** is what looks best right now, and each new "
               "plan decides it again. Moves between your own accounts aren't listed.")


def outlook(result):
    st.header(f"Where this gets you by {Planner.short(result['until'])}")
    a, b, c = st.columns(3)
    now, end = result["own"] - result["owe"], result["end_own"] - result["end_owe"]
    a.metric("Net worth", money(end, 0), money(end - now, 0), help="Everything you own minus everything you owe. The "
             "small number is the change from today.")
    b.metric("You owe", money(result["end_owe"], 0), money(result["end_owe"] - result["owe"], 0), delta_color="inverse")
    c.metric("Interest paid until then", money(result["interest"], 0))
    with st.expander("How your net worth is added up"):
        st.caption("Everything you own minus everything you owe, from the items on My money. Things you haven't added, "
                   "such as a house or a car, aren't counted.")
        lines = [f"| | Today | {Planner.short(result['until'])} |", "|---|---|---|"]
        lines += [f"| {text(r['item'])} | {money(r['today'])} | {money(r['later'])} |" for r in result["worth"]]
        lines += [f"| **Net worth** | **{money(now)}** | **{money(end)}** |"]
        st.markdown("\n".join(lines))
    if result["cases"]:
        st.subheader("If things go differently")
        lines = ["| | Net worth | Today's steps |", "|---|---|---|", f"| What you expect | {money(end, 0)} | |"]
        lines += [f"| {c['name']} | {money(c['net'], 0)} | " + (
            f"Different for {text(', '.join(c['different']))}" if c["different"] else "The same") + " |"
            for c in result["cases"]]
        st.markdown("\n".join(lines))
        st.caption("If today's steps stay the same, they don't depend on the guess. This table comes from a plugin.")


def numbers_used(db, plan):
    """Every number the plan started from, so nothing is a mystery."""
    st.header("What this plan is based on")
    changing = active(db, "adjust")
    for plugin in changing:
        st.write(f"**{plugin.label}** is on. What it changes: {plugin.affects}")
    if not changing:
        st.write("Only the numbers you saved. No plugin changed any of them.")
    with st.expander("Every number, and where it came from"):
        kinds = Planner.kinds()

        def show(n):
            kind = Planner.fields(kinds[n["type"]])[n["field"]][0]
            return f"{n['value']:.2%}" if kind is Rate else f"${n['value']:,.2f}" if kind is Money else f"{n['value']:g}"

        st.dataframe(pd.DataFrame([{"Item": n["item"], "Number": Planner.words(n["field"], kinds[n["type"]]), "Value": show(n),
                                    "Where it came from": n["source"], "Saved on": n["day"]} for n in Planner.sources(db, plan)]),
                     hide_index=True, width="stretch", column_config={"Saved on": st.column_config.DateColumn(format="MMM D, YYYY")})
        st.caption("To change one, press Edit on My money.")
