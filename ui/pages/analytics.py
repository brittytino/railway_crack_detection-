"""
Analytics page - Measured performance of the model in use
"""

import streamlit as st

from src.detection.detector import CUSTOM_MODEL, active_model, load_model
from ui import theme
from ui.components.report import show_metrics, show_report


def render():
    theme.page_header("Analytics", "How the model in use did on recordings it had never heard.")
    report = load_model()["report"]

    if active_model() == CUSTOM_MODEL:
        theme.message("Your own model", f"Trained {report['trained']} on {report['training_recordings']} recordings.", "happy", "go")
    else:
        theme.message("Measured on simulated trains",
                      "The bundled model has not been tested on real track. Expect different results there "
                      "until you train it on your own recordings.", "puzzled", "note")

    st.subheader("Held-out recordings")
    show_report(report)

    if "harsh" in report:
        st.markdown("---")
        st.subheader("Harder conditions than it trained on")
        st.markdown("Fainter defects, louder surroundings, other speeds and stranger microphones.")
        show_metrics(report["harsh"])

    st.markdown("---")
    st.subheader("Detection History")
    theme.message("No history yet", "Detections are not stored yet, so there is nothing to list.", "sleep")
