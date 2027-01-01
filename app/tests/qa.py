"""Run from the root with built static assets, free port 8080."""

import os
import secrets
import socket
import subprocess
import sys
import tempfile
from pathlib import Path


def run(*args):
    print("Testing", *args, flush=True)
    subprocess.run([sys.executable, *args], env=env, check=True)


if not Path("web/dist/index.html").exists():
    raise RuntimeError("Build web first")
Path("data").mkdir(exist_ok=True)
with socket.socket() as probe:
    probe.bind(("127.0.0.1", 8080))
with tempfile.TemporaryDirectory() as d:
    env = dict(
        os.environ,
        DATA_DIR=d,
        ADMIN_USER="admin",
        ADMIN_PASSWORD=secrets.token_urlsafe(24),
        SECRET_KEY=secrets.token_urlsafe(50),
        BIND="127.0.0.1",
        HTTPS="0",
        ALLOWED_HOSTS="127.0.0.1,localhost",
        URL="http://127.0.0.1:8080",
    )
    run("manage.py", "check")
    run("manage.py", "makemigrations", "--check", "--dry-run")
    run("manage.py", "test")
    run("tests/restart.py")
    from restart import boot

    server = boot(env)
    try:
        for check in ("browser", "phone", "socket_edges"):
            run(f"tests/{check}.py")
        run("tests/load.py", "--players", "50", "--qr", "--output", "data/load50.json")
        run("tests/load.py", "--players", "150", "--output", "data/load150.json")
        run("tests/load.py", "--players", "200", "--output", "data/load200.json")
    finally:
        server.terminate()
        server.wait(15)
