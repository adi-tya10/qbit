"""Use only with a disposable local deployment. Each run creates a quiz and session."""

import argparse
import asyncio
import csv
import io
import json
import math
import os
import time
from collections import defaultdict
from urllib.parse import urlparse

import aiohttp

url = os.getenv("URL", "http://127.0.0.1:8080")
assert urlparse(url).hostname in ("localhost", "127.0.0.1")
ms = lambda: time.time_ns() / 1e6
metrics = defaultdict(list)


async def receive(ws, event, idx=None):
    while True:
        d = await asyncio.wait_for(ws.receive_json(), 25)
        if d["type"] == "error" and event != "error":
            raise AssertionError(d)
        if (d.get("phase") == event or d["type"] == event) and (
            idx is None or idx == d.get("idx")
        ):
            return d


async def connect(client, g, token=None):
    ws = await client.ws_connect(
        url.replace("http", "ws", 1) + "/ws/" + g["id"], origin=url
    )
    await ws.send_json(dict(type="player", token=token) if token else dict(type="host"))
    return ws


async def init(client):
    async with client.get(url + "/api/account") as r:
        client.headers["X-CSRFToken"] = (await r.json())["csrf"]


async def post(client, path, data):
    async with client.post(url + "/api/" + path, json=data) as r:
        if r.status != 200:
            raise AssertionError((r.status, await r.text()))
        return await r.json()


async def read_qr(admin, g):
    from urllib.parse import parse_qs

    import zxingcpp
    from PIL import Image
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        page = await browser.new_page()
        await page.context.add_cookies(
            [
                dict(url=url, name=k, value=v.value)
                for k, v in admin.cookie_jar.filter_cookies(
                    aiohttp.client.URL(url)
                ).items()
            ]
        )
        await page.goto(url + "/host/" + g["id"])
        png = await page.locator("#qr").screenshot()
        link = zxingcpp.read_barcode(Image.open(io.BytesIO(png))).text
        assert link.startswith(url + "/?pin=")
        pin = parse_qs(urlparse(link).query)["pin"][0]
        assert pin == g["pin"]
        await browser.close()
        return pin


async def run(n, count):
    async with (
        aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as admin,
        aiohttp.ClientSession(
            cookie_jar=aiohttp.CookieJar(unsafe=True),
            connector=aiohttp.TCPConnector(limit=0),
        ) as phones,
    ):
        await init(admin)
        await init(phones)
        auth = await post(
            admin,
            "account",
            {
                "username": os.getenv("ADMIN_USER", "admin"),
                "password": os.environ["ADMIN_PASSWORD"],
            },
        )
        admin.headers["X-CSRFToken"] = auth["csrf"]
        quiz = await post(
            admin,
            "quizzes",
            dict(
                title="Batch challenge",
                speed=False,
                questions=[
                    dict(
                        text=f"Private prompt {i}",
                        options=["A", "B", "C", "D"],
                        correct=[0, 2],
                        seconds=15,
                        marks=100,
                        image=None,
                    )
                    for i in range(count)
                ],
            ),
        )
        g = await post(admin, "games", dict(quiz=quiz["id"]))
        pin = await read_qr(admin, g) if args.qr else g["pin"]
        host = await connect(admin, g)
        await receive(host, "lobby")
        sem = asyncio.Semaphore(12)

        async def join(i):
            async with sem:
                p = await post(
                    phones, "join", dict(name=f"Guest {i}", pin=pin, avatar=i % 24)
                )
                ws = await connect(phones, g, p["token"])
                await receive(ws, "lobby")
                return ws, p

        seats = await asyncio.gather(*(join(i) for i in range(n)))
        while (await receive(host, "lobby"))["count"] < n:
            pass
        print(f"{n} connected", flush=True)
        if n == 200:
            async with phones.post(
                url + "/api/join", json=dict(name="Guest 201", pin=pin, avatar=0)
            ) as response:
                assert (
                    response.status == 409
                    and "Room full" in (await response.json())["error"]
                )
            first, profile = seats[0]
            await first.close()
            first = await connect(phones, g, profile["token"])
            state = await receive(first, "lobby")
            assert state["count"] == 200 and state["me"]["id"] == profile["player"]
            seats[0] = first, profile
            print("201st join rejected and full-room resume passed", flush=True)
        await seats[0][0].send_json({"type": "start"})
        assert (await receive(seats[0][0], "error"))["message"] == "Host only"
        await host.send_json({"type": "start"})
        countdown = await receive(host, "countdown")
        assert all(
            d["deadline"] == countdown["deadline"]
            for d in await asyncio.gather(
                *(receive(ws, "countdown") for ws, _ in seats)
            )
        )
        for idx in range(count):

            async def play(i, ws, p):
                d = await receive(ws, "question", idx)
                metrics["open_ms"].append(ms() - d["started"])
                assert not set(d) & {"q", "correct", "earned", "dist", "top"}
                assert "Private prompt" not in json.dumps(d)
                start = ms()
                await ws.send_json(dict(type="answer", idx=idx, choice=(idx + i) % 4))
                ack = await receive(ws, "ack", idx)
                metrics["ack_ms"].append(ms() - start)
                assert ack["choice"] == (idx + i) % 4
                reveal = await receive(ws, "reveal", idx)
                metrics["reveal_delivery_ms"].append(ms() - reveal["now"])
                assert reveal["earned"] == (100 if (i + idx) % 2 == 0 else 0)
                assert reveal["me"]["total"] == sum(
                    100 for j in range(idx + 1) if (i + j) % 2 == 0
                )
                return d["deadline"]

            deadline = await asyncio.gather(*(play(i, *s) for i, s in enumerate(seats)))
            assert len(set(deadline)) == 1
            print(
                "Round",
                idx + 1,
                "ack median / max ms",
                round(sorted(metrics["ack_ms"][-n:])[n // 2], 1),
                round(max(metrics["ack_ms"][-n:]), 1),
                flush=True,
            )
            r = await receive(host, "reveal", idx)
            assert r["answered"] == n and sum(r["dist"]) == n
            if idx == 0:
                ws, p = seats[0]
                await ws.close()
                ws = await connect(phones, g, p["token"])
                seats[0] = ws, p
                assert (await receive(ws, "reveal", idx))["me"]["total"] == 100
                await ws.send_json(dict(type="answer", idx=0, choice=1))
                assert (await receive(ws, "error"))["message"] == "Question closed"
                await host.close()
                host = await connect(admin, g)
                await receive(host, "reveal", idx)
            await host.send_json(dict(type="board", idx=idx))
            board = await receive(host, "board", idx)
            assert len(board["top"]) == min(n, 5)
            await asyncio.gather(*(receive(ws, "board", idx) for ws, p in seats))
            await host.send_json(dict(type="next", idx=idx))
        await receive(host, "podium")
        await asyncio.gather(*(receive(ws, "podium") for ws, p in seats))
        async with admin.get(url + "/api/reports/" + g["id"] + "/csv") as r:
            rows = list(
                csv.DictReader(io.StringIO((await r.read()).decode("utf-8-sig")))
            )
            assert len(rows) == n * count
            assert len({(r["Name"], r["Question"]) for r in rows}) == n * count
            for row in rows:
                i = int(row["Name"].split()[1])
                j = int(row["Question"]) - 1
                assert row["Option"] == "ABCD"[(i + j) % 4]
                assert float(row["Marks"]) == (100 if (i + j) % 2 == 0 else 0)
                assert float(row["Total"]) == sum(
                    100 for k in range(count) if (i + k) % 2 == 0
                )
        await asyncio.gather(host.close(), *(ws.close() for ws, p in seats))
        report = dict(
            qr_decoded=args.qr,
            players=n,
            questions=count,
            verified_rows=len(rows),
            missing=0,
        )
        for key, values in metrics.items():
            assert len(values) == n * count
            report[key] = {
                f"p{p}" if p < 100 else "max": round(
                    sorted(values)[math.ceil(len(values) * p / 100) - 1], 2
                )
                for p in [50, 95, 99, 100]
            }
        print(json.dumps(report, indent=2))
        if args.output:
            open(args.output, "w").write(json.dumps(report, indent=2) + "\n")
        assert all(report[key]["p95"] < 200 for key in metrics), "p95 target missed"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--players", type=int, default=200)
    parser.add_argument("--questions", type=int, default=10)
    parser.add_argument("--output")
    parser.add_argument("--qr", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.players, args.questions))
