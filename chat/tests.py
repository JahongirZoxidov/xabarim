from django.test import TestCase, Client, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command, CommandError
from django.core.cache import cache
from .models import User, Message, Room, Member
import sqlite3, tempfile, hashlib
from pathlib import Path


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class MessengerTests(TestCase):
    def setUp(self):
        cache.clear()
        self.a, self.b, self.c = [Client() for _ in range(3)]
        for client, name in zip([self.a, self.b, self.c], ["ali", "vali", "gul"]):
            self.post(client, "register", v=name, p="Udt73txib99")
        self.room = self.post(self.a, "direct", v="vali")["id"]

    def post(self, client, action, status=200, **data):
        data.setdefault("c", getattr(self, "room", 0))
        out = client.post("/api/" + action, data)
        self.assertEqual(out.status_code, status, out.content[:200])
        return out.json() if status == 200 else None

    def test_auth_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post("/api/register").status_code, 403)
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/health").status_code, 200)
        self.post(Client(), "state", 401)
        self.assertEqual(self.a.get("/admin/").status_code, 302)

    def test_private(self):
        self.assertEqual(self.room, self.post(self.b, "direct", v="ali")["id"])
        self.post(self.a, "send", t="Salom")
        i = Message.objects.get().pk
        self.assertEqual(self.post(self.b, "state")["chats"][0]["count"], 1)
        self.post(self.c, "history", 400)
        self.post(self.c, "send", 400, t="test")
        self.post(self.b, "edit", 400, i=i, t="x")
        self.post(self.b, "delete", 400, i=i)
        self.post(self.a, "edit", i=i, t="Yangi")
        self.post(self.b, "history", i=i)
        self.assertEqual(self.post(self.a, "history")["seen"], i)
        self.post(self.b, "send", i=i, t="Javob")
        self.post(self.a, "delete", i=i)
        self.assertIsNone(Message.objects.get().reply_id)

    def test_group(self):
        c = self.post(self.a, "group", v="vali", t="Dars")["id"]
        self.post(self.b, "add", 400, c=c, v="gul")
        self.post(self.a, "role", c=c, v="vali")
        self.post(self.b, "add", c=c, v="gul")
        self.post(self.b, "kick", 400, c=c, v="ali")
        self.post(self.a, "kick", c=c, v="gul")
        self.post(self.c, "history", 400, c=c)
        self.post(self.a, "transfer", c=c, v="vali")
        self.post(self.a, "leave", c=c)
        self.post(self.a, "history", 400, c=c)

    def test_files(self):
        self.post(self.a, "send", 400, file=SimpleUploadedFile("x.png", b"bad"))
        self.post(self.a, "send", file=SimpleUploadedFile("x.pdf", b"%PDF-test"))
        i = Message.objects.get().pk
        self.assertEqual(self.b.get("/media/" + str(i)).content, b"%PDF-test")
        self.assertEqual(self.c.get("/media/" + str(i)).status_code, 403)
        g = self.post(self.c, "direct", v="vali")["id"]
        self.post(self.c, "forward", 400, i=i, c=g)
        self.post(self.b, "forward", i=i, c=g)
        self.assertEqual(self.post(self.c, "history", c=g)["messages"][0]["f"], "x.pdf")

    def test_block_and_call(self):
        self.post(self.a, "signal", data='{"token":"abc","end":true}')
        self.assertEqual(len(self.post(self.b, "state")["signals"]), 1)
        self.assertEqual(self.post(self.b, "state")["signals"], [])
        self.post(self.b, "block", v="ali")
        for client in (self.a, self.b):
            self.post(client, "send", 400, t="test")
            self.post(client, "signal", 400, data="{}")
        self.post(self.b, "block", v="ali")
        self.post(self.a, "send", t="ok")

    def test_preferences(self):
        for a in ("archive", "pin", "muted"):
            self.post(self.a, a)
        self.post(self.a, "profile", t="Alisher", bio="Test")
        self.post(self.a, "report", v="vali", t="test")
        self.post(self.a, "typing")
        self.assertIn("ali", self.post(self.b, "state")["chats"][0]["typing"])
        self.assertTrue(self.post(self.a, "state")["chats"][0]["muted"])
        self.assertFalse(self.post(self.b, "state")["chats"][0]["muted"])

    def test_password(self):
        b = Client()
        self.post(b, "login", v="ali", p="Udt73txib99")
        self.post(self.a, "password", old="Udt73txib99", p="Secret567XXX")
        self.post(b, "state", 401)
        self.post(b, "login", v="ali", p="Secret567XXX")
        self.post(self.a, "allout")
        self.post(b, "state", 401)

    def test_admin(self):
        x = User.objects.get(username="ali")
        x.is_staff = x.is_superuser = True
        x.save()
        self.assertEqual(self.a.get("/admin/").status_code, 200)
        self.assertEqual(self.a.get("/admin/chat/user/").status_code, 200)
        self.assertEqual(self.b.get("/admin/chat/user/").status_code, 302)


class LegacyTest(TestCase):
    def test_restore(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "old.db"
            db = sqlite3.connect(path)
            db.executescript(
                """create table users(u,p,n,banned,photo,bio);
   create table chats(id,title,owner);
   create table members(c,u,seen,pin,archive,role);
   create table msg(id,c,u,t,stamp,reply,edited,f,kind,content);
   create table blocks(u,v);
   create table reports(u,v,t,status);
   insert into chats values(1,'',null);
   insert into members values(1,'ali',1,0,0,0),(1,'vali',0,1,0,0);
   insert into msg values(1,1,'ali','Salom',123456789,0,0,'a.pdf','application/pdf',x'25504446');"""
            )
            salt = "ab" * 16
            p = (
                salt
                + hashlib.pbkdf2_hmac(
                    "sha256", b"Oldpass234", salt.encode(), 500000
                ).hex()
            )
            for v in ("ali", "vali"):
                db.execute("insert into users values(?,?,?,0,'','')", (v, p, v))
            db.commit()
            db.close()
            before = path.read_bytes()
            call_command("import_aloqa", str(path))
            self.assertTrue(self.client.login(username="ali", password="Oldpass234"))
            self.assertEqual(Message.objects.get().text, "Salom")
            self.assertEqual(self.client.get("/media/1").content, b"%PDF")
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(CommandError):
                call_command("import_aloqa", str(path))
