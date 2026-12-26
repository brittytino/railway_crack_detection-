"""
Training page - Train and evaluate models on your own recordings
"""

import sys
from pathlib import Path

import joblib
import streamlit as st

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.detection.detector import CUSTOM_MODEL
from src.detection.training import DatasetError, train_from_folders
from ui import theme
from ui.components.report import show_report

MODEL_TYPES = {"Ensemble (All)": "ensemble", "Random Forest": "random_forest", "XGBoost": "xgboost", "SVM": "svm"}


def render():
    theme.page_header("Training", "Train the detector on labelled recordings, then test it on ones it has not heard.")

    if CUSTOM_MODEL.exists():
        theme.message("Your own model is active", "The Detect page and the website both use it.", "happy", "go")
        if st.button("Go back to the bundled model"):
            CUSTOM_MODEL.unlink()
            st.rerun()

    st.subheader("Recordings")
    col1, col2 = st.columns(2)
    healthy_dir = col1.text_input("Healthy Rail Audio Directory", value="data/raw/healthy",
                                  help="Recordings of track that was inspected and found sound")
    defect_dir = col2.text_input("Defective Rail Audio Directory", value="data/raw/defective",
                                 help="Recordings of track with a confirmed defect")
    st.caption("Name the defect type in a sub-folder or at the start of the file name (crack, corrugation, weld) to "
               "train on types. These names are training labels only. No files yet? Run `python generate_sample_data.py`.")

    st.subheader("Model")
    model_type = st.selectbox("Select Model Type", list(MODEL_TYPES), help="Choose the classification algorithm")
    col1, col2 = st.columns(2)
    copies = col1.slider("Varied copies per training recording", 0, 5, 2,
                         help="Changes level, tone and background. Test recordings are never varied.")
    test_split = col2.slider("Share kept for testing", 0.1, 0.4, 0.25)

    if st.button("Start Training", type="primary"):
        bar = st.progress(0.0, text="Starting")
        try:
            bundle = train_from_folders(healthy_dir, defect_dir, MODEL_TYPES[model_type], test_split, copies,
                                        lambda step, share: bar.progress(share, text=step))
        except DatasetError as error:
            bar.empty()
            st.session_state.pop("trained", None)
            theme.message("Can't train on these recordings", str(error), "puzzled", "note")
            return
        bar.empty()
        st.session_state["trained"] = bundle

    bundle = st.session_state.get("trained")
    if not bundle:
        st.info("Choose your folders and click 'Start Training'. A hundred recordings take about a minute.")
        return

    st.markdown("---")
    st.subheader("Results on recordings kept for testing")
    show_report(bundle["report"])
    if bundle["report"].get("unreadable"):
        st.warning("Skipped, unreadable or under one second: " + ", ".join(bundle["report"]["unreadable"]))
    if bundle["report"].get("repeats"):
        st.info(f"Ignored {bundle['report']['repeats']} repeated recordings.")
    if st.button("Save Model and use it"):
        CUSTOM_MODEL.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, CUSTOM_MODEL, compress=("xz", 3))
        st.success(f"Saved to {CUSTOM_MODEL.relative_to(CUSTOM_MODEL.parents[2])}. It is now in use.")
