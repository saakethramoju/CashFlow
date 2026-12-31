"""Create what-ifs, and see them side by side."""
import altair as alt
import pandas as pd
import streamlit as st

from cashflow import Planner
from cashflow.Database import PLAN_SETTINGS

from .common import (CENTS, chart_colors, database, go_to, money, open_page, plan_name, plan_through,
                     saving, text)


def page():
    db = database()
    st.title("What-ifs")
    st.write("Try any change safely, such as a purchase, a new job, or an emergency, and see how it would turn out. A "
             "what-if is a copy of your plan. Changing it never touches your real one.")
    if Planner.main_account(db) is None:
        st.info("Add your real items first, so there is something to copy.")
        if st.button("Add your items", type="primary"):
            open_page("money", "Items")
        return
    st.subheader("Your what-ifs")
    if db.plans():
        with st.container(border=True):
            for plan in db.plans():
                manage(db, plan)
    if st.button("New what-if", type="primary" if not db.plans() else "secondary", icon=":material/add:"):
        new_what_if(db)
    if not db.plans():
        return

    st.subheader("Compare them")
    with st.container(border=True):
        ids = [None, *(p["id"] for p in db.plans())]
        chosen = st.multiselect("Which ones?", ids, default=ids[:5], max_selections=8,
                                format_func=lambda i: plan_name(db, i))
        until = plan_through(db, None, "compare", "How far ahead?")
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
    name, *buttons = st.columns([4, 2, 3, 2], vertical_alignment="center")
    different = [i["name"] for i in db.items(plan["id"], closed=True) if i["status"]]
    if any(db.setting(key, plan=plan["id"]) != db.setting(key) for key in PLAN_SETTINGS if key != "horizon"):
        different.append("how it plans")
    name.markdown(f"**{text(plan['name'])}**  \n:gray[" + (
        f"Changes {text(', '.join(different[:4]))}{' and more' * (len(different) > 4)}" if different else
        "Same as your real plan so far") + "]")
    if buttons[0].button("Change it", key=f"open{plan['id']}", width="stretch",
                         help="Opens it on My money, where you can add, edit, or leave out items."):
        go_to(plan["id"])
        open_page("money")
    with buttons[1].popover("Use it for real", width="stretch"):
        st.write("This puts its changes in your real plan and removes the what-if.")
        if st.button("Change my real plan", key=f"real{plan['id']}"):
            with saving(db, f"Your real plan now includes the changes from {plan['name']}."):
                db.make_real(plan["id"])
            leave(plan["id"])
    if buttons[2].button("Delete", key=f"delete{plan['id']}", width="stretch"):
        with saving(db, f"Deleted the what-if {plan['name']}. Your real plan didn't change."):
            db.delete_plan(plan["id"])
        leave(plan["id"])


def leave(plan):
    if st.session_state.get("plan") == plan:
        go_to(None)
    st.rerun()


@st.dialog("New what-if")
def new_what_if(db):
    st.write("It starts as a copy. Then you change whatever you like. Anything you don't change keeps following "
             "your real numbers.")
    with st.form("new-what-if", border=False):
        name = st.text_input("Name", placeholder="Such as: move to a bigger apartment")
        options = {None: "My real plan"} | {p["id"]: p["name"] for p in db.plans()}
        like = st.selectbox("Copy from", options, format_func=options.get)
        if st.form_submit_button("Create it", type="primary"):
            try:
                if not name.strip():
                    raise ValueError("Give it a name.")
                with saving(db, f"Created {name.strip()}. Now change anything you like below."):
                    go_to(db.add_plan(name.strip(), like))
            except ValueError as problem:
                st.error(str(problem))
            else:
                open_page("money")


def difference(points, names):
    """How far each plan is ahead of or behind the first one. Close plans hide each other in the chart above."""
    first, *others = names
    gaps = points.pivot(index="Date", columns="Plan", values="Net worth").interpolate("index")
    gaps = gaps[others].sub(gaps[first], axis=0)
    st.write(" ".join(f"**{text(n)}** ends {money(abs(gaps[n].iloc[-1]))} "
                      f"{'ahead of' if gaps[n].iloc[-1] >= 0 else 'behind'} **{text(first)}**." for n in others)
             + " The lines above can sit on top of each other, so this chart shows only the difference.")
    data = gaps.reset_index().melt("Date", var_name="Plan", value_name="Difference")
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], opacity=0.6).encode(y="y:Q")
    lines = alt.Chart(data).mark_line(strokeWidth=2).encode(
        x=alt.X("Date:T", title=None), y=alt.Y("Difference:Q", title=None, axis=alt.Axis(format="$,.2~f")),
        color=alt.Color("Plan:N", scale=alt.Scale(domain=others, range=chart_colors()[1:len(names)]),
                        legend=alt.Legend(orient="top", title=None, labelLimit=300)),
        tooltip=["Plan", alt.Tooltip("Date:T"), alt.Tooltip("Difference:Q", format="$,.2f")])
    st.altair_chart((zero + lines).properties(title=f"Ahead of (+) or behind (-) {first}"))


def show(results):
    until = next(iter(results.values()))["until"]
    st.subheader(f"How each one ends up by {Planner.short(until)}")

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
        color=alt.Color("Plan:N", scale=alt.Scale(domain=names, range=chart_colors()[:len(names)]),
                        legend=alt.Legend(orient="top", title=None, labelLimit=300)),
        tooltip=["Plan", alt.Tooltip("Date:T"), alt.Tooltip("Net worth:Q", format="$,.0f")]))
    if len(results) > 1:
        difference(points, names)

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
