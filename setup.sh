#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
python -m pip install --no-cache-dir -r requirements.txt
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py check
python manage.py test chat
python -c 'import pythonanywhere_wsgi; print("WSGI OK")'
