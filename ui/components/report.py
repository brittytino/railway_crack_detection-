"""Measured results of a trained model."""

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from src.detection.detector import NAMES
from src.utils.visualization import plot_confusion_matrix, plot_feature_importance, plot_roc_curve


def _range(pair):
    return f"95% range {pair[0]:.0%} to {pair[1]:.0%}"


def show_metrics(r: dict):
    cols = st.columns(4)
    cols[0].metric("Defects caught", f"{r['caught']:.1%}", help=_range(r["caught_range"]))
    cols[1].metric("False alarms", f"{r['false_alarms']:.1%}", help=_range(r["false_alarms_range"]))
    cols[2].metric("Correct overall", f"{r['accuracy']:.1%}", help=_range(r["accuracy_range"]))
    cols[3].metric("ROC-AUC", f"{r['roc_auc']:.3f}")
    st.caption(f"{r['recordings']} recordings: {r['healthy']} healthy, {r['defective']} defective. "
               f"Defects caught: {_range(r['caught_range'])}. False alarms: {_range(r['false_alarms_range'])}.")
    if r["recordings"] < 100:
        st.warning("This is a small test. Treat the figures as rough until you have more recordings.")


def show_report(report: dict):
    r = report["test"]
    show_metrics(r)
    tab1, tab2, tab3 = st.tabs(["Confusion Matrix", "Feature Importance", "ROC Curve"])
    with tab1:
        st.pyplot(plot_confusion_matrix(np.array(r["confusion"]), [NAMES[c] for c in report["classes"]]))
    with tab2:
        if report["importance"]:
            names, values = zip(*report["importance"])
            st.pyplot(plot_feature_importance(np.array(values), list(names), top_n=len(names), figsize=(10, 5)))
        else:
            st.info("This model type does not rank its features.")
    with tab3:
        st.pyplot(plot_roc_curve(*r["roc"], r["roc_auc"], figsize=(7, 5)))
    plt.close("all")
