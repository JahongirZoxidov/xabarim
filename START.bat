@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 py -3 -m venv .venv || python -m venv .venv || goto fail
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt || goto fail
python manage.py migrate || goto fail
python manage.py collectstatic --noinput || goto fail
start "" http://127.0.0.1:8000/
python manage.py runserver --nostatic 127.0.0.1:8000
:fail
pause
