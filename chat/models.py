from django.db import models as m
from django.contrib.auth.models import AbstractUser
from django.utils.crypto import salted_hmac
from django.utils.timezone import now


class User(AbstractUser):
    def __str__(self):
        return self.username

    def _get_session_auth_hash(self, secret=None):
        return salted_hmac(
            "chat.User.session",
            f"{self.password}:{self.version}",
            secret=secret,
            algorithm="sha256",
        ).hexdigest()

    photo = m.TextField(blank=True)
    bio = m.CharField(max_length=150, blank=True)
    active_at = m.DateTimeField(null=True, blank=True)
    version = m.PositiveIntegerField(default=0)
    blocked = m.ManyToManyField("self", symmetrical=False, blank=True)

    @property
    def name(self):
        return self.first_name or self.username


class Room(m.Model):
    title = m.CharField(max_length=60, blank=True)
    owner = m.ForeignKey(User, on_delete=m.PROTECT, null=True, blank=True)
    pair = m.CharField(max_length=100, unique=True, null=True, blank=True)

    def __str__(self):
        return self.title or self.pair or str(self.pk)


class Member(m.Model):
    room = m.ForeignKey(Room, on_delete=m.CASCADE, related_name="members")
    user = m.ForeignKey(User, on_delete=m.CASCADE)
    seen = m.PositiveBigIntegerField(default=0)
    pin = m.BooleanField(default=False)
    archive = m.BooleanField(default=False)
    muted = m.BooleanField(default=False)
    role = m.BooleanField(default=False)
    typing = m.DateTimeField(null=True)

    class Meta:
        unique_together = ("room", "user")


class Message(m.Model):
    room = m.ForeignKey(Room, on_delete=m.CASCADE, related_name="messages")
    user = m.ForeignKey(User, on_delete=m.PROTECT)
    text = m.TextField(blank=True)
    stamp = m.DateTimeField(default=now)
    reply = m.ForeignKey("self", on_delete=m.SET_NULL, null=True)
    edited = m.BooleanField(default=False)
    filename = m.CharField(max_length=200, blank=True)
    kind = m.CharField(max_length=120, blank=True)
    content = m.BinaryField(null=True)

    class Meta:
        indexes = [m.Index(fields=["room", "id"])]


class Report(m.Model):
    sender = m.ForeignKey(User, on_delete=m.CASCADE, related_name="+")
    target = m.ForeignKey(User, on_delete=m.CASCADE)
    reason = m.TextField()
    resolved = m.BooleanField(default=False)
    stamp = m.DateTimeField(default=now)


class Signal(m.Model):
    recipient = m.ForeignKey(User, on_delete=m.CASCADE)
    room = m.ForeignKey(Room, on_delete=m.CASCADE)
    data = m.TextField()
    stamp = m.DateTimeField(default=now, db_index=True)
