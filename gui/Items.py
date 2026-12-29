"""Everything you earn, owe, pay, and save."""
import inspect
from datetime import date

import streamlit as st

from cashflow import Planner
from cashflow.Item import Brackets, Every, Money, Rate, Secret
from cashflow.Plugin import active
from cashflow.TaxTables import TAX_TABLES, read_brackets

from .common import changed, current_plan, database, money, text, what_if_banner

ORDER = ["Accounts", "Income and taxes", "Bills and purchases", "Debts", "Investments"]


def named(kind):
    """The kind's label, as it reads in the middle of a sentence."""
    label = Planner.label(kind)
    return label[0].lower() + label[1:] if label != kind else kind


def page():
    db, plan = database(), current_plan()
    st.title("Items")
    what_if_banner(db, plan)
    items = db.items(plan, closed=True)
    if not items:
        st.info("Start with the account your pay goes into. Then add income, bills, and debts. To add "
                "many at once, use the Excel file in **Settings**.")

    if plan is None:
        suggestions(db)
    kinds = Planner.kinds()
    groups = sorted({c.group for c in kinds.values()},
                    key=lambda g: ORDER.index(g) if g in ORDER else len(ORDER))
    main = Planner.main_account(db, plan)
    for group in groups:
        with st.container(horizontal=True, vertical_alignment="bottom"):
            st.subheader(group)
            for kind in (k for k, c in kinds.items() if c.group == group):
                if st.button(f"Add {named(kind)}", key=f"add{kind}", icon=":material/add:"):
                    edit(db, plan, kind, None)
        rows = [i for i in items if kinds[i["type"]].group == group]
        if rows:
            with st.container(border=True):
                for item in rows:
                    line(db, plan, item, item["id"] == main)


def suggestions(db):
    """Items that plugins offer to add or change."""
    ignored = db.setting("ignored", [])
    found = [s for p in active(db, "suggest") for s in p.suggest() if s["name"] not in ignored]
    if not found:
        return
    with st.expander(f"**{len(found)} suggestion{'s' * (len(found) != 1)} from your transactions**", expanded=True,
                     icon=":material/lightbulb:"):
        for s in found:
            value, every = s["settings"]["value"], s["settings"]["every"].lower()
            left, add, skip = st.columns([6, 2, 2], vertical_alignment="center")
            left.markdown(f"**{text(s['name'])}**: {money(value)} {every}  \n:gray[{text(s['why'])}]")
            if add.button("Change" if s.get("item_id") else "Add", key=f"add-{s['name']}", width="stretch"):
                item = s.get("item_id") and db.item(s["item_id"])
                if item:
                    item["settings"] |= {"value": value}
                edit(db, None, s["type"], item or None, s)
            if skip.button("Ignore", key=f"skip-{s['name']}", width="stretch"):
                db.save_setting("ignored", [*ignored, s["name"]])
                st.rerun()


def line(db, plan, item, main):
    s, name, detail, button = item["settings"], *st.columns([5, 6, 2], vertical_alignment="center")
    badges = [":green-badge[Main account]"] if main else []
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
    if s.get("rate"):
        facts.append(f"{s['rate']:.2%}")
    if s.get("payment"):
        facts.append(f"{money(s['payment'])} due")
    if s.get("every") and s.get("first"):
        facts.append(s["every"].lower() if s["every"] != "Once"
                     else f"on {Planner.short(date.fromisoformat(s['first']))}")
    if s.get("table") or s.get("brackets"):
        facts.append(s.get("table") or s["brackets"])
    if gaps:
        facts = [f"Needs {', '.join(map(Planner.words, gaps)).lower()}"]
    detail.markdown(" · ".join(facts))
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
    with st.form("item", border=False):
        real = item is None or plan is None or item["plan_id"]
        name = st.text_input("Name", value=item["name"] if item else preset.get("name", ""), disabled=not real)
        source = item or preset
        everything = Planner.fields(cls)
        basic = [f for f, (k, d) in everything.items()
                 if Planner.required(f, d) or k is Every or f in ("rate", "table")]
        settings = {f: ask(db, plan, cls, f, source, notes) for f in basic}
        if others := [f for f in everything if f not in basic]:
            with st.expander("More options"):
                settings |= {f: ask(db, plan, cls, f, source, notes) for f in others}
        if st.form_submit_button("Save", type="primary"):
            try:
                if not name.strip():
                    raise ValueError("Give it a name.")
                read_brackets(settings.get("brackets"))
                saved = db.save_item(name.strip(), kind, {f: settings[f] for f in everything},
                                     item and item["id"], plan)
                if preset.get("account"):
                    db.link_account(preset["account"], saved)
            except ValueError as problem:
                st.error(text(str(problem)))
            else:
                changed()
                st.rerun()
    if item:
        more(db, plan, item)


def more(db, plan, item):
    if item["status"] == "changed" and st.button("Undo changes, use the real one"):
        db.undo_change(plan, item["id"])
        changed()
        st.rerun()
    leave = "Leave out of this what-if" if plan is not None else "Close this item"
    if st.button("Bring back" if item["closed"] else leave,
                 help=None if plan is not None else "It stays in your history but is left out of plans."):
        db.close_item(item["id"], not item["closed"], plan)
        changed()
        st.rerun()
    if plan is None or item["plan_id"]:
        with st.popover("Delete"):
            st.write("This removes the item and all of its history. It can't be undone."
                     + (" To keep the history, close it instead." if plan is None else ""))
            if st.button("Delete for good"):
                db.delete_item(item["id"])
                changed()
                st.rerun()


def ask(db, plan, cls, field, item, notes):
    """The right kind of box for one input. Returns a value the database can store."""
    kind, default = Planner.fields(cls)[field]
    value = None if default is inspect._empty else Planner.to_text(default)
    if field == "minimum":
        value = None  # make it a decision, not a default
    if item and item.get("settings", {}).get(field) is not None:
        value = item["settings"][field]
    label, help = Planner.words(field) + ("" if Planner.required(field, default) else " (optional)"), notes.get(field)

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
        return st.selectbox(Planner.words(field), names, index=names.index(value or "Once"), help=help)
    if kind is TAX_TABLES or Planner.is_item(kind):
        options = {name: name for name in TAX_TABLES} if kind is TAX_TABLES else \
            {i["id"]: i["name"] for i in db.items(plan) if i["type"] == kind.__name__}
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
        return st.checkbox(Planner.words(field), value=bool(value), help=help)
    if kind is int:
        return st.number_input(label, value=value, step=1, help=help)
    return st.number_input(f"{label}, $" if kind is Money else label,
                           value=None if value is None else float(value), step=1.0, format="%.2f", help=help)
