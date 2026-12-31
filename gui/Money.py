"""Everything you earn, owe, pay, and save, and every way to enter it."""
import inspect
import io
from datetime import date

import streamlit as st

from cashflow import Planner, Workbook
from cashflow.Item import Brackets, Every, Item, Money, Rate, Secret
from cashflow.Plugin import active
from cashflow.TaxTables import TAX_TABLES, read_brackets

from . import BankData, Transfers
from .common import (count, current_plan, database, money, open_page, parts, saving, text, what_if_banner)

GROUPS = {"Accounts": "Where your cash is.", "Income and taxes": "What you're paid, and what is taken out.",
          "Bills and spending": "Credit cards, rent, subscriptions, groceries, travel, or one big purchase.",
          "Debts": "Loans for school, a car, a home, or anything else.", "Investments": "Money you're growing."}
PARTS = {"Items": "Everything in your real plan. Add one for each account, paycheck, bill, card, and loan, and as many of "
                  "each kind as you like.",
         "Excel file": "Add or change many items at once in a spreadsheet.",
         "Bank data": "Get balances and transactions from your bank instead of typing them."}


def named(kind):
    """The kind's label, as it reads in the middle of a sentence."""
    label = Planner.label(kind)
    return label[0].lower() + label[1:] if label != kind or label[1:].islower() else kind


def page():
    db, plan = database(), current_plan()
    st.title("My money")
    what_if_banner(db, plan)
    if plan is not None:  # files and banks only ever change your real plan
        return items_part(db, plan)
    chosen = parts("money", PARTS)
    if chosen == "Items":
        items_part(db, plan)
    elif chosen == "Excel file":
        excel(db)
    else:
        BankData.show(db, edit)


def excel(db):
    if db.items():
        st.markdown("**1. Get the file.** It has everything you've entered so far, with one sheet for each kind of item.")
    else:
        st.markdown("**1. Get the file.** It has one empty sheet for each kind of item. Or skip this if you already "
                    "have one.")
    st.download_button("Download the Excel file", Workbook.write(db.items()), "CashFlow items.xlsx",
                       icon=":material/download:")
    st.markdown("**2. Fill it in.** Use one row for each item. Point at a column title to see what it means.")
    st.markdown("**3. Load it back.** Rows with a name you already have update that item. New names are added. "
                "Items you leave out of the file aren't removed.")
    file = st.file_uploader("Your filled-in file", type="xlsx", key=f"file{st.session_state.get('loads', 0)}")
    if file and st.button("Load this file", type="primary"):
        try:
            with saving(db) as note:
                added, updated = Workbook.load(db, io.BytesIO(file.getvalue()))
                note["text"] = f"Loaded {file.name}: added {count(added, 'item')} and updated {updated}."
        except ValueError as problem:
            st.error(text(f"Nothing was changed. {problem}"))
        else:
            st.session_state["loads"] = st.session_state.get("loads", 0) + 1
            open_page("money", "Items")


def items_part(db, plan):
    items = db.items(plan, closed=True)
    if not items:
        st.info("Start with the checking account your pay goes into. Then add income, bills, and debts.")
    if gaps := [i for i in items if Planner.missing(i) and not i["closed"]]:
        st.warning(f"**{count(len(gaps), 'item needs', 'items need')} more information** and "
                   f"{'is' if len(gaps) == 1 else 'are'} left out of your plan until then: "
                   f"{text(', '.join(i['name'] for i in gaps))}. Press Edit on each one.")
    if plan is None:
        Transfers.button(db)
        Transfers.planned(db)
        suggestions(db)
    kinds = Planner.kinds()
    groups = sorted({c.group for c in kinds.values()},
                    key=lambda g: list(GROUPS).index(g) if g in GROUPS else len(GROUPS))
    main, numbers, built = Planner.main_account(db, plan), Planner.sources(db, plan), Planner.build(db, plan)[1]
    for group in groups:
        st.subheader(group)
        with st.container(horizontal=True, vertical_alignment="center"):
            st.caption(GROUPS.get(group, ""))
            for kind in (k for k, c in kinds.items() if c.group == group):
                if st.button(f"Add {named(kind)}", key=f"add{kind}", icon=":material/add:"):
                    edit(db, plan, kind, None)
        rows = [i for i in items if kinds[i["type"]].group == group]
        if group == "Accounts" and plan is None:
            pick_main(db, main)
        if rows:
            with st.container(border=True):
                for item in rows:
                    line(db, plan, item, item["id"] == main, origin(n for n in numbers if n["id"] == item["id"]), built)


def pick_main(db, main):
    accounts = {i["id"]: i["name"] for i in db.items() if i["type"] == "SavingsAccount"}
    if len(accounts) < 2:
        return
    chosen = st.selectbox("Main account: your pay goes in here, and your bills come out of here", list(accounts),
                          index=list(accounts).index(main), format_func=accounts.get, key=f"main-{main}")
    if chosen != main:
        with saving(db, f"{accounts[chosen]} is now your main account."):
            db.save_setting("main", chosen)
        st.rerun()


def suggestions(db):
    """Items that plugins offer to add or change."""
    ignored = db.setting("ignored", [])
    found = [s for p in active(db, "suggest") for s in p.suggest() if s["name"] not in ignored]
    if not found:
        return
    with st.expander(f"**{count(len(found), 'suggestion')} from your bank transactions**", expanded=True,
                     icon=":material/lightbulb:"):
        st.caption("Nothing is added until you press Add and then Save.")
        for s in found:
            value, every = s["settings"]["value"], s["settings"]["every"].lower()
            left, add, skip = st.columns([6, 2, 2], vertical_alignment="center")
            left.markdown(f"**{text(s['name'])}**: {money(value)} {every}  \n:gray[{text(s['why'])}]")
            if add.button("Change" if s.get("item_id") else "Add", key=f"add-{s['name']}", width="stretch"):
                item = s.get("item_id") and db.item(s["item_id"])
                if item:
                    item["settings"] |= {"value": value}
                edit(db, None, s["type"], item or None, s | {"source": "Transactions"})
            if skip.button("Ignore", key=f"skip-{s['name']}", width="stretch"):
                with saving(db, f"{s['name']} won't be suggested again."):
                    db.save_setting("ignored", [*ignored, s["name"]])
                st.rerun()


def origin(numbers):
    """Where an item's main numbers came from, such as "Balance and yearly rate: Your Excel file, Dec 29"."""
    groups = {}
    for n in numbers:
        if n["field"] in ("balance", "value", "rate"):
            where = n["source"] + (f", {Planner.short(n['day'])}" if n["day"] else "")
            groups.setdefault(where, []).append(Planner.words(n["field"], Planner.kinds()[n["type"]]))
    return [f"{' and '.join(names).capitalize()}: {where}" for where, names in groups.items()]


def line(db, plan, item, main, origins, built):
    s, name, detail, button = item["settings"], *st.columns([5, 6, 2], vertical_alignment="center")
    badges = [":primary-badge[Main account]"] if main else []
    if item["status"] and not item["closed"]:
        badges.append(f":orange-badge[{item['status'].capitalize()}]")
    if item["closed"]:
        badges.append(":gray-badge[Closed]" if plan is None else ":gray-badge[Left out]")
    gaps = Planner.missing(item)
    if gaps and not item["closed"]:
        badges.append(":red-badge[Needs info]")
    name.markdown(f"**{text(item['name'])}** {' '.join(badges)}")
    facts = []
    for field in ("balance", "value"):
        if s.get(field) is not None:
            facts.append(money(s[field]))
    if s.get("rate") and not s.get("in_full"):
        facts.append(f"{s['rate']:.2%}")
    if s.get("payment") and not s.get("in_full"):
        facts.append(f"{money(s['payment'])} due")
    if s.get("in_full") and s.get("statement") is not None:
        facts.append(f"{money(s['statement'])} on the statement")
    if "in_full" in s and s.get("first"):  # a card is due every month
        facts.append(("paid in full, " if s["in_full"] else "paid over time, ") + f"due on day {int(s['first'][8:])}")
    if s.get("every") and s.get("first"):
        facts.append(s["every"].lower() if s["every"] != "Once"
                     else f"on {Planner.short(date.fromisoformat(s['first']))}")
    if item["type"] == "Salary" and (income := built.get(item["id"])):
        taxes = [t for t in built.values() if isinstance(t, Planner.Tax) and t.salary is income]
        facts.append(f"before tax, about {money(income.cost - sum(t.usual for t in taxes))} arrives"
                     if taxes or income.tax else "after tax")
        if income.out_of is not None:
            facts.append(f"comes out of {income.out_of.name}")
    if s.get("table") or s.get("brackets"):
        facts.append(s.get("table") or s["brackets"])
        if tax := built.get(item["id"]):
            facts.append(f"about {money(tax.usual)} of {money(tax.salary.value)} "
                         f"({tax.usual / (tax.salary.value or 1):.1%})")
    if gaps:
        cls = Planner.kinds()[item["type"]]
        facts = [f"Needs {', '.join(Planner.words(g, cls) for g in gaps).lower()}"]
    detail.markdown(" · ".join(facts) + "".join(f"  \n:small[:gray[{text(x)}]]" for x in origins))
    if button.button("Edit", key=f"edit{item['id']}", width="stretch"):
        edit(db, plan, item["type"], item)


def edit(db, plan, kind, item, preset=None):
    """preset: a name and settings to start a new item with, and the outside account it matches."""
    title = f"Edit {text(item['name'])}" if item else f"New {named(kind)}"
    st.dialog(title, width="medium")(form)(db, plan, kind, item, preset or {})


def form(db, plan, kind, item, preset):
    cls = Planner.kinds()[kind]
    general, notes = Planner.about(cls)
    st.caption(general)
    if table := item and item["settings"].get("table"):
        with st.expander(f"See the rates in {table}"):
            steps, deduction, credit = TAX_TABLES[table]
            ends = [money(start, 0) for start, _ in steps[1:]] + ["and up"]
            st.markdown("\n".join([f"| Yearly income{', after the untaxed part' * bool(deduction)} | Rate |", "|---|---|"] + [
                f"| {money(start, 0)} {'to ' * (end != 'and up')}{end} | {rate * 100:g}% |" for (start, rate), end in zip(steps, ends)]))
            st.caption(f"The first {money(deduction, 0)} of yearly income isn't taxed. " * bool(deduction)
                       + f"{money(credit)} a year is taken off the tax. " * bool(credit) + "Built into the app.")
    with st.form("item", border=False):
        real = item is None or plan is None or item["plan_id"]
        name = st.text_input("Name", value=item["name"] if item else preset.get("name", ""), disabled=not real)
        source = item or preset
        everything = Planner.fields(cls)
        basic = [f for f, (k, d) in everything.items()
                 if Planner.required(f, d) or k is Every or f in cls.main]
        settings = {f: ask(db, plan, cls, f, source, notes) for f in basic}
        if others := [f for f in everything if f not in basic]:
            with st.expander("More options"):
                settings |= {f: ask(db, plan, cls, f, source, notes) for f in others}
        if st.form_submit_button("Save", type="primary"):
            try:
                if not name.strip():
                    raise ValueError("Give it a name.")
                read_brackets(settings.get("brackets"))
                with saving(db, f"Saved {name.strip()}" + (" in this what-if." if plan is not None else ".")):
                    given = preset.get("settings", {})  # numbers you left as they came
                    saved = db.save_item(name.strip(), kind, {f: settings[f] for f in everything},
                                         item and item["id"], plan, {f: preset["source"] for f in everything
                                                                     if f in given and given[f] == settings[f]})
                    if preset.get("account"):
                        db.link_account(preset["account"], saved)
            except ValueError as problem:
                st.error(text(str(problem)))
            else:
                st.rerun()
    if item:
        more(db, plan, item)


def more(db, plan, item):
    st.divider()
    if item["status"] == "changed" and st.button("Go back to the real one", help="Drops what this what-if changed."):
        with saving(db, f"{item['name']} matches your real plan again."):
            db.undo_change(plan, item["id"])
        st.rerun()
    if plan is None:
        st.caption("**Close** it if you don't have it anymore. Your plan stops using it, and all of its history stays. "
                   "You can bring it back.  \n**Delete** it only if you added it by mistake. That also erases its "
                   "history.")
    leave = "Leave out of this what-if" if plan is not None else "Close it and keep its history"
    if st.button("Bring back" if item["closed"] else leave):
        with saving(db, f"{item['name']} is {'back in' if item['closed'] else 'left out of'} "
                        f"{'this what-if' if plan is not None else 'your plan'}."
                        + " Its history is kept." * (plan is None and not item["closed"])):
            db.close_item(item["id"], not item["closed"], plan)
        st.rerun()
    if (plan is None or item["plan_id"]) and st.button(
            "Delete it and its history" if plan is None else "Delete"):
        with saving(db, f"Deleted {item['name']}."):
            db.delete_item(item["id"])
        st.rerun()


def ask(db, plan, cls, field, item, notes):
    """The right kind of box for one input. Returns a value the database can store."""
    kind, default = Planner.fields(cls)[field]
    value = None if default is inspect._empty else Planner.to_text(default)
    if field == "minimum":
        value = None  # make it a decision, not a default
    if item and item.get("settings", {}).get(field) is not None:
        value = item["settings"][field]
    label, help = Planner.words(field, cls) + ("" if Planner.required(field, default) else " (optional)"), notes.get(field)

    if kind is Rate:
        percent = st.number_input(f"{label}, %", value=None if value is None else float(value * 100),
                                  step=0.01, format="%.2f", help=help)
        return None if percent is None else round(percent / 100, 6)
    if kind is date:
        day = st.date_input(label, value=value and date.fromisoformat(value), help=help,
                            min_value=date(2000, 1, 1), max_value=date(2100, 1, 1))
        return day and day.isoformat()
    if kind is Every:
        names = list(Planner.REPEATS)
        return st.selectbox(Planner.words(field, cls), names, index=names.index(value or "Once"), help=help)
    if kind is TAX_TABLES or Planner.is_item(kind):
        options = {name: name for name in TAX_TABLES} if kind is TAX_TABLES else \
            {i["id"]: i["name"] for i in db.items(plan) if issubclass(c := Planner.kinds()[i["type"]], kind)
             and (kind is not Item or c.risky)}  # any Item means anything that is invested
        keys = [None, *options]
        if value is None and Planner.is_item(kind) and Planner.required(field, default) and options:
            value = keys[1]
        return st.selectbox(label, keys, index=keys.index(value) if value in keys else 0,
                            format_func=lambda k: options.get(k, "None"), help=help)
    if kind is Brackets or kind is str:
        return st.text_input(label, value=value or "", help=help).strip() or None
    if kind is Secret:
        return st.text_input(label, value="", type="password", help=help,
                             placeholder="Saved. Type to replace it" if value else "").strip() or None
    if kind is bool:
        return st.checkbox(Planner.words(field, cls), value=bool(value), help=help)
    if kind is int:
        return st.number_input(label, value=value, step=1, help=help)
    return st.number_input(f"{label}, $" if kind is Money else label,
                           value=None if value is None else float(value), step=1.0, format="%.2f", help=help)
