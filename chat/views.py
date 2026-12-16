import base64, io, json, re, hashlib, zipfile
from datetime import timedelta
from pathlib import Path
from PIL import Image
from django.conf import settings
from django.contrib.auth import login, logout, authenticate, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError, ObjectDoesNotExist
from django.db import transaction, IntegrityError
from django.db.models import Q, F, Count, Max, Prefetch
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render
from django.utils.timezone import now
from django.utils.http import content_disposition_header
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from .models import User, Message, Member, Room, Signal, Report


@never_cache
@ensure_csrf_cookie
def home(r):
    return render(r, "index.html")


def health(r):
    return JsonResponse({"status": "ok", "service": "Xabarim"})


class Invalid(Exception):
    pass


def check(ok, msg="Ruxsat yo‘q"):
    if not ok:
        raise Invalid(msg)


def allowed(a, b):
    return (
        not a.blocked.filter(pk=b.pk).exists()
        and not b.blocked.filter(pk=a.pk).exists()
    )


def valid_login(v):
    return bool(re.fullmatch(r"[a-z0-9_]{3,30}", v))


def check_password(p, u):
    check(8 <= len(p) <= 128, "Parol 8–128 belgidan iborat bo‘lsin")
    try:
        validate_password(p, u)
    except ValidationError:
        raise Invalid(
            "Kuchliroq parol tanlang. Login va oddiy raqamlardan foydalanmang."
        )


def rate(key, limit):
    if not cache.add(key, 1, 60):
        check(cache.incr(key) <= limit, "So‘rovlar ko‘p. Bir daqiqa kuting.")


def image_type(data):
    try:
        with Image.open(io.BytesIO(data)) as im:
            check(im.width * im.height <= 24000000, "Rasm juda katta")
            fmt = im.format
            im.verify()
            return fmt
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        raise Invalid("Rasm buzilgan")


def file_info(file):
    check(0 < file.size <= 15 * 1024**2, "Fayl hajmi 1 baytdan 15 MiB gacha bo‘lsin")
    data = file.read()
    name = Path(file.name).name[-180:]
    ext = name.rsplit(".", 1)[-1].lower()
    types = {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp",
        "pdf": "application/pdf",
        "mp4": "video/mp4",
        "webm": "audio/webm",
        "m4a": "audio/mp4",
        "mp3": "audio/mpeg",
        "wav": "audio/wav",
        "ogg": "audio/ogg",
        "docx": "application/octet-stream",
    }
    kind = types.get(ext)
    check(kind, "Format qo‘llanmaydi")
    if kind.startswith("image"):
        good = image_type(data) == kind.split("/")[1].upper()
    elif ext == "docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                good = "word/document.xml" in z.namelist()
        except zipfile.BadZipFile:
            good = False
    elif ext == "pdf":
        good = data.startswith(b"%PDF-")
    elif ext in ["mp4", "m4a"]:
        good = data[4:8] == b"ftyp"
    elif ext == "webm":
        good = data.startswith(bytes.fromhex("1a45dfa3"))
    elif ext == "wav":
        good = data.startswith(b"RIFF") and data[8:12] == b"WAVE"
    elif ext == "ogg":
        good = data.startswith(b"OggS")
    else:
        good = (
            data.startswith(b"ID3")
            or data[0] == 255
            and len(data) > 1
            and data[1] & 224 == 224
        )
    check(good, "Fayl tarkibi formatiga mos kelmadi")
    return dict(filename=name, kind=kind, content=data)


@never_cache
def media(r, pk):
    if not r.user.is_authenticated:
        return HttpResponse(status=403)
    m = Message.objects.filter(pk=pk, room__members__user=r.user).first()
    if not m or not m.content:
        return HttpResponse(status=403)
    safe = {
        "video/mp4",
        "image/jpeg",
        "image/png",
        "image/webp",
        "audio/webm",
        "audio/mp4",
        "audio/mpeg",
        "audio/ogg",
        "audio/wav",
    }
    kind = m.kind if m.kind in safe else "application/octet-stream"
    out = HttpResponse(bytes(m.content), content_type=kind)
    out["Content-Disposition"] = content_disposition_header(
        kind not in safe, m.filename
    )
    out["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return out


def state(u):
    stamp = now()
    if not u.active_at or u.active_at < stamp - timedelta(seconds=12):
        User.objects.filter(pk=u.pk).update(active_at=stamp)
    blocked = list(u.blocked.values_list("username", flat=True))
    hidden = blocked + list(
        User.objects.filter(blocked=u).values_list("username", flat=True)
    )
    users = []
    online = []
    for x in User.objects.filter(is_active=True):
        if not valid_login(x.username):
            continue
        users.append(dict(u=x.username, n=x.name, bio=x.bio, photo=x.photo))
        if (
            x.username not in hidden
            and x.active_at
            and x.active_at > stamp - timedelta(seconds=35)
        ):
            online.append(x.username)
    rooms = (
        Member.objects.filter(user=u)
        .select_related("room__owner")
        .annotate(
            last_id=Max("room__messages__id"),
            unread=Count(
                "room__messages",
                filter=Q(room__messages__id__gt=F("seen")) & ~Q(room__messages__user=u),
            ),
        )
        .prefetch_related(
            Prefetch("room__members", queryset=Member.objects.select_related("user"))
        )
    )
    last = (
        Message.objects.select_related("user")
        .defer("content")
        .in_bulk([m.last_id for m in rooms if m.last_id])
    )
    chats = []
    for m in rooms:
        x = m.room
        group = list(x.members.all())
        z = last.get(m.last_id)
        chats.append(
            dict(
                id=x.pk,
                title=x.title,
                owner=x.owner.username if x.owner else None,
                people=[k.user.username for k in group],
                admins=[k.user.username for k in group if k.role],
                typing=[
                    k.user.username
                    for k in group
                    if k.user_id != u.pk
                    and k.typing
                    and k.typing > stamp - timedelta(seconds=5)
                ],
                seen=m.seen,
                role=m.role,
                archive=m.archive,
                pin=m.pin,
                muted=m.muted,
                count=m.unread,
                last=(
                    dict(id=z.pk, u=z.user.username, t=z.text[:120], f=z.filename)
                    if z
                    else {}
                ),
            )
        )
    signals = []
    if Signal.objects.filter(recipient=u).exists():
        with transaction.atomic():
            for e in Signal.objects.filter(recipient=u).order_by("pk")[:20]:
                if e.stamp > stamp - timedelta(seconds=50):
                    signals.append(json.loads(e.data))
                e.delete()
    return dict(
        me=u.username,
        users=users,
        admin=u.is_superuser,
        chats=chats,
        online=online,
        blocks=blocked,
        ice=settings.ICE,
        signals=signals,
    )


@require_POST
@never_cache
def api(r, action):
    try:
        check(int(r.META.get("CONTENT_LENGTH") or 0) <= 16 * 1024**2, "Fayl juda katta")
        d = r.POST
        u = r.user
        v = d.get("v", "").strip().lower()
        t = d.get("t", "").strip()
        check(len(t) <= 4000, "Matn 4000 belgidan oshmasin")
        if action in ["login", "register"]:
            check(valid_login(v), "Login 3–30 ta lotin harfi, raqam yoki _")
            rate(
                "entry-"
                + hashlib.sha256(
                    (r.META.get("REMOTE_ADDR", "") + v).encode()
                ).hexdigest(),
                10,
            )
            p = d.get("p", "")
            check(len(p) <= 128)
            if action == "register":
                rate("reg-" + r.META.get("REMOTE_ADDR", ""), 15)
                check_password(p, User(username=v))
                u = User.objects.create_user(
                    username=v, password=p, first_name=t[:45] or v
                )
            else:
                u = authenticate(r, username=v, password=p)
            check(u, "Login yoki parol xato")
            login(r, u)
            r.session["version"] = u.version
            return JsonResponse({})
        if not u.is_authenticated:
            return HttpResponse(status=401)
        if r.session.get("version", u.version) != u.version:
            logout(r)
            return HttpResponse(status=401)
        if action == "state":
            return JsonResponse(state(u))
        if action in ("logout", "allout"):
            if action == "allout":
                User.objects.filter(pk=u.pk).update(version=F("version") + 1)
            logout(r)
            return JsonResponse({})
        if action == "password":
            rate("pass-" + str(u.pk), 10)
            check(u.check_password(d.get("old", "")), "Eski parol xato")
            check_password(d.get("p", ""), u)
            u.set_password(d["p"])
            u.save(update_fields=["password"])
            update_session_auth_hash(r, u)
            return JsonResponse({})
        c = int(d.get("c", 0))
        i = int(d.get("i", 0))
        check(0 <= c < 2**63 and 0 <= i < 2**63)
        if action == "history":
            return JsonResponse(
                history(u, c, i, min(5000, max(1, int(d.get("limit", 100)))))
            )
        rate("write-" + str(u.pk), 140)
        file = (
            file_info(r.FILES["file"]) if action == "send" and "file" in r.FILES else {}
        )
        with transaction.atomic():
            return JsonResponse(change(action, u, v, t, c, i, d, file))
    except Invalid as e:
        return HttpResponse(str(e), status=400)
    except IntegrityError:
        return HttpResponse("Login yoki yozuv allaqachon mavjud", status=409)
    except (ObjectDoesNotExist, ValueError, KeyError, OverflowError):
        return HttpResponse("Ma’lumot topilmadi yoki xato", status=400)


def history(u, c, i, limit):
    m = Member.objects.get(room_id=c, user=u)
    if i:
        check(Message.objects.filter(room_id=c, pk=i).exists())
        Member.objects.filter(pk=m.pk, seen__lt=i).update(seen=i)
    seen = min(
        Member.objects.filter(room_id=c).exclude(user=u).values_list("seen", flat=True),
        default=0,
    )
    msgs = (
        Message.objects.filter(room_id=c)
        .defer("content")
        .select_related("user")
        .order_by("-pk")[:limit]
    )
    return dict(
        seen=seen,
        messages=[
            dict(
                id=x.pk,
                u=x.user.username,
                t=x.text,
                stamp=int(x.stamp.timestamp()),
                reply=x.reply_id,
                edited=x.edited,
                f=x.filename,
                kind=x.kind,
            )
            for x in msgs
        ],
    )


def change(a, u, v, t, c, i, d, file):
    if a == "profile":
        check(t, "Ismni kiriting")
        u.first_name = t[:45]
        u.bio = d.get("bio", "")[:150]
        if "photo" in d:
            photo = d["photo"]
            check(
                len(photo) < 110000
                and photo.startswith("data:image/jpeg;base64,")
                and image_type(base64.b64decode(photo.split(",")[1], validate=True))
                == "JPEG"
            )
            u.photo = photo
        u.save(update_fields=["first_name", "bio", "photo"])
        return {}
    if a in ["direct", "group", "report", "block", "add", "kick", "role", "transfer"]:
        check(valid_login(v) and v != u.username)
        other = User.objects.get(username=v)
        if a == "report":
            check(t)
            Report.objects.create(sender=u, target=other, reason=t)
            return {}
        if a == "block":
            if u.blocked.filter(pk=other.pk).exists():
                u.blocked.remove(other)
            else:
                u.blocked.add(other)
                Signal.objects.filter(room__pair=pair(u, other)).delete()
            return {}
        if a in ["direct", "group", "add", "transfer"]:
            check(other.is_active and allowed(u, other), "Aloqa cheklangan")
        if a in ["direct", "group"]:
            if a == "direct":
                room, _ = Room.objects.get_or_create(pair=pair(u, other))
            else:
                check(t, "Guruh nomini yozing")
                room = Room.objects.create(owner=u, title=t[:60])
            Member.objects.update_or_create(
                room=room, user=u, defaults={"role": a == "group", "archive": False}
            )
            Member.objects.get_or_create(room=room, user=other)
            return {"id": room.pk}
    m = Member.objects.select_related("room").get(user=u, room_id=c)
    room = m.room
    if a in ("archive", "pin", "muted"):
        setattr(m, a, not getattr(m, a))
        m.save(update_fields=[a])
        return {}
    if a in ["leave", "kick", "add", "role", "rename", "transfer"]:
        check(room.owner_id)
        if a == "leave":
            check(room.owner_id != u.pk, "Avval guruh egasini almashtiring")
            m.delete()
            return {}
        check(m.role)
        if a == "rename":
            check(t)
            room.title = t[:60]
            room.save()
            return {}
        if a == "add":
            Member.objects.get_or_create(room=room, user=other)
            return {}
        n = Member.objects.get(room=room, user=other)
        check(other.pk != room.owner_id)
        if a == "kick":
            check(not n.role or room.owner_id == u.pk)
            n.delete()
        else:
            check(room.owner_id == u.pk)
            if a == "transfer":
                room.owner = other
                room.save()
                n.role = True
            else:
                n.role = not n.role
            n.save()
        return {}
    if a == "delete":
        msg = Message.objects.get(pk=i, room=room)
        check(msg.user_id == u.pk or (room.owner_id and m.role))
        msg.delete()
        return {}
    if not room.owner_id:
        target = room.members.exclude(user=u).get().user
        check(target.is_active and allowed(u, target), "Aloqa cheklangan")
    if a == "edit":
        check(t)
        check(
            Message.objects.filter(pk=i, user=u, room=room).update(text=t, edited=True)
        )
        return {}
    if a == "typing":
        m.typing = now()
        m.save(update_fields=["typing"])
        return {}
    if a == "signal":
        check(not room.owner_id and len(d["data"]) < 65000)
        obj = json.loads(d["data"])
        check(isinstance(obj, dict) and isinstance(obj.get("token"), str))
        Signal.objects.filter(stamp__lt=now() - timedelta(seconds=60)).delete()
        Signal.objects.create(
            room=room,
            recipient=target,
            data=json.dumps(dict(signal=c, u=u.username, data=d["data"])),
        )
        return {}
    if a == "forward":
        src = Message.objects.get(pk=i, room__members__user=u)
        Message.objects.create(
            room=room,
            user=u,
            text=("↪ " + src.text)[:4000],
            filename=src.filename,
            kind=src.kind,
            content=src.content,
        )
    else:
        check(a == "send" and (t or file))
        if i:
            check(Message.objects.filter(pk=i, room=room).exists())
        Message.objects.create(room=room, user=u, text=t, reply_id=i or None, **file)
    Member.objects.filter(pk=m.pk).update(typing=None)
    return {}


def pair(u, v):
    return ":".join(sorted([u.username, v.username]))
