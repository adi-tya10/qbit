import asyncio
import json
import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from queue import Empty, SimpleQueue

from channels.db import database_sync_to_async as db
from channels.generic.websocket import AsyncWebsocketConsumer
from django.conf import settings
from django.contrib.auth import get_user
from django.contrib.sessions.backends.db import SessionStore
from django.db import connections, transaction
from django.http import HttpRequest

from .game import advance, details, expire, now, submit
from .lobby import digest
from .models import Game, Player

# Keep the SQLite handle on one dedicated thread so idle timer ticks
# don't repeatedly open and checkpoint the database. Socket auth and
# HTTP handlers keep Django's normal connection lifecycle.
db_thread = ThreadPoolExecutor(1, thread_name_prefix="game-db")


async def room_db(fn, *args):
    return await asyncio.get_running_loop().run_in_executor(db_thread, fn, *args)


async def shutdown_db():
    await room_db(connections.close_all)
    db_thread.shutdown(wait=True)


joins = SimpleQueue()
answer_ready = asyncio.Event()
pending = defaultdict(list)
rooms = defaultdict(set)
dirty = set()
log = logging.getLogger("buzzerly")


def user_id(session):
    if session:
        r = HttpRequest()
        r.session = SessionStore(session_key=session)
        user = get_user(r)
        if user.is_staff:
            return user.id
    from .views import host_user

    owner = host_user()
    return owner.id if owner else None


@db
def identify(gid, d, session):
    if d.get("type") == "host":
        owner = user_id(session)
        if owner and Game.objects.filter(id=gid, owner_id=owner).exists():
            return 0
    if d.get("type") == "player" and type(d.get("token")) == str:
        return (
            Player.objects.filter(game_id=gid, token_hash=digest(d["token"]))
            .values_list("id", flat=True)
            .first()
        )


@db
@transaction.atomic
def control(gid, d, session):
    g = Game.objects.filter(id=gid, owner_id=user_id(session)).first()
    if not g:
        return "Sign in again"
    t = d.get("type")
    if g.phase == "lobby" and t == "lock" and type(d.get("locked")) == bool:
        g.locked = d["locked"]
    elif (
        g.phase == "lobby"
        and t == "remove"
        and type(d.get("player")) == int
        and 0 < d["player"] < 2**63
    ):
        Player.objects.filter(game=g, pk=d["player"]).delete()
    elif g.phase == "lobby" and t == "cancel":
        g.phase = "cancelled"
    else:
        error = advance(g, t, d.get("idx"))
        if error:
            return error
    g.save()


def snapshot(gid):
    g = Game.objects.get(pk=gid)
    roster = list(g.player_set.values("id", "name", "avatar"))
    base = dict(
        type="state",
        phase=g.phase,
        idx=g.idx,
        count=len(roster),
        size=len(g.quiz["questions"]),
        started=g.started,
        deadline=g.deadline,
        pin=g.pin,
    )
    host = dict(**base, title=g.quiz["title"], locked=g.locked)
    if g.phase == "lobby":
        host.update(roster=roster, capacity=settings.ROOM_CAPACITY)
    phones = {p["id"]: dict(**base, me=dict(**p, total=0)) for p in roster}
    if g.phase == "question" and g.idx > 0:
        from django.db.models import Sum
        from .models import Answer

        for row in (
            Answer.objects.filter(player__game=g, idx__lt=g.idx)
            .values("player_id")
            .annotate(s=Sum("cents"))
        ):
            if row["player_id"] in phones:
                phones[row["player_id"]]["me"]["total"] = row["s"] / 100
    details(g, roster, host, phones)
    return host, phones


async def push(gid):
    if not rooms.get(gid):
        return
    # A socket authenticated while reading SQLite belongs to the next
    # generation. Comparing it to an older roster would falsely evict it.
    recipients = tuple(rooms[gid])
    host, phones = await room_db(snapshot, gid)
    for peer in recipients:
        if peer not in rooms.get(gid, ()):
            continue
        packet = host if peer.pid == 0 else phones.get(peer.pid)
        if packet is None:
            await peer.close(code=4403)
        else:
            if peer.last != packet:
                out = json.dumps(dict(**packet, now=now()), separators=(",", ":"))
                peer.last = packet
                if peer.queue.full():
                    peer.queue.get_nowait()
                peer.queue.put_nowait(out)


async def engine():
    sweep = 0
    while True:
        try:
            # HTTP handlers enqueue committed joins from Django request threads.
            # Only the event loop touches the socket registry and dirty set.
            for _ in range(1024):
                try:
                    dirty.add(joins.get_nowait())
                except Empty:
                    break
            cutoff = now()
            answer_ready.clear()
            for gid in list(pending):
                items = pending.pop(gid)
                try:
                    errors = await room_db(submit, gid, [a for a, f in items])
                    for (_, f), error in zip(items, errors):
                        if not f.done():
                            f.set_result(error)
                except Exception:
                    log.exception("Answer batch")
                    for _, f in items:
                        if not f.done():
                            f.set_result("Retry answer")
                dirty.add(gid)
            try:
                dirty.update(await room_db(expire, cutoff))
            except Exception:
                log.exception("Expire tick")
            if now() > sweep:
                dirty.update(rooms)
                sweep = now() + 3000
            for gid in list(dirty):
                dirty.discard(gid)
                try:
                    await push(gid)
                except Exception:
                    log.exception("Push failed for %s", gid)
        except Exception:
            log.exception("Room update")
        # Wake on the first answer. Briefly group simultaneous taps into one write.
        try:
            async with asyncio.timeout(0.015 if rooms else 0.05):
                await answer_ready.wait()
            await asyncio.sleep(0.004)
        except TimeoutError:
            pass


class Live(AsyncWebsocketConsumer):
    async def dispatch(self, message):
        # Authenticated phone frames only enqueue attempts or echo a clock.
        # Avoid one thread hop per tap. The batch worker owns all ORM access
        # here, including closing its own connection at shutdown.
        if message["type"] == "websocket.receive" and getattr(self, "pid", None):
            return await self.websocket_receive(message)
        return await super().dispatch(message)

    async def connect(self):
        self.gid = str(self.scope["url_route"]["kwargs"]["gid"])
        self.pid = None
        self.last = None
        self.rate = []
        self.queue = asyncio.Queue(3)
        self.session = self.scope["cookies"].get(settings.SESSION_COOKIE_NAME)
        self.sender = asyncio.create_task(self.flush())
        await self.accept()

    async def flush(self):
        try:
            while True:
                await self.send(
                    text_data=await asyncio.wait_for(self.queue.get(), 5)
                    if self.pid is None
                    else await self.queue.get()
                )
        except asyncio.TimeoutError:
            await self.close(code=4408)
        except OSError:
            pass

    async def disconnect(self, code):
        self.sender.cancel()
        if self.gid in rooms:
            rooms[self.gid].discard(self)
            if not rooms[self.gid]:
                rooms.pop(self.gid, None)

    async def write(self, **data):
        await self.send(text_data=json.dumps(data))

    async def receive(self, text_data=None, bytes_data=None):
        stamp = now()
        self.rate = [x for x in self.rate if x > stamp - 1000] + [stamp]
        if (
            len(self.rate) > (40 if self.pid == 0 else 15)
            or not text_data
            or len(text_data) > 1024
        ):
            return await self.close(code=4400)
        try:
            d = json.loads(text_data)
        except (ValueError, RecursionError):
            return await self.close(code=4400)
        if not isinstance(d, dict):
            return await self.close(code=4400)
        if self.pid is None:
            self.pid = await identify(self.gid, d, self.session)
            if self.pid is None:
                return await self.close(code=4403)
            rooms[self.gid].add(self)
            dirty.add(self.gid)
            return
        if d.get("type") == "ping" and type(d.get("at")) == int:
            if self.pid == 0 and not await db(user_id)(self.session):
                return await self.close(code=4403)
            return await self.write(type="pong", at=d["at"], now=stamp)
        if self.pid == 0:
            error = await control(self.gid, d, self.session)
            if not error:
                dirty.add(self.gid)
                return
        elif d.get("type") == "answer":
            f = asyncio.get_running_loop().create_future()
            pending[self.gid].append(((self.pid, d, stamp), f))
            answer_ready.set()
            error = await f
            if not error:
                return await self.write(type="ack", idx=d["idx"], choice=d["choice"])
        else:
            error = "Host only"
        await self.write(type="error", message=error)
