"""What could happen to your money, and to the numbers you follow."""
import altair as alt
import pandas as pd
import streamlit as st

from cashflow import Forecast, Planner
from cashflow.Plugin import active

from .common import (CENTS, chart_colors, current_plan, database, money, open_page, parts, plan_through, text,
                     what_if_banner)

PARTS = {"My net worth": "How much you could end up with, from a bad outcome to a good one.",
         "Rates and markets": "Where interest rates, markets, or your own numbers could go next.",
         "Were past plans right?": "What earlier plans expected, next to what really happened."}


def page():
    db, plan = database(), current_plan()
    st.title("Forecast")
    st.write("Educated guesses about the future. Nothing here changes your plan or gets saved.")
    plugin, = active(db, "predict")
    chosen = parts("forecast", PARTS)
    if chosen == "Rates and markets":
        one_number(plugin)
    elif chosen == "Were past plans right?":
        looking_back(db)
    elif Planner.main_account(db, plan) is None:
        st.info("Add your items first.")
        if st.button("Add your items", type="primary"):
            open_page("money", "Items")
    else:
        what_if_banner(db, plan)
        your_money(db, plan, plugin)


def your_money(db, plan, plugin):
    with st.container(border=True):
        until = plan_through(db, plan, "forecast", "How far ahead?")
        pressed = st.button("Show my range", type="primary", key="predict-money")
        st.caption("This plays out your plan 2,000 times, with different luck each time.")
    kept = st.session_state.setdefault("results", {})
    if pressed:
        try:
            with st.spinner("Working out your plan, then 2,000 ways it could go"):
                result = Planner.solve(db, until, plan)
                kept["forecast", plan] = (result, *plugin.outcomes(result))
        except (RuntimeError, KeyError) as problem:
            st.error(f"This couldn't be worked out. {problem}")
            return
    if ("forecast", plan) not in kept:
        return
    result, bands, real, spending = kept["forecast", plan]
    a, b, c = st.columns(3)
    a.metric("If things go badly", money(bands[0.1][-1], 0), help="1 in 10 outcomes end below this.")
    b.metric(f"Middle, by {Planner.short(result['until'])}", money(bands[0.5][-1], 0))
    c.metric("If things go well", money(bands[0.9][-1], 0), help="1 in 10 outcomes end above this.")
    frame = pd.DataFrame({"Date": pd.to_datetime(result["days"]), "low": bands[0.1], "high": bands[0.9],
                          "Net worth": bands[0.5]})
    band(frame, "$,.0f", "Shaded: 8 in 10 outcomes")

    notes = []
    if result["risky"]:
        notes.append("Investment ups and downs come from " + (
            "the US stock market since 1926." if real else "a typical year. For real ones, turn on **US stock "
            "market history** in Plugins.") + " The average is the return you entered.")
    notes.append("Spending ups and downs come from your transactions." if spending else
                 "It doesn't include surprises in your spending, because it has no transactions to learn from.")
    st.caption(" ".join(notes) + " Job changes and big surprises aren't included. Use a what-if for those.")


def one_number(plugin):
    series = plugin.series()
    if not series:
        st.info("There's nothing to predict yet, because this needs about 2 years of history. **US Treasury rates** "
                "and **US stock market history** bring their own. Your balances and spending join as they build up.")
        if st.button("Go to Plugins", type="primary"):
            open_page("plugins")
        return
    first = "Treasury 3 months"
    left, right = st.columns([3, 1], vertical_alignment="bottom")
    name = left.selectbox("Which number?", list(series), index=list(series).index(first) if first in series else 0)
    months = right.number_input("Months ahead", 1, 24, 12)
    st.caption(f"**This data comes from:** {plugin.origin(name)}")
    values, start, unit = series[name]
    key = ("number", name, months, len(values), plugin.neural_network, plugin.chronos)
    kept = st.session_state.setdefault("predictions", {})
    form = {"%": ".2f", "$": "$,.0f", "": ",.2f"}[unit]
    month = pd.Timestamp(start // 12, start % 12 + 1, 1)
    pressed = st.button("Predict it", type="primary", key="predict-number")
    st.caption("Several methods try to predict parts of the past they haven't seen. The best one makes the prediction, "
               "but only if it beats assuming nothing changes. This takes up to a minute.")
    if pressed:
        try:
            with st.spinner("Testing each method on the past"):
                kept[key] = plugin.predict(name, months)
        except ValueError as problem:
            st.error(str(problem))
    if key not in kept:
        so_far = pd.DataFrame({"Date": pd.date_range(month, periods=len(values), freq="MS"), "Net worth": values}).tail(120)
        st.altair_chart(alt.Chart(so_far, title="So far").mark_line(strokeWidth=2, color=chart_colors()[0]).encode(
            x=alt.X("Date:T", title=None), y=alt.Y("Net worth:Q", title=None, axis=alt.Axis(format=form),
                                                  scale=alt.Scale(zero=False)),
            tooltip=[alt.Tooltip("Date:T"), alt.Tooltip("Net worth:Q", title="Value", format=form)]))
        return
    r = kept[key]

    def show(x):
        return f"{x:.2f}%" if unit == "%" else money(x, 0) if unit == "$" else f"{x:,.2f}"

    st.markdown(f"**In {r['months']} month{'s' * (r['months'] != 1)}: about {show(r['middle'][-1])}, likely "
                f"between {show(r['low'][-1])} and {show(r['high'][-1])}.**")
    st.write("No method reliably beat assuming that nothing changes, so that is the prediction. The range is what "
             "matters here." if r["best"] == Forecast.STEADY else
             f"From **{r['best'].lower() if r['best'] == 'Average change' else r['best']}**, which came closest to "
             f"what really happened in {r['tests']} tests on the past.")
    dates = pd.date_range(month, periods=len(values) + r["months"], freq="MS")
    past = pd.DataFrame({"Date": dates[:len(values)], "Net worth": values}).tail(60)
    future = pd.DataFrame({"Date": dates[len(values) - 1:], "Net worth": [values[-1], *r["middle"]],
                           "low": [values[-1], *r["low"]], "high": [values[-1], *r["high"]]})
    band(future, form, "Shaded: wide enough for 8 in 10 of its past misses", past)

    with st.expander("How each method did"):
        st.caption("How much closer each one came than assuming no change, over the same past months. Below zero is worse. "
                   "The Guide explains each one, under Plugins.")
        table = pd.DataFrame({"Method": list(r["scores"]), "Closer by": [round(s * 100, 1) for s in r["scores"].values()]})
        st.dataframe(table.sort_values("Closer by", ascending=False), hide_index=True, width="stretch",
                     column_config={"Closer by": st.column_config.NumberColumn(format="%.1f%%")})
        for method, problem in r["failed"].items():
            st.caption(text(f"{method} didn't run: {problem[:200]}"))


def band(future, form, note, past=None):
    axis = alt.Y("Net worth:Q", title=None, axis=alt.Axis(format=form), scale=alt.Scale(zero=False))
    base = alt.Chart(future).encode(x=alt.X("Date:T", title=None))
    chart = base.mark_area(opacity=0.18, color=chart_colors()[0]).encode(
        y=alt.Y("low:Q", title=None, axis=alt.Axis(format=form), scale=alt.Scale(zero=False)), y2="high:Q")
    chart += base.mark_line(strokeWidth=2, color=chart_colors()[0], strokeDash=[5, 4] if past is not None else [1, 0]).encode(
        y=axis, tooltip=[alt.Tooltip("Date:T"), alt.Tooltip("low:Q", title="Low", format=form),
                         alt.Tooltip("Net worth:Q", title="Middle", format=form),
                         alt.Tooltip("high:Q", title="High", format=form)])
    if past is not None:
        chart += alt.Chart(past).mark_line(strokeWidth=2, color=chart_colors()[0]).encode(
            x="Date:T", y=axis, tooltip=[alt.Tooltip("Date:T"), alt.Tooltip("Net worth:Q", title="Actual", format=form)])
    st.altair_chart(chart)
    st.caption(note)


def looking_back(db):
    rows = Planner.past_forecasts(db)
    if not rows:
        st.info("Nothing to compare yet. Each plan you make remembers the net worth it expected. This fills in once "
                "you save new balances at least a week after making a plan.")
        return
    frame = pd.DataFrame(rows[::-1])
    frame["difference"] = frame["actual"] - frame["expected"]
    st.dataframe(frame.rename(columns={"planned": "Planned on", "by": "Compared on"}).rename(columns=str.capitalize),
                 hide_index=True, width="stretch", column_order=["Planned on", "Compared on", "Expected", "Actual", "Difference"],
                 column_config={c: CENTS for c in ("Expected", "Actual", "Difference")})
