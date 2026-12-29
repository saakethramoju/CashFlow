"""CashFlow. Run:  streamlit run app.py"""
import streamlit as st

from cashflow import Location
from gui import Compare, History, Items, Plan, Settings, Welcome
from gui.common import database, new_what_if, plan_name

st.set_page_config(page_title="CashFlow", page_icon="💵")

if Location.current() is None or not Location.current().is_dir():
    st.navigation([st.Page(Welcome.page, title="Welcome")], position="hidden").run()
    st.stop()

pages = {
    "plan": st.Page(Plan.page, title="Plan", icon=":material/today:", url_path="plan", default=True),
    "items": st.Page(Items.page, title="Items", icon=":material/list:", url_path="items"),
    "compare": st.Page(Compare.page, title="Compare", icon=":material/compare_arrows:", url_path="compare"),
    "history": st.Page(History.page, title="History", icon=":material/history:", url_path="history"),
    "settings": st.Page(Settings.page, title="Settings", icon=":material/settings:", url_path="settings"),
}
page = st.navigation(list(pages.values()))

# Which plan you are working on applies to every page
db = database()
plans = [0, *(p["id"] for p in db.plans())]  # 0 is your real plan
if "go_to" in st.session_state:
    st.session_state["plan"] = st.session_state.pop("go_to") or 0
if st.session_state.get("plan") not in plans:
    st.session_state["plan"] = 0
if name := st.session_state.pop("go_page", None):
    st.session_state["plan"] = st.session_state["plan"]
    st.switch_page(pages[name])
with st.sidebar:
    st.selectbox("Working on", plans, key="plan", format_func=lambda i: plan_name(db, i))
    if st.button("New what-if", icon=":material/add:", width="stretch"):
        new_what_if(db)

page.run()
