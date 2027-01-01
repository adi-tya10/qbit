import os

from django.core.management.base import BaseCommand

from api.models import Quiz, User
from api.views import valid


class Command(BaseCommand):
    help = "Create a beginner C programming quiz for the configured host"

    def handle(self, **options):
        host = User.objects.get(username=os.getenv("ADMIN_USER", "admin"))
        if Quiz.objects.filter(owner=host).exists():
            self.stdout.write("Host already has quizzes; skipping demo seed")
            return
        items = [
            (
                "Which header declares printf?",
                ["stdio.h", "math.h", "stdlib.h", "string.h"],
                [0],
            ),
            ("What is the value of 17 % 5?", ["3", "2", "1", "0"], [1]),
            (
                "Which operator compares two integers for equality?",
                ["=", "!=", "==", "<="],
                [2],
            ),
            (
                'What does this print?\nint x = 5; printf("%d", x / 2);',
                ["2.5", "3", "5", "2"],
                [3],
            ),
            (
                "Which index selects the first element of int a[8]?",
                ["0", "1", "7", "8"],
                [0],
            ),
            (
                "How many times does this loop run?\nfor (int i = 1; i <= 5; i += 2) { }",
                ["2", "3", "4", "5"],
                [1],
            ),
            (
                "Pick a valid C identifier.",
                ["1score", "my-score", "score_1", "totalMarks"],
                [2, 3],
            ),
            (
                "Which loop always executes its body at least once when entered?",
                ["for", "while", "do ... while", "None"],
                [2],
            ),
            (
                "Which expression gives the address of variable x?",
                ["*x", "&x", "x++", "!x"],
                [1],
            ),
            ("What is sizeof(char) in C bytes?", ["1", "2", "4", "8"], [0]),
        ]
        body = dict(
            title="Code Storm · C Fundamentals",
            speed=False,
            questions=[
                dict(text=t, options=o, correct=c, marks=100, seconds=15, image=None)
                for t, o, c in items
            ],
        )
        if not valid(body, host):
            raise ValueError("Invalid quiz")
        quiz, created = Quiz.objects.get_or_create(owner=host, body=body)
        self.stdout.write(f"Quiz {quiz.pk} ready ({len(items)} questions)")
