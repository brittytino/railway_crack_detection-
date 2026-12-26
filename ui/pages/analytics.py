"""
Analytics page - View model performance
"""

import streamlit as st

from ui import theme


def render():
    theme.page_header("Analytics", "How a trained model performs, once one is connected.")
    theme.message("Example figures", "These numbers are placeholders. They do not come from a trained model.", "puzzled", "note")
    
    # Model selection
    model_name = st.selectbox(
        "Select Model",
        ["Ensemble Model (Latest)", "Random Forest v1.2", "XGBoost v1.1", "SVM v1.0"]
    )
    
    # Metrics overview
    st.subheader("Overall Performance")
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Accuracy", "94.5%")
    col2.metric("Precision", "92.8%")
    col3.metric("Recall", "93.6%")
    col4.metric("ROC-AUC", "0.96")
    
    # Charts
    st.markdown("---")
    
    tab1, tab2, tab3 = st.tabs(["Confusion Matrix", "Feature Importance", "ROC Curve"])
    
    with tab1:
        st.markdown("**Confusion Matrix**")
        st.info("Load a trained model to view confusion matrix")
    
    with tab2:
        st.markdown("**Top 10 Features**")
        st.info("Load a trained model to view feature importance")
    
    with tab3:
        st.markdown("**ROC Curve**")
        st.info("Load a trained model to view ROC curve")
    
    # Detection history
    st.markdown("---")
    st.subheader("Detection History")
    theme.message("No history yet", "Detections are not stored yet, so there is nothing to list.", "sleep")
