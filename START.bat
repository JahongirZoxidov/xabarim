@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 py -3 -m venv .venv || python -m venv .venv || goto fail
)
.venv\Scripts\python.exe -c "import fastapi,uvicorn,python_multipart,websockets" 2>nul || .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
start "" /b cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8080/"
.venv\Scripts\python.exe server.py
:fail
pause
