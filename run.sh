#!/usr/bin/env bash
# =============================================================================
# run.sh — install dependencies and launch backend (FastAPI) + frontend (Streamlit)
# =============================================================================
set -e

echo "=============================================="
echo " AI Application - Setup & Launch"
echo "=============================================="

# 1. Create a virtual environment if one doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3.11 -m venv venv || python3 -m venv venv
fi

# 2. Activate it
source venv/bin/activate

# 3. Install dependencies
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r backend/requirements.txt

# 4. Ensure .env exists
if [ ! -f ".env" ]; then
    echo "No .env found — copying .env.example to .env"
    cp .env.example .env
    echo ">> Please edit .env and add your GEMINI_API_KEY / OPENAI_API_KEY before continuing."
fi

# 5. Launch backend (FastAPI/uvicorn) in the background
echo "Starting FastAPI backend on http://localhost:8000 ..."
(cd backend && uvicorn main:app --host 0.0.0.0 --port 8000 --reload) &
BACKEND_PID=$!

# Give the backend a moment to boot
sleep 3

# 6. Launch frontend (Streamlit) in the foreground
echo "Starting Streamlit frontend on http://localhost:8501 ..."
streamlit run frontend/app.py --server.port 8501

# 7. Clean up backend process when Streamlit exits
kill $BACKEND_PID
