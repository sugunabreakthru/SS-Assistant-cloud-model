#!/bin/bash
# Sakthi Sugars AI Assistant - Backend Startup Script
cd "$(dirname "$0")"

# Activate Python Virtual Environment
if [ -d "venv" ]; then
    source venv/bin/activate
elif [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# Ensure OpenSSL 3 is available to Microsoft ODBC Driver on macOS
export DYLD_LIBRARY_PATH="/opt/homebrew/opt/openssl@3/lib:${DYLD_LIBRARY_PATH}"

echo "Starting Sakthi Sugars AI Assistant Backend..."
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
