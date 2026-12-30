"""How to use the app, from GUIDE.md."""
import re
from pathlib import Path

import streamlit as st

from .common import parts, text

GUIDE = Path(__file__).parent.parent / "GUIDE.md"
PARTS = {"Start here": "What CashFlow does, and the routine to follow.",
         "How it decides": "The rules behind each plan, and what to do at your bank.",
         "Where numbers come from": "What you type, what updates by itself, and what each plugin changes.",
         "Every page": "What each page is for, and what its buttons do.",
         "Examples": "How different people would use it.",
         "Questions": "Short answers to common questions."}


def page():
    st.title("Guide")
    chosen = parts("guide", PARTS)
    sections = dict(re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", GUIDE.read_text(encoding="utf-8"), re.S | re.M))
    st.markdown(text(sections[chosen]))
