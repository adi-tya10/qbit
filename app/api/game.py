"""All mutations run in short SQLite IMMEDIATE transactions."""

import time

from django.db import transaction

from .models import Answer, Game


REVEAL_MS = 2000
BOARD_MS = 5000


def now():
    return time.time_ns() // 1000000


def begin(g, stamp):
    g.phase = "question"
    g.started = stamp
    g.deadline = stamp + g.quiz["questions"][g.idx]["seconds"] * 1000


def close(g, stamp=None):
    stamp = now() if stamp is None else stamp
    g.phase = "reveal"
    g.started = stamp
    g.deadline = stamp + REVEAL_MS


def show_board(g, stamp=None):
    stamp = now() if stamp is None else stamp
    g.phase = "board"
    g.started = stamp
    g.deadline = stamp + BOARD_MS


def next_round(g, stamp=None):
    stamp = now() if stamp is None else stamp
    if g.idx + 1 == len(g.quiz["questions"]):
        g.phase = "podium"
        g.deadline = None
    else:
        g.idx += 1
        begin(g, stamp)


def advance(g, t, idx):
    if g.phase == "lobby" and t == "start" and g.player_set.exists():
        g.locked = True
        g.phase = "countdown"
        g.started = now()
        g.deadline = g.started + 5250
    elif type(idx) != int or idx != g.idx:
        return "Stale question"
    elif g.phase == "reveal" and t == "board":
        show_board(g)
    elif g.phase == "board" and t == "next":
        next_round(g)
    else:
        return "Invalid command for this phase"


def expire(cutoff=None):
    # Don't expire a question past the timestamp of the last drained batch.
    due_ids = list(
        Game.objects.filter(deadline__lte=now() if cutoff is None else cutoff).values_list(
            "id", flat=True
        )
    )
    if not due_ids:
        return []
    changed = []
    for gid in due_ids:
        try:
            with transaction.atomic():
                g = Game.objects.filter(pk=gid).first()
                if not g or g.deadline is None or g.deadline > (now() if cutoff is None else cutoff):
                    continue
                stamp = now()
                if g.phase == "countdown":
                    begin(g, stamp)
                elif g.phase in ("question", "reveal"):
                    show_board(g, stamp)
                elif g.phase == "board":
                    next_round(g, stamp)
                else:
                    g.deadline = None
                g.save()
                changed.append(str(g.id))
        except Exception:
            import logging

            logging.getLogger("buzzerly").exception("Expire failed for game %s", gid)
    return changed


def score(q, choice, ms, speed):
    if choice not in q["correct"]:
        return 0
    full = q["marks"] * 100
    duration = q["seconds"] * 1000
    if not speed:
        return full
    return (full * (2 * duration - ms) + duration) // (2 * duration)


@transaction.atomic
def submit(gid, attempts):
    g = Game.objects.get(id=gid)
    q = g.quiz["questions"][g.idx]
    ids = set(g.player_set.values_list("id", flat=True))
    seen = set(
        Answer.objects.filter(player__game=g, idx=g.idx).values_list(
            "player_id", flat=True
        )
    )
    errors = []
    batch = []
    for pid, d, stamp in attempts:
        i = d.get("choice")
        if (
            pid not in ids
            or g.phase != "question"
            or type(d.get("idx")) != int
            or d["idx"] != g.idx
            or not g.started <= stamp < g.deadline
        ):
            errors.append("Question closed")
        elif type(i) != int or not 0 <= i < len(q["options"]):
            errors.append("Invalid answer")
        elif pid in seen:
            errors.append("Answer already locked")
        else:
            seen.add(pid)
            ms = stamp - g.started
            batch.append(
                Answer(
                    player_id=pid,
                    idx=g.idx,
                    choice=i,
                    ms=ms,
                    correct=i in q["correct"],
                    cents=score(q, i, ms, g.quiz["speed"]),
                )
            )
            errors.append(None)
    if batch:
        Answer.objects.bulk_create(batch)
    return errors


def standings(roster, answers, idx):
    people = {p["id"]: dict(**p, cents=0, elapsed=0, hits=0, wrong=0) for p in roster}

    def add(a):
        p = people[a["player_id"]]
        p["cents"] += a["cents"]
        p["elapsed"] += a["ms"]
        p["hits" if a["correct"] else "wrong"] += 1

    def ordered():
        return sorted(
            people.values(), key=lambda p: (-p["cents"], p["elapsed"], p["id"])
        )

    for a in answers:
        if a["idx"] < idx:
            add(a)
    prev = {p["id"]: i for i, p in enumerate(ordered(), 1)}
    for a in answers:
        if a["idx"] == idx:
            add(a)
    ranked = ordered()
    for i, p in enumerate(ranked, 1):
        p.update(
            rank=i,
            total=p.pop("cents") / 100,
            delta=prev[p["id"]] - i if idx else 0,
            missed=idx + 1 - p["hits"] - p["wrong"],
        )
    return ranked


def details(g, roster, host, phones):
    if g.phase not in ["question", "reveal", "board", "podium"]:
        return
    q = g.quiz["questions"][g.idx]
    answers = Answer.objects.filter(player__game=g)
    if g.phase == "question":
        answers = answers.filter(idx=g.idx)
    rows = list(answers.values("player_id", "idx", "choice", "correct", "cents", "ms"))
    current = {a["player_id"]: a for a in rows if a["idx"] == g.idx}
    host.update(answered=len(current))
    if g.phase == "question":
        host.update(q={k: v for k, v in q.items() if k != "correct"})
        for pid, p in phones.items():
            p.update(
                options=len(q["options"]),
                choice=current.get(pid, {}).get("choice"),
            )
        return
    if g.phase == "reveal":
        dist = [0] * len(q["options"])
        for a in current.values():
            dist[a["choice"]] += 1
        host.update(q=q, dist=dist)
    ranked = standings(roster, rows, g.idx)
    top = ranked[: 3 if g.phase == "podium" else 5]
    if g.phase != "reveal":
        host.update(top=top)
    for p in ranked:
        pid = p["id"]
        a = current.get(pid)
        phones[pid].update(
            me=p,
            correct=a["correct"] if a else None,
            earned=a["cents"] / 100 if a else 0,
        )
        if g.phase != "reveal":
            phones[pid].update(top=top)
