#!/bin/bash
# Startup script for Railway Crack Detection System

echo "🚂 Railway Crack Detection System"
echo "=================================="
echo ""

# Activate virtual environment
if [ -f "venv/bin/activate" ]; then
    echo "✓ Activating virtual environment..."
    source venv/bin/activate
else
    echo "✗ Virtual environment not found!"
    echo "  Please run: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

# Check if sample data exists
if [ ! -d "data/raw/healthy" ] || [ -z "$(ls -A data/raw/healthy)" ]; then
    echo ""
    echo "⚠ No sample data found. Generating sample audio files..."
    python3 generate_sample_data.py
    echo ""
fi

# Display available commands
echo ""
echo "Available commands:"
echo "  1) python3 -m web.server         - Launch website and workspace"
echo "  2) jupyter notebook notebooks/   - Open Jupyter notebooks"
echo "  3) python3 generate_sample_data.py - Generate sample data"
echo "  4) streamlit run app.py          - Launch workspace only"
echo ""

# Ask user what to do
read -p "Select option (1-4) or press Enter to launch the website: " choice

case $choice in
    1|"")
        echo ""
        echo "🚀 Launching the website and the Streamlit workspace..."
        echo "   Website:   http://localhost:8000"
        echo "   Workspace: http://localhost:8501"
        echo ""
        python3 -m web.server
        ;;
    2)
        echo ""
        echo "📓 Starting Jupyter Notebook..."
        jupyter notebook notebooks/
        ;;
    3)
        echo ""
        echo "🔊 Generating sample audio data..."
        python3 generate_sample_data.py
        ;;
    4)
        streamlit run app.py
        ;;
    *)
        echo "Invalid option. Exiting."
        exit 1
        ;;
esac
