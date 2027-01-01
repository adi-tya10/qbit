from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Answer, Game, Player, User


class Schema(TestCase):
    def test_unique(self):
        user = User.objects.create(username="test")
        g = Game.objects.create(owner=user, pin="123456", quiz={})
        p = Player.objects.create(
            game=g, normalized="cat", name="Cat", token_hash="a", avatar=3
        )
        a = dict(player=p, idx=0, choice=0, correct=True, cents=100, ms=1)
        Answer.objects.create(**a)
        for action in [
            lambda: Answer.objects.create(**a),
            lambda: Game.objects.create(owner=user, pin=g.pin, quiz={}),
            lambda: Player.objects.create(
                game=g, normalized="cat", name="CAT", token_hash="b", avatar=0
            ),
        ]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                action()

    def test_counter_is_per_ip(self):
        from concurrent.futures import ThreadPoolExecutor

        from django.test import RequestFactory

        from .views import limit

        req = RequestFactory().get("/", REMOTE_ADDR="192.0.2.5")
        with ThreadPoolExecutor(8) as pool:
            denied = list(pool.map(lambda i: limit(req, "test", 30), range(50)))
        self.assertEqual(sum(denied), 20)
        self.assertFalse(
            limit(RequestFactory().get("/", REMOTE_ADDR="192.0.2.6"), "test", 30)
        )
