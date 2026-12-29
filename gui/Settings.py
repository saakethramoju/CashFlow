"""How the app looks."""
import streamlit as st

from .common import LOOKS, database, look, readable

ACCENTS = {"Blue": "#3b82f6", "Purple": "#8b5cf6", "Pink": "#db2777", "Red": "#dc2626", "Orange": "#ea580c",
           "Teal": "#0d9488", "Green": "#14896b", "Gray": "#64748b"}
OWN = "My own color"


def page():
    db = database()
    st.title("Settings")
    st.write("Change how CashFlow looks. Your choices are saved, and nothing here affects your plan.")
    mode, accent = look(db)

    st.subheader("Dark or light")
    chosen = st.segmented_control("Dark or light", list(LOOKS), default=mode, format_func=str.capitalize, required=True,
                                  label_visibility="collapsed")

    st.subheader("Accent color")
    st.caption("Used for the main buttons, whatever is selected, and step numbers.")
    names = {color: name for name, color in ACCENTS.items()}
    name = st.pills("Accent color", [*ACCENTS, OWN], default=names.get(accent, OWN), required=True,
                    label_visibility="collapsed")
    color = ACCENTS.get(name) or st.color_picker("Pick any color", accent)
    if name == OWN and readable(color, chosen) != color:
        st.caption(f"This color would be hard to read in {chosen} mode, so a darker or lighter shade of it is used.")

    if (chosen, color) != (mode, accent):
        db.save_setting("mode", chosen)
        db.save_setting("accent", color)
        st.rerun()
