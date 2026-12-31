"""CashFlow. Run:  streamlit run app.py"""
from datetime import date, timedelta

import streamlit as st

from cashflow import Location
from cashflow.Plugin import active
from gui import Calculator, Data, Forecast, Guide, History, Money, Plan, Plugins, Settings, Welcome, WhatIfs
from gui.common import apply_look, changed, database, plan_name, show_notice

st.set_page_config(page_title="CashFlow", page_icon="💵")

if Location.current() is None or not Location.current().is_dir():
    st.navigation([st.Page(Welcome.page, title="Welcome")], position="hidden").run()
    st.stop()

db = database()
apply_look(db)
pages = {
    "plan": st.Page(Plan.page, title="Plan", icon=":material/today:", url_path="plan", default=True),
    "money": st.Page(Money.page, title="My money", icon=":material/account_balance_wallet:", url_path="money"),
    "what-ifs": st.Page(WhatIfs.page, title="What-ifs", icon=":material/science:", url_path="what-ifs"),
    "forecast": st.Page(Forecast.page, title="Forecast", icon=":material/trending_up:", url_path="forecast"),
    "history": st.Page(History.page, title="History", icon=":material/history:", url_path="history"),
    "plugins": st.Page(Plugins.page, title="Plugins", icon=":material/extension:", url_path="plugins"),
    "data": st.Page(Data.page, title="My data", icon=":material/folder:", url_path="data"),
    "settings": st.Page(Settings.page, title="Settings", icon=":material/settings:", url_path="settings"),
    "guide": st.Page(Guide.page, title="Guide", icon=":material/menu_book:", url_path="guide"),
}
if not active(db, "predict"):
    del pages["forecast"]
groups = {"Use often": ("plan", "money"), "Look ahead": ("what-ifs", "forecast"), "Look back": ("history",),
          "Set up": ("plugins", "data", "settings"), "Help": ("guide",)}
page = st.navigation({title: [pages[name] for name in names if name in pages] for title, names in groups.items()})

# Which plan you are working on applies to every page
plans = [0, *(p["id"] for p in db.plans())]  # 0 is your real plan
if "go_to" in st.session_state:
    st.session_state["plan"] = st.session_state.pop("go_to") or 0
st.session_state["plan"] = st.session_state["plan"] if st.session_state.get("plan") in plans else 0
if name := st.session_state.pop("go_page", None):
    st.switch_page(pages.get(name, pages["plugins"]))
if len(plans) > 1:
    with st.sidebar:
        st.selectbox("You're working on", plans, key="plan", format_func=lambda i: plan_name(db, i),
                     help="Your real plan, or one of your what-ifs. This applies to Plan, My money, and Forecast.")

with st.sidebar:
    Calculator.button()

# Back up once a day, and refresh the plugins that ask for it
db.back_up()
for plugin in active(db, "update"):
    name = type(plugin).__name__
    due = date.today() - timedelta(days=(plugin.refresh or 0) - 1)
    if plugin.refresh and (db.setting(f"updated:{name}") or "") < due.isoformat():
        db.save_setting(f"updated:{name}", date.today().isoformat())
        try:
            with st.spinner(f"Getting the latest {plugin.label}"):
                plugin.update()
            db.save_setting(f"problem:{name}", None)
            changed()
        except ValueError as problem:
            db.save_setting(f"problem:{name}", str(problem))  # shown on the Plugins page

with st.container():  # always here, so nothing below jumps when a message appears
    show_notice(db, page.title)
page.run()
