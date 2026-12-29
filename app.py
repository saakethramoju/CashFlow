"""CashFlow. Run:  streamlit run app.py"""
from datetime import date, timedelta

import streamlit as st

from cashflow import Location
from cashflow.Plugin import active
from gui import Compare, Forecast, History, Import, Items, Plan, Plugins, Settings, Welcome
from gui.common import changed, database, new_what_if, plan_name, text

st.set_page_config(page_title="CashFlow", page_icon="💵")

if Location.current() is None or not Location.current().is_dir():
    st.navigation([st.Page(Welcome.page, title="Welcome")], position="hidden").run()
    st.stop()

db = database()
pages = {
    "plan": st.Page(Plan.page, title="Plan", icon=":material/today:", url_path="plan", default=True),
    "items": st.Page(Items.page, title="Items", icon=":material/list:", url_path="items"),
    "compare": st.Page(Compare.page, title="Compare", icon=":material/compare_arrows:", url_path="compare"),
    "history": st.Page(History.page, title="History", icon=":material/history:", url_path="history"),
    "forecast": st.Page(Forecast.page, title="Forecast", icon=":material/trending_up:", url_path="forecast"),
    "import": st.Page(Import.page, title="Import", icon=":material/sync:", url_path="import"),
    "plugins": st.Page(Plugins.page, title="Plugins", icon=":material/extension:", url_path="plugins"),
    "settings": st.Page(Settings.page, title="Settings", icon=":material/settings:", url_path="settings"),
}
if not active(db, "read") + active(db, "connect"):  # nothing to import with
    del pages["import"]
if not active(db, "predict"):
    del pages["forecast"]
page = st.navigation(list(pages.values()))

# Which plan you are working on applies to every page
plans = [0, *(p["id"] for p in db.plans())]  # 0 is your real plan
if "go_to" in st.session_state:
    st.session_state["plan"] = st.session_state.pop("go_to") or 0
if st.session_state.get("plan") not in plans:
    st.session_state["plan"] = 0
if name := st.session_state.pop("go_page", None):
    st.session_state["plan"] = st.session_state["plan"]
    st.switch_page(pages.get(name, pages["plugins"]))
with st.sidebar:
    st.selectbox("Working on", plans, key="plan", format_func=lambda i: plan_name(db, i))
    if st.button("New what-if", icon=":material/add:", width="stretch"):
        new_what_if(db)

# Back up once a day, and refresh the plugins that ask for it
db.back_up()
for plugin in active(db, "update"):
    key = f"updated:{type(plugin).__name__}"
    due = date.today() - timedelta(days=(plugin.refresh or 0) - 1)
    if plugin.refresh and (db.setting(key) or "") < due.isoformat():
        db.save_setting(key, date.today().isoformat())
        try:
            with st.spinner(f"Updating {plugin.label}"):
                plugin.update()
            changed()
        except ValueError as problem:
            st.toast(f"{plugin.label}: {text(str(problem))}", icon=":material/error:")

page.run()
