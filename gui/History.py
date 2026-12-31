"""What you saved: over time, entry by entry, and plan by plan."""
from datetime import date, datetime

import altair as alt
import pandas as pd
import streamlit as st

from cashflow import Accounts, Planner, Workbook
from cashflow.Item import Rate

from .common import CENTS, chart_colors, count, database, money, open_page, parts, saving

PARTS = {"Over time": "How your net worth and each item have changed.",
         "Every saved number": "Every number you've saved, newest first. Fix or delete anything that's wrong.",
         "Past plans": "What each plan told you to do, and what you said you did.",
         "Transactions": "Every purchase, payment, and deposit from the bank files or connections you brought in."}


def page():
    db = database()
    st.title("History")
    st.write("A record of your real plan. What-ifs are never saved here.")
    history, bank = Planner.history(db), Accounts.transactions(db)
    if not history and not bank:
        st.info("Your history starts when you save your first item.")
        if st.button("Add your items", type="primary"):
            open_page("money", "Items")
        return
    advice = past_advice(db)
    chosen = parts("history", PARTS)
    if chosen == "Over time":
        over_time(db, history)
    elif chosen == "Every saved number":
        entries(db, history)
    elif chosen == "Past plans":
        plans(db, advice)
    else:
        transactions(bank)
    st.divider()
    st.download_button("Download all of this as an Excel file", Workbook.write_history(history, advice, bank),
                       "CashFlow history.xlsx", icon=":material/download:")


def transactions(rows):
    if not rows:
        st.info("Nothing here yet. Load a bank file or connect a bank first.")
        if st.button("Open Bank data"):
            open_page("money", "Bank data")
        return
    left, middle, right = st.columns(3)
    account = left.selectbox("Account", [None, *sorted({r["account"] for r in rows})], format_func=lambda x: x or "All accounts")
    month = middle.selectbox("Month", [None, *sorted({r["date"].replace(day=1) for r in rows}, reverse=True)],
                             format_func=lambda x: f"{x:%B %Y}" if x else "All months")
    category = right.selectbox("Category", [None, *sorted({r["category"] or "No category" for r in rows})],
                               format_func=lambda x: x or "All categories")
    words = st.text_input("Description has", placeholder="Such as a store's name").strip().lower()
    rows = [r for r in rows[::-1] if words in r["name"].lower() and account in (None, r["account"]) and month in (None, r["date"].replace(day=1))
            and category in (None, r["category"] or "No category")]
    out, into = (sum(r["amount"] for r in rows if r["amount"] * sign > 0) for sign in (-1, 1))
    st.markdown(f"**{count(len(rows), 'transaction')}**: {money(-out)} out, {money(into)} in")
    if rows:
        st.dataframe(pd.DataFrame({"Date": [r["date"] for r in rows], "Account": [r["account"] for r in rows],
                                   "Description": [r["name"] for r in rows],
                                   "Category": [r["category"] or "" for r in rows], "Amount": [r["amount"] for r in rows]}),
                     hide_index=True, width="stretch", column_config={"Amount": CENTS})
    st.caption("Spending is below zero. On a card, amounts above zero are your payments and refunds. Press a column's name "
               "to sort. To remove an account's transactions, press its trash button on My money, under Bank data.")


def line(frame, title, form, colors, points=True):
    data = frame.reset_index(names="Date").melt("Date", var_name="Line", value_name="Value").dropna()
    names = list(frame.columns)
    st.altair_chart(alt.Chart(data, title=title).mark_line(
        strokeWidth=2, point=alt.OverlayMarkDef(size=60) if points else False, interpolate="step-after").encode(
        x=alt.X("Date:T", title=None), y=alt.Y("Value:Q", title=None, axis=alt.Axis(format=form), scale=alt.Scale(zero=points)),
        color=alt.Color("Line:N", scale=alt.Scale(domain=names, range=colors),
                        legend=alt.Legend(orient="top", title=None) if len(names) > 1 else None),
        tooltip=["Line", alt.Tooltip("Date:T"), alt.Tooltip("Value:Q", format=form)]))


def over_time(db, history):
    worth = pd.DataFrame.from_dict(Planner.worth_history(db), orient="index")
    if not worth.empty:
        worth.index = pd.to_datetime(worth.index)
        worth["Net worth"] = worth["You own"] - worth["You owe"]
        if len(worth) == 1:
            row = worth.iloc[-1]
            for column, name in zip(st.columns(3), ("Net worth", "You own", "You owe")):
                column.metric(name, money(row[name], 0))
            st.caption("This is your first day. It becomes a chart once you save balances on another day.")
        else:
            line(worth, "What you own and owe", "$,.0f", chart_colors()[:3])
    items = {}
    for h in history:
        if h["field"] in ("balance", "roth_balance", "value", "rate"):
            items.setdefault(h["item"], {}).setdefault(h["field"], []).append(h)
    if items:
        st.subheader("One item")
        left, right = st.columns(2)
        name = left.selectbox("Item", items)
        field = right.selectbox("Show its", items[name], format_func=Planner.words)
        series = pd.DataFrame(items[name][field])
        series = series.groupby(pd.to_datetime(series["time"]).dt.normalize())["value"].last()
        line(series.to_frame(f"{name}"), Planner.words(field), ".2%" if field == "rate" else "$,.2f",
             chart_colors()[:1])


def entries(db, history):
    shares = {(i["id"], f) for i in db.items(closed=True)
              for f, (kind, _) in Planner.fields(Planner.kinds()[i["type"]]).items() if kind is Rate}

    def percent(h):
        return (h["id"], h["field"]) in shares

    st.markdown("- **To fix a number,** double-click its value or date, type the right one, then press Save.\n"
                "- **To remove an entry,** tick Delete, then press Save.\n"
                "- Your plan uses the entries marked **In use**, so fixing one of those also fixes your plan.")
    history = [h for h in history if h["field"] != "closed"]
    names = list(dict.fromkeys(h["item"] for h in history))
    name = st.selectbox("Show", [None, *sorted(names)], format_func=lambda n: n or "All items")
    latest = {(h["id"], h["field"]): h["entry"] for h in history}
    rows = [h for h in history[::-1] if name in (None, h["item"])]
    table = pd.DataFrame({
        "Saved on": [datetime.fromisoformat(h["time"]) for h in rows], "Item": [h["item"] for h in rows],
        "Number": [Planner.words(h["field"]) + (", %" if percent(h) else "") for h in rows],
        "Value": [round(h["value"] * (100 if percent(h) else 1), 4) for h in rows],
        "In use": [latest[h["id"], h["field"]] == h["entry"] for h in rows], "Delete": False,
        "Where it came from": [Planner.source_words(h["source"]) for h in rows]},
        index=[h["entry"] for h in rows])
    version = st.session_state.get("entries-version", 0)
    edited = st.data_editor(
        table, hide_index=True, width="stretch", height=min(38 + 35 * len(rows), 560),
        key=f"entries-{name}-{version}", disabled=["Item", "Number", "Where it came from", "In use"],
        column_config={"Saved on": st.column_config.DatetimeColumn(format="M/D/YY, h:mm a", max_value=datetime.now()),
                       "Value": st.column_config.NumberColumn(format="localized", required=True)})
    fixes = {}
    for h in rows:
        old, new = table.loc[h["entry"]], edited.loc[h["entry"]]
        if new["Delete"]:
            fixes[h["entry"]] = None
        elif old["Value"] != new["Value"] or old["Saved on"] != new["Saved on"]:
            fixes[h["entry"]] = {"value": float(new["Value"]) / (100 if percent(h) else 1), "source": "History"} if \
                old["Value"] != new["Value"] else {}
            if old["Saved on"] != new["Saved on"] and pd.notna(new["Saved on"]):
                fixes[h["entry"]]["time"] = new["Saved on"].isoformat(timespec="seconds")
    if fixes and st.button(f"Save {count(len(fixes), 'fix', 'fixes')}", type="primary"):
        deleted = sum(fix is None for fix in fixes.values())
        said = [f"corrected {count(len(fixes) - deleted, 'entry', 'entries')}"] * (len(fixes) > deleted) + \
            [f"deleted {count(deleted, 'entry', 'entries')}"] * bool(deleted)
        try:
            with saving(db, f"{' and '.join(said).capitalize()}. Your items now use the latest ones."):
                db.fix_history(fixes)
        except ValueError as problem:
            st.error(str(problem))
        else:
            st.session_state["entries-version"] = version + 1
            st.rerun()


def past_advice(db):
    names = {i["id"]: i["name"] for i in db.items(closed=True)}
    return [dict(run=r["id"], plan=r["time"], through=r["until"], item=names[a["item_id"]], advised=a["amount"],
                 actual=a["actual"]) for r in db.query("SELECT * FROM runs ORDER BY id DESC")
            for a in db.query("SELECT * FROM advice WHERE run_id = ?", r["id"])
            if a["item_id"] in names and (a["amount"] or a["actual"])]


def plans(db, advice):
    runs = db.query("SELECT * FROM runs ORDER BY id DESC")
    if not runs:
        st.info("Nothing yet. Each day's latest plan is kept here.")
        if st.button("Make a plan", type="primary"):
            open_page("plan")
        return
    st.write("The latest plan from each day is kept, plus any plan you acted on.")
    for run in runs[:60]:
        when, rows = datetime.fromisoformat(run["time"]), [a for a in advice if a["run"] == run["id"]]
        acted = any(a["actual"] is not None for a in rows)
        with st.expander(f"**{Planner.short(when.date())}** at {when:%I:%M %p}".replace(" 0", " ") +
                         f", looking ahead to {Planner.short(date.fromisoformat(run['until']))}" +
                         (" :primary-badge[You saved what you did]" if acted else "")):
            if rows:
                table = pd.DataFrame(rows)[["item", "advised", "actual"]].astype({"actual": float})
                st.dataframe(table.rename(columns={"item": "Item", "advised": "It said", "actual": "You did"}),
                             hide_index=True, width="stretch", column_config={"It said": CENTS, "You did": CENTS})
                st.caption("Amounts above zero went into the item, and amounts below zero came out." +
                           ("" if acted else " \"You did\" is empty because you haven't pressed Save and update my balances."))
            else:
                st.write("It said there was nothing to do that day.")
            if st.button("Delete this plan", key=f"delete-run-{run['id']}", help="Your balances don't change."):
                with saving(db, "Deleted that plan. Your balances didn't change."):
                    db.delete_run(run["id"])
                st.rerun()
