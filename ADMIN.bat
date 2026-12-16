@echo off
cd /d "%~dp0"
set /p LOGIN=Login: 
.venv\Scripts\python.exe server.py admin "%LOGIN%"
pause
