@'
# DRISTIROAD

AI-based traffic accident detection from CCTV footage.

Pipeline: OpenCV frame extraction, YOLO detection, ByteTrack tracking, accident analysis, FastAPI backend (REST + WebSocket), incident database and evidence storage, admin dashboard.

## Setup (Windows)

    py -3.14 -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
'@ | Set-Content README.md -Encoding utf8