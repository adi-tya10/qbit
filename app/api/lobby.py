import hashlib
import os
import re
import secrets
import unicodedata

from django.conf import settings
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404

from .models import Game, Player, Quiz
from .views import api, fail, limit


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def normalize(raw):
    if type(raw) != str:
        return None
    name = " ".join(unicodedata.normalize("NFKC", raw).split())
    if not re.fullmatch(r"[\w .-]{1,24}", name) or not any(c.isalnum() for c in name):
        return None
    key = "".join(
        c for c in unicodedata.normalize("NFKD", name.casefold()) if c.isalnum()
    )
    simple = key.translate(str.maketrans("013457", "oieast"))
    blocked = "fuck,shit,bitch,asshole,cunt,nigger,faggot,whore,sex,slut,madarchod,bhenchod,behenchod,chutiya,gandu,bsdk"
    if any(
        word and word in simple
        for word in (blocked + "," + os.getenv("BLOCK_WORDS", "").casefold()).split(",")
    ):
        return None
    return name, key


@api("GET POST")
def games(req):
    if req.method == "POST":
        if type(req.payload.get("quiz")) != int:
            return fail("Choose a quiz")
        quiz = get_object_or_404(Quiz, id=req.payload["quiz"], owner=req.user)
        with transaction.atomic():
            for _ in range(100):
                pin = f"{secrets.randbelow(1000000):06}"
                if (
                    not Game.objects.filter(pin=pin)
                    .exclude(phase__in=["podium", "cancelled"])
                    .exists()
                ):
                    g = Game.objects.create(owner=req.user, pin=pin, quiz=quiz.body)
                    return {"id": str(g.id), "pin": pin}
        return fail("Try hosting again", 503)
    return [
        dict(
            id=str(g.id),
            title=g.quiz["title"],
            phase=g.phase,
            pin=g.pin,
            created=g.created.isoformat(),
            players=g.n,
        )
        for g in Game.objects.filter(owner=req.user)
        .annotate(n=Count("player"))
        .order_by("-created")
    ]


@api("DELETE")
def game_detail(req, gid):
    g = get_object_or_404(Game, id=gid, owner=req.user)
    g.delete()
    return {}


@api("POST", False)
def join(req):
    if limit(req, "joins", 500):
        return fail("Join limit reached. Try in one minute.", 429)
    pin = req.payload["pin"]
    avatar = req.payload.get("avatar", 0)
    label = normalize(req.payload["name"])
    if (
        type(pin) != str
        or not re.fullmatch("[0-9]{6}", pin)
        or type(avatar) != int
        or not 0 <= avatar < 24
    ):
        return fail("Check PIN and name")
    if not label:
        return fail("Pick another name (1–24 letters or numbers)")
    name, key = label
    token = secrets.token_urlsafe(32)
    with transaction.atomic():
        g = Game.objects.filter(pin=pin, phase="lobby", locked=False).first()
        if not g:
            if limit(req, "invalid", 30):
                return fail("Too many attempts", 429)
            return fail("Lobby unavailable or locked", 409)
        # The IMMEDIATE transaction reserves SQLite's writer before the
        # count. Concurrent joins cannot take the last seat twice.
        if g.player_set.count() >= settings.ROOM_CAPACITY:
            return fail(
                f"Room full. All {settings.ROOM_CAPACITY} places are taken.", 409
            )
        if Player.objects.filter(game=g, normalized=key).exists():
            return fail("Name taken", 409)
        p = Player.objects.create(
            game=g, name=name, normalized=key, avatar=avatar, token_hash=digest(token)
        )
    from .live import joins

    transaction.on_commit(lambda: joins.put(str(g.id)))
    return dict(id=str(g.id), token=token, player=p.id)
