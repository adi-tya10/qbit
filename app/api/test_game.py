from django.test import TestCase

from .game import advance, begin, details, expire, score, standings, submit
from .models import Answer, Game, Player, User
from .test_editor import sample


class Play(TestCase):
    def setUp(self):
        self.g = Game.objects.create(
            owner=User.objects.create(username="H"), pin="111111", quiz=sample(2)
        )
        self.ps = [
            Player.objects.create(
                game=self.g, name=n, normalized=n, token_hash=n, avatar=i
            )
            for i, n in enumerate("AB")
        ]
        begin(self.g, 1000)
        self.g.save()

    def hit(self, i=0, choice=0, stamp=1000, idx=0):
        return (self.ps[i].id, dict(choice=choice, idx=idx), stamp)

    def test_batch(self):
        errors = submit(
            self.g.pk, [self.hit(), self.hit(), self.hit(1, choice=1, stamp=15999)]
        )
        self.assertEqual(errors, [None, "Answer already locked", None])
        self.g.refresh_from_db()
        # Question stays open until timer expires (no early reveal).
        self.assertEqual(self.g.phase, "question")
        self.assertEqual(
            list(Answer.objects.values_list("cents", flat=True)), [10000, 0]
        )
        self.assertTrue(advance(self.g, "next", 0))
        self.g.deadline = 1
        self.g.save()
        self.assertIn(str(self.g.id), expire())
        self.g.refresh_from_db()
        self.assertEqual(self.g.phase, "board")
        self.assertIsNone(advance(self.g, "next", 0))
        self.assertEqual(self.g.idx, 1)

    def test_edges(self):
        errors = submit(
            self.g.id,
            [
                self.hit(stamp=999),
                self.hit(stamp=16000),
                self.hit(idx=1),
                self.hit(choice=-1),
                self.hit(choice=True),
                self.hit(choice=2),
                self.hit(idx=False),
            ],
        )
        self.assertTrue(all(errors))
        self.assertEqual(Answer.objects.count(), 0)
        self.assertIn(str(self.g.id), expire())
        self.g.refresh_from_db()
        self.assertEqual(self.g.phase, "board")
        self.assertTrue(submit(self.g.id, [self.hit()])[0])

    def test_scoring(self):
        q = self.g.quiz["questions"][0]
        self.assertEqual(score(q, 0, 7500, True), 7500)
        self.assertEqual(score(q, 0, 14999, False), 10000)
        self.assertEqual(score(q, 1, 0, True), 0)
        q["correct"] = [0, 1]
        self.assertEqual(score(q, 1, 0, True), 10000)

    def test_no_leak(self):
        submit(self.g.id, [self.hit()])
        phones = {p.id: {} for p in self.ps}
        host = {}
        details(self.g, [], host, phones)
        self.assertEqual(phones[self.ps[0].id], dict(options=2, choice=0))
        self.assertIsNone(phones[self.ps[1].id]["choice"])
        self.assertNotIn("correct", host["q"])

    def test_tie(self):
        submit(self.g.id, [self.hit(stamp=1005), self.hit(1)])
        ranked = standings(
            list(self.g.player_set.values("id")), list(Answer.objects.values()), 0
        )
        self.assertEqual(ranked[0]["id"], self.ps[1].id)

    def test_empty(self):
        self.g.phase = "lobby"
        self.g.player_set.all().delete()
        self.assertTrue(advance(self.g, "start", 0))
