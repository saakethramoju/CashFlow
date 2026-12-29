"""CashFlow app. Run:  streamlit run app.py"""
import inspect
import sqlite3
from datetime import date

import pandas as pd
import streamlit as st
from dateutil.relativedelta import relativedelta

from cashflow import Optimizers, TAX_TABLES, Every, Money, Rate
from cashflow import Planner as planner
from cashflow.Database import Database
from cashflow.Planner import words

db = Database()
HORIZONS = {"1 month": relativedelta(months=1), "3 months": relativedelta(months=3),
            "1 year": relativedelta(years=1), "5 years": relativedelta(years=5),
            "10 years": relativedelta(years=10)}
REPEATS = {"Once": None, "Every week": {"days": 7}, "Every 2 weeks": {"days": 14},
           "Every month": {"months": 1}, "Every 3 months": {"months": 3},
           "Every 6 months": {"months": 6}, "Every year": {"years": 1}}
NAMES = {"SavingsAccount": "Checking or savings", "Loan": "Loan or card balance",
         "Expense": "Bill or purchase", "Salary": "Income", "RothIRA": "Roth IRA",
         "Employer401k": "401(k)", "Tax": "Tax on pay"}
CENTS = st.column_config.NumberColumn(format="dollar", step=0.01)


def main_account():
    accounts = {i["id"]: i for i in db.items()
                if i["type"] == "SavingsAccount"}
    chosen = db.setting("main")
    if chosen not in accounts and accounts:
        chosen = next(iter(accounts))
        db.save_setting("main", chosen)
    return chosen if accounts else None


# ---- Today ----

def today_page():
    st.title("Today")
    main, rows = main_account(), db.items()
    if main is None:
        st.info("Start on the **Items** page: add the checking account your pay goes into, then "
                "your income, bills, and loans. If you have a backup file, load it in **Settings**.")
        return
    account = next(r for r in rows if r["id"] == main)
    if gaps := planner.missing(account):
        st.info(f"Your main account, **{account['name']}**, still needs its {' and '.join(map(words, gaps)).lower()}. "
                "Fill that in on the **Items** page first. A minimum is the least you want left in "
                "the account after bills.")
        return

    held = [r for r in rows if "balance" in planner.fields(planner.kinds()[r["type"]])]
    numbers = st.expander("**1. Check your numbers**", expanded="result" not in st.session_state)
    numbers.caption("Type over anything that changed. Rates are yearly percentages.")
    _, made = planner.build(db)
    table = pd.DataFrame({
        "Item": [r["name"] for r in held],
        "Balance": [float(made[r["id"]].balance) if r["id"] in made and r["settings"].get("balance") is not None
                    else r["settings"].get("balance") for r in held],
        "Rate %": [None if r["settings"].get("rate") is None else r["settings"]["rate"] * 100 for r in held],
        "Last entered": [db.updated(r["id"], "balance") if r["settings"].get("balance") is not None
                         else None for r in held],
    }, index=[r["id"] for r in held]).astype({"Balance": float, "Rate %": float}).round({"Balance": 2})
    edited = numbers.data_editor(table, hide_index=True, width="stretch", height="content",
                                 disabled=["Item", "Last entered"],
                                 column_config={"Balance": CENTS,
                                                "Rate %": st.column_config.NumberColumn(format="%.2f", step=0.01),
                                                "Last entered": st.column_config.DateColumn()})

    due = {i: item for i, item in made.items() if planner.due_on(item, date.today())}
    ticked = set()
    if due:
        st.markdown("**2. Due today**")
        st.caption("Tick anything already included in the balances above, so it isn't counted twice. "
                   "Anything you leave unticked is assumed to happen today.")
        done = db.handled(date.today())
        for i, item in due.items():
            amount = getattr(item, "payment", getattr(item, "value", 0))
            if st.checkbox(f"{item.name}: \\${amount:,.2f}", value=i in done, key=f"due{i}"):
                ticked.add(i)

    choices = [*HORIZONS, "Until a date"]
    left, right = st.columns(2)
    saved = db.setting("horizon", "1 month")
    horizon = left.selectbox("Plan ahead", choices, index=choices.index(saved))
    until = date.today() + HORIZONS.get(horizon, relativedelta(months=1))
    if horizon == "Until a date":
        until = right.date_input("Date", date.today() + relativedelta(months=1),
                                 min_value=date.today() + relativedelta(days=1))

    if st.button("Optimize now", type="primary"):
        changes = {}
        for i, row in edited.iterrows():
            new = {}
            if pd.notna(row["Balance"]):
                new["balance"] = float(row["Balance"])
            if pd.notna(row["Rate %"]):
                new["rate"] = round(float(row["Rate %"]) / 100, 6)
            changes[i] = new
        db.update(changes)
        db.handle(ticked, date.today())
        db.save_setting("horizon", horizon)
        try:
            with st.spinner("Finding the best plan..."):
                st.session_state["result"] = solve(main_account(), until)
        except RuntimeError as problem:
            st.session_state.pop("result", None)
            st.error(str(problem))
            return
        st.rerun()

    if "result" in st.session_state:
        show_result(st.session_state["result"])


def solve(main, until):
    plan, items = planner.build(db)
    method = db.setting("method", "max_savings")
    plan.solve(method=getattr(Optimizers, method), show=False, until=until)
    rows = planner.advise(items, main, db.setting("reserve_days", 14))
    amounts = {r["id"]: r["signed"] for r in rows}
    held = [(isinstance(i, planner.Loan), i.balance + getattr(i, "roth_balance", 0))
            for i in items.values() if hasattr(i, "balance") and not getattr(i, "taken", None)]
    shortest = plan.short.argmax()
    first = next((d for d, s in zip(plan.dates, plan.short) if s > 1), None)
    paid_from_salary = (planner.Salary, planner.Tax, planner.Employer401k)
    return dict(
        day=date.today(), until=until, main=main, rows=rows,
        run=db.save_run(until.isoformat(), method, amounts),
        fixed=float(sum(i.flow[0] for i in items.values() if isinstance(i, paid_from_salary))),
        notes=[(i.name, text) for i in items.values() if (text := i.summary())],
        schedule=planner.schedule(items, main), warnings=planner.warnings(db, main),
        own=sum(b for loan, b in held if not loan), owe=sum(b for loan, b in held if loan),
        short=(first, float(plan.short[shortest])) if first else None)


def show_result(result):
    st.divider()
    st.subheader("Where to put your money today")
    if result["day"] != date.today():
        st.warning("This plan is from an earlier day. Optimize again.")
        return
    if result["short"]:
        day, most = result["short"]
        st.error(f"**Not enough money.** You would be short by up to \\${most:,.2f}, starting "
                 f"{planner.short(day)}.")
    a, b, c = st.columns(3)
    a.metric("You own", f"${result['own']:,.0f}")
    b.metric("You owe", f"${result['owe']:,.0f}")
    net = result["own"] - result["owe"]
    c.metric("Net worth", f"{'-' if net < 0 else ''}${abs(net):,.0f}")

    rows = sorted(result["rows"], key=lambda r: (r["action"] != "Keep", -r["amount"]))
    st.dataframe(pd.DataFrame(rows)[["item", "action", "amount", "why"]].rename(columns=str.capitalize),
                 hide_index=True, width="stretch", height="content", column_config={"Amount": CENTS})
    for name, text in result["notes"]:
        st.caption(f"**{name}:** {text}".replace("$", "\\$"))

    for text in result["warnings"]:
        st.warning(text.replace("$", "\\$"))

    moves = [r for r in rows if r["action"] not in ("Keep", "Nothing today")]
    if moves or result["fixed"]:
        with st.expander("Did it? Save what you actually did"):
            st.caption("This updates your balances. Change any amount that was different, "
                       "or set it to 0 if you skipped it.")
            actual = {r["id"]: (1 if r["signed"] > 0 else -1) * st.number_input(
                          f"{r['action']}: {r['item']}", min_value=0.0, value=r["amount"],
                          step=1.0, format="%.2f", key=f"did{result['run']}-{r['id']}") for r in moves}
            if st.button("Save what I did"):
                planner.record(db, result["run"], result["main"], result["fixed"], actual)
                del st.session_state["result"]
                st.toast("Saved. Your balances are updated.")
                st.rerun()

    if result["schedule"]:
        with st.expander(f"Planned after today, through {planner.short(result['until'])}"):
            st.caption("Positive amounts come in, negative amounts go out. These can change each "
                       "time you optimize, so only act on today's list.")
            st.dataframe(pd.DataFrame(result["schedule"]).rename(columns=str.capitalize), hide_index=True,
                         width="stretch", column_config={"Amount": CENTS})


# ---- Items ----

def ask(field, kind, value, required, key, help=None):
    """The right kind of box for one input. Returns a plain settings value."""
    label = words(field) + (" (required)" if required else "")
    if kind is Rate:
        percent = st.number_input(f"{label}, %", value=None if value is None else float(value * 100),
                                  step=0.01, format="%.2f", key=key, help=help)
        return None if percent is None else round(percent / 100, 6)
    if kind is date:
        day = st.date_input(label, value=value and date.fromisoformat(value), key=key, help=help,
                            min_value=date(2000, 1, 1), max_value=date(2100, 1, 1))
        return day and day.isoformat()
    if kind is Every:
        options = dict(REPEATS)
        if value not in options.values():
            options["Custom"] = value
        names = list(options)
        return options[st.selectbox(label, names, index=list(options.values()).index(value), key=key,
                                    help=help)]
    if kind is TAX_TABLES or planner.is_item(kind):
        options = ({name: name for name in TAX_TABLES} if kind is TAX_TABLES else
                   {i["id"]: i["name"] for i in db.items() if i["type"] == kind.__name__})
        keys = [None, *options]
        return st.selectbox(label, keys, index=keys.index(value) if value in keys else 0, key=key,
                            format_func=lambda k: options.get(k, "None"), help=help)
    if kind is int:
        return st.number_input(label, value=value, step=1, key=key, help=help)
    return st.number_input(f"{label}, $" if kind is Money else label,
                           value=None if value is None else float(value), step=1.0, format="%.2f",
                           key=key, help=help)


def explain(cls):
    """{field: explanation} and the general description, from the class docstring."""
    about, notes, last = [], {}, None
    for line in inspect.getdoc(cls).splitlines():
        field = line.split(":")[0]
        if ":" in line and field in planner.fields(cls):
            last, notes[field] = field, line.split(":", 1)[1].strip()
        elif last and line.startswith("    "):
            notes[last] += " " + line.strip()
        elif line:
            about.append(line.strip())
    return " ".join(about), notes


def items_page():
    st.title("Items")
    rows = db.items(closed=True)
    names = {i["id"]: i["name"] for i in rows}
    if rows:
        st.dataframe(pd.DataFrame([{
            "Item": i["name"], "Kind": NAMES.get(i["type"], i["type"]),
            "Balance or amount": i["settings"].get("balance", i["settings"].get("value")),
            "Rate %": None if i["settings"].get("rate") is None else i["settings"]["rate"] * 100,
            "Status": "Closed" if i["closed"] else
                      "Needs " + ", ".join(map(words, gaps)).lower() if (gaps := planner.missing(i)) else "Ready",
        } for i in rows]).astype({"Balance or amount": float, "Rate %": float}),
            hide_index=True, width="stretch", height="content",
            column_config={"Balance or amount": CENTS,
                           "Rate %": st.column_config.NumberColumn(format="%.2f")})

    chosen = st.selectbox("Add or edit", [None, *names], format_func=lambda i: names.get(i, "Add a new item"))
    item = next((i for i in rows if i["id"] == chosen), None)
    if item:
        kind = item["type"]
    else:
        kind = st.selectbox("Kind", planner.kinds(), format_func=lambda k: NAMES.get(k, k),
                            index=list(planner.kinds()).index("SavingsAccount"))
    cls = planner.kinds()[kind]
    about, notes = explain(cls)
    st.caption(about)

    with st.form(f"item-{chosen}-{kind}", clear_on_submit=not item):
        name = st.text_input("Name (required)", value=item["name"] if item else "")
        settings = {}
        for field, (type_, default) in planner.fields(cls).items():
            required = planner.required(field, default)
            value = planner.to_text(None if default is inspect._empty else default)
            if item:
                value = item["settings"].get(field, value)
            elif field == "minimum":
                value = None  # make it a decision, not a default
            settings[field] = ask(field, type_, value, required, f"{chosen}-{kind}-{field}", notes.get(field))
        if st.form_submit_button("Save", type="primary"):
            if not name.strip():
                st.error("Give it a name.")
            else:
                try:
                    db.save_item(name.strip(), kind, settings, chosen)
                except sqlite3.IntegrityError:
                    st.error(f"You already have an item named {name}.")
                else:
                    st.session_state.pop("result", None)
                    st.toast(f"Saved {name}.")
                    st.rerun()
    if item:
        if st.button("Reopen" if item["closed"] else "Close this item",
                     help="A closed item stays in your history but is left out of plans."):
            db.close_item(chosen, not item["closed"])
            st.session_state.pop("result", None)
            st.rerun()


# ---- Settings ----

def settings_page():
    st.title("Settings")
    accounts = {i["id"]: i["name"] for i in db.items() if i["type"] == "SavingsAccount"}
    if accounts:
        ids = list(accounts)
        main = st.selectbox("Main account, where your pay arrives and bills are paid from", ids,
                            index=ids.index(main_account()) if main_account() in ids else 0,
                            format_func=accounts.get)
        methods = [name for name, f in vars(Optimizers).items() if inspect.isfunction(f)]
        saved = db.setting("method", "max_savings")
        method = st.selectbox("Goal", methods, index=methods.index(saved) if saved in methods else 0,
                              format_func=words)
        days = st.number_input("Always keep enough in the main account for bills due in the next (days)",
                               min_value=0, max_value=60, value=db.setting("reserve_days", 14), step=1,
                               help="This doesn't count on paychecks that haven't arrived yet.")
        new = {"main": main, "method": method, "reserve_days": days}
        if any(db.setting(key) != value for key, value in new.items()):
            for key, value in new.items():
                db.save_setting(key, value)
            st.session_state.pop("result", None)

    st.subheader("Your data")
    st.write("Everything you enter is saved only in this file on your computer:")
    st.code(str(db.path), language=None)
    st.download_button("Download a backup", db.export(), f"cashflow-backup-{date.today()}.json",
                       "application/json")
    file = st.file_uploader("Load a backup", type="json")
    if file and st.checkbox("Replace everything currently saved") and st.button("Load it"):
        try:
            db.restore(file.getvalue().decode())
        except (ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as problem:
            st.error(f"That file couldn't be loaded, and nothing was changed. {problem}")
        else:
            st.session_state.pop("result", None)
            st.success("Loaded.")


st.set_page_config(page_title="CashFlow", page_icon=":material/savings:")
st.navigation([st.Page(today_page, title="Today", icon=":material/today:", default=True),
               st.Page(items_page, title="Items", icon=":material/list:"),
               st.Page(settings_page, title="Settings", icon=":material/settings:")]).run()
