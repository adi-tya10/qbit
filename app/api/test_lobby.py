from unittest.mock import patch

from django.test import TestCase

from .models import Game, Player, User


class Lobby(TestCase):
    def setUp(self):
        self.g = Game.objects.create(
            owner=User.objects.create(username="A"), pin="012345", quiz={}
        )

    def join(self, name="ABC", avatar=23):
        return self.client.post(
            "/api/join",
            dict(name=name, pin=self.g.pin, avatar=avatar),
            content_type="application/json",
        )

    def test_names(self):
        self.assertEqual(self.join().status_code, 200)
        self.assertEqual(self.join(" a.B C ").status_code, 409)
        self.assertEqual(self.join("ＡＢＣ").status_code, 409)
        for name in ["", "   ", "Sh1t", "F.u.c.k", "<svg>", "a" * 25, 5]:
            self.assertEqual(self.join(name).status_code, 400)
        for avatar in [24, -1, True, "1"]:
            self.assertEqual(self.join("B", avatar).status_code, 400)
        self.assertEqual(Player.objects.count(), 1)

    def test_capacity_and_released_seat(self):
        Player.objects.bulk_create(
            [
                Player(
                    game=self.g,
                    name=f"Seat{i}",
                    normalized=f"seat{i}",
                    avatar=0,
                    token_hash=str(i),
                )
                for i in range(199)
            ]
        )
        self.assertEqual(self.join("Last").status_code, 200)
        r = self.join("Extra")
        self.assertEqual(r.status_code, 409)
        self.assertIn("Room full", r.json()["error"])
        self.g.player_set.filter(name="Last").delete()
        self.assertEqual(self.join("Replacement").status_code, 200)
        self.assertEqual(self.g.player_set.count(), 200)

    def test_lock(self):
        self.g.locked = True
        self.g.save()
        self.assertEqual(self.join().status_code, 409)

    @patch("api.lobby.limit", return_value=True)
    def test_rate(self, _):
        self.assertEqual(self.join().status_code, 429)


from django.test import SimpleTestCase


class Broadcast(SimpleTestCase):
    async def test_join_during_snapshot(self):
        import asyncio
        from unittest.mock import AsyncMock

        from . import live

        old = AsyncMock(pid=1)
        old.queue = asyncio.Queue()
        new = AsyncMock(pid=2)
        live.rooms["race"].add(old)

        async def delayed(*args):
            live.rooms["race"].add(new)
            return dict(phase="lobby", idx=0, count=1, deadline=None), {1: {"count": 1}}

        try:
            with patch.object(live, "room_db", delayed):
                await live.push("race")
            new.close.assert_not_awaited()
            self.assertEqual(old.queue.qsize(), 1)
        finally:
            live.rooms.pop("race", None)
