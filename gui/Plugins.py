"""Turn optional features on and off."""
import streamlit as st

from cashflow import Planner
from cashflow.Item import Secret
from cashflow.Plugin import available, save_secret, save_state, secret, start, state

from .common import changed, database, text
from .Items import ask

ORDER = ["Bring in data", "Market rates", "Planning help"]


def page():
    db = database()
    st.title("Plugins")
    st.write("Turn on only what helps you. CashFlow works without any of these, and all of them are free to "
             "start with. They apply to your real plan and your what-ifs.")
    plugins = available()
    groups = sorted({cls.group for cls in plugins.values()},
                    key=lambda g: ORDER.index(g) if g in ORDER else len(ORDER))
    for group in groups:
        st.header(group)
        for name, cls in plugins.items():
            if cls.group == group:
                with st.container(border=True):
                    card(db, name, cls)


def card(db, name, cls):
    general, notes = Planner.about(cls)
    left, right = st.columns([6, 1], vertical_alignment="center")
    left.markdown(f"**{cls.label or name}** " + (":blue-badge[Uses the internet]" if cls.online else
                                                 ":green-badge[Stays on this computer]"))
    was = state(db, name)["on"]
    on = right.toggle("On", value=was, key=f"on-{name}", label_visibility="collapsed")
    st.write(text(general))
    if on != was:
        save_state(db, name, on=on)
        changed()
        st.rerun()  # so its pages and results appear or go away
    if cls.online:
        st.caption(f"It contacts {cls.online}, only while it is on.")
    if not on:
        return
    if fields := Planner.fields(cls):
        settings(db, name, cls, fields, notes)
    try:
        plugin = start(db, name)
        if hasattr(plugin, "update") and not hasattr(plugin, "connect") and st.button("Update now", key=f"update-{name}"):
            with st.spinner("Updating"):
                st.success(text(plugin.update()))
            changed()
        elif hasattr(plugin, "status") and (words := plugin.status()):
            st.caption(words)
    except ValueError as problem:
        st.error(text(str(problem)))
    if hasattr(cls, "read") or hasattr(cls, "connect"):
        if st.button("Go to Import", key=f"go-{name}"):
            st.session_state["go_page"] = "import"
            st.rerun()
    if cls.notice:
        st.caption(cls.notice)


def settings(db, name, cls, fields, notes):
    keys = [f for f, (kind, _) in fields.items() if kind is Secret]
    saved = state(db, name)["settings"] | {f: secret(f"{name}:{f}") for f in keys}
    needed = any(not saved[f] for f in keys)
    with st.expander("Settings", expanded=needed):
        with st.form(f"settings-{name}", border=False):
            values = {f: ask(db, None, cls, f, {"settings": saved}, notes) for f in fields}
            if keys:
                st.caption("Keys go in this computer's own password store, not in your data file.")
            if st.form_submit_button("Save"):
                try:
                    for f in keys:
                        if value := values.pop(f):
                            save_secret(f"{name}:{f}", value)
                except ValueError as problem:
                    st.error(text(str(problem)))
                    return
                save_state(db, name, settings=values)
                db.save_setting(f"updated:{name}", None)  # try again with the new settings
                changed()
                st.rerun()
        if any(saved[f] for f in keys) and st.button("Remove my keys", key=f"forget-{name}"):
            for f in keys:
                save_secret(f"{name}:{f}", None)
            st.rerun()
