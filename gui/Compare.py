"""What-ifs, side by side."""
import altair as alt
import pandas as pd
import streamlit as st

from cashflow import Planner

from .common import (CENTS, COLORS, changed, database, go_to, money, new_what_if, plan_name,
                     plan_through, text)


def page():
    db = database()
    st.title("Compare plans")
    st.write("Try any change without touching your real plan: a purchase, a new job, a different "
             "goal, an emergency. Then see how the plans differ.")
    if st.button("New what-if", type="primary" if not db.plans() else "secondary", icon=":material/add:"):
        new_what_if(db)
    if not db.plans():
        return

    with st.container(border=True):
        for plan in db.plans():
            manage(db, plan)

    if Planner.main_account(db) is None:
        return
    with st.container(border=True):
        ids = [None, *(p["id"] for p in db.plans())]
        chosen = st.multiselect("Plans to compare", ids, default=ids[:5], max_selections=len(COLORS),
                                format_func=lambda i: plan_name(db, i))
        until = plan_through(db, None, "compare")
        pressed = st.button("Compare", type="primary", disabled=not chosen)
    if pressed:
        results, bar = {}, st.progress(0.0)
        for n, plan in enumerate(sorted(chosen, key=lambda i: i or 0)):
            name = plan_name(db, plan)
            bar.progress(n / len(chosen), f"Working out {name}")
            try:
                results[name] = Planner.solve(db, until, plan)
            except (RuntimeError, KeyError) as problem:
                st.error(f"{name} couldn't be worked out. Check that its items are complete. {problem}")
        bar.empty()
        st.session_state["comparison"] = results
    if results := st.session_state.get("comparison"):
        show(results)


def manage(db, plan):
    name, *buttons = st.columns([5, 2, 2, 2], vertical_alignment="center")
    count = sum(bool(i["status"]) for i in db.items(plan["id"], closed=True))
    name.markdown(f"**{text(plan['name'])}** · {count} change{'s' * (count != 1)}")
    if buttons[0].button("Open", key=f"open{plan['id']}", width="stretch"):
        go_to(plan["id"])
        st.session_state["go_page"] = "items"
        st.rerun()
    with buttons[1].popover("Make real", width="stretch"):
        st.write("Apply its changes to your real plan. The what-if is then removed.")
        if st.button("Apply to my real plan", key=f"real{plan['id']}"):
            db.make_real(plan["id"])
            leave(plan["id"])
    with buttons[2].popover("Delete", width="stretch"):
        st.write("This removes the what-if. Your real plan stays the same.")
        if st.button("Delete this what-if", key=f"delete{plan['id']}"):
            db.delete_plan(plan["id"])
            leave(plan["id"])


def leave(plan):
    if st.session_state.get("plan") == plan:
        go_to(None)
    changed()
    st.rerun()


def show(results):
    until = next(iter(results.values()))["until"]
    st.header(f"By {Planner.short(until)}")

    def when(r):
        return f"Short from {Planner.short(r['short'][0])}" if r["short"] else "Yes"

    rows = {
        "Net worth": lambda r: money(r["end_own"] - r["end_owe"], 0),
        "You own": lambda r: money(r["end_own"], 0),
        "You owe": lambda r: money(r["end_owe"], 0),
        "Interest paid": lambda r: money(r["interest"], 0),
        "Lowest cash": lambda r: f"{money(r['lowest'], 0)} on {Planner.short(r['lowest_day'])}",
        "Debt-free": lambda r: Planner.short(r["debt_free"]) if r["debt_free"] else "Not by then",
        "Enough money for everything": when,
    }
    lines = ["| | " + " | ".join(text(n) for n in results) + " |", "|---" * (len(results) + 1) + "|"]
    lines += [f"| {label} | " + " | ".join(f(r) for r in results.values()) + " |" for label, f in rows.items()]
    st.markdown("\n".join(lines))
    st.caption("Something you buy counts as money spent. What it is worth afterward isn't included.")

    points = pd.DataFrame([{"Date": pd.Timestamp(d), "Net worth": x, "Plan": name}
                           for name, r in results.items() for d, x in zip(r["days"], r["net"])])
    names = list(results)
    st.altair_chart(alt.Chart(points, title="Net worth").mark_line(strokeWidth=2).encode(
        x=alt.X("Date:T", title=None), y=alt.Y("Net worth:Q", title=None, axis=alt.Axis(format="$,.0f"),
                                              scale=alt.Scale(zero=False)),
        color=alt.Color("Plan:N", scale=alt.Scale(domain=names, range=COLORS[:len(names)]),
                        legend=alt.Legend(orient="top", title=None, labelLimit=300)),
        tooltip=["Plan", alt.Tooltip("Date:T"), alt.Tooltip("Net worth:Q", format="$,.0f")]))

    st.subheader("Where the money goes")
    which = st.segmented_control("Show", ["Today", f"Through {Planner.short(until)}"], default="Today",
                                 label_visibility="collapsed")
    if which == "Today":
        table = {name: {x["item"]: x["amount"] if x["action"] == "Keep in" else x["signed"]
                        for x in r["rows"]} for name, r in results.items()}
        st.caption("What each plan says to do today. Negative amounts come out. For your main account, "
                   "it is what to keep there.")
    else:
        table = {name: r["totals"] for name, r in results.items()}
        st.caption("Total paid or moved into each item. Negative amounts came from it, such as your pay.")
    frame = pd.DataFrame(table).fillna(0)
    st.dataframe(frame[(frame.abs() >= 1).any(axis=1)], width="stretch", height="content",
                 column_config={name: CENTS for name in results})
