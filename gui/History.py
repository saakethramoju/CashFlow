"""Everything you have saved over time."""
import altair as alt
import pandas as pd
import streamlit as st

from cashflow import Planner, Workbook

from .common import CENTS, COLORS, database


def line(frame, title, form, colors, points=True):
    data = frame.reset_index(names="Date").melt("Date", var_name="Line", value_name="Value").dropna()
    names = list(frame.columns)
    st.altair_chart(alt.Chart(data, title=title).mark_line(
        strokeWidth=2, point=alt.OverlayMarkDef(size=60) if points else False, interpolate="step-after").encode(
        x=alt.X("Date:T", title=None), y=alt.Y("Value:Q", title=None, axis=alt.Axis(format=form), scale=alt.Scale(zero=points)),
        color=alt.Color("Line:N", scale=alt.Scale(domain=names, range=colors),
                        legend=alt.Legend(orient="top", title=None) if len(names) > 1 else None),
        tooltip=["Line", alt.Tooltip("Date:T"), alt.Tooltip("Value:Q", format=form)]))


def page():
    db = database()
    st.title("History")
    st.write("Every number you save is kept with its date, so old values stay when you enter new ones. This "
             "shows your real plan, not what-ifs.")
    history = Planner.history(db)
    if not history:
        st.info("Your history starts when you add your first item.")
        return

    worth = pd.DataFrame.from_dict(Planner.worth_history(db), orient="index")
    if not worth.empty:
        worth.index = pd.to_datetime(worth.index)
        worth["Net worth"] = worth["You own"] - worth["You owe"]
        line(worth, "What you own and owe", "$,.0f", COLORS[:3])
        if len(worth) == 1:
            st.caption("There is one day so far. Lines appear as you update your balances.")

    st.subheader("One item over time")
    items = {}
    for h in history:
        if h["field"] in ("balance", "roth_balance", "value", "rate"):
            items.setdefault(h["item"], {}).setdefault(h["field"], []).append(h)
    if items:
        left, right = st.columns(2)
        name = left.selectbox("Item", items)
        field = right.selectbox("Show", items[name], format_func=Planner.words)
        series = pd.DataFrame(items[name][field])
        series = series.groupby(pd.to_datetime(series["time"]).dt.normalize())["value"].last()
        line(series.to_frame(f"{name}"), Planner.words(field), ".2%" if field == "rate" else "$,.2f",
             COLORS[:1])

    rates = [r["name"] for r in db.query("SELECT DISTINCT name FROM rates ORDER BY name")]
    if rates:
        st.subheader("Market rates")
        first = "Treasury 3 months" if "Treasury 3 months" in rates else rates[0]
        name = st.selectbox("Rate or index", rates, index=rates.index(first))
        frame = pd.DataFrame(db.query("SELECT date, value FROM rates WHERE name = ? ORDER BY date", name))
        frame = frame.set_index(pd.to_datetime(frame["date"]))[["value"]].rename(columns={"value": name})
        line(frame, name, ",.2f", COLORS[:1], points=False)

    runs = db.query("SELECT * FROM runs ORDER BY id DESC")
    names = {i["id"]: i["name"] for i in db.items(closed=True)}
    advice = [dict(plan=r["time"], through=r["until"], item=names[a["item_id"]], advised=a["amount"],
                   actual=a["actual"]) for r in runs
              for a in db.query("SELECT * FROM advice WHERE run_id = ?", r["id"])
              if a["item_id"] in names and (a["amount"] or a["actual"])]
    st.subheader("Past plans")
    if advice:
        st.caption("What each plan told you to do, and what you said you did. Negative amounts came out.")
        table = pd.DataFrame(advice).astype({"actual": float})
        table["plan"] = pd.to_datetime(table["plan"])
        st.dataframe(table.rename(columns=str.capitalize), hide_index=True, width="stretch", column_config={
            "Plan": st.column_config.DatetimeColumn("Optimized", format="MMM D, YYYY, h:mm a"),
            "Through": "Planned through", "Advised": CENTS, "Actual": CENTS})
    else:
        st.caption("Plans that told you to do something will be listed here.")

    st.download_button("Download all history (Excel)", Workbook.write_history(history, advice),
                       "CashFlow history.xlsx", icon=":material/download:")
