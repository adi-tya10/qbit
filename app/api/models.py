import uuid

from django.contrib.auth.models import User
from django.db import models as m


class Image(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4)
    owner = m.ForeignKey(User, on_delete=m.CASCADE)
    data = m.BinaryField()


class Quiz(m.Model):
    owner = m.ForeignKey(User, on_delete=m.CASCADE)
    body = m.JSONField()
    version = m.PositiveIntegerField(default=1)
    updated = m.DateTimeField(auto_now=True)


class Game(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4)
    owner = m.ForeignKey(User, on_delete=m.CASCADE)
    pin = m.CharField(max_length=6)
    quiz = m.JSONField()
    created = m.DateTimeField(auto_now_add=True)
    phase = m.CharField(max_length=12, default="lobby")
    locked = m.BooleanField(default=False)
    idx = m.PositiveIntegerField(default=0)
    started = m.BigIntegerField(null=True)
    deadline = m.BigIntegerField(null=True, db_index=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["pin"],
                condition=~m.Q(phase__in=["podium", "cancelled"]),
                name="active_pin",
            ),
            m.CheckConstraint(
                condition=(
                    m.Q(
                        phase__in=["countdown", "question", "reveal", "board"],
                        deadline__isnull=False,
                    )
                    | m.Q(
                        phase__in=["lobby", "podium", "cancelled"],
                        deadline__isnull=True,
                    )
                ),
                name="timed_phase",
            ),
        ]


class Player(m.Model):
    game = m.ForeignKey(Game, on_delete=m.CASCADE)
    name = m.CharField(max_length=24)
    normalized = m.CharField(max_length=64)
    avatar = m.PositiveSmallIntegerField()
    token_hash = m.CharField(max_length=64, unique=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["game", "normalized"], name="unique_nickname"),
            m.CheckConstraint(condition=m.Q(avatar__lt=24), name="avatar_range"),
        ]


class Answer(m.Model):
    player = m.ForeignKey(Player, on_delete=m.CASCADE)
    idx = m.PositiveIntegerField()
    choice = m.PositiveSmallIntegerField()
    correct = m.BooleanField()
    cents = m.PositiveBigIntegerField()
    ms = m.PositiveIntegerField()

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["player", "idx"], name="one_answer"),
            m.CheckConstraint(condition=m.Q(choice__lt=4), name="choice_range"),
        ]
