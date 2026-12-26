"""
Railway Crack Detection System - Main Application
Streamlit-based UI for acoustic crack detection
"""

import streamlit as st
import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

# Configure page
st.set_page_config(
    page_title="Railway Crack Detection",
    page_icon="web/static/img/mark.svg",
    layout="wide",
    initial_sidebar_state="expanded"
)

from ui import theme

theme.apply()
theme.brand()

# Sidebar navigation. The website links here with ?page=training and so on.
PAGES = ["Detect", "Training", "Analytics", "Settings"]
wanted = st.experimental_get_query_params().get("page", [""])[0].capitalize()

page = st.sidebar.radio(
    "Navigation",
    PAGES,
    index=PAGES.index(wanted) if wanted in PAGES else 0,
    label_visibility="collapsed"
)

# Route to pages
if page == "Detect":
    from ui.pages import home
    home.render()
elif page == "Training":
    from ui.pages import training
    training.render()
elif page == "Analytics":
    from ui.pages import analytics
    analytics.render()
elif page == "Settings":
    from ui.pages import settings
    settings.render()

# Footer
st.sidebar.markdown("---")
st.sidebar.markdown("""
    **About**

    Acoustic screening for railway track, using:
    - **MFCC** and **spectral** features
    - **Impact**, rhythm and tone measures
    - **Random Forest**, **XGBoost** and **SVM** voting together
""")
