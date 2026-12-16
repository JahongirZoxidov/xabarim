from django.core.management.base import BaseCommand
from django.conf import settings
from datetime import datetime
import sqlite3, os


class Command(BaseCommand):
    help = "SQLite bazasidan izchil zaxira nusxasi yaratish"

    def handle(self, **kw):
        name = settings.BASE_DIR / (
            "backup-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".sqlite3"
        )
        os.close(os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        src = sqlite3.connect(
            settings.DATABASES["default"]["NAME"].resolve().as_uri() + "?mode=ro",
            uri=True,
        )
        dest = sqlite3.connect(name)
        try:
            src.backup(dest)
        finally:
            src.close()
            dest.close()
        self.stdout.write(str(name))
