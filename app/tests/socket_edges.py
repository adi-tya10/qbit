"""Socket regression suite against an isolated local instance."""

import asyncio
import os

import aiohttp
from load import connect, init, post, receive, url


async def run():
    async with (
        aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as a,
        aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as p,
    ):
        await init(a)
        await init(p)
        d = await post(
            a,
            "account",
            dict(
                username=os.getenv("ADMIN_USER", "admin"),
                password=os.environ["ADMIN_PASSWORD"],
            ),
        )
        a.headers["X-CSRFToken"] = d["csrf"]
        quiz = await post(
            a,
            "quizzes",
            dict(
                title="Edge test",
                speed=True,
                questions=[
                    dict(
                        text="Pick one",
                        options=["A", "B"],
                        correct=[0],
                        seconds=2,
                        marks=100,
                        image=None,
                    )
                ],
            ),
        )
        g = await post(a, "games", dict(quiz=quiz["id"]))
        bad = await connect(p, g)
        assert (await bad.receive()).data == 4403
        try:
            await p.ws_connect(
                url.replace("http", "ws", 1) + "/ws/" + g["id"],
                origin="https://example.invalid",
            )
        except aiohttp.WSServerHandshakeError as e:
            assert e.status == 403
        else:
            raise AssertionError("Origin not rejected")
        host = await connect(a, g)
        await receive(host, "lobby")

        async def enter(i):
            player = await post(
                p, "join", dict(pin=g["pin"], avatar=i, name=f"Visitor {i}")
            )
            ws = await connect(p, g, player["token"])
            await receive(ws, "lobby")
            return ws, player

        first, kicked = await enter(0)
        await host.send_json(dict(type="remove", player=kicked["player"]))
        assert (await asyncio.wait_for(first.receive(), 3)).data == 4403
        again = await connect(p, g, kicked["token"])
        assert (await again.receive()).data == 4403
        one, player = await enter(1)
        two, _ = await enter(2)
        await host.send_json(dict(type="start"))
        await receive(one, "question")
        await receive(two, "question")
        await one.send_json(dict(type="answer", idx=0, choice=0))
        await receive(one, "ack")
        await one.send_json(dict(type="answer", idx=0, choice=1))
        assert (await receive(one, "error"))["message"] == "Answer already locked"
        await one.close()
        one = await connect(p, g, player["token"])
        assert (await receive(one, "question"))["choice"] == 0
        r = await receive(one, "reveal")
        assert r["correct"] and 50 <= r["earned"] <= 100
        r = await receive(two, "reveal")
        assert r["earned"] == 0 and r["correct"] is None
        await two.send_json(dict(type="answer", idx=0, choice=1))
        assert (await receive(two, "error"))["message"] == "Question closed"
        await two.send_str("invalid")
        assert (await two.receive()).data == 4400
        await receive(host, "reveal")
        async with a.delete(url + "/api/account") as r:
            assert r.status == 200
        await host.send_json(dict(type="board", idx=0))
        assert (await receive(host, "error"))["message"] == "Sign in again"
        await host.close()
        await one.close()
        print(
            "Origin / removal / duplicate / resume / timeout / malformed / logout passed"
        )


asyncio.run(asyncio.wait_for(run(), 45))
