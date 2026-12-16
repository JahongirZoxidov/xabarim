import base64, re, sqlite3
from datetime import datetime, timezone
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from chat.models import User, Room, Member, Message, Report
from chat.views import valid_login, pair


class Command(BaseCommand):
    help = "Eski aloqa.db bazasidan yangi bo‘sh bazaga nusxalash"

    def add_arguments(self, p):
        p.add_argument("source", type=Path)

    @transaction.atomic
    def handle(self, source, **options):
        if User.objects.exists() or Room.objects.exists():
            raise CommandError("Import faqat bo‘sh bazaga bajariladi.")
        if not source.is_file():
            raise CommandError("Manba fayl topilmadi.")
        db = sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN")
            users = {}
            rooms = {}
            for row in db.execute("select * from users"):
                v = row["u"]
                p = row["p"]
                if not valid_login(v) or not re.fullmatch("[a-f0-9]{96}", p):
                    raise CommandError("Login yoki parol formati noto‘g‘ri")
                hashed = (
                    "pbkdf2_sha256$500000$"
                    + p[:32]
                    + "$"
                    + base64.b64encode(bytes.fromhex(p[32:])).decode()
                )
                photo = row["photo"] or ""
                if not re.fullmatch("data:image/jpeg;base64,[a-zA-Z0-9+/=]+", photo):
                    photo = ""
                users[v] = User.objects.create(
                    username=v,
                    password=hashed,
                    first_name=row["n"],
                    bio=row["bio"],
                    photo=photo,
                    is_active=not row["banned"],
                )
            for x in db.execute("select * from chats"):
                c = x["id"]
                owner = users[x["owner"]] if x["owner"] else None
                members = list(db.execute("select * from members where c=?", (c,)))
                if not owner and len(members) != 2:
                    raise CommandError("Shaxsiy chat a’zolari soni xato")
                key = None if owner else pair(*(users[m["u"]] for m in members))
                room = rooms[c] = Room.objects.create(
                    id=c, title=x["title"] or "", owner=owner, pair=key
                )
                for m in members:
                    Member.objects.create(
                        room=room,
                        user=users[m["u"]],
                        role=bool(m["role"]),
                        seen=m["seen"],
                        archive=bool(m["archive"]),
                        pin=bool(m["pin"]),
                    )
            for z in db.execute("select * from msg order by id"):
                reply = z["reply"] or None
                if (
                    reply
                    and not Message.objects.filter(pk=reply, room_id=z["c"]).exists()
                ):
                    reply = None
                Message.objects.create(
                    id=z["id"],
                    room=rooms[z["c"]],
                    user=users[z["u"]],
                    text=z["t"] or "",
                    stamp=datetime.fromtimestamp(z["stamp"], timezone.utc),
                    reply_id=reply,
                    edited=bool(z["edited"]),
                    filename=z["f"] or "",
                    kind=z["kind"] or "",
                    content=z["content"],
                )
            for b in db.execute("select * from blocks"):
                users[b["u"]].blocked.add(users[b["v"]])
            for b in db.execute("select * from reports"):
                Report.objects.create(
                    sender=users[b["u"]],
                    target=users[b["v"]],
                    reason=b["t"],
                    resolved=bool(b["status"]),
                )
            self.stdout.write(
                f"{len(users)} hisob, {len(rooms)} chat, {Message.objects.count()} xabar"
            )
        except (sqlite3.Error, KeyError, IndexError) as e:
            raise CommandError(str(e))
        finally:
            db.close()
