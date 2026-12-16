"""PythonAnywhere Web → WSGI configuration file."""

import os
import sys

project = "/home/xabarim/mysite/XabarimDjango"
sys.path.insert(0, project)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ["XABARIM_HTTPS"] = "1"
from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
