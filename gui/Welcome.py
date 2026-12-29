"""First run: choose where your data is kept."""
import streamlit as st

from cashflow import Location


def folder_form(start, button):
    """Pick a folder by typing or browsing. Returns it once it is chosen and usable."""
    st.session_state.setdefault("folder", str(start))
    if "browsed" in st.session_state:
        st.session_state["folder"] = st.session_state.pop("browsed")
    left, right = st.columns([4, 1], vertical_alignment="bottom")
    left.text_input("Folder on this computer", key="folder")
    if right.button("Browse", width="stretch", help="Opens your computer's folder picker, which may "
                                                    "appear behind this window."):
        if found := Location.browse():
            st.session_state["browsed"] = found
            st.rerun()
        st.toast("No folder chosen. You can also type one.")
    if st.button(button, type="primary"):
        try:
            folder = Location.check(st.session_state["folder"])
        except ValueError as problem:
            st.error(str(problem))
            return None
        if Location.in_git(folder) and not st.session_state.get("git-ok"):
            st.session_state["git-ok"] = True
            st.warning("That folder is inside a git project, so your data could be uploaded with it. "
                       "Choose another folder, or press the button again to use it anyway.")
            return None
        st.session_state.pop("git-ok", None)
        return folder
    return None


def page():
    st.title("Welcome to CashFlow")
    st.write("CashFlow tells you what to do with your money today: what to pay, what to move, and what "
             "to keep.")
    st.markdown("1. Choose where to keep your data, below.\n2. Enter your accounts, income, bills, and debts.\n"
                "3. Press **Make my plan**.")
    if missing := Location.current():
        st.warning(f"Your data folder, {missing}, isn't available. If it's on another drive, connect it "
                   "and reload this page. Otherwise, choose a folder.")
    with st.container(border=True):
        folder = folder_form(Location.DEFAULT, "Use this folder")
        st.caption("Everything you enter stays in this folder, on this computer. If the folder already "
                   "has CashFlow data, it will be opened.")
    if folder:
        Location.remember(folder)
        st.rerun()
