@echo off
cd /d "%~dp0"
start "" http://localhost:8600
.venv\Scripts\python -m uvicorn live.server:app --port 8600
