"""Pieces shared by every page."""
from datetime import date

import streamlit as st
from dateutil.relativedelta import relativedelta

from cashflow import Location, Planner
from cashflow.Database import Database

SPANS = {"2 weeks": relativedelta(weeks=2), "1 month": relativedelta(months=1),
         "3 months": relativedelta(months=3), "1 year": relativedelta(years=1),
         "5 years": relativedelta(years=5), "10 years": relativedelta(years=10)}
CENTS = st.column_config.NumberColumn(format="dollar")
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]


def database():
    return Database(Location.current())


def current_plan():
    """The id of the what-if you are working on, or None for your real plan."""
    return st.session_state.get("plan") or None


def plan_name(db, plan):
    return next((p["name"] for p in db.plans() if p["id"] == plan), "My real plan")


def changed():
    """Forget calculated results, because something they depend on changed."""
    st.session_state.pop("results", None)
    st.session_state.pop("comparison", None)


def go_to(plan):
    """Switch plans on the next run."""
    st.session_state["go_to"] = plan


def money(x, places=2):
    """Dollars, safe to use inside Streamlit text."""
    return f"{'-' if x < 0 else ''}\\${abs(x):,.{places}f}"


def text(message):
    return message.replace("\\$", "$").replace("$", "\\$")


def plan_through(db, plan, key="horizon"):
    """Lets the user pick how far ahead to plan. Remembered under this key for each plan."""
    pills, day = f"{key}-span-{plan}", f"{key}-day-{plan}"
    saved = db.setting(key, "1 month", plan)
    if saved not in SPANS and saved <= date.today().isoformat():
        saved = "1 month"  # a chosen date that has passed
    if day not in st.session_state:
        st.session_state[pills] = saved if saved in SPANS else None
        st.session_state[day] = date.today() + SPANS[saved] if saved in SPANS else date.fromisoformat(saved)

    def picked_span():
        if span := st.session_state[pills]:
            st.session_state[day] = date.today() + SPANS[span]
            db.save_setting(key, span, plan)

    def picked_day():
        st.session_state[pills] = None
        db.save_setting(key, st.session_state[day].isoformat(), plan)

    left, right = st.columns([3, 1], vertical_alignment="bottom")
    left.segmented_control("How far ahead should it plan?", SPANS, key=pills, on_change=picked_span)
    right.date_input("Or through a date", key=day, on_change=picked_day,
                     min_value=date.today() + relativedelta(days=1),
                     max_value=date.today() + relativedelta(years=40))
    return st.session_state[day]


def what_if_banner(db, plan):
    if plan is not None:
        st.info(f"You're in the what-if **{plan_name(db, plan)}**. Nothing here changes your real "
                "plan.", icon=":material/science:")


@st.dialog("New what-if")
def new_what_if(db):
    st.write("A what-if is a copy you can change freely: add, edit, or leave out any item. It keeps "
             "using your real numbers for everything you don't change.")
    with st.form("new-what-if", border=False):
        name = st.text_input("Name", placeholder="Such as: move to a bigger apartment")
        options = {None: "My real plan"} | {p["id"]: p["name"] for p in db.plans()}
        like = st.selectbox("Start from", options, format_func=options.get)
        if st.form_submit_button("Create", type="primary"):
            try:
                if not name.strip():
                    raise ValueError("Give it a name.")
                go_to(db.add_plan(name.strip(), like))
            except ValueError as problem:
                st.error(str(problem))
            else:
                st.session_state["go_page"] = "items"
                st.rerun()
