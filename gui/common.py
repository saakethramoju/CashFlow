"""Pieces shared by every page."""
from contextlib import contextmanager
from datetime import date

import streamlit as st
from dateutil.relativedelta import relativedelta
from streamlit import config

from cashflow import Location
from cashflow.Database import Database

SPANS = {"2 weeks": relativedelta(weeks=2), "1 month": relativedelta(months=1),
         "3 months": relativedelta(months=3), "1 year": relativedelta(years=1),
         "5 years": relativedelta(years=5), "10 years": relativedelta(years=10)}
CENTS = st.column_config.NumberColumn(format="dollar")
LOOKS = {  # chart colors that are easy to tell apart on each background
    "dark": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
    "light": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]}


def database():
    return Database(Location.current())


# ---- How it looks ----

def look(db):
    """(dark or light, accent color)."""
    return db.setting("mode", "dark"), db.setting("accent", "#3b82f6")


def readable(color, mode):
    """The same color, darker or lighter if needed: it holds white text, and is text itself on the background."""
    def brightness(rgb):
        return sum(w * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)
                   for w, x in zip((0.2126, 0.7152, 0.0722), rgb))

    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    while brightness(rgb) > 0.28:
        rgb = [x * 0.97 for x in rgb]
    while mode == "dark" and brightness(rgb) < 0.13:
        rgb = [x + (1 - x) * 0.03 for x in rgb]
    return "#" + "".join(f"{round(x * 255):02x}" for x in rgb)


def apply_look(db):
    """Use the saved look. Streamlit reads it before each run, so a change needs one more run."""
    mode, accent = look(db)
    wanted = {"theme.base": mode, "theme.primaryColor": readable(accent, mode)}
    if any(config.get_option(name) != value for name, value in wanted.items()):
        for name, value in wanted.items():
            config.set_option(name, value)
        st.rerun()


def chart_colors():
    return LOOKS[look(database())[0]]


# ---- Which plan you are working on ----

def current_plan():
    """The id of the what-if you are working on, or None for your real plan."""
    return st.session_state.get("plan") or None


def plan_name(db, plan):
    return next((p["name"] for p in db.plans() if p["id"] == plan), "My real plan")


def go_to(plan):
    """Switch plans on the next run."""
    st.session_state["go_to"] = plan


def what_if_banner(db, plan):
    if plan is None:
        return
    left, right = st.columns([5, 2], vertical_alignment="center")
    left.info(f"This is your what-if, **{text(plan_name(db, plan))}**. Nothing here changes your real plan.",
              icon=":material/science:")
    if right.button("Back to my real plan", width="stretch"):
        go_to(None)
        st.rerun()


# ---- Getting around ----

def open_page(name, part=None):
    """Go to a page, and to one part of it."""
    st.session_state["go_page"] = name
    if part:
        st.session_state[f"open-{name}"] = part
    st.rerun()


def parts(name, options):
    """A page's parts, one shown at a time. options: {title: what it is for}. Returns the chosen title."""
    if wanted := st.session_state.pop(f"open-{name}", None):
        st.session_state[f"part-{name}"] = wanted
    if st.session_state.get(f"part-{name}") not in options:
        st.session_state[f"part-{name}"] = next(iter(options))
    chosen = st.segmented_control("Show", list(options), key=f"part-{name}", required=True, label_visibility="collapsed")
    st.caption(options[chosen])
    return chosen


# ---- Saving. Every change says what it saved, and can be undone ----

@contextmanager
def saving(db, message=""):
    """Wrap a change to your data. note["text"] can replace the message once the outcome is known."""
    before, note = db.copy(), {"text": message}
    yield note
    st.session_state["notice"] = {"text": note["text"], "before": before, "page": None}
    changed()


def show_notice(db, page):
    """What was just saved, until you do something else or leave the page."""
    notice = st.session_state.get("notice")
    if not notice:
        return
    if notice["page"] not in (None, page):
        del st.session_state["notice"]
        return
    notice["page"] = page
    with st.container(border=True):
        left, undo, close = st.columns([8, 2, 1], vertical_alignment="center")
        left.markdown(f":primary[:material/check_circle:] {text(notice['text'])}")
        if undo.button("Undo", icon=":material/undo:", width="stretch"):
            db.restore(notice["before"])
            del st.session_state["notice"]
            changed()
            st.rerun()
        if close.button("", icon=":material/close:", help="Hide this message", type="tertiary"):
            del st.session_state["notice"]
            st.rerun()


def changed():
    """Forget calculated results, because something they depend on changed."""
    for key in ("results", "comparison"):
        st.session_state.pop(key, None)


# ---- Words and numbers ----

def money(x, places=2):
    """Dollars, safe to use inside Streamlit text."""
    return f"{'-' if x < 0 else ''}\\${abs(x):,.{places}f}"


def text(message):
    return message.replace("\\$", "$").replace("$", "\\$")


def count(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def plan_through(db, plan, key="horizon", question="How far ahead should it plan?"):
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
    left.segmented_control(question, SPANS, key=pills, on_change=picked_span)
    right.date_input("Or until a date", key=day, on_change=picked_day,
                     min_value=date.today() + relativedelta(days=1),
                     max_value=date.today() + relativedelta(years=40))
    return st.session_state[day]
