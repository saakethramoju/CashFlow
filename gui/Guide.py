"""How to use the app, from GUIDE.md."""
import re
from pathlib import Path

import streamlit as st

from .common import parts, text

GUIDE = Path(__file__).parent.parent / "GUIDE.md"
PARTS = {"Start here": "What CashFlow does, and the routine to follow.",
         "How it decides": "The rules behind each plan, and what to do at your bank.",
         "Data sources": "What you type, what updates by itself, and how to use historical data.",
         "Plugins": "What each one does, with examples, and which ones are worth turning on.",
         "Every page": "What each page is for, and what its buttons do.",
         "Examples": "How different people would use it.",
         "FAQ": "Short answers to common questions."}


def page():
    st.title("Guide")
    chosen = parts("guide", PARTS)
    sections = dict(re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", GUIDE.read_text(encoding="utf-8"), re.S | re.M))
    st.markdown(text(sections[chosen]))
