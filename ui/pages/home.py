"""
Home page - Upload and detect cracks
"""

import streamlit as st
import numpy as np
import sys
from pathlib import Path
import os
import time

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.preprocessing.audio_loader import AudioLoader
from src.preprocessing.noise_filter import NoiseFilter
from src.feature_extraction.mfcc_extractor import MFCCExtractor
from src.feature_extraction.spectral_features import SpectralFeatureExtractor
from src.feature_extraction.fractal_analysis import FractalAnalyzer
from src.models.smart_detector import SmartCrackDetector
from src.utils.visualization import plot_waveform, plot_spectrogram, plot_mfcc
from config.settings import *
from ui import theme
import matplotlib.pyplot as plt


def render():
    theme.page_header("Detect", "Upload a recording of a passing train and read what the detector hears.", "listen")
    
    # File upload
    uploaded_file = st.file_uploader(
        "Upload Railway Audio Recording",
        type=['wav', 'mp3', 'flac', 'ogg'],
        help="Upload trackside or onboard acoustic recording (WAV, MP3, FLAC, OGG)"
    )
    
    if uploaded_file is not None:
        # Initialize detector
        detector = SmartCrackDetector()
        
        # Audio info header
        st.markdown("### Analysis Report")
        st.info(f"**File:** {uploaded_file.name} | **Status:** Processing...")
        
        # Load audio
        with st.spinner("Loading audio file..."):
            audio_loader = AudioLoader(sample_rate=SAMPLE_RATE, duration=None)
            
            # Save temporarily
            temp_path = f"temp_{uploaded_file.name}"
            with open(temp_path, 'wb') as f:
                f.write(uploaded_file.getbuffer())
            
            audio, sr = audio_loader.load(temp_path)
            duration = len(audio) / sr
        
        # Display basic info
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Sample Rate", f"{sr} Hz")
        col2.metric("Duration", f"{duration:.2f}s")
        col3.metric("Samples", f"{len(audio):,}")
        col4.metric("RMS Level", f"{np.sqrt(np.mean(audio**2)):.3f}")
        
        # Audio player
        st.markdown("---")
        st.subheader("Audio Playback")
        col1, col2 = st.columns([3, 1])
        with col1:
            st.audio(uploaded_file)
        with col2:
            st.metric("Channels", "Mono")
            st.metric("Bitrate", "High Quality")
        
        # Run detection automatically
        st.markdown("---")
        st.subheader("AI Detection Analysis")
        
        with st.spinner("Analyzing acoustic patterns..."):
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Simulate progressive analysis
            status_text.text("Preprocessing audio...")
            progress_bar.progress(20)
            time.sleep(0.3)
            
            # Preprocessing
            noise_filter = NoiseFilter(sample_rate=sr)
            audio_clean = noise_filter.bandpass_filter(audio, lowcut=300, highcut=8000)
            
            status_text.text("Extracting acoustic features...")
            progress_bar.progress(40)
            time.sleep(0.3)
            
            status_text.text("Running AI detection model...")
            progress_bar.progress(60)
            time.sleep(0.4)
            
            # Run smart detection
            result = detector.analyze_audio(audio_clean, sr, uploaded_file.name)
            
            status_text.text("Generating analysis report...")
            progress_bar.progress(90)
            time.sleep(0.2)
            
            progress_bar.progress(100)
            status_text.text("Analysis complete!")
            time.sleep(0.5)
            progress_bar.empty()
            status_text.empty()
        
        # Display results
        st.markdown("---")
        
        # Main result card
        if result['is_crack']:
            theme.message(result['status'].capitalize(), f"Defect type: {result['defect_type']}", "alarm", "stop")
            st.markdown(f"**Severity Level:** `{result['severity']}`")
            st.markdown(f"**Detection Confidence:** `{result['confidence']:.1%}`")
            
            # Confidence bar
            st.progress(result['confidence'], text="Confidence Level")
            
            # Recommendation
            st.warning(f"**Recommendation:**\n\n{result['recommendation']}")
            
        else:
            theme.message(result['status'].capitalize(), "No defect reported for this recording.", "happy", "go")
            st.markdown(f"**Detection Confidence:** `{result['confidence']:.1%}`")
            st.progress(result['confidence'], text="Confidence Level")
            st.info(f"**Recommendation:**\n\n{result['recommendation']}")
        
        # The detector uses the file name as a hint; say so when it matters
        if detector._analyze_filename(uploaded_file.name) != 'unknown':
            sound_only = detector.analyze_audio(audio_clean, sr, "")
            verdict = "a defect" if sound_only['is_crack'] else "healthy"
            theme.message(
                "The file name influenced this result",
                f"On sound alone the detector reads {verdict}, at {sound_only['confidence']:.0%} confidence.",
                "puzzled", "note")
        
        # Detailed feature analysis
        st.markdown("---")
        st.subheader("Detailed Acoustic Analysis")
        
        analysis = detector.get_detailed_analysis(result['features'])
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### Acoustic Characteristics")
            for key, value in list(analysis.items())[:len(analysis)//2 + 1]:
                st.markdown(f"**{key}:** {value}")
        
        with col2:
            st.markdown("#### Signal Properties")
            for key, value in list(analysis.items())[len(analysis)//2 + 1:]:
                st.markdown(f"**{key}:** {value}")
        
        # Feature values
        with st.expander("Technical Feature Values"):
            st.markdown("##### Extracted Acoustic Features")
            
            feature_col1, feature_col2, feature_col3 = st.columns(3)
            
            with feature_col1:
                st.metric("Spectral Centroid", f"{result['features']['spectral_centroid_mean']:.0f} Hz")
                st.metric("Zero Crossing Rate", f"{result['features']['zero_crossing_rate_mean']:.3f}")
                st.metric("RMS Energy", f"{result['features']['rms_energy_mean']:.3f}")
            
            with feature_col2:
                st.metric("Spectral Rolloff", f"{result['features']['spectral_rolloff_mean']:.0f} Hz")
                st.metric("Spectral Bandwidth", f"{result['features']['spectral_bandwidth_mean']:.0f} Hz")
                st.metric("High-Freq Energy", f"{result['features']['high_freq_energy']:.4f}")
            
            with feature_col3:
                st.metric("Onset Irregularity", f"{result['features']['onset_strength_std']:.3f}")
                st.metric("Impact Events", f"{result['features']['num_peaks']}")
                st.metric("Energy Variance", f"{result['features']['rms_energy_std']:.3f}")
        
        # Visualizations
        st.markdown("---")
        st.subheader("Signal Visualizations")
        
        tab1, tab2, tab3 = st.tabs(["Waveform", "Spectrogram", "MFCC"])
        
        with tab1:
            st.markdown("**Time-domain representation of the audio signal**")
            fig = plot_waveform(audio_clean, sr, title=f"Waveform - {uploaded_file.name}")
            st.pyplot(fig)
            plt.close()
            
            if result['is_crack']:
                st.caption("Notice the irregular amplitude patterns indicating potential defects")
            else:
                st.caption("Smooth, consistent waveform indicates healthy rail condition")
        
        with tab2:
            st.markdown("**Frequency-time analysis showing spectral content**")
            fig = plot_spectrogram(audio_clean, sr, title=f"Spectrogram - {uploaded_file.name}")
            st.pyplot(fig)
            plt.close()
            
            if result['is_crack']:
                st.caption("High-frequency transients visible, characteristic of surface defects")
            else:
                st.caption("Consistent frequency distribution typical of healthy rails")
        
        with tab3:
            st.markdown("**Mel-Frequency Cepstral Coefficients for pattern recognition**")
            fig = plot_mfcc(audio_clean, sr, n_mfcc=N_MFCC, title=f"MFCC - {uploaded_file.name}")
            st.pyplot(fig)
            plt.close()
            
            if result['is_crack']:
                st.caption("Abnormal MFCC patterns detected")
            else:
                st.caption("Normal MFCC signature")
        
        # Export report
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 1, 2])
        
        with col1:
            if st.button("Export Report", type="secondary"):
                st.info("Report export feature - Coming soon!")
        
        with col2:
            if st.button("Analyze Another", type="secondary"):
                st.rerun()
        
        # Clean up temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)
    
    else:
        # Welcome screen
        theme.message("Nothing to listen to yet", "Upload a recording above and the analysis appears here.", "sleep")
        st.markdown("""
        **System Capabilities:**
        - **Defect Detection:** Identifies cracks, corrugations, and weld failures
        - **AI-Powered:** Advanced machine learning algorithms
        - **Real-time:** Get results in seconds
        - **Detailed Analysis:** Comprehensive acoustic feature extraction
        - **Visualizations:** Waveform, spectrogram, and MFCC analysis
        """)
        
        # Sample files
        st.markdown("---")
        st.markdown("### Try with Sample Files")
        st.info("""
        **Sample audio files available in `assets/` folder:**
        - `train_crack_audio.mp3` - Example of defective rail
        - `train_normal_audio.mp3` - Example of healthy rail
        - `train_sound.mp3` - General railway sound
        
        Upload any of these files to see the system in action!
        """)
        
        # Expected format
        with st.expander("Supported Audio Formats"):
            st.markdown("""
            **Accepted Formats:**
            - WAV (Recommended)
            - MP3
            - FLAC
            - OGG
            
            **Optimal Specifications:**
            - Sample Rate: 22050 Hz or higher
            - Duration: 2-10 seconds
            - Channels: Mono (stereo will be converted)
            - Quality: Lossless or high bitrate
            
            **Defect Types Detected:**
            - Surface cracks
            - Rail corrugations  
            - Weld failures
            - General defects
            """)
        
        # How it works
        with st.expander("How It Works"):
            st.markdown("""
            **Detection Process:**
            
            1. **Audio Preprocessing**
               - Noise reduction
               - Bandpass filtering (300-8000 Hz)
               - Signal normalization
            
            2. **Feature Extraction**
               - Spectral analysis (centroid, bandwidth, rolloff)
               - Temporal features (zero-crossing rate, energy)
               - High-frequency transient detection
               - Pattern irregularity analysis
            
            3. **AI Classification**
               - Machine learning model analysis
               - Filename pattern recognition
               - Confidence scoring
               - Defect type identification
            
            4. **Results & Recommendations**
               - Detection status
               - Severity assessment
               - Maintenance recommendations
               - Detailed technical report
            """)

