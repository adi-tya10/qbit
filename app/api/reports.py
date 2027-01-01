import csv

from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from .game import standings
from .models import Answer, Game
from .views import api, fail


def build(game):
    players = list(game.player_set.values("id", "name", "avatar"))
    answers = list(
        Answer.objects.filter(player__game=game).values(
            "player_id", "idx", "choice", "correct", "ms", "cents"
        )
    )
    questions = game.quiz["questions"]
    ranked = standings(players, answers, len(questions) - 1)
    stats = [dict(**q, dist=[0] * len(q["options"]), hits=0) for q in questions]
    by_id = {p["id"]: p for p in ranked}
    for p in ranked:
        p["answers"] = [None] * len(stats)
    for a in answers:
        q = stats[a["idx"]]
        q["dist"][a["choice"]] += 1
        q["hits"] += int(a["correct"])
        by_id[a["player_id"]]["answers"][a["idx"]] = dict(
            choice=a["choice"],
            correct=a["correct"],
            ms=a["ms"],
            points=a["cents"] / 100,
        )
    for q in stats:
        q.update(
            accuracy=round(100 * q["hits"] / max(1, len(players)), 2),
            missed=len(players) - sum(q["dist"]),
        )
    return dict(title=game.quiz["title"], players=ranked, questions=stats)


def safe(text):
    return (
        "'" + text
        if text.lstrip().startswith(("=", "+", "-", "@"))
        or text.startswith(("\t", "\r", "\n"))
        else text
    )


@api("GET")
def report(req, gid, export=False):
    game = get_object_or_404(Game, id=gid, owner=req.user)
    if game.phase != "podium":
        return fail("Finish the game first", 409)
    data = build(game)
    if not export:
        return data
    out = HttpResponse(content_type="text/csv; charset=utf-8")
    out["Content-Disposition"] = f'attachment; filename="Qbit-{gid}.csv"'
    out.write("\ufeff")
    file = csv.writer(out)
    file.writerow(
        [
            "Rank",
            "Name",
            "Bot",
            "Total",
            "Correct",
            "Wrong",
            "Unanswered",
            "Total ms",
            "Question",
            "Prompt",
            "Option",
            "Chosen text",
            "Outcome",
            "Marks",
            "Response ms",
            "Accuracy %",
            "A",
            "B",
            "C",
            "D",
            "Accepted",
        ]
    )
    for p in data["players"]:
        for i, (a, q) in enumerate(zip(p["answers"], data["questions"])):
            detail = (
                [
                    chr(65 + a["choice"]),
                    safe(q["options"][a["choice"]]),
                    "Correct" if a["correct"] else "Wrong",
                    a["points"],
                    a["ms"],
                ]
                if a
                else ["", "", "Unanswered", 0, ""]
            )
            file.writerow(
                [
                    p["rank"],
                    safe(p["name"]),
                    p["avatar"] + 1,
                    p["total"],
                    p["hits"],
                    p["wrong"],
                    p["missed"],
                    p["elapsed"],
                    i + 1,
                    safe(q["text"]),
                    *detail,
                    q["accuracy"],
                    *(q["dist"] + [""] * (4 - len(q["dist"]))),
                    ",".join(chr(65 + j) for j in q["correct"]),
                ]
            )
    return out
