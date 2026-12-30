"""Turn optional features on and off."""
import streamlit as st

from cashflow import Planner
from cashflow.Item import Secret
from cashflow.Plugin import available, save_secret, save_state, secret, start, state

from .common import changed, database, open_page, text
from .Money import ask

ORDER = {"Bring in your bank data": "So you don't have to type balances. Pick either one, or neither.",
         "Follow rates and markets": "Public numbers about the economy. They aren't your bank's rates or your "
                                     "investments. They feed the Forecast page.",
         "Get more from your plan": "Uses what you've entered and brought in."}
PAGES = {"plan": "Plan", "money": "My money", "forecast": "Forecast"}
EFFECTS = {"Information only": "gray", "Asks you first": "blue", "Changes your plan": "orange"}


def page():
    db = database()
    st.title("Plugins")
    st.write("Optional extras. Your plan works without any of them. Each one says where its data comes from, what it "
             "changes in your plan, and where you'll see it.")
    if st.button("See each one explained, with examples", icon=":material/menu_book:"):
        open_page("guide", "Plugins")
    plugins = available()
    groups = sorted({cls.group for cls in plugins.values()},
                    key=lambda g: list(ORDER).index(g) if g in ORDER else len(ORDER))
    for group in groups:
        st.header(group)
        if group in ORDER:
            st.caption(ORDER[group])
        for name, cls in plugins.items():
            if cls.group == group:
                with st.container(border=True):
                    card(db, name, cls)


def switch(db, name, on):
    save_state(db, name, on=on)
    db.save_setting(f"updated:{name}", None)  # get its data right away
    changed()


def card(db, name, cls):
    general, notes = Planner.about(cls)
    left, right = st.columns([6, 1], vertical_alignment="center")
    left.markdown(f"**{cls.label or name}** :{EFFECTS.get(cls.effect, 'gray')}-badge[{cls.effect}]"
                  + (" :violet-badge[Uses the internet]" if cls.online else ""))
    was = state(db, name)["on"]
    st.session_state[f"on-{name}"] = on = was  # your data file decides, not what the page remembers
    right.toggle("On" if on else "Off", key=f"on-{name}", on_change=switch, args=(db, name, not on))
    st.write(text(general))
    about = []
    if cls.data_from:
        about.append(f"**Its data comes from:** {cls.data_from}")
    about.append(f"**What it changes in your plan:** {cls.affects}")
    if cls.refresh:
        about.append(f"**Updates:** By itself, {'once a day' if cls.refresh == 1 else f'every {cls.refresh} days'}, "
                     "when you open the app.")
    elif cls.updates:
        about.append(f"**Updates:** {cls.updates}")
    if cls.where:
        about.append(f"**Where you'll see it:** {PAGES[cls.where[0]]}" + (f", under {cls.where[1]}" if cls.where[1] else ""))
    if cls.online:
        about.append(f"**Contacts:** {cls.online}")
    st.caption(text("  \n".join(about)))
    if not on:
        return
    if cls.needs and not state(db, cls.needs)["on"]:
        other = available()[cls.needs].label
        st.warning(f"This does nothing until **{other}** is on too.")
        st.button(f"Turn on {other}", key=f"needs-{name}", on_click=switch, args=(db, cls.needs, True))
    if fields := Planner.fields(cls):
        settings(db, name, cls, fields, notes)
    working(db, name, cls)
    if cls.notice:
        st.caption(cls.notice)


def working(db, name, cls):
    """Whether it is doing its job, and buttons to update it and to see the result."""
    plugin, problem = start(db, name), db.setting(f"problem:{name}")
    if problem:
        st.error(f"The last update didn't work. {text(problem)}")
    elif hasattr(plugin, "status") and (words := plugin.status()):
        st.markdown(f":primary[:material/check_circle:] {words}")
    with st.container(horizontal=True):
        if cls.where:
            where, part, label = cls.where
            if st.button(label, key=f"where-{name}", icon=":material/arrow_forward:"):
                open_page(where, part)
        if cls.refresh and st.button("Update now", key=f"update-{name}", icon=":material/sync:",
                                     help=f"It also updates by itself {'once a day' if cls.refresh == 1 else f'every {cls.refresh} days'}."):
            try:
                with st.spinner("Updating"):
                    plugin.update()
                problem = None
            except ValueError as error:
                problem = str(error)
            db.save_setting(f"problem:{name}", problem)
            changed()
            st.rerun()


def settings(db, name, cls, fields, notes):
    keys = [f for f, (kind, _) in fields.items() if kind is Secret]
    saved = state(db, name)["settings"] | {f: secret(f"{name}:{f}") for f in keys}
    needed = any(not saved[f] for f in keys)
    with st.expander("Settings (needs a key)" if needed else "Settings", expanded=needed):
        with st.form(f"settings-{name}", border=False):
            values = {f: ask(db, None, cls, f, {"settings": saved}, notes) for f in fields}
            if keys:
                st.caption("Keys go in this computer's own password store, not in your data file.")
            if st.form_submit_button("Save settings"):
                try:
                    for f in keys:
                        if value := values.pop(f):
                            save_secret(f"{name}:{f}", value)
                except ValueError as problem:
                    st.error(text(str(problem)))
                    return
                save_state(db, name, settings=values)
                db.save_setting(f"updated:{name}", None)  # try again with the new settings
                db.save_setting(f"problem:{name}", None)
                changed()
                st.rerun()
        if any(saved[f] for f in keys) and st.button("Remove my keys", key=f"forget-{name}"):
            for f in keys:
                save_secret(f"{name}:{f}", None)
            st.rerun()
