import csv
import io

from django.test import TestCase

from .models import Answer, Game, Player, User
from .test_editor import sample


class Reports(TestCase):
    def test_export(self):
        owner = User.objects.create_superuser("host")
        g = Game.objects.create(
            owner=owner, quiz=sample(2), phase="board", deadline=999999, pin="123456"
        )
        p = Player.objects.create(
            game=g, name="-Guest", normalized="guest", token_hash="a", avatar=0
        )
        Answer.objects.create(
            player=p, idx=0, choice=0, correct=True, cents=10000, ms=4
        )
        path = f"/api/reports/{g.id}"
        self.client.force_login(owner)
        self.assertEqual(self.client.get(path).status_code, 409)
        g.phase = "podium"
        g.deadline = None
        g.save()
        d = self.client.get(path).json()
        self.assertEqual(d["players"][0]["missed"], 1)
        self.assertEqual(d["questions"][0]["dist"], [1, 0])
        rows = list(
            csv.DictReader(
                io.StringIO(self.client.get(path + "/csv").content.decode("utf-8-sig"))
            )
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["Name"], "'-Guest")
        self.assertEqual(rows[1]["Outcome"], "Unanswered")
        self.client.force_login(User.objects.create_superuser("other"))
        self.assertEqual(self.client.get(path + "/csv").status_code, 404)
